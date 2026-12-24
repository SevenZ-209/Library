import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookCard } from '@/components/books/BookCard';
import { Pagination } from '@/components/ui/Pagination';
import { getTotalPages } from '@/lib/utils';
import { bookService } from '@/services/book.service';
import { useUIStore } from '@/stores/uiStore';
import type { Book } from '@/types/book.types';

export default function FavoritesPage() {
  const { addToast } = useUIStore();
  const [books, setBooks] = useState<Book[] | null>(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);

  useEffect(() => {
    bookService
      .getFavorites(page)
      .then((data) => {
        setBooks(data.results);
        setTotalPages(getTotalPages(data.count));
      })
      .catch(() => addToast('Không tải được sách yêu thích', 'error'));
  }, [page, addToast]);

  return (
    <div className="max-w-screen-2xl mx-auto px-6 md:px-12 pt-28 pb-32">
      <h1 className="font-headline font-extrabold text-4xl md:text-5xl tracking-tight mb-10">Sách yêu thích</h1>
      {books?.length === 0 ? (
        <p className="text-on-surface-variant">
          Bạn chưa lưu cuốn nào. Bấm hình trái tim ở trang sách để lưu lại.{' '}
          <Link to="/" className="text-primary font-semibold hover:underline">Khám phá thư viện</Link>
        </p>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-6">
          {books?.map((book, index) => <BookCard key={book.id} book={book} index={index} />)}
        </div>
      )}
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </div>
  );
}
