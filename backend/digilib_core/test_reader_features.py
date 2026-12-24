from .models import Book, BorrowRecord, Category, Favorite, Review, Tag
from .test_borrowing import BorrowingBase


class ReaderBase(BorrowingBase):
    def get(self, user, path):
        self.client.force_authenticate(user)
        return self.client.get(path)

    def titles(self, response):
        rows = response.data if isinstance(response.data, list) else response.data['results']
        return [row['title'] for row in rows]


class ReviewTest(ReaderBase):
    def review(self, user, **data):
        self.client.force_authenticate(user)
        return self.client.post('/api/review/', {'book_id': self.book.id, 'rating': 4, **data}, format='json')

    def test_only_people_who_got_the_book_can_review(self):
        self.assertEqual(self.review(None).status_code, 401)
        self.record('cancelled')
        self.record('pending')
        self.assertEqual(self.review(self.reader).status_code, 403)
        self.assertFalse(self.get(self.reader, f'/api/book/{self.book.id}/').data['can_review'])
        self.record('returned')
        self.assertEqual(self.review(self.reader).status_code, 201)

    def test_second_review_replaces_the_first(self):
        self.record('returned')
        self.review(self.reader, rating=2, comment='Chưa hay')
        self.review(self.reader, rating=5, comment='Đọc lại thấy hay')
        page = self.get(self.reader, f'/api/book/{self.book.id}/').data
        self.assertEqual((page['average_rating'], page['review_count']), (5.0, 1))
        self.assertEqual(page['my_review']['comment'], 'Đọc lại thấy hay')
        self.assertIsNone(self.get(self.other, f'/api/book/{self.book.id}/').data['my_review'])

    def test_average_is_not_distorted_by_loans(self):
        for user, rating in ((self.reader, 5), (self.other, 2)):
            for _ in range(3):
                self.record('returned', user=user)
            self.review(user, rating=rating)
        book = self.get(None, '/api/book/?ordering=popular').data['results'][0]
        self.assertEqual((book['average_rating'], book['review_count']), (3.5, 2))

    def test_bad_ratings(self):
        self.record('returned')
        for rating in (0, 6, 'abc', None, 4.5):
            with self.subTest(rating=rating):
                self.assertEqual(self.review(self.reader, rating=rating).status_code, 400)
        self.assertEqual(self.review(self.reader, book_id='abc').status_code, 404)

    def test_public_list_shows_no_contact_details(self):
        self.record('returned')
        self.review(self.reader, comment='Hay')
        row = self.get(None, f'/api/review/?book_id={self.book.id}').data['results'][0]
        self.assertEqual(set(row), {'id', 'reviewer_name', 'rating', 'comment', 'created_date', 'updated_date'})
        self.assertEqual(self.get(None, '/api/review/?book_id=abc').data['count'], 0)

    def test_delete_own_or_as_staff(self):
        for user, code in ((self.other, 404), (self.reader, 204), (self.librarian, 204)):
            review = Review.objects.create(user=self.reader, book=self.book, rating=1)
            self.client.force_authenticate(user)
            self.assertEqual(self.client.delete(f'/api/review/{review.id}/').status_code, code)
            Review.objects.all().delete()


class FavoriteTest(ReaderBase):
    def test_add_twice_then_remove(self):
        url = f'/api/book/{self.book.id}/favorite/'
        self.assertEqual(self.client.post(url).status_code, 401)
        self.client.force_authenticate(self.reader)
        self.assertEqual([self.client.post(url).status_code for _ in range(2)], [204, 204])
        self.assertEqual(self.titles(self.get(self.reader, '/api/book/favorites/')), ['Dế Mèn'])
        self.assertTrue(self.get(self.reader, f'/api/book/{self.book.id}/').data['is_favorite'])
        self.assertEqual(self.titles(self.get(self.other, '/api/book/favorites/')), [])
        self.assertFalse(self.get(None, '/api/book/').data['results'][0]['is_favorite'])
        self.client.force_authenticate(self.reader)
        self.client.delete(url)
        self.assertFalse(Favorite.objects.exists())


class DiscoveryTest(ReaderBase):
    def setUp(self):
        super().setUp()
        self.tag = Tag.objects.create(name='Kinh điển')
        self.category = Category.objects.create(name='Thiếu nhi')
        self.book.category = self.category
        self.book.save()
        self.book.tags.add(self.tag)
        Book.objects.create(title='Cùng tác giả', author='Tô Hoài')
        Book.objects.create(title='Cùng thể loại', author='A', category=self.category)
        Book.objects.create(title='Cùng tag', author='B').tags.add(self.tag, Tag.objects.create(name='Mới'))
        Book.objects.create(title='Không liên quan', author='C')
        Book.objects.create(title='Đã ẩn', author='Tô Hoài', active=False)

    def test_filter_by_tag(self):
        self.assertEqual(self.titles(self.get(None, '/api/book/?tag=Kinh điển')), ['Cùng tag', 'Dế Mèn'])
        self.assertEqual(self.titles(self.get(None, '/api/book/?tag=Không có')), [])

    def test_recommendations_follow_history(self):
        self.assertEqual(self.get(None, '/api/book/recommended/').status_code, 401)
        self.record('cancelled')
        self.assertEqual(self.titles(self.get(self.reader, '/api/book/recommended/')), [])
        self.record('returned')
        self.assertEqual(self.titles(self.get(self.reader, '/api/book/recommended/')),
                         ['Cùng tác giả', 'Cùng thể loại', 'Cùng tag'])

    def test_favorites_also_count_and_known_books_are_left_out(self):
        Favorite.objects.create(user=self.reader, book=self.book)
        BorrowRecord.objects.create(
            user=self.reader, book=Book.objects.get(title='Cùng tác giả'), status='borrowed',
            due_date=self.record('cancelled').due_date)
        self.assertEqual(self.titles(self.get(self.reader, '/api/book/recommended/')), ['Cùng thể loại', 'Cùng tag'])

    def test_book_list_query_count_does_not_grow(self):
        with self.assertNumQueries(3):  # đếm, sách, tag
            self.client.get('/api/book/')
