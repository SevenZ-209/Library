from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db.models import F
from django.test import TestCase, override_settings
from django.utils import timezone

from digilib_core.models import BorrowRecord

User = get_user_model()


class SeedDataTest(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_creates_every_role_and_consistent_records(self):
        call_command('seed_data', stdout=StringIO())

        roles = {'khach_hang_test': 'reader', 'doc_gia_moi': 'reader', 'thu_thu_test': 'librarian', 'admin_test': 'admin'}
        for username, role in roles.items():
            user = User.objects.get(username=username)
            self.assertEqual(user.role, role)
            self.assertTrue(user.check_password('1'))
            self.assertTrue(user.email.endswith('@example.com'))

        now = timezone.now()
        records = BorrowRecord.objects.all()
        self.assertFalse(records.filter(status='overdue', due_date__gt=now).exists())
        self.assertFalse(records.filter(status='borrowed', due_date__lt=now).exists())
        self.assertFalse(records.filter(return_date__gt=now).exists())
        self.assertFalse(records.filter(return_date__lt=F('borrow_date')).exists())
        self.assertFalse(User.objects.get(username='doc_gia_moi').borrow_records.exists())

    @override_settings(DEBUG=False)
    def test_seed_refuses_outside_debug(self):
        with self.assertRaises(CommandError):
            call_command('seed_data', stdout=StringIO())
        self.assertFalse(User.objects.exists())


class BackupDataTest(TestCase):
    def test_documented_accounts_can_log_in(self):
        call_command('loaddata', 'backup_thuvien.json', stdout=StringIO())
        for username in ('thuthu', 'lekhoa'):
            with self.subTest(username=username):
                response = self.client.post('/api/token/', {'username': username, 'password': '1'})
                self.assertEqual(response.status_code, 200)
