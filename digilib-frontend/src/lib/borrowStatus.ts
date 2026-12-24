import type { BorrowRecord, Fine } from '@/types/book.types';

type BadgeVariant = 'success' | 'error' | 'secondary' | 'warning' | 'default';

export const BORROW_STATUS: Record<BorrowRecord['status'], { label: string; variant: BadgeVariant }> = {
  pending: { label: 'Chờ nhận', variant: 'secondary' },
  borrowed: { label: 'Đang mượn', variant: 'warning' },
  overdue: { label: 'Quá hạn', variant: 'error' },
  returned: { label: 'Đã trả', variant: 'success' },
  lost: { label: 'Làm mất', variant: 'error' },
  cancelled: { label: 'Đã hủy', variant: 'secondary' },
};

export const FINE_REASON: Record<Fine['reason'], string> = {
  late: 'Trả trễ',
  damaged: 'Làm hỏng sách',
  lost: 'Làm mất sách',
};

export const FINE_STATUS: Record<Fine['status'], { label: string; variant: BadgeVariant }> = {
  unpaid: { label: 'Chưa đóng', variant: 'error' },
  paid: { label: 'Đã đóng', variant: 'success' },
  waived: { label: 'Được miễn', variant: 'secondary' },
};
