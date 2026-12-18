'use client';

import React from 'react';
import { AlertCircle, CheckCircle, X } from 'lucide-react';

interface AdminPageHeaderProps {
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}

export function AdminPageHeader({ title, subtitle, action }: AdminPageHeaderProps) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div>
        <h1 className="font-serif text-2xl font-semibold text-[#221A24]">{title}</h1>
        <p className="text-xs text-[#5E4F61] mt-1">{subtitle}</p>
      </div>
      {action}
    </div>
  );
}

interface AdminAlertBannersProps {
  error: string | null;
  success?: string | null;
  onClearError: () => void;
  onClearSuccess?: () => void;
}

export function AdminAlertBanners({
  error,
  success = null,
  onClearError,
  onClearSuccess,
}: AdminAlertBannersProps) {
  return (
    <>
      {error && (
        <div
          role="alert"
          className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between"
        >
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
          <button type="button" onClick={onClearError} aria-label="Dismiss error">
            <X size={14} />
          </button>
        </div>
      )}

      {success && (
        <div
          role="status"
          className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center justify-between"
        >
          <div className="flex items-center gap-2">
            <CheckCircle size={16} />
            <span>{success}</span>
          </div>
          <button type="button" onClick={onClearSuccess} aria-label="Dismiss status">
            <X size={14} />
          </button>
        </div>
      )}
    </>
  );
}
