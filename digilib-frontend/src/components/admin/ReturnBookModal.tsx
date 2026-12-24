import { useState } from 'react';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { formatDate, formatMoney, getErrorMessage } from '@/lib/utils';
import { borrowService, type ReturnDetails } from '@/services/borrow.service';
import { useUIStore } from '@/stores/uiStore';
import type { BorrowRecord } from '@/types/book.types';

const CONDITIONS: { value: ReturnDetails['condition']; label: string }[] = [
  { value: 'good', label: 'Còn tốt' },
  { value: 'damaged', label: 'Bị hỏng' },
  { value: 'lost', label: 'Làm mất' },
];

interface ReturnBookModalProps {
  record: BorrowRecord;
  onClose: () => void;
  onReturned: () => void;
}

export function ReturnBookModal({ record, onClose, onReturned }: ReturnBookModalProps) {
  const { addToast } = useUIStore();
  const [condition, setCondition] = useState<ReturnDetails['condition']>('good');
  const [fee, setFee] = useState('');
  const [note, setNote] = useState('');
  const [backOnShelf, setBackOnShelf] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  const total = record.late_fee + (condition === 'good' ? 0 : Number(fee) || 0);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await borrowService.returnBook(
        record.id,
        condition === 'good'
          ? { condition }
          : { condition, fee: Number(fee), note, back_on_shelf: condition === 'damaged' && backOnShelf }
      );
      addToast(condition === 'lost' ? 'Đã ghi nhận mất sách' : 'Đã nhận lại sách', 'success');
      onReturned();
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
      setIsSaving(false);
    }
  };

  return (
    <Modal title="Nhận lại sách" onClose={onClose}>
      <form onSubmit={handleSubmit} className="space-y-5">
        <p className="text-on-surface-variant">
          <strong className="text-on-surface">{record.book_title}</strong>
          <br />
          {record.borrower_name}, hạn trả {formatDate(record.due_date)}
        </p>

        <fieldset>
          <legend className="font-semibold mb-2">Tình trạng sách</legend>
          <div className="grid grid-cols-3 gap-2">
            {CONDITIONS.map(({ value, label }) => (
              <label
                key={value}
                className={`text-center px-3 py-2.5 rounded-lg border cursor-pointer text-sm font-semibold focus-within:ring-2 focus-within:ring-primary ${
                  condition === value ? 'border-primary bg-primary/10 text-primary' : 'border-gray-200'
                }`}
              >
                <input
                  type="radio"
                  name="condition"
                  value={value}
                  checked={condition === value}
                  onChange={() => setCondition(value)}
                  className="sr-only"
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>

        {condition !== 'good' && (
          <>
            <label className="block">
              <span className="font-semibold">Tiền đền bù (đồng)</span>
              <input
                type="number"
                required
                min={0}
                max={100000000}
                value={fee}
                onChange={(e) => setFee(e.target.value)}
                placeholder="Nhập 0 nếu không thu"
                className="mt-1 w-full px-3 py-2 border border-gray-200 rounded-lg focus:ring-2 focus:ring-primary outline-none"
              />
            </label>
            <label className="block">
              <span className="font-semibold">Ghi chú</span>
              <input
                type="text"
                maxLength={255}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="VD: rách bìa, mất trang"
                className="mt-1 w-full px-3 py-2 border border-gray-200 rounded-lg focus:ring-2 focus:ring-primary outline-none"
              />
            </label>
          </>
        )}

        {condition === 'damaged' && (
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={backOnShelf} onChange={(e) => setBackOnShelf(e.target.checked)} />
            Vẫn cho mượn tiếp được
          </label>
        )}

        <div className="rounded-lg bg-surface-container-low p-4 text-sm space-y-1">
          {record.late_fee > 0 && (
            <p className="flex justify-between"><span>Phạt trả trễ</span><span>{formatMoney(record.late_fee)}</span></p>
          )}
          <p className="flex justify-between font-bold text-base"><span>Tổng tiền phạt</span><span>{formatMoney(total)}</span></p>
        </div>

        <div className="flex justify-end gap-3">
          <Button type="button" variant="ghost" onClick={onClose}>Đóng</Button>
          <Button type="submit" isLoading={isSaving}>{condition === 'lost' ? 'Ghi nhận mất sách' : 'Xác nhận trả'}</Button>
        </div>
      </form>
    </Modal>
  );
}
