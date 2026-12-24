import { useCallback, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { Pagination } from '@/components/ui/Pagination';
import { Stars } from '@/components/ui/Stars';
import { formatDate, getErrorMessage, getTotalPages } from '@/lib/utils';
import { reviewService } from '@/services/review.service';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import type { BookPage, Review } from '@/types/book.types';

interface BookReviewsProps {
  book: BookPage;
  /** Gọi sau khi thêm, sửa, xóa để trang tải lại điểm trung bình. */
  onChanged: () => Promise<void>;
}

export function BookReviews({ book, onChanged }: BookReviewsProps) {
  const { addToast } = useUIStore();
  const role = useAuthStore((state) => state.user?.role);
  const isStaff = role === 'admin' || role === 'librarian';
  const [reviews, setReviews] = useState<Review[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [rating, setRating] = useState(book.my_review?.rating ?? 0);
  const [comment, setComment] = useState(book.my_review?.comment ?? '');
  const [isSaving, setIsSaving] = useState(false);

  const fetchReviews = useCallback(async () => {
    try {
      const data = await reviewService.getReviews(book.id, page);
      setReviews(data.results);
      setTotalPages(getTotalPages(data.count));
    } catch (err) {
      if ((err as { response?: { status?: number } }).response?.status === 404 && page > 1) setPage(page - 1);
    }
  }, [book.id, page]);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews]);

  const run = async (action: () => Promise<unknown>, success: string) => {
    setIsSaving(true);
    try {
      await action();
      addToast(success, 'success');
      await Promise.all([fetchReviews(), onChanged()]);
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
    } finally {
      setIsSaving(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    run(() => reviewService.save(book.id, rating, comment.trim()), 'Cảm ơn bạn đã đánh giá');
  };

  const handleRemove = async (review: Review) => {
    if (!window.confirm('Xóa đánh giá này?')) return;
    await run(() => reviewService.remove(review.id), 'Đã xóa đánh giá');
    if (review.id === book.my_review?.id) {
      setRating(0);
      setComment('');
    }
  };

  if (!book.can_review && reviews.length === 0) return null;

  return (
    <section className="mb-20 max-w-3xl">
      <h3 className="text-3xl font-headline font-bold text-on-surface tracking-tight mb-6">Đánh giá của độc giả</h3>

      {book.can_review && (
        <form onSubmit={handleSubmit} className="mb-8 bg-surface-container-low rounded-2xl p-6 space-y-4">
          <fieldset>
            <legend className="font-semibold mb-1">{book.my_review ? 'Sửa đánh giá của bạn' : 'Bạn thấy cuốn này thế nào?'}</legend>
            <div className="flex">
              {[1, 2, 3, 4, 5].map((value) => (
                <label key={value} className="cursor-pointer px-1 text-3xl leading-none rounded focus-within:ring-2 focus-within:ring-primary">
                  <input
                    type="radio"
                    name="rating"
                    className="sr-only"
                    aria-label={`${value} sao`}
                    checked={rating === value}
                    onChange={() => setRating(value)}
                  />
                  <span aria-hidden="true" className={value <= rating ? 'text-amber-500' : 'text-outline-variant'}>★</span>
                </label>
              ))}
            </div>
          </fieldset>
          <textarea
            aria-label="Nhận xét"
            rows={3}
            maxLength={1000}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Nhận xét của bạn (không bắt buộc)"
            className="w-full px-4 py-3 bg-surface rounded-lg focus:ring-2 focus:ring-primary outline-none"
          />
          <div className="flex gap-3">
            <Button type="submit" isLoading={isSaving} disabled={rating === 0}>{book.my_review ? 'Lưu thay đổi' : 'Gửi đánh giá'}</Button>
            {book.my_review && (
              <Button type="button" variant="ghost" className="text-error" disabled={isSaving} onClick={() => handleRemove(book.my_review!)}>
                Xóa
              </Button>
            )}
          </div>
        </form>
      )}

      <ul className="divide-y divide-outline-variant/20">
        {reviews.map((review) => (
          <li key={review.id} className="py-5">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="font-semibold">{review.reviewer_name}</span>
              <Stars value={review.rating} />
              <span className="text-sm text-on-surface-variant">{formatDate(review.updated_date)}</span>
              {isStaff && (
                <Button size="sm" variant="ghost" className="text-error ml-auto" disabled={isSaving} onClick={() => handleRemove(review)}>
                  Xóa
                </Button>
              )}
            </div>
            {review.comment && <p className="mt-2 text-on-surface-variant whitespace-pre-line break-words">{review.comment}</p>}
          </li>
        ))}
      </ul>
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </section>
  );
}
