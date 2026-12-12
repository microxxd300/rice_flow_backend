"""The activity log records sign-ins and farmers' actions, can be searched, can't be changed,
and its important entries reach the right people's bells."""
from django.contrib.admin.sites import site
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.farms.models import Farm
from apps.varieties.models import RiceVariety
from .models import ChangeLog, FarmerNotice, LogIsReadOnly

PASSWORD = 'Palay-Tanim-2026'


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class ActivityLogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username='boss', email='boss@georice.app', password=PASSWORD,
                                             first_name='Kurt', is_staff=True, is_superuser=True)
        cls.validator = User.objects.create_user(username='engr', email='engr@georice.app', password=PASSWORD,
                                                 first_name='Engr', last_name='Cruz', is_staff=True)
        cls.farmer = User.objects.create_user(username='juan', email='juan@georice.app', password=PASSWORD,
                                              first_name='Juan')

    def setUp(self):
        cache.clear()

    def test_sign_in_success_failure_and_sign_out_are_logged(self):
        bad = APIClient().post('/api/auth/login/', {'email': 'juan@georice.app', 'password': 'wrong'}, format='json')
        self.assertEqual(bad.status_code, 400)
        good = APIClient().post('/api/auth/login/', {'email': 'juan@georice.app', 'password': PASSWORD}, format='json')
        APIClient().post('/api/auth/logout/', {'refresh': good.json()['refresh_token']}, format='json')

        failed, login, logout = ChangeLog.objects.order_by('id')
        self.assertEqual((failed.action, failed.status, failed.actor_role), ('auth.login_failed', 'failed', 'farmer'))
        self.assertEqual((login.action, login.status, login.module), ('auth.login', 'success', 'Accounts'))
        self.assertEqual((logout.action, logout.actor_name), ('auth.logout', 'Juan'))

    def test_a_farmer_action_is_logged_with_module_and_status(self):
        farm = Farm.objects.create(user=self.farmer, name='Juan farm', barangay='Gredu',
                                   latitude=7.3, longitude=125.68, area_hectares=1)
        res = client_for(self.farmer).patch(f'/api/farms/{farm.id}/', {'area_hectares': 1.5}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        entry = ChangeLog.objects.get()
        self.assertEqual((entry.actor_name, entry.actor_role, entry.module, entry.action, entry.status),
                         ('Juan', 'farmer', 'Farms', 'farm.updated', 'success'))
        self.assertEqual(entry.target, 'Juan farm')

    def test_search_and_filters(self):
        ChangeLog.objects.create(actor=self.farmer, actor_name='Juan', actor_role='farmer', action='farm.created',
                                 module='Farms', summary='added a farm', target='Juan farm')
        ChangeLog.objects.create(actor=None, actor_name='x@gmail.com', actor_role='', action='auth.login_failed',
                                 module='Accounts', status='failed', summary='could not sign in')
        admin = client_for(self.admin)
        get = lambda q: [r['action'] for r in admin.get(f'/api/activity/changes/{q}').json()]  # noqa: E731
        self.assertEqual(get('?q=juan'), ['farm.created'])
        self.assertEqual(get('?status=failed'), ['auth.login_failed'])
        self.assertEqual(get('?module=Farms&role=farmer'), ['farm.created'])
        self.assertEqual(len(get('?date_from=2000-01-01&date_to=2999-12-31')), 2)
        self.assertEqual(get('?date_to=2000-01-01'), [])
        self.assertIn('Farms', admin.get('/api/activity/modules/').json())

    def test_only_the_admin_reads_the_log(self):
        self.assertEqual(client_for(self.validator).get('/api/activity/changes/').status_code, 403)
        self.assertEqual(client_for(self.farmer).get('/api/activity/changes/').status_code, 403)

    def test_entries_cannot_be_changed_or_deleted(self):
        entry = ChangeLog.objects.create(actor=self.farmer, actor_name='Juan', actor_role='farmer',
                                         action='farm.created', summary='added a farm')
        entry.summary = 'something else'
        with self.assertRaises(LogIsReadOnly):
            entry.save()
        with self.assertRaises(LogIsReadOnly):
            entry.delete()
        request = RequestFactory().get('/')
        request.user = self.admin
        model_admin = site._registry[ChangeLog]
        self.assertFalse(model_admin.has_delete_permission(request, entry))
        self.assertFalse(model_admin.has_change_permission(request, entry))

    def test_a_validator_change_reaches_the_admins_bell(self):
        variety = RiceVariety.objects.create(variety_id='T1', nsic_code='Rc222', common_name='Tubigan 18',
                                             ecosystem='irrigated_lowland', season='both', maturity_days=113,
                                             avg_yield_t_ha=5.2, max_yield_t_ha=8.0)
        client_for(self.validator).patch(f'/api/varieties/{variety.id}/', {'avg_yield_t_ha': 5.4}, format='json')
        [notice] = client_for(self.admin).get('/api/activity/notices/').json()
        self.assertEqual(notice['kind'], 'staff_change')
        self.assertIn('Engr Cruz', notice['body'])
        self.assertFalse(notice['read'])
        self.assertEqual(client_for(self.validator).get('/api/activity/notices/').json(), [])


class NoticeReadStateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.farmer = User.objects.create_user(username='juan', password=PASSWORD)
        cls.other = User.objects.create_user(username='pedro', password=PASSWORD)

    def setUp(self):
        self.a = FarmerNotice.objects.create(user=self.farmer, kind='welcome', title='Welcome', body='Hi')
        self.b = FarmerNotice.objects.create(user=self.farmer, kind='password_changed', title='Changed', body='Hi')
        self.client = client_for(self.farmer)

    def count(self):
        return self.client.get('/api/activity/notices/unread-count/').json()

    def test_mark_read_and_unread_and_the_count_follows(self):
        self.assertEqual(self.count(), {'unread': 2, 'latest_id': self.b.id})
        self.assertEqual(self.client.post(f'/api/activity/notices/{self.a.id}/read/', {'read': True},
                                          format='json').json(), {'id': self.a.id, 'read': True})
        self.assertEqual(self.count()['unread'], 1)
        self.client.post(f'/api/activity/notices/{self.a.id}/read/', {'read': False}, format='json')
        self.assertEqual(self.count()['unread'], 2)
        self.assertEqual(self.client.post('/api/activity/notices/read-all/').json(), {'updated': 2})
        self.assertEqual(self.count()['unread'], 0)
        self.assertEqual(self.client.get('/api/activity/notices/?unread=1').json(), [])

    def test_someone_elses_notice_is_not_found(self):
        res = client_for(self.other).post(f'/api/activity/notices/{self.a.id}/read/', {'read': True}, format='json')
        self.assertEqual(res.status_code, 404)


class DailyNoticeJobTests(TestCase):
    """The scheduled job (cron) sends each time-based notice once."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username='boss', password=PASSWORD, is_staff=True, is_superuser=True)
        cls.farmer = User.objects.create_user(username='juan', password=PASSWORD)
        cls.farm = Farm.objects.create(user=cls.farmer, name='Juan farm', barangay='Gredu',
                                       latitude=7.3, longitude=125.68, area_hectares=1)

    def cycle(self, days_to_harvest):
        from datetime import timedelta
        from django.utils import timezone
        from apps.progress.models import FarmCycle
        today = timezone.localdate()
        return FarmCycle.objects.create(farm=self.farm, season='wet', year=2026,
                                        planting_date=today - timedelta(days=100),
                                        expected_harvest_date=today + timedelta(days=days_to_harvest))

    def test_harvest_soon_is_sent_once(self):
        from apps.activity.management.commands.send_due_notices import send_due_notices
        self.cycle(3)
        self.assertEqual(send_due_notices()['harvest_soon'], 1)
        self.assertEqual(send_due_notices()['harvest_soon'], 0)
        [notice] = FarmerNotice.objects.filter(user=self.farmer)
        self.assertEqual(notice.kind, 'harvest_soon')

    def test_overdue_harvest_reminds_the_farmer_and_tells_the_admin(self):
        from apps.activity.management.commands.send_due_notices import send_due_notices
        self.cycle(-10)
        sent = send_due_notices()
        self.assertEqual((sent['harvest_overdue'], sent['daily_attention']), (1, 1))
        self.assertTrue(FarmerNotice.objects.filter(user=self.admin, kind='daily_attention').exists())
        self.assertEqual(send_due_notices()['daily_attention'], 0)
