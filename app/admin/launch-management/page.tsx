'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  Maximize2,
  Monitor,
  RefreshCw,
  Rocket,
  Save,
  ShieldAlert,
  Smartphone,
  Tablet,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { LaunchExperience, type LaunchStatusPayload } from '../../components/launch/LaunchExperience';

interface AdminLaunchResponse {
  id: string;
  status: string;
  launched: boolean;
  public_available: boolean;
  gate_active: boolean;
  next_action: string;
  server_now: string;
  remaining_seconds: number;
  published: {
    enabled: boolean;
    launch_datetime_utc: string;
    display_timezone: string;
    launch_time_label: string;
    headline: string;
    subtitle: string;
    secondary_text: string;
    countdown_enabled: boolean;
    automatic_launch_enabled: boolean;
    automatic_redirect_enabled: boolean;
    text_alignment: string;
    overlay_opacity: number;
    image_storage_key: string | null;
    image_metadata: Record<string, unknown>;
    image_url: string | null;
    image_variants: Record<string, string>;
    blur_data_url: string | null;
    focal_point_x: number;
    focal_point_y: number;
    published_version: number;
    published_at: string | null;
    published_by: string | null;
    launch_completed_at: string | null;
  };
  draft: {
    enabled: boolean;
    launch_date: string;
    launch_time: string;
    display_timezone: string;
    headline: string;
    subtitle: string;
    secondary_text: string;
    countdown_enabled: boolean;
    automatic_launch_enabled: boolean;
    automatic_redirect_enabled: boolean;
    text_alignment: 'center' | 'left' | 'right';
    overlay_opacity: number;
    image_storage_key: string | null;
    image_metadata: {
      width?: number;
      height?: number;
      size_bytes?: number;
      original_format?: string;
      aspect_ratio?: number;
      variants?: Record<string, string>;
      warning?: string | null;
    };
    image_url: string | null;
    image_variants: Record<string, string>;
    blur_data_url: string | null;
    focal_point_x: number;
    focal_point_y: number;
    draft_version: number;
  };
  emergency_closed: boolean;
  emergency_reason: string | null;
  updated_at: string | null;
  updated_by: string | null;
  audit_logs: Array<{
    id: string;
    admin_email: string;
    action: string;
    details: Record<string, unknown>;
    created_at: string;
  }>;
}

const TIMEZONES = [
  'Asia/Kolkata',
  'UTC',
  'Asia/Dubai',
  'Asia/Singapore',
  'Europe/London',
  'America/New_York',
  'America/Los_Angeles',
];

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  draft: { label: 'Draft', cls: 'bg-stone-100 text-stone-700 border-stone-200' },
  scheduled: { label: 'Scheduled (Gate Off)', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  prelaunch_active: { label: 'Active Prelaunch', cls: 'bg-rose-50 text-[#8F3557] border-rose-200' },
  live: { label: 'Live', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  emergency_closed: { label: 'Emergency Closed', cls: 'bg-red-100 text-red-900 border-red-300' },
};

function formatHumanSchedule(dateStr: string, timeStr: string, tz: string): string {
  if (!dateStr || !timeStr) return 'No launch date/time configured.';
  try {
    const [y, m, d] = dateStr.split('-').map(Number);
    const [hh, mm] = timeStr.split(':').map(Number);
    const months = [
      'January', 'February', 'March', 'April', 'May', 'June',
      'July', 'August', 'September', 'October', 'November', 'December',
    ];
    const hour12 = (hh % 12) || 12;
    const ampm = hh < 12 ? 'AM' : 'PM';
    const tzLabel = tz === 'Asia/Kolkata' ? 'IST' : tz;
    return `Public launch scheduled for ${d} ${months[(m || 1) - 1]} ${y} at ${hour12}:${String(mm || 0).padStart(2, '0')} ${ampm} ${tzLabel}.`;
  } catch {
    return `${dateStr} ${timeStr} (${tz})`;
  }
}

function formatRemaining(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  return d > 0 ? `${d}d ${h}h ${m}m ${rem}s` : `${h}h ${m}m ${rem}s`;
}

export default function AdminLaunchManagementPage() {
  const [data, setData] = useState<AdminLaunchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [previewDevice, setPreviewDevice] = useState<'mobile' | 'tablet' | 'desktop'>('desktop');
  const [fullScreenPreview, setFullScreenPreview] = useState(false);
  const [emergencyReason, setEmergencyReason] = useState('');

  // Editable draft form state
  const [draftForm, setDraftForm] = useState({
    enabled: false,
    launch_date: '2026-12-25',
    launch_time: '18:00',
    display_timezone: 'Asia/Kolkata',
    headline: 'Something special is coming… ♡',
    subtitle: 'Bas thoda sa intezaar… 6 baje milte hain! ❤️',
    secondary_text: 'Your private world is almost here.',
    countdown_enabled: true,
    automatic_launch_enabled: true,
    automatic_redirect_enabled: true,
    text_alignment: 'center' as 'center' | 'left' | 'right',
    overlay_opacity: 0.45,
    focal_point_x: 50,
    focal_point_y: 50,
  });

  const syncFromResponse = useCallback((res: AdminLaunchResponse) => {
    setData(res);
    const d = res.draft;
    setDraftForm({
      enabled: Boolean(d.enabled),
      launch_date: d.launch_date || '2026-12-25',
      launch_time: d.launch_time || '18:00',
      display_timezone: d.display_timezone || 'Asia/Kolkata',
      headline: d.headline || 'Something special is coming… ♡',
      subtitle: d.subtitle || '',
      secondary_text: d.secondary_text || '',
      countdown_enabled: d.countdown_enabled ?? true,
      automatic_launch_enabled: d.automatic_launch_enabled ?? true,
      automatic_redirect_enabled: d.automatic_redirect_enabled ?? true,
      text_alignment: (d.text_alignment as 'center' | 'left' | 'right') || 'center',
      overlay_opacity: Number(d.overlay_opacity ?? 0.45),
      focal_point_x: Number(d.focal_point_x ?? 50),
      focal_point_y: Number(d.focal_point_y ?? 50),
    });
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<AdminLaunchResponse>('/launch');
      syncFromResponse(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load launch configuration.');
    } finally {
      setLoading(false);
    }
  }, [syncFromResponse]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveDraft = async () => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await adminFetch<AdminLaunchResponse>('/launch/draft', {
        method: 'PUT',
        body: JSON.stringify(draftForm),
      });
      syncFromResponse(res);
      setNotice('Draft saved. Public launch configuration was not changed yet — click Publish when ready.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to save draft.');
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    setError(null);
    setNotice(null);
    let confirmDisable = false;
    if (data?.gate_active && !draftForm.enabled) {
      const ok = window.confirm('Disable the active prelaunch gate and open public access immediately?');
      if (!ok) return;
      confirmDisable = true;
    }
    setPublishing(true);
    try {
      // Save latest form edits to draft first, then publish atomically
      await adminFetch<AdminLaunchResponse>('/launch/draft', {
        method: 'PUT',
        body: JSON.stringify(draftForm),
      });
      const res = await adminFetch<AdminLaunchResponse>('/launch/publish', {
        method: 'POST',
        body: JSON.stringify({ confirm_disable_prelaunch: confirmDisable }),
      });
      syncFromResponse(res);
      setNotice('Launch configuration published successfully.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to publish launch configuration.');
    } finally {
      setPublishing(false);
    }
  };

  const handleImageUpload = (file: File) => {
    setError(null);
    setNotice(null);
    setUploadProgress(5);
    const fd = new FormData();
    fd.append('file', file);
    const csrf = typeof window !== 'undefined' ? sessionStorage.getItem('shanaya_admin_csrf') : null;

    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/v1/admin/launch/image', true);
    xhr.withCredentials = true;
    if (csrf) xhr.setRequestHeader('X-Admin-CSRF-Token', csrf);
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable) {
        setUploadProgress(Math.min(95, Math.round((ev.loaded / ev.total) * 100)));
      }
    };
    xhr.onload = () => {
      setUploadProgress(null);
      try {
        const parsed = JSON.parse(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300) {
          syncFromResponse(parsed as AdminLaunchResponse);
          setNotice('Launch image uploaded and optimized into responsive WebP variants. Click Publish to apply live.');
        } else {
          setError(parsed?.error?.message || 'Image upload failed.');
        }
      } catch {
        setError('Image upload failed.');
      }
    };
    xhr.onerror = () => {
      setUploadProgress(null);
      setError('Network error during image upload.');
    };
    xhr.send(fd);
  };

  const handleRemoveImage = async () => {
    setError(null);
    setNotice(null);
    try {
      const res = await adminFetch<AdminLaunchResponse>('/launch/image', { method: 'DELETE' });
      syncFromResponse(res);
      setNotice('Draft launch image removed.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to remove image.');
    }
  };

  const handleEmergencyClose = async () => {
    if (!window.confirm('Activate Emergency Close? Public users will immediately be blocked from the app.')) return;
    setError(null);
    try {
      const res = await adminFetch<AdminLaunchResponse>('/launch/emergency-close', {
        method: 'POST',
        body: JSON.stringify({ confirm: true, reason: emergencyReason || null }),
      });
      syncFromResponse(res);
      setNotice('Emergency closure activated.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Emergency close failed.');
    }
  };

  const handleEmergencyOpen = async () => {
    if (!window.confirm('Lift Emergency Close and restore normal launch/live availability?')) return;
    setError(null);
    try {
      const res = await adminFetch<AdminLaunchResponse>('/launch/emergency-open', {
        method: 'POST',
        body: JSON.stringify({ confirm: true }),
      });
      syncFromResponse(res);
      setNotice('Emergency closure lifted.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Emergency open failed.');
    }
  };

  const handleReopenPrelaunch = async () => {
    if (!window.confirm('Re-open prelaunch gate using the draft future launch date/time?')) return;
    setError(null);
    try {
      await adminFetch<AdminLaunchResponse>('/launch/draft', {
        method: 'PUT',
        body: JSON.stringify(draftForm),
      });
      const res = await adminFetch<AdminLaunchResponse>('/launch/reopen-prelaunch', {
        method: 'POST',
        body: JSON.stringify({ confirm: true }),
      });
      syncFromResponse(res);
      setNotice('Prelaunch gate re-opened for the scheduled future timestamp.');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not re-open prelaunch.');
    }
  };

  const previewPayload = useMemo<LaunchStatusPayload>(() => {
    const draft = data?.draft;
    // Construct a local ISO preview target for the live preview countdown
    const previewIso = `${draftForm.launch_date}T${draftForm.launch_time}:00+05:30`;
    const tzLabel = draftForm.display_timezone === 'Asia/Kolkata' ? 'IST' : draftForm.display_timezone;
    return {
      launchAt: previewIso,
      serverNow: data?.server_now || new Date().toISOString(),
      displayTimezone: draftForm.display_timezone,
      launched: false,
      publicAvailable: false,
      status: 'preview',
      countdownEnabled: draftForm.countdown_enabled,
      automaticRedirectEnabled: draftForm.automatic_redirect_enabled,
      headline: draftForm.headline,
      subtitle: draftForm.subtitle,
      secondaryText: draftForm.secondary_text,
      launchTimeLabel: `GOING LIVE AT ${draftForm.launch_time} ${tzLabel}`,
      textAlignment: draftForm.text_alignment,
      overlayOpacity: draftForm.overlay_opacity,
      focalPointX: draftForm.focal_point_x,
      focalPointY: draftForm.focal_point_y,
      imageUrl: draft?.image_url || null,
      imageVariants: draft?.image_variants || {},
      imageWidth: draft?.image_metadata?.width || null,
      imageHeight: draft?.image_metadata?.height || null,
      blurDataUrl: draft?.blur_data_url || null,
    };
  }, [data, draftForm]);

  const badge = STATUS_BADGE[data?.status || 'draft'] || STATUS_BADGE.draft;
  const imgMeta = data?.draft?.image_metadata;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430] flex items-center gap-2">
            <Rocket size={24} className="text-[#8F3557]" /> Launch Management
          </h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Configure the server-authoritative prelaunch gate, responsive single-image hero, countdown, and automatic release.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => void load()}
            className="px-3 py-2 rounded-xl border border-[#e5ddd5] bg-white text-xs font-medium text-[#5E4F61] hover:bg-[#faf7f4] flex items-center gap-1.5"
          >
            <RefreshCw size={13} /> Refresh
          </button>
          <button
            onClick={() => void handleSaveDraft()}
            disabled={saving}
            className="px-3.5 py-2 rounded-xl border border-[#8F3557] text-[#8F3557] bg-white text-xs font-semibold hover:bg-[#FAF7F4] flex items-center gap-1.5 disabled:opacity-50"
          >
            <Save size={13} /> {saving ? 'Saving…' : 'Save Draft'}
          </button>
          <button
            onClick={() => void handlePublish()}
            disabled={publishing}
            className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] flex items-center gap-1.5 disabled:opacity-50"
          >
            <CheckCircle2 size={14} /> {publishing ? 'Publishing…' : 'Publish Live'}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}
      {notice && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice(null)}><X size={14} /></button>
        </div>
      )}

      {loading || !data ? (
        <div className="p-8 rounded-2xl border border-[#e5ddd5] bg-white text-center text-xs text-[#7A6B7D]">
          Loading launch configuration…
        </div>
      ) : (
        <>
          {/* Section A — Launch Status */}
          <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">Launch Status</h2>
                <span className={`px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${badge.cls}`}>
                  {badge.label}
                </span>
                <span className="text-[11px] text-[#7A6B7D]">
                  Draft v{data.draft.draft_version} · Published v{data.published.published_version}
                </span>
              </div>
              <div className="text-xs font-medium text-[#3D2430]">
                Public Gate:{' '}
                <span className={data.public_available ? 'text-emerald-700' : 'text-[#8F3557]'}>
                  {data.public_available ? 'OPEN (App Accessible)' : 'GATED (Launch Screen Active)'}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl bg-[#FAF7F4] p-3">
                <div className="text-[11px] text-[#7A6B7D]">Server Time (UTC)</div>
                <div className="font-medium text-[#3D2430] mt-0.5">{new Date(data.server_now).toLocaleString()}</div>
              </div>
              <div className="rounded-xl bg-[#FAF7F4] p-3">
                <div className="text-[11px] text-[#7A6B7D]">Published Schedule ({data.published.display_timezone})</div>
                <div className="font-medium text-[#3D2430] mt-0.5">
                  {new Date(data.published.launch_datetime_utc).toLocaleString('en-IN', { timeZone: data.published.display_timezone })}
                </div>
              </div>
              <div className="rounded-xl bg-[#FAF7F4] p-3">
                <div className="text-[11px] text-[#7A6B7D]">Time Remaining</div>
                <div className="font-semibold text-[#8F3557] mt-0.5 flex items-center gap-1">
                  <Clock size={12} /> {formatRemaining(data.remaining_seconds)}
                </div>
              </div>
              <div className="rounded-xl bg-[#FAF7F4] p-3">
                <div className="text-[11px] text-[#7A6B7D]">Next Automatic Action</div>
                <div className="font-medium text-[#3D2430] mt-0.5">{data.next_action}</div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#f0e9e4] text-[11px] text-[#7A6B7D]">
              <div>
                Last Updated: {data.updated_at ? new Date(data.updated_at).toLocaleString() : '—'} by{' '}
                <strong className="text-[#3D2430]">{data.updated_by || 'System'}</strong>
                {data.published.launch_completed_at && (
                  <> · Completed at {new Date(data.published.launch_completed_at).toLocaleString()}</>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {data.published.launch_completed_at && (
                  <button
                    onClick={() => void handleReopenPrelaunch()}
                    className="px-2.5 py-1 rounded-lg border border-amber-300 bg-amber-50 text-amber-800 font-medium hover:bg-amber-100"
                  >
                    Re-open Prelaunch Gate
                  </button>
                )}
                {!data.emergency_closed ? (
                  <div className="flex items-center gap-1.5">
                    <input
                      placeholder="Emergency close reason (opt)"
                      value={emergencyReason}
                      onChange={(e) => setEmergencyReason(e.target.value)}
                      className="px-2 py-1 rounded-lg border border-[#e5ddd5] text-[11px] w-48"
                    />
                    <button
                      onClick={() => void handleEmergencyClose()}
                      className="px-2.5 py-1 rounded-lg border border-rose-300 bg-rose-50 text-rose-800 font-semibold hover:bg-rose-100 flex items-center gap-1"
                    >
                      <ShieldAlert size={12} /> Emergency Close
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => void handleEmergencyOpen()}
                    className="px-3 py-1 rounded-lg bg-emerald-700 text-white font-semibold hover:bg-emerald-800"
                  >
                    Lift Emergency Close
                  </button>
                )}
              </div>
            </div>
          </section>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Left column: Scheduling, Image Upload & Content */}
            <div className="lg:col-span-6 space-y-6">
              {/* Section B — Launch Scheduling */}
              <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-4">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">Launch Scheduling</h2>

                <label className="flex items-center justify-between rounded-xl border border-[#e5ddd5] bg-[#FAF7F4] px-3.5 py-2.5 cursor-pointer">
                  <div>
                    <div className="text-xs font-semibold text-[#3D2430]">Enable Launch Gate</div>
                    <div className="text-[11px] text-[#7A6B7D]">
                      When ON &amp; published before launch time, public users see only the launch screen.
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={draftForm.enabled}
                    onChange={(e) => setDraftForm({ ...draftForm, enabled: e.target.checked })}
                    className="h-4 w-4 accent-[#8F3557]"
                  />
                </label>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                  <label className="text-[11px] text-[#7A6B7D]">
                    Launch Date
                    <input
                      type="date"
                      value={draftForm.launch_date}
                      onChange={(e) => setDraftForm({ ...draftForm, launch_date: e.target.value })}
                      className="mt-1 w-full px-2.5 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                    />
                  </label>
                  <label className="text-[11px] text-[#7A6B7D]">
                    Launch Time
                    <input
                      type="time"
                      value={draftForm.launch_time}
                      onChange={(e) => setDraftForm({ ...draftForm, launch_time: e.target.value })}
                      className="mt-1 w-full px-2.5 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                    />
                  </label>
                  <label className="text-[11px] text-[#7A6B7D]">
                    Timezone (IANA)
                    <select
                      value={draftForm.display_timezone}
                      onChange={(e) => setDraftForm({ ...draftForm, display_timezone: e.target.value })}
                      className="mt-1 w-full px-2.5 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                    >
                      {TIMEZONES.map((tz) => (
                        <option key={tz} value={tz}>{tz}</option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="rounded-xl bg-[#3D2430]/5 border border-[#8F3557]/15 px-3 py-2 text-xs text-[#3D2430] font-medium">
                  {formatHumanSchedule(draftForm.launch_date, draftForm.launch_time, draftForm.display_timezone)}
                </div>

                <div className="grid grid-cols-3 gap-2 text-xs">
                  <label className="flex items-center gap-2 rounded-xl border border-[#e5ddd5] px-2.5 py-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draftForm.automatic_launch_enabled}
                      onChange={(e) => setDraftForm({ ...draftForm, automatic_launch_enabled: e.target.checked })}
                      className="accent-[#8F3557]"
                    />
                    <span>Auto Launch</span>
                  </label>
                  <label className="flex items-center gap-2 rounded-xl border border-[#e5ddd5] px-2.5 py-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draftForm.countdown_enabled}
                      onChange={(e) => setDraftForm({ ...draftForm, countdown_enabled: e.target.checked })}
                      className="accent-[#8F3557]"
                    />
                    <span>Countdown</span>
                  </label>
                  <label className="flex items-center gap-2 rounded-xl border border-[#e5ddd5] px-2.5 py-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={draftForm.automatic_redirect_enabled}
                      onChange={(e) => setDraftForm({ ...draftForm, automatic_redirect_enabled: e.target.checked })}
                      className="accent-[#8F3557]"
                    />
                    <span>Auto Redirect</span>
                  </label>
                </div>
              </section>

              {/* Section C — Single Image Upload + Guidelines */}
              <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-4">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">Single Launch Image</h2>

                <div className="rounded-xl border border-[#e5ddd5] bg-[#FAF7F4] p-3.5 text-[11px] text-[#5E4F61] space-y-1.5">
                  <div className="font-semibold text-[#3D2430]">Launch Image Guidelines</div>
                  <p className="text-[#3D2430]">
                    Upload one square image (2048 × 2048 px recommended). We will automatically fit it to all screens without distorting the image. On screens with different aspect ratios, the original image remains visible and the remaining space is filled using a matching background.
                  </p>
                  <ul className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-0.5 list-disc list-inside text-[11px]">
                    <li>Recommended: 2048 × 2048 px (1:1 square)</li>
                    <li>Format: WebP (JPG / PNG accepted)</li>
                    <li>Weight: under 2 MB (max 10 MB)</li>
                    <li>Keep faces/subjects in center 60%</li>
                    <li>Avoid embedded promotional text</li>
                    <li>One upload adapts to all devices</li>
                  </ul>
                </div>

                <div
                  onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                    const f = e.dataTransfer.files?.[0];
                    if (f) handleImageUpload(f);
                  }}
                  className={`rounded-xl border-2 border-dashed p-4 text-center transition ${
                    dragActive ? 'border-[#8F3557] bg-[#8F3557]/5' : 'border-[#d8cbbd]'
                  }`}
                >
                  <label className="cursor-pointer flex flex-col items-center gap-1.5 text-xs text-[#5E4F61]">
                    <Upload size={18} className="text-[#8F3557]" />
                    <span className="font-medium text-[#3D2430]">
                      Drag &amp; drop launch image here, or click to select
                    </span>
                    <span className="text-[11px] text-[#7A6B7D]">WebP, JPG, or PNG · Max 10 MB</span>
                    <input
                      type="file"
                      accept=".webp,.jpg,.jpeg,.png"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleImageUpload(f);
                      }}
                    />
                  </label>
                  {uploadProgress !== null && (
                    <div className="mt-3 w-full bg-[#e5ddd5] rounded-full h-1.5 overflow-hidden">
                      <div
                        className="bg-[#8F3557] h-full transition-all"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  )}
                </div>

                {data.draft.image_url && (
                  <div className="flex items-start gap-3 rounded-xl border border-[#e5ddd5] p-3">
                    <img
                      src={data.draft.image_url}
                      alt="Draft launch preview"
                      className="h-16 w-16 rounded-lg object-contain bg-[#17131E] shrink-0"
                    />
                    <div className="flex-1 text-[11px] text-[#5E4F61] space-y-1">
                      <div className="font-semibold text-[#3D2430]">
                        {imgMeta?.width} × {imgMeta?.height} px · {String(imgMeta?.original_format || '').toUpperCase()} ·{' '}
                        {imgMeta?.size_bytes ? `${Math.round(imgMeta.size_bytes / 1024)} KB` : ''}
                      </div>
                      <div>
                        Generated WebP variants: {Object.keys(imgMeta?.variants || {}).join('w, ')}w
                      </div>
                      {imgMeta?.warning && (
                        <div className="flex items-start gap-1 text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-1.5">
                          <AlertTriangle size={12} className="shrink-0 mt-0.5" />
                          <span>{imgMeta.warning}</span>
                        </div>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleRemoveImage()}
                      className="p-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50"
                      title="Remove image"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                )}
              </section>

              {/* Section D — Content & Framing */}
              <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-3">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">Launch Copy &amp; Framing</h2>
                <label className="block text-[11px] text-[#7A6B7D]">
                  Headline
                  <input
                    value={draftForm.headline}
                    onChange={(e) => setDraftForm({ ...draftForm, headline: e.target.value })}
                    className="mt-1 w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                  />
                </label>
                <label className="block text-[11px] text-[#7A6B7D]">
                  Subtitle
                  <input
                    value={draftForm.subtitle}
                    onChange={(e) => setDraftForm({ ...draftForm, subtitle: e.target.value })}
                    className="mt-1 w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                  />
                </label>
                <label className="block text-[11px] text-[#7A6B7D]">
                  Secondary Text
                  <input
                    value={draftForm.secondary_text}
                    onChange={(e) => setDraftForm({ ...draftForm, secondary_text: e.target.value })}
                    className="mt-1 w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                  />
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <label className="text-[11px] text-[#7A6B7D]">
                    Alignment
                    <select
                      value={draftForm.text_alignment}
                      onChange={(e) => setDraftForm({ ...draftForm, text_alignment: e.target.value as 'center' | 'left' | 'right' })}
                      className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]"
                    >
                      <option value="center">Center</option>
                      <option value="left">Left</option>
                      <option value="right">Right</option>
                    </select>
                  </label>
                  <label className="text-[11px] text-[#7A6B7D]">
                    Overlay ({Math.round(draftForm.overlay_opacity * 100)}%)
                    <input
                      type="range"
                      min={0.15}
                      max={0.9}
                      step={0.05}
                      value={draftForm.overlay_opacity}
                      onChange={(e) => setDraftForm({ ...draftForm, overlay_opacity: Number(e.target.value) })}
                      className="mt-2 w-full accent-[#8F3557]"
                    />
                  </label>
                  <label className="text-[11px] text-[#7A6B7D]">
                    Focal X ({draftForm.focal_point_x}%)
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={draftForm.focal_point_x}
                      onChange={(e) => setDraftForm({ ...draftForm, focal_point_x: Number(e.target.value) })}
                      className="mt-2 w-full accent-[#8F3557]"
                    />
                  </label>
                  <label className="text-[11px] text-[#7A6B7D]">
                    Focal Y ({draftForm.focal_point_y}%)
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={draftForm.focal_point_y}
                      onChange={(e) => setDraftForm({ ...draftForm, focal_point_y: Number(e.target.value) })}
                      className="mt-2 w-full accent-[#8F3557]"
                    />
                  </label>
                </div>
              </section>
            </div>

            {/* Right column: Live Device Preview System */}
            <div className="lg:col-span-6 space-y-4">
              <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-[#3D2430]">
                    <Eye size={14} className="text-[#8F3557]" /> Live Device Preview (Draft)
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setPreviewDevice('mobile')}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1 ${
                        previewDevice === 'mobile' ? 'bg-[#8F3557] text-white' : 'border border-[#e5ddd5] text-[#5E4F61]'
                      }`}
                    >
                      <Smartphone size={12} /> Mobile
                    </button>
                    <button
                      type="button"
                      onClick={() => setPreviewDevice('tablet')}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1 ${
                        previewDevice === 'tablet' ? 'bg-[#8F3557] text-white' : 'border border-[#e5ddd5] text-[#5E4F61]'
                      }`}
                    >
                      <Tablet size={12} /> Tablet
                    </button>
                    <button
                      type="button"
                      onClick={() => setPreviewDevice('desktop')}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1 ${
                        previewDevice === 'desktop' ? 'bg-[#8F3557] text-white' : 'border border-[#e5ddd5] text-[#5E4F61]'
                      }`}
                    >
                      <Monitor size={12} /> Desktop
                    </button>
                    <button
                      type="button"
                      onClick={() => setFullScreenPreview(true)}
                      className="px-2.5 py-1 rounded-lg border border-[#e5ddd5] text-[11px] font-medium text-[#5E4F61] hover:bg-[#FAF7F4] flex items-center gap-1"
                    >
                      <Maximize2 size={12} /> Full Screen
                    </button>
                  </div>
                </div>

                <div className="rounded-2xl bg-[#FAF7F4] p-4 flex justify-center overflow-hidden">
                  <div
                    className={`rounded-2xl overflow-hidden border border-[#35253F]/20 shadow-lg transition-all ${
                      previewDevice === 'mobile'
                        ? 'w-[320px] h-[568px]'
                        : previewDevice === 'tablet'
                          ? 'w-[460px] h-[614px]'
                          : 'w-full h-[460px]'
                    }`}
                  >
                    <LaunchExperience
                      initialData={previewPayload}
                      previewMode
                      previewDevice={previewDevice}
                    />
                  </div>
                </div>
              </section>

              {/* Audit Logs */}
              {data.audit_logs?.length > 0 && (
                <section className="rounded-2xl border border-[#e5ddd5] bg-white p-5">
                  <h3 className="font-serif text-base font-semibold text-[#3D2430] mb-2">Launch Audit Trail</h3>
                  <div className="space-y-1.5 max-h-56 overflow-y-auto text-xs text-[#5E4F61]">
                    {data.audit_logs.map((a) => (
                      <div key={a.id} className="flex items-center justify-between py-1 border-b border-[#f5efe9] last:border-0">
                        <span><strong className="text-[#3D2430]">{a.action}</strong> · {a.admin_email}</span>
                        <span className="text-[11px] text-[#7A6B7D]">{new Date(a.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </div>
          </div>
        </>
      )}

      {/* Full Screen Preview Modal */}
      {fullScreenPreview && (
        <div className="fixed inset-0 z-50 bg-[#17131E]">
          <button
            type="button"
            onClick={() => setFullScreenPreview(false)}
            className="fixed top-4 right-4 z-[60] px-3 py-1.5 rounded-full bg-[#35253F]/90 border border-[#D5AE78]/40 text-xs font-semibold text-[#F2EDE9] flex items-center gap-1.5"
          >
            <X size={14} /> Exit Full Screen Preview
          </button>
          <LaunchExperience initialData={previewPayload} previewMode previewDevice="fullscreen" />
        </div>
      )}
    </div>
  );
}
