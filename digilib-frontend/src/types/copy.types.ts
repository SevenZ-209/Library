import type { BorrowRecord } from './book.types';

/** Một cuốn sách cụ thể, có mã riêng trên tem QR. */
export interface BookCopy {
  id: number;
  code: string;
  status: 'active' | 'damaged' | 'lost' | 'removed';
  note: string;
  created_date: string;
  /** Phiếu đang mượn cuốn này, null nếu đang ở kho. */
  loan: BorrowRecord | null;
}

export interface BookCopyDetail extends BookCopy {
  book_id: number;
  book_title: string;
  pending: BorrowRecord[];
  history: BorrowRecord[];
}

export const COPY_STATUS: Record<BookCopy['status'], string> = {
  active: 'Đang dùng',
  damaged: 'Hỏng',
  lost: 'Mất',
  removed: 'Đã thanh lý',
};
