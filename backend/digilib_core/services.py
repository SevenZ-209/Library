"""Nghiệp vụ dùng chung cho API và tác vụ nền.

Thứ tự khóa trong transaction: phiếu mượn, rồi sách, rồi người dùng. Giữ đúng thứ tự này để không khóa chéo nhau.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Book, BorrowRecord, LibraryPolicy, Notification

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


def borrowing_block(user, policy, book):
    """Lý do người dùng chưa được mượn hoặc đặt trước cuốn này, hoặc None. Gọi sau khi đã khóa người dùng."""
    if overdue_records().filter(user=user).exists():
        return "Tài khoản của bạn đang có sách quá hạn. Vui lòng trả sách trước khi mượn thêm!"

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

    # Người đang có sách quá hạn vẫn giữ thứ tự nhưng tạm nhường lượt.
    entries = book.waitlist.select_related('user').filter(
        status='waiting', user__is_active=True
    ).exclude(user__in=overdue_records().values('user')).order_by('id')[:book.available_copies]

    policy = LibraryPolicy.current()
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
