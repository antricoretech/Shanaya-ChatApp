'use client';

import React, { useEffect, useState } from 'react';
import {
  Plus,
  CheckCircle,
  Archive,
  RefreshCw,
  Calendar,
  X,
  Film,
  Images,
  Image as ImageIcon,
  Music2,
  Trash2,
  Upload,
  Edit3,
  Sparkles,
  SlidersHorizontal,
  Eye,
} from 'lucide-react';
import Link from 'next/link';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader, AdminSelect } from '../_components/AdminUI';

interface ReleaseItem {
  id: string;
  title: string;
  kind: string;
  category: string;
  description?: string;
  release_at: string;
  required_plan: 'Free' | 'Premium' | 'Premium Plus';
  status: string;
  image_url?: string | null;
  created_at: string;
}

interface DiscoverPost {
  id: string;
  title: string;
  caption: string;
  kind: 'photo' | 'reel' | 'carousel';
  media_urls: string[];
  poster_url?: string | null;
  alt_text?: string | null;
  audio_url?: string | null;
  audio_label?: string;
  chat_prompt?: string;
  likes: number;
  saves?: number;
  status: string;
  publish_at?: string | null;
  sort_order?: number;
  created_at: string;
}

function toAdminDiscoverMediaUrl(url?: string | null): string | undefined {
  if (!url) return undefined;
  return url.startsWith('/api/v1/discover/media/')
    ? url.replace('/api/v1/discover/media/', '/api/v1/admin/discover/media/')
    : url;
}

export default function AdminDiscoverPage() {
  const [releases, setReleases] = useState<ReleaseItem[]>([]);
  const [posts, setPosts] = useState<DiscoverPost[]>([]);
  const [dailyStatus, setDailyStatus] = useState<{
    enabled: boolean;
    auto_publish: boolean;
    posts_per_day: number;
    interval_hours: number;
    start_time_ist: string;
    slots_ist: string[];
    completed_slots_today: number;
    image_provider_mode: string;
    pixverse_image_model: string;
    ai_gen_discover_enabled: boolean;
    ai_gen_releases_enabled: boolean;
    ai_gen_default_aspect_ratio: string;
    schedule_ist: string;
    last_run_ist: string | null;
  } | null>(null);
  const [generatingDaily, setGeneratingDaily] = useState(false);
  const [configOpen, setConfigOpen] = useState(false);
  const [savingConfig, setSavingConfig] = useState(false);
  const [cfgEnabled, setCfgEnabled] = useState(false);
  const [cfgAutoPublish, setCfgAutoPublish] = useState(true);
  const [cfgPostsPerDay, setCfgPostsPerDay] = useState(3);
  const [cfgIntervalHours, setCfgIntervalHours] = useState(6);
  const [cfgStartTimeIst, setCfgStartTimeIst] = useState('00:15');
  const [cfgAspectRatio, setCfgAspectRatio] = useState('3:4');
  const [customDiscoverPrompt, setCustomDiscoverPrompt] = useState('');
  const [aiReleaseModalOpen, setAiReleaseModalOpen] = useState(false);
  const [aiRelTitle, setAiRelTitle] = useState('');
  const [aiRelPrompt, setAiRelPrompt] = useState('');
  const [aiRelKind, setAiRelKind] = useState('Photo collection');
  const [aiRelCategory, setAiRelCategory] = useState('Stories');
  const [aiRelPlan, setAiRelPlan] = useState<'Free' | 'Premium' | 'Premium Plus'>('Premium');
  const [aiRelStatus, setAiRelStatus] = useState<'scheduled' | 'published' | 'draft'>('scheduled');
  const [aiRelAspectRatio, setAiRelAspectRatio] = useState('3:4');
  const [generatingRelease, setGeneratingRelease] = useState(false);
  const [loading, setLoading] = useState(true);

  // Release schedule modal state
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [editingReleaseId, setEditingReleaseId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [kind, setKind] = useState('Photo collection');
  const [category, setCategory] = useState('Stories');
  const [releaseAt, setReleaseAt] = useState('');
  const [requiredPlan, setRequiredPlan] = useState<'Free' | 'Premium' | 'Premium Plus'>('Free');
  const [releaseDescription, setReleaseDescription] = useState('');
  const [releaseStatus, setReleaseStatus] = useState<'scheduled' | 'published' | 'draft' | 'archived'>('scheduled');
  const [releaseImageFile, setReleaseImageFile] = useState<File | null>(null);

  // Feed post upload/edit modal state
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [editingPostId, setEditingPostId] = useState<string | null>(null);
  const [previewPost, setPreviewPost] = useState<DiscoverPost | null>(null);
  const [postTitle, setPostTitle] = useState('');
  const [postCaption, setPostCaption] = useState('');
  const [postKind, setPostKind] = useState<'photo' | 'reel' | 'carousel'>('photo');
  const [postStatus, setPostStatus] = useState<'published' | 'scheduled' | 'draft' | 'archived'>('published');
  const [postPublishAt, setPostPublishAt] = useState('');
  const [postAltText, setPostAltText] = useState('');
  const [postSortOrder, setPostSortOrder] = useState(0);
  const [audioLabel, setAudioLabel] = useState('Original audio · Shanaya Mehra');
  const [chatPrompt, setChatPrompt] = useState('');
  const [mediaFiles, setMediaFiles] = useState<FileList | null>(null);
  const [posterFile, setPosterFile] = useState<File | null>(null);
  const [audioFile, setAudioFile] = useState<File | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchAll = () => {
    setLoading(true);
    Promise.all([
      adminFetch<ReleaseItem[]>('/releases'),
      adminFetch<DiscoverPost[]>('/discover/posts'),
      adminFetch<any>('/discover/daily-status').catch(() => null),
    ])
      .then(([relRes, postRes, dailyRes]) => {
        setReleases(relRes);
        setPosts(postRes);
        if (dailyRes) {
          setDailyStatus(dailyRes);
          setCfgEnabled(Boolean(dailyRes.enabled));
          setCfgAutoPublish(Boolean(dailyRes.auto_publish));
          setCfgPostsPerDay(Number(dailyRes.posts_per_day || 3));
          setCfgIntervalHours(Number(dailyRes.interval_hours || 6));
          setCfgStartTimeIst(String(dailyRes.start_time_ist || '00:15'));
          setCfgAspectRatio(String(dailyRes.ai_gen_default_aspect_ratio || '3:4'));
        }
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch Discover data.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchAll();
    const d = new Date(Date.now() + 86400000);
    setReleaseAt(d.toISOString().slice(0, 16));
  }, []);

  useEffect(() => {
    if (!createModalOpen && !uploadModalOpen) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (uploadModalOpen) setUploadModalOpen(false);
      else if (createModalOpen) setCreateModalOpen(false);
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [createModalOpen, uploadModalOpen]);

  const openCreateRelease = () => {
    setEditingReleaseId(null);
    setTitle('');
    setKind('Photo collection');
    setCategory('Stories');
    setRequiredPlan('Free');
    setReleaseDescription('');
    setReleaseStatus('scheduled');
    setReleaseImageFile(null);
    const d = new Date(Date.now() + 86400000);
    setReleaseAt(d.toISOString().slice(0, 16));
    setCreateModalOpen(true);
  };

  const openEditRelease = (r: ReleaseItem) => {
    setEditingReleaseId(r.id);
    setTitle(r.title);
    setKind(r.kind);
    setCategory(r.category);
    setRequiredPlan(r.required_plan);
    setReleaseDescription(r.description || '');
    setReleaseStatus((r.status as any) || 'scheduled');
    setReleaseImageFile(null);
    setReleaseAt(new Date(r.release_at).toISOString().slice(0, 16));
    setCreateModalOpen(true);
  };

  const handleSaveRelease = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      const form = new FormData();
      form.append('title', title);
      form.append('kind', kind);
      form.append('category', category);
      form.append('release_at', new Date(releaseAt).toISOString());
      form.append('required_plan', requiredPlan);
      form.append('description', releaseDescription || title);
      form.append('status', releaseStatus);
      if (releaseImageFile) form.append('image_file', releaseImageFile);

      if (editingReleaseId) {
        await adminFetch(`/releases/${editingReleaseId}`, { method: 'PATCH', body: form });
        setSuccess(`Release '${title}' updated.`);
      } else {
        await adminFetch('/releases/upload', { method: 'POST', body: form });
        setSuccess(`Release '${title}' scheduled successfully.`);
      }
      setCreateModalOpen(false);
      setEditingReleaseId(null);
      setTitle('');
      setReleaseDescription('');
      setReleaseImageFile(null);
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to save release.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteRelease = async (r: ReleaseItem) => {
    if (!window.confirm(`Delete release '${r.title}'?`)) return;
    try {
      await adminFetch(`/releases/${r.id}`, { method: 'DELETE' });
      setSuccess(`Deleted release '${r.title}'.`);
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to delete release.');
    }
  };

  const openUploadPost = () => {
    setEditingPostId(null);
    setPostTitle('');
    setPostCaption('');
    setPostKind('photo');
    setPostStatus('published');
    setPostPublishAt(new Date(Date.now() + 3600000).toISOString().slice(0, 16));
    setPostAltText('');
    setPostSortOrder(0);
    setAudioLabel('Original audio · Shanaya Mehra');
    setChatPrompt('');
    setMediaFiles(null);
    setPosterFile(null);
    setAudioFile(null);
    setUploadModalOpen(true);
  };

  const openEditPost = (p: DiscoverPost) => {
    setEditingPostId(p.id);
    setPostTitle(p.title);
    setPostCaption(p.caption || '');
    setPostKind(p.kind);
    setPostStatus((p.status as any) || 'published');
    setPostPublishAt(
      p.publish_at ? new Date(p.publish_at).toISOString().slice(0, 16) : new Date(Date.now() + 3600000).toISOString().slice(0, 16)
    );
    setPostAltText(p.alt_text || '');
    setPostSortOrder(Number(p.sort_order ?? 0));
    setAudioLabel(p.audio_label || 'Original audio · Shanaya Mehra');
    setChatPrompt(p.chat_prompt || '');
    setMediaFiles(null);
    setPosterFile(null);
    setAudioFile(null);
    setUploadModalOpen(true);
  };

  const handleSavePost = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingPostId && (!mediaFiles || mediaFiles.length === 0)) {
      setError('Please select at least one image or video file.');
      return;
    }
    if (mediaFiles && mediaFiles.length > 0 && postKind === 'carousel' && mediaFiles.length < 2) {
      setError('Carousel posts require at least 2 images.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      const form = new FormData();
      form.append('title', postTitle);
      form.append('caption', postCaption);
      form.append('kind', postKind);
      form.append('audio_label', audioLabel);
      form.append('chat_prompt', chatPrompt);
      form.append('status', postStatus);
      form.append('alt_text', postAltText);
      form.append('sort_order', String(postSortOrder));
      if (postStatus === 'scheduled' && postPublishAt) {
        form.append('publish_at', new Date(postPublishAt).toISOString());
      } else if (editingPostId && postStatus !== 'scheduled') {
        form.append('publish_at', '');
      }
      if (mediaFiles) {
        Array.from(mediaFiles).forEach((file) => form.append('files', file));
      }
      if (posterFile) form.append('poster_file', posterFile);
      if (audioFile) form.append('audio_file', audioFile);

      if (editingPostId) {
        await adminFetch(`/discover/posts/${editingPostId}`, { method: 'PATCH', body: form });
        setSuccess(`Discover ${postKind} '${postTitle}' updated.`);
      } else {
        await adminFetch('/discover/posts', { method: 'POST', body: form });
        setSuccess(`Discover ${postKind} '${postTitle}' uploaded and ${postStatus}.`);
      }

      setUploadModalOpen(false);
      setEditingPostId(null);
      setPostTitle('');
      setPostCaption('');
      setChatPrompt('');
      setMediaFiles(null);
      setAudioFile(null);
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to save Discover post.');
    } finally {
      setSubmitting(false);
    }
  };

  const handlePostStatus = async (postId: string, currentStatus: string) => {
    const action = currentStatus === 'published' ? 'archive' : 'publish';
    try {
      await adminFetch(`/discover/posts/${postId}/${action}`, { method: 'POST' });
      setSuccess(`Discover post ${action}d.`);
      setPreviewPost((cur) =>
        cur && cur.id === postId ? { ...cur, status: action === 'archive' ? 'archived' : 'published' } : cur,
      );
      fetchAll();
    } catch (err: any) {
      setError(err.message || `Failed to ${action} Discover post.`);
    }
  };

  const handleDeletePost = async (postId: string, postTitleText: string) => {
    if (!window.confirm(`Delete Discover post '${postTitleText}'?`)) return;
    try {
      await adminFetch(`/discover/posts/${postId}`, { method: 'DELETE' });
      setSuccess(`Deleted Discover post '${postTitleText}'.`);
      setPreviewPost((cur) => (cur && cur.id === postId ? null : cur));
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to delete Discover post.');
    }
  };

  const handleGenerateDailyNow = async () => {
    setGeneratingDaily(true);
    setError(null);
    setSuccess(null);
    try {
      const body = customDiscoverPrompt.trim()
        ? { prompt: customDiscoverPrompt.trim(), aspect_ratio: cfgAspectRatio }
        : { aspect_ratio: cfgAspectRatio };
      const post = await adminFetch<any>('/discover/generate-daily', {
        method: 'POST',
        body: JSON.stringify(body),
      });
      setSuccess(`Generated "${post.title}" via ${post.provider_used || 'PixVerse'} (${post.status}).`);
      setCustomDiscoverPrompt('');
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to generate daily Discover post.');
    } finally {
      setGeneratingDaily(false);
    }
  };

  const handleSaveScheduleConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingConfig(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await adminFetch<any>('/discover/daily-config', {
        method: 'PUT',
        body: JSON.stringify({
          enabled: cfgEnabled,
          auto_publish: cfgAutoPublish,
          posts_per_day: cfgPostsPerDay,
          interval_hours: cfgIntervalHours,
          start_time_ist: cfgStartTimeIst,
          ai_gen_default_aspect_ratio: cfgAspectRatio,
        }),
      });
      setDailyStatus(updated);
      setConfigOpen(false);
      setSuccess(`Saved Discover schedule: ${updated.schedule_ist}.`);
    } catch (err: any) {
      setError(err.message || 'Failed to save Discover schedule.');
    } finally {
      setSavingConfig(false);
    }
  };

  const handleGenerateAiRelease = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingRelease(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/releases/generate', {
        method: 'POST',
        body: JSON.stringify({
          title: aiRelTitle,
          prompt: aiRelPrompt,
          kind: aiRelKind,
          category: aiRelCategory,
          release_at: releaseAt ? new Date(releaseAt).toISOString() : null,
          required_plan: aiRelPlan,
          status: aiRelStatus,
          aspect_ratio: aiRelAspectRatio,
        }),
      });
      setAiReleaseModalOpen(false);
      setAiRelTitle('');
      setAiRelPrompt('');
      setSuccess(`Generated Release "${res.title}" with PixVerse (${res.model_used}).`);
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to generate Release with PixVerse.');
    } finally {
      setGeneratingRelease(false);
    }
  };

  const handleStatusToggle = async (releaseId: string, currentStatus: string) => {
    const action = currentStatus === 'published' ? 'archive' : 'publish';
    try {
      await adminFetch(`/releases/${releaseId}/${action}`, { method: 'POST' });
      setSuccess(`Release status updated to ${action}d.`);
      fetchAll();
    } catch (err: any) {
      setError(err.message || 'Failed to update release status.');
    }
  };

  return (
    <div className="space-y-8">
      <AdminPageHeader
        title="Discover Feed & Release Schedule"
        subtitle="Upload Reels, Carousels, Photos & Audio for the Discover feed, and manage scheduled drops"
        action={
          <div className="flex flex-wrap gap-2">
            <button
              onClick={openUploadPost}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-midnight text-xs font-semibold transition-colors"
            >
              <Upload size={15} />
              <span>Upload Reel / Post</span>
            </button>
            <button
              onClick={openCreateRelease}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-ivory text-xs font-medium transition-colors"
            >
              <Plus size={15} />
              <span>Schedule Release</span>
            </button>
            {dailyStatus?.ai_gen_releases_enabled !== false && (
              <button
                onClick={() => setAiReleaseModalOpen(true)}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#9A6E32] hover:bg-[#825B26] text-white text-xs font-semibold shadow-sm transition-colors"
              >
                <Sparkles size={15} />
                <span>AI Generate Release</span>
              </button>
            )}
          </div>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {dailyStatus && (
        <div className="rounded-2xl bg-[#1d1527] border border-white/10 p-5 space-y-4">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Sparkles size={16} className="text-champagne" />
                <h2 className="font-serif text-lg text-ivory">AI Discover Auto-Schedule ({dailyStatus.schedule_ist})</h2>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono uppercase ${dailyStatus.enabled ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/10 text-lavender'}`}>
                  {dailyStatus.enabled ? 'Scheduled' : 'Paused'}
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-white/5 text-lavender">
                  Today: {dailyStatus.completed_slots_today ?? 0}/{dailyStatus.posts_per_day ?? 3}
                </span>
              </div>
              <p className="text-xs text-lavender">
                Provider: PixVerse ({dailyStatus.image_provider_mode} · {dailyStatus.pixverse_image_model}) · Mode: {dailyStatus.auto_publish ? 'Auto-publish' : 'Draft'}
                {dailyStatus.last_run_ist ? ` · Last run: ${dailyStatus.last_run_ist}` : ''}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setConfigOpen((v) => !v)}
                className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-white/10 bg-white/5 hover:bg-white/10 text-xs text-ivory"
              >
                <SlidersHorizontal size={14} />
                <span>{configOpen ? 'Hide Schedule' : 'Configure Schedule'}</span>
              </button>
              <Link href="/admin/settings" className="px-3 py-2 rounded-xl border border-white/10 bg-white/5 hover:bg-white/10 text-xs text-ivory">
                Image Settings
              </Link>
              <button
                onClick={handleGenerateDailyNow}
                disabled={generatingDaily || dailyStatus.ai_gen_discover_enabled === false}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-champagne text-midnight text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                <Sparkles size={14} />
                <span>{generatingDaily ? 'Generating…' : 'Generate Post Now'}</span>
              </button>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={customDiscoverPrompt}
              onChange={(e) => setCustomDiscoverPrompt(e.target.value)}
              placeholder="Optional custom scene prompt for Generate Post Now (leave blank for AI-planned scene)…"
              className="flex-1 px-3 py-2 rounded-xl bg-[#150f1d] border border-white/10 text-xs text-ivory placeholder:text-lavender/60"
            />
          </div>

          {configOpen && (
            <form onSubmit={handleSaveScheduleConfig} className="pt-3 border-t border-white/10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
              <label className="flex items-center gap-2 text-xs text-ivory py-2">
                <input
                  type="checkbox"
                  checked={cfgEnabled}
                  onChange={(e) => setCfgEnabled(e.target.checked)}
                  className="rounded border-white/20"
                />
                <span>Enable Auto-Post</span>
              </label>
              <label className="flex items-center gap-2 text-xs text-ivory py-2">
                <input
                  type="checkbox"
                  checked={cfgAutoPublish}
                  onChange={(e) => setCfgAutoPublish(e.target.checked)}
                  className="rounded border-white/20"
                />
                <span>Auto-Publish</span>
              </label>
              <div>
                <label className="block text-[11px] text-lavender mb-1">Posts / Day (1-4)</label>
                <input
                  type="number"
                  min={1}
                  max={4}
                  value={cfgPostsPerDay}
                  onChange={(e) => setCfgPostsPerDay(Math.max(1, Math.min(4, Number(e.target.value) || 3)))}
                  className="w-full px-3 py-2 rounded-xl bg-[#150f1d] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-[11px] text-lavender mb-1">Interval (Hours)</label>
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={cfgIntervalHours}
                  onChange={(e) => setCfgIntervalHours(Math.max(1, Math.min(12, Number(e.target.value) || 6)))}
                  className="w-full px-3 py-2 rounded-xl bg-[#150f1d] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-[11px] text-lavender mb-1">First Slot (IST HH:MM)</label>
                <input
                  type="text"
                  value={cfgStartTimeIst}
                  onChange={(e) => setCfgStartTimeIst(e.target.value)}
                  placeholder="00:15"
                  className="w-full px-3 py-2 rounded-xl bg-[#150f1d] border border-white/10 text-xs text-ivory"
                />
              </div>
              <button
                type="submit"
                disabled={savingConfig}
                className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold hover:bg-blush/90 disabled:opacity-50"
              >
                {savingConfig ? 'Saving…' : 'Save Schedule'}
              </button>
            </form>
          )}
        </div>
      )}

      {/* Discover Reels, Carousels & Photos Feed Table */}
      <section className="space-y-3">
        <h2 className="font-serif text-xl text-ivory">Discover Reels, Carousels &amp; Photos ({posts.length})</h2>
        <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
                <tr>
                  <th className="p-4">Preview &amp; Title</th>
                  <th className="p-4">Type</th>
                  <th className="p-4">Audio</th>
                  <th className="p-4">Engagement</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                      Loading Discover posts…
                    </td>
                  </tr>
                ) : posts.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      No Discover posts yet. Upload a Reel, Carousel, or Photo above.
                    </td>
                  </tr>
                ) : (
                  posts.map((p) => {
                    const isPub = p.status === 'published';
                    const KindIcon = p.kind === 'reel' ? Film : p.kind === 'carousel' ? Images : ImageIcon;
                    const thumb = toAdminDiscoverMediaUrl(
                      p.kind === 'reel' ? (p.poster_url || p.media_urls?.[0]) : p.media_urls?.[0]
                    );
                    const isVideoThumb = p.kind === 'reel' && !p.poster_url && Boolean(thumb);
                    return (
                      <tr key={p.id} className="hover:bg-white/5 transition-colors">
                        <td className="p-4">
                          <div className="flex items-center gap-3">
                            <button
                              type="button"
                              onClick={() => setPreviewPost(p)}
                              aria-label={`Open preview for ${p.title}`}
                              title="Click to preview"
                              className="group relative shrink-0 rounded-lg focus:outline-none focus:ring-2 focus:ring-champagne/60 cursor-pointer"
                            >
                              {isVideoThumb && thumb ? (
                                <div className="relative h-12 w-9 overflow-hidden rounded-lg border border-white/10 group-hover:border-champagne/60 transition-colors bg-[#130f1a]">
                                  <video
                                    src={`${thumb}#t=0.1`}
                                    muted
                                    playsInline
                                    preload="metadata"
                                    className="h-full w-full object-cover"
                                  />
                                  <span className="absolute bottom-0.5 right-0.5 rounded bg-black/75 p-0.5 text-blush">
                                    <Film size={9} />
                                  </span>
                                </div>
                              ) : thumb ? (
                                <div className="relative h-12 w-9 overflow-hidden rounded-lg border border-white/10 group-hover:border-champagne/60 transition-colors bg-[#130f1a]">
                                  <img
                                    src={thumb}
                                    alt={p.title}
                                    className="h-full w-full object-cover"
                                  />
                                  {p.kind === 'reel' && (
                                    <span className="absolute bottom-0.5 right-0.5 rounded bg-black/75 p-0.5 text-blush">
                                      <Film size={9} />
                                    </span>
                                  )}
                                </div>
                              ) : (
                                <div className="grid h-12 w-9 place-items-center rounded-lg bg-[#130f1a] border border-white/10 text-blush group-hover:border-champagne/60 transition-colors">
                                  <KindIcon size={16} />
                                </div>
                              )}
                            </button>
                            <div className="min-w-0 max-w-xs">
                              <div className="font-semibold text-ivory truncate">{p.title}</div>
                              <div className="text-[11px] text-lavender truncate">{p.caption || 'No caption'}</div>
                            </div>
                          </div>
                        </td>
                        <td className="p-4 font-mono text-champagne uppercase">
                          <span className="inline-flex items-center gap-1.5">
                            <KindIcon size={13} />
                            {p.kind} ({p.media_urls?.length || 0})
                          </span>
                        </td>
                        <td className="p-4 text-lavender">
                          <span className="inline-flex items-center gap-1">
                            <Music2 size={12} className={p.audio_url ? 'text-emerald-400' : 'text-lavender/50'} />
                            <span className="truncate max-w-[160px]">{p.audio_url ? p.audio_label : 'None'}</span>
                          </span>
                        </td>
                        <td className="p-4 font-mono text-ivory whitespace-nowrap">
                          <div>{p.likes ?? 0} likes</div>
                          <div className="text-[11px] text-lavender">{p.saves ?? 0} saves</div>
                        </td>
                        <td className="p-4">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                            isPub
                              ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                              : p.status === 'scheduled'
                              ? 'bg-amber-500/20 text-amber-200 border border-amber-500/30'
                              : 'bg-white/10 text-lavender border border-white/10'
                          }`}>
                            {p.status}
                          </span>
                          {p.status === 'scheduled' && p.publish_at && (
                            <div className="mt-1 text-[10px] text-lavender/80">
                              {new Date(p.publish_at).toLocaleString()}
                            </div>
                          )}
                        </td>
                        <td className="p-4 text-right space-x-2 whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => setPreviewPost(p)}
                            className="px-2.5 py-1 rounded-lg text-xs font-medium border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1 transition-colors"
                          >
                            <Eye size={12} />
                            <span>Preview</span>
                          </button>
                          <button
                            onClick={() => openEditPost(p)}
                            className="px-2.5 py-1 rounded-lg text-xs font-medium border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1 transition-colors"
                          >
                            <Edit3 size={12} />
                            <span>Edit</span>
                          </button>
                          <button
                            onClick={() => handlePostStatus(p.id, p.status)}
                            className={`px-3 py-1 rounded-lg text-xs font-medium border inline-flex items-center gap-1 transition-colors ${
                              isPub
                                ? 'bg-rose/10 hover:bg-rose/20 text-rose border-rose/30'
                                : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                            }`}
                          >
                            {isPub ? <Archive size={12} /> : <CheckCircle size={12} />}
                            <span>{isPub ? 'Archive' : 'Publish'}</span>
                          </button>
                          <button
                            onClick={() => handleDeletePost(p.id, p.title)}
                            aria-label={`Delete ${p.title}`}
                            className="p-1.5 rounded-lg bg-white/5 hover:bg-rose/20 text-lavender hover:text-rose border border-white/10 inline-flex items-center"
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Scheduled Releases Table */}
      <section className="space-y-3">
        <h2 className="font-serif text-xl text-ivory">Scheduled Releases ({releases.length})</h2>
        <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
                <tr>
                  <th className="p-4">Title</th>
                  <th className="p-4">Kind / Category</th>
                  <th className="p-4">Scheduled Date</th>
                  <th className="p-4">Required Plan</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                      Loading release schedule…
                    </td>
                  </tr>
                ) : releases.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      No scheduled releases in catalog.
                    </td>
                  </tr>
                ) : (
                  releases.map((r) => {
                    const isPub = r.status === 'published';
                    const isSched = r.status === 'scheduled';
                    return (
                      <tr key={r.id} className="hover:bg-white/5 transition-colors">
                        <td className="p-4">
                          <div className="flex items-center gap-3">
                            {r.image_url ? (
                              <img src={r.image_url} alt={r.title} className="h-11 w-14 rounded-lg object-cover border border-white/10 shrink-0" />
                            ) : (
                              <div className="grid h-11 w-14 place-items-center rounded-lg bg-[#130f1a] border border-white/10 text-purple-400 shrink-0">
                                <Calendar size={15} />
                              </div>
                            )}
                            <div className="min-w-0 max-w-xs">
                              <div className="font-semibold text-ivory truncate">{r.title}</div>
                              {r.description && <div className="text-[11px] text-lavender truncate">{r.description}</div>}
                            </div>
                          </div>
                        </td>
                        <td className="p-4 text-lavender font-mono">
                          {r.kind} · <span className="text-champagne">{r.category}</span>
                        </td>
                        <td className="p-4 font-mono text-lavender">
                          <span className="flex items-center gap-1.5">
                            <Calendar size={13} className="text-purple-400" />
                            <span>{new Date(r.release_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}</span>
                          </span>
                        </td>
                        <td className="p-4 font-mono text-champagne">{r.required_plan}</td>
                        <td className="p-4">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                            isPub
                              ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                              : isSched
                              ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30'
                              : 'bg-white/10 text-lavender border border-white/10'
                          }`}>
                            {r.status}
                          </span>
                        </td>
                        <td className="p-4 text-right space-x-2 whitespace-nowrap">
                          <button
                            onClick={() => openEditRelease(r)}
                            className="px-2.5 py-1 rounded-lg text-xs font-medium border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1 transition-colors"
                          >
                            <Edit3 size={12} />
                            <span>Edit</span>
                          </button>
                          <button
                            onClick={() => handleStatusToggle(r.id, r.status)}
                            className={`px-3 py-1 rounded-lg text-xs font-medium border inline-flex items-center gap-1.5 transition-colors ${
                              isPub
                                ? 'bg-rose/10 hover:bg-rose/20 text-rose border-rose/30'
                                : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                            }`}
                          >
                            {isPub ? <Archive size={12} /> : <CheckCircle size={12} />}
                            <span>{isPub ? 'Archive' : 'Publish'}</span>
                          </button>
                          <button
                            onClick={() => handleDeleteRelease(r)}
                            aria-label={`Delete ${r.title}`}
                            className="p-1.5 rounded-lg bg-white/5 hover:bg-rose/20 text-lavender hover:text-rose border border-white/10 inline-flex items-center"
                          >
                            <Trash2 size={13} />
                          </button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Upload / Edit Reel, Carousel, Photo or Audio Modal */}
      {uploadModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <form onSubmit={handleSavePost} className="w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">
                {editingPostId ? 'Edit Discover Post' : 'Upload Discover Reel, Carousel, Photo or Audio'}
              </h3>
              <button type="button" onClick={() => setUploadModalOpen(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Post Type</label>
              <div className="grid grid-cols-3 gap-2">
                {([
                  ['photo', 'Photo', ImageIcon],
                  ['carousel', 'Carousel', Images],
                  ['reel', 'Reel (Video)', Film],
                ] as const).map(([key, label, Icon]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => { setPostKind(key); setMediaFiles(null); }}
                    className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                      postKind === key ? 'border-[#8F3557] bg-[#8F3557] text-white shadow-sm' : 'border-white/10 bg-[#130f1a] text-lavender'
                    }`}
                  >
                    <Icon size={14} />
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Title</label>
              <input
                type="text"
                required
                value={postTitle}
                onChange={(e) => setPostTitle(e.target.value)}
                placeholder="e.g. Evening Walk in Indiranagar"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Caption</label>
              <textarea
                rows={2}
                value={postCaption}
                onChange={(e) => setPostCaption(e.target.value)}
                placeholder="Write Shanaya's caption..."
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                {postKind === 'reel' ? 'Video File (.mp4, .webm, .mov)' : postKind === 'carousel' ? 'Images (select 2+ images)' : 'Image File (.jpg, .png, .webp)'}
                {editingPostId && <span className="text-lavender/60"> (leave blank to keep existing)</span>}
              </label>
              <input
                type="file"
                required={!editingPostId}
                multiple={postKind === 'carousel'}
                accept={postKind === 'reel' ? 'video/mp4,video/webm,video/quicktime' : 'image/jpeg,image/png,image/webp'}
                onChange={(e) => setMediaFiles(e.target.files)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-lavender file:mr-3 file:rounded-lg file:border-0 file:bg-blush/20 file:px-3 file:py-1 file:text-xs file:text-blush"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Optional Audio Track (.mp3, .wav, .m4a)</label>
                <input
                  type="file"
                  accept="audio/mpeg,audio/wav,audio/mp4,audio/ogg,.mp3,.wav,.m4a,.ogg"
                  onChange={(e) => setAudioFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-lavender file:mr-2 file:rounded-lg file:border-0 file:bg-white/10 file:px-2 file:py-1 file:text-xs file:text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Audio Label</label>
                <input
                  type="text"
                  value={audioLabel}
                  onChange={(e) => setAudioLabel(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Optional Poster Image (.jpg, .png, .webp)</label>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => setPosterFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-lavender file:mr-2 file:rounded-lg file:border-0 file:bg-white/10 file:px-2 file:py-1 file:text-xs file:text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Accessibility Alt Text</label>
                <input
                  type="text"
                  value={postAltText}
                  onChange={(e) => setPostAltText(e.target.value)}
                  placeholder="Describe the scene for screen readers..."
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Status</label>
                <AdminSelect
                  ariaLabel="Post status"
                  value={postStatus}
                  onChange={(val) => setPostStatus(val as 'published' | 'scheduled' | 'draft' | 'archived')}
                  options={[
                    { value: 'published', label: 'Published' },
                    { value: 'scheduled', label: 'Scheduled' },
                    { value: 'draft', label: 'Draft' },
                    { value: 'archived', label: 'Archived' },
                  ]}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Sort Order (lower appears first)</label>
                <input
                  type="number"
                  value={postSortOrder}
                  onChange={(e) => setPostSortOrder(Number(e.target.value) || 0)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            </div>

            {postStatus === 'scheduled' && (
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Scheduled Publication Time (Local)</label>
                <input
                  type="datetime-local"
                  required
                  value={postPublishAt}
                  onChange={(e) => setPostPublishAt(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Chat Starter Prompt (when user taps Message)</label>
              <input
                type="text"
                value={chatPrompt}
                onChange={(e) => setChatPrompt(e.target.value)}
                placeholder="Optional prompt pre-filled in Chat..."
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setUploadModalOpen(false)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-semibold text-midnight"
              >
                {submitting ? 'Saving…' : editingPostId ? 'Save Changes' : 'Save Post'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Discover Post Preview Modal */}
      {previewPost && (
        <div
          onClick={(e) => {
            if (e.target === e.currentTarget) setPreviewPost(null);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={`Preview ${previewPost.title}`}
        >
          <div className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-white/10">
              <div>
                <h3 className="font-serif text-base font-semibold text-ivory">{previewPost.title}</h3>
                <p className="text-[11px] font-mono uppercase text-lavender">
                  {previewPost.kind} · {previewPost.status}
                </p>
              </div>
              <button type="button" onClick={() => setPreviewPost(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            <div className="aspect-[9/14] max-h-[60vh] w-full bg-black relative">
              {previewPost.kind === 'reel' ? (
                <video
                  src={toAdminDiscoverMediaUrl(previewPost.media_urls?.[0])}
                  poster={toAdminDiscoverMediaUrl(previewPost.poster_url)}
                  controls
                  playsInline
                  className="h-full w-full object-cover"
                />
              ) : (
                <img
                  src={toAdminDiscoverMediaUrl(previewPost.media_urls?.[0])}
                  alt={previewPost.alt_text || previewPost.title}
                  className="h-full w-full object-cover"
                />
              )}
            </div>
            <div className="p-4 space-y-2 text-xs">
              <p className="text-ivory/90">{previewPost.caption || 'No caption'}</p>
              {previewPost.alt_text && (
                <p className="text-[11px] text-lavender">Alt: {previewPost.alt_text}</p>
              )}
              <div className="flex items-center justify-between pt-2 text-[11px] text-lavender">
                <span>{previewPost.likes ?? 0} likes · {previewPost.saves ?? 0} saves</span>
                <span>Sort: {previewPost.sort_order ?? 0}</span>
              </div>
              <div className="flex items-center justify-end gap-2 pt-3 mt-2 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => {
                    const target = previewPost;
                    setPreviewPost(null);
                    openEditPost(target);
                  }}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium border border-white/15 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1.5 transition-colors"
                >
                  <Edit3 size={13} />
                  <span>Edit</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handlePostStatus(previewPost.id, previewPost.status)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border inline-flex items-center gap-1.5 transition-colors ${
                    previewPost.status === 'published'
                      ? 'bg-rose/10 hover:bg-rose/20 text-rose border-rose/30'
                      : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                  }`}
                >
                  {previewPost.status === 'published' ? <Archive size={13} /> : <CheckCircle size={13} />}
                  <span>{previewPost.status === 'published' ? 'Archive' : 'Publish'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handleDeletePost(previewPost.id, previewPost.title)}
                  aria-label={`Delete ${previewPost.title}`}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium border border-rose/30 bg-rose/10 hover:bg-rose/20 text-rose inline-flex items-center gap-1.5 transition-colors"
                >
                  <Trash2 size={13} />
                  <span>Delete</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Schedule / Edit Release Modal */}
      {createModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleSaveRelease} className="w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">
                {editingReleaseId ? 'Edit Scheduled Release' : 'Schedule New Release'}
              </h3>
              <button type="button" onClick={() => setCreateModalOpen(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Release Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Monsoon Reverie Chapter 2"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Content Kind</label>
                <input
                  type="text"
                  required
                  value={kind}
                  onChange={(e) => setKind(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Category</label>
                <input
                  type="text"
                  required
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Release Date &amp; Time (Local)</label>
                <input
                  type="datetime-local"
                  required
                  value={releaseAt}
                  onChange={(e) => setReleaseAt(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Status</label>
                <AdminSelect
                  ariaLabel="Release status"
                  value={releaseStatus}
                  onChange={(val) => setReleaseStatus(val as any)}
                  options={[
                    { value: 'scheduled', label: 'Scheduled (Coming Soon)' },
                    { value: 'published', label: 'Published' },
                    { value: 'draft', label: 'Draft' },
                    { value: 'archived', label: 'Archived' },
                  ]}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Required Membership Tier</label>
              <AdminSelect
                ariaLabel="Required membership tier"
                value={requiredPlan}
                onChange={(val) => setRequiredPlan(val as any)}
                options={[
                  { value: 'Free', label: 'Free' },
                  { value: 'Premium', label: 'Premium' },
                  { value: 'Premium Plus', label: 'Premium Plus' },
                ]}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Description</label>
              <textarea
                rows={2}
                value={releaseDescription}
                onChange={(e) => setReleaseDescription(e.target.value)}
                placeholder="Teaser description for Coming Soon…"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                Cover Image (.jpg, .png, .webp) {editingReleaseId && <span className="text-lavender/60">(optional)</span>}
              </label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setReleaseImageFile(e.target.files?.[0] ?? null)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-lavender file:mr-3 file:rounded-lg file:border-0 file:bg-purple-500/20 file:px-3 file:py-1 file:text-xs file:text-purple-200"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setCreateModalOpen(false)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-xs font-medium text-ivory"
              >
                {submitting ? 'Saving…' : editingReleaseId ? 'Save Changes' : 'Schedule Drop'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* AI Generate Release Modal */}
      {aiReleaseModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="AI Generate Release"
        >
          <form
            onSubmit={handleGenerateAiRelease}
            className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/10 p-6 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-xl text-ivory flex items-center gap-2">
                <Sparkles size={18} className="text-champagne" />
                <span>AI Generate Release (PixVerse)</span>
              </h3>
              <button
                type="button"
                onClick={() => setAiReleaseModalOpen(false)}
                className="text-lavender hover:text-ivory"
              >
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="block text-xs text-lavender mb-1">Release Title</label>
              <input
                type="text"
                required
                value={aiRelTitle}
                onChange={(e) => setAiRelTitle(e.target.value)}
                placeholder="e.g. Midnight Velvet Terrace"
                className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-sm text-ivory"
              />
            </div>

            <div>
              <label className="block text-xs text-lavender mb-1">PixVerse Image Prompt</label>
              <textarea
                rows={3}
                required
                value={aiRelPrompt}
                onChange={(e) => setAiRelPrompt(e.target.value)}
                placeholder="Describe outfit, location, lighting, and mood..."
                className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-sm text-ivory"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-lavender mb-1">Kind</label>
                <input
                  type="text"
                  value={aiRelKind}
                  onChange={(e) => setAiRelKind(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Category</label>
                <input
                  type="text"
                  value={aiRelCategory}
                  onChange={(e) => setAiRelCategory(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Required Plan</label>
                <AdminSelect
                  ariaLabel="AI release required plan"
                  value={aiRelPlan}
                  onChange={(val) => setAiRelPlan(val as any)}
                  options={[
                    { value: 'Free', label: 'Free' },
                    { value: 'Premium', label: 'Premium' },
                    { value: 'Premium Plus', label: 'Premium Plus' },
                  ]}
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Aspect Ratio</label>
                <AdminSelect
                  ariaLabel="AI release aspect ratio"
                  value={aiRelAspectRatio}
                  onChange={(val) => setAiRelAspectRatio(val)}
                  options={[
                    { value: '3:4', label: '3:4 (Portrait)' },
                    { value: '1:1', label: '1:1 (Square)' },
                    { value: '4:5', label: '4:5 (Feed)' },
                    { value: '16:9', label: '16:9 (Wide)' },
                  ]}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-lavender mb-1">Status</label>
                <AdminSelect
                  ariaLabel="AI release status"
                  value={aiRelStatus}
                  onChange={(val) => setAiRelStatus(val as any)}
                  options={[
                    { value: 'scheduled', label: 'Scheduled' },
                    { value: 'published', label: 'Published' },
                    { value: 'draft', label: 'Draft' },
                  ]}
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Release Date</label>
                <input
                  type="datetime-local"
                  value={releaseAt}
                  onChange={(e) => setReleaseAt(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setAiReleaseModalOpen(false)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={generatingRelease}
                className="px-4 py-2 rounded-xl bg-champagne text-midnight text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                {generatingRelease ? 'Generating…' : 'Generate Cover & Create'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
