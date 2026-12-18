'use client';

import Link from 'next/link';
import { ArrowLeft, Palette, Sparkles } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import { useTheme } from '../../../lib/theme-context';
import { ThemePreview } from '../../components/ui/ThemePreview';
import { StatusState } from '../../components/ui/StatusState';
import { Button } from '../../components/ui/Button';

export default function ProfileAppearancePage() {
  const { user } = useAuth();
  const { theme, source, saving, error, setTheme, retrySync } = useTheme();

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/profile"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-border bg-surface px-3.5 py-2 text-xs font-medium text-text transition hover:border-accent"
        >
          <ArrowLeft size={15} />
          <span>Back to Profile</span>
        </Link>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-raised/60 px-3 py-1 text-xs font-medium text-accent">
          <Palette size={13} />
          <span>Active: {theme === 'atelier' ? 'Atelier' : 'Rose Midnight'}</span>
        </span>
      </div>

      <section className="panel space-y-5 p-5 sm:p-7">
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-accent">
            Personalization
          </p>
          <h2 className="font-serif text-3xl font-semibold text-text sm:text-4xl">
            Appearance
          </h2>
          <p className="text-sm leading-relaxed text-muted">
            Switch between Atelier and Rose Midnight at any time. Both themes are included free for every account and apply immediately without interrupting your chat.
          </p>
        </div>

        {error && (
          <StatusState
            tone="error"
            message={error}
            action={
              <Button variant="outline" onClick={retrySync} className="text-xs">
                Retry sync
              </Button>
            }
          />
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <ThemePreview
            themeId="atelier"
            name="Atelier"
            tagline="Warm ivory editorial daylight with plum-rose accents."
            selected={theme === 'atelier'}
            onSelect={(next) => setTheme(next)}
          />
          <ThemePreview
            themeId="rose-midnight"
            name="Rose Midnight"
            tagline="Deep romantic noir with soft blush highlights."
            selected={theme === 'rose-midnight'}
            onSelect={(next) => setTheme(next)}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4 text-xs text-muted">
          <span className="inline-flex items-center gap-1.5">
            <Sparkles size={13} className="text-champagne" />
            {saving
              ? 'Saving preference…'
              : user
                ? source === 'account'
                  ? 'Synced to your account across devices.'
                  : 'Using default Atelier theme until you choose another.'
                : 'Saved on this device. Sign in to sync across devices.'}
          </span>
        </div>
      </section>
    </div>
  );
}
