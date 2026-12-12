"""
python manage.py send_due_notices

The daily scheduled job (cron on the server, see deploy/README.md) for time-based
notifications. Each notice goes out once:
- step_late:       a farmer's current PalayCheck step is LATE_DAYS or more past its date
- harvest_soon:    an active crop's expected harvest is HARVEST_SOON_DAYS away or less
- harvest_overdue: an active crop is HARVEST_GRACE_DAYS past its harvest with no harvest recorded
- daily_attention: one summary a day for the admins when crops need attention
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.season_board import HARVEST_GRACE_DAYS, LATE_DAYS
from apps.activity.models import FarmerNotice
from apps.activity.record import notify_staff
from apps.guides.models import PlantingGuide
from apps.progress.models import FarmCycle

HARVEST_SOON_DAYS = 7


def _send_once(user, kind, params, title, body):
    if FarmerNotice.objects.filter(user=user, kind=kind, params=params).exists():
        return False
    FarmerNotice.objects.create(user=user, kind=kind, params=params, title=title[:120], body=body[:300])
    return True


def send_due_notices(today=None):
    today = today or timezone.localdate()
    sent = {'step_late': 0, 'harvest_soon': 0, 'harvest_overdue': 0, 'daily_attention': 0}
    cycles = list(FarmCycle.objects.filter(status='active', farm__is_active=True, farm__user__is_active=True)
                  .select_related('farm', 'farm__user', 'variety'))

    latest_guide = {}
    for g in PlantingGuide.objects.filter(farm_id__in={c.farm_id for c in cycles}).order_by('farm_id', '-created_at'):
        latest_guide.setdefault(g.farm_id, g)

    for c in cycles:
        farm, user = c.farm, c.farm.user
        guide = latest_guide.get(c.farm_id)
        step = guide and guide.steps.filter(is_completed=False).order_by('step_no').first()
        if step and step.scheduled_date and (today - step.scheduled_date).days >= LATE_DAYS:
            sent['step_late'] += _send_once(
                user, 'step_late', {'step_id': step.id, 'farm': farm.name, 'step': step.title},
                'A farm step is late',
                f'"{step.title}" on {farm.name} was due on {step.scheduled_date:%b %d}. '
                'Open the guide to do it or mark it done.')

        if c.expected_harvest_date and not hasattr(c, 'yield_record'):
            days_left = (c.expected_harvest_date - today).days
            if 0 <= days_left <= HARVEST_SOON_DAYS:
                sent['harvest_soon'] += _send_once(
                    user, 'harvest_soon', {'cycle_id': c.id, 'farm': farm.name,
                                           'date': c.expected_harvest_date.isoformat()},
                    'Harvest is coming',
                    f'{farm.name} should be ready to harvest around {c.expected_harvest_date:%b %d}. '
                    'Check the grains and plan your harvest.')
            elif -days_left >= HARVEST_GRACE_DAYS:
                sent['harvest_overdue'] += _send_once(
                    user, 'harvest_overdue', {'cycle_id': c.id, 'farm': farm.name},
                    'Record your harvest',
                    f'{farm.name} was due for harvest on {c.expected_harvest_date:%b %d}. '
                    'Record your harvest so RiceFlow can learn from it.')

    attention = sent['step_late'] + sent['harvest_overdue']
    if attention and not FarmerNotice.objects.filter(kind='daily_attention', params={'date': today.isoformat()}).exists():
        notify_staff('daily_attention', {'date': today.isoformat()}, 'Farms need attention today',
                     f'{attention} new late step or overdue harvest reminder(s) went to farmers today. '
                     'See Needs attention on the dashboard.')
        sent['daily_attention'] = 1
    return sent


class Command(BaseCommand):
    help = 'Send the daily time-based notifications (late steps, harvest soon or overdue).'

    def handle(self, *args, **options):
        sent = send_due_notices()
        self.stdout.write(', '.join(f'{k}: {v}' for k, v in sent.items()))
