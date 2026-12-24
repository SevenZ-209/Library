from datetime import timedelta
from zoneinfo import ZoneInfo

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import BorrowRecord, Notification

LOCAL_TIME_ZONE = ZoneInfo(settings.CELERY_TIMEZONE)


def format_local(value, pattern='%d/%m/%Y'):
    return timezone.localtime(value, LOCAL_TIME_ZONE).strftime(pattern)


def notify(record, title, message, subject, body):
    Notification.objects.create(user=record.user, title=title, message=message)

    if record.user.email:
        send_mail(
            subject=subject,
            message=f'''Chào {record.user.username},

{body}

Trân trọng,
Đội ngũ DigiLib
''',
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[record.user.email],
            fail_silently=True,
        )


@shared_task
def check_overdue_books_and_notify():
    now = timezone.now()
    lent_records = BorrowRecord.objects.select_related('user', 'book').filter(status='borrowed')

    overdue_count = 0
    for record in lent_records.filter(due_date__lt=now):
        # Chỉ đổi khi phiếu vẫn đang mượn, phòng khi thủ thư vừa duyệt trả.
        if not BorrowRecord.objects.filter(pk=record.pk, status='borrowed').update(status='overdue'):
            continue

        overdue_count += 1
        due = format_local(record.due_date)
        notify(
            record,
            title='Cảnh báo quá hạn trả sách',
            message=f'Cuốn sách "{record.book.title}" của bạn đã quá hạn trả ({due}). Vui lòng trả sách sớm nhất có thể.',
            subject='[DigiLib] Cảnh báo quá hạn trả sách!',
            body=f'''Chúng tôi nhận thấy cuốn sách "{record.book.title}" bạn mượn vào ngày {format_local(record.borrow_date)} đã quá hạn trả (hạn trả: {due}).
Vui lòng mang sách đến trả tại thư viện trong thời gian sớm nhất để tránh bị phạt.''',
        )

    due_soon_count = 0
    for record in lent_records.filter(due_date__gte=now, due_date__lte=now + timedelta(days=1)):
        due_soon_count += 1
        due = format_local(record.due_date, '%d/%m/%Y %H:%M')
        notify(
            record,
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

            record.cancel_reservation()
            Notification.objects.create(
                user=record.user,
                title='Giữ chỗ đã hết hạn',
                message=f'Bạn chưa đến nhận cuốn "{record.book.title}" trước {format_local(record.due_date, "%H:%M %d/%m/%Y")} '
                        'nên phiếu giữ chỗ đã được hủy.'
            )
            cancelled_count += 1

    return f"Cancelled {cancelled_count} expired reservations."
