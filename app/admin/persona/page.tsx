'use client';

import React, { useEffect, useState } from 'react';
import { Plus, RotateCcw, Save, Trash2, UserCheck } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { notifyPersonaProfileUpdated } from '../../../lib/use-persona-profile';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface StyleGuide {
  style: string;
  instruction: string;
}

interface PersonaResponse {
  profile: {
    display_name: string;
    age: number;
    city: string;
    occupation: string;
    tagline: string;
    bio: string;
    opening_line: string;
    custom_status?: string;
    custom_festivals?: { date: string; badge: string; icebreaker: string }[];
    texting_style: string;
    flirting_style: string;
    likes: string[];
    dislikes: string[];
    hobbies: string[];
    quirks: string[];
    values: string[];
    enabled_modes: string[];
    enabled_languages: string[];
  };
  engine: {
    persona_version: string;
    prompt_version: string;
    policy_version: string;
    traits: string[];
    canonical_instruction: string;
    safety_instruction: string;
    selectable_modes: string[];
    style_guides: StyleGuide[];
  };
  overridden: boolean;
}

const ALL_MODES = [
  { id: 'auto', label: 'Auto (Adaptive)' },
  { id: 'romantic', label: 'Romantic' },
  { id: 'playful', label: 'Playful' },
  { id: 'deep_connection', label: 'Deep Connection' },
  { id: 'sensual_romance', label: 'Sensual Romance' },
  { id: 'adult_intimacy', label: 'Adult Intimacy (18+)' },
];

const ALL_LANGUAGES = [
  { id: 'en', label: 'English (en)' },
  { id: 'hinglish', label: 'Hinglish' },
  { id: 'hi', label: 'Hindi (hi)' },
  { id: 'gu', label: 'Gujarati (gu)' },
  { id: 'mr', label: 'Marathi (mr)' },
  { id: 'pa', label: 'Punjabi (pa)' },
  { id: 'es', label: 'Spanish (es)' },
  { id: 'fr', label: 'French (fr)' },
];

export default function AdminPersonaPage() {
  const [data, setData] = useState<PersonaResponse | null>(null);
  const [tab, setTab] = useState<'identity' | 'modes' | 'prompts'>('identity');
  const [lists, setLists] = useState({
    likes: '',
    dislikes: '',
    hobbies: '',
    quirks: '',
    values: '',
    traits: '',
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const syncFromResponse = (res: PersonaResponse) => {
    setData(res);
    setLists({
      likes: (res.profile.likes || []).join(', '),
      dislikes: (res.profile.dislikes || []).join(', '),
      hobbies: (res.profile.hobbies || []).join(', '),
      quirks: (res.profile.quirks || []).join(', '),
      values: (res.profile.values || []).join(', '),
      traits: (res.engine.traits || []).join(', '),
    });
  };

  const loadPersona = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<PersonaResponse>('/persona');
      syncFromResponse(res);
    } catch (e: any) {
      setError(e?.message || 'Failed to load persona configuration.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPersona();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const splitCsv = (val: string) => val.split(',').map((s) => s.trim()).filter(Boolean);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        ...data.profile,
        age: Number(data.profile.age),
        likes: splitCsv(lists.likes),
        dislikes: splitCsv(lists.dislikes),
        hobbies: splitCsv(lists.hobbies),
        quirks: splitCsv(lists.quirks),
        values: splitCsv(lists.values),
        traits: splitCsv(lists.traits),
        canonical_instruction: data.engine.canonical_instruction,
        safety_instruction: data.engine.safety_instruction,
        style_guides: data.engine.style_guides,
      };
      const res = await adminFetch<PersonaResponse>('/persona', {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      syncFromResponse(res);
      notifyPersonaProfileUpdated();
      setSuccess('Persona, modes, and instructions saved & hot-reloaded live.');
    } catch (e: any) {
      setError(e?.message || 'Failed to save persona configuration.');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<PersonaResponse>('/persona/reset', { method: 'POST' });
      syncFromResponse(res);
      notifyPersonaProfileUpdated();
      setSuccess('Reset persona configuration to baseline defaults.');
    } catch (e: any) {
      setError(e?.message || 'Failed to reset persona.');
    } finally {
      setSaving(false);
    }
  };

  const toggleSelection = (field: 'enabled_modes' | 'enabled_languages', id: string) => {
    if (!data) return;
    const current = data.profile[field] || [];
    const next = current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
    setData({ ...data, profile: { ...data.profile, [field]: next } });
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Persona, Modes & Languages"
        subtitle="Manage Shanaya's identity, opening line, conversation modes, languages, and live system instructions."
        action={
          data?.overridden ? (
            <button
              type="button"
              onClick={handleReset}
              disabled={saving}
              className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory"
            >
              <RotateCcw size={14} /> Reset to Defaults
            </button>
          ) : null
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      <div className="flex flex-wrap gap-2">
        {[
          { id: 'identity', label: 'Identity & Profile' },
          { id: 'modes', label: 'Modes & Languages' },
          { id: 'prompts', label: 'System & Style Instructions' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id as typeof tab)}
            className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
              tab === t.id
                ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
                : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
            }`}
          >
            <UserCheck size={13} />
            <span>{t.label}</span>
          </button>
        ))}
      </div>

      {loading || !data ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading persona configuration…
        </div>
      ) : (
        <form onSubmit={handleSave} className="space-y-5 rounded-2xl border border-white/10 bg-[#1a1523] p-5">
          {tab === 'identity' && (
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="text-xs font-medium text-ivory">Display Name</label>
                <input
                  type="text"
                  required
                  value={data.profile.display_name}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, display_name: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Age</label>
                <input
                  type="number"
                  min={18}
                  max={99}
                  required
                  value={data.profile.age}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, age: Number(e.target.value) } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">City / Location</label>
                <input
                  type="text"
                  required
                  value={data.profile.city}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, city: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Occupation</label>
                <input
                  type="text"
                  required
                  value={data.profile.occupation}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, occupation: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-medium text-ivory">Tagline</label>
                <input
                  type="text"
                  required
                  value={data.profile.tagline}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, tagline: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-medium text-ivory">Bio</label>
                <textarea
                  rows={3}
                  required
                  value={data.profile.bio}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, bio: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-medium text-ivory">Opening Line</label>
                <input
                  type="text"
                  required
                  value={data.profile.opening_line}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, opening_line: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-medium text-ivory">
                  Custom Live Status Pill (optional — leave blank for automatic time, festival &amp; per-user status)
                </label>
                <input
                  type="text"
                  placeholder="e.g. 🪔 Celebrating Diwali tonight (leave blank for automatic)"
                  value={data.profile.custom_status || ''}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, custom_status: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2 space-y-2.5 border-t border-white/10 pt-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-ivory">
                    Custom Festival &amp; Special Date Statuses (MM-DD or YYYY-MM-DD)
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      setData({
                        ...data,
                        profile: {
                          ...data.profile,
                          custom_festivals: [
                            ...(data.profile.custom_festivals || []),
                            { date: '', badge: '', icebreaker: '' },
                          ],
                        },
                      })
                    }
                    className="flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-blush hover:bg-white/10"
                  >
                    <Plus size={12} /> Add Festival
                  </button>
                </div>
                {(data.profile.custom_festivals || []).map((fest, idx) => (
                  <div key={idx} className="grid gap-2 sm:grid-cols-[140px_1fr_1fr_auto] items-center">
                    <input
                      type="text"
                      placeholder="MM-DD / YYYY-MM-DD"
                      value={fest.date}
                      onChange={(e) => {
                        const next = [...(data.profile.custom_festivals || [])];
                        next[idx] = { ...next[idx], date: e.target.value };
                        setData({ ...data, profile: { ...data.profile, custom_festivals: next } });
                      }}
                      className="rounded-lg border border-white/10 bg-[#130f1a] px-2.5 py-1.5 text-xs text-ivory"
                    />
                    <input
                      type="text"
                      placeholder="Status badge (e.g. 🪔 Diwali lights)"
                      value={fest.badge}
                      onChange={(e) => {
                        const next = [...(data.profile.custom_festivals || [])];
                        next[idx] = { ...next[idx], badge: e.target.value };
                        setData({ ...data, profile: { ...data.profile, custom_festivals: next } });
                      }}
                      className="rounded-lg border border-white/10 bg-[#130f1a] px-2.5 py-1.5 text-xs text-ivory"
                    />
                    <input
                      type="text"
                      placeholder="Tap icebreaker prompt"
                      value={fest.icebreaker}
                      onChange={(e) => {
                        const next = [...(data.profile.custom_festivals || [])];
                        next[idx] = { ...next[idx], icebreaker: e.target.value };
                        setData({ ...data, profile: { ...data.profile, custom_festivals: next } });
                      }}
                      className="rounded-lg border border-white/10 bg-[#130f1a] px-2.5 py-1.5 text-xs text-ivory"
                    />
                    <button
                      type="button"
                      aria-label="Remove festival"
                      onClick={() => {
                        const next = (data.profile.custom_festivals || []).filter((_, i) => i !== idx);
                        setData({ ...data, profile: { ...data.profile, custom_festivals: next } });
                      }}
                      className="p-1.5 text-lavender hover:text-rose"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Texting Style</label>
                <input
                  type="text"
                  value={data.profile.texting_style}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, texting_style: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Flirting Style</label>
                <input
                  type="text"
                  value={data.profile.flirting_style}
                  onChange={(e) => setData({ ...data, profile: { ...data.profile, flirting_style: e.target.value } })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Likes (comma-separated)</label>
                <input
                  type="text"
                  value={lists.likes}
                  onChange={(e) => setLists({ ...lists, likes: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Dislikes (comma-separated)</label>
                <input
                  type="text"
                  value={lists.dislikes}
                  onChange={(e) => setLists({ ...lists, dislikes: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Hobbies (comma-separated)</label>
                <input
                  type="text"
                  value={lists.hobbies}
                  onChange={(e) => setLists({ ...lists, hobbies: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Quirks (comma-separated)</label>
                <input
                  type="text"
                  value={lists.quirks}
                  onChange={(e) => setLists({ ...lists, quirks: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-medium text-ivory">Core Values (comma-separated)</label>
                <input
                  type="text"
                  value={lists.values}
                  onChange={(e) => setLists({ ...lists, values: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
            </div>
          )}

          {tab === 'modes' && (
            <div className="space-y-6">
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">Enabled Conversation Modes</h2>
                <div className="mt-3 grid gap-2.5 sm:grid-cols-3">
                  {ALL_MODES.map((m) => (
                    <label
                      key={m.id}
                      className="flex items-center gap-2.5 rounded-xl border border-white/10 bg-[#130f1a] px-3.5 py-2.5 text-xs text-ivory cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={data.profile.enabled_modes.includes(m.id)}
                        onChange={() => toggleSelection('enabled_modes', m.id)}
                        className="rounded border-white/20 bg-[#1a1523]"
                      />
                      <span>{m.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">Enabled Languages</h2>
                <div className="mt-3 grid gap-2.5 sm:grid-cols-4">
                  {ALL_LANGUAGES.map((lang) => (
                    <label
                      key={lang.id}
                      className="flex items-center gap-2.5 rounded-xl border border-white/10 bg-[#130f1a] px-3.5 py-2.5 text-xs text-ivory cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={data.profile.enabled_languages.includes(lang.id)}
                        onChange={() => toggleSelection('enabled_languages', lang.id)}
                        className="rounded border-white/20 bg-[#1a1523]"
                      />
                      <span>{lang.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="space-y-3 border-t border-white/10 pt-4">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">Per-Mode Style Guides</h2>
                {data.engine.style_guides.map((guide, idx) => (
                  <div key={guide.style} className="rounded-xl border border-white/10 bg-[#130f1a] p-3 space-y-1.5">
                    <label className="text-xs font-semibold capitalize text-blush">
                      {guide.style.replace('_', ' ')}
                    </label>
                    <textarea
                      rows={2}
                      value={guide.instruction}
                      onChange={(e) => {
                        const next = [...data.engine.style_guides];
                        next[idx] = { ...next[idx], instruction: e.target.value };
                        setData({ ...data, engine: { ...data.engine, style_guides: next } });
                      }}
                      className="w-full rounded-lg border border-white/10 bg-[#1a1523] px-3 py-2 text-xs text-ivory"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'prompts' && (
            <div className="space-y-4">
              <div>
                <label className="text-xs font-medium text-ivory">Core Traits (comma-separated)</label>
                <input
                  type="text"
                  value={lists.traits}
                  onChange={(e) => setLists({ ...lists, traits: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-sm text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Canonical Persona Instruction</label>
                <textarea
                  rows={6}
                  required
                  value={data.engine.canonical_instruction}
                  onChange={(e) =>
                    setData({ ...data, engine: { ...data.engine, canonical_instruction: e.target.value } })
                  }
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs leading-relaxed text-ivory"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-ivory">Safety & Boundary Instruction</label>
                <textarea
                  rows={5}
                  required
                  value={data.engine.safety_instruction}
                  onChange={(e) =>
                    setData({ ...data, engine: { ...data.engine, safety_instruction: e.target.value } })
                  }
                  className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs leading-relaxed text-ivory"
                />
              </div>
            </div>
          )}

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-2 rounded-xl bg-rose px-5 py-2.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
            >
              <Save size={14} /> {saving ? 'Saving…' : 'Save & Hot-Reload Persona'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
