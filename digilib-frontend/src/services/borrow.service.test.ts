import { afterEach, expect, it, vi } from 'vitest';
import { api } from './api';
import { borrowService } from './borrow.service';

afterEach(() => vi.restoreAllMocks());

it('getMyBorrows gom phiếu từ mọi trang', async () => {
  const pages = [
    { count: 3, next: 'http://api/?page=2', previous: null, results: [{ id: 3 }, { id: 2 }] },
    { count: 3, next: null, previous: 'http://api/?page=1', results: [{ id: 1 }] },
  ];
  const get = vi.spyOn(api, 'get').mockImplementation(async (_url, config) => ({
    data: pages[config?.params.page - 1],
  }));

  const records = await borrowService.getMyBorrows();

  expect(records.map((r) => r.id)).toEqual([3, 2, 1]);
  expect(get).toHaveBeenCalledTimes(2);
});
