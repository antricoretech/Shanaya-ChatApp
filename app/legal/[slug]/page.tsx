import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, ShieldAlert, ShieldCheck } from 'lucide-react';
import { LEGAL_POLICIES, LEGAL_POLICY_MAP, type LegalPolicyDoc } from '../../../lib/legal-policies';

export const dynamic = 'force-dynamic';

async function loadDynamicPolicy(slug: string): Promise<LegalPolicyDoc | null> {
  const apiBase =
    process.env.SHANAYA_INTERNAL_API_BASE_URL ||
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    'http://127.0.0.1:8000';
  try {
    const res = await fetch(`${apiBase.replace(/\/$/, '')}/v1/legal-policies/${encodeURIComponent(slug)}`, {
      cache: 'no-store',
    });
    if (res.status === 404) return null;
    if (res.ok) {
      const data = await res.json();
      if (data && data.slug && data.title) {
        return {
          slug: data.slug,
          title: data.title,
          subtitle: data.subtitle || '',
          effectiveDate: data.effective_date || '2026-12-18',
          version: data.version || 'v1.0',
          operator: data.operator || 'Antricore Tech Ventures',
          sections: Array.isArray(data.sections) ? data.sections : [],
        };
      }
    }
  } catch {
    // Fallback to bundled policy doc when API is unavailable.
  }
  return LEGAL_POLICY_MAP[slug] || null;
}

export function generateStaticParams() {
  return LEGAL_POLICIES.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const doc = await loadDynamicPolicy(slug);
  if (!doc) return { title: 'Policy Not Found — Shanaya' };
  return {
    title: `${doc.title} — Shanaya`,
    description: doc.subtitle,
    alternates: { canonical: `/legal/${doc.slug}` },
    openGraph: {
      title: `${doc.title} — Shanaya`,
      description: doc.subtitle,
      url: `/legal/${doc.slug}`,
      type: 'article',
    },
  };
}

export default async function LegalPolicyPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const doc = await loadDynamicPolicy(slug);
  if (!doc) notFound();

  return (
    <div className="mx-auto max-w-3xl space-y-6 pb-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/legal"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
        >
          <ArrowLeft size={14} />
          <span>All Policies &amp; Support</span>
        </Link>
        <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1 text-[11px] font-mono text-[var(--muted)]">
          {doc.version} · {doc.effectiveDate}
        </span>
      </div>

      <article className="space-y-6 rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <header className="space-y-2 border-b border-[var(--border)] pb-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">
            Legal &amp; Service Information
          </p>
          <h1 className="font-serif text-3xl font-semibold text-[var(--text)] sm:text-4xl">{doc.title}</h1>
          <p className="text-xs leading-relaxed text-[var(--muted)] sm:text-sm">{doc.subtitle}</p>
          <p className="pt-1 text-[11px] text-[var(--muted)]">
            <strong className="text-[var(--text)]">Operator:</strong> {doc.operator}
          </p>
        </header>

        {doc.ownerApprovalNotice && (
          <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-700 dark:text-amber-200">
            <ShieldAlert size={16} className="mt-0.5 shrink-0" />
            <span>
              <strong>Owner Approval Required:</strong> {doc.ownerApprovalNotice}
            </span>
          </div>
        )}

        <div className="space-y-5">
          {doc.sections.map((sec) => (
            <section key={sec.heading} className="space-y-2">
              <h2 className="font-serif text-xl font-semibold text-[var(--text)]">{sec.heading}</h2>
              {sec.paragraphs.map((p, i) => (
                <p key={i} className="text-xs leading-relaxed text-[var(--muted)] sm:text-sm">
                  {p}
                </p>
              ))}
            </section>
          ))}
        </div>

        <footer className="flex items-center gap-2 border-t border-[var(--border)] pt-4 text-[11px] text-[var(--muted)]">
          <ShieldCheck size={14} className="shrink-0 text-[var(--accent)]" />
          <span>
            Shanaya is a private digital entertainment and companion experience. See <Link href="/legal/about" className="text-[var(--accent)] underline">About Shanaya</Link> and{' '}
            <Link href="/legal/support" className="text-[var(--accent)] underline">Contact &amp; Grievance Support</Link>.
          </span>
        </footer>
      </article>
    </div>
  );
}
