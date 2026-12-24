from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .models import Book, BorrowRecord, LibraryPolicy, WaitlistEntry
from .services import cancel_reservation, format_local, format_money, notify, offer_copies


@shared_task
def check_overdue_books_and_notify():
    now = timezone.now()
    lent_records = BorrowRecord.objects.select_related('user', 'book').filter(status='borrowed')

    fine_per_day = LibraryPolicy.current().fine_per_day
    penalty = f' Mỗi ngày trễ bị phạt {format_money(fine_per_day)}.' if fine_per_day else ''

    overdue_count = 0
    for record in lent_records.filter(due_date__lt=now):
        # Chỉ đổi khi phiếu vẫn đang mượn, phòng khi thủ thư vừa duyệt trả.
        if not BorrowRecord.objects.filter(pk=record.pk, status='borrowed').update(status='overdue'):
            continue

        overdue_count += 1
        due = format_local(record.due_date)
        notify(
            record.user,
            title='Cảnh báo quá hạn trả sách',
            message=f'Cuốn sách "{record.book.title}" của bạn đã quá hạn trả ({due}). Vui lòng trả sách sớm nhất có thể.{penalty}',
            subject='[DigiLib] Cảnh báo quá hạn trả sách!',
            body=f'''Chúng tôi nhận thấy cuốn sách "{record.book.title}" bạn mượn vào ngày {format_local(record.borrow_date)} đã quá hạn trả (hạn trả: {due}).
Vui lòng mang sách đến trả tại thư viện trong thời gian sớm nhất.{penalty}''',
        )

    due_soon_count = 0
    for record in lent_records.filter(due_date__gte=now, due_date__lte=now + timedelta(days=1)):
        due_soon_count += 1
        due = format_local(record.due_date, '%d/%m/%Y %H:%M')
        notify(
            record.user,
            title='Sắp đến hạn trả sách',
            message=f'Cuốn sách "{record.book.title}" sẽ đến hạn trả lúc {due}.',
            subject='[DigiLib] Nhắc nhở sắp đến hạn trả sách!',
            body=f'''Chúng tôi xin nhắc bạn rằng cuốn sách "{record.book.title}" sẽ đến hạn trả lúc {due}.
Vui lòng sắp xếp thời gian trả sách đúng hạn.''',
        )

    return f"Processed {overdue_count} overdue and {due_soon_count} due soon records."


@shared_task
def expire_pending_reservations():
    """Hủy phiếu giữ chỗ quá hạn chưa đến nhận, trả bản sách về kho."""
    expired_ids = BorrowRecord.objects.filter(
        status='pending', due_date__lt=timezone.now()
    ).values_list('pk', flat=True)

    cancelled_count = 0
    for pk in list(expired_ids):
        with transaction.atomic():
            record = BorrowRecord.objects.select_for_update().filter(pk=pk, status='pending').first()
            if record is None:
                continue

            cancel_reservation(record)
            notify(
                record.user,
                title='Giữ chỗ đã hết hạn',
                message=f'Bạn chưa đến nhận cuốn "{record.book.title}" trước {format_local(record.due_date, "%H:%M %d/%m/%Y")} '
                        'nên phiếu giữ chỗ đã được hủy.',
            )
            cancelled_count += 1

    return f"Cancelled {cancelled_count} expired reservations."


@shared_task
def offer_waiting_books():
    """Quét sách còn bản rảnh mà vẫn có người chờ, ví dụ sau khi sửa số bản trong trang Admin."""
    waiting = WaitlistEntry.objects.filter(book=OuterRef('pk'), status='waiting')
    book_ids = Book.objects.filter(Exists(waiting), active=True, available_copies__gt=0).values_list('pk', flat=True)

    offered = 0
    for pk in list(book_ids):
        with transaction.atomic():
            offered += offer_copies(Book.objects.select_for_update().get(pk=pk))
    return f"Offered {offered} waiting books."
