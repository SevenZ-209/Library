from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Book, BorrowRecord, Category, Collection, Fine, Tag, User


class ManagementBase(TestCase):
    def setUp(self):
        self.client = APIClient(raise_request_exception=False)
        self.reader = User.objects.create_user(username='reader', password='x', email='doc@example.com')
        self.librarian = User.objects.create_user(username='librarian', password='x', role='librarian')
        self.admin = User.objects.create_user(username='sep', password='x', role='admin')

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(path, data, format='json')


class NameListTest(ManagementBase):
    def test_rename_and_delete_are_for_staff(self):
        for model, path in ((Category, 'category'), (Tag, 'tag')):
            with self.subTest(path=path):
                item = model.objects.create(name='Cũ')
                url = f'/api/{path}/{item.id}/'
                self.assertEqual(self.call(self.reader, 'patch', url, {'name': 'X'}).status_code, 403)
                self.assertEqual(self.call(self.reader, 'delete', url).status_code, 403)
                self.assertEqual(self.call(self.librarian, 'patch', url, {'name': 'Mới'}).data['name'], 'Mới')
                self.assertEqual(self.call(self.librarian, 'delete', url).status_code, 204)

    def test_names_stay_unique(self):
        for path in ('category', 'tag'):
            with self.subTest(path=path):
                self.assertEqual(self.call(self.librarian, 'post', f'/api/{path}/', {'name': 'Hay'}).status_code, 201)
                self.assertEqual(self.call(self.librarian, 'post', f'/api/{path}/', {'name': 'Hay'}).status_code, 400)

    def test_category_with_books_cannot_be_deleted(self):
        category = Category.objects.create(name='Văn')
        book = Book.objects.create(title='A', author='B', category=category)
        refused = self.call(self.librarian, 'delete', f'/api/category/{category.id}/')
        self.assertEqual(refused.status_code, 400)
        self.assertIn('1 đầu sách', refused.data['detail'])
        book.active = False
        book.save()
        self.assertEqual(self.call(self.librarian, 'delete', f'/api/category/{category.id}/').status_code, 204)

    def test_tag_counts_and_book_tags(self):
        hay, moi = Tag.objects.create(name='Hay'), Tag.objects.create(name='Mới')
        book = Book.objects.create(title='A', author='B')
        url = f'/api/book/{book.id}/'
        self.call(self.librarian, 'patch', url, {'tags': [hay.id, moi.id]})
        self.assertEqual([t['book_count'] for t in self.client.get('/api/tag/').data], [1, 1])
        self.call(self.librarian, 'patch', url, {'tags': []})
        self.assertEqual(self.client.get(url).data['tags'], [])


class CollectionDeleteTest(ManagementBase):
    def test_delete_hides_the_collection_but_keeps_books(self):
        book = Book.objects.create(title='A', author='B')
        collection = Collection.objects.create(name='Hè', curator=self.librarian, is_featured=True)
        collection.collection_books.create(book=book)
        url = f'/api/collection/{collection.id}/'
        self.assertEqual(self.call(self.reader, 'delete', url).status_code, 403)
        self.assertEqual(self.call(self.librarian, 'delete', url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get('/api/collection/featured/').data, [])
        self.assertTrue(Book.objects.filter(pk=book.pk, active=True).exists())


class UserManagementTest(ManagementBase):
    def test_only_admin_can_list_and_edit(self):
        for user, code in ((None, 401), (self.reader, 403), (self.librarian, 403), (self.admin, 200)):
            self.assertEqual(self.call(user, 'get', '/api/user/').status_code, code)
            self.assertEqual(self.call(user, 'patch', f'/api/user/{self.reader.id}/', {'phone': '1'}).status_code, code)

    def test_totals_are_not_multiplied(self):
        book = Book.objects.create(title='A', author='B')
        records = [BorrowRecord.objects.create(user=self.reader, book=book, status=s, due_date=timezone.now())
                   for s in ('borrowed', 'overdue', 'returned')]
        for record in records:
            Fine.objects.create(record=record, user=self.reader, reason='late', amount=1000)
        row = self.call(self.admin, 'get', '/api/user/?q=doc@').data['results'][0]
        self.assertEqual((row['borrowed_count'], row['unpaid_fines']), (2, 3000))
        self.assertNotIn('password', row)

    def test_filters(self):
        self.reader.is_active = False
        self.reader.save()

        def names(query):
            return [u['username'] for u in self.call(self.admin, 'get', f'/api/user/?{query}').data['results']]

        self.assertEqual(names('role=librarian'), ['librarian'])
        self.assertEqual(names('is_active=false'), ['reader'])

    def test_change_role_and_lock(self):
        url = f'/api/user/{self.reader.id}/'
        self.assertEqual(self.call(self.admin, 'patch', url, {'role': 'librarian'}).data['role'], 'librarian')
        self.assertEqual(self.call(self.admin, 'patch', url, {'role': 'trùm'}).status_code, 400)
        self.call(self.admin, 'patch', url, {'is_active': False})
        self.client.force_authenticate(None)
        login = self.client.post('/api/token/', {'username': 'reader', 'password': 'x'})
        self.assertEqual(login.status_code, 401)

    def test_admin_cannot_lock_or_demote_self_or_touch_superuser(self):
        me = f'/api/user/{self.admin.id}/'
        self.assertEqual(self.call(self.admin, 'patch', me, {'is_active': False}).status_code, 400)
        self.assertEqual(self.call(self.admin, 'patch', me, {'role': 'reader'}).status_code, 400)
        self.assertEqual(self.call(self.admin, 'patch', me, {'phone': '0900'}).status_code, 200)
        boss = User.objects.create_superuser(username='boss', password='x', email='b@example.com')
        self.assertEqual(self.call(self.admin, 'patch', f'/api/user/{boss.id}/', {'email': 'x@x.vn'}).status_code, 400)

    def test_username_and_password_are_not_editable_here(self):
        self.call(self.admin, 'patch', f'/api/user/{self.reader.id}/', {'username': 'khac', 'password': 'y'})
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.username, 'reader')
        self.assertTrue(self.reader.check_password('x'))

    def test_signup_still_works_and_cannot_pick_a_role(self):
        self.client.force_authenticate(None)
        response = self.client.post(
            '/api/user/', {'username': 'moi', 'password': 'Doc-Sach-2026', 'role': 'admin'}, format='json')
        self.assertEqual((response.status_code, response.data['role']), (201, 'reader'))
