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

class BorrowRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Chờ nhận sách'),
        ('borrowed', 'Đang mượn'),
        ('returned', 'Đã trả'),
        ('overdue', 'Quá hạn'),
        ('cancelled', 'Đã hủy'),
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

    def __str__(self):
        return f"{self.user.username} mượn {self.book.title}"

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