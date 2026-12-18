import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, FileText } from 'lucide-react';
import { LEGAL_POLICIES } from '../../lib/legal-policies';

export const metadata: Metadata = {
  title: 'Legal & Support Center — Shanaya',
  description:
    'Read Shanaya Terms and Conditions, Privacy Policy, Refund & Cancellation Policy, Digital Delivery, Billing, and Support information.',
  alternates: { canonical: '/legal' },
  openGraph: {
    title: 'Legal & Support Center — Shanaya',
    description:
      'Policies, billing rules, privacy standards, and support information for Shanaya.',
    url: '/legal',
    type: 'website',
  },
};

export default function LegalIndexPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6 pb-10">
      <div className="space-y-1">
        <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">
          Trust, Transparency &amp; Support
        </p>
        <h1 className="font-serif text-3xl font-semibold text-[var(--text)] sm:text-4xl">
          Legal &amp; Support Center
        </h1>
        <p className="text-xs text-[var(--muted)] sm:text-sm">
          Policies, service disclosures, billing rules, and grievance support for Shanaya App.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {LEGAL_POLICIES.map((doc) => (
          <Link
            key={doc.slug}
            href={`/legal/${doc.slug}`}
            className="group flex items-start justify-between gap-3 rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm transition hover:border-[var(--accent)]"
          >
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <FileText size={15} className="text-[var(--accent)]" />
                <h2 className="font-serif text-lg font-semibold text-[var(--text)]">{doc.title}</h2>
              </div>
              <p className="text-xs text-[var(--muted)]">{doc.subtitle}</p>
              <p className="pt-1 text-[10px] font-mono text-[var(--muted)]">{doc.version}</p>
            </div>
            <ArrowRight size={15} className="mt-1 shrink-0 text-[var(--accent)] transition group-hover:translate-x-0.5" />
          </Link>
        ))}
      </div>
    </div>
  );
}
