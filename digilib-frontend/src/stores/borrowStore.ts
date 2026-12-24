import { create } from 'zustand';
import { borrowService } from '../services/borrow.service';
import type { BorrowRecord } from '@/types/book.types';

interface BorrowState {
  records: BorrowRecord[];
  isLoading: boolean;
  error: string | null;
  fetchRecords: () => Promise<void>;
  cancelRecord: (id: number) => Promise<void>;
  renewRecord: (id: number) => Promise<BorrowRecord>;
}

export const useBorrowStore = create<BorrowState>()((set) => ({
  records: [],
  isLoading: false,
  error: null,

  fetchRecords: async () => {
    set({ isLoading: true, error: null });
    try {
      const data = await borrowService.getMyBorrows();
      set({ records: data, isLoading: false });
    } catch (error) {
      set({ error: 'Failed to fetch borrow records', isLoading: false });
      console.error('Failed to fetch borrow records:', error);
    }
  },

  renewRecord: async (id) => {
    const renewed = await borrowService.renew(id);
    set((state) => ({ records: state.records.map((r) => (r.id === id ? renewed : r)) }));
    return renewed;
  },

  cancelRecord: async (id) => {
    await borrowService.cancel(id);
    set((state) => ({
      records: state.records.map((r) => (r.id === id ? { ...r, status: 'cancelled' as const } : r)),
    }));
  },
}));
