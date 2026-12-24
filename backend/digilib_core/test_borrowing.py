from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import tasks
from .models import Book, BorrowRecord, Notification, User


class BorrowingBase(TestCase):
    def setUp(self):
        self.client = APIClient(raise_request_exception=False)
        self.reader = User.objects.create_user(username='reader', password='x', email='reader@example.com')
        self.other = User.objects.create_user(username='other', password='x')
        self.librarian = User.objects.create_user(username='librarian', password='x', role='librarian')
        self.book = Book.objects.create(title='Dế Mèn', author='Tô Hoài', total_copies=3, available_copies=2)

    def record(self, status, due=None, user=None):
        return BorrowRecord.objects.create(
            user=user or self.reader, book=self.book, status=status,
            due_date=due or timezone.now() + timedelta(days=1))

    def available(self):
        self.book.refresh_from_db()
        return self.book.available_copies

    def post(self, user, path, data=None):
        self.client.force_authenticate(user)
        return self.client.post(f'/api/borrower/{path}', data or {}, format='json')


class BorrowRecordAPITest(BorrowingBase):
    def test_only_lent_books_can_be_returned(self):
        for status in ('pending', 'cancelled', 'returned'):
            with self.subTest(status=status):
                record = self.record(status)
                self.assertEqual(self.post(self.librarian, f'{record.id}/return/').status_code, 400)
                self.assertEqual(self.available(), 2)
        record = self.record('overdue')
        self.assertEqual(self.post(self.librarian, f'{record.id}/return/').status_code, 200)
        self.assertEqual(self.available(), 3)

    def test_reader_cancels_own_reservation(self):
        record = self.record('pending')
        self.assertEqual(self.post(self.reader, f'{record.id}/cancel/').status_code, 200)
        record.refresh_from_db()
        self.assertEqual(record.status, 'cancelled')
        self.assertEqual(self.available(), 3)
        self.assertEqual(self.post(self.reader, f'{record.id}/cancel/').status_code, 400)
        self.assertEqual(self.available(), 3)

    def test_cannot_cancel_someone_elses_or_a_lent_book(self):
        pending, lent = self.record('pending'), self.record('borrowed')
        self.assertEqual(self.post(self.other, f'{pending.id}/cancel/').status_code, 404)
        self.assertEqual(self.post(self.reader, f'{lent.id}/cancel/').status_code, 400)
        self.assertEqual(self.available(), 2)

    def test_librarian_can_cancel_for_reader(self):
        record = self.record('pending')
        self.assertEqual(self.post(self.librarian, f'{record.id}/cancel/').status_code, 200)

    def test_bad_book_id_is_not_a_server_error(self):
        for book_id in (None, 'abc', 999999):
            with self.subTest(book_id=book_id):
                self.assertEqual(self.post(self.reader, '', {'book_id': book_id}).status_code, 404)

    def test_hidden_book_cannot_be_borrowed(self):
        Book.objects.filter(pk=self.book.pk).update(active=False)
        self.assertEqual(self.post(self.reader, '', {'book_id': self.book.id}).status_code, 404)

    def test_staff_can_filter_and_search(self):
        mine, theirs = self.record('pending'), self.record('borrowed', user=self.other)
        self.client.force_authenticate(self.librarian)

        def ids(query):
            return [r['id'] for r in self.client.get(f'/api/borrower/?{query}').data['results']]

        self.assertEqual(ids('status=pending'), [mine.id])
        self.assertEqual(ids('q=other'), [theirs.id])
        self.assertEqual(ids(f'q={mine.id}'), [mine.id])
        self.assertEqual(ids('q=dế mèn'), [theirs.id, mine.id])

    def test_reader_only_sees_own_records(self):
        self.record('borrowed', user=self.other)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get('/api/borrower/?q=other').data['count'], 0)

    def test_page_size_is_adjustable_but_capped(self):
        BorrowRecord.objects.bulk_create([
            BorrowRecord(user=self.reader, book=self.book, status='returned', due_date=timezone.now())
            for _ in range(105)])
        self.client.force_authenticate(self.reader)
        self.assertEqual(len(self.client.get('/api/borrower/').data['results']), 10)
        self.assertEqual(len(self.client.get('/api/borrower/?page_size=50').data['results']), 50)
        self.assertEqual(len(self.client.get('/api/borrower/?page_size=9999').data['results']), 100)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ScheduledTaskTest(BorrowingBase):
    def test_overdue_and_due_soon(self):
        now = timezone.now()
        late = self.record('borrowed', due=now - timedelta(days=2))
        soon = self.record('borrowed', due=now + timedelta(hours=5))
        self.record('borrowed', due=now + timedelta(days=9))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(tasks.check_overdue_books_and_notify(), 'Processed 1 overdue and 1 due soon records.')
        late.refresh_from_db()
        soon.refresh_from_db()
        self.assertEqual((late.status, soon.status), ('overdue', 'borrowed'))
        self.assertEqual(Notification.objects.filter(user=self.reader).count(), 2)
        self.assertEqual(len(mail.outbox), 2)

    def test_expired_reservation_frees_the_copy(self):
        now = timezone.now()
        expired = self.record('pending', due=now - timedelta(hours=1))
        fresh = self.record('pending', due=now + timedelta(hours=1))
        self.assertEqual(tasks.expire_pending_reservations(), 'Cancelled 1 expired reservations.')
        expired.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual((expired.status, fresh.status), ('cancelled', 'pending'))
        self.assertEqual(self.available(), 3)
        self.assertEqual(Notification.objects.filter(user=self.reader).count(), 1)
        self.assertEqual(tasks.expire_pending_reservations(), 'Cancelled 0 expired reservations.')
        self.assertEqual(self.available(), 3)
