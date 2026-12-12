"""Checking a new sign-up's email: a 6-digit code goes to the inbox and the app sends it back.

Until then the account can sign in but only reach its profile and these endpoints
(see authentication.py). The codes share PasswordResetCode with purpose='verify'.
"""
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .emails import send_branded
from .models import PasswordResetCode, User

CODE_LIFETIME = timedelta(minutes=30)
RESEND_WAIT = timedelta(seconds=60)
MAX_WRONG_TRIES = 5    # per code
MAX_CODES_PER_DAY = 8  # per account: limits inbox flooding and the email quota

BAD_CODE = 'That code is wrong or has expired. Tap "Send a new code" to get another one.'
WAIT = 'A code was just sent. Please wait a minute before asking for another one.'
LIMIT = 'Too many codes today. Please try again tomorrow or contact the RiceFlow office.'


def _hash(user, code):
    return salted_hmac('riceflow.email_verify', f'{user.pk}:{code}', algorithm='sha256').hexdigest()


def _name(user):
    return (user.first_name or '').strip() or 'farmer'


def send_code(user):
    """Email a new code. Returns None when sent, or a message saying why not."""
    if user.email_verified:
        return None
    now = timezone.now()
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)  # one request at a time per account
        today = user.password_reset_codes.filter(purpose=PasswordResetCode.VERIFY,
                                                 created_at__gte=now - timedelta(days=1))
        if today.filter(created_at__gte=now - RESEND_WAIT).exists():
            return WAIT
        if today.count() >= MAX_CODES_PER_DAY:
            return LIMIT
        today.filter(used_at__isnull=True).update(used_at=now)  # only the newest code works
        code = f'{secrets.randbelow(1_000_000):06d}'
        user.password_reset_codes.create(purpose=PasswordResetCode.VERIFY, code_hash=_hash(user, code),
                                         expires_at=now + CODE_LIFETIME)
    minutes = CODE_LIFETIME.seconds // 60
    send_branded(
        user.email, 'Confirm your RiceFlow email',
        f'Hi {_name(user)}, welcome to RiceFlow!\n\n'
        f'Your code is {code}\n\n'
        f'Type it in the RiceFlow app to finish creating your account. It works for {minutes} minutes.\n\n'
        'Never share this code with anyone. If you did not sign up for RiceFlow, you can ignore this email.',
        'accounts/verify_email.html', {'code': code, 'minutes': minutes, 'name': _name(user)},
    )
    return None


def confirm(user, code):
    """Mark the email verified if the code is right. Returns None when done, or an error."""
    if user.email_verified:
        return None
    with transaction.atomic():
        now = timezone.now()
        entry = PasswordResetCode.objects.select_for_update().filter(
            user=user, purpose=PasswordResetCode.VERIFY, used_at__isnull=True,
            expires_at__gt=now, attempts__lt=MAX_WRONG_TRIES,
        ).order_by('-created_at').first()
        if not entry:
            return BAD_CODE
        if not constant_time_compare(entry.code_hash, _hash(user, code)):
            entry.attempts += 1
            entry.save(update_fields=['attempts'])
            return BAD_CODE
        entry.used_at = now
        entry.save(update_fields=['used_at'])
        user.email_verified = True
        user.save(update_fields=['email_verified'])
    return None
