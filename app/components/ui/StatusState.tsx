import type { ReactNode } from 'react';

interface StatusStateProps {
  tone?: 'info' | 'error' | 'empty';
  title?: string;
  message: string;
  action?: ReactNode;
}

export function StatusState({ tone = 'info', title, message, action }: StatusStateProps) {
  const toneClass =
    tone === 'error'
      ? 'border-danger/35 bg-danger/10 text-danger'
      : 'border-border bg-surface text-muted';

  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`rounded-2xl border p-4 text-sm ${toneClass}`}
    >
      {title && <p className="font-semibold text-text">{title}</p>}
      <p className={title ? 'mt-1' : ''}>{message}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}
