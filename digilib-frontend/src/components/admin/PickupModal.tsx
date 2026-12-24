import { useEffect, useState } from 'react';
import { QrScanner } from '@/components/admin/QrScanner';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { getErrorMessage } from '@/lib/utils';
import { borrowService } from '@/services/borrow.service';
import { copyService } from '@/services/copy.service';
import { useUIStore } from '@/stores/uiStore';
import type { BorrowRecord } from '@/types/book.types';

interface PickupModalProps {
  record: BorrowRecord;
  onClose: () => void;
  onDone: () => void;
}

/** Giao sách: ghi lại đúng cuốn đưa cho độc giả. */
export function PickupModal({ record, onClose, onDone }: PickupModalProps) {
  const { addToast } = useUIStore();
  const [freeCodes, setFreeCodes] = useState<string[]>([]);
  const [code, setCode] = useState('');
  const [isScanning, setIsScanning] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    copyService
      .getCopies(record.book_id)
      .then((copies) => setFreeCodes(copies.filter((c) => c.status === 'active' && !c.loan).map((c) => c.code)))
      .catch(() => addToast('Không tải được danh sách cuốn', 'error'));
  }, [record.book_id, addToast]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await borrowService.confirmPickup(record.id, code.trim());
      addToast(`Đã giao cuốn ${code.trim().toUpperCase()} cho ${record.borrower_name}`, 'success');
      onDone();
    } catch (err) {
      addToast(getErrorMessage(err, 'Lỗi khi giao sách'), 'error');
      setIsSaving(false);
    }
  };

  return (
    <Modal title="Giao sách" onClose={onClose}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <p className="text-on-surface-variant">
          Giao <strong className="text-on-surface">{record.book_title}</strong> cho {record.borrower_name}. Quét hoặc nhập mã
          trên tem của cuốn sách sẽ giao.
        </p>
        <div className="flex gap-2">
          <input
            aria-label="Mã trên tem"
            autoFocus
            required
            list="free-copies"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="VD: DL000123"
            className="flex-1 min-w-0 px-3 py-2 border border-gray-200 rounded-lg font-mono uppercase focus:ring-2 focus:ring-primary outline-none"
          />
          <datalist id="free-copies">
            {freeCodes.map((free) => <option key={free} value={free} />)}
          </datalist>
          <Button type="button" variant="secondary" onClick={() => setIsScanning((open) => !open)}>
            {isScanning ? 'Tắt camera' : 'Camera'}
          </Button>
        </div>
        {isScanning && (
          <QrScanner
            onScan={(text) => {
              setCode(text);
              setIsScanning(false);
            }}
          />
        )}
        {freeCodes.length > 0 && (
          <p className="text-sm text-gray-500">
            Đang rảnh: {freeCodes.slice(0, 8).map((free) => (
              <button key={free} type="button" onClick={() => setCode(free)} className="mr-2 font-mono text-primary hover:underline">
                {free}
              </button>
            ))}
            {freeCodes.length > 8 && `và ${freeCodes.length - 8} cuốn khác`}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="ghost" onClick={onClose}>Đóng</Button>
          <Button type="submit" isLoading={isSaving} disabled={!code.trim()}>Giao sách</Button>
        </div>
      </form>
    </Modal>
  );
}
