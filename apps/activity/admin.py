from django.contrib import admin

from .models import ChangeLog, FarmerNotice


@admin.register(ChangeLog)
class ChangeLogAdmin(admin.ModelAdmin):
    list_display  = ['created_at', 'actor_name', 'actor_role', 'module', 'summary', 'status']
    list_filter   = ['actor_role', 'module', 'status', 'action']
    search_fields = ['actor_name', 'summary', 'target']

    # The audit trail: nobody adds, edits or deletes entries, admins included
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FarmerNotice)
class FarmerNoticeAdmin(admin.ModelAdmin):
    list_display  = ['created_at', 'user', 'kind', 'title']
    list_filter   = ['kind']
