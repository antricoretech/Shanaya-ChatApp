'use client';

import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, Check, CheckCircle, ChevronDown, Search, X } from 'lucide-react';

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

export interface AdminSelectOption {
  value: string;
  label: string;
}

interface AdminSelectProps {
  value: string;
  onChange: (value: string) => void;
  options: AdminSelectOption[];
  placeholder?: string;
  ariaLabel?: string;
  disabled?: boolean;
  className?: string;
}

export function AdminSelect({
  value,
  onChange,
  options,
  placeholder = 'Select…',
  ariaLabel,
  disabled = false,
  className = '',
}: AdminSelectProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const selected = options.find((opt) => opt.value === value);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  return (
    <div ref={rootRef} className={`relative ${className}`}>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={ariaLabel}
        onClick={() => !disabled && setOpen((prev) => !prev)}
        className={`flex w-full items-center justify-between gap-2 rounded-xl border bg-white px-3.5 py-2 text-left text-xs font-medium text-[#221A24] transition focus:outline-none disabled:cursor-not-allowed disabled:opacity-50 ${
          open
            ? 'border-[#8E4B68] ring-2 ring-[#8E4B68]/15'
            : 'border-[#DFD3DC] hover:border-[#C5B4C2]'
        }`}
      >
        <span className={`truncate ${selected ? 'text-[#221A24]' : 'text-[#8A758E]'}`}>
          {selected ? selected.label : placeholder}
        </span>
        <ChevronDown
          size={14}
          className={`shrink-0 text-[#7A6B7D] transition-transform duration-200 ${open ? 'rotate-180 text-[#8E4B68]' : ''}`}
        />
      </button>

      {open && (
        <ul
          role="listbox"
          aria-label={ariaLabel}
          className="absolute left-0 right-0 z-50 mt-1.5 max-h-60 overflow-y-auto rounded-xl border border-[#E6DCE3] bg-white p-1 shadow-[0_14px_34px_rgba(34,26,36,0.14)]"
        >
          {options.map((opt) => {
            const isSelected = opt.value === value;
            return (
              <li key={opt.value} role="option" aria-selected={isSelected}>
                <button
                  type="button"
                  onClick={() => {
                    onChange(opt.value);
                    setOpen(false);
                  }}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-xs transition ${
                    isSelected
                      ? 'bg-[#F7ECF1] font-semibold text-[#8E4B68]'
                      : 'text-[#3A2E3D] hover:bg-[#FAF7F4]'
                  }`}
                >
                  <span className="truncate">{opt.label}</span>
                  {isSelected && <Check size={13} className="shrink-0 text-[#8E4B68]" />}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

interface AdminSearchBarProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
}

export function AdminSearchBar({
  value,
  onChange,
  placeholder = 'Search…',
  ariaLabel,
  className = '',
}: AdminSearchBarProps) {
  return (
    <div className={`relative w-full sm:w-72 ${className}`}>
      <Search
        size={14}
        className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#8A758E]"
      />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={ariaLabel || placeholder}
        className="h-10 w-full rounded-xl border border-[#DFD3DC] bg-white pl-9 pr-8 text-xs text-[#221A24] placeholder:text-[#8A758E] transition focus:border-[#8E4B68] focus:outline-none focus:ring-2 focus:ring-[#8E4B68]/15"
      />
      {value && (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => onChange('')}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-[#8A758E] transition hover:bg-[#F7ECF1] hover:text-[#221A24]"
        >
          <X size={13} />
        </button>
      )}
    </div>
  );
}
