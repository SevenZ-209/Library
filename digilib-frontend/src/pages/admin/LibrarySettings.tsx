import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { formatDate, getErrorMessage } from '@/lib/utils';
import { policyService } from '@/services/policy.service';
import { useUIStore } from '@/stores/uiStore';
import type { LibraryPolicy } from '@/types/policy.types';

type PolicyField = Exclude<keyof LibraryPolicy, 'updated_date'>;

const FIELDS: { name: PolicyField; label: string; unit: string; hint: string; min: number; max: number }[] = [
  { name: 'max_active_borrows', label: 'Số cuốn tối đa', unit: 'cuốn', min: 1, max: 50, hint: 'Tính cả sách đang mượn, giữ chỗ và đặt trước của một độc giả.' },
  { name: 'hold_hours', label: 'Thời gian giữ chỗ', unit: 'giờ', min: 1, max: 720, hint: 'Quá hạn mà chưa đến nhận thì phiếu tự hủy.' },
  { name: 'loan_days', label: 'Thời gian mượn', unit: 'ngày', min: 1, max: 365, hint: 'Tính từ lúc thủ thư giao sách.' },
  { name: 'max_renewals', label: 'Số lần gia hạn', unit: 'lần', min: 0, max: 20, hint: 'Cho mỗi phiếu mượn. Đặt 0 để không cho gia hạn.' },
  { name: 'renewal_days', label: 'Mỗi lần gia hạn thêm', unit: 'ngày', min: 1, max: 365, hint: 'Cộng vào hạn trả đang có. Sách đã quá hạn không gia hạn được.' },
  { name: 'fine_per_day', label: 'Phạt trễ mỗi ngày', unit: 'đồng', min: 0, max: 1000000, hint: 'Tính cho từng cuốn, theo mức đang đặt vào lúc trả sách. Đặt 0 để không phạt.' },
  { name: 'max_unpaid_fines', label: 'Nợ phạt được phép', unit: 'đồng', min: 0, max: 100000000, hint: 'Nợ quá số này thì phải đóng phạt mới được mượn tiếp.' },
];

export default function LibrarySettingsPage() {
  const { addToast } = useUIStore();
  const [policy, setPolicy] = useState<LibraryPolicy | null>(null);
  const [values, setValues] = useState<Partial<Record<PolicyField, string>>>({});
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    policyService
      .getPolicy()
      .then(setPolicy)
      .catch(() => addToast('Không tải được quy định', 'error'));
  }, [addToast]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      const changes = Object.fromEntries(Object.entries(values).map(([name, value]) => [name, Number(value)]));
      setPolicy(await policyService.updatePolicy(changes));
      setValues({});
      addToast('Đã lưu quy định', 'success');
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được quy định'), 'error');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="p-4 lg:p-8 max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="font-headline font-extrabold text-3xl">Quy định mượn sách</h1>
        <p className="text-on-surface-variant mt-1">
          Áp dụng cho các phiếu tạo từ lúc lưu. Phiếu đang có giữ nguyên hạn cũ.
        </p>
      </div>

      {policy && (
        <form onSubmit={handleSubmit} className="bg-white rounded-xl shadow-sm border border-gray-100 divide-y divide-gray-100">
          {FIELDS.map(({ name, label, unit, hint, min, max }) => (
            <div key={name} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <label htmlFor={name} className="font-semibold text-gray-900">{label}</label>
                <p id={`${name}-hint`} className="text-sm text-gray-500">{hint}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <input
                  id={name}
                  type="number"
                  required
                  min={min}
                  max={max}
                  aria-describedby={`${name}-hint`}
                  value={values[name] ?? policy[name]}
                  onChange={(e) => setValues((current) => ({ ...current, [name]: e.target.value }))}
                  className="w-32 px-3 py-2 border border-gray-200 rounded-lg text-right focus:ring-2 focus:ring-primary outline-none"
                />
                <span className="w-12 text-sm text-gray-500">{unit}</span>
              </div>
            </div>
          ))}
          <div className="p-5 flex items-center justify-between gap-4">
            <span className="text-sm text-gray-500">Sửa lần cuối {formatDate(policy.updated_date)}</span>
            <Button type="submit" isLoading={isSaving} disabled={Object.keys(values).length === 0}>
              Lưu quy định
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
