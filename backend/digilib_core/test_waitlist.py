from datetime import timedelta

from django.core import mail
from django.test import override_settings
from django.utils import timezone

from . import tasks
from .models import Book, BorrowRecord, Notification, User, WaitlistEntry
from .test_borrowing import BorrowingBase


class WaitlistBase(BorrowingBase):
    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user(username='owner', password='x')
        Book.objects.filter(pk=self.book.pk).update(total_copies=1, available_copies=0)
        self.lent = self.record('borrowed', due=timezone.now() + timedelta(days=5), user=self.owner)

    def join(self, user, book=None):
        self.client.force_authenticate(user)
        return self.client.post('/api/waitlist/', {'book_id': (book or self.book).id}, format='json')

    def held_for(self):
        return list(BorrowRecord.objects.filter(status='pending').values_list('user__username', flat=True))

    def give_back(self):
        return self.post(self.librarian, f'{self.lent.id}/return/')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class WaitlistTest(WaitlistBase):
    def test_returned_book_goes_to_the_first_in_line(self):
        self.assertEqual(self.join(self.reader).data['position'], 1)
        self.assertEqual(self.join(self.other).data['position'], 2)
        self.assertEqual(self.client.get(f'/api/book/{self.book.id}/').data['waiting_count'], 2)

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.give_back().data['book_available_copies'], 0)
        self.assertEqual(self.held_for(), ['reader'])
        self.assertEqual([m.to for m in mail.outbox], [['reader@example.com']])
        self.assertIn('đã được giữ cho bạn', Notification.objects.get(user=self.reader).message)

        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/waitlist/').data['results'][0]['position'], 1)

    def test_unclaimed_book_moves_down_the_line_then_back_to_the_shelf(self):
        self.join(self.reader)
        self.join(self.other)
        self.give_back()
        BorrowRecord.objects.filter(status='pending').update(due_date=timezone.now() - timedelta(minutes=1))
        tasks.expire_pending_reservations()
        self.assertEqual((self.held_for(), self.available()), (['other'], 0))

        held = BorrowRecord.objects.get(status='pending')
        self.post(self.other, f'{held.id}/cancel/')
        self.assertEqual((self.held_for(), self.available()), ([], 1))

    def test_who_can_join(self):
        self.assertEqual(self.join(None).status_code, 401)
        self.assertEqual(self.join(self.owner).status_code, 400)
        self.assertEqual(self.join(self.reader).status_code, 201)
        self.assertEqual(self.join(self.reader).status_code, 400)
        shelf = Book.objects.create(title='Còn', author='A')
        self.assertIn('đang còn', self.join(self.other, shelf).data['detail'])
        BorrowRecord.objects.create(user=self.other, book=shelf, status='overdue', due_date=timezone.now())
        self.assertEqual(self.join(self.other).status_code, 403)

    def test_waiting_counts_towards_the_limit(self):
        self.join(self.reader)
        books = [Book.objects.create(title=str(n), author='A') for n in range(3)]
        codes = [self.post(self.reader, '', {'book_id': b.id}).status_code for b in books]
        self.assertEqual(codes, [201, 201, 403])

    def test_late_reader_is_skipped_but_keeps_the_place(self):
        self.join(self.reader)
        self.join(self.other)
        late = self.record('overdue', user=self.reader)
        self.give_back()
        self.assertEqual(self.held_for(), ['other'])
        self.assertTrue(WaitlistEntry.objects.filter(user=self.reader, status='waiting').exists())
        BorrowRecord.objects.filter(pk=late.pk).update(status='returned')
        Book.objects.filter(pk=self.book.pk).update(total_copies=2, available_copies=1)
        self.assertEqual(tasks.offer_waiting_books(), 'Offered 1 waiting books.')
        self.assertCountEqual(self.held_for(), ['other', 'reader'])

    def test_new_copies_are_offered(self):
        self.join(self.reader)
        self.client.force_authenticate(self.librarian)
        response = self.client.patch(f'/api/book/{self.book.id}/', {'total_copies': 3}, format='json')
        self.assertEqual(response.data['available_copies'], 1)
        self.assertEqual(self.held_for(), ['reader'])

    def test_no_renewal_while_someone_waits(self):
        self.join(self.reader)
        self.assertIn('chờ cuốn này', self.post(self.owner, f'{self.lent.id}/renew/').data['detail'])

    def test_leave_the_line(self):
        entry = self.join(self.reader).data
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.delete(f"/api/waitlist/{entry['id']}/").status_code, 404)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.delete(f"/api/waitlist/{entry['id']}/").status_code, 204)
        self.give_back()
        self.assertEqual((self.held_for(), self.available()), ([], 1))

    def test_removing_the_book_tells_people_waiting(self):
        self.join(self.reader)
        BorrowRecord.objects.filter(pk=self.lent.pk).update(status='returned')
        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.delete(f'/api/book/{self.book.id}/').status_code, 204)
        self.assertFalse(WaitlistEntry.objects.filter(status='waiting').exists())
        self.assertEqual(Notification.objects.filter(user=self.reader).count(), 1)
