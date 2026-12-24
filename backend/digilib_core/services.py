"""Nghiệp vụ dùng chung cho API và tác vụ nền.

Thứ tự khóa trong transaction: phiếu mượn, rồi sách, rồi người dùng. Giữ đúng thứ tự này để không khóa chéo nhau.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Case, Count, IntegerField, OuterRef, Q, Subquery, Sum, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Book, BookCopy, BorrowRecord, Fine, LibraryPolicy, Notification

LOCAL_TIME_ZONE = ZoneInfo(settings.CELERY_TIMEZONE)


def format_local(value, pattern='%d/%m/%Y'):
    return timezone.localtime(value, LOCAL_TIME_ZONE).strftime(pattern)


def notify(user, title, message, subject=None, body=None):
    """Tạo thông báo trên web; có subject thì gửi thêm email sau khi transaction ghi xong."""
    Notification.objects.create(user=user, title=title, message=message)

    if subject and user.email:
        transaction.on_commit(lambda: send_mail(
            subject=subject,
            message=f'''Chào {user.username},

{body or message}

Trân trọng,
Đội ngũ DigiLib
''',
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[user.email],
            fail_silently=True,
        ))


def overdue_records():
    return BorrowRecord.objects.filter(
        Q(status='overdue') | Q(status='borrowed', due_date__lt=timezone.now()))


def active_loans():
    return BorrowRecord.objects.filter(status__in=['borrowed', 'overdue'])


def free_copies(book):
    """Các cuốn còn dùng và không nằm trong phiếu đang mượn nào."""
    return book.copies.filter(status='active').exclude(pk__in=active_loans().filter(copy__isnull=False).values('copy'))


def sync_copies(book):
    """Cho số cuốn có mã khớp với tổng số bản. Gọi khi đã khóa sách."""
    missing = book.total_copies - book.copies.filter(status='active').count()
    if missing > 0:
        BookCopy.objects.bulk_create([BookCopy(book=book) for _ in range(missing)])
    elif missing < 0:
        surplus = list(free_copies(book).order_by('-id').values_list('pk', flat=True)[:-missing])
        BookCopy.objects.filter(pk__in=surplus).update(status='removed')


def set_copy_status(copy, status):
    """Thanh lý một cuốn đang ở kho, hoặc đưa cuốn đã mất, hỏng trở lại. Trả về lỗi, hoặc None nếu xong."""
    book = Book.objects.select_for_update().get(pk=copy.book_id)
    copy.refresh_from_db()
    if (copy.status == 'active') == (status == 'active'):
        copy.status = status
        copy.save(update_fields=['status'])
        return None

    if status == 'active':
        change = 1
    else:
        if active_loans().filter(copy=copy).exists():
            return 'Cuốn này đang cho mượn. Hãy nhận lại sách ở phiếu mượn trước.'
        if book.available_copies < 1:
            return 'Các bản trong kho đều đã được giữ chỗ, chưa bớt được cuốn nào.'
        change = -1

    copy.status = status
    copy.save(update_fields=['status'])
    book.total_copies += change
    book.available_copies += change
    book.save(update_fields=['total_copies', 'available_copies', 'updated_date'])
    offer_copies(book)
    return None


def format_money(amount):
    return f'{amount:,}đ'.replace(',', '.')


def late_fee(record, policy):
    """Tiền phạt nếu trả ngay lúc này: tính theo ngày trên lịch, trả trong ngày đến hạn thì không phạt."""
    if record.status not in ('borrowed', 'overdue'):
        return 0
    today = timezone.localdate(timezone=LOCAL_TIME_ZONE)
    due = timezone.localtime(record.due_date, LOCAL_TIME_ZONE).date()
    return max(0, (today - due).days) * policy.fine_per_day


def unpaid_fines(user):
    return user.fines.filter(status='unpaid').aggregate(total=Sum('amount'))['total'] or 0


def users_blocked_by_fines(policy):
    return Fine.objects.filter(status='unpaid').order_by().values('user').annotate(
        total=Sum('amount')).filter(total__gt=policy.max_unpaid_fines).values('user')


def take_back(record, condition, fee=0, note='', back_on_shelf=True):
    """Nhận lại sách hoặc ghi nhận mất sách, tạo các khoản phạt. Gọi trong transaction, sau khi đã khóa phiếu."""
    fines = []
    late = late_fee(record, LibraryPolicy.current())
    if late:
        fines.append(Fine(record=record, user=record.user, reason='late', amount=late,
                          note=f'Hạn trả {format_local(record.due_date)}'))
    if condition != 'good' and fee:
        fines.append(Fine(record=record, user=record.user, reason=condition, amount=fee, note=note))
    for fine in fines:
        fine.save()

    if condition == 'lost':
        record.status = 'lost'
    else:
        record.status = 'returned'
        record.return_date = timezone.now()
    record.save(update_fields=['status', 'return_date'])

    if condition == 'good' or (condition == 'damaged' and back_on_shelf):
        book = release_copy(record.book_id)
    else:
        # Bản này không còn cho mượn được: bớt khỏi tổng số, số bản có sẵn giữ nguyên.
        book = Book.objects.select_for_update().get(pk=record.book_id)
        book.total_copies -= 1
        book.save(update_fields=['total_copies', 'updated_date'])
        if record.copy_id:
            BookCopy.objects.filter(pk=record.copy_id).update(status=condition, note=note)
        sync_copies(book)

    if fines:
        total = sum(fine.amount for fine in fines)
        reasons = ', '.join(f'{fine.get_reason_display().lower()} {format_money(fine.amount)}' for fine in fines)
        notify(
            record.user,
            title='Bạn có khoản phạt mới',
            message=f'Cuốn "{book.title}": {reasons}. Tổng {format_money(total)}, vui lòng đóng tại quầy thư viện.',
            subject='[DigiLib] Thông báo tiền phạt',
        )
    return book, fines


def borrowing_block(user, policy, book):
    """Lý do người dùng chưa được mượn hoặc đặt trước cuốn này, hoặc None. Gọi sau khi đã khóa người dùng."""
    if overdue_records().filter(user=user).exists():
        return "Tài khoản của bạn đang có sách quá hạn. Vui lòng trả sách trước khi mượn thêm!"

    debt = unpaid_fines(user)
    if debt > policy.max_unpaid_fines:
        return f"Bạn còn nợ {format_money(debt)} tiền phạt. Vui lòng đóng tại quầy trước khi mượn thêm!"

    in_use = user.borrow_records.filter(status__in=['borrowed', 'pending']).count()
    in_use += user.waitlist.filter(status='waiting').exclude(book=book).count()
    if in_use >= policy.max_active_borrows:
        return (f"Bạn đã đạt giới hạn mượn (đang mượn, giữ chỗ hoặc đặt trước tối đa {policy.max_active_borrows} cuốn). "
                "Vui lòng trả hoặc hủy sách cũ!")
    return None


def reserve_copy(user, book, policy):
    """Giữ một bản cho người dùng. Gọi khi đã khóa sách và sách còn bản rảnh."""
    book.available_copies -= 1
    book.save(update_fields=['available_copies', 'updated_date'])
    return BorrowRecord.objects.create(
        user=user, book=book, status='pending',
        due_date=timezone.now() + timedelta(hours=policy.hold_hours))


def offer_copies(book):
    """Giữ các bản đang rảnh cho những người đầu hàng chờ. Gọi khi đã khóa sách."""
    if book.available_copies <= 0 or not book.active:
        return 0

    policy = LibraryPolicy.current()
    # Người đang có sách quá hạn hoặc nợ phạt nhiều vẫn giữ thứ tự nhưng tạm nhường lượt.
    entries = book.waitlist.select_related('user').filter(
        status='waiting', user__is_active=True
    ).exclude(user__in=overdue_records().values('user')).exclude(
        user__in=users_blocked_by_fines(policy)
    ).order_by('id')[:book.available_copies]

    offered = 0
    for entry in entries:
        record = reserve_copy(entry.user, book, policy)
        entry.status = 'offered'
        entry.save(update_fields=['status'])
        offered += 1
        until = format_local(record.due_date, '%H:%M %d/%m/%Y')
        notify(
            entry.user,
            title='Sách bạn đặt trước đã có',
            message=f'Cuốn "{book.title}" đã được giữ cho bạn. Vui lòng đến quầy nhận trước {until}.',
            subject='[DigiLib] Sách bạn đặt trước đã có',
            body=f'''Cuốn "{book.title}" bạn đặt trước đã có và đang được giữ cho bạn.
Vui lòng đến quầy nhận trước {until}. Quá giờ này, sách sẽ chuyển cho người kế tiếp.''',
        )
    return offered


def release_copy(book_id):
    """Trả một bản về kho rồi mời người đang chờ. Trả về sách sau khi cập nhật."""
    book = Book.objects.select_for_update().get(pk=book_id)
    book.available_copies += 1
    book.save(update_fields=['available_copies', 'updated_date'])
    offer_copies(book)
    return book


def cancel_reservation(record):
    """Hủy phiếu đang chờ và trả lại bản sách. Gọi trong transaction, sau khi đã khóa phiếu."""
    record.status = 'cancelled'
    record.save(update_fields=['status'])
    return release_copy(record.book_id)


# Phiếu đã thật sự giao sách, khác với giữ chỗ rồi hủy.
READ_STATUSES = ('borrowed', 'overdue', 'returned', 'lost')


def has_read(user, book):
    return user.is_authenticated and user.borrow_records.filter(book=book, status__in=READ_STATUSES).exists()


def recommend_books(user, books, limit=10):
    """Gợi ý sách giống những cuốn đã mượn hoặc yêu thích: cùng tác giả 3 điểm, cùng thể loại 2, mỗi tag chung 1.

    Chưa có lịch sử thì trả về rỗng.
    """
    borrowed = BorrowRecord.objects.filter(user=user).exclude(status='cancelled').values('book')
    known = Book.objects.filter(Q(pk__in=borrowed) | Q(favorites__user=user))
    authors = set(known.values_list('author', flat=True))
    categories = set(known.exclude(category=None).values_list('category', flat=True))
    tags = set(known.exclude(tags=None).values_list('tags', flat=True))
    if not authors:
        return books.none()

    shared_tags = Book.tags.through.objects.filter(
        book=OuterRef('pk'), tag__in=tags).order_by().values('book').annotate(total=Count('pk')).values('total')
    return books.exclude(pk__in=known.values('pk')).annotate(
        score=Case(When(author__in=authors, then=3), default=0)
        + Case(When(category__in=categories, then=2), default=0)
        + Coalesce(Subquery(shared_tags, output_field=IntegerField()), 0)
    ).filter(score__gt=0).order_by('-score', '-borrow_count', '-id')[:limit]
