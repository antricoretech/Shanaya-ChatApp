'use client';

import React, { useEffect, useState } from 'react';
import { Globe, Plus, RotateCcw, Save, Smartphone, Monitor, Trash2 } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader, AdminSelect } from '../_components/AdminUI';

interface FaqItem {
  question: string;
  answer: string;
}

interface SeoConfigItem {
  route_key: string;
  meta_title: string;
  meta_description: string;
  keywords: string[];
  og_title: string | null;
  og_description: string | null;
  og_image_url: string | null;
  canonical_path: string | null;
  robots_index: boolean;
  robots_follow: boolean;
  h1_title: string | null;
  seo_summary: string | null;
  editorial_content: string | null;
  tags: string[];
  faq_items: FaqItem[];
  schema_type: string;
  extra_meta: Record<string, any>;
  updated_at?: string | null;
}

const ROUTE_LABELS: Record<string, string> = {
  global: 'Global & Crawlers',
  home: '/home',
  chat: '/chat',
  discover: '/discover',
  moments: '/moments',
  membership: '/membership',
};

export default function AdminSeoPage() {
  const [items, setItems] = useState<SeoConfigItem[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>('home');
  const [draft, setDraft] = useState<SeoConfigItem | null>(null);
  const [keywordsText, setKeywordsText] = useState('');
  const [tagsText, setTagsText] = useState('');
  const [previewMode, setPreviewMode] = useState<'mobile' | 'desktop'>('mobile');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadSeoConfigs = async (keepKey?: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<{ items: SeoConfigItem[] }>('/seo');
      setItems(res.items || []);
      const targetKey = keepKey || selectedKey;
      const found = (res.items || []).find((i) => i.route_key === targetKey) || res.items?.[0] || null;
      if (found) {
        selectItem(found);
      }
    } catch (e: any) {
      setError(e?.message || 'Failed to load SEO settings.');
    } finally {
      setLoading(false);
    }
  };

  const selectItem = (item: SeoConfigItem) => {
    setSelectedKey(item.route_key);
    const faqList = Array.isArray(item.faq_items) ? item.faq_items : [];
    const extraMeta = item.extra_meta && typeof item.extra_meta === 'object' ? item.extra_meta : {};
    setDraft({ ...item, faq_items: [...faqList], extra_meta: { ...extraMeta } });
    setKeywordsText(Array.isArray(item.keywords) ? item.keywords.join(', ') : '');
    setTagsText(Array.isArray(item.tags) ? item.tags.join(', ') : '');
  };

  useEffect(() => {
    loadSeoConfigs('home');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        meta_title: draft.meta_title,
        meta_description: draft.meta_description,
        keywords: keywordsText.split(',').map((s) => s.trim()).filter(Boolean),
        og_title: draft.og_title || null,
        og_description: draft.og_description || null,
        og_image_url: draft.og_image_url || null,
        canonical_path: draft.canonical_path || null,
        robots_index: draft.robots_index,
        robots_follow: draft.robots_follow,
        h1_title: draft.h1_title || null,
        seo_summary: draft.seo_summary || null,
        editorial_content: draft.editorial_content || null,
        tags: tagsText.split(',').map((s) => s.trim()).filter(Boolean),
        faq_items: (draft.faq_items || []).filter((f) => f.question.trim() && f.answer.trim()),
        schema_type: draft.schema_type || 'WebPage',
        extra_meta: draft.extra_meta || {},
      };
      const res = await adminFetch<{ item: SeoConfigItem }>(`/seo/${draft.route_key}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      setItems((prev) => prev.map((it) => (it.route_key === res.item.route_key ? res.item : it)));
      selectItem(res.item);
      setSuccess(`Saved SEO configuration for ${ROUTE_LABELS[draft.route_key] || draft.route_key}.`);
    } catch (e: any) {
      setError(e?.message || 'Failed to save SEO configuration.');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    if (!draft) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ item: SeoConfigItem }>(`/seo/${draft.route_key}/reset`, {
        method: 'POST',
      });
      setItems((prev) => prev.map((it) => (it.route_key === res.item.route_key ? res.item : it)));
      selectItem(res.item);
      setSuccess(`Reset ${ROUTE_LABELS[draft.route_key] || draft.route_key} to default SEO settings.`);
    } catch (e: any) {
      setError(e?.message || 'Failed to reset SEO configuration.');
    } finally {
      setSaving(false);
    }
  };

  const titleLen = draft?.meta_title?.length || 0;
  const descLen = draft?.meta_description?.length || 0;

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="SEO & Metadata Manager"
        subtitle="Manage meta titles, descriptions, tags, Open Graph previews, editorial copy, FAQs, and AI crawler policies."
        action={
          draft && (
            <button
              type="button"
              onClick={handleReset}
              disabled={saving}
              className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory transition"
            >
              <RotateCcw size={14} /> Reset Route Defaults
            </button>
          )
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Route selector tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {items.map((item) => {
            const active = item.route_key === selectedKey;
            return (
              <button
                key={item.route_key}
                type="button"
                onClick={() => selectItem(item)}
                className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
                  active
                    ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
                    : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
                }`}
              >
                <Globe size={13} />
                <span>{ROUTE_LABELS[item.route_key] || item.route_key}</span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="text-lavender">Live endpoints:</span>
          {[
            { href: '/llms.txt', label: '/llms.txt' },
            { href: '/sitemap.xml', label: '/sitemap.xml' },
            { href: '/robots.txt', label: '/robots.txt' },
            { href: '/manifest.webmanifest', label: 'Manifest' },
          ].map((ep) => (
            <a
              key={ep.href}
              href={ep.href}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-white/10 bg-[#1a1523] px-2.5 py-1 font-mono text-champagne transition hover:border-rose/40 hover:text-ivory"
            >
              {ep.label} ↗
            </a>
          ))}
        </div>
      </div>

      {loading || !draft ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading SEO configurations…
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Form Column */}
          <form onSubmit={handleSave} className="lg:col-span-2 space-y-5 rounded-2xl border border-white/10 bg-[#1a1523] p-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-medium text-ivory">Meta Title</label>
                  <span className={`text-[11px] ${titleLen > 60 ? 'text-amber-300' : 'text-emerald-300'}`}>
                    {titleLen} / 60 recommended
                  </span>
                </div>
                <input
                  type="text"
                  required
                  value={draft.meta_title}
                  onChange={(e) => setDraft({ ...draft, meta_title: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-medium text-ivory">Meta Description</label>
                  <span className={`text-[11px] ${descLen > 155 ? 'text-amber-300' : 'text-emerald-300'}`}>
                    {descLen} / 155 recommended
                  </span>
                </div>
                <textarea
                  rows={3}
                  required
                  value={draft.meta_description}
                  onChange={(e) => setDraft({ ...draft, meta_description: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">Keywords (comma-separated)</label>
                <input
                  type="text"
                  value={keywordsText}
                  onChange={(e) => setKeywordsText(e.target.value)}
                  placeholder="Shanaya, Hinglish chat, Indiranagar"
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">Topic Tags (visible badges)</label>
                <input
                  type="text"
                  value={tagsText}
                  onChange={(e) => setTagsText(e.target.value)}
                  placeholder="Late-Night Listening, Pottery & Chai"
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">OG Title</label>
                <input
                  type="text"
                  value={draft.og_title || ''}
                  onChange={(e) => setDraft({ ...draft, og_title: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">OG Image URL</label>
                <input
                  type="text"
                  value={draft.og_image_url || ''}
                  onChange={(e) => setDraft({ ...draft, og_image_url: e.target.value })}
                  placeholder="/shanaya-portrait.jpg"
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-ivory">OG Description</label>
                <textarea
                  rows={2}
                  value={draft.og_description || ''}
                  onChange={(e) => setDraft({ ...draft, og_description: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">Canonical Path</label>
                <input
                  type="text"
                  value={draft.canonical_path || ''}
                  onChange={(e) => setDraft({ ...draft, canonical_path: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-ivory">Schema.org Type</label>
                <AdminSelect
                  ariaLabel="Schema.org Type"
                  value={draft.schema_type || 'WebPage'}
                  onChange={(val) => setDraft({ ...draft, schema_type: val })}
                  className="mt-1.5"
                  options={[
                    { value: 'WebPage', label: 'WebPage' },
                    { value: 'WebSite', label: 'WebSite' },
                    { value: 'ProfilePage', label: 'ProfilePage' },
                    { value: 'CollectionPage', label: 'CollectionPage' },
                  ]}
                />
              </div>

              <div className="sm:col-span-2 flex flex-wrap gap-6 pt-1">
                <label className="flex items-center gap-2 text-xs text-ivory cursor-pointer">
                  <input
                    type="checkbox"
                    checked={draft.robots_index}
                    onChange={(e) => setDraft({ ...draft, robots_index: e.target.checked })}
                    className="rounded border-white/20 bg-[#130f1a]"
                  />
                  Allow Search Indexing (`index`)
                </label>
                <label className="flex items-center gap-2 text-xs text-ivory cursor-pointer">
                  <input
                    type="checkbox"
                    checked={draft.robots_follow}
                    onChange={(e) => setDraft({ ...draft, robots_follow: e.target.checked })}
                    className="rounded border-white/20 bg-[#130f1a]"
                  />
                  Allow Link Following (`follow`)
                </label>
              </div>

              {draft.route_key === 'global' ? (
                <>
                  <div>
                    <label className="text-xs font-medium text-ivory">Google Site Verification Token</label>
                    <input
                      type="text"
                      value={draft.extra_meta?.google_verification || ''}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          extra_meta: { ...draft.extra_meta, google_verification: e.target.value },
                        })
                      }
                      placeholder="google-site-verification code"
                      className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-ivory">Bing Webmaster Verification</label>
                    <input
                      type="text"
                      value={draft.extra_meta?.bing_verification || ''}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          extra_meta: { ...draft.extra_meta, bing_verification: e.target.value },
                        })
                      }
                      placeholder="msvalidate.01 code"
                      className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="flex items-center gap-2 text-xs text-ivory cursor-pointer">
                      <input
                        type="checkbox"
                        checked={draft.extra_meta?.allow_ai_crawlers !== false}
                        onChange={(e) =>
                          setDraft({
                            ...draft,
                            extra_meta: { ...draft.extra_meta, allow_ai_crawlers: e.target.checked },
                          })
                        }
                        className="rounded border-white/20 bg-[#130f1a]"
                      />
                      Allow AI Search Crawlers in robots.txt (OAI-SearchBot, GPTBot, Google-Extended, PerplexityBot, ClaudeBot)
                    </label>
                  </div>
                </>
              ) : (
                <>
                  <div className="sm:col-span-2">
                    <label className="text-xs font-medium text-ivory">Page SEO Heading (H1 / Section Title)</label>
                    <input
                      type="text"
                      value={draft.h1_title || ''}
                      onChange={(e) => setDraft({ ...draft, h1_title: e.target.value })}
                      className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="text-xs font-medium text-ivory">On-Page SEO Summary</label>
                    <textarea
                      rows={2}
                      value={draft.seo_summary || ''}
                      onChange={(e) => setDraft({ ...draft, seo_summary: e.target.value })}
                      className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="text-xs font-medium text-ivory">Editorial Details / Rich Copy</label>
                    <textarea
                      rows={4}
                      value={draft.editorial_content || ''}
                      onChange={(e) => setDraft({ ...draft, editorial_content: e.target.value })}
                      className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>

                  {/* FAQ Builder */}
                  <div className="sm:col-span-2 space-y-3 border-t border-white/10 pt-4">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-ivory">Page FAQs (generates FAQPage JSON-LD)</span>
                      <button
                        type="button"
                        onClick={() =>
                          setDraft({
                            ...draft,
                            faq_items: [...(draft.faq_items || []), { question: '', answer: '' }],
                          })
                        }
                        className="flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-blush hover:bg-white/10"
                      >
                        <Plus size={12} /> Add FAQ
                      </button>
                    </div>
                    {(draft.faq_items || []).map((faq, idx) => (
                      <div key={idx} className="space-y-2 rounded-xl border border-white/10 bg-[#130f1a] p-3">
                        <div className="flex items-center gap-2">
                          <input
                            type="text"
                            placeholder="Question"
                            value={faq.question}
                            onChange={(e) => {
                              const next = [...draft.faq_items];
                              next[idx] = { ...next[idx], question: e.target.value };
                              setDraft({ ...draft, faq_items: next });
                            }}
                            className="flex-1 rounded-lg border border-white/10 bg-[#1a1523] px-2.5 py-1.5 text-xs text-ivory focus:outline-none"
                          />
                          <button
                            type="button"
                            aria-label="Remove FAQ"
                            onClick={() => {
                              const next = draft.faq_items.filter((_, i) => i !== idx);
                              setDraft({ ...draft, faq_items: next });
                            }}
                            className="text-lavender hover:text-rose p-1"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                        <textarea
                          rows={2}
                          placeholder="Answer"
                          value={faq.answer}
                          onChange={(e) => {
                            const next = [...draft.faq_items];
                            next[idx] = { ...next[idx], answer: e.target.value };
                            setDraft({ ...draft, faq_items: next });
                          }}
                          className="w-full rounded-lg border border-white/10 bg-[#1a1523] px-2.5 py-1.5 text-xs text-ivory focus:outline-none"
                        />
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="submit"
                disabled={saving}
                className="flex items-center gap-2 rounded-xl bg-rose px-5 py-2.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
              >
                <Save size={14} /> {saving ? 'Saving…' : 'Save SEO Settings'}
              </button>
            </div>
          </form>

          {/* Live SERP Preview Column */}
          <div className="space-y-4">
            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-lavender">
                  Google SERP Preview
                </h2>
                <div className="flex rounded-lg border border-white/10 bg-[#130f1a] p-0.5">
                  <button
                    type="button"
                    onClick={() => setPreviewMode('mobile')}
                    className={`flex items-center gap-1 rounded-md px-2 py-1 text-[11px] ${
                      previewMode === 'mobile' ? 'bg-white/10 text-ivory' : 'text-lavender'
                    }`}
                  >
                    <Smartphone size={12} /> Mobile
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode('desktop')}
                    className={`flex items-center gap-1 rounded-md px-2 py-1 text-[11px] ${
                      previewMode === 'desktop' ? 'bg-white/10 text-ivory' : 'text-lavender'
                    }`}
                  >
                    <Monitor size={12} /> Desktop
                  </button>
                </div>
              </div>

              <div
                className={`rounded-xl border border-white/10 bg-white p-4 text-left text-slate-900 ${
                  previewMode === 'mobile' ? 'max-w-[340px]' : 'w-full'
                }`}
              >
                <div className="flex items-center gap-2 text-xs text-slate-600">
                  <span className="inline-block h-4 w-4 rounded-full bg-[#35253F]" />
                  <span className="truncate">shanaya.quietchat.in{draft.canonical_path || '/'}</span>
                </div>
                <p className="mt-1 text-base font-medium text-[#1a0dab] line-clamp-2">
                  {draft.route_key === 'global' ? draft.meta_title : `${draft.meta_title} | Shanaya`}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-slate-700 line-clamp-3">
                  {draft.meta_description}
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-2 text-xs text-lavender">
              <p className="font-semibold text-ivory">SEO Best Practices</p>
              <ul className="list-disc pl-4 space-y-1.5">
                <li>Keep Meta Titles under 60 characters for clean mobile truncation.</li>
                <li>Keep Meta Descriptions between 120–155 characters with clear intent.</li>
                <li>Topic Tags render as crawlable pills and feed structured keywords.</li>
                <li>FAQs automatically generate Google `FAQPage` JSON-LD rich snippets.</li>
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
