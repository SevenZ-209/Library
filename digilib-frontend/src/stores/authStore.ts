import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { User } from '@/types/auth.types';
import { authService } from '@/services/auth.service';
import { tokenStorage } from '@/lib/tokenStorage';

export type ProfileUpdate = Partial<Pick<User, 'first_name' | 'last_name' | 'email' | 'phone'>>;

interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isHydrated: boolean;
  error: string | null;
  login: (username: string, password: string, remember?: boolean) => Promise<void>;
  register: (data: {
    first_name: string;
    last_name: string;
    username: string;
    email?: string;
    password: string;
    phone?: string;
  }) => Promise<void>;
  updateProfile: (data: ProfileUpdate) => Promise<void>;
  logout: () => void;
  checkAuth: () => Promise<void>;
  clearError: () => void;
  setHydrated: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      isAuthenticated: false,
      isLoading: false,
      isHydrated: false,
      error: null,

      setHydrated: () => set({ isHydrated: true }),

      login: async (username, password, remember = true) => {
        set({ isLoading: true, error: null });
        try {
          await authService.login({ username, password }, remember);
          const user = await authService.getCurrentUser();
          set({ user, isAuthenticated: true, isLoading: false });
        } catch (err: unknown) {
          const error = err as { response?: { status?: number; data?: { detail?: string } } };
          const message =
            error.response?.status === 401
              ? 'Sai tên đăng nhập hoặc mật khẩu.'
              : error.response?.data?.detail || 'Đăng nhập thất bại. Vui lòng thử lại.';
          set({ error: message, isLoading: false });
          throw new Error(message);
        }
      },

  register: async (data) => {
    set({ isLoading: true, error: null });
    try {
      await authService.register({
        ...data,
        email: data.email || `${data.username}@digilib.local`,
      });
      await get().login(data.username, data.password);
    } catch (err: unknown) {
      const error = err as {
        response?: {
          data?: {
            username?: string[];
            email?: string[];
            password?: string[];
            detail?: string;
          };
        };
      };
      const message =
        error.response?.data?.username?.[0] ||
        error.response?.data?.email?.[0] ||
        error.response?.data?.password?.[0] ||
        error.response?.data?.detail ||
        'Đăng ký thất bại. Vui lòng thử lại.';
      set({ error: message, isLoading: false });
      throw new Error(message);
    }
  },

      updateProfile: async (data) => {
        const user = await authService.updateProfile(data);
        set({ user });
      },

      logout: () => {
        authService.logout();
        set({ user: null, token: null, isAuthenticated: false, isLoading: false, error: null });
      },

      checkAuth: async () => {
        if (!get().isHydrated) return;
        const token = tokenStorage.getAccess();
        if (token) {
          try {
            const user = await authService.getCurrentUser();
            set({ user, isAuthenticated: true, token });
          } catch (err) {
            if ((err as { response?: { status?: number } }).response?.status !== 401) return;
            authService.logout();
            set({ user: null, isAuthenticated: false, token: null });
          }
        } else if (get().isAuthenticated) {
          // Token đã mất (đóng trình duyệt khi không chọn "Ghi nhớ") nhưng user vẫn còn trong localStorage.
          set({ user: null, isAuthenticated: false, token: null });
        }
      },

      clearError: () => set({ error: null }),
    }),
    {
      name: 'digilib-auth',
      onRehydrateStorage: () => (state) => {
        state?.setHydrated();
      },
      partialize: (state) => ({
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
