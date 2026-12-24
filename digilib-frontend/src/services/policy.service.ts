import { api } from './api';
import type { LibraryPolicy } from '@/types/policy.types';

export const policyService = {
  async getPolicy(): Promise<LibraryPolicy> {
    const response = await api.get<LibraryPolicy>('/api/policy/');
    return response.data;
  },

  async updatePolicy(changes: Partial<LibraryPolicy>): Promise<LibraryPolicy> {
    const response = await api.patch<LibraryPolicy>('/api/policy/', changes);
    return response.data;
  },
};
