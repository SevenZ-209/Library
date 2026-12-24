import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Số mục mỗi trang mà API trả về mặc định (BookPagination.page_size ở backend). */
export const PAGE_SIZE = 10;

export function getTotalPages(count: number): number {
  return Math.max(1, Math.ceil(count / PAGE_SIZE));
}

/** Mô tả sách soạn bằng CKEditor là HTML: chỉ lấy phần chữ, không chèn HTML vào trang. */
export function htmlToText(html: string | null | undefined): string {
  if (!html) return '';
  const spaced = html.replace(/<br\s*\/?>|<\/(p|div|li|h[1-6])>/gi, '\n');
  const text = new DOMParser().parseFromString(spaced, 'text/html').body.textContent ?? '';
  return text.replace(/\n{3,}/g, '\n\n').trim();
}

/** Lấy thông báo lỗi đầu tiên mà API trả về ({detail} hoặc {tên_trường: [lỗi]}). */
export function getErrorMessage(error: unknown, fallback: string): string {
  const data = (error as { response?: { data?: unknown } })?.response?.data;
  if (typeof data !== 'object' || data === null) return fallback;
  const first = Object.values(data)[0];
  const message = Array.isArray(first) ? first[0] : first;
  return typeof message === 'string' ? message : fallback;
}

export function formatDate(date: string | Date): string {
  const d = typeof date === 'string' ? new Date(date) : date;
  return d.toLocaleDateString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

export function formatDateTime(date: string): string {
  return new Date(date).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' });
}

export function formatMoney(amount: number): string {
  return `${amount.toLocaleString('vi-VN')}đ`;
}

export type AvailabilityStatus = 'available' | 'limited' | 'unavailable';

export function getAvailabilityStatus(available: number, total: number): AvailabilityStatus {
  if (available === 0) return 'unavailable';
  if (available <= total * 0.2) return 'limited';
  return 'available';
}


export function getImageUrl(url: string | null): string | undefined {
  if (!url) return undefined;
  
  if (url.startsWith('http')) return url;
  
  if (url.startsWith('image/upload')) {
    return `https://res.cloudinary.com/dgpiotsmt/${url}`;
  }

}