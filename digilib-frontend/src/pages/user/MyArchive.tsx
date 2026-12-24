import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import { useBorrowStore } from '@/stores/borrowStore';
import { useUIStore } from '@/stores/uiStore';
import { formatDate, formatDateTime, formatMoney, getErrorMessage, getImageUrl } from '@/lib/utils';
import { waitlistService } from '@/services/waitlist.service';
import { fineService } from '@/services/fine.service';
import { FINE_REASON } from '@/lib/borrowStatus';
import type { BorrowRecord, Fine, WaitlistEntry } from '@/types/book.types';
import '@/styles/view-transitions.css';

type TabType = 'borrowed' | 'returned' | 'overdue' | 'cancelled';

export default function MyArchivePage() {
  const { isAuthenticated, user } = useAuthStore();
  const { records, fetchRecords, cancelRecord, renewRecord, isLoading } = useBorrowStore();
  const { addToast } = useUIStore();
  const [activeTab, setActiveTab] = useState<TabType>('borrowed');
  const [now, setNow] = useState(() => Date.now());
  const [busyId, setBusyId] = useState<number | null>(null);
  const [fines, setFines] = useState<Fine[]>([]);
  const [waitlist, setWaitlist] = useState<WaitlistEntry[]>([]);
  const isAdminOrLibrarian = user?.role === 'admin' || user?.role === 'librarian';

  useEffect(() => {
    const timer = setInterval(() => {
      setNow(Date.now());
    }, 60000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (isAuthenticated && !isAdminOrLibrarian) {
      fetchRecords();
      fineService
        .getFines({ status: 'unpaid', page_size: 100 })
        .then((data) => setFines(data.results))
        .catch((err) => console.error('Failed to fetch fines:', err));
      waitlistService.getEntries().then(setWaitlist).catch((err) => console.error('Failed to fetch waitlist:', err));
    }
  }, [isAuthenticated, isAdminOrLibrarian, fetchRecords]);

  if (isAdminOrLibrarian) {
    return (
      <div className="max-w-screen-2xl mx-auto px-6 py-32 text-center">
        <span className="material-symbols-outlined text-8xl text-outline mb-6">admin_panel_settings</span>
        <h2 className="text-3xl font-bold mb-4">Khu vực dành cho Độc giả</h2>
        <p className="text-on-surface-variant">Admin và Thủ thư không sử dụng tính năng mượn sách cá nhân.</p>
      </div>
    );
  }

  const handleCancel = async (record: BorrowRecord) => {
    if (!window.confirm(`Hủy giữ chỗ cuốn "${record.book_title}"?`)) return;
    setBusyId(record.id);
    try {
      await cancelRecord(record.id);
      addToast('Đã hủy giữ chỗ', 'success');
    } catch (err) {
      addToast(getErrorMessage(err, 'Không hủy được. Vui lòng thử lại.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleLeaveWaitlist = async (entry: WaitlistEntry) => {
    if (!window.confirm(`Hủy đặt trước cuốn "${entry.book_title}"?`)) return;
    try {
      await waitlistService.leave(entry.id);
      setWaitlist((entries) => entries.filter((e) => e.id !== entry.id));
      addToast('Đã hủy đặt trước', 'success');
    } catch (err) {
      addToast(getErrorMessage(err, 'Không hủy được. Vui lòng thử lại.'), 'error');
    }
  };

  const handleRenew = async (record: BorrowRecord) => {
    setBusyId(record.id);
    try {
      const renewed = await renewRecord(record.id);
      addToast(`Đã gia hạn đến ${formatDate(renewed.due_date)}`, 'success');
    } catch (err) {
      addToast(getErrorMessage(err, 'Không gia hạn được. Vui lòng thử lại.'), 'error');
    } finally {
      setBusyId(null);
    }
  };

  const filteredRecords = records.filter((record) => {
    switch (activeTab) {
      case 'borrowed':
        return record.status === 'borrowed' || record.status === 'pending';
      case 'returned':
        return record.status === 'returned' || record.status === 'lost';
      case 'overdue':
        return record.status === 'overdue';
      case 'cancelled':
        return record.status === 'cancelled';
      default:
        return true;
    }
  });

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'borrowed':
        return { label: 'Đang mượn', class: 'bg-primary/90 backdrop-blur-md text-on-primary' };
      case 'pending':
        return { label: 'Chờ nhận', class: 'bg-secondary/90 backdrop-blur-md text-on-secondary' };
      case 'returned':
        return { label: 'Đã trả', class: 'bg-surface-container-highest/90 backdrop-blur-md text-on-surface-variant' };
      case 'overdue':
        return { label: 'Quá hạn', class: 'bg-error/90 backdrop-blur-md text-on-error' };
      case 'lost':
        return { label: 'Làm mất', class: 'bg-error/90 backdrop-blur-md text-on-error' };
      case 'cancelled':
        return { label: 'Đã hủy', class: 'bg-surface-container-highest/90 backdrop-blur-md text-on-surface-variant' };
      default:
        return { label: status, class: 'bg-surface-container text-on-surface-variant' };
    }
  };

  const getProgressPercentage = (record: BorrowRecord) => {
    if (record.status === 'returned' || record.status === 'lost') return 100;
    if (record.status === 'pending' || record.status === 'cancelled') return 0;

    const start = new Date(record.borrow_date).getTime();
    const end = new Date(record.due_date).getTime();
    const total = end - start;
    const elapsed = now - start;
    return Math.min(100, Math.max(0, (elapsed / total) * 100));
  };

  const getProgressColor = (percentage: number, status: string) => {
    if (status === 'returned') return 'bg-surface-container-highest';
    if (status === 'pending') return 'bg-secondary/30';
    if (status === 'overdue') return 'bg-error';
    if (percentage > 80) return 'bg-tertiary';
    if (percentage > 50) return 'bg-secondary';
    return 'bg-primary';
  };

  const getProgressLabel = (record: BorrowRecord) => {
    if (record.status === 'returned') {
      return { 
        text: 'Ngày trả thực tế', 
        days: record.return_date ? formatDate(record.return_date) : 'Đã trả', 
        color: 'text-on-surface-variant' 
      };
    }
    if (record.status === 'pending') {
      return { text: 'Trạng thái', days: 'Chờ thủ thư giao sách', color: 'text-secondary' };
    }
    if (record.status === 'cancelled') {
      return { text: 'Trạng thái', days: 'Đã hủy giữ chỗ', color: 'text-on-surface-variant' };
    }
    if (record.status === 'lost') {
      return { text: 'Trạng thái', days: 'Đã báo mất', color: 'text-error' };
    }
    if (record.status === 'overdue') {
      const overdueDays = Math.ceil((now - new Date(record.due_date).getTime()) / (1000 * 60 * 60 * 24));
      return { text: 'Quá hạn', days: `${Math.max(0, overdueDays)} ngày`, color: 'text-error' };
    }
    const remainingDays = Math.ceil((new Date(record.due_date).getTime() - now) / (1000 * 60 * 60 * 24));
    return { text: 'Thời gian còn lại', days: `${Math.max(0, remainingDays)} ngày`, color: 'text-primary' };
  };

  if (!isAuthenticated) {
    return (
      <div className="max-w-screen-2xl mx-auto px-6 md:px-12 pt-32 pb-20 text-center">
        <span className="material-symbols-outlined text-8xl text-outline mb-6">account_circle</span>
        <h2 className="font-headline text-3xl md:text-4xl font-bold text-on-surface mb-4">
          Vui lòng đăng nhập
        </h2>
        <p className="text-on-surface-variant mb-8 max-w-md mx-auto">
          Để xem tủ sách cá nhân của bạn, vui lòng đăng nhập hoặc tạo tài khoản mới.
        </p>
        <div className="flex gap-4 justify-center">
          <Link to="/login" className="px-8 py-3 bg-primary text-on-primary rounded-full font-semibold hover:bg-primary/90 transition-colors">
            Đăng nhập
          </Link>
          <Link to="/register" className="px-8 py-3 bg-secondary-container text-on-secondary-container rounded-full font-semibold hover:bg-secondary-container/80 transition-colors">
            Đăng ký
          </Link>
        </div>
      </div>
    );
  }

  const borrowedCount = records.filter(r => r.status === 'borrowed' || r.status === 'pending').length;

  return (
    <div className="max-w-screen-2xl mx-auto px-6 md:px-12 pt-28 pb-32">
      <header className="mb-12">
        <h1 className="font-headline font-extrabold text-4xl md:text-5xl tracking-tight text-on-surface mb-4">
          Tủ sách của tôi
        </h1>
        <p className="text-on-surface-variant text-lg max-w-2xl">
          Bạn đang có <span className="font-semibold text-primary">{borrowedCount}</span> cuốn sách chờ đọc.
        </p>
        <Link to="/favorites" className="inline-block mt-3 font-semibold text-primary hover:underline">Xem sách yêu thích</Link>
      </header>

      {fines.length > 0 && (
        <section className="mb-10 bg-error/5 border border-error/20 rounded-2xl p-6">
          <h2 className="font-headline font-bold text-xl mb-1">
            Tiền phạt chưa đóng: {formatMoney(fines.reduce((sum, fine) => sum + fine.amount, 0))}
          </h2>
          <p className="text-sm text-on-surface-variant mb-3">Vui lòng đóng tại quầy thư viện.</p>
          <ul className="text-sm space-y-1">
            {fines.map((fine) => (
              <li key={fine.id} className="flex justify-between gap-4">
                <span>{fine.book_title}: {FINE_REASON[fine.reason].toLowerCase()}</span>
                <span className="font-semibold whitespace-nowrap">{formatMoney(fine.amount)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {waitlist.length > 0 && (
        <section className="mb-10 bg-surface-container-low rounded-2xl p-6">
          <h2 className="font-headline font-bold text-xl mb-4">Đang đặt trước</h2>
          <ul className="divide-y divide-outline-variant/20">
            {waitlist.map((entry) => (
              <li key={entry.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <Link to={`/book/${entry.book_id}`} className="font-semibold hover:text-primary">{entry.book_title}</Link>
                  <p className="text-sm text-on-surface-variant">
                    Đứng thứ {entry.position} trong hàng chờ, đặt ngày {formatDate(entry.created_date)}
                  </p>
                </div>
                <button
                  onClick={() => handleLeaveWaitlist(entry)}
                  className="px-4 py-2 rounded-full bg-error/10 text-error hover:bg-error/20 text-sm font-semibold transition-colors"
                >
                  Hủy đặt trước
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex items-center gap-4 mb-10 overflow-x-auto pb-2 no-scrollbar">
        {[
          { key: 'borrowed' as TabType, label: 'Đang mượn', count: records.filter(r => r.status === 'borrowed' || r.status === 'pending').length },
          { key: 'returned' as TabType, label: 'Đã trả', count: records.filter(r => r.status === 'returned' || r.status === 'lost').length },
          { key: 'overdue' as TabType, label: 'Quá hạn', count: records.filter(r => r.status === 'overdue').length },
          { key: 'cancelled' as TabType, label: 'Đã hủy', count: records.filter(r => r.status === 'cancelled').length },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`
              px-6 py-2.5 rounded-full font-semibold text-sm transition-transform duration-200 active:scale-95 whitespace-nowrap
              ${activeTab === tab.key
                ? 'bg-primary text-on-primary'
                : 'bg-surface-container-low text-on-surface-variant hover:bg-surface-container-high'
              }
            `}
          >
            {tab.label}
            {tab.count > 0 && (
              <span className={`
                ml-2 px-2 py-0.5 rounded-full text-xs
                ${activeTab === tab.key ? 'bg-on-primary/20' : 'bg-surface-container-highest'}
              `}>
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="bg-surface-container-lowest rounded-xl p-5 animate-pulse">
              <div className="aspect-[3/4] bg-surface-container rounded-lg mb-5" />
              <div className="h-5 bg-surface-container rounded w-3/4 mb-2" />
              <div className="h-3 bg-surface-container rounded w-1/2 mb-4" />
              <div className="space-y-2">
                <div className="h-3 bg-surface-container rounded w-full" />
                <div className="h-3 bg-surface-container rounded w-3/4" />
              </div>
              <div className="mt-6 h-1.5 bg-surface-container rounded-full" />
            </div>
          ))}
        </div>
      ) : filteredRecords.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
          {filteredRecords.map((record, index) => {
            const percentage = getProgressPercentage(record);
            const statusInfo = getStatusBadge(record.status);
            const progressInfo = getProgressLabel(record);

            return (
              <article
                key={record.id}
                className="group bg-surface-container-lowest rounded-xl p-5 transition-all duration-300 hover:scale-[1.02] flex flex-col h-full border border-transparent hover:border-outline-variant/30 shadow-sm hover:shadow-xl"
                style={{
                  animationDelay: `${index * 80}ms`,
                  animation: 'fadeInUp 0.4s ease-out forwards',
                  opacity: 0,
                }}
              >
                <div className="relative aspect-[3/4] rounded-lg overflow-hidden mb-5 bg-surface-container">
                  {record.book_image ? (
                    <img
                      src={getImageUrl(record.book_image)}
                      alt={record.book_title}
                      className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-110"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-primary/10 to-primary-container/10">
                      <span className="material-symbols-outlined text-5xl text-primary/30">
                        menu_book
                      </span>
                    </div>
                  )}
                  <div className="absolute top-3 right-3">
                    <span className={`${statusInfo.class} text-[10px] font-bold px-3 py-1 rounded-full uppercase tracking-widest shadow-sm`}>
                      {statusInfo.label}
                    </span>
                  </div>
                </div>

                <div className="flex-grow">
                  <h3 className="font-headline font-bold text-xl text-on-surface group-hover:text-primary transition-colors mb-1 line-clamp-2">
                    {record.book_title}
                  </h3>
                  <p className="text-on-surface-variant text-sm mb-4 italic line-clamp-1">
                    {record.borrower_name}
                  </p>

                  <div className="space-y-2 text-xs font-medium text-on-surface-variant">
                    <div className="flex justify-between items-center">
                      <span>Ngày mượn</span>
                      <span className="text-on-surface">
                        {record.status === 'pending' ? 'Đang đợi xác nhận' : record.status === 'cancelled' ? '--/--/----' : formatDate(record.borrow_date)}
                      </span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span>{record.status === 'pending' ? 'Giữ chỗ đến' : 'Hạn trả'}</span>
                      <span className={`font-medium ${record.status === 'overdue' ? 'text-error' : 'text-on-surface'}`}>
                        {record.status === 'pending' ? formatDateTime(record.due_date) : record.status === 'cancelled' ? '--/--/----' : formatDate(record.due_date)}
                      </span>
                    </div>
                  </div>
                </div>

                {record.late_fee > 0 && (
                  <p className="mt-4 text-sm text-error font-semibold">Phạt trễ tạm tính: {formatMoney(record.late_fee)}</p>
                )}

                <div className="mt-6">
                  <div className={`flex justify-between items-center mb-1.5 text-[10px] font-bold uppercase tracking-tighter ${progressInfo.color}`}>
                    <span>{progressInfo.text}</span>
                    <span>{progressInfo.days}</span>
                  </div>
                  <div className="w-full h-1.5 bg-surface-container rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${getProgressColor(percentage, record.status)}`}
                      style={{ width: `${percentage}%` }}
                    />
                  </div>
                </div>

                <div className="mt-5 flex gap-2">
                  <Link
                    to={`/book/${record.book_id}`}
                    className="flex-1 py-2.5 rounded-full bg-surface-container-high hover:bg-primary hover:text-on-primary transition-all duration-300 text-sm font-semibold text-center"
                  >
                    Xem sách
                  </Link>
                  {record.status === 'pending' && (
                    <button
                      onClick={() => handleCancel(record)}
                      disabled={busyId === record.id}
                      className="flex-1 py-2.5 rounded-full bg-error/10 text-error hover:bg-error/20 transition-colors text-sm font-semibold disabled:opacity-50"
                    >
                      {busyId === record.id ? 'Đang hủy...' : 'Hủy giữ chỗ'}
                    </button>
                  )}
                  {record.renewals_left > 0 && (
                    <button
                      onClick={() => handleRenew(record)}
                      disabled={busyId === record.id}
                      title={`Còn ${record.renewals_left} lần gia hạn`}
                      className="flex-1 py-2.5 rounded-full bg-primary/10 text-primary hover:bg-primary/20 transition-colors text-sm font-semibold disabled:opacity-50"
                    >
                      {busyId === record.id ? 'Đang gia hạn...' : `Gia hạn (còn ${record.renewals_left})`}
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <div className="bg-surface-container-low rounded-2xl p-16 text-center">
          <div className="w-24 h-24 mx-auto mb-6 rounded-full bg-surface-container flex items-center justify-center">
            <span className="material-symbols-outlined text-5xl text-on-surface-variant">library_books</span>
          </div>
          <h3 className="font-headline text-2xl font-bold text-on-surface mb-3">
            Chưa có sách nào
          </h3>
          <p className="text-on-surface-variant mb-8 max-w-md mx-auto">
            {activeTab === 'borrowed' && 'Bạn chưa mượn cuốn sách nào. Hãy khám phá thư viện ngay!'}
            {activeTab === 'returned' && 'Bạn chưa trả cuốn sách nào.'}
            {activeTab === 'overdue' && 'Tuyệt vời! Bạn không có sách quá hạn nào.'}
            {activeTab === 'cancelled' && 'Bạn chưa hủy phiếu giữ chỗ nào.'}
          </p>
          <Link
            to="/"
            className="inline-flex items-center gap-2 px-8 py-3 bg-primary text-on-primary rounded-full font-semibold hover:bg-primary/90 transition-colors"
          >
            <span className="material-symbols-outlined">explore</span>
            Khám phá thư viện
          </Link>
        </div>
      )}
    </div>
  );
}