import { api } from './api';
import type { Category } from '@/types/book.types';

/** Thể loại và tag cùng một kiểu API: danh sách tên, thêm, đổi tên, xóa. */
function createNameService(path: string) {
  return {
    async getAll(): Promise<Category[]> {
      const response = await api.get<Category[]>(path);
      return response.data;
    },
    async create(name: string): Promise<Category> {
      const response = await api.post<Category>(path, { name });
      return response.data;
    },
    async rename(id: number, name: string): Promise<Category> {
      const response = await api.patch<Category>(`${path}${id}/`, { name });
      return response.data;
    },
    async remove(id: number): Promise<void> {
      await api.delete(`${path}${id}/`);
    },
  };
}

export type NameService = ReturnType<typeof createNameService>;

export const categoryService = createNameService('/api/category/');
export const tagService = createNameService('/api/tag/');
