import { useCallback, useEffect, useState } from 'react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Pagination } from '@/components/ui/Pagination';
import { useDebounce } from '@/hooks/useDebounce';
import { FINE_REASON, FINE_STATUS } from '@/lib/borrowStatus';
import { formatDate, formatMoney, getErrorMessage, getTotalPages } from '@/lib/utils';
import { fineService } from '@/services/fine.service';
import { useUIStore } from '@/stores/uiStore';
import type { Fine } from '@/types/book.types';

export default function ManageFinesPage() {
  const { addToast } = useUIStore();
  const [fines, setFines] = useState<Fine[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [status, setStatus] = useState('unpaid');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [busyId, setBusyId] = useState<number | null>(null);

  const fetchFines = useCallback(async () => {
    try {
      const data = await fineService.getFines({ q: debouncedSearch || undefined, status: status || undefined, page });
      setFines(data.results);
      setTotalPages(getTotalPages(data.count));
    } catch (err) {
      // Khoản cuối của trang vừa rời khỏi bộ lọc: lùi về trang trước.
      if ((err as { response?: { status?: number } }).response?.status === 404 && page > 1) {
        setPage(page - 1);
        return;
      }
      addToast('Không tải được tiền phạt', 'error');
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, status, page, addToast]);

  useEffect(() => {
    fetchFines();
  }, [fetchFines]);

  const settle = async (fine: Fine, action: 'pay' | 'waive') => {
    const question =
      action === 'pay'
        ? `Đã thu ${formatMoney(fine.amount)} của ${fine.username}?`
        : `Miễn ${formatMoney(fine.amount)} cho ${fine.username}?`;
    if (!window.confirm(question)) return;
    setBusyId(fine.id);
    try {
      await fineService.settle(fine.id, action);
      addToast(action === 'pay' ? 'Đã ghi nhận đóng phạt' : 'Đã miễn khoản phạt', 'success');
      await fetchFines();
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="p-4 lg:p-8 max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div>
          <h1 className="font-headline font-extrabold text-3xl">Tiền phạt</h1>
          <p className="text-on-surface-variant mt-1">Thu tiền tại quầy rồi ghi nhận ở đây.</p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3">
          <select
            aria-label="Lọc theo trạng thái"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white"
          >
            <option value="">Tất cả trạng thái</option>
            {Object.entries(FINE_STATUS).map(([value, { label }]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <input
            type="search"
            aria-label="Tìm độc giả hoặc sách"
            placeholder="Tìm độc giả, sách..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm w-full sm:w-64"
          />
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50 text-xs font-semibold text-gray-500 uppercase tracking-wider">
            <tr>
              {['Độc giả', 'Sách', 'Lý do', 'Số tiền', 'Ngày', 'Trạng thái'].map((heading) => (
                <th key={heading} className="px-5 py-4 whitespace-nowrap">{heading}</th>
              ))}
              <th className="px-5 py-4 text-right">Hành động</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {fines.map((fine) => (
              <tr key={fine.id}>
                <td className="px-5 py-4 font-medium">{fine.username}</td>
                <td className="px-5 py-4 min-w-40">{fine.book_title}</td>
                <td className="px-5 py-4 min-w-32">
                  {FINE_REASON[fine.reason]}
                  {fine.note && <span className="block text-xs text-gray-500">{fine.note}</span>}
                </td>
                <td className="px-5 py-4 whitespace-nowrap font-semibold">{formatMoney(fine.amount)}</td>
                <td className="px-5 py-4 whitespace-nowrap">{formatDate(fine.created_date)}</td>
                <td className="px-5 py-4 whitespace-nowrap">
                  <Badge variant={FINE_STATUS[fine.status].variant} size="sm">{FINE_STATUS[fine.status].label}</Badge>
                  {fine.settled_date && (
                    <span className="block mt-1 text-xs text-gray-500">
                      {formatDate(fine.settled_date)}{fine.settled_by_name && `, ${fine.settled_by_name}`}
                    </span>
                  )}
                </td>
                <td className="px-5 py-4 whitespace-nowrap text-right">
                  {fine.status === 'unpaid' && (
                    <div className="flex justify-end gap-2">
                      <Button size="sm" variant="ghost" disabled={busyId === fine.id} onClick={() => settle(fine, 'waive')}>Miễn</Button>
                      <Button size="sm" disabled={busyId === fine.id} onClick={() => settle(fine, 'pay')}>Đã thu</Button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
            {fines.length === 0 && (
              <tr>
                <td colSpan={7} className="px-5 py-12 text-center text-gray-500">
                  {isLoading ? 'Đang tải...' : 'Không có khoản phạt nào phù hợp.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </div>
  );
}
