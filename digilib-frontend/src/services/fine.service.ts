import { api } from './api';
import type { Fine, PaginatedResponse } from '@/types/book.types';

export const fineService = {
  async getFines(params: { q?: string; status?: string; page?: number; page_size?: number }): Promise<PaginatedResponse<Fine>> {
    const response = await api.get<PaginatedResponse<Fine>>('/api/fine/', { params });
    return response.data;
  },

  /** Ghi nhận đã thu tiền (pay) hoặc miễn (waive). */
  async settle(fineId: number, action: 'pay' | 'waive'): Promise<Fine> {
    const response = await api.post<Fine>(`/api/fine/${fineId}/${action}/`);
    return response.data;
  },
};
