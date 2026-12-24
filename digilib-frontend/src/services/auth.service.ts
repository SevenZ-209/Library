import { api } from './api';
import { tokenStorage } from '@/lib/tokenStorage';
import type { User, LoginRequest, LoginResponse, RegisterRequest } from '@/types/auth.types';

export const authService = {
  async login(credentials: LoginRequest, remember = true): Promise<LoginResponse> {
    const response = await api.post<LoginResponse>('/api/token/', credentials);
    const { access, refresh } = response.data;
    tokenStorage.save(access, refresh, remember);
    return response.data;
  },

  async register(data: RegisterRequest): Promise<User> {
    const response = await api.post<User>('/api/user/', data);
    return response.data;
  },

  async getCurrentUser(): Promise<User> {
    const response = await api.get<User>('/api/user/current-user/');
    return response.data;
  },

  async updateProfile(data: Partial<User>): Promise<User> {
    const response = await api.patch<User>('/api/user/current-user/', data);
    return response.data;
  },

  async requestPasswordReset(email: string): Promise<string> {
    const response = await api.post<{ detail: string }>('/api/user/password-reset/', { email });
    return response.data.detail;
  },

  async confirmPasswordReset(uid: string, token: string, newPassword: string): Promise<string> {
    const response = await api.post<{ detail: string }>('/api/user/password-reset/confirm/', {
      uid,
      token,
      new_password: newPassword,
    });
    return response.data.detail;
  },

  logout() {
    tokenStorage.clear();
  },
};
