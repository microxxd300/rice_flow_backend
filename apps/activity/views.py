from datetime import timedelta

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q
from django.utils.dateparse import parse_date
from apps.accounts.permissions import IsSuperUser
from .models import ChangeLog, FarmerNotice
from .record import MODULES

NOTICE_DAYS = 30   # older notices are not sent to the app


class ChangeLogView(APIView):
    """
    GET /api/activity/changes/?q=&role=&module=&status=&action=&date_from=&date_to=&limit=
    The activity log (audit trail), newest first. Admin only. Read only: there is no
    endpoint that edits or deletes an entry, and the model refuses both.
      q          words in the person's name, the summary, the record or the action
      role       admin | validator | farmer
      module     e.g. Accounts, Farms (see /api/activity/modules/)
      status     success | failed
      date_from, date_to   YYYY-MM-DD, inclusive (Philippine time)
    """
    permission_classes = [IsSuperUser]

    def get(self, request):
        rows = ChangeLog.objects.all()
        p = request.query_params
        role = p.get('role')
        if role in ('admin', 'validator', 'farmer'):
            rows = rows.filter(actor_role=role)
        if p.get('module'):
            rows = rows.filter(module=p['module'])
        if p.get('status') in (ChangeLog.SUCCESS, ChangeLog.FAILED):
            rows = rows.filter(status=p['status'])
        if p.get('action'):
            rows = rows.filter(action__startswith=p['action'])
        q = (p.get('q') or '').strip()
        if q:
            rows = rows.filter(Q(actor_name__icontains=q) | Q(summary__icontains=q)
                               | Q(target__icontains=q) | Q(action__icontains=q))
        date_from, date_to = parse_date(p.get('date_from') or ''), parse_date(p.get('date_to') or '')
        if date_from:
            rows = rows.filter(created_at__date__gte=date_from)
        if date_to:
            rows = rows.filter(created_at__date__lte=date_to)
        try:
            limit = max(1, min(int(p.get('limit', 100)), 500))
        except ValueError:
            limit = 100
        return Response([{
            'id':         r.id,
            'actor_id':   r.actor_id,
            'actor_name': r.actor_name,
            'actor_role': r.actor_role,
            'action':     r.action,
            'module':     r.module,
            'status':     r.status,
            'target':     r.target,
            'summary':    r.summary,
            'changes':    r.changes,
            'created_at': r.created_at.isoformat(),
        } for r in rows[:limit]])


class ActivityModulesView(APIView):
    """GET /api/activity/modules/: the module names the log uses, for the filter menu."""
    permission_classes = [IsSuperUser]

    def get(self, request):
        return Response(sorted(set(MODULES.values()) | set(
            ChangeLog.objects.exclude(module='').values_list('module', flat=True).distinct())))


class FarmerNoticeListView(APIView):
    """
    GET /api/activity/notices/?after=<id>&unread=1
    The signed-in user's notices from the last 30 days, newest first (at most 20):
    farmers see them in the app's bell, staff in the admin website's bell. The apps
    ask every 15 seconds while open, sending the newest id they have as `after`.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = FarmerNotice.objects.filter(user=request.user,
                                           created_at__gte=timezone.now() - timedelta(days=NOTICE_DAYS))
        if request.query_params.get('unread') == '1':
            rows = rows.filter(read_at__isnull=True)
        after = request.query_params.get('after')
        if after and after.isdigit():
            rows = rows.filter(id__gt=int(after))
        return Response([{
            'id':         n.id,
            'kind':       n.kind,
            'params':     n.params,
            'title':      n.title,
            'body':       n.body,
            'created_at': n.created_at.isoformat(),
            'read':       n.read_at is not None,
        } for n in rows[:20]])


def _my_recent_notices(user):
    return FarmerNotice.objects.filter(user=user, created_at__gte=timezone.now() - timedelta(days=NOTICE_DAYS))


class NoticeUnreadCountView(APIView):
    """GET /api/activity/notices/unread-count/: {"unread": n, "latest_id": id} for the bell badge."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = _my_recent_notices(request.user)
        latest = rows.order_by('-id').values_list('id', flat=True).first()
        return Response({'unread': rows.filter(read_at__isnull=True).count(), 'latest_id': latest})


class NoticeReadView(APIView):
    """POST /api/activity/notices/<id>/read/ {"read": true|false}: mark one notice read or unread."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notice = FarmerNotice.objects.filter(pk=pk, user=request.user).first()
        if notice is None:
            return Response({'detail': 'Notice not found.'}, status=404)
        read = request.data.get('read', True)
        if not isinstance(read, bool):
            return Response({'read': ['Send true or false.']}, status=400)
        notice.read_at = timezone.now() if read else None
        notice.save(update_fields=['read_at'])
        return Response({'id': notice.id, 'read': read})


class NoticeReadAllView(APIView):
    """POST /api/activity/notices/read-all/: mark all of the user's notices read."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = FarmerNotice.objects.filter(user=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return Response({'updated': updated})
