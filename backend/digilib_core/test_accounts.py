import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()

STRONG_PASSWORD = 'Thu-Vien-So-2026'


class RegistrationTest(TestCase):
    def setUp(self):
        self.client = APIClient()

    def register(self, **extra):
        data = {'username': 'nguoimoi', 'password': STRONG_PASSWORD, 'email': 'moi@example.com', **extra}
        return self.client.post('/api/user/', data, format='json')

    def test_register_creates_reader(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username='nguoimoi')
        self.assertEqual(user.role, 'reader')
        self.assertTrue(user.check_password(STRONG_PASSWORD))
        self.assertNotIn('password', response.data)

    def test_cannot_register_with_elevated_role(self):
        for role in ('admin', 'librarian'):
            with self.subTest(role=role):
                response = self.register(username=f'hacker_{role}', role=role)
                self.assertEqual(response.status_code, 201)
                self.assertEqual(User.objects.get(username=f'hacker_{role}').role, 'reader')
                self.assertEqual(response.data['role'], 'reader')

    def test_cannot_raise_own_role(self):
        user = User.objects.create_user(username='docgia', password=STRONG_PASSWORD)
        self.client.force_authenticate(user)
        self.client.patch('/api/user/current-user/', {'role': 'admin'}, format='json')
        user.refresh_from_db()
        self.assertEqual(user.role, 'reader')

    def test_weak_password_rejected(self):
        response = self.register(password='123')
        self.assertEqual(response.status_code, 400)
        self.assertIn('Mật khẩu này quá phổ biến.', response.data['password'])
        self.assertFalse(User.objects.filter(username='nguoimoi').exists())

    def test_update_profile(self):
        user = User.objects.create_user(username='docgia', password=STRONG_PASSWORD)
        self.client.force_authenticate(user)
        response = self.client.patch(
            '/api/user/current-user/', {'first_name': 'An', 'phone': '0900000000'}, format='json')
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual((user.first_name, user.phone), ('An', '0900000000'))


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    FRONTEND_URL='http://frontend.test',
)
class PasswordResetTest(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='quenmatkhau', password=STRONG_PASSWORD, email='quen@example.com')

    def request_link(self):
        response = self.client.post('/api/user/password-reset/', {'email': 'quen@example.com'}, format='json')
        self.assertEqual(response.status_code, 200)
        match = re.search(r'http://frontend\.test/reset-password/([^/\s]+)/([^/\s]+)', mail.outbox[-1].body)
        self.assertIsNotNone(match)
        return match.groups()

    def confirm(self, uid, token, password='Mat-Khau-Moi-88'):
        return self.client.post(
            '/api/user/password-reset/confirm/',
            {'uid': uid, 'token': token, 'new_password': password}, format='json')

    def test_full_flow_and_link_is_single_use(self):
        uid, token = self.request_link()
        self.assertEqual(self.confirm(uid, token).status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Mat-Khau-Moi-88'))
        self.assertEqual(self.confirm(uid, token, 'Lan-Thu-Hai-99').status_code, 400)

    def test_unknown_email_looks_the_same(self):
        known = self.client.post('/api/user/password-reset/', {'email': 'quen@example.com'}, format='json')
        unknown = self.client.post('/api/user/password-reset/', {'email': 'khongco@example.com'}, format='json')
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(len(mail.outbox), 1)

    def test_bad_token_and_weak_password_rejected(self):
        uid, token = self.request_link()
        self.assertEqual(self.confirm(uid, 'sai-token').status_code, 400)
        self.assertEqual(self.confirm('%%%', token).status_code, 400)
        self.assertEqual(self.confirm(uid, token, '123').status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(STRONG_PASSWORD))

    def test_requests_are_throttled(self):
        codes = [
            self.client.post('/api/user/password-reset/', {'email': 'a@example.com'}, format='json').status_code
            for _ in range(6)
        ]
        self.assertEqual(codes[-1], 429)


class AdminUserFormTest(TestCase):
    def test_user_created_in_admin_can_log_in(self):
        boss = User.objects.create_superuser(username='boss', password=STRONG_PASSWORD, email='b@example.com')
        self.client.force_login(boss)
        response = self.client.post('/admin/digilib_core/user/add/', {
            'username': 'thuthumoi', 'usable_password': 'true',
            'password1': STRONG_PASSWORD, 'password2': STRONG_PASSWORD, 'role': 'librarian',
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='thuthumoi')
        self.assertTrue(user.check_password(STRONG_PASSWORD))
        self.assertEqual(user.role, 'librarian')
