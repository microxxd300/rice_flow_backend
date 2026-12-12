from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone        = models.CharField(max_length=20, blank=True)
    barangay     = models.CharField(max_length=100, blank=True)
    municipality = models.CharField(max_length=100, default='Panabo City')
    province     = models.CharField(max_length=100, default='Davao del Norte')
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)
    # False only for a self sign-up until its emailed code is entered (email_verification.py).
    # Accounts made any other way start verified.
    email_verified = models.BooleanField(default=True)
    # Set when the admin creates the account with a generated password (temp_password.py):
    # the user must choose their own before using the app, and the temporary one expires.
    must_change_password     = models.BooleanField(default=False)
    temp_password_expires_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.get_full_name()} ({self.username})"


class PasswordResetCode(models.Model):
    """A 6-digit code sent by email, for a forgot-password reset or for checking a new
    sign-up's email. Only its hash is kept; see password_reset.py for the rules."""
    RESET, VERIFY = 'reset', 'verify'
    PURPOSES = [(RESET, 'Password reset'), (VERIFY, 'Email verification')]

    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_codes')
    purpose    = models.CharField(max_length=10, choices=PURPOSES, default=RESET)
    code_hash  = models.CharField(max_length=64)
    attempts   = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    used_at    = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
