'use client';

import { Check } from 'lucide-react';
import type { ThemeName } from '../../../lib/theme-context';

interface ThemePreviewProps {
  themeId: ThemeName;
  name: string;
  tagline: string;
  selected: boolean;
  disabled?: boolean;
  onSelect: (themeId: ThemeName) => void;
}

const SWATCHES: Record<ThemeName, { bg: string; surface: string; raised: string; text: string; accent: string; border: string }> = {
  atelier: {
    bg: '#FAF7F4',
    surface: '#FFFFFF',
    raised: '#F3E4EB',
    text: '#221D24',
    accent: '#7A3459',
    border: '#E9E0E3',
  },
  'rose-midnight': {
    bg: '#17141D',
    surface: '#231E2A',
    raised: '#2D2534',
    text: '#FCF2F0',
    accent: '#EDABC2',
    border: '#39303E',
  },
};

export function ThemePreview({ themeId, name, tagline, selected, disabled, onSelect }: ThemePreviewProps) {
  const s = SWATCHES[themeId];
  return (
    <button
      type="button"
      onClick={() => onSelect(themeId)}
      disabled={disabled}
      aria-pressed={selected}
      className={`group flex w-full flex-col overflow-hidden rounded-[22px] border text-left transition active:scale-[0.99] ${
        selected
          ? 'border-accent bg-selected/60 ring-2 ring-accent/40'
          : 'border-border bg-surface hover:border-accent/50'
      }`}
    >
      {/* Live Mini Screen Preview */}
      <div
        className="w-full p-4"
        style={{ backgroundColor: s.bg, borderBottom: `1px solid ${s.border}` }}
      >
        <div
          className="rounded-2xl p-3 shadow-sm"
          style={{ backgroundColor: s.surface, border: `1px solid ${s.border}` }}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-serif text-base font-semibold" style={{ color: s.text }}>
              Shanaya
            </span>
            <span
              className="rounded-full px-2.5 py-0.5 text-[10px] font-semibold"
              style={{
                backgroundColor: s.accent,
                color: themeId === 'atelier' ? '#FFFFFF' : '#2F1623',
              }}
            >
              Active
            </span>
          </div>
          <div
            className="mt-2.5 rounded-xl px-2.5 py-2 text-xs"
            style={{ backgroundColor: s.raised, color: s.text }}
          >
            “Hey… just wrapped up sketching at my Delhi studio.”
          </div>
        </div>
      </div>

      {/* Label & Selection Indicator */}
      <div className="flex w-full items-center justify-between gap-3 p-4">
        <div className="min-w-0">
          <p className="font-serif text-xl font-semibold text-text">{name}</p>
          <p className="mt-0.5 text-xs text-muted">{tagline}</p>
        </div>
        <span
          className={`grid h-7 w-7 shrink-0 place-items-center rounded-full border transition ${
            selected
              ? 'border-accent bg-accent text-on-accent'
              : 'border-border bg-surface text-transparent'
          }`}
        >
          <Check size={15} />
        </span>
      </div>
    </button>
  );
}
