import Link from 'next/link';
import { buildRouteJsonLd, fetchSeoConfig, type SeoConfig } from '../../lib/seo';

export async function SeoJsonLd({ routeKey }: { routeKey: string }) {
  const cfg = await fetchSeoConfig(routeKey);
  const jsonLd = buildRouteJsonLd(cfg);
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
    />
  );
}

export async function SeoEditorialFooter({
  routeKey: _routeKey,
  showFaqs: _showFaqs = true,
}: {
  routeKey: string;
  showFaqs?: boolean;
}) {
  // Hidden on web and mobile for now; SeoJsonLd remains active for structured SEO.
  return null;
}

/* Preserved for future re-enablement:
async function _LegacySeoEditorialFooter(routeKey: string, showFaqs = true) {
  const cfg: SeoConfig = await fetchSeoConfig(routeKey);
  const hasContent = Boolean(cfg.editorial_content || cfg.seo_summary || cfg.tags?.length || (showFaqs && cfg.faq_items?.length));
  if (!hasContent) return null;

  return (
    <section
      aria-label="About and frequently asked questions"
      className="mt-10 rounded-3xl border border-white/10 bg-[#1e1728]/80 p-5 sm:p-7 space-y-5"
    >
      <div className="space-y-2">
        <p className="text-[11px] uppercase tracking-[0.2em] text-rose/90">About This Space</p>
        {cfg.h1_title && (
          <h2 className="font-serif text-2xl sm:text-3xl text-ivory">{cfg.h1_title}</h2>
        )}
        {cfg.seo_summary && (
          <p className="text-sm text-ivory/90 leading-relaxed">{cfg.seo_summary}</p>
        )}
        {cfg.editorial_content && (
          <p className="text-xs sm:text-sm text-lavender leading-relaxed">{cfg.editorial_content}</p>
        )}
      </div>

      {cfg.tags && cfg.tags.length > 0 && (
        <div className="flex flex-wrap gap-2" aria-label="Topics and tags">
          {cfg.tags.map((tag) => (
            <span
              key={tag}
              className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-blush"
            >
              #{tag}
            </span>
          ))}
        </div>
      )}

      {showFaqs && cfg.faq_items && cfg.faq_items.length > 0 && (
        <div className="space-y-2.5 border-t border-white/10 pt-4">
          <h3 className="text-xs font-semibold uppercase tracking-[0.16em] text-champagne">
            Frequently Asked Questions
          </h3>
          <div className="space-y-2">
            {cfg.faq_items.map((faq, idx) => (
              <details
                key={idx}
                className="group rounded-2xl border border-white/10 bg-[#17131e]/80 px-4 py-3"
              >
                <summary className="cursor-pointer list-none text-sm font-medium text-ivory flex items-center justify-between gap-3">
                  <span>{faq.question}</span>
                  <span className="text-blush text-xs transition-transform group-open:rotate-45">+</span>
                </summary>
                <p className="mt-2 text-xs sm:text-sm text-lavender leading-relaxed">{faq.answer}</p>
              </details>
            ))}
          </div>
        </div>
      )}

      <nav
        aria-label="Explore Shanaya"
        className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 pt-4 text-xs text-lavender"
      >
        <Link href="/home" className="hover:text-ivory transition">Home</Link>
        <Link href="/chat" className="hover:text-ivory transition">Talk to Shanaya</Link>
        <Link href="/discover" className="hover:text-ivory transition">Discover Reels</Link>
        <Link href="/moments" className="hover:text-ivory transition">Exclusive Moments</Link>
        <Link href="/membership" className="hover:text-ivory transition">Membership Plans</Link>
      </nav>
    </section>
  );
}
*/
