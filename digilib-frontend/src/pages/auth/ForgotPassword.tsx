import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { authService } from '@/services/auth.service';
import { getErrorMessage } from '@/lib/utils';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsSubmitting(true);
    try {
      setMessage(await authService.requestPasswordReset(email));
    } catch (err) {
      const isThrottled = (err as { response?: { status?: number } }).response?.status === 429;
      setError(
        isThrottled
          ? 'Bạn đã yêu cầu quá nhiều lần. Vui lòng thử lại sau.'
          : getErrorMessage(err, 'Không gửi được yêu cầu. Vui lòng thử lại.')
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-headline font-bold text-on-surface mb-2">Quên mật khẩu</h2>
      <p className="text-sm text-on-surface-variant mb-6">
        Nhập email đã đăng ký, chúng tôi sẽ gửi liên kết để bạn đặt mật khẩu mới.
      </p>

      {message ? (
        <p role="status" className="p-4 rounded-lg bg-primary/10 text-primary text-sm">{message}</p>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-6">
          {error && <p role="alert" className="text-error text-sm">{error}</p>}
          <div>
            <label htmlFor="email" className="block text-xs font-bold uppercase tracking-widest text-on-surface-variant mb-2 font-[family-name:var(--font-label)]">Địa chỉ Email</label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-4 py-3 bg-surface-container-highest border-none rounded-lg text-on-surface focus:ring-2 focus:ring-primary outline-none transition-all"
              placeholder="nguyenvana@email.com"
            />
          </div>
          <Button type="submit" size="lg" isLoading={isSubmitting} className="w-full">
            Gửi liên kết
          </Button>
        </form>
      )}

      <Link to="/login" className="block text-center mt-6 text-sm font-semibold text-primary hover:underline">
        Quay lại đăng nhập
      </Link>
    </div>
  );
}
