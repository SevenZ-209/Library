import { useState } from 'react';
import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import { cn } from '@/lib/utils';
import { ToastContainer } from '@/components/ui/Toast';


const NAV_ITEMS = [
  { path: '/admin', icon: 'dashboard', label: 'Tổng quan', adminOnly: true },
  { path: '/admin/books', icon: 'menu_book', label: 'Quản lý Sách' },
  { path: '/admin/borrows', icon: 'list_alt', label: 'Quản lý Mượn trả' },
  { path: '/admin/scan', icon: 'qr_code_scanner', label: 'Quét mã sách' },
  { path: '/admin/catalog', icon: 'category', label: 'Danh mục' },
  { path: '/admin/fines', icon: 'payments', label: 'Tiền phạt' },
  { path: '/admin/users', icon: 'group', label: 'Người dùng', adminOnly: true },
  { path: '/admin/settings', icon: 'tune', label: 'Quy định mượn', adminOnly: true },
];


export function AdminLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-surface">

      {isMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 lg:hidden"
          onClick={() => setIsMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        id="admin-menu"
        className={cn(
          'print:hidden w-64 bg-teal-50 flex flex-col py-8 px-4 border-r border-teal-100/10 fixed left-0 top-0 bottom-0 z-50 transition-all duration-200',
          'lg:visible lg:translate-x-0',
          isMenuOpen ? 'visible translate-x-0' : 'invisible -translate-x-full'
        )}
      >

        <Link to="/" className="mb-10 px-2 flex items-center gap-3 hover:opacity-80 transition-opacity cursor-pointer">
          <div className="w-10 h-10 bg-primary rounded-xl flex items-center justify-center shadow-md">
            <span className="material-symbols-outlined text-white" style={{ fontVariationSettings: "'FILL' 1" }}>
              library_books
            </span>
          </div>
          <div>
            <h1 className="font-headline font-extrabold text-2xl text-teal-900 tracking-tight">
              DigiLib
            </h1>
            <p className="text-[10px] uppercase tracking-widest text-primary font-bold font-[family-name:var(--font-label)]">
              Quay lại Trang chủ
            </p>
          </div>
        </Link>


        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.filter((item) => user?.role === 'admin' || !item.adminOnly).map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setIsMenuOpen(false)}
                className={cn(
                  'flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200 font-[family-name:var(--font-label)]',
                  isActive
                    ? 'bg-white text-teal-700 font-bold border-r-4 border-primary translate-x-1 shadow-sm'
                    : 'text-slate-600 hover:text-teal-600 hover:bg-teal-100/50'
                )}
              >
                <span
                  className={cn(
                    'material-symbols-outlined transition-transform duration-200',
                    !isActive && 'group-hover:translate-x-1'
                  )}
                >
                  {item.icon}
                </span>
                <span className="text-sm font-medium">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto pt-6 border-t border-teal-100/20 space-y-1">
          <button
            onClick={logout}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-error hover:bg-error/5 transition-all duration-200"
          >
            <span className="material-symbols-outlined">logout</span>
            <span className="text-sm font-medium font-[family-name:var(--font-label)]">Đăng xuất</span>
          </button>
        </div>
      </aside>

      <main className="print:!ml-0 lg:ml-64 flex-1 min-w-0 min-h-screen">

        <header className="print:hidden sticky top-0 z-30 bg-teal-50/85 backdrop-blur-xl flex justify-between items-center w-full px-4 lg:px-8 py-4 border-b border-teal-100/50">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setIsMenuOpen((open) => !open)}
              aria-label="Mở menu quản trị"
              aria-controls="admin-menu"
              aria-expanded={isMenuOpen}
              className="lg:hidden flex items-center justify-center w-10 h-10 rounded-full text-teal-700 hover:bg-teal-100/50"
            >
              <span className="material-symbols-outlined">menu</span>
            </button>
            <span className="text-teal-700 font-headline font-bold text-lg">DigiLib Admin</span>
            <span className="w-1 h-1 rounded-full bg-teal-300" />
            <span className="text-slate-500 font-medium text-sm font-[family-name:var(--font-label)]">
              {NAV_ITEMS.find((item) => item.path === location.pathname)?.label}
            </span>
          </div>

          <div className="flex items-center gap-6">

            <div className="flex items-center gap-4">
              <Link 
                to="/" 
                className="hidden md:flex items-center gap-2 text-primary bg-primary/10 hover:bg-primary/20 px-4 py-2 rounded-full transition-colors mr-2 text-sm font-bold font-[family-name:var(--font-label)]"
              >
                <span className="material-symbols-outlined text-[18px]">public</span>
                Xem trang web
              </Link>

              

              <button 
                onClick={() => navigate('/profile')}
                className="flex items-center gap-3 pl-4 border-l border-teal-100/50 hover:opacity-70 transition-opacity text-left cursor-pointer"
              >
                <div className="hidden sm:block">
                  <p className="text-xs font-bold text-teal-900 leading-none font-[family-name:var(--font-label)]">
                    {user?.first_name} {user?.last_name}
                  </p>
                  <p className="text-[10px] text-slate-500 mt-1 capitalize font-[family-name:var(--font-label)]">
                    {user?.role === 'librarian' ? 'Thủ thư' : user?.role || 'Admin'}
                  </p>
                </div>
                <div className="w-9 h-9 rounded-full bg-secondary-container flex items-center justify-center shadow-sm">
                  <span className="text-xs font-bold text-primary uppercase">
                    {user?.first_name?.[0]}{user?.last_name?.[0]}
                  </span>
                </div>
              </button>
            </div>
          </div>
        </header>

        <Outlet />
      </main>
      <ToastContainer />
    </div>
  );
}
