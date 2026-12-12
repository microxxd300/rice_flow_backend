"""
The activity log and notifications.

log_activity() writes one entry of the activity log (audit trail); log_change() is the
same for changes made on the admin website. notify_*() put a notice in someone's bell:
the farmers a change affects, or the staff who should know about an activity.
Farmers' own actions are logged by middleware.ActivityLogMiddleware.
"""
from django.contrib.auth import get_user_model

from .models import ChangeLog, FarmerNotice

# The module each kind of action belongs to, by the part of the action before the dot
MODULES = {
    'auth': 'Accounts', 'user': 'Accounts', 'profile': 'Accounts',
    'farm': 'Farms', 'scan': 'Environmental scan', 'recommendation': 'Recommendations',
    'rules': 'Recommendations', 'model': 'Yield prediction', 'prediction': 'Yield prediction',
    'variety': 'Rice varieties', 'guide': 'Planting guide', 'cycle': 'Farm cycles',
    'log': 'Crop progress', 'harvest': 'Harvest', 'ai': 'AI chat', 'advice': 'Problem advice',
}


def role_of(user):
    if user.is_superuser:
        return 'admin'
    return 'validator' if user.is_staff else 'farmer'


def display_name(user):
    first = (user.first_name or '').strip()
    last  = (user.last_name or '').strip()
    if first and last and first.casefold() == last.casefold():
        last = ''
    return f'{first} {last}'.strip() or user.username or user.email


def diff(before, after):
    """{field: [old, new]} for every key whose value changed."""
    return {k: [before.get(k), after.get(k)] for k in after if before.get(k) != after.get(k)}


def field_list(changes):
    """"maturity days, avg yield t ha" from {"maturity_days": ..., "avg_yield_t_ha": ...}."""
    return ', '.join(k.replace('_', ' ') for k in changes)


def module_of(action):
    return MODULES.get(action.split('.', 1)[0], 'Other')


def log_activity(user, action, summary, *, status=ChangeLog.SUCCESS, target='', changes=None,
                 actor_name=None):
    """One activity log entry. `user` may be None (a failed sign-in for an unknown email);
    then `actor_name` says who was named."""
    return ChangeLog.objects.create(
        actor=user,
        actor_name=(display_name(user) if user else (actor_name or 'Unknown'))[:150],
        actor_role=role_of(user) if user else '',
        action=action, module=module_of(action), status=status,
        target=target[:200], summary=summary[:300], changes=changes or {},
    )


def log_change(user, action, summary, target='', changes=None):
    """A change made on the admin website. A validator's change also tells the admins."""
    entry = log_activity(user, action, summary, target=target, changes=changes)
    if entry.actor_role == 'validator':
        notify_staff('staff_change', {'action': action},
                     'Validator made a change', f'{entry.actor_name} {summary}'[:300],
                     admins_only=True, skip=user)
    return entry


def _notify(user, kind, params, title, body):
    FarmerNotice.objects.create(user=user, kind=kind, params=params, title=title[:120], body=body[:300])


def notify_staff(kind, params, title, body, *, admins_only=False, skip=None):
    """A notice in the admin website's bell for every active admin (and validator)."""
    staff = get_user_model().objects.filter(is_active=True, is_staff=True)
    if admins_only:
        staff = staff.filter(is_superuser=True)
    if skip is not None:
        staff = staff.exclude(pk=skip.pk)
    FarmerNotice.objects.bulk_create([
        FarmerNotice(user=u, kind=kind, params=params, title=title[:120], body=body[:300]) for u in staff
    ])


def notify_farm_removed(farm):
    _notify(farm.user, 'farm_removed', {'farm': farm.name},
            'Farm removed',
            f'Your farm "{farm.name}" was removed by the RiceFlow admin.')


def notify_cycle_removed(cycle):
    farm = cycle.farm
    season = cycle.get_season_display()
    _notify(farm.user, 'cycle_removed', {'farm': farm.name, 'season': cycle.season, 'year': cycle.year},
            'Crop cycle removed',
            f'Your {season} {cycle.year} crop cycle on "{farm.name}" was removed by the RiceFlow admin.')


def notify_variety_planters(variety, kind):
    """Tell every farmer with an active cycle of this variety that it was updated or retired."""
    from apps.progress.models import FarmCycle
    users = {c.farm.user for c in FarmCycle.objects.filter(variety=variety, status='active')
                                                   .select_related('farm__user')}
    name = variety.common_name
    if kind == 'variety_updated':
        title, body = 'Variety details updated', (
            f'The details of {name}, the variety you planted, were updated. Open the guide to see them.')
    else:
        title, body = 'Variety no longer recommended', (
            f'{name}, the variety you planted, is no longer recommended for new seasons. '
            'Your current crop is not affected.')
    for user in users:
        _notify(user, kind, {'variety': name}, title, body)
