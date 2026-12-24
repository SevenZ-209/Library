interface PaginationProps {
  page: number;
  totalPages: number;
  onChange: (page: number) => void;
}

export function Pagination({ page, totalPages, onChange }: PaginationProps) {
  if (totalPages <= 1) return null;

  const buttonClass =
    'w-9 h-9 flex items-center justify-center rounded-full bg-surface-container-high text-on-surface hover:bg-primary hover:text-on-primary transition-colors disabled:opacity-40 disabled:pointer-events-none';

  return (
    <nav aria-label="Phân trang" className="flex items-center justify-center gap-4 py-4">
      <button type="button" aria-label="Trang trước" className={buttonClass} disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <span className="material-symbols-outlined">chevron_left</span>
      </button>
      <span className="text-sm font-medium text-on-surface-variant">
        Trang {page} / {totalPages}
      </span>
      <button type="button" aria-label="Trang sau" className={buttonClass} disabled={page >= totalPages} onClick={() => onChange(page + 1)}>
        <span className="material-symbols-outlined">chevron_right</span>
      </button>
    </nav>
  );
}
