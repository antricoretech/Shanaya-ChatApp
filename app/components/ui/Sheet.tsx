'use client';

import type { ReactNode } from 'react';
import { Modal } from '../Modal';

interface SheetProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  className?: string;
}

export function Sheet({ open, title, onClose, children, className = '' }: SheetProps) {
  return (
    <Modal
      open={open}
      title={title}
      onClose={onClose}
      className={`max-w-lg sm:rounded-[26px] rounded-t-[26px] rounded-b-none sm:rounded-b-[26px] pb-[max(16px,env(safe-area-inset-bottom))] ${className}`}
    >
      {children}
    </Modal>
  );
}
