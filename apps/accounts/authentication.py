"""JWT sign-in plus the account gate.

A signed-in account that has not confirmed its email, or still uses the temporary password
the admin's email gave it, can reach only the endpoints in OPEN_ROUTES. Everything else
answers 403 with a `code` the apps use to open the right screen.
"""
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication

# URL names (see the apps' urls.py) that stay open before the account is ready
OPEN_ROUTES = {
    'login', 'register', 'logout', 'profile', 'token_refresh', 'health',
    'password-reset-request', 'password-reset-confirm', 'change-password',
    'verify-email-request', 'verify-email-confirm',
}

EMAIL_NOT_VERIFIED = 'email_not_verified'
PASSWORD_CHANGE_REQUIRED = 'password_change_required'

MESSAGES = {
    EMAIL_NOT_VERIFIED: 'Please confirm your email first. We sent a 6-digit code to your inbox.',
    PASSWORD_CHANGE_REQUIRED: 'Please choose your own password first. Your temporary password only lets you do that.',
}


class AccountNotReady(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'account_not_ready'

    def __init__(self, code):
        super().__init__({'detail': MESSAGES[code], 'code': code})


def gate_reason(user):
    """Why this account can't use RiceFlow yet, or None."""
    if user.must_change_password:
        return PASSWORD_CHANGE_REQUIRED
    if not user.email_verified:
        return EMAIL_NOT_VERIFIED
    return None


class GatedJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user = result[0]
        reason = gate_reason(user)
        if reason:
            match = getattr(request._request, 'resolver_match', None)
            if match is None or match.url_name not in OPEN_ROUTES:
                raise AccountNotReady(reason)
        return result
