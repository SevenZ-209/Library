import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { QrScanner } from '@/components/admin/QrScanner';
import { ReturnBookModal } from '@/components/admin/ReturnBookModal';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { BORROW_STATUS } from '@/lib/borrowStatus';
import { formatDate, formatMoney, getErrorMessage } from '@/lib/utils';
import { borrowService } from '@/services/borrow.service';
import { copyService } from '@/services/copy.service';
import { useUIStore } from '@/stores/uiStore';
import type { BorrowRecord } from '@/types/book.types';
import { COPY_STATUS, type BookCopyDetail } from '@/types/copy.types';

export default function ScanCopyPage() {
  const { addToast } = useUIStore();
  const [params, setParams] = useSearchParams();
  const code = params.get('code') ?? '';
  const [input, setInput] = useState('');
  const [copy, setCopy] = useState<BookCopyDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isScanning, setIsScanning] = useState(false);
  const [returning, setReturning] = useState<BorrowRecord | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const fetchCopy = useCallback(async () => {
    if (!code) return;
    setError(null);
    try {
      setCopy(await copyService.lookup(code));
    } catch (err) {
      setCopy(null);
      const isMissing = (err as { response?: { status?: number } }).response?.status === 404;
      setError(isMissing ? `Không có cuốn nào mang mã ${code}.` : 'Không tra được mã. Vui lòng thử lại.');
    }
  }, [code]);

  useEffect(() => {
    fetchCopy();
  }, [fetchCopy]);

  const open = (text: string) => {
    setIsScanning(false);
    setInput('');
    setParams({ code: text.trim().toUpperCase() });
  };

  const handlePickup = async (record: BorrowRecord) => {
    setIsBusy(true);
    try {
      await borrowService.confirmPickup(record.id, code);
      addToast(`Đã giao sách cho ${record.borrower_name}`, 'success');
      await fetchCopy();
    } catch (err) {
      addToast(getErrorMessage(err, 'Lỗi khi giao sách'), 'error');
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <div className="p-4 lg:p-8 max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="font-headline font-extrabold text-3xl">Quét mã sách</h1>
        <p className="text-on-surface-variant mt-1">Quét bằng camera, máy quét cầm tay, hoặc gõ mã trên tem.</p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (input.trim()) open(input);
        }}
        className="flex gap-2"
      >
        <input
          aria-label="Mã trên tem"
          autoFocus
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="VD: DL000123"
          className="flex-1 min-w-0 px-4 py-3 border border-gray-200 rounded-lg bg-white font-mono uppercase focus:ring-2 focus:ring-primary outline-none"
        />
        <Button type="submit">Tra</Button>
        <Button type="button" variant="secondary" onClick={() => setIsScanning((value) => !value)}>
          {isScanning ? 'Tắt camera' : 'Camera'}
        </Button>
      </form>

      {isScanning && <QrScanner onScan={open} />}
      {error && <p role="alert" className="p-4 rounded-lg bg-error/10 text-error">{error}</p>}

      {copy && !error && (
        <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-5 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-mono text-gray-500">{copy.code}</p>
              <h2 className="font-headline font-bold text-xl">
                <Link to={`/admin/books/${copy.book_id}/copies`} className="hover:text-primary">{copy.book_title}</Link>
              </h2>
              {copy.note && <p className="text-sm text-gray-500">{copy.note}</p>}
            </div>
            <Badge variant={copy.status !== 'active' ? 'error' : copy.loan ? BORROW_STATUS[copy.loan.status].variant : 'success'}>
              {copy.status !== 'active' ? COPY_STATUS[copy.status] : copy.loan ? BORROW_STATUS[copy.loan.status].label : 'Trong kho'}
            </Badge>
          </div>

          {copy.loan && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-container-low p-4">
              <div>
                <p className="font-semibold">{copy.loan.borrower_name}</p>
                <p className="text-sm text-gray-600">
                  {copy.loan.borrower_phone && `${copy.loan.borrower_phone}, `}hạn trả {formatDate(copy.loan.due_date)}
                </p>
                {copy.loan.late_fee > 0 && <p className="text-sm text-error">Phạt trễ {formatMoney(copy.loan.late_fee)}</p>}
              </div>
              <Button onClick={() => setReturning(copy.loan)}>Nhận trả</Button>
            </div>
          )}

          {copy.status === 'active' && !copy.loan && copy.pending.length > 0 && (
            <div>
              <h3 className="font-semibold mb-2">Đang chờ nhận sách này</h3>
              <ul className="divide-y divide-gray-100">
                {copy.pending.map((record) => (
                  <li key={record.id} className="py-2 flex items-center justify-between gap-3">
                    <span>{record.borrower_name} <span className="text-sm text-gray-500">{record.borrower_phone}</span></span>
                    <Button size="sm" disabled={isBusy} onClick={() => handlePickup(record)}>Giao cuốn này</Button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div>
            <h3 className="font-semibold mb-2">Từng cho mượn</h3>
            {copy.history.length === 0 ? (
              <p className="text-sm text-gray-500">Cuốn này chưa có lượt mượn nào đã xong.</p>
            ) : (
              <ul className="text-sm divide-y divide-gray-100">
                {copy.history.map((record) => (
                  <li key={record.id} className="py-2 flex justify-between gap-3">
                    <span>{record.borrower_name}</span>
                    <span className="text-gray-500">
                      {formatDate(record.borrow_date)}, {BORROW_STATUS[record.status].label.toLowerCase()}
                      {record.return_date && ` ${formatDate(record.return_date)}`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      )}

      {returning && (
        <ReturnBookModal
          record={returning}
          onClose={() => setReturning(null)}
          onReturned={() => {
            setReturning(null);
            fetchCopy();
          }}
        />
      )}
    </div>
  );
}
