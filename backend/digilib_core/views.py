import logging
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Avg, Count, Exists, IntegerField, OuterRef, Prefetch, Q, Subquery, Sum
from django.db.models.functions import Coalesce, ExtractMonth, ExtractYear
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import viewsets, generics, permissions, status, parsers, mixins
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError

from digilib_core import paginators, serializers, services
from digilib_core.models import (
    Category, Book, User, Tag, BorrowRecord, Collection, CollectionBook, LibraryPolicy,
    WaitlistEntry, Fine, BookCopy, Review, Favorite,
)
from digilib_core.permissions import IsAdmin, IsLibrarianOrAdmin
from digilib_core.serializers import BorrowRecordSerializer, CollectionSerializer
from digilib_core.throttles import PasswordResetThrottle

logger = logging.getLogger(__name__)


def index(request):
    return HttpResponse("Hello, world. You're at the polls index.")

class LibraryPolicyView(APIView):
    """Ai cũng xem được quy định mượn, chỉ admin được sửa."""

    def get_permissions(self):
        return [IsAdmin()] if self.request.method == 'PATCH' else [permissions.AllowAny()]

    def get(self, request):
        return Response(serializers.LibraryPolicySerializer(LibraryPolicy.current()).data)

    def patch(self, request):
        s = serializers.LibraryPolicySerializer(LibraryPolicy.current(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)


def count_of(query, group_by, value=None):
    """Đếm (hoặc cộng) theo nhóm bằng truy vấn con, để ghép nhiều con số mà không nhân dòng."""
    totals = query.filter(**{group_by: OuterRef('pk')}).order_by().values(group_by).annotate(
        total=Sum(value) if value else Count('pk', distinct=True))
    return Coalesce(Subquery(totals.values('total'), output_field=IntegerField()), 0)


class NamedListView(viewsets.ViewSet, generics.ListAPIView, generics.CreateAPIView):
    """Danh sách tên dùng để phân loại sách: ai cũng xem được, thủ thư và admin được sửa."""

    def get_permissions(self):
        return [permissions.AllowAny()] if self.action == 'list' else [IsLibrarianOrAdmin()]

    def partial_update(self, request, pk=None):
        s = self.get_serializer(self.get_object(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    def destroy(self, request, pk=None):
        self.get_object().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoryView(NamedListView):
    serializer_class = serializers.CategorySerializer

    def get_queryset(self):
        return Category.objects.annotate(book_count=count_of(Book.objects.filter(active=True), 'category')).order_by('id')

    def destroy(self, request, pk=None):
        category = self.get_object()
        if category.book_count:
            return Response(
                {'detail': f'Còn {category.book_count} đầu sách thuộc thể loại này. Hãy chuyển sách sang thể loại khác trước.'},
                status=status.HTTP_400_BAD_REQUEST)
        category.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TagView(NamedListView):
    serializer_class = serializers.TagSerializer

    def get_queryset(self):
        return Tag.objects.annotate(book_count=count_of(Book.objects.filter(active=True), 'tags')).order_by('id')


class BookView(viewsets.ViewSet, generics.ListAPIView, generics.RetrieveAPIView, generics.DestroyAPIView):
    queryset = Book.objects.select_related('category').filter(active=True).order_by('-id')
    pagination_class = paginators.BookPagination

    ORDERING_FIELDS = {'id', 'title', 'author', 'created_date', 'available_copies'}

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return serializers.BookPageSerializer
        if self.action in ['list', 'favorites', 'recommended']:
            return serializers.BookDetailSerializer
        return serializers.BookSerializer

    def get_permissions(self):
        if self.action in ['create', 'partial_update', 'destroy', 'get_dashboard_stats', 'copies']:
            return [IsLibrarianOrAdmin()]

        if self.action in ['list', 'retrieve', 'get_borrow_history']:
            return [permissions.AllowAny()]

        return [permissions.IsAuthenticated()]

    @transaction.atomic
    def create(self, request):
        serializer = serializers.BookSerializer(data=request.data)
        if serializer.is_valid():
            services.sync_copies(serializer.save())
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @transaction.atomic
    def partial_update(self, request, pk=None):
        book = get_object_or_404(Book.objects.select_for_update(), pk=pk, active=True)

        serializer = self.get_serializer(book, data=request.data, partial=True)

        if serializer.is_valid():
            book = serializer.save()
            services.sync_copies(book)
            services.offer_copies(book)
            return Response(serializer.data, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        book = get_object_or_404(Book.objects.select_for_update(), pk=kwargs['pk'], active=True)

        if book.borrow_records.filter(status__in=BorrowRecord.ACTIVE_STATUSES).exists():
            return Response(
                {'detail': 'Sách đang có người giữ chỗ hoặc mượn, chưa thể xóa.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Ẩn sách thay vì xóa hẳn để không mất lịch sử mượn của độc giả.
        book.active = False
        book.save(update_fields=['active', 'updated_date'])
        for entry in book.waitlist.select_related('user').filter(status='waiting'):
            entry.status = 'cancelled'
            entry.save(update_fields=['status'])
            services.notify(
                entry.user, title='Đặt trước đã hủy',
                message=f'Thư viện không còn cho mượn cuốn "{book.title}" nên lượt đặt trước của bạn đã hủy.')
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_queryset(self):
        user = self.request.user
        ratings = Review.objects.filter(book=OuterRef('pk')).order_by().values('book').annotate(average=Avg('rating'))
        query = self.queryset.prefetch_related('tags').annotate(
            waiting_count=count_of(WaitlistEntry.objects.filter(status='waiting'), 'book'),
            review_count=count_of(Review.objects.all(), 'book'),
            average_rating=Subquery(ratings.values('average')),
            is_favorite=Exists(Favorite.objects.filter(book=OuterRef('pk'), user_id=user.pk or 0)),
        )

        q= self.request.query_params.get('q')

        if q:
            query = query.filter(Q(title__icontains=q) | Q(author__icontains=q))

        cate_id = self.request.query_params.get('category_id')
        if cate_id and cate_id.isdecimal():
            query = query.filter(category_id=cate_id)

        tag = self.request.query_params.get('tag')
        if tag:
            query = query.filter(pk__in=Book.objects.filter(tags__name=tag).values('pk'))

        is_available = self.request.query_params.get('is_available')
        if is_available and is_available.lower() == 'true':
            query = query.filter(available_copies__gt=0)

        author = self.request.query_params.get('author')
        if author:
            query = query.filter(author__icontains=author)

        order_by = self.request.query_params.get('ordering')
        if order_by == 'popular':
            query = query.annotate(
                borrow_count=count_of(BorrowRecord.objects.all(), 'book')).order_by('-borrow_count', '-id')
        elif order_by and order_by.removeprefix('-') in self.ORDERING_FIELDS:
            query = query.order_by(order_by, '-id')

        return query

    @action(methods=['get'], url_path='borrow-history', detail=True)
    def get_borrow_history(self, request, pk=None):
        book = self.get_object()
        history = book.borrow_records.select_related('user', 'book', 'copy').order_by('-borrow_date', '-id')

        if IsLibrarianOrAdmin().has_permission(request, self):
            serializer = serializers.BorrowRecordSerializer(history, many=True)
        else:
            history = history.exclude(status__in=['pending', 'cancelled'])
            serializer = serializers.PublicBorrowHistorySerializer(history, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(methods=['post', 'delete'], detail=True)
    def favorite(self, request, pk=None):
        book = get_object_or_404(Book, pk=pk, active=True)
        if request.method == 'POST':
            Favorite.objects.get_or_create(user=request.user, book=book)
        else:
            Favorite.objects.filter(user=request.user, book=book).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(methods=['get'], detail=False)
    def favorites(self, request):
        query = self.get_queryset().filter(favorites__user=request.user).order_by('-favorites__id')
        page = self.paginate_queryset(query)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(methods=['get'], detail=False)
    def recommended(self, request):
        books = self.get_queryset().annotate(borrow_count=count_of(BorrowRecord.objects.all(), 'book'))
        return Response(self.get_serializer(services.recommend_books(request.user, books), many=True).data)

    @action(methods=['get'], detail=True)
    @transaction.atomic
    def copies(self, request, pk=None):
        """Từng cuốn của đầu sách này và ai đang giữ."""
        book = get_object_or_404(Book.objects.select_for_update(), pk=pk, active=True)
        # Sách nhập từ file dữ liệu hoặc sửa trong Django Admin chưa có mã: tạo bù ở đây.
        services.sync_copies(book)
        copies = book.copies.prefetch_related(Prefetch(
            'borrow_records', queryset=services.active_loans().select_related('user', 'book', 'copy'), to_attr='loans'))
        return Response(serializers.BookCopySerializer(copies, many=True).data)

    @action(methods=['get'], url_path='dashboard-stats', detail=False)
    def get_dashboard_stats(self, request):
        total_books = Book.objects.filter(active=True).count()
        borrowed_books = BorrowRecord.objects.filter(status='borrowed').count()
        overdue_books = BorrowRecord.objects.filter(status='overdue').count()
        active_users = User.objects.filter(is_active=True, role='reader').count()
        # 12 tháng gần nhất, tháng không có lượt mượn vẫn hiện với giá trị 0.
        now = timezone.now()
        months = [
            divmod(now.year * 12 + now.month - 1 - offset, 12)
            for offset in range(11, -1, -1)
        ]
        first_year, first_month = months[0]
        monthly_stats = BorrowRecord.objects.filter(
            borrow_date__gte=datetime(first_year, first_month + 1, 1, tzinfo=dt_timezone.utc)
        ).exclude(
            status__in=['pending', 'cancelled']
        ).annotate(
            year=ExtractYear('borrow_date'), month=ExtractMonth('borrow_date')
        ).values('year', 'month').annotate(borrows=Count('id')).order_by()
        borrows = {(stat['year'], stat['month']): stat['borrows'] for stat in monthly_stats}

        chart_data = [
            {'name': f'T{month + 1}/{year}', 'borrows': borrows.get((year, month + 1), 0)}
            for year, month in months
        ]

        return Response({
            'total_books': total_books,
            'borrowed_books': borrowed_books,
            'overdue_books': overdue_books,
            'active_users': active_users,
            'unpaid_fines': Fine.objects.filter(status='unpaid').aggregate(total=Sum('amount'))['total'] or 0,
            'chart_data': chart_data
        }, status=status.HTTP_200_OK)

class UserView(viewsets.ViewSet, generics.CreateAPIView):
    queryset = User.objects.filter(is_active=True)
    serializer_class = serializers.UserSerializer
    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]
    pagination_class = paginators.BookPagination

    def get_permissions(self):
        if self.action in ['list', 'partial_update']:
            return [IsAdmin()]
        return super().get_permissions()

    def managed_users(self):
        return User.objects.annotate(
            borrowed_count=count_of(BorrowRecord.objects.filter(status__in=['borrowed', 'overdue']), 'user'),
            unpaid_fines=count_of(Fine.objects.filter(status='unpaid'), 'user', value='amount'),
        ).order_by('-id')

    def list(self, request):
        query = self.managed_users()
        q = request.query_params.get('q', '').strip()
        if q:
            query = query.filter(
                Q(username__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
                | Q(first_name__icontains=q) | Q(last_name__icontains=q))
        role = request.query_params.get('role')
        if role in dict(User.ROLE_CHOICES):
            query = query.filter(role=role)
        if request.query_params.get('is_active') in ('true', 'false'):
            query = query.filter(is_active=request.query_params['is_active'] == 'true')

        page = self.paginate_queryset(query)
        return self.get_paginated_response(serializers.ManagedUserSerializer(page, many=True).data)

    def partial_update(self, request, pk=None):
        user = get_object_or_404(self.managed_users(), pk=pk)
        s = serializers.ManagedUserSerializer(user, data=request.data, partial=True, context={'request': request})
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)

    @action(methods=['get', 'patch'], url_path='current-user', detail=False,
            permission_classes=[permissions.IsAuthenticated])
    def get_current_user(self, request):
        user = request.user
        if request.method.__eq__('PATCH'):
            s = serializers.UserSerializer(user, data=request.data, partial=True)
            s.is_valid(raise_exception=True)
            s.save()

        return Response(serializers.UserSerializer(user).data, status=status.HTTP_200_OK)

    @action(methods=['post'], url_path='password-reset', detail=False,
            permission_classes=[permissions.AllowAny], throttle_classes=[PasswordResetThrottle])
    def request_password_reset(self, request):
        s = serializers.PasswordResetRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)

        for user in User.objects.filter(email__iexact=s.validated_data['email'], is_active=True):
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password/{uid}/{token}"
            try:
                send_mail(
                    subject='[DigiLib] Đặt lại mật khẩu',
                    message=f"""Chào {user.username},

Bạn vừa yêu cầu đặt lại mật khẩu DigiLib. Mở liên kết dưới đây để đặt mật khẩu mới:

{link}

Nếu bạn không yêu cầu, hãy bỏ qua email này, mật khẩu hiện tại vẫn giữ nguyên.

Trân trọng,
Đội ngũ DigiLib
""",
                    from_email=settings.EMAIL_HOST_USER,
                    recipient_list=[user.email],
                )
            except Exception:
                logger.exception('Không gửi được email đặt lại mật khẩu cho user %s', user.pk)

        # Luôn trả lời giống nhau để không lộ email nào đã đăng ký.
        return Response(
            {'detail': 'Nếu email này đã đăng ký, bạn sẽ nhận được liên kết đặt lại mật khẩu.'},
            status=status.HTTP_200_OK
        )

    @action(methods=['post'], url_path='password-reset/confirm', detail=False,
            permission_classes=[permissions.AllowAny])
    def confirm_password_reset(self, request):
        s = serializers.PasswordResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)

        try:
            pk = urlsafe_base64_decode(s.validated_data['uid']).decode()
            user = User.objects.get(pk=pk, is_active=True)
        except (ValueError, OverflowError, User.DoesNotExist):
            user = None

        if user is None or not default_token_generator.check_token(user, s.validated_data['token']):
            return Response(
                {'detail': 'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            serializers.check_password_strength(s.validated_data['new_password'], user)
        except ValidationError as error:
            return Response({'new_password': error.detail}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(s.validated_data['new_password'])
        user.save(update_fields=['password'])
        return Response({'detail': 'Đã đặt lại mật khẩu. Bạn có thể đăng nhập ngay.'}, status=status.HTTP_200_OK)

def lock_book(book_id):
    """Khóa sách để giữ chỗ hoặc xếp hàng, hoặc None nếu không có."""
    try:
        return Book.objects.select_for_update().get(pk=book_id, active=True)
    except (Book.DoesNotExist, ValueError, TypeError):
        return None


class ReviewViewSet(viewsets.ViewSet, generics.ListAPIView):
    """Đánh giá sách. Người từng mượn mới được viết; thủ thư xóa được đánh giá không phù hợp."""

    serializer_class = serializers.ReviewSerializer
    pagination_class = paginators.BookPagination

    def get_permissions(self):
        return [permissions.AllowAny()] if self.action == 'list' else [permissions.IsAuthenticated()]

    def get_queryset(self):
        book_id = self.request.query_params.get('book_id', '')
        if not book_id.isdecimal():
            return Review.objects.none()
        return Review.objects.select_related('user').filter(book_id=book_id, book__active=True)

    def create(self, request):
        """Viết mới, hoặc sửa đánh giá đã có của chính mình."""
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            book = Book.objects.get(pk=request.data.get('book_id'), active=True)
        except (Book.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Sách không tồn tại."}, status=status.HTTP_404_NOT_FOUND)
        if not services.has_read(request.user, book):
            return Response({"detail": "Bạn cần mượn cuốn này trước khi đánh giá."}, status=status.HTTP_403_FORBIDDEN)

        review, _ = Review.objects.update_or_create(
            user=request.user, book=book,
            defaults={'rating': s.validated_data['rating'], 'comment': s.validated_data.get('comment', '')})
        return Response(self.get_serializer(review).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        reviews = Review.objects.all()
        if request.user.role not in ['librarian', 'admin']:
            reviews = reviews.filter(user=request.user)
        get_object_or_404(reviews, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BookCopyViewSet(viewsets.ViewSet):
    """Tra và sửa một cuốn cụ thể theo mã trên tem QR."""

    permission_classes = [IsLibrarianOrAdmin]

    def get_copy(self, code):
        return get_object_or_404(BookCopy.objects.select_related('book'), pk=BookCopy.id_from_code(code))

    def retrieve(self, request, pk=None):
        return Response(serializers.BookCopyDetailSerializer(self.get_copy(pk)).data)

    @transaction.atomic
    def partial_update(self, request, pk=None):
        copy = self.get_copy(pk)
        s = serializers.BookCopySerializer(copy, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        if 'status' in s.validated_data:
            error = services.set_copy_status(copy, s.validated_data['status'])
            if error:
                return Response({'detail': error}, status=status.HTTP_400_BAD_REQUEST)
        if 'note' in s.validated_data:
            copy.note = s.validated_data['note']
            copy.save(update_fields=['note'])
        return Response(serializers.BookCopySerializer(copy).data)


class BorrowRecordViewSet(viewsets.ViewSet, generics.ListAPIView, generics.RetrieveAPIView):
    queryset = BorrowRecord.objects.all()
    serializer_class = BorrowRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = paginators.BookPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return BorrowRecord.objects.none()
        user = self.request.user
        if user.is_authenticated:
            query = BorrowRecord.objects.select_related('user', 'book', 'copy').order_by('-id')
            if user.role not in ['librarian', 'admin']:
                query = query.filter(user=user)
            return self.filter_records(query)
        return BorrowRecord.objects.none()

    def filter_records(self, query):
        record_status = self.request.query_params.get('status')
        if record_status in dict(BorrowRecord.STATUS_CHOICES):
            query = query.filter(status=record_status)

        q = self.request.query_params.get('q', '').strip()
        if q:
            condition = Q(user__username__icontains=q) | Q(book__title__icontains=q)
            record_id = q.removeprefix('#')
            if record_id.isdecimal():
                condition |= Q(id=int(record_id))
            copy_id = BookCopy.id_from_code(q)
            if copy_id:
                condition |= Q(copy_id=copy_id)
            query = query.filter(condition)

        return query

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        book = lock_book(request.data.get('book_id'))
        if book is None:
            return Response({"detail": "Sách không tồn tại."}, status=status.HTTP_404_NOT_FOUND)

        # Khóa dòng user để hai yêu cầu gửi cùng lúc không vượt giới hạn mượn.
        user = User.objects.select_for_update().get(pk=request.user.pk)
        policy = LibraryPolicy.current()

        blocked = services.borrowing_block(user, policy, book)
        if blocked:
            return Response({"detail": blocked}, status=status.HTTP_403_FORBIDDEN)

        if book.available_copies <= 0:
            return Response({"detail": "Sách này đã hết bản có sẵn để mượn."}, status=status.HTTP_400_BAD_REQUEST)

        if user.borrow_records.filter(book=book, status__in=BorrowRecord.ACTIVE_STATUSES).exists():
            return Response({"detail": "Bạn đang mượn hoặc đã đặt giữ chỗ cuốn sách này rồi."},
                            status=status.HTTP_400_BAD_REQUEST)

        record = services.reserve_copy(user, book, policy)
        user.waitlist.filter(book=book, status='waiting').update(status='offered')

        serializer = self.get_serializer(record)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='confirm-pickup', permission_classes=[IsLibrarianOrAdmin])
    @transaction.atomic
    def confirm_pickup(self, request, pk=None):
        try:
            record = BorrowRecord.objects.select_for_update().get(pk=pk)
        except BorrowRecord.DoesNotExist:
            return Response({"detail": "Không tìm thấy phiếu mượn."}, status=status.HTTP_404_NOT_FOUND)

        if record.status != 'pending':
            return Response(
                {"detail": "Phiếu này không ở trạng thái chờ nhận sách (pending)."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if request.data.get('copy_code'):
            # Khóa sách để một cuốn không bị giao cho hai phiếu cùng lúc.
            book = Book.objects.select_for_update().get(pk=record.book_id)
            copy = services.free_copies(book).filter(pk=BookCopy.id_from_code(request.data['copy_code'])).first()
            if copy is None:
                return Response(
                    {"detail": "Mã này không phải một cuốn đang rảnh của sách trong phiếu. Vui lòng kiểm tra lại tem."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            record.copy = copy

        record.status = 'borrowed'

        record.due_date = timezone.now() + timedelta(days=LibraryPolicy.current().loan_days)
        record.save()

        return Response({
            "detail": "Xác nhận giao sách thành công. Độc giả chính thức bắt đầu mượn sách.",
            "new_due_date": record.due_date,
            "status": record.status
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='return', permission_classes=[IsLibrarianOrAdmin])
    @transaction.atomic
    def return_book(self, request, pk=None):
        try:
            record = BorrowRecord.objects.select_for_update().get(pk=pk)
        except BorrowRecord.DoesNotExist:
            return Response({"detail": "Không tìm thấy phiếu mượn."}, status=status.HTTP_404_NOT_FOUND)

        if record.status == 'returned':
            return Response({"detail": "Sách này đã được duyệt trả trước đó rồi."}, status=status.HTTP_400_BAD_REQUEST)

        if record.status not in ['borrowed', 'overdue']:
            return Response(
                {"detail": "Chỉ duyệt trả được phiếu đang mượn hoặc quá hạn."},
                status=status.HTTP_400_BAD_REQUEST
            )

        s = serializers.ReturnBookSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        book, fines = services.take_back(record, **s.validated_data)

        return Response({
            "detail": "Đã ghi nhận mất sách." if record.status == 'lost' else "Đã duyệt trả sách thành công.",
            "book_available_copies": book.available_copies,
            "fines": serializers.FineSerializer(fines, many=True).data
        }, status=status.HTTP_200_OK)

    def lock_visible_record(self, pk):
        """Khóa một phiếu mà người gọi được phép thao tác, hoặc None: độc giả chỉ đụng được phiếu của mình."""
        records = BorrowRecord.objects.select_for_update()
        if self.request.user.role not in ['librarian', 'admin']:
            records = records.filter(user=self.request.user)
        try:
            return records.get(pk=pk)
        except (BorrowRecord.DoesNotExist, ValueError):
            return None

    @action(detail=True, methods=['post'], url_path='renew')
    @transaction.atomic
    def renew(self, request, pk=None):
        record = self.lock_visible_record(pk)
        if record is None:
            return Response({"detail": "Không tìm thấy phiếu mượn."}, status=status.HTTP_404_NOT_FOUND)

        policy = LibraryPolicy.current()
        error = None
        if record.status == 'overdue' or (record.status == 'borrowed' and record.due_date < timezone.now()):
            error = "Sách đã quá hạn nên không gia hạn được. Vui lòng mang sách đến trả."
        elif record.status != 'borrowed':
            error = "Chỉ gia hạn được sách đang mượn."
        elif record.renewal_count >= policy.max_renewals:
            error = f"Phiếu này đã dùng hết {policy.max_renewals} lần gia hạn."
        elif WaitlistEntry.objects.filter(book_id=record.book_id, status='waiting').exists():
            error = "Đang có độc giả khác chờ cuốn này nên chưa gia hạn được."
        if error:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)

        record.due_date += timedelta(days=policy.renewal_days)
        record.renewal_count += 1
        record.save(update_fields=['due_date', 'renewal_count'])
        return Response(self.get_serializer(record).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='cancel')
    @transaction.atomic
    def cancel(self, request, pk=None):
        record = self.lock_visible_record(pk)
        if record is None:
            return Response({"detail": "Không tìm thấy phiếu mượn."}, status=status.HTTP_404_NOT_FOUND)

        if record.status != 'pending':
            return Response(
                {"detail": "Chỉ hủy được phiếu đang chờ nhận sách."},
                status=status.HTTP_400_BAD_REQUEST
            )

        services.cancel_reservation(record)
        return Response({"detail": "Đã hủy giữ chỗ.", "status": record.status}, status=status.HTTP_200_OK)

class FineViewSet(viewsets.ViewSet, generics.ListAPIView):
    """Tiền phạt. Độc giả chỉ xem của mình; thủ thư ghi nhận đã đóng hoặc miễn."""

    serializer_class = serializers.FineSerializer
    pagination_class = paginators.BookPagination

    def get_permissions(self):
        return [permissions.IsAuthenticated()] if self.action == 'list' else [IsLibrarianOrAdmin()]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Fine.objects.none()
        query = Fine.objects.select_related('user', 'record__book', 'settled_by')
        if self.request.user.role not in ['librarian', 'admin']:
            query = query.filter(user=self.request.user)

        fine_status = self.request.query_params.get('status')
        if fine_status in dict(Fine.STATUS_CHOICES):
            query = query.filter(status=fine_status)
        q = self.request.query_params.get('q', '').strip()
        if q:
            query = query.filter(Q(user__username__icontains=q) | Q(record__book__title__icontains=q))
        return query

    def settle(self, pk, new_status):
        fine = get_object_or_404(Fine, pk=pk)
        settled = Fine.objects.filter(pk=fine.pk, status='unpaid').update(
            status=new_status, settled_date=timezone.now(), settled_by=self.request.user)
        if not settled:
            return Response({"detail": "Khoản phạt này đã được xử lý trước đó."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(self.get_queryset().get(pk=fine.pk)).data)

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        return self.settle(pk, 'paid')

    @action(detail=True, methods=['post'])
    def waive(self, request, pk=None):
        return self.settle(pk, 'waived')


class WaitlistViewSet(viewsets.ViewSet, generics.ListAPIView):
    """Đặt trước sách đang hết. Độc giả chỉ thấy lượt của mình, thủ thư thấy tất cả."""

    serializer_class = serializers.WaitlistEntrySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = paginators.BookPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return WaitlistEntry.objects.none()
        query = WaitlistEntry.objects.select_related('user', 'book').filter(status='waiting')
        if self.request.user.role not in ['librarian', 'admin']:
            query = query.filter(user=self.request.user)
        book_id = self.request.query_params.get('book_id')
        if book_id and book_id.isdecimal():
            query = query.filter(book_id=book_id)
        return query

    @transaction.atomic
    def create(self, request):
        book = lock_book(request.data.get('book_id'))
        if book is None:
            return Response({"detail": "Sách không tồn tại."}, status=status.HTTP_404_NOT_FOUND)

        user = User.objects.select_for_update().get(pk=request.user.pk)
        if book.available_copies > 0:
            error = "Sách đang còn, bạn có thể mượn ngay."
        elif user.borrow_records.filter(book=book, status__in=BorrowRecord.ACTIVE_STATUSES).exists():
            error = "Bạn đang mượn hoặc đã giữ chỗ cuốn sách này rồi."
        elif user.waitlist.filter(book=book, status='waiting').exists():
            error = "Bạn đã đặt trước cuốn sách này rồi."
        else:
            error = None
        if error:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)

        blocked = services.borrowing_block(user, LibraryPolicy.current(), book)
        if blocked:
            return Response({"detail": blocked}, status=status.HTTP_403_FORBIDDEN)

        entry = WaitlistEntry.objects.create(user=user, book=book)
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        # Chỉ hủy khi còn chờ, phòng khi vừa có sách và lượt này đã được giữ chỗ.
        entry = get_object_or_404(self.get_queryset(), pk=pk)
        if not WaitlistEntry.objects.filter(pk=entry.pk, status='waiting').update(status='cancelled'):
            return Response({"detail": "Sách vừa được giữ cho bạn, hãy hủy ở phiếu giữ chỗ."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationViewSet(viewsets.ViewSet, generics.ListAPIView):
    serializer_class = serializers.NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.request.user.notifications.all()

    @action(detail=False, methods=['post'], url_path='mark-all-read')
    def mark_all_read(self, request):
        unread_notifications = request.user.notifications.filter(is_read=False)
        updated_count = unread_notifications.update(is_read=True)
        return Response({"detail": f"Đã đánh dấu đọc {updated_count} thông báo."}, status=status.HTTP_200_OK)


class CollectionViewSet(mixins.CreateModelMixin, viewsets.ViewSet, generics.ListAPIView, generics.RetrieveAPIView):
    queryset = Collection.objects.filter(active=True).order_by('-created_date')
    serializer_class = serializers.CollectionSerializer
    pagination_class = paginators.BookPagination

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return serializers.CollectionDetailSerializer
        return serializers.CollectionSerializer

    def perform_create(self, serializer):
        serializer.save(curator=self.request.user)

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy', 'add_book', 'remove_book']:
            return [IsLibrarianOrAdmin()]
        return [permissions.AllowAny()]

    def get_queryset(self):
        query = self.queryset

        q = self.request.query_params.get('q')
        if q:
            query = query.filter(name__icontains=q)

        return query

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.updated_date = timezone.now()
        instance.save(update_fields=['updated_date'])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def destroy(self, request, pk=None):
        # Ẩn thay vì xóa hẳn, giống sách. Sách trong bộ sưu tập không bị ảnh hưởng.
        collection = self.get_object()
        collection.active = False
        collection.save(update_fields=['active', 'updated_date'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(methods=['get'], url_path='featured', detail=False)
    def featured(self, request):
        featured = self.queryset.filter(is_featured=True)[:5]
        serializer = CollectionSerializer(featured, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(methods=['post'], url_path='add-book', detail=True)
    def add_book(self, request, pk=None):
        collection = self.get_object()
        book_id = request.data.get('book_id')

        if not book_id:
            return Response({'detail': 'book_id là bắt buộc.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            book = Book.objects.get(id=book_id, active=True)
        except Book.DoesNotExist:
            return Response({'detail': 'Sách không tồn tại.'}, status=status.HTTP_404_NOT_FOUND)

        collection_book, created = CollectionBook.objects.get_or_create(
            collection=collection,
            book=book
        )

        if not created:
            return Response({'detail': 'Sách đã có trong bộ sưu tập.'}, status=status.HTTP_400_BAD_REQUEST)

        return Response({'detail': 'Đã thêm sách vào bộ sưu tập.'}, status=status.HTTP_201_CREATED)

    @action(methods=['post'], url_path='remove-book', detail=True)
    def remove_book(self, request, pk=None):
        collection = self.get_object()
        book_id = request.data.get('book_id')

        if not book_id:
            return Response({'detail': 'book_id là bắt buộc.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            collection_book = CollectionBook.objects.get(collection=collection, book_id=book_id)
            collection_book.delete()
            return Response({'detail': 'Đã xóa sách khỏi bộ sưu tập.'}, status=status.HTTP_200_OK)
        except CollectionBook.DoesNotExist:
            return Response({'detail': 'Sách không có trong bộ sưu tập.'}, status=status.HTTP_404_NOT_FOUND)

    def create(self, request):
        serializer = CollectionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(curator=serializer.validated_data.get('curator') or request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def partial_update(self, request, pk=None):
        collection = self.get_object()
        serializer = CollectionSerializer(collection, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)