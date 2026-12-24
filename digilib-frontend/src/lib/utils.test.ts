import { describe, expect, it } from 'vitest';
import { getErrorMessage, getTotalPages, htmlToText } from './utils';

describe('htmlToText', () => {
  it('bỏ thẻ HTML và giữ xuống dòng', () => {
    expect(htmlToText('<p>Dòng &amp; một</p><p>Dòng <b>hai</b></p>')).toBe('Dòng & một\nDòng hai');
  });

  it('chịu được giá trị rỗng', () => {
    expect(htmlToText(null)).toBe('');
  });
});

describe('getTotalPages', () => {
  it('khớp với 10 mục mỗi trang của API', () => {
    expect([0, 10, 11, 50].map(getTotalPages)).toEqual([1, 1, 2, 5]);
  });
});

describe('getErrorMessage', () => {
  const error = (data: unknown) => ({ response: { data } });

  it('đọc được các dạng lỗi của API', () => {
    expect(getErrorMessage(error({ detail: 'Hết sách' }), 'x')).toBe('Hết sách');
    expect(getErrorMessage(error({ email: ['Email sai'] }), 'x')).toBe('Email sai');
  });

  it('dùng câu mặc định khi mất mạng hoặc server trả HTML', () => {
    expect(getErrorMessage(new Error('Network Error'), 'mặc định')).toBe('mặc định');
    expect(getErrorMessage(error('<html>'), 'mặc định')).toBe('mặc định');
  });
});
