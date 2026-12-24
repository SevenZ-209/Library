import { useCallback, useEffect, useState } from 'react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Pagination } from '@/components/ui/Pagination';
import { useDebounce } from '@/hooks/useDebounce';
import { formatDate, formatMoney, getErrorMessage, getTotalPages } from '@/lib/utils';
import { userService } from '@/services/user.service';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import type { ManagedUser } from '@/types/auth.types';

const ROLES: Record<ManagedUser['role'], string> = { reader: 'Độc giả', librarian: 'Thủ thư', admin: 'Admin' };
const fieldClass = 'mt-1 w-full px-3 py-2 border border-gray-200 rounded-lg focus:ring-2 focus:ring-primary outline-none disabled:bg-gray-100';

interface EditUserModalProps {
  user: ManagedUser;
  onClose: () => void;
  onSaved: () => void;
}

function EditUserModal({ user, onClose, onSaved }: EditUserModalProps) {
  const { addToast } = useUIStore();
  const isSelf = useAuthStore((state) => state.user?.id) === user.id;
  const [form, setForm] = useState({
    last_name: user.last_name,
    first_name: user.first_name,
    email: user.email,
    phone: user.phone ?? '',
  });
  const [role, setRole] = useState(user.role);
  const [isActive, setIsActive] = useState(user.is_active);
  const [isSaving, setIsSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    try {
      await userService.updateUser(user.id, isSelf ? form : { ...form, role, is_active: isActive });
      addToast('Đã lưu tài khoản', 'success');
      onSaved();
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
      setIsSaving(false);
    }
  };

  const textField = (name: keyof typeof form, label: string, maxLength: number, type = 'text') => (
    <label className="block">
      <span className="font-semibold text-sm">{label}</span>
      <input
        type={type}
        maxLength={maxLength}
        value={form[name]}
        onChange={(e) => setForm({ ...form, [name]: e.target.value })}
        className={fieldClass}
      />
    </label>
  );

  return (
    <Modal title={`Tài khoản ${user.username}`} onClose={onClose}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid sm:grid-cols-2 gap-4">
          {textField('last_name', 'Họ', 150)}
          {textField('first_name', 'Tên', 150)}
          {textField('email', 'Email', 254, 'email')}
          {textField('phone', 'Số điện thoại', 15, 'tel')}
        </div>
        <label className="block">
          <span className="font-semibold text-sm">Vai trò</span>
          <select value={role} disabled={isSelf} onChange={(e) => setRole(e.target.value as ManagedUser['role'])} className={fieldClass}>
            {Object.entries(ROLES).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={isActive} disabled={isSelf} onChange={(e) => setIsActive(e.target.checked)} />
          Cho phép đăng nhập
        </label>
        {isSelf && <p className="text-sm text-gray-500">Bạn không thể tự đổi vai trò hoặc tự khóa tài khoản của mình.</p>}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="ghost" onClick={onClose}>Đóng</Button>
          <Button type="submit" isLoading={isSaving}>Lưu</Button>
        </div>
      </form>
    </Modal>
  );
}

export default function ManageUsersPage() {
  const { addToast } = useUIStore();
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 300);
  const [role, setRole] = useState('');
  const [active, setActive] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [editing, setEditing] = useState<ManagedUser | null>(null);

  const fetchUsers = useCallback(async () => {
    try {
      const data = await userService.getUsers({
        q: debouncedSearch || undefined,
        role: role || undefined,
        is_active: active || undefined,
        page,
      });
      setUsers(data.results);
      setTotalPages(getTotalPages(data.count));
    } catch (err) {
      if ((err as { response?: { status?: number } }).response?.status === 404 && page > 1) {
        setPage(page - 1);
        return;
      }
      addToast('Không tải được danh sách người dùng', 'error');
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, role, active, page, addToast]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const filterBy = (setter: (value: string) => void) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setter(e.target.value);
    setPage(1);
  };
  const filterClass = 'px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white';

  return (
    <div className="p-4 lg:p-8 max-w-7xl mx-auto space-y-6">
      <h1 className="font-headline font-extrabold text-3xl">Người dùng</h1>

      <div className="flex flex-col sm:flex-row gap-3">
        <input
          type="search"
          aria-label="Tìm người dùng"
          placeholder="Tìm tên, email, số điện thoại..."
          value={search}
          onChange={filterBy(setSearch)}
          className={`${filterClass} flex-1`}
        />
        <select aria-label="Lọc theo vai trò" value={role} onChange={filterBy(setRole)} className={filterClass}>
          <option value="">Mọi vai trò</option>
          {Object.entries(ROLES).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <select aria-label="Lọc theo trạng thái" value={active} onChange={filterBy(setActive)} className={filterClass}>
          <option value="">Mọi trạng thái</option>
          <option value="true">Đang hoạt động</option>
          <option value="false">Đã khóa</option>
        </select>
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50 text-xs font-semibold text-gray-500 uppercase tracking-wider">
            <tr>
              {['Tài khoản', 'Liên hệ', 'Vai trò', 'Đang mượn', 'Nợ phạt', 'Tham gia'].map((heading) => (
                <th key={heading} className="px-5 py-4 whitespace-nowrap">{heading}</th>
              ))}
              <th className="px-5 py-4"><span className="sr-only">Hành động</span></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {users.map((user) => (
              <tr key={user.id}>
                <td className="px-5 py-4">
                  <span className="font-medium">{user.username}</span>
                  <span className="block text-gray-500">{`${user.last_name} ${user.first_name}`.trim()}</span>
                </td>
                <td className="px-5 py-4">
                  {user.email}
                  <span className="block text-gray-500">{user.phone}</span>
                </td>
                <td className="px-5 py-4 whitespace-nowrap">
                  {ROLES[user.role]}
                  {!user.is_active && <Badge variant="error" size="sm" className="ml-2">Đã khóa</Badge>}
                </td>
                <td className="px-5 py-4">{user.borrowed_count}</td>
                <td className="px-5 py-4 whitespace-nowrap">{formatMoney(user.unpaid_fines)}</td>
                <td className="px-5 py-4 whitespace-nowrap">{formatDate(user.date_joined)}</td>
                <td className="px-5 py-4 text-right">
                  <Button size="sm" variant="secondary" onClick={() => setEditing(user)}>Sửa</Button>
                </td>
              </tr>
            ))}
            {users.length === 0 && (
              <tr>
                <td colSpan={7} className="px-5 py-12 text-center text-gray-500">
                  {isLoading ? 'Đang tải...' : 'Không có người dùng nào phù hợp.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Pagination page={page} totalPages={totalPages} onChange={setPage} />

      {editing && (
        <EditUserModal
          user={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            fetchUsers();
          }}
        />
      )}
    </div>
  );
}
