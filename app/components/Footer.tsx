'use client';

import Link from 'next/link';
import { ArrowUpRight, ShieldCheck } from 'lucide-react';
import { ShanayaLogo } from './ShanayaLogo';
import { SHANAYA_SOCIAL_LINKS } from './SocialLinks';

const EXPLORE_LINKS = [
  { href: '/home', label: 'Home' },
  { href: '/chat', label: 'Chat' },
  { href: '/discover', label: 'Discover' },
  { href: '/moments', label: 'Moments' },
  { href: '/membership', label: 'Membership' },
  { href: '/credits', label: 'Wallet' },
] as const;

const LEGAL_LINKS = [
  { href: '/legal/about', label: 'About' },
  { href: '/legal/terms', label: 'Terms' },
  { href: '/legal/privacy', label: 'Privacy' },
  { href: '/legal/refund-policy', label: 'Refunds' },
  { href: '/legal/billing-policy', label: 'Billing' },
  { href: '/legal/community-guidelines', label: 'Safety' },
  { href: '/legal/support', label: 'Support' },
] as const;

export function Footer() {
  return (
    <footer className="mt-12 rounded-[28px] border border-[var(--border)] bg-[var(--surface)]/85 p-6 shadow-sm backdrop-blur-md sm:p-8">
      <div className="grid gap-8 md:grid-cols-12 md:gap-6">
        {/* Brand Column */}
        <div className="space-y-3 md:col-span-5">
          <Link href="/home" className="inline-flex items-center gap-3 focus:outline-none">
            <ShanayaLogo size={36} showWordmark showTagline />
          </Link>
          <p className="max-w-sm text-xs leading-relaxed text-[var(--muted)]">
            High-end aquatic fashion, sun-kissed luxury &amp; unhurried late-night talks from Shanaya&apos;s private South Delhi studio.
          </p>
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--raised)]/60 px-2.5 py-1 text-[11px] font-medium text-[var(--muted)]">
              <ShieldCheck size={12} className="text-[var(--accent)]" />
              18+ Private Space
            </span>
            <a
              href={SHANAYA_SOCIAL_LINKS.instagram}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Shanaya on Instagram (opens in new tab)"
              className="inline-flex min-h-[32px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1 text-[11px] font-medium text-[var(--text)] transition hover:border-[var(--accent)] hover:text-[var(--accent)]"
            >
              <span>Instagram</span>
              <ArrowUpRight size={11} />
            </a>
            <a
              href={SHANAYA_SOCIAL_LINKS.facebook}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Shanaya on Facebook (opens in new tab)"
              className="inline-flex min-h-[32px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1 text-[11px] font-medium text-[var(--text)] transition hover:border-[var(--accent)] hover:text-[var(--accent)]"
            >
              <span>Facebook</span>
              <ArrowUpRight size={11} />
            </a>
          </div>
        </div>

        {/* Explore Links */}
        <div className="md:col-span-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--muted)]">
            Explore
          </p>
          <nav aria-label="Footer navigation" className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1">
            {EXPLORE_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="inline-flex min-h-[36px] items-center text-xs text-[var(--muted)] transition hover:text-[var(--text)]"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        {/* Legal & Support */}
        <div className="md:col-span-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--muted)]">
            Legal &amp; Support
          </p>
          <nav aria-label="Legal and Support" className="mt-3 flex flex-wrap gap-x-4 gap-y-1">
            {LEGAL_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="inline-flex min-h-[36px] items-center text-xs text-[var(--muted)] transition hover:text-[var(--text)]"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>

      {/* Bottom Attribution Bar */}
      <div className="mt-6 flex flex-col items-center justify-between gap-2 border-t border-[var(--border)]/80 pt-4 text-center text-[11px] text-[var(--muted)] sm:flex-row sm:text-left">
        <span>&copy; {new Date().getFullYear()} Shanaya &middot; Your Private World</span>
        <span>
          Powered by{' '}
          <a
            href="https://antricore.in"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-medium text-[var(--text)] underline decoration-[var(--border)] underline-offset-4 transition hover:text-[var(--accent)] hover:decoration-[var(--accent)]"
          >
            <span>Antricore Tech Ventures</span>
            <ArrowUpRight size={11} />
          </a>
        </span>
      </div>
    </footer>
  );
}
