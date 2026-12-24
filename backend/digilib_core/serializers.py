from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import translation
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from . import services
from .models import (
    Category, Book, BorrowRecord, User, Tag, Notification, Collection, CollectionBook, LibraryPolicy,
    WaitlistEntry, Fine, BookCopy, Review,
)


class LibraryPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = LibraryPolicy
        exclude = ['id']


class CategorySerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'book_count']

class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ['id', 'title', 'author', 'category', 'description', 'image', 'total_copies', 'available_copies', 'tags']

    def validate(self, attrs):
        book = self.instance
        total = attrs.get('total_copies', book.total_copies if book else 1)

        if total < 0:
            raise ValidationError({'total_copies': 'Tổng số bản không được là số âm.'})

        if 'available_copies' in attrs:
            available = attrs['available_copies']
            if available < 0:
                raise ValidationError({'available_copies': 'Số bản có sẵn không được là số âm.'})
            if available > total:
                raise ValidationError({'available_copies': 'Số bản có sẵn không được lớn hơn tổng số bản sách.'})
        else:
            # Không gửi số bản có sẵn: giữ nguyên số bản đang cho mượn.
            lent = book.total_copies - book.available_copies if book else 0
            available = total - lent
            if available < 0:
                raise ValidationError({
                    'total_copies': f'Đang có {lent} bản được giữ chỗ hoặc cho mượn, tổng số bản không được nhỏ hơn.'
                })

        attrs['available_copies'] = available
        return attrs

class BookDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.ReadOnlyField(source='category.name')

    tags = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field='name'
    )

    waiting_count = serializers.IntegerField(read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    review_count = serializers.IntegerField(read_only=True)
    is_favorite = serializers.BooleanField(read_only=True)

    class Meta:
        model = Book
        fields = [
            'id', 'title', 'author',
            'category', 'category_name',
            'description', 'image','tags',
            'total_copies', 'available_copies', 'waiting_count',
            'average_rating', 'review_count', 'is_favorite',
            'created_date', 'updated_date'
        ]

class ReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ['id', 'reviewer_name', 'rating', 'comment', 'created_date', 'updated_date']

    def get_reviewer_name(self, obj):
        return f'{obj.user.last_name} {obj.user.first_name}'.strip() or obj.user.username


class BookPageSerializer(BookDetailSerializer):
    """Trang chi tiết sách: thêm phần của riêng người đang xem."""

    can_review = serializers.SerializerMethodField()
    my_review = serializers.SerializerMethodField()

    class Meta(BookDetailSerializer.Meta):
        fields = BookDetailSerializer.Meta.fields + ['can_review', 'my_review']

    def get_can_review(self, obj):
        return services.has_read(self.context['request'].user, obj)

    def get_my_review(self, obj):
        user = self.context['request'].user
        review = obj.reviews.select_related('user').filter(user=user).first() if user.is_authenticated else None
        return ReviewSerializer(review).data if review else None


class BorrowRecordSerializer(serializers.ModelSerializer):
    borrower_name = serializers.ReadOnlyField(source='user.username')
    borrower_phone = serializers.ReadOnlyField(source='user.phone')
    book_title = serializers.ReadOnlyField(source='book.title')
    book_id = serializers.ReadOnlyField(source='book.id')
    book_image = serializers.SerializerMethodField()
    renewals_left = serializers.SerializerMethodField()
    late_fee = serializers.SerializerMethodField()
    copy_code = serializers.ReadOnlyField(source='copy.code', default=None)

    class Meta:
        model = BorrowRecord
        fields = [
            'id', 'book_id', 'borrower_name', 'borrower_phone', 'book_title',
            'borrow_date', 'due_date', 'return_date',
            'status', 'note', 'book_image', 'renewal_count', 'renewals_left',
            'late_fee', 'copy_code'
        ]

    @property
    def policy(self):
        # Dùng chung một lần đọc cho cả danh sách phiếu.
        if 'policy' not in self.context:
            self.context['policy'] = LibraryPolicy.current()
        return self.context['policy']

    def get_late_fee(self, obj):
        return services.late_fee(obj, self.policy)

    def get_renewals_left(self, obj):
        if obj.status != 'borrowed':
            return 0
        return max(0, self.policy.max_renewals - obj.renewal_count)

    def get_book_image(self, obj):
        if obj.book.image:
            return obj.book.image.url
        return None

class BookCopySerializer(serializers.ModelSerializer):
    code = serializers.ReadOnlyField()
    loan = serializers.SerializerMethodField()

    class Meta:
        model = BookCopy
        fields = ['id', 'code', 'status', 'note', 'created_date', 'loan']
        read_only_fields = ['created_date']

    def get_loan(self, obj):
        # Danh sách cuốn nạp sẵn `loans` để không truy vấn từng cuốn.
        loans = getattr(obj, 'loans', None)
        if loans is None:
            loans = obj.borrow_records.select_related('user', 'book', 'copy').filter(status__in=['borrowed', 'overdue'])
        loan = next(iter(loans), None)
        return BorrowRecordSerializer(loan, context=self.context).data if loan else None


class BookCopyDetailSerializer(BookCopySerializer):
    """Kết quả quét mã: cuốn sách, ai đang giữ, ai đang chờ nhận và lịch sử của cuốn đó."""

    book_id = serializers.ReadOnlyField()
    book_title = serializers.ReadOnlyField(source='book.title')
    pending = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()

    class Meta(BookCopySerializer.Meta):
        fields = BookCopySerializer.Meta.fields + ['book_id', 'book_title', 'pending', 'history']

    def get_pending(self, obj):
        records = obj.book.borrow_records.select_related('user', 'book', 'copy').filter(status='pending').order_by('id')
        return BorrowRecordSerializer(records, many=True, context=self.context).data

    def get_history(self, obj):
        records = obj.borrow_records.select_related('user', 'book', 'copy').exclude(
            status__in=['borrowed', 'overdue']).order_by('-id')[:20]
        return BorrowRecordSerializer(records, many=True, context=self.context).data


class ReturnBookSerializer(serializers.Serializer):
    condition = serializers.ChoiceField(choices=['good', 'damaged', 'lost'], default='good')
    fee = serializers.IntegerField(min_value=0, max_value=100_000_000, required=False)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)
    back_on_shelf = serializers.BooleanField(default=True)

    def validate(self, attrs):
        if attrs['condition'] != 'good' and 'fee' not in attrs:
            raise ValidationError({'fee': 'Vui lòng nhập số tiền đền bù, hoặc 0 nếu miễn.'})
        return attrs


class FineSerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    book_title = serializers.ReadOnlyField(source='record.book.title')
    settled_by_name = serializers.ReadOnlyField(source='settled_by.username')

    class Meta:
        model = Fine
        fields = [
            'id', 'record_id', 'username', 'book_title', 'reason', 'amount', 'note',
            'status', 'created_date', 'settled_date', 'settled_by_name'
        ]


class WaitlistEntrySerializer(serializers.ModelSerializer):
    username = serializers.ReadOnlyField(source='user.username')
    book_title = serializers.ReadOnlyField(source='book.title')
    book_image = serializers.SerializerMethodField()
    position = serializers.ReadOnlyField()

    class Meta:
        model = WaitlistEntry
        fields = ['id', 'book_id', 'book_title', 'book_image', 'username', 'position', 'created_date']

    def get_book_image(self, obj):
        return obj.book.image.url if obj.book.image else None


class PublicBorrowHistorySerializer(serializers.ModelSerializer):
    """Lịch sử mượn cho người xem bất kỳ: không lộ tên và số điện thoại độc giả."""

    class Meta:
        model = BorrowRecord
        fields = ['id', 'borrow_date', 'due_date', 'return_date', 'status']


def check_password_strength(password, user=None):
    # Giao diện dùng tiếng Việt nên lấy bản dịch có sẵn của Django cho các câu báo lỗi
    with translation.override('vi'):
        try:
            validate_password(password, user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'email', 'password', 'phone', 'avatar', 'role']
        extra_kwargs = {
            'password': {'write_only': True},
            'role': {'read_only': True},
            'email': {'required': False}
        }

    def validate_password(self, value):
        check_password_strength(value)
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.avatar:
            data['avatar'] = instance.avatar.url
        return data

    def update(self, instance, validated_data):
        keys = set(validated_data.keys())
        allowed_keys = {'first_name', 'last_name', 'email', 'phone', 'avatar'}
        if keys - allowed_keys:
            raise ValidationError({'error': 'Có trường dữ liệu không hợp lệ không được phép sửa!'})

        return super().update(instance, validated_data)

    def create(self, validated_data):
        password = validated_data.pop('password', None)

        instance = self.Meta.model(**validated_data)

        if password is not None:
            instance.set_password(password)

        instance.is_active = True
        instance.save()
        return instance

class ManagedUserSerializer(serializers.ModelSerializer):
    """Người dùng trong trang quản lý của admin."""

    borrowed_count = serializers.IntegerField(read_only=True)
    unpaid_fines = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email', 'phone', 'role', 'is_active',
            'date_joined', 'borrowed_count', 'unpaid_fines'
        ]
        read_only_fields = ['username', 'date_joined']

    def validate(self, attrs):
        editor = self.context['request'].user
        if self.instance.is_superuser and not editor.is_superuser:
            raise ValidationError({'detail': 'Tài khoản này chỉ sửa được trong Django Admin.'})
        if self.instance.pk == editor.pk and not {'role', 'is_active'}.isdisjoint(attrs):
            raise ValidationError({'detail': 'Bạn không thể tự đổi vai trò hoặc tự khóa tài khoản của mình.'})
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)


class TagSerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Tag
        fields = ['id', 'name', 'book_count']

    def validate_name(self, value):
        same_name = Tag.objects.filter(name__iexact=value)
        if self.instance:
            same_name = same_name.exclude(pk=self.instance.pk)
        if same_name.exists():
            raise ValidationError('Đã có tag này.')
        return value


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'is_read', 'created_date']


class CollectionBookSerializer(serializers.ModelSerializer):
    book_id = serializers.ReadOnlyField(source='book.id')
    title = serializers.ReadOnlyField(source='book.title')
    author = serializers.ReadOnlyField(source='book.author')
    image = serializers.SerializerMethodField()

    class Meta:
        model = CollectionBook
        fields = ['id', 'book_id', 'title', 'author', 'image', 'added_date']

    def get_image(self, obj):
        if obj.book.image:
            return obj.book.image.url
        return None


class CollectionSerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)
    curator_name = serializers.ReadOnlyField(source='curator.username')

    class Meta:
        model = Collection
        fields = [
            'id', 'name', 'description', 'cover_image',
            'book_count', 'curator', 'curator_name',
            'is_featured', 'created_date', 'updated_date'
        ]

        extra_kwargs = {
            'curator': {'write_only': True, 'required': False}
        }

class CollectionDetailSerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)
    curator_name = serializers.ReadOnlyField(source='curator.username')
    books = serializers.SerializerMethodField()

    class Meta:
        model = Collection
        fields = [
            'id', 'name', 'description', 'cover_image',
            'book_count', 'curator_name', 'is_featured',
            'books', 'created_date', 'updated_date'
        ]

    def get_books(self, obj):
        collection_books = obj.collection_books.select_related('book').all()
        return CollectionBookSerializer(collection_books, many=True).data