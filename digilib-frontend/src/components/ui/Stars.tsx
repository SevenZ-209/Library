interface StarsProps {
  /** 0 đến 5, làm tròn khi vẽ. */
  value: number;
  className?: string;
}

export function Stars({ value, className = 'text-base' }: StarsProps) {
  const filled = Math.round(value);
  return (
    <span role="img" aria-label={`${value.toLocaleString('vi-VN', { maximumFractionDigits: 1 })} trên 5 sao`} className={`whitespace-nowrap ${className}`}>
      <span className="text-amber-500">{'★'.repeat(filled)}</span>
      <span className="text-outline-variant">{'★'.repeat(5 - filled)}</span>
    </span>
  );
}
