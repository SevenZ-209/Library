import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { NameListEditor } from '@/components/admin/NameListEditor';
import { Button } from '@/components/ui/Button';
import { Pagination } from '@/components/ui/Pagination';
import { getErrorMessage, getTotalPages } from '@/lib/utils';
import { categoryService, tagService } from '@/services/category.service';
import { collectionService } from '@/services/collection.service';
import { useUIStore } from '@/stores/uiStore';
import type { Collection } from '@/types/collection.types';

export default function ManageCatalogPage() {
  const { addToast } = useUIStore();
  const [collections, setCollections] = useState<Collection[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);

  const fetchCollections = useCallback(async () => {
    try {
      const data = await collectionService.getCollections({ page });
      setCollections(data.results);
      setTotalPages(getTotalPages(data.count));
    } catch (err) {
      if ((err as { response?: { status?: number } }).response?.status === 404 && page > 1) {
        setPage(page - 1);
        return;
      }
      addToast('Không tải được bộ sưu tập', 'error');
    }
  }, [page, addToast]);

  useEffect(() => {
    fetchCollections();
  }, [fetchCollections]);

  const run = async (action: () => Promise<void>, success: string) => {
    try {
      await action();
      addToast(success, 'success');
      await fetchCollections();
    } catch (err) {
      addToast(getErrorMessage(err, 'Không lưu được. Vui lòng thử lại.'), 'error');
    }
  };

  const handleDelete = (collection: Collection) => {
    if (!window.confirm(`Xóa bộ sưu tập "${collection.name}"? Sách bên trong vẫn còn trong kho.`)) return;
    run(() => collectionService.deleteCollection(collection.id), 'Đã xóa bộ sưu tập');
  };

  return (
    <div className="p-4 lg:p-8 max-w-7xl mx-auto space-y-6">
      <h1 className="font-headline font-extrabold text-3xl">Thể loại, tag, bộ sưu tập</h1>

      <div className="grid lg:grid-cols-2 gap-6 items-start">
        <NameListEditor title="Thể loại" noun="thể loại" service={categoryService} />
        <NameListEditor title="Tag" noun="tag" service={tagService} />
      </div>

      <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 className="font-headline font-bold text-xl">Bộ sưu tập</h2>
          <Link to="/collections" className="text-sm font-semibold text-primary hover:underline">Tạo bộ sưu tập</Link>
        </div>
        <ul className="divide-y divide-gray-100">
          {collections.map((collection) => (
            <li key={collection.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <Link to={`/collections/${collection.id}`} className="font-semibold hover:text-primary">{collection.name}</Link>
                <p className="text-sm text-gray-500">{collection.book_count} sách, tạo bởi {collection.curator_name ?? 'không rõ'}</p>
              </div>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={collection.is_featured}
                    onChange={(e) => {
                      const isFeatured = e.target.checked;
                      run(
                        () => collectionService.setFeatured(collection.id, isFeatured),
                        isFeatured ? 'Đã đưa lên nổi bật' : 'Đã bỏ khỏi nổi bật'
                      );
                    }}
                  />
                  Nổi bật
                </label>
                <Button size="sm" variant="ghost" className="text-error" onClick={() => handleDelete(collection)}>Xóa</Button>
              </div>
            </li>
          ))}
          {collections.length === 0 && <li className="py-6 text-center text-sm text-gray-500">Chưa có bộ sưu tập nào.</li>}
        </ul>
        <Pagination page={page} totalPages={totalPages} onChange={setPage} />
      </section>
    </div>
  );
}
