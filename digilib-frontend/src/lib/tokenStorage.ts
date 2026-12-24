const ACCESS_KEY = 'accessToken';
const REFRESH_KEY = 'refreshToken';

// "Ghi nhớ đăng nhập": localStorage giữ token sau khi đóng trình duyệt, sessionStorage thì không.
const stores = () => [localStorage, sessionStorage];

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_KEY) ?? sessionStorage.getItem(ACCESS_KEY),

  getRefresh: () => localStorage.getItem(REFRESH_KEY) ?? sessionStorage.getItem(REFRESH_KEY),

  save(access: string, refresh: string, remember: boolean) {
    this.clear();
    const store = remember ? localStorage : sessionStorage;
    store.setItem(ACCESS_KEY, access);
    store.setItem(REFRESH_KEY, refresh);
  },

  updateAccess(access: string) {
    const store = localStorage.getItem(REFRESH_KEY) ? localStorage : sessionStorage;
    store.setItem(ACCESS_KEY, access);
  },

  clear() {
    stores().forEach((store) => {
      store.removeItem(ACCESS_KEY);
      store.removeItem(REFRESH_KEY);
    });
  },
};
