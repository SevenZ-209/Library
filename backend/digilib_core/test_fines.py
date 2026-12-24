from datetime import timedelta

from django.utils import timezone

from . import services
from .models import Book, BorrowRecord, Fine, LibraryPolicy, Notification, WaitlistEntry
from .test_borrowing import BorrowingBase


class FineTest(BorrowingBase):
    def give_back(self, record, **data):
        response = self.post(self.librarian, f'{record.id}/return/', data)
        record.refresh_from_db()
        return response

    def fines(self):
        return list(Fine.objects.order_by('id').values_list('reason', 'amount'))

    def late(self, days=3, **extra):
        return self.record('overdue', due=timezone.now() - timedelta(days=days), **extra)

    def test_late_return_is_fined_per_day(self):
        record = self.late()
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get('/api/borrower/').data['results'][0]['late_fee'], 15000)
        response = self.give_back(record)
        self.assertEqual(response.data['fines'][0]['amount'], 15000)
        self.assertEqual((record.status, self.fines()), ('returned', [('late', 15000)]))
        self.assertIn('15.000đ', Notification.objects.get(user=self.reader).message)

    def test_same_day_and_free_policy_are_not_fined(self):
        midnight = timezone.now().astimezone(services.LOCAL_TIME_ZONE).replace(hour=0, minute=0, second=0)
        self.give_back(self.record('borrowed', due=midnight))
        LibraryPolicy(fine_per_day=0).save()
        self.give_back(self.late())
        self.assertEqual(self.fines(), [])

    def test_lost_book_leaves_the_collection(self):
        record = self.late()
        self.give_back(record, condition='lost', fee=90000, note='Mất trên xe buýt')
        self.assertEqual((record.status, record.return_date), ('lost', None))
        self.assertEqual(self.fines(), [('late', 15000), ('lost', 90000)])
        self.assertEqual(self.available(), 2)
        self.assertEqual(self.book.total_copies, 2)
        self.assertEqual(self.give_back(record).status_code, 400)

    def test_damaged_book_may_stay_or_go(self):
        self.give_back(self.record('borrowed'), condition='damaged', fee=20000)
        self.assertEqual((self.available(), self.book.total_copies), (3, 3))
        Book.objects.filter(pk=self.book.pk).update(available_copies=2)
        self.give_back(self.record('borrowed'), condition='damaged', fee=0, back_on_shelf=False)
        self.assertEqual((self.available(), self.book.total_copies), (2, 2))
        self.assertEqual(self.fines(), [('damaged', 20000)])

    def test_bad_return_details_change_nothing(self):
        record = self.record('borrowed')
        for data in ({'condition': 'lost'}, {'condition': 'lost', 'fee': -5}, {'condition': 'cháy', 'fee': 1}):
            with self.subTest(data=data):
                self.assertEqual(self.give_back(record, **data).status_code, 400)
        self.assertEqual((record.status, self.available(), self.fines()), ('borrowed', 2, []))

    def test_large_debt_blocks_borrowing_until_settled(self):
        record = self.record('returned')
        fine = Fine.objects.create(record=record, user=self.reader, reason='late', amount=50000)
        borrow = {'book_id': Book.objects.create(title='Khác', author='A', total_copies=2, available_copies=2).id}
        self.assertEqual(self.post(self.reader, '', borrow).status_code, 201)
        BorrowRecord.objects.filter(status='pending').delete()

        Fine.objects.filter(pk=fine.pk).update(amount=50001)
        refused = self.post(self.reader, '', borrow)
        self.assertEqual(refused.status_code, 403)
        self.assertIn('50.001đ', refused.data['detail'])

        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.post(f'/api/fine/{fine.id}/waive/').data['settled_by_name'], 'librarian')
        self.assertEqual(self.client.post(f'/api/fine/{fine.id}/pay/').status_code, 400)
        self.assertEqual(self.post(self.reader, '', borrow).status_code, 201)

    def test_debtor_is_skipped_in_the_waitlist(self):
        Fine.objects.create(record=self.record('returned'), user=self.reader, reason='late', amount=90000)
        for user in (self.reader, self.other):
            WaitlistEntry.objects.create(user=user, book=self.book)
        Book.objects.filter(pk=self.book.pk).update(available_copies=0)
        self.give_back(self.record('borrowed', user=self.librarian))
        self.assertEqual(BorrowRecord.objects.get(status='pending').user, self.other)

    def test_readers_only_see_their_own_and_cannot_settle(self):
        fine = Fine.objects.create(record=self.record('returned'), user=self.reader, reason='late', amount=5000)
        self.assertEqual(self.client.get('/api/fine/').status_code, 401)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/fine/').data['count'], 0)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get('/api/fine/').data['count'], 1)
        for action in ('pay', 'waive'):
            self.assertEqual(self.client.post(f'/api/fine/{fine.id}/{action}/').status_code, 403)
        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.get('/api/fine/?status=unpaid&q=reader').data['count'], 1)
        self.assertEqual(self.client.get('/api/book/dashboard-stats/').data['unpaid_fines'], 5000)
