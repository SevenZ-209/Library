from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Book, BorrowRecord, Category, User


class BookAPITest(TestCase):
    def setUp(self):
        self.client = APIClient(raise_request_exception=False)
        self.reader = User.objects.create_user(username='reader', password='x', phone='0911222333')
        self.librarian = User.objects.create_user(username='librarian', password='x', role='librarian')
        self.category = Category.objects.create(name='Văn học')
        self.book = Book.objects.create(
            title='Số Đỏ', author='Vũ Trọng Phụng', category=self.category, total_copies=5, available_copies=5)

    def borrow(self, status='borrowed', **extra):
        return BorrowRecord.objects.create(
            user=self.reader, book=self.book, due_date=timezone.now() + timedelta(days=14), status=status, **extra)

    def titles(self, query):
        response = self.client.get(f'/api/book/?{query}')
        self.assertEqual(response.status_code, 200, query)
        return [b['title'] for b in response.data['results']]

    def test_search_matches_author(self):
        Book.objects.create(title='Chí Phèo', author='Nam Cao')
        self.assertEqual(self.titles('q=trọng phụng'), ['Số Đỏ'])
        self.assertEqual(self.titles('q=chí'), ['Chí Phèo'])

    def test_bad_filters_do_not_crash(self):
        for query in ('ordering=khong_co', 'ordering=category__books__borrow_records__user__password',
                      'category_id=abc'):
            with self.subTest(query=query):
                self.titles(query)

    def test_ordering(self):
        Book.objects.create(title='An', author='Z')
        self.assertEqual(self.titles('ordering=title'), ['An', 'Số Đỏ'])
        self.borrow()
        self.assertEqual(self.titles('ordering=popular'), ['Số Đỏ', 'An'])

    def test_public_history_hides_borrower(self):
        self.borrow()
        self.borrow(status='cancelled')
        response = self.client.get(f'/api/book/{self.book.id}/borrow-history/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertNotIn('borrower_name', response.data[0])
        self.assertNotIn('borrower_phone', response.data[0])

        self.client.force_authenticate(self.librarian)
        staff = self.client.get(f'/api/book/{self.book.id}/borrow-history/')
        self.assertEqual(staff.data[0]['borrower_phone'], '0911222333')

    def test_dashboard_is_staff_only(self):
        self.assertEqual(self.client.get('/api/book/dashboard-stats/').status_code, 401)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get('/api/book/dashboard-stats/').status_code, 403)
        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.get('/api/book/dashboard-stats/').status_code, 200)

    def test_dashboard_keeps_years_apart(self):
        now = timezone.now()
        this_month = self.borrow()
        last_year = self.borrow(status='returned')
        BorrowRecord.objects.filter(pk=last_year.pk).update(borrow_date=now - timedelta(days=366))
        self.borrow(status='cancelled')
        self.client.force_authenticate(self.librarian)
        chart = self.client.get('/api/book/dashboard-stats/').data['chart_data']
        self.assertEqual(len(chart), 12)
        self.assertEqual(chart[-1], {'name': f'T{this_month.borrow_date.month}/{now.year}', 'borrows': 1})
        self.assertEqual(sum(point['borrows'] for point in chart), 1)

    def test_available_cannot_exceed_total(self):
        self.client.force_authenticate(self.librarian)
        response = self.client.post(
            '/api/book/', {'title': 'Lỗi', 'author': 'A', 'total_copies': 1, 'available_copies': 9}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('available_copies', response.data)

    def test_new_book_starts_fully_available(self):
        self.client.force_authenticate(self.librarian)
        response = self.client.post(
            '/api/book/', {'title': 'Mới', 'author': 'A', 'total_copies': 7}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['available_copies'], 7)

    def test_changing_total_keeps_lent_copies(self):
        Book.objects.filter(pk=self.book.pk).update(available_copies=3)  # 2 bản đang cho mượn
        self.client.force_authenticate(self.librarian)
        url = f'/api/book/{self.book.id}/'
        self.assertEqual(self.client.patch(url, {'total_copies': 10}, format='json').data['available_copies'], 8)
        self.assertEqual(self.client.patch(url, {'total_copies': 1}, format='json').status_code, 400)

    def test_delete_blocked_while_borrowed_and_keeps_history(self):
        record = self.borrow()
        self.client.force_authenticate(self.librarian)
        url = f'/api/book/{self.book.id}/'
        self.assertEqual(self.client.delete(url).status_code, 400)

        BorrowRecord.objects.filter(pk=record.pk).update(status='returned')
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertTrue(BorrowRecord.objects.filter(pk=record.pk).exists())


class BookAdminTest(TestCase):
    def test_invalid_copies_show_form_error(self):
        boss = User.objects.create_superuser(username='boss', password='x', email='b@example.com')
        self.client.force_login(boss)
        self.client.raise_request_exception = False
        response = self.client.post('/admin/digilib_core/book/add/', {
            'title': 'A', 'author': 'B', 'total_copies': 1, 'available_copies': 5, 'active': 'on'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Số bản có sẵn')
