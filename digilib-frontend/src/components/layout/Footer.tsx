import { Link } from 'react-router-dom';

export function Footer() {
  return (
    <footer className="bg-surface-container-low py-12 px-8 mt-auto">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-center max-w-7xl mx-auto">
        <div>
          <span className="font-headline font-bold text-xl text-on-surface block mb-2">
            DigiLib
          </span>
          <p className="font-body text-sm leading-relaxed text-on-surface-variant">
            © {new Date().getFullYear()} The Curated Archive. A Living Gallery of Knowledge.
          </p>
        </div>
        <div className="flex flex-wrap gap-6 md:justify-end">
          <Link to="/" className="font-body text-sm text-on-surface-variant hover:text-primary transition-colors">
            Trang chủ
          </Link>
          <Link to="/collections" className="font-body text-sm text-on-surface-variant hover:text-primary transition-colors">
            Bộ sưu tập
          </Link>
          <Link to="/my-archive" className="font-body text-sm text-on-surface-variant hover:text-primary transition-colors">
            Tủ sách của tôi
          </Link>
        </div>
      </div>
    </footer>
  );
}
