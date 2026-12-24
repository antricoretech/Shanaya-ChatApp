'use client';

import React, { useRef } from 'react';

interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  length?: number;
  disabled?: boolean;
  error?: boolean;
  autoFocus?: boolean;
}

export function OtpInput({
  value,
  onChange,
  length = 6,
  disabled = false,
  error = false,
  autoFocus = true,
}: OtpInputProps) {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length }, (_, idx) => value[idx] ?? '');

  const focusIndex = (idx: number) => {
    const target = inputRefs.current[Math.max(0, Math.min(length - 1, idx))];
    target?.focus();
    target?.select();
  };

  const handleChange = (idx: number, raw: string) => {
    const cleaned = raw.replace(/\D/g, '');
    if (!cleaned) {
      const next = digits.map((d, i) => (i === idx ? '' : d)).join('');
      onChange(next);
      return;
    }

    if (cleaned.length > 1) {
      // Handle autofill or multi-char paste into a single box
      const merged = cleaned.slice(0, length);
      onChange(merged);
      focusIndex(Math.min(length - 1, merged.length - 1));
      return;
    }

    const nextDigits = [...digits];
    nextDigits[idx] = cleaned;
    onChange(nextDigits.join(''));
    if (idx < length - 1) {
      focusIndex(idx + 1);
    }
  };

  const handleKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      e.preventDefault();
      if (digits[idx]) {
        const nextDigits = [...digits];
        nextDigits[idx] = '';
        onChange(nextDigits.join(''));
      } else if (idx > 0) {
        const nextDigits = [...digits];
        nextDigits[idx - 1] = '';
        onChange(nextDigits.join(''));
        focusIndex(idx - 1);
      }
    } else if (e.key === 'ArrowLeft' && idx > 0) {
      e.preventDefault();
      focusIndex(idx - 1);
    } else if (e.key === 'ArrowRight' && idx < length - 1) {
      e.preventDefault();
      focusIndex(idx + 1);
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, length);
    if (!pasted) return;
    onChange(pasted);
    focusIndex(Math.min(length - 1, pasted.length - 1));
  };

  return (
    <div className="flex items-center justify-between gap-2 sm:gap-2.5" role="group" aria-label="6-digit verification code">
      {digits.map((digit, idx) => (
        <input
          key={idx}
          ref={(el) => {
            inputRefs.current[idx] = el;
          }}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={idx === 0 ? length : 1}
          autoComplete={idx === 0 ? 'one-time-code' : 'off'}
          autoFocus={autoFocus && idx === 0}
          disabled={disabled}
          value={digit}
          onChange={(e) => handleChange(idx, e.target.value)}
          onKeyDown={(e) => handleKeyDown(idx, e)}
          onPaste={handlePaste}
          aria-label={`Digit ${idx + 1} of ${length}`}
          className={`h-12 w-full max-w-[48px] rounded-xl border text-center font-mono text-lg font-semibold shadow-sm transition focus:outline-none focus:ring-2 ${
            error
              ? 'border-[#E6677B] bg-rose-500/10 text-[var(--text)] focus:border-[#E6677B] focus:ring-[#E6677B]/30'
              : 'border-[var(--border)] bg-[var(--input-bg,var(--surface))] text-[var(--text)] focus:border-[var(--accent)] focus:ring-[var(--accent-soft,rgba(199,125,150,0.28))]'
          } disabled:opacity-50`}
        />
      ))}
    </div>
  );
}
