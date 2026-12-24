export interface Book {
  id: number;
  title: string;
  author: string;
  category: number;
  category_name: string;
  description: string;
  image: string | null;
  tags: string[];
  total_copies: number;
  available_copies: number;
  waiting_count: number;
  /** null khi chưa có đánh giá nào. */
  average_rating: number | null;
  review_count: number;
  is_favorite: boolean;
  created_date: string;
  updated_date: string;
}

export interface Review {
  id: number;
  reviewer_name: string;
  rating: number;
  comment: string;
  created_date: string;
  updated_date: string;
}

/** Trang chi tiết: thêm phần của riêng người đang xem. */
export interface BookPage extends Book {
  can_review: boolean;
  my_review: Review | null;
}

export interface Category {
  id: number;
  name: string;
  book_count?: number;
}

export type Tag = Category;

export interface BorrowRecord {
  id: number;
  borrower_name: string;
  borrower_phone: string;
  book_title: string;
  borrow_date: string;
  due_date: string;
  return_date: string | null;
  status: 'pending' | 'borrowed' | 'returned' | 'overdue' | 'cancelled' | 'lost';
  note: string | null;
  book_id: number;
  book_image?: string | null;
  renewal_count: number;
  renewals_left: number;
  /** Tiền phạt trễ hạn nếu trả ngay bây giờ. */
  late_fee: number;
  /** Mã cuốn đã giao, null nếu chưa giao hoặc phiếu cũ. */
  copy_code: string | null;
}

export interface Fine {
  id: number;
  record_id: number;
  username: string;
  book_title: string;
  reason: 'late' | 'damaged' | 'lost';
  amount: number;
  note: string;
  status: 'unpaid' | 'paid' | 'waived';
  created_date: string;
  settled_date: string | null;
  settled_by_name?: string;
}

/** Một lượt đặt trước đang chờ sách về. */
export interface WaitlistEntry {
  id: number;
  book_id: number;
  book_title: string;
  book_image: string | null;
  username: string;
  position: number;
  created_date: string;
}

/** Bản công khai của lịch sử mượn: API không trả tên và số điện thoại độc giả. */
export type PublicBorrowRecord = Pick<
  BorrowRecord,
  'id' | 'borrow_date' | 'due_date' | 'return_date' | 'status'
>;

export interface DashboardStats {
  total_books: number;
  borrowed_books: number;
  overdue_books: number;
  active_users?: number;
  unpaid_fines?: number;
  chart_data?: { name: string; borrows: number }[];
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
