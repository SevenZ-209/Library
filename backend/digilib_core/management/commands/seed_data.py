from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from faker import Faker
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
import random

from digilib_core.models import Category, Book, BorrowRecord, Tag

User = get_user_model()

# Tài khoản thử, mật khẩu đều là "1". Email dùng example.com để không gửi nhầm cho người thật.
TEST_ACCOUNTS = [
    ('khach_hang_test', 'reader'),   # có sẵn lịch sử mượn và sách quá hạn
    ('doc_gia_moi', 'reader'),       # chưa mượn gì, dùng để thử mượn sách
    ('thu_thu_test', 'librarian'),
    ('admin_test', 'admin'),
]


class Command(BaseCommand):
    help = 'Tự động sinh dữ liệu giả cho Database (Sách, Thể loại, Tag, Phiếu mượn)'

    def handle(self, *args, **kwargs):
        if not settings.DEBUG:
            raise CommandError('Lệnh này tạo tài khoản có mật khẩu yếu nên chỉ chạy được khi DEBUG=True.')

        fake = Faker('vi_VN')

        self.stdout.write('Đang tạo Thể loại (Categories)...')
        category_names = [
            'Khoa học máy tính', 'Lập trình Web', 'Trí tuệ nhân tạo',
            'Thiết kế Hệ thống', 'Cơ sở dữ liệu', 'Kiến trúc phần mềm'
        ]
        cat_objs = []
        for name in category_names:
            cat, created = Category.objects.get_or_create(name=name)
            cat_objs.append(cat)

        self.stdout.write('Đang tạo Tags...')
        tag_names = ['Sách mới', 'Bán chạy', 'Kinh điển', 'Tham khảo', 'Nổi bật']
        tag_objs = []
        for tag_name in tag_names:
            tag, _ = Tag.objects.get_or_create(name=tag_name)
            tag_objs.append(tag)

        self.stdout.write('Đang tạo 50 cuốn sách và gắn Tag ngẫu nhiên...')
        books = []
        for _ in range(50):
            total = random.randint(5, 20)
            book = Book.objects.create(
                title=fake.sentence(nb_words=6).replace('.', ''),
                author=fake.name(),
                category=random.choice(cat_objs),
                description=f"<p>{fake.paragraph(nb_sentences=5)}</p>",
                total_copies=total,
                available_copies=total,
            )

            random_tags = random.sample(tag_objs, k=random.randint(1, 3))
            book.tags.set(random_tags)

            books.append(book)

        self.stdout.write('Đang tạo 100 phiếu mượn...')

        accounts = {}
        for username, role in TEST_ACCOUNTS:
            is_admin = role == 'admin'
            user, _ = User.objects.update_or_create(
                username=username,
                defaults={'email': f'{username}@example.com', 'role': role, 'phone': '0123456789',
                          'is_active': True, 'is_staff': is_admin, 'is_superuser': is_admin}
            )
            user.set_password('1')
            user.save()
            accounts[username] = user
        test_user = accounts['khach_hang_test']

        statuses = ['returned', 'on_loan', 'on_loan']
        now = timezone.now()
        for _ in range(100):
            fake_borrow_date = now - timedelta(days=random.randint(1, 40))
            fake_due_date = fake_borrow_date + timedelta(days=14)
            current_status = random.choice(statuses)
            # Trạng thái phải khớp với hạn trả: đã qua hạn mới là quá hạn.
            if current_status != 'returned':
                current_status = 'overdue' if fake_due_date <= now else 'borrowed'
            book = random.choice(books)

            # Phiếu đang mượn/quá hạn phải trừ vào kho, nếu không duyệt trả sẽ vượt tổng số bản.
            if current_status != 'returned':
                if book.available_copies == 0:
                    current_status = 'returned'
                else:
                    book.available_copies -= 1
                    book.save(update_fields=['available_copies'])

            fake_return_date = None
            if current_status == 'returned':
                fake_return_date = min(now, fake_due_date - timedelta(days=random.randint(1, 5)))

            br = BorrowRecord.objects.create(
                user=test_user,
                book=book,
                due_date=fake_due_date,
                status=current_status,
                note=fake.sentence() if random.random() > 0.5 else ''
            )

            BorrowRecord.objects.filter(id=br.id).update(
                borrow_date=fake_borrow_date,
                return_date=fake_return_date
            )

        self.stdout.write(self.style.SUCCESS('🎉 HOÀN TẤT! Đã gán Tag thành công cho toàn bộ Sách.'))