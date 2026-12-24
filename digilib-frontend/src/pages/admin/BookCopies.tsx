import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { toQrSvg } from '@/lib/qr';
import { formatDate, getErrorMessage } from '@/lib/utils';
import { bookService } from '@/services/book.service';
import { copyService } from '@/services/copy.service';
import { useUIStore } from '@/stores/uiStore';
import { COPY_STATUS, type BookCopy } from '@/types/copy.types';

export default function BookCopiesPage() {
  const bookId = Number(useParams().id);
  const { addToast } = useUIStore();
  const [title, setTitle] = useState('');
  const [copies, setCopies] = useState<BookCopy[]>([]);
  const [labels, setLabels] = useState<Record<string, string>>({});

  const fetchCopies = useCallback(async () => {
    try {
      const [book, list] = await Promise.all([bookService.getBook(bookId), copyService.getCopies(bookId)]);
      setTitle(book.title);
      setCopies(list);
      const active = list.filter((copy) => copy.status === 'active');
      setLabels(Object.fromEntries(await Promise.all(active.map(async ({ code }) => [code, await toQrSvg(code)]))));
    } catch (err) {
      addToast(getErrorMessage(err, 'Không tải được các cuốn'), 'error');
    }
  }, [bookId, addToast]);

  useEffect(() => {
    fetchCopies();
  }, [fetchCopies]);

  const changeStatus = async (copy: BookCopy, status: BookCopy['status']) => {
    if (status !== 'active' && !window.confirm(`Chuyển ${copy.code} sang "${COPY_STATUS[status]}"? Tổng số bản sẽ giảm 1.`)) return;
    try {
      await copyService.update(copy.code, { status });
      addToast('Đã cập nhật cuốn sách', 'success');
      await fetchCopies();
    } catch (err) {
      addToast(getErrorMessage(err, 'Không cập nhật được'), 'error');
    }
  };

  return (
    <div className="p-4 lg:p-8 max-w-7xl mx-auto space-y-6">
      <div className="print:hidden space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <Link to="/admin/books" className="text-sm font-semibold text-primary hover:underline">Quản lý Sách</Link>
            <h1 className="font-headline font-extrabold text-3xl">{title}</h1>
            <p className="text-on-surface-variant mt-1">Mỗi cuốn một mã. In tem rồi dán lên từng cuốn.</p>
          </div>
          <Button onClick={() => window.print()} disabled={Object.keys(labels).length === 0}>
            <span className="material-symbols-outlined text-base">print</span>
            In {Object.keys(labels).length} tem
          </Button>
        </div>

        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-gray-50 text-xs font-semibold text-gray-500 uppercase tracking-wider">
              <tr>
                {['Mã', 'Tình trạng', 'Đang ở đâu', 'Đổi tình trạng'].map((heading) => (
                  <th key={heading} className="px-5 py-4 whitespace-nowrap">{heading}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {copies.map((copy) => (
                <tr key={copy.id}>
                  <td className="px-5 py-3 font-mono whitespace-nowrap">
                    <Link to={`/admin/scan?code=${copy.code}`} className="text-primary hover:underline">{copy.code}</Link>
                  </td>
                  <td className="px-5 py-3">
                    <Badge variant={copy.status === 'active' ? 'success' : 'error'} size="sm">{COPY_STATUS[copy.status]}</Badge>
                    {copy.note && <span className="block text-xs text-gray-500">{copy.note}</span>}
                  </td>
                  <td className="px-5 py-3">
                    {copy.loan
                      ? `${copy.loan.borrower_name}, hạn trả ${formatDate(copy.loan.due_date)}`
                      : copy.status === 'active' ? 'Trong kho' : '—'}
                  </td>
                  <td className="px-5 py-3">
                    {!copy.loan && (
                      <select
                        aria-label={`Tình trạng của ${copy.code}`}
                        value={copy.status}
                        onChange={(e) => changeStatus(copy, e.target.value as BookCopy['status'])}
                        className="px-2 py-1.5 border border-gray-200 rounded-lg bg-white"
                      >
                        {Object.entries(COPY_STATUS).map(([value, label]) => (
                          <option key={value} value={value}>{label}</option>
                        ))}
                      </select>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="hidden print:grid grid-cols-4 gap-3">
        {Object.entries(labels).map(([code, svg]) => (
          <div key={code} className="border border-black p-2 text-center break-inside-avoid">
            <img src={`data:image/svg+xml;utf8,${encodeURIComponent(svg)}`} alt="" className="w-full" />
            <p className="font-mono font-bold">{code}</p>
            <p className="text-[10px] leading-tight line-clamp-2">{title}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
