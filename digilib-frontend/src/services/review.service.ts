import { api } from './api';
import type { PaginatedResponse, Review } from '@/types/book.types';

export const reviewService = {
  async getReviews(bookId: number, page: number): Promise<PaginatedResponse<Review>> {
    const response = await api.get<PaginatedResponse<Review>>('/api/review/', { params: { book_id: bookId, page } });
    return response.data;
  },

  /** Viết mới hoặc sửa đánh giá đã có của mình. */
  async save(bookId: number, rating: number, comment: string): Promise<Review> {
    const response = await api.post<Review>('/api/review/', { book_id: bookId, rating, comment });
    return response.data;
  },

  async remove(reviewId: number): Promise<void> {
    await api.delete(`/api/review/${reviewId}/`);
  },
};
