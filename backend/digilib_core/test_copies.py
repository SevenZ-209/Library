from importlib import import_module

from django.apps import apps

from .models import Book, BookCopy, BorrowRecord, WaitlistEntry
from .test_borrowing import BorrowingBase


class BookCopyTest(BorrowingBase):
    def setUp(self):
        super().setUp()
        Book.objects.filter(pk=self.book.pk).update(available_copies=3)
        self.codes = [copy['code'] for copy in self.copies()]

    def copies(self):
        self.client.force_authenticate(self.librarian)
        return self.client.get(f'/api/book/{self.book.id}/copies/').data

    def patch(self, code, **data):
        self.client.force_authenticate(self.librarian)
        return self.client.patch(f'/api/copy/{code}/', data, format='json')

    def lend(self, code, user=None):
        record = BorrowRecord.objects.get(pk=self.post(user or self.reader, '', {'book_id': self.book.id}).data['id'])
        response = self.post(self.librarian, f'{record.id}/confirm-pickup/', {'copy_code': code})
        record.refresh_from_db()
        return response, record

    def counts(self):
        self.book.refresh_from_db()
        active = self.book.copies.filter(status='active').count()
        self.assertEqual(active, self.book.total_copies)
        return self.book.available_copies, self.book.total_copies

    def test_every_copy_has_its_own_code(self):
        self.assertEqual(len(set(self.codes)), 3)
        self.assertRegex(self.codes[0], r'^DL\d{6}$')
        self.assertEqual([c['code'] for c in self.copies()], self.codes)

    def test_scan_shows_who_has_the_copy(self):
        response, record = self.lend(self.codes[1].lower())
        self.assertEqual((response.status_code, record.copy.code), (200, self.codes[1]))
        scanned = self.client.get(f'/api/copy/{self.codes[1]}/').data
        self.assertEqual((scanned['loan']['borrower_name'], scanned['book_title']), ('reader', 'Dế Mèn'))
        self.assertIsNone(self.client.get(f'/api/copy/{self.codes[0]}/').data['loan'])
        found = self.client.get(f'/api/borrower/?q={self.codes[1]}').data['results']
        self.assertEqual([r['id'] for r in found], [record.id])

        self.post(self.librarian, f'{record.id}/return/')
        scanned = self.client.get(f'/api/copy/{self.codes[1]}/').data
        self.assertEqual((scanned['loan'], len(scanned['history'])), (None, 1))

    def test_wrong_copy_is_refused(self):
        self.lend(self.codes[0])
        stranger = Book.objects.create(title='Khác', author='A')
        other_code = self.client.get(f'/api/book/{stranger.id}/copies/').data[0]['code']
        record_id = self.post(self.other, '', {'book_id': self.book.id}).data['id']
        for code in (self.codes[0], other_code, 'DL999999', 'xyz', '1', 'DL²'):
            with self.subTest(code=code):
                self.assertEqual(
                    self.post(self.librarian, f'{record_id}/confirm-pickup/', {'copy_code': code}).status_code, 400)
        self.assertEqual(BorrowRecord.objects.get(pk=record_id).status, 'pending')

    def test_unknown_code_is_not_found(self):
        self.client.force_authenticate(self.librarian)
        for code in ('DL999999', 'abc', 'DL', 'DL' + '9' * 30):
            self.assertEqual(self.client.get(f'/api/copy/{code}/').status_code, 404, code)

    def test_lost_copy_is_retired_then_found_again(self):
        _, record = self.lend(self.codes[0])
        self.post(self.librarian, f'{record.id}/return/', {'condition': 'lost', 'fee': 0})
        self.assertEqual(self.counts(), (2, 2))
        self.assertEqual(self.copies()[0]['status'], 'lost')

        self.assertEqual(self.patch(self.codes[0], status='active').status_code, 200)
        self.assertEqual(self.counts(), (3, 3))

    def test_retire_a_shelf_copy(self):
        self.lend(self.codes[0])
        self.assertIn('đang cho mượn', self.patch(self.codes[0], status='removed').data['detail'])
        self.patch(self.codes[1], status='damaged', note='Mối ăn')
        self.assertEqual(self.counts(), (1, 2))
        self.patch(self.codes[1], status='removed')
        self.assertEqual(self.counts(), (1, 2))
        self.post(self.other, '', {'book_id': self.book.id})
        self.assertIn('giữ chỗ', self.patch(self.codes[2], status='removed').data['detail'])

    def test_found_copy_goes_to_the_waitlist(self):
        for code in self.codes:
            self.patch(code, status='lost')
        WaitlistEntry.objects.create(user=self.reader, book=self.book)
        self.patch(self.codes[0], status='active')
        self.assertEqual(BorrowRecord.objects.get(status='pending').user, self.reader)
        self.assertEqual(self.counts(), (0, 1))

    def test_changing_the_total_adds_and_removes_copies(self):
        self.lend(self.codes[2])
        self.client.force_authenticate(self.librarian)
        url = f'/api/book/{self.book.id}/'
        self.client.patch(url, {'total_copies': 5}, format='json')
        self.assertEqual(self.counts(), (4, 5))
        self.client.patch(url, {'total_copies': 1}, format='json')
        self.assertEqual(self.counts(), (0, 1))
        self.assertEqual([c['code'] for c in self.copies() if c['status'] == 'active'], [self.codes[2]])

    def test_new_book_gets_codes_right_away(self):
        self.client.force_authenticate(self.librarian)
        created = self.client.post('/api/book/', {'title': 'Mới', 'author': 'A', 'total_copies': 4}, format='json')
        self.assertEqual(BookCopy.objects.filter(book_id=created.data['id']).count(), 4)

    def test_staff_only(self):
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get(f'/api/copy/{self.codes[0]}/').status_code, 403)
        self.assertEqual(self.client.get(f'/api/book/{self.book.id}/copies/').status_code, 403)

    def test_copy_list_does_not_query_per_copy(self):
        for code, user in zip(self.codes, (self.reader, self.other)):
            self.lend(code, user)
        self.client.force_authenticate(self.librarian)
        with self.assertNumQueries(7):  # savepoint (2), sách, đếm cuốn, cuốn, phiếu, quy định
            self.client.get(f'/api/book/{self.book.id}/copies/')

    def test_migration_gives_existing_books_codes(self):
        BookCopy.objects.all().delete()
        Book.objects.create(title='B', author='A', total_copies=2, available_copies=1)
        import_module('digilib_core.migrations.0015_book_copies').create_copies(apps, None)
        self.assertEqual(BookCopy.objects.count(), 5)
