from ckeditor_uploader.fields import RichTextUploadingField
from cloudinary.models import CloudinaryField
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, F, CheckConstraint


class BaseModel(models.Model):
    active = models.BooleanField(default=True)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

class User(AbstractUser):
    ROLE_CHOICES = (
        ('reader', 'Độc giả'),
        ('librarian', 'Thủ thư'),
        ('admin', 'Admin'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='reader')
    phone = models.CharField(max_length=15, null=True, blank=True)
    avatar = CloudinaryField(null=True, blank=True)

    def __str__(self):
        return self.username

class LibraryPolicy(models.Model):
    """Quy định mượn sách, chỉ có một dòng. Lấy bằng LibraryPolicy.current()."""

    max_active_borrows = models.PositiveSmallIntegerField(
        'Số cuốn được giữ chỗ hoặc mượn cùng lúc', default=3,
        validators=[MinValueValidator(1), MaxValueValidator(50)])
    hold_hours = models.PositiveSmallIntegerField(
        'Số giờ giữ chỗ chờ đến nhận', default=24,
        validators=[MinValueValidator(1), MaxValueValidator(720)])
    loan_days = models.PositiveSmallIntegerField(
        'Số ngày được mượn', default=14,
        validators=[MinValueValidator(1), MaxValueValidator(365)])
    max_renewals = models.PositiveSmallIntegerField(
        'Số lần được gia hạn mỗi phiếu', default=2, validators=[MaxValueValidator(20)])
    renewal_days = models.PositiveSmallIntegerField(
        'Số ngày thêm mỗi lần gia hạn', default=7,
        validators=[MinValueValidator(1), MaxValueValidator(365)])
    fine_per_day = models.PositiveIntegerField(
        'Tiền phạt mỗi ngày trễ (đồng)', default=5000, validators=[MaxValueValidator(1_000_000)])
    max_unpaid_fines = models.PositiveIntegerField(
        'Nợ phạt quá số này thì tạm ngưng mượn (đồng)', default=50000,
        validators=[MaxValueValidator(100_000_000)])
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = 'Quy định mượn sách'

    def __str__(self):
        return 'Quy định mượn sách'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]

class Tag(BaseModel):
    name = models.CharField(max_length=255)

    def __str__(self):
        return self.name

class Category(BaseModel):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name

class Book(BaseModel):
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='books')
    description = RichTextUploadingField(null=True, blank=True)
    image = CloudinaryField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name='books')

    total_copies = models.IntegerField(default=1)
    available_copies = models.IntegerField(default=1)

    def __str__(self):
        return self.title

    def clean(self):
        if self.available_copies > self.total_copies:
            raise ValidationError({
                'available_copies': 'Số bản có sẵn tuyệt đối không được lớn hơn tổng số bản sách!'
            })
        if self.available_copies < 0 or self.total_copies < 0:
            raise ValidationError('Số lượng sách không được là số âm!')

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(available_copies__lte=F('total_copies')),
                name='check_available_lte_total'
            ),
            CheckConstraint(
                condition=Q(available_copies__gte=0) & Q(total_copies__gte=0),
                name='check_positive_copies'
            )
        ]

class BookCopy(models.Model):
    """Một cuốn sách cụ thể, dán tem QR ghi mã `code`. Book.total_copies là số cuốn còn ở trạng thái active."""

    CODE_PREFIX = 'DL'
    STATUS_CHOICES = (
        ('active', 'Đang dùng'),
        ('damaged', 'Hỏng'),
        ('lost', 'Mất'),
        ('removed', 'Đã thanh lý'),
    )

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='copies')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    note = models.CharField(max_length=255, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        verbose_name_plural = 'Book copies'

    def __str__(self):
        return f"{self.code} {self.book.title}"

    @property
    def code(self):
        return f'{self.CODE_PREFIX}{self.pk:06d}'

    @classmethod
    def id_from_code(cls, code):
        """Số trong mã tem, hoặc None nếu không phải mã của thư viện."""
        code = str(code or '').strip().upper()
        digits = code.removeprefix(cls.CODE_PREFIX)
        if code == digits or not (digits.isascii() and digits.isdigit()) or len(digits) > 15:
            return None
        return int(digits)


class BorrowRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Chờ nhận sách'),
        ('borrowed', 'Đang mượn'),
        ('returned', 'Đã trả'),
        ('overdue', 'Quá hạn'),
        ('cancelled', 'Đã hủy'),
        ('lost', 'Làm mất sách'),
    )
    ACTIVE_STATUSES = ('pending', 'borrowed', 'overdue')

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='borrow_records')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='borrow_records')

    borrow_date = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField()
    return_date = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='borrowed')
    note = models.TextField(null=True, blank=True)
    renewal_count = models.PositiveSmallIntegerField(default=0)
    # Cuốn cụ thể đã giao. Trống khi chưa giao, hoặc với phiếu có từ trước khi dán mã.
    copy = models.ForeignKey(BookCopy, on_delete=models.SET_NULL, null=True, blank=True, related_name='borrow_records')

    def __str__(self):
        return f"{self.user.username} mượn {self.book.title}"

class Fine(models.Model):
    """Một khoản phạt của một phiếu mượn. Tiền thu tại quầy, hệ thống chỉ ghi nhận."""

    REASON_CHOICES = (
        ('late', 'Trả trễ'),
        ('damaged', 'Làm hỏng sách'),
        ('lost', 'Làm mất sách'),
    )
    STATUS_CHOICES = (
        ('unpaid', 'Chưa đóng'),
        ('paid', 'Đã đóng'),
        ('waived', 'Được miễn'),
    )

    record = models.ForeignKey(BorrowRecord, on_delete=models.PROTECT, related_name='fines')
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='fines')
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    amount = models.PositiveIntegerField()
    note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unpaid')
    created_date = models.DateTimeField(auto_now_add=True)
    settled_date = models.DateTimeField(null=True, blank=True)
    settled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f"{self.user.username}: {self.get_reason_display()} {self.amount}đ"


class WaitlistEntry(models.Model):
    """Độc giả đặt trước một cuốn đang hết. Thứ tự trong hàng là thứ tự id."""

    STATUS_CHOICES = (
        ('waiting', 'Đang chờ'),
        ('offered', 'Đã được giữ sách'),
        ('cancelled', 'Đã hủy'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='waitlist')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='waitlist')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='waiting')
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        indexes = [models.Index(fields=['book', 'status'])]

    def __str__(self):
        return f"{self.user.username} chờ {self.book.title}"

    @property
    def position(self):
        return WaitlistEntry.objects.filter(book_id=self.book_id, status='waiting', id__lte=self.id).count()

class Review(models.Model):
    """Đánh giá của độc giả đã từng mượn sách. Mỗi người một đánh giá cho mỗi cuốn."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(max_length=1000, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_date', '-id']
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='one_review_per_reader')]

    def __str__(self):
        return f"{self.user.username} chấm {self.book.title} {self.rating} sao"


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='favorites')
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='one_favorite_per_reader')]

    def __str__(self):
        return f"{self.user.username} thích {self.book.title}"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return f"Thông báo cho {self.user.username}: {self.title}"


class Collection(BaseModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    cover_image = CloudinaryField(null=True, blank=True)
    curator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='curated_collections')
    books = models.ManyToManyField(Book, through='CollectionBook', related_name='collections')
    is_featured = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    @property
    def book_count(self):
        return self.collection_books.count()


class CollectionBook(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name='collection_books')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='collection_books')
    added_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['collection', 'book']
        ordering = ['-added_date']

    def __str__(self):
        return f"{self.collection.name} - {self.book.title}"