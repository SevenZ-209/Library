import { useState, useEffect, useCallback } from 'react';
import { bookService } from '@/services/book.service';
import { borrowService } from '@/services/borrow.service';
import { useDebounce } from '@/hooks/useDebounce';
import { Pagination } from '@/components/ui/Pagination';
import type { BorrowRecord } from '@/types/book.types';
import { formatDate, getErrorMessage, getTotalPages } from '@/lib/utils';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { useUIStore } from '@/stores/uiStore';
import { Loader2 } from 'lucide-react';

const STATUS_FILTERS = [
  { value: '', label: 'Tất cả trạng thái' },
  { value: 'pending', label: 'Chờ nhận' },
  { value: 'borrowed', label: 'Đang mượn' },
  { value: 'overdue', label: 'Quá hạn' },
  { value: 'returned', label: 'Đã trả' },
  { value: 'cancelled', label: 'Đã hủy' },
];

export default function ManageBorrowRecords() {
  const [records, setRecords] = useState<BorrowRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [processingId, setProcessingId] = useState<number | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const debouncedSearch = useDebounce(searchTerm, 300);
  const [statusFilter, setStatusFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const { addToast } = useUIStore();

  const fetchRecords = useCallback(async () => {
    try {
      const data = await borrowService.getRecords({
        q: debouncedSearch || undefined,
        status: statusFilter || undefined,
        page: currentPage,
      });
      setRecords(data.results);
      setTotalPages(getTotalPages(data.count));
    } catch (err) {
      // Phiếu cuối của trang vừa đổi trạng thái và rời khỏi bộ lọc: lùi về trang trước.
      if ((err as { response?: { status?: number } }).response?.status === 404 && currentPage > 1) {
        setCurrentPage(currentPage - 1);
        return;
      }
      addToast('Không thể tải danh sách phiếu mượn', 'error');
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, currentPage, addToast]);

  useEffect(() => {
    fetchRecords();
  }, [fetchRecords]);

  const runAction = async (id: number, action: (id: number) => Promise<unknown>, success: string, failure: string) => {
    setProcessingId(id);
    try {
      await action(id);
      addToast(success, 'success');
      await fetchRecords();
    } catch (err) {
      addToast(getErrorMessage(err, failure), 'error');
    } finally {
      setProcessingId(null);
    }
  };

  const handleConfirmPickup = (id: number) =>
    runAction(id, bookService.confirmPickup, 'Xác nhận giao sách thành công', 'Lỗi khi xác nhận giao sách');

  const handleReturnBook = (id: number) =>
    runAction(id, bookService.returnBook, 'Duyệt trả sách thành công', 'Lỗi khi duyệt trả sách');

  const handleRenew = (id: number) =>
    runAction(id, borrowService.renew, 'Đã gia hạn phiếu mượn', 'Lỗi khi gia hạn');

  const handleCancel = (id: number) => {
    if (!window.confirm('Hủy phiếu giữ chỗ này?')) return;
    runAction(id, borrowService.cancel, 'Đã hủy phiếu giữ chỗ', 'Lỗi khi hủy phiếu');
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="p-4 lg:p-8 max-w-7xl mx-auto space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold font-headline text-gray-900">Quản lý Mượn/Trả sách</h1>
        <Button onClick={fetchRecords} variant="secondary" size="sm">
          Làm mới
        </Button>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="p-6 border-b border-gray-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <h2 className="font-semibold text-lg">Danh sách phiếu mượn</h2>
          <div className="flex flex-col sm:flex-row gap-3">
          <select
            aria-label="Lọc theo trạng thái"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:ring-2 focus:ring-primary outline-none"
          >
            {STATUS_FILTERS.map(({ value, label }) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <div className="relative">
            <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-sm">
              search
            </span>
            <input
              type="text"
              placeholder="Tìm độc giả, sách, mã phiếu..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="pl-9 pr-4 py-2 border border-gray-200 rounded-lg text-sm w-full sm:w-64 focus:ring-2 focus:ring-primary focus:border-primary outline-none transition-all"
            />
          </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-100">
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Mã phiếu</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Độc giả</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Sách</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Ngày mượn</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Hạn trả</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider text-center">Trạng thái</th>
                <th className="px-6 py-4 text-xs font-semibold text-gray-500 uppercase tracking-wider text-right">Hành động</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {records.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-12 text-center text-gray-500">
                    Không có phiếu mượn nào phù hợp.
                  </td>
                </tr>
              ) : (
                records.map((record) => (
                  <tr key={record.id} className="hover:bg-gray-50/50 transition-colors">
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="font-mono text-sm text-gray-600">#{record.id.toString().padStart(4, '0')}</span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="text-sm font-medium text-gray-900">{record.borrower_name}</div>
                      <div className="text-xs text-gray-500">{record.borrower_phone}</div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="text-sm font-medium text-gray-900 max-w-[200px] truncate" title={record.book_title}>
                        {record.book_title}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      {record.status === 'pending' ? (
                        <span className="text-sm text-gray-400 italic">Chưa giao sách</span>
                      ) : record.status === 'cancelled' ? (
                        <span className="text-sm text-gray-400 italic">Đã hủy</span>
                      ) : (
                        <div className="text-sm text-gray-600">{formatDate(record.borrow_date)}</div>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      {record.status === 'pending' || record.status === 'cancelled' ? (
                        <span className="text-sm text-gray-400 italic">-</span>
                      ) : (
                        <div className="text-sm text-gray-600">{formatDate(record.due_date)}</div>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-center">
                      <Badge
                        variant={
                          record.status === 'returned'
                            ? 'success'
                            : record.status === 'overdue'
                            ? 'error'
                            : record.status === 'cancelled'
                            ? 'secondary'
                            : record.status === 'pending'
                            ? 'secondary'
                            : 'warning'
                        }
                        size="sm"
                      >
                        {record.status === 'returned'
                          ? 'Đã trả'
                          : record.status === 'overdue'
                          ? 'Quá hạn'
                          : record.status === 'cancelled'
                          ? 'Đã hủy'
                          : record.status === 'pending'
                          ? 'Chờ nhận'
                          : 'Đang mượn'}
                      </Badge>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-right">
                      {record.status === 'pending' && (
                        <div className="flex justify-end gap-2">
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => handleCancel(record.id)}
                            disabled={processingId === record.id}
                          >
                            Hủy
                          </Button>
                          <Button
                            size="sm"
                            onClick={() => handleConfirmPickup(record.id)}
                            disabled={processingId === record.id}
                          >
                            {processingId === record.id ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Giao sách'}
                          </Button>
                        </div>
                      )}
                      {(record.status === 'borrowed' || record.status === 'overdue') && (
                        <div className="flex justify-end gap-2">
                          {record.renewals_left > 0 && (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleRenew(record.id)}
                              disabled={processingId === record.id}
                            >
                              Gia hạn
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => handleReturnBook(record.id)}
                            disabled={processingId === record.id}
                          >
                            {processingId === record.id ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Duyệt trả'}
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Pagination page={currentPage} totalPages={totalPages} onChange={setCurrentPage} />
    </div>
  );
}