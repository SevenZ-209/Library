from datetime import timedelta

from django.utils import timezone

from .models import LibraryPolicy
from .test_borrowing import BorrowingBase


class RenewalTest(BorrowingBase):
    def renew(self, user, record):
        response = self.post(user, f'{record.id}/renew/')
        record.refresh_from_db()
        return response

    def test_extends_from_the_current_due_date_up_to_the_limit(self):
        due = timezone.now() + timedelta(days=3)
        record = self.record('borrowed', due=due)
        first = self.renew(self.reader, record)
        self.assertEqual((first.status_code, first.data['renewals_left']), (200, 1))
        self.assertEqual(record.due_date, due + timedelta(days=7))
        self.assertEqual(self.renew(self.reader, record).data['renewals_left'], 0)
        refused = self.renew(self.reader, record)
        self.assertEqual(refused.status_code, 400)
        self.assertIn('hết 2 lần', refused.data['detail'])
        self.assertEqual(record.due_date, due + timedelta(days=14))

    def test_late_or_unlent_books_cannot_be_renewed(self):
        yesterday = timezone.now() - timedelta(days=1)
        for status, due in (('overdue', yesterday), ('borrowed', yesterday), ('pending', None),
                            ('returned', None), ('cancelled', None)):
            with self.subTest(status=status, due=due):
                record = self.record(status, due=due)
                self.assertEqual(self.renew(self.reader, record).status_code, 400)
                self.assertEqual(record.renewal_count, 0)

    def test_only_own_record_unless_staff(self):
        record = self.record('borrowed')
        self.assertEqual(self.renew(self.other, record).status_code, 404)
        self.assertEqual(self.renew(self.librarian, record).status_code, 200)

    def test_policy_can_turn_renewal_off(self):
        LibraryPolicy(max_renewals=0).save()
        record = self.record('borrowed')
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get('/api/borrower/').data['results'][0]['renewals_left'], 0)
        self.assertEqual(self.renew(self.reader, record).status_code, 400)

    def test_list_reads_the_policy_once(self):
        LibraryPolicy.current()
        for _ in range(5):
            self.record('borrowed')
        self.client.force_authenticate(self.reader)
        with self.assertNumQueries(3):  # đếm, danh sách, quy định
            self.client.get('/api/borrower/')
