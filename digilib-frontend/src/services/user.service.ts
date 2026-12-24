import { api } from './api';
import type { ManagedUser } from '@/types/auth.types';
import type { PaginatedResponse } from '@/types/book.types';

export type ManagedUserUpdate = Partial<
  Pick<ManagedUser, 'first_name' | 'last_name' | 'email' | 'phone' | 'role' | 'is_active'>
>;

export const userService = {
  async getUsers(params: { q?: string; role?: string; is_active?: string; page?: number }): Promise<PaginatedResponse<ManagedUser>> {
    const response = await api.get<PaginatedResponse<ManagedUser>>('/api/user/', { params });
    return response.data;
  },

  async updateUser(id: number, changes: ManagedUserUpdate): Promise<ManagedUser> {
    const response = await api.patch<ManagedUser>(`/api/user/${id}/`, changes);
    return response.data;
  },
};
