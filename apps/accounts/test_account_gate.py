"""Sign-up email verification, admin-made accounts with a temporary password, and the gate
that keeps both out of RiceFlow until they are done."""
import re
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import PasswordResetCode, User
from apps.activity.models import ChangeLog, FarmerNotice

PASSWORD = 'Palay-Tanim-2026'
NEW = 'Bagong-Palay-77'


class RunNow:
    """Stands in for Thread so the email exists when the test looks for it."""

    def __init__(self, target, args, daemon):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


def code_in(message):
    return re.search(r'\b(\d{6})\b', message.body).group(1)


def signed_in(token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return client


@patch('apps.accounts.emails.Thread', RunNow)
class SignupEmailVerificationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(username='boss', email='boss@georice.app', password=PASSWORD,
                                              is_staff=True, is_superuser=True)

    def sign_up(self, email='juan.dela.cruz@gmail.com'):
        res = APIClient().post('/api/auth/register/', {
            'email': email, 'password': PASSWORD, 'password2': PASSWORD,
            'first_name': 'Juan', 'last_name': 'Dela Cruz',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        return res

    def log_in(self, email='juan.dela.cruz@gmail.com', password=PASSWORD):
        return APIClient().post('/api/auth/login/', {'email': email, 'password': password}, format='json')

    def test_sign_up_emails_a_branded_code_and_starts_unverified(self):
        res = self.sign_up()
        self.assertFalse(res.json()['email_verified'])
        [message] = mail.outbox
        self.assertEqual(message.to, ['juan.dela.cruz@gmail.com'])
        self.assertEqual(message.subject, 'Confirm your RiceFlow email')
        html = message.alternatives[0][0]
        self.assertIn('https://riceflow.me/images/logo.png', html)
        self.assertIn(code_in(message), html)
        self.assertTrue(ChangeLog.objects.filter(action='auth.registered').exists())

    def test_an_unverified_account_reaches_only_its_profile_until_the_code_is_entered(self):
        self.sign_up()
        code = code_in(mail.outbox[-1])
        login = self.log_in()
        self.assertEqual(login.status_code, 200)
        self.assertFalse(login.json()['user']['email_verified'])
        client = signed_in(login.json()['access_token'])

        self.assertEqual(client.get('/api/auth/profile/').status_code, 200)
        blocked = client.get('/api/farms/')
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()['code'], 'email_not_verified')

        wrong = client.post('/api/auth/verify-email/confirm/', {'code': '000000' if code != '000000' else '111111'},
                            format='json')
        self.assertEqual(wrong.status_code, 400)
        done = client.post('/api/auth/verify-email/confirm/', {'code': code}, format='json')
        self.assertEqual(done.status_code, 200)
        self.assertTrue(done.json()['email_verified'])
        self.assertEqual(client.get('/api/farms/').status_code, 200)

        # The farmer gets a welcome notice, the admin hears about the new farmer
        self.assertTrue(FarmerNotice.objects.filter(user__email='juan.dela.cruz@gmail.com', kind='welcome').exists())
        self.assertTrue(FarmerNotice.objects.filter(user=self.admin, kind='new_farmer').exists())

    def test_a_code_works_once_and_expires(self):
        self.sign_up()
        user = User.objects.get(email='juan.dela.cruz@gmail.com')
        code = code_in(mail.outbox[-1])
        PasswordResetCode.objects.filter(user=user).update(expires_at=timezone.now() - timedelta(seconds=1))
        client = signed_in(self.log_in().json()['access_token'])
        self.assertEqual(client.post('/api/auth/verify-email/confirm/', {'code': code}, format='json').status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.email_verified)

    def test_a_new_code_needs_a_minute_and_replaces_the_old_one(self):
        self.sign_up()
        first = code_in(mail.outbox[-1])
        client = signed_in(self.log_in().json()['access_token'])
        self.assertEqual(client.post('/api/auth/verify-email/request/').status_code, 400)   # too soon
        PasswordResetCode.objects.update(created_at=timezone.now() - timedelta(minutes=2))
        self.assertEqual(client.post('/api/auth/verify-email/request/').status_code, 200)
        second = code_in(mail.outbox[-1])
        if first != second:
            self.assertEqual(client.post('/api/auth/verify-email/confirm/', {'code': first},
                                         format='json').status_code, 400)
        self.assertEqual(client.post('/api/auth/verify-email/confirm/', {'code': second},
                                     format='json').status_code, 200)

    def test_existing_accounts_are_not_blocked(self):
        User.objects.create_user(username='old', email='old@georice.app', password=PASSWORD)
        client = signed_in(self.log_in('old@georice.app').json()['access_token'])
        self.assertEqual(client.get('/api/farms/').status_code, 200)


@patch('apps.accounts.emails.Thread', RunNow)
class AdminCreatedAccountTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(username='boss', email='boss@georice.app', password=PASSWORD,
                                              is_staff=True, is_superuser=True)
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(self.admin)

    def create(self, **extra):
        res = self.admin_client.post('/api/auth/users/', {
            'username': 'maria', 'email': 'maria@gmail.com', 'first_name': 'Maria', 'role': 'farmer', **extra,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        return res

    def temp_password(self):
        return re.search(r'Temporary password: (\S+)', mail.outbox[-1].body).group(1)

    def log_in(self, password):
        return APIClient().post('/api/auth/login/', {'email': 'maria@gmail.com', 'password': password}, format='json')

    def test_the_admin_types_no_password_and_a_temporary_one_is_emailed(self):
        res = self.create(password='admin-typed-1')
        self.assertEqual(res.json()['temp_password_sent_to'], 'maria@gmail.com')
        self.assertTrue(res.json()['must_change_password'])
        [message] = mail.outbox
        self.assertEqual(message.subject, 'Your new RiceFlow account')
        temp = self.temp_password()
        self.assertRegex(temp, r'^[A-Za-z0-9]{4}-[A-Za-z0-9]{4}-[A-Za-z0-9]{4}$')
        self.assertIn(temp, message.alternatives[0][0])
        self.assertEqual(self.log_in('admin-typed-1').status_code, 400)   # what the admin typed is ignored
        self.assertEqual(self.log_in(temp).status_code, 200)

    def test_first_sign_in_must_change_the_password_before_anything_else(self):
        self.create()
        temp = self.temp_password()
        login = self.log_in(temp).json()
        self.assertTrue(login['user']['must_change_password'])
        client = signed_in(login['access_token'])
        blocked = client.get('/api/farms/')
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()['code'], 'password_change_required')

        wrong = client.post('/api/auth/change-password/', {
            'current_password': 'nope', 'new_password': NEW, 'new_password2': NEW}, format='json')
        self.assertEqual(wrong.status_code, 400)
        done = client.post('/api/auth/change-password/', {
            'current_password': temp, 'new_password': NEW, 'new_password2': NEW}, format='json')
        self.assertEqual(done.status_code, 200)
        self.assertFalse(done.json()['user']['must_change_password'])

        fresh = signed_in(done.json()['access_token'])
        self.assertEqual(fresh.get('/api/farms/').status_code, 200)
        # The temporary password no longer works; the new one does
        self.assertEqual(self.log_in(temp).status_code, 400)
        self.assertEqual(self.log_in(NEW).status_code, 200)
        self.assertTrue(ChangeLog.objects.filter(action='auth.password_changed').exists())

    def test_an_expired_temporary_password_is_refused(self):
        self.create()
        temp = self.temp_password()
        User.objects.filter(email='maria@gmail.com').update(temp_password_expires_at=timezone.now() - timedelta(minutes=1))
        res = self.log_in(temp)
        self.assertEqual(res.status_code, 400)
        self.assertIn('expired', str(res.json()))

    def test_forgot_password_also_replaces_a_temporary_password(self):
        self.create()
        user = User.objects.get(email='maria@gmail.com')
        with patch('apps.accounts.password_reset.Thread', RunNow):
            APIClient().post('/api/auth/password-reset/request/', {'email': 'maria@gmail.com'}, format='json')
        code = code_in(mail.outbox[-1])
        res = APIClient().post('/api/auth/password-reset/confirm/', {
            'email': 'maria@gmail.com', 'code': code, 'new_password': NEW, 'new_password2': NEW}, format='json')
        self.assertEqual(res.status_code, 200)
        user.refresh_from_db()
        self.assertFalse(user.must_change_password)
        self.assertEqual(signed_in(self.log_in(NEW).json()['access_token']).get('/api/farms/').status_code, 200)

    def test_a_password_the_admin_sets_on_an_edit_is_temporary_too(self):
        self.create()
        user = User.objects.get(email='maria@gmail.com')
        user.must_change_password = False
        user.save()
        self.admin_client.patch(f'/api/auth/users/{user.id}/', {'password': 'Reset-By-Admin-9'}, format='json')
        user.refresh_from_db()
        self.assertTrue(user.must_change_password)
