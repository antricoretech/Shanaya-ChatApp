'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowUpRight, ShieldCheck } from 'lucide-react';
import { ShanayaLogo } from './ShanayaLogo';
import { SocialLinks } from './SocialLinks';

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

interface FooterPolicyItem {
  slug: string;
  short_label?: string;
  title?: string;
  is_active?: boolean;
  show_in_footer?: boolean;
}

export function Footer() {
  const [legalLinks, setLegalLinks] = useState<Array<{ href: string; label: string }>>([...LEGAL_LINKS]);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/legal-policies', { cache: 'no-store' })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { items?: FooterPolicyItem[] } | null) => {
        if (!active || !data || !Array.isArray(data.items) || data.items.length === 0) return;
        const dynamic = data.items
          .filter((p) => p.is_active !== false && p.show_in_footer !== false && p.slug)
          .map((p) => ({
            href: `/legal/${p.slug}`,
            label: p.short_label || p.title || p.slug,
          }));
        if (dynamic.length > 0) setLegalLinks(dynamic);
      })
      .catch(() => {
        // Keep static fallback links if API is unavailable.
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <footer className="mt-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)]/80 px-4 py-3 backdrop-blur-md sm:px-5">
      {/* Row 1: Brand + Explore + Social */}
      <div className="flex flex-col items-center justify-between gap-2.5 lg:flex-row lg:gap-4">
        <div className="flex items-center gap-2.5">
          <Link href="/home" className="inline-flex items-center gap-2 focus:outline-none">
            <ShanayaLogo size={24} showWordmark={false} />
            <span className="font-serif text-sm font-semibold tracking-tight text-[var(--text)]">
              Shanaya
            </span>
          </Link>
          <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--raised)]/60 px-2 py-0.5 text-[10px] font-medium text-[var(--muted)]">
            <ShieldCheck size={10} className="text-[var(--accent)]" />
            18+
          </span>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
          {EXPLORE_LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-xs font-medium text-[var(--muted)] transition hover:text-[var(--text)]"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <SocialLinks compact />
      </div>

      {/* Row 2: Legal + Attribution */}
      <div className="mt-2.5 flex flex-col items-center justify-between gap-1.5 border-t border-[var(--border)]/60 pt-2 text-center text-[11px] text-[var(--muted)] lg:flex-row lg:text-left">
        <nav aria-label="Legal and Support" className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1">
          {legalLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="transition hover:text-[var(--text)]"
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <span className="shrink-0">
          &copy; {new Date().getFullYear()} Shanaya &middot; Powered by{' '}
          <a
            href="https://antricore.in"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-0.5 font-medium text-[var(--text)] underline decoration-[var(--border)] underline-offset-2 transition hover:text-[var(--accent)] hover:decoration-[var(--accent)]"
          >
            <span>Antricore Tech Ventures</span>
            <ArrowUpRight size={10} />
          </a>
        </span>
      </div>
    </footer>
  );
}
