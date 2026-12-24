import { api } from './api';
import type { BorrowRecord, PaginatedResponse } from '@/types/book.types';

export interface ReturnDetails {
  condition: 'good' | 'damaged' | 'lost';
  fee?: number;
  note?: string;
  back_on_shelf?: boolean;
}

export const borrowService = {
  /** Toàn bộ phiếu của người đang đăng nhập, gom từ mọi trang. */
  async getMyBorrows(): Promise<BorrowRecord[]> {
    const records: BorrowRecord[] = [];
    let page = 1;
    let hasNext = true;
    while (hasNext) {
      const { data } = await api.get<PaginatedResponse<BorrowRecord>>('/api/borrower/', {
        params: { page, page_size: 100 },
      });
      records.push(...data.results);
      hasNext = data.next !== null;
      page += 1;
    }
    return records;
  },

  async getRecords(params: {
    q?: string;
    status?: string;
    page?: number;
  }): Promise<PaginatedResponse<BorrowRecord>> {
    const response = await api.get<PaginatedResponse<BorrowRecord>>('/api/borrower/', { params });
    return response.data;
  },

  async confirmPickup(recordId: number, copyCode: string): Promise<void> {
    await api.post(`/api/borrower/${recordId}/confirm-pickup/`, { copy_code: copyCode });
  },

  async returnBook(recordId: number, details: ReturnDetails): Promise<void> {
    await api.post(`/api/borrower/${recordId}/return/`, details);
  },

  async renew(recordId: number): Promise<BorrowRecord> {
    const response = await api.post<BorrowRecord>(`/api/borrower/${recordId}/renew/`);
    return response.data;
  },

  async cancel(recordId: number): Promise<void> {
    await api.post(`/api/borrower/${recordId}/cancel/`);
  },
};
