from django.conf import settings
from django.db import models


class LogIsReadOnly(Exception):
    """Raised when code tries to change or delete an activity log entry."""


class ChangeLog(models.Model):
    """The activity log and audit trail: one thing someone did (an admin change, a sign-in,
    a farmer's new farm or harvest), who did it, in which module, and whether it worked.
    Entries are written once and never changed or deleted (see save and delete)."""
    SUCCESS, FAILED = 'success', 'failed'

    actor      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name='+')
    # Kept as text so the entry still reads correctly if the account changes later
    actor_name = models.CharField(max_length=150)
    actor_role = models.CharField(max_length=20)     # 'admin', 'validator', 'farmer' or '' (unknown)
    action     = models.CharField(max_length=40)     # e.g. 'variety.updated', 'auth.login'
    module     = models.CharField(max_length=40, blank=True, db_index=True)  # e.g. 'Accounts', 'Farms'
    status     = models.CharField(max_length=10, default=SUCCESS, db_index=True)
    target     = models.CharField(max_length=200, blank=True)
    summary    = models.CharField(max_length=300)
    changes    = models.JSONField(default=dict, blank=True)   # {"field": [old, new]}
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.actor_name}: {self.summary}'

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise LogIsReadOnly('Activity log entries cannot be changed.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise LogIsReadOnly('Activity log entries cannot be deleted.')


class FarmerNotice(models.Model):
    """A notification for one user, shown in the app's bell (farmers) or the admin
    website's bell (staff). The apps check for new ones every few seconds while open;
    `kind` and `params` let the app word the message in the farmer's language."""
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='notices')
    kind       = models.CharField(max_length=30)     # farm_removed, cycle_removed, variety_updated, ...
    params     = models.JSONField(default=dict, blank=True)
    title      = models.CharField(max_length=120)    # English fallback
    body       = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    read_at    = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.user}: {self.title}'
