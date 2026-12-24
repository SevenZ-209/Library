import { beforeEach, describe, expect, it } from 'vitest';
import { tokenStorage } from './tokenStorage';

describe('tokenStorage', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('giữ token sau khi đóng trình duyệt khi chọn ghi nhớ', () => {
    tokenStorage.save('a', 'r', true);
    sessionStorage.clear();
    expect(tokenStorage.getAccess()).toBe('a');
    expect(tokenStorage.getRefresh()).toBe('r');
  });

  it('không ghi gì vào localStorage khi không chọn ghi nhớ', () => {
    tokenStorage.save('cu', 'cu', true);
    tokenStorage.save('a', 'r', false);
    tokenStorage.updateAccess('a2');
    expect(tokenStorage.getAccess()).toBe('a2');
    expect(localStorage.length).toBe(0);
  });

  it('xóa sạch khi đăng xuất', () => {
    tokenStorage.save('a', 'r', false);
    tokenStorage.clear();
    expect(tokenStorage.getAccess()).toBeNull();
    expect(tokenStorage.getRefresh()).toBeNull();
  });
});
