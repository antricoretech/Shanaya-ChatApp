'use client';

import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

type ModalProps = { open: boolean; title: string; onClose: () => void; children: React.ReactNode; className?: string; labelledBy?: string; placement?: 'center' | 'right' };

export function Modal({ open, title, onClose, children, className = '', labelledBy, placement = 'center' }: ModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const dialog = dialogRef.current;
    const focusable = () => dialog?.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])') ?? [];
    (focusable()[0] ?? dialog)?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); closeRef.current(); return; }
      if (event.key !== 'Tab' || !dialog) return;
      const elements = Array.from(focusable());
      if (!elements.length) { event.preventDefault(); dialog.focus(); return; }
      const first = elements[0]; const last = elements[elements.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => { document.removeEventListener('keydown', onKeyDown); previousFocus?.focus(); };
  }, [open]);

  if (!open) return null;
  return <div className={`fixed inset-0 z-50 flex bg-[var(--scrim)] p-3 sm:p-6 ${placement === 'right' ? 'items-stretch justify-end p-0' : 'items-center justify-center'}`} onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div ref={dialogRef} role="dialog" aria-modal="true" aria-label={labelledBy ? undefined : title} aria-labelledby={labelledBy} tabIndex={-1} className={`relative max-h-[95dvh] w-full overflow-y-auto rounded-[26px] border border-border bg-surface text-text outline-none shadow-2xl ${className}`}>
      <button onClick={onClose} aria-label="Close dialog" className="absolute right-3 top-3 z-20 grid h-11 w-11 place-items-center rounded-full border border-border bg-surface/90 text-text transition hover:border-accent"><X size={20}/></button>
      {children}
    </div>
  </div>;
}
