from datetime import timedelta

from django.utils import timezone

from .models import Book, BorrowRecord, LibraryPolicy, User
from .test_borrowing import BorrowingBase


class LibraryPolicyTest(BorrowingBase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(username='sep', password='x', role='admin')

    def patch(self, user, data):
        self.client.force_authenticate(user)
        return self.client.patch('/api/policy/', data, format='json')

    def test_defaults_keep_the_old_rules_and_are_public(self):
        data = self.client.get('/api/policy/').data
        self.assertEqual((data['max_active_borrows'], data['hold_hours'], data['loan_days']), (3, 24, 14))

    def test_only_admin_can_change(self):
        for user, code in ((None, 401), (self.reader, 403), (self.librarian, 403), (self.admin, 200)):
            self.assertEqual(self.patch(user, {'loan_days': 7}).status_code, code)
        self.assertEqual(LibraryPolicy.objects.count(), 1)
        self.assertEqual(LibraryPolicy.current().loan_days, 7)

    def test_rejects_bad_values(self):
        for value in (0, -1, 9999, 'abc', None):
            with self.subTest(value=value):
                self.assertEqual(self.patch(self.admin, {'loan_days': value}).status_code, 400)
        self.assertEqual(LibraryPolicy.current().loan_days, 14)

    def test_new_rules_apply_to_borrowing(self):
        self.patch(self.admin, {'max_active_borrows': 1, 'hold_hours': 2, 'loan_days': 5})
        now = timezone.now()
        record_id = self.post(self.reader, '', {'book_id': self.book.id}).data['id']
        record = BorrowRecord.objects.get(pk=record_id)
        self.assertAlmostEqual(record.due_date, now + timedelta(hours=2), delta=timedelta(minutes=1))

        another = Book.objects.create(title='Khác', author='A')
        refused = self.post(self.reader, '', {'book_id': another.id})
        self.assertEqual(refused.status_code, 403)
        self.assertIn('tối đa 1 cuốn', refused.data['detail'])

        self.post(self.librarian, f'{record_id}/confirm-pickup/')
        record.refresh_from_db()
        self.assertAlmostEqual(record.due_date, now + timedelta(days=5), delta=timedelta(minutes=1))
