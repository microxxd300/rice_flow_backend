"""Accounts made by the admin: RiceFlow makes a temporary password and emails it.

The user must replace it on first sign-in (authentication.py lets them reach only their
profile and the change-password endpoint until then). It stops working when they set
their own password, or after TEMP_LIFETIME.
"""
import secrets
from datetime import timedelta

from django.utils import timezone

from .emails import send_branded

TEMP_LIFETIME = timedelta(days=3)
EXPIRED = ('Your temporary password has expired. Tap "Forgot password?" to get a code by email, '
           'or ask the RiceFlow office for a new account email.')

# No look-alike characters (0/O, 1/l/I), so it can be typed from the email without mistakes
_UPPER, _LOWER, _DIGITS = 'ABCDEFGHJKMNPQRSTUVWXYZ', 'abcdefghjkmnpqrstuvwxyz', '23456789'


def generate():
    """Like 'Kp7m-Qx3r-Tz9w': 12 random characters (about 70 bits) with an upper, lower and digit."""
    pool = _UPPER + _LOWER + _DIGITS
    while True:
        chars = ''.join(secrets.choice(pool) for _ in range(12))
        if any(c in _UPPER for c in chars) and any(c in _LOWER for c in chars) and any(c in _DIGITS for c in chars):
            return f'{chars[:4]}-{chars[4:8]}-{chars[8:]}'


def _role_label(user):
    if user.is_superuser:
        return 'admin'
    return 'validator' if user.is_staff else 'farmer'


def issue(user):
    """Give the account a new temporary password and email it. Saves the user."""
    password = generate()
    user.set_password(password)
    user.must_change_password = True
    user.temp_password_expires_at = timezone.now() + TEMP_LIFETIME
    # The password only works if it reaches this inbox, so signing in with it proves the email
    user.email_verified = True
    user.save()
    days = TEMP_LIFETIME.days
    where = ('the RiceFlow admin website at https://admin.riceflow.me' if user.is_staff
             else 'the RiceFlow app (download it at https://riceflow.me)')
    name = (user.first_name or '').strip() or user.username
    send_branded(
        user.email, 'Your new RiceFlow account',
        f'Hi {name}, the RiceFlow office made a {_role_label(user)} account for you.\n\n'
        f'Email: {user.email}\nTemporary password: {password}\n\n'
        f'1. Open {where} and sign in with the email and temporary password above.\n'
        '2. RiceFlow will ask you to choose your own password. Do this first: the rest of RiceFlow opens after it.\n\n'
        f'The temporary password works for {days} days and stops working once you set your own.\n'
        'Never share this password with anyone.',
        'accounts/temp_password_email.html',
        {'name': name, 'email': user.email, 'password': password, 'days': days,
         'where': where, 'role_label': _role_label(user)},
    )


def is_expired(user):
    return (user.must_change_password and user.temp_password_expires_at is not None
            and timezone.now() > user.temp_password_expires_at)
