import { api } from './api';
import type { Book, BorrowRecord, PaginatedResponse, PublicBorrowRecord, DashboardStats } from '@/types/book.types';

export const bookService = {
  async getBooks(params?: {
    q?: string;
    category_id?: number;
    is_available?: boolean;
    author?: string;
    ordering?: string;
    page?: number;
  }): Promise<PaginatedResponse<Book>> {
    const response = await api.get<PaginatedResponse<Book>>('/api/book/', { params });
    return response.data;
  },

  async getBook(id: number): Promise<Book> {
    const response = await api.get<Book>(`/api/book/${id}/`);
    return response.data;
  },

  async getBorrowHistory(bookId: number): Promise<PublicBorrowRecord[]> {
    const response = await api.get<PublicBorrowRecord[] | { results: PublicBorrowRecord[] }>(`/api/book/${bookId}/borrow-history/`);
    const data = response.data;
    return Array.isArray(data) ? data : (data?.results ?? []);
  },

  async getDashboardStats(): Promise<DashboardStats> {
    const response = await api.get<DashboardStats>('/api/book/dashboard-stats/');
    return response.data;
  },

  async createBook(formData: FormData): Promise<Book> {
    const response = await api.post<Book>('/api/book/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  async updateBook(id: number, formData: FormData): Promise<Book> {
    const response = await api.patch<Book>(`/api/book/${id}/`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  async setTags(id: number, tags: number[]): Promise<void> {
    await api.patch(`/api/book/${id}/`, { tags });
  },

  async deleteBook(id: number): Promise<void> {
    await api.delete(`/api/book/${id}/`);
  },

  async borrowBook(bookId: number): Promise<BorrowRecord> {
    const response = await api.post<BorrowRecord>('/api/borrower/', { book_id: bookId });
    return response.data;
  },

  async confirmPickup(recordId: number): Promise<void> {
    await api.post(`/api/borrower/${recordId}/confirm-pickup/`);
  },
};
