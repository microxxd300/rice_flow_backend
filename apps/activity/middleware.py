"""Writes the activity log for what farmers do in the app, without touching each view.

After a request to one of the routes below finishes, one entry is written: who, which
module, what, and whether it worked. Sign-in, sign-up and the admin website's changes are
logged by their own views (with more detail), so they are not listed here.
"""
import logging

from .models import ChangeLog
from .record import log_activity, notify_staff, display_name

logger = logging.getLogger('riceflow.errors')

# (url name, method) -> (action, summary)
ACTIONS = {
    ('farm-list', 'POST'):                 ('farm.created', 'added a farm'),
    ('farm-detail', 'PATCH'):              ('farm.updated', 'edited a farm'),
    ('farm-detail', 'PUT'):                ('farm.updated', 'edited a farm'),
    ('farm-detail', 'DELETE'):             ('farm.deleted', 'removed a farm'),
    ('scan-farm', 'POST'):                 ('scan.created', 'ran an environmental scan'),
    ('generate-recommendation', 'POST'):   ('recommendation.created', 'got rice variety recommendations'),
    ('reuse-recommendation', 'POST'):      ('recommendation.reused', 'reused the last recommendations'),
    ('generate-guide', 'POST'):            ('guide.created', 'made a planting guide'),
    ('guide-sowing', 'POST'):              ('guide.sowing_set', 'set the sowing date'),
    ('step-complete', 'PATCH'):            ('guide.step_completed', 'updated a planting guide step'),
    ('cycle-list', 'POST'):                ('cycle.created', 'started a crop cycle'),
    ('cycle-detail', 'PATCH'):             ('cycle.updated', 'edited a crop cycle'),
    ('cycle-detail', 'PUT'):               ('cycle.updated', 'edited a crop cycle'),
    ('cycle-detail', 'DELETE'):            ('cycle.deleted', 'removed a crop cycle'),
    ('log-list', 'POST'):                  ('log.created', 'added a progress log'),
    ('log-detail', 'PATCH'):               ('log.updated', 'edited a progress log'),
    ('log-detail', 'PUT'):                 ('log.updated', 'edited a progress log'),
    ('log-detail', 'DELETE'):              ('log.deleted', 'removed a progress log'),
    ('yield-record', 'POST'):              ('harvest.recorded', 'recorded a harvest'),
    ('yield-record', 'PATCH'):             ('harvest.updated', 'edited a harvest record'),
    ('prediction-predict', 'POST'):        ('prediction.created', 'predicted the yield'),
    ('ai-chat', 'POST'):                   ('ai.chat', 'asked GeoRice AI a question'),
    ('advice-explain', 'POST'):            ('advice.explained', 'asked for advice on a crop problem'),
}


def _target(view_kwargs, data):
    """A short name for the record: its name from the response, else its id from the URL."""
    if isinstance(data, dict):
        for key in ('name', 'farm_name', 'common_name'):
            if isinstance(data.get(key), str) and data[key]:
                return data[key]
    for key, value in view_kwargs.items():
        return f'{key.replace("_", " ").replace("pk", "id")} {value}'
    return ''


class ActivityLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self._log(request, response)
        except Exception:  # noqa: BLE001 - logging must never break the farmer's request
            logger.exception('activity log failed for %s %s', request.method, request.path)
        return response

    def _log(self, request, response):
        match = getattr(request, 'resolver_match', None)
        if match is None:
            return
        entry = ACTIONS.get((match.url_name, request.method))
        if entry is None:
            return
        user = getattr(request, 'user', None)   # DRF copies the JWT user onto the Django request
        if user is None or not user.is_authenticated:
            return
        action, summary = entry
        ok = response.status_code < 400
        data = getattr(response, 'data', None)
        log_activity(user, action, summary if ok else f'tried to: {summary} (failed)',
                     status=ChangeLog.SUCCESS if ok else ChangeLog.FAILED,
                     target=_target(match.kwargs, data))
        if ok and action == 'log.created' and isinstance(data, dict) and (data.get('issue_type') or data.get('problem_key')):
            problem = (data.get('problem_key') or data.get('issue_type') or '').replace('_', ' ')
            notify_staff('problem_reported', {'log_id': data.get('id'), 'problem': problem},
                         'Farmer reported a problem',
                         f'{display_name(user)} reported a crop problem: {problem}.')
