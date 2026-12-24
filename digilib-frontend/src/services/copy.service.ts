import { api } from './api';
import type { BookCopy, BookCopyDetail } from '@/types/copy.types';

export const copyService = {
  async getCopies(bookId: number): Promise<BookCopy[]> {
    const response = await api.get<BookCopy[]>(`/api/book/${bookId}/copies/`);
    return response.data;
  },

  async lookup(code: string): Promise<BookCopyDetail> {
    const response = await api.get<BookCopyDetail>(`/api/copy/${encodeURIComponent(code)}/`);
    return response.data;
  },

  async update(code: string, changes: Partial<Pick<BookCopy, 'status' | 'note'>>): Promise<void> {
    await api.patch(`/api/copy/${code}/`, changes);
  },
};
