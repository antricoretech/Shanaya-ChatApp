'use client';

export function AutoScrollRow({
  children,
  className = '',
}: {
  children: React.ReactNode;
  className?: string;
  speed?: number;
}) {
  return (
    <div className={`group relative overflow-hidden ${className}`}>
      <div className="animate-marquee-left flex">
        <div className="flex shrink-0 gap-4 pr-4">{children}</div>
        <div className="flex shrink-0 gap-4 pr-4" aria-hidden="true">
          {children}
        </div>
      </div>
    </div>
  );
}
