import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { authService } from '@/services/auth.service';
import { getErrorMessage } from '@/lib/utils';

export default function ResetPasswordPage() {
  const { uid = '', token = '' } = useParams<{ uid: string; token: string }>();
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== confirm) {
      setError('Mật khẩu không khớp');
      return;
    }
    setError('');
    setIsSubmitting(true);
    try {
      setMessage(await authService.confirmPasswordReset(uid, token, password));
    } catch (err) {
      setError(getErrorMessage(err, 'Không đặt lại được mật khẩu. Vui lòng thử lại.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-headline font-bold text-on-surface mb-6">Đặt mật khẩu mới</h2>

      {message ? (
        <p role="status" className="p-4 rounded-lg bg-primary/10 text-primary text-sm">{message}</p>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-6">
          {error && <p role="alert" className="text-error text-sm">{error}</p>}
          <div>
            <label htmlFor="password" className="block text-xs font-bold uppercase tracking-widest text-on-surface-variant mb-2 font-[family-name:var(--font-label)]">Mật khẩu mới</label>
            <input
              id="password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-3 bg-surface-container-highest border-none rounded-lg text-on-surface focus:ring-2 focus:ring-primary outline-none transition-all"
            />
          </div>
          <div>
            <label htmlFor="confirm" className="block text-xs font-bold uppercase tracking-widest text-on-surface-variant mb-2 font-[family-name:var(--font-label)]">Xác nhận mật khẩu</label>
            <input
              id="confirm"
              type="password"
              required
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              className="w-full px-4 py-3 bg-surface-container-highest border-none rounded-lg text-on-surface focus:ring-2 focus:ring-primary outline-none transition-all"
            />
          </div>
          <Button type="submit" size="lg" isLoading={isSubmitting} className="w-full">
            Lưu mật khẩu
          </Button>
        </form>
      )}

      <Link to="/login" className="block text-center mt-6 text-sm font-semibold text-primary hover:underline">
        Đến trang đăng nhập
      </Link>
    </div>
  );
}
