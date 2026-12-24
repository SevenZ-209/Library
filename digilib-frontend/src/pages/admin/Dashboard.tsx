import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { formatMoney } from '@/lib/utils';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import { bookService } from '@/services/book.service';
import { StatsGrid } from '@/components/admin/StatsGrid';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import type { DashboardStats } from '@/types/book.types';

export default function DashboardPage() {
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const { addToast } = useUIStore();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);


  const fetchData = useCallback(async () => {
    setIsLoading(true);
    try {
      const statsData = await bookService.getDashboardStats();
      setStats(statsData);

    } catch {
      addToast('Không thể tải dữ liệu', 'error');
    } finally {
      setIsLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    if (user?.role === 'librarian') {
      navigate('/admin/books', { replace: true });
      return;
    }
    fetchData();
  }, [user, navigate, fetchData]);



  return (
    <div className="p-4 lg:p-8 space-y-8 max-w-7xl mx-auto">
      <div>
        <h2 className="font-headline font-extrabold text-3xl text-on-surface">Tổng quan Thư viện</h2>
      </div>

      <StatsGrid stats={stats} isLoading={isLoading} />

      {!!stats?.unpaid_fines && (
        <Link to="/admin/fines" className="flex justify-between items-center gap-4 bg-surface-container-lowest p-5 rounded-xl hover:bg-surface-container-low transition-colors">
          <span className="font-semibold">Tiền phạt chưa thu</span>
          <span className="font-headline font-extrabold text-xl text-error">{formatMoney(stats.unpaid_fines)}</span>
        </Link>
      )}

      <div className="bg-surface-container-low p-4 lg:p-8 rounded-xl h-96">
        <h3 className="font-headline font-extrabold text-xl mb-6">Biểu đồ mượn sách</h3>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={stats?.chart_data || []}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip cursor={{ fill: 'rgba(0,104,95,0.1)' }} />
            <Bar dataKey="borrows" fill="var(--color-primary)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

    </div>
  );
}