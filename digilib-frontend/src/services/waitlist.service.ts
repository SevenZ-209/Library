import { api } from './api';
import type { PaginatedResponse, WaitlistEntry } from '@/types/book.types';

export const waitlistService = {
  async getEntries(bookId?: number): Promise<WaitlistEntry[]> {
    const response = await api.get<PaginatedResponse<WaitlistEntry>>('/api/waitlist/', {
      params: { book_id: bookId, page_size: 100 },
    });
    return response.data.results;
  },

  async join(bookId: number): Promise<WaitlistEntry> {
    const response = await api.post<WaitlistEntry>('/api/waitlist/', { book_id: bookId });
    return response.data;
  },

  async leave(entryId: number): Promise<void> {
    await api.delete(`/api/waitlist/${entryId}/`);
  },
};
