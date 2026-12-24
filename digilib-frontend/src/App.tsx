import { useEffect } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import { MainLayout } from '@/components/layout/MainLayout';
import { AuthLayout } from '@/components/layout/AuthLayout';
import { AdminLayout } from '@/components/layout/AdminLayout';
import { PrivateRoute } from '@/components/layout/PrivateRoute';
import { ErrorBoundary } from '@/components/ui/ErrorBoundary';

import HomePage from '@/pages/home';
import CollectionsPage from '@/pages/collections/Collections';
import CollectionDetailPage from '@/pages/collections/CollectionDetail';
import BookDetailPage from '@/pages/books/BookDetail';
import LoginPage from '@/pages/auth/Login';
import RegisterPage from '@/pages/auth/Register';
import ForgotPasswordPage from '@/pages/auth/ForgotPassword';
import ResetPasswordPage from '@/pages/auth/ResetPassword';
import ProfilePage from '@/pages/user/Profile';
import MyArchivePage from '@/pages/user/MyArchive';
import FavoritesPage from '@/pages/user/Favorites';
import NotFoundPage from '@/pages/error/NotFound';
import DashboardPage from '@/pages/admin/Dashboard';
import ManageBooksPage from '@/pages/admin/ManageBooks';
import ManageBorrowRecordsPage from '@/pages/admin/ManageBorrowRecords';
import ManageFinesPage from '@/pages/admin/ManageFines';
import ManageCatalogPage from '@/pages/admin/ManageCatalog';
import ManageUsersPage from '@/pages/admin/ManageUsers';
import BookCopiesPage from '@/pages/admin/BookCopies';
import ScanCopyPage from '@/pages/admin/ScanCopy';
import LibrarySettingsPage from '@/pages/admin/LibrarySettings';

import '@/styles/view-transitions.css';
import '@/styles/animations.css';
import '@/styles/global.css';

export default function App() {
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const isHydrated = useAuthStore((state) => state.isHydrated);

  useEffect(() => {
    if (isHydrated) checkAuth();
  }, [isHydrated, checkAuth]);

  return (
    <ErrorBoundary>
      <BrowserRouter>
        <Routes>
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password/:uid/:token" element={<ResetPasswordPage />} />
          </Route>

          <Route element={<MainLayout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/book/:id" element={<BookDetailPage />} />
            <Route path="/collections" element={<CollectionsPage />} />
            <Route path="/collections/:id" element={<CollectionDetailPage />} />
            <Route path="/my-archive" element={<MyArchivePage />} />
            <Route path="/search" element={<HomePage />} />
            <Route
              path="/favorites"
              element={
                <PrivateRoute>
                  <FavoritesPage />
                </PrivateRoute>
              }
            />
            <Route
              path="/profile"
              element={
                <PrivateRoute>
                  <ProfilePage />
                </PrivateRoute>
              }
            />
          </Route>

          <Route
            path="/admin"
            element={
              <PrivateRoute allowedRoles={['admin', 'librarian']}>
                <AdminLayout />
              </PrivateRoute>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="books" element={<ManageBooksPage />} />
            <Route path="books/:id/copies" element={<BookCopiesPage />} />
            <Route path="scan" element={<ScanCopyPage />} />
            <Route path="borrows" element={<ManageBorrowRecordsPage />} />
            <Route path="fines" element={<ManageFinesPage />} />
            <Route path="catalog" element={<ManageCatalogPage />} />
            <Route
              path="users"
              element={
                <PrivateRoute allowedRoles={['admin']}>
                  <ManageUsersPage />
                </PrivateRoute>
              }
            />
            <Route
              path="settings"
              element={
                <PrivateRoute allowedRoles={['admin']}>
                  <LibrarySettingsPage />
                </PrivateRoute>
              }
            />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
