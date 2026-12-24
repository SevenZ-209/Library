import { useCallback, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { getErrorMessage } from '@/lib/utils';
import type { NameService } from '@/services/category.service';
import { useUIStore } from '@/stores/uiStore';
import type { Category } from '@/types/book.types';

interface NameListEditorProps {
  title: string;
  /** Tên gọi trong câu, ví dụ "thể loại". */
  noun: string;
  service: NameService;
}

const inputClass = 'flex-1 min-w-0 px-3 py-2 border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-primary outline-none';

export function NameListEditor({ title, noun, service }: NameListEditorProps) {
  const { addToast } = useUIStore();
  const [items, setItems] = useState<Category[]>([]);
  const [newName, setNewName] = useState('');
  const [editing, setEditing] = useState<{ id: number; name: string } | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const fetchItems = useCallback(
    () => service.getAll().then(setItems).catch(() => addToast(`Không tải được ${noun}`, 'error')),
    [service, noun, addToast]
  );

  useEffect(() => {
    fetchItems();
  }, [fetchItems]);

  const run = async (action: () => Promise<unknown>, success: string) => {
    setIsBusy(true);
    try {
      await action();
      addToast(success, 'success');
      setEditing(null);
      await fetchItems();
      return true;
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
      return false;
    } finally {
      setIsBusy(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => service.create(newName.trim()), `Đã thêm ${noun}`)) setNewName('');
  };

  const handleRename = (e: React.FormEvent) => {
    e.preventDefault();
    if (editing) run(() => service.rename(editing.id, editing.name.trim()), 'Đã đổi tên');
  };

  const handleRemove = (item: Category) => {
    const note = item.book_count ? ` Đang gắn với ${item.book_count} đầu sách.` : '';
    if (window.confirm(`Xóa ${noun} "${item.name}"?${note}`)) run(() => service.remove(item.id), `Đã xóa ${noun}`);
  };

  return (
    <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
      <h2 className="font-headline font-bold text-xl mb-4">{title}</h2>
      <form onSubmit={handleCreate} className="flex gap-2 mb-3">
        <input
          aria-label={`Tên ${noun} mới`}
          placeholder={`Thêm ${noun}`}
          required
          maxLength={100}
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          className={inputClass}
        />
        <Button type="submit" size="sm" disabled={isBusy || !newName.trim()}>Thêm</Button>
      </form>
      <ul className="divide-y divide-gray-100">
        {items.map((item) => (
          <li key={item.id} className="py-2">
            {editing?.id === item.id ? (
              <form onSubmit={handleRename} className="flex gap-2">
                <input
                  aria-label={`Tên mới của ${item.name}`}
                  autoFocus
                  required
                  maxLength={100}
                  value={editing.name}
                  onChange={(e) => setEditing({ id: item.id, name: e.target.value })}
                  className={inputClass}
                />
                <Button type="submit" size="sm" disabled={isBusy || !editing.name.trim()}>Lưu</Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(null)}>Thôi</Button>
              </form>
            ) : (
              <div className="flex items-center justify-between gap-2">
                <span className="min-w-0 break-words">
                  {item.name} <span className="text-sm text-gray-500">({item.book_count ?? 0} sách)</span>
                </span>
                <span className="shrink-0">
                  <Button size="sm" variant="ghost" onClick={() => setEditing({ id: item.id, name: item.name })}>Sửa</Button>
                  <Button size="sm" variant="ghost" className="text-error" disabled={isBusy} onClick={() => handleRemove(item)}>Xóa</Button>
                </span>
              </div>
            )}
          </li>
        ))}
        {items.length === 0 && <li className="py-6 text-center text-sm text-gray-500">Chưa có {noun} nào.</li>}
      </ul>
    </section>
  );
}
