'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  Archive,
  ArrowDown,
  ArrowUp,
  CheckCircle,
  Edit3,
  Eye,
  Film,
  FolderOpen,
  Image as ImageIcon,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Star,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface MediaItem {
  id: string;
  title: string;
  collection: string;
  kind: 'photo' | 'video';
  category: string;
  description: string;
  duration?: string | null;
  required_plan: 'Free' | 'Premium' | 'Premium Plus';
  credit_price?: number;
  status: 'draft' | 'published' | 'archived';
  synthetic?: boolean;
  preview_url?: string;
  created_at: string;
}

interface CollectionItem {
  id: string;
  slug: string;
  title: string;
  description: string;
  cover_media_id?: string | null;
  cover_image_url?: string | null;
  featured: boolean;
  featured_order: number;
  sort_order: number;
  status: 'draft' | 'scheduled' | 'published' | 'archived';
  publish_at?: string | null;
  media_ids: string[];
  photo_count: number;
  video_count: number;
  total_count: number;
  created_at: string;
}

export default function AdminMomentsPage() {
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [kindFilter, setKindFilter] = useState<'all' | 'photo' | 'video'>('all');
  const [statusFilter, setStatusFilter] = useState<'all' | 'published' | 'draft' | 'archived'>('all');
  const [search, setSearch] = useState('');

  // Create / Edit modal state
  const [modalMode, setModalMode] = useState<'create' | 'edit' | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [collection, setCollection] = useState("Shanaya's Looks");
  const [kind, setKind] = useState<'photo' | 'video'>('photo');
  const [category, setCategory] = useState('lifestyle');
  const [requiredPlan, setRequiredPlan] = useState<'Free' | 'Premium' | 'Premium Plus'>('Free');
  const [creditPrice, setCreditPrice] = useState(0);
  const [description, setDescription] = useState('');
  const [duration, setDuration] = useState('');
  const [status, setStatus] = useState<'published' | 'draft' | 'archived'>('published');
  const [mediaFile, setMediaFile] = useState<File | null>(null);
  const [previewFile, setPreviewFile] = useState<File | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [aiModalOpen, setAiModalOpen] = useState(false);
  const [aiPrompt, setAiPrompt] = useState('');
  const [aiAspectRatio, setAiAspectRatio] = useState('3:4');
  const [generatingAi, setGeneratingAi] = useState(false);
  const [dailyStatus, setDailyStatus] = useState<{
    enabled: boolean;
    schedule_time_ist: string;
    interval_days: number;
    last_run_ist?: string | null;
    upcoming_releases: Array<{
      id: string;
      title: string;
      category: string;
      required_plan: string;
      release_ist: string;
    }>;
  } | null>(null);
  const [generatingDaily, setGeneratingDaily] = useState(false);
  const [savingDailyCfg, setSavingDailyCfg] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Collection modal state
  const [colModalOpen, setColModalOpen] = useState(false);
  const [editingColId, setEditingColId] = useState<string | null>(null);
  const [colTitle, setColTitle] = useState('');
  const [colSlug, setColSlug] = useState('');
  const [colDescription, setColDescription] = useState('');
  const [colFeatured, setColFeatured] = useState(false);
  const [colFeaturedOrder, setColFeaturedOrder] = useState(0);
  const [colSortOrder, setColSortOrder] = useState(0);
  const [colStatus, setColStatus] = useState<'published' | 'scheduled' | 'draft' | 'archived'>('published');
  const [colPublishAt, setColPublishAt] = useState('');
  const [colCoverMediaId, setColCoverMediaId] = useState('');
  const [colCoverFile, setColCoverFile] = useState<File | null>(null);
  const [colMediaIds, setColMediaIds] = useState<string[]>([]);
  const [previewCol, setPreviewCol] = useState<CollectionItem | null>(null);

  const fetchMedia = () => {
    setLoading(true);
    Promise.all([
      adminFetch<MediaItem[]>('/media'),
      adminFetch<CollectionItem[]>('/moments/collections').catch(() => []),
      adminFetch<any>('/moments/daily-status').catch(() => null),
    ])
      .then(([mediaRes, colRes, dailyRes]) => {
        setMedia(mediaRes);
        setCollections(colRes);
        if (dailyRes) setDailyStatus(dailyRes);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch media assets.');
        setLoading(false);
      });
  };

  const handleToggleDailyMoments = async () => {
    if (!dailyStatus) return;
    setSavingDailyCfg(true);
    setError(null);
    try {
      const updated = await adminFetch<any>('/moments/daily-config', {
        method: 'PUT',
        body: JSON.stringify({ enabled: !dailyStatus.enabled }),
      });
      setDailyStatus(updated);
      setSuccess(`Daily Moments 9:00 AM IST schedule ${updated.enabled ? 'enabled' : 'paused'}.`);
    } catch (err: any) {
      setError(err.message || 'Failed to update Moments schedule.');
    } finally {
      setSavingDailyCfg(false);
    }
  };

  const handleGenerateDailyMomentNow = async () => {
    setGeneratingDaily(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/moments/generate-now', {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setSuccess(`Published Moment "${res.title}" (${res.provider_used}) and refreshed Coming Soon queue.`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to generate daily Moment.');
    } finally {
      setGeneratingDaily(false);
    }
  };

  const openCreateCollection = () => {
    setEditingColId(null);
    setColTitle('');
    setColSlug('');
    setColDescription('');
    setColFeatured(false);
    setColFeaturedOrder(0);
    setColSortOrder(collections.length);
    setColStatus('published');
    setColPublishAt(new Date(Date.now() + 3600000).toISOString().slice(0, 16));
    setColCoverMediaId('');
    setColCoverFile(null);
    setColMediaIds([]);
    setColModalOpen(true);
  };

  const openEditCollection = (c: CollectionItem) => {
    setEditingColId(c.id);
    setColTitle(c.title);
    setColSlug(c.slug);
    setColDescription(c.description || '');
    setColFeatured(c.featured);
    setColFeaturedOrder(c.featured_order);
    setColSortOrder(c.sort_order);
    setColStatus(c.status);
    setColPublishAt(c.publish_at ? new Date(c.publish_at).toISOString().slice(0, 16) : new Date(Date.now() + 3600000).toISOString().slice(0, 16));
    setColCoverMediaId(c.cover_media_id || '');
    setColCoverFile(null);
    setColMediaIds(c.media_ids || []);
    setColModalOpen(true);
  };

  const toggleColMedia = (id: string) => {
    setColMediaIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const moveColMedia = (id: string, dir: -1 | 1) => {
    setColMediaIds((prev) => {
      const idx = prev.indexOf(id);
      if (idx < 0) return prev;
      const nextIdx = idx + dir;
      if (nextIdx < 0 || nextIdx >= prev.length) return prev;
      const copy = [...prev];
      [copy[idx], copy[nextIdx]] = [copy[nextIdx], copy[idx]];
      return copy;
    });
  };

  const handleSaveCollection = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const form = new FormData();
      form.append('title', colTitle);
      form.append('slug', colSlug);
      form.append('description', colDescription);
      form.append('featured', String(colFeatured));
      form.append('featured_order', String(colFeaturedOrder));
      form.append('sort_order', String(colSortOrder));
      form.append('status', colStatus);
      form.append('cover_media_id', colCoverMediaId);
      form.append('media_ids', JSON.stringify(colMediaIds));
      if (colStatus === 'scheduled' && colPublishAt) {
        form.append('publish_at', new Date(colPublishAt).toISOString());
      } else if (editingColId && colStatus !== 'scheduled') {
        form.append('publish_at', '');
      }
      if (colCoverFile) form.append('cover_file', colCoverFile);

      if (editingColId) {
        await adminFetch(`/moments/collections/${editingColId}`, { method: 'PATCH', body: form });
        setSuccess(`Collection '${colTitle}' updated.`);
      } else {
        await adminFetch('/moments/collections', { method: 'POST', body: form });
        setSuccess(`Collection '${colTitle}' created.`);
      }
      setColModalOpen(false);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to save collection.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteCollection = async (c: CollectionItem) => {
    if (!window.confirm(`Delete collection '${c.title}'? Media items will remain intact.`)) return;
    try {
      await adminFetch(`/moments/collections/${c.id}`, { method: 'DELETE' });
      setSuccess(`Deleted collection '${c.title}'.`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to delete collection.');
    }
  };

  useEffect(() => {
    fetchMedia();
  }, []);

  useEffect(() => {
    if (!modalMode) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setModalMode(null);
    };
    window.addEventListener('keydown', onEsc);
    const handleGenerateAiMoment = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingAi(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/media/generate', {
        method: 'POST',
        body: JSON.stringify({
          title,
          prompt: aiPrompt,
          collection,
          category,
          required_plan: requiredPlan,
          credit_price: Number(creditPrice || 0),
          description,
          status,
          aspect_ratio: aiAspectRatio,
        }),
      });
      setAiModalOpen(false);
      setAiPrompt('');
      setSuccess(`Generated Moment "${res.title}" with PixVerse (${res.model_used}).`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to generate Moment with PixVerse.');
    } finally {
      setGeneratingAi(false);
    }
  };

  return () => window.removeEventListener('keydown', onEsc);
  }, [modalMode]);

  const openCreateModal = () => {
    setModalMode('create');
    setEditingId(null);
    setTitle('');
    setCollection("Shanaya's Looks");
    setKind('photo');
    setCategory('lifestyle');
    setRequiredPlan('Free');
    setCreditPrice(0);
    setDescription('');
    setDuration('');
    setStatus('published');
    setMediaFile(null);
    setPreviewFile(null);
  };

  const openEditModal = (item: MediaItem) => {
    setModalMode('edit');
    setEditingId(item.id);
    setTitle(item.title);
    setCollection(item.collection);
    setKind(item.kind || 'photo');
    setCategory(item.category);
    setRequiredPlan(item.required_plan);
    setCreditPrice(item.credit_price ?? 0);
    setDescription(item.description || '');
    setDuration(item.duration || '');
    setStatus(item.status);
    setMediaFile(null);
    setPreviewFile(null);
  };

  const handleSaveMedia = async (e: React.FormEvent) => {
    e.preventDefault();
    if (modalMode === 'create' && !mediaFile) {
      setError('Please select a photo or video file to upload.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      const form = new FormData();
      form.append('title', title);
      form.append('collection', collection);
      form.append('kind', kind);
      form.append('category', category);
      form.append('required_plan', requiredPlan);
      form.append('credit_price', String(Math.max(0, creditPrice)));
      form.append('description', description);
      form.append('duration', kind === 'video' ? duration : '');
      form.append('status', status);
      if (mediaFile) form.append('file', mediaFile);
      if (previewFile) form.append('preview_file', previewFile);

      if (modalMode === 'create') {
        await adminFetch('/media/upload', { method: 'POST', body: form });
        setSuccess(`Moment '${title}' uploaded and ${status}.`);
      } else if (modalMode === 'edit' && editingId) {
        await adminFetch(`/media/${editingId}`, { method: 'PATCH', body: form });
        setSuccess(`Moment '${title}' updated.`);
      }

      setModalMode(null);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to save media asset.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusToggle = async (mediaId: string, currentStatus: string) => {
    const action = currentStatus === 'published' ? 'archive' : 'publish';
    try {
      await adminFetch(`/media/${mediaId}/${action}`, { method: 'POST' });
      setSuccess(`Moment ${action}d.`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || `Failed to ${action} Moment.`);
    }
  };

  const handleDelete = async (item: MediaItem) => {
    if (!window.confirm(`Delete "${item.title}" permanently? This cannot be undone.`)) return;
    try {
      await adminFetch(`/media/${item.id}`, { method: 'DELETE' });
      setSuccess(`Deleted Moment "${item.title}".`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to delete Moment.');
    }
  };

  const filtered = useMemo(
    () =>
      media.filter(
        (m) =>
          (kindFilter === 'all' || m.kind === kindFilter) &&
          (statusFilter === 'all' || m.status === statusFilter) &&
          `${m.title} ${m.collection} ${m.category} ${m.required_plan}`.toLowerCase().includes(search.toLowerCase())
      ),
    [kindFilter, media, search, statusFilter]
  );

  const handleGenerateAiMoment = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingAi(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/media/generate', {
        method: 'POST',
        body: JSON.stringify({
          title,
          prompt: aiPrompt,
          collection,
          category,
          required_plan: requiredPlan,
          credit_price: Number(creditPrice || 0),
          description,
          status,
          aspect_ratio: aiAspectRatio,
        }),
      });
      setAiModalOpen(false);
      setAiPrompt('');
      setSuccess(`Generated Moment "${res.title}" with PixVerse (${res.model_used}).`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to generate Moment with PixVerse.');
    } finally {
      setGeneratingAi(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Moments & Exclusive Content"
        subtitle="Upload, edit, publish, or archive exclusive photos and videos across Home and Moments"
        action={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={openCreateCollection}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl border border-white/15 bg-white/5 hover:bg-white/10 text-ivory text-xs font-medium transition-colors"
            >
              <FolderOpen size={15} />
              <span>New Collection</span>
            </button>
            <button
              onClick={() => {
                openCreateModal();
                setModalMode(null);
                setAiModalOpen(true);
              }}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-champagne hover:brightness-110 text-midnight text-xs font-semibold transition-colors"
            >
              <Sparkles size={15} />
              <span>Generate with PixVerse</span>
            </button>
            <button
              onClick={openCreateModal}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-ivory text-xs font-medium transition-colors"
            >
              <Plus size={16} />
              <span>Upload Moment</span>
            </button>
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
        <section className="rounded-2xl bg-[#1d1527] border border-white/10 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-lg text-ivory">
                Daily Moments Schedule ({dailyStatus.schedule_time_ist} IST · Every {dailyStatus.interval_days}d)
              </h2>
              <p className="text-xs text-lavender">
                Auto-generates unique PixVerse Moment drops &amp; keeps 3 upcoming Coming Soon slots ready.
                {dailyStatus.last_run_ist ? ` Last drop: ${dailyStatus.last_run_ist}` : ''}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleToggleDailyMoments}
                disabled={savingDailyCfg}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                  dailyStatus.enabled
                    ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                    : 'bg-white/5 text-lavender border-white/10'
                }`}
              >
                {dailyStatus.enabled ? 'Schedule Active' : 'Schedule Paused'}
              </button>
              <button
                type="button"
                onClick={handleGenerateDailyMomentNow}
                disabled={generatingDaily}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-champagne hover:brightness-110 text-midnight text-xs font-semibold transition-colors disabled:opacity-50"
              >
                <Sparkles size={13} />
                <span>{generatingDaily ? 'Generating…' : 'Generate Next Moment Now'}</span>
              </button>
            </div>
          </div>
          {dailyStatus.upcoming_releases.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {dailyStatus.upcoming_releases.map((rel) => (
                <div key={rel.id} className="rounded-xl bg-[#130f1a] border border-white/10 p-3">
                  <p className="text-xs font-semibold text-ivory truncate">{rel.title}</p>
                  <p className="text-[11px] text-lavender mt-0.5">
                    {rel.release_ist} · {rel.required_plan}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Editorial Collections & Featured Shelves */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-serif text-xl text-ivory">Collections &amp; Editorial Shelves ({collections.length})</h2>
            <p className="text-xs text-lavender">Control featured hero shelves, collection covers, item ordering, and scheduled drops.</p>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {collections.map((c) => (
            <div key={c.id} className="rounded-2xl bg-[#1d1527] border border-white/10 p-4 flex flex-col justify-between gap-3">
              <div className="flex items-start gap-3">
                {c.cover_image_url ? (
                  <img src={c.cover_image_url} alt={c.title} className="h-14 w-12 rounded-xl object-cover border border-white/10 shrink-0" />
                ) : (
                  <div className="grid h-14 w-12 place-items-center rounded-xl bg-[#130f1a] border border-white/10 text-lavender shrink-0">
                    <FolderOpen size={18} />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <h3 className="text-sm font-semibold text-ivory truncate">{c.title}</h3>
                    {c.featured && (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-champagne/20 text-champagne text-[10px] font-mono">
                        <Star size={10} /> Featured
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-lavender line-clamp-1">{c.description || c.slug}</p>
                  <p className="text-[10px] font-mono text-lavender/80 mt-1">
                    {c.photo_count} photos · {c.video_count} videos · {c.status}
                  </p>
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 pt-2 border-t border-white/5">
                <button
                  type="button"
                  onClick={() => setPreviewCol(c)}
                  className="px-2.5 py-1 rounded-lg text-xs border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1"
                >
                  <Eye size={12} />
                  <span>Preview</span>
                </button>
                <button
                  type="button"
                  onClick={() => openEditCollection(c)}
                  className="px-2.5 py-1 rounded-lg text-xs border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1"
                >
                  <Edit3 size={12} />
                  <span>Edit</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteCollection(c)}
                  aria-label={`Delete collection ${c.title}`}
                  className="p-1.5 rounded-lg bg-white/5 hover:bg-rose/20 text-lavender hover:text-rose border border-white/10"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Filter & Search Bar */}
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap gap-2">
          {(['all', 'photo', 'video'] as const).map((k) => (
            <button
              key={k}
              onClick={() => setKindFilter(k)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium capitalize border transition-colors ${
                kindFilter === k
                  ? 'bg-blush/20 text-ivory border-blush/40'
                  : 'bg-[#1d1527] text-lavender border-white/10 hover:text-ivory'
              }`}
            >
              {k === 'all' ? 'All Media' : `${k}s`}
            </button>
          ))}
          <span className="mx-1 border-l border-white/10" />
          {(['all', 'published', 'draft', 'archived'] as const).map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium capitalize border transition-colors ${
                statusFilter === s
                  ? 'bg-champagne/20 text-champagne border-champagne/40'
                  : 'bg-[#1d1527] text-lavender border-white/10 hover:text-ivory'
              }`}
            >
              {s}
            </button>
          ))}
        </div>

        <div className="relative md:w-64">
          <Search size={14} className="absolute left-3 top-2.5 text-lavender" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search Moments…"
            className="w-full rounded-xl bg-[#1d1527] border border-white/10 pl-8 pr-3 py-1.5 text-xs text-ivory focus:outline-none focus:border-blush"
          />
        </div>
      </div>

      {/* Media Catalog Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
              <tr>
                <th className="p-4">Preview & Title</th>
                <th className="p-4">Type</th>
                <th className="p-4">Category</th>
                <th className="p-4">Tier</th>
                <th className="p-4">Status</th>
                <th className="p-4">Created</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                    Loading Moments media catalog…
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    No media assets match your filters.
                  </td>
                </tr>
              ) : (
                filtered.map((m) => {
                  const isPub = m.status === 'published';
                  const handleGenerateAiMoment = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingAi(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/media/generate', {
        method: 'POST',
        body: JSON.stringify({
          title,
          prompt: aiPrompt,
          collection,
          category,
          required_plan: requiredPlan,
          credit_price: Number(creditPrice || 0),
          description,
          status,
          aspect_ratio: aiAspectRatio,
        }),
      });
      setAiModalOpen(false);
      setAiPrompt('');
      setSuccess(`Generated Moment "${res.title}" with PixVerse (${res.model_used}).`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to generate Moment with PixVerse.');
    } finally {
      setGeneratingAi(false);
    }
  };

  return (
                    <tr key={m.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="h-12 w-10 shrink-0 overflow-hidden rounded-lg border border-white/10 bg-[#130f1a]">
                            {m.preview_url ? (
                              <img
                                src={m.preview_url}
                                alt={m.title}
                                className="h-full w-full object-cover object-top"
                              />
                            ) : (
                              <div className="flex h-full w-full items-center justify-center text-lavender">
                                <ImageIcon size={14} />
                              </div>
                            )}
                          </div>
                          <div>
                            <div className="font-semibold text-ivory">{m.title}</div>
                            <div className="text-[11px] text-lavender/70 font-mono">{m.collection}</div>
                          </div>
                        </div>
                      </td>
                      <td className="p-4">
                        <span className="inline-flex items-center gap-1 rounded-lg bg-white/5 px-2 py-1 font-mono text-[11px] text-lavender capitalize">
                          {m.kind === 'video' ? <Film size={12} className="text-blush" /> : <ImageIcon size={12} className="text-champagne" />}
                          {m.kind}
                          {m.duration ? ` · ${m.duration}` : ''}
                        </span>
                      </td>
                      <td className="p-4 text-lavender font-mono">{m.category}</td>
                      <td className="p-4">
                        <span className="font-mono text-champagne">{m.required_plan}</span>
                      </td>
                      <td className="p-4">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                            isPub
                              ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                              : m.status === 'draft'
                              ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                              : 'bg-white/10 text-lavender border border-white/10'
                          }`}
                        >
                          {m.status}
                        </span>
                      </td>
                      <td className="p-4 text-lavender/70 font-mono">
                        {new Date(m.created_at).toLocaleDateString('en-IN', {
                          day: 'numeric',
                          month: 'short',
                          year: 'numeric',
                        })}
                      </td>
                      <td className="p-4 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            onClick={() => openEditModal(m)}
                            className="px-2.5 py-1 rounded-lg text-xs font-medium border border-white/10 bg-white/5 hover:bg-white/10 text-ivory inline-flex items-center gap-1 transition-colors"
                          >
                            <Edit3 size={12} />
                            <span>Edit</span>
                          </button>
                          <button
                            onClick={() => handleStatusToggle(m.id, m.status)}
                            className={`px-2.5 py-1 rounded-lg text-xs font-medium border inline-flex items-center gap-1 transition-colors ${
                              isPub
                                ? 'bg-rose/10 hover:bg-rose/20 text-rose border-rose/30'
                                : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                            }`}
                          >
                            {isPub ? <Archive size={12} /> : <CheckCircle size={12} />}
                            <span>{isPub ? 'Archive' : 'Publish'}</span>
                          </button>
                          <button
                            onClick={() => handleDelete(m)}
                            title="Delete Moment"
                            className="p-1.5 rounded-lg border border-rose/20 bg-rose/10 hover:bg-rose/20 text-rose transition-colors"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create / Edit Modal */}
      {modalMode && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm overflow-y-auto">
          <form
            onSubmit={handleSaveMedia}
            className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4 my-8"
          >
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">
                {modalMode === 'create' ? 'Upload Exclusive Moment' : 'Edit Moment'}
              </h3>
              <button
                type="button"
                onClick={() => setModalMode(null)}
                className="text-lavender hover:text-ivory"
              >
                <X size={18} />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Content Type</label>
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value as 'photo' | 'video')}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                >
                  <option value="photo">Photo</option>
                  <option value="video">Video</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Status</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value as 'published' | 'draft' | 'archived')}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft</option>
                  <option value="archived">Archived</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Golden Hour Reflections"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Collection</label>
                <input
                  type="text"
                  required
                  value={collection}
                  onChange={(e) => setCollection(e.target.value)}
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
                <label className="block text-xs font-medium text-lavender mb-1">Required Membership Tier</label>
                <select
                  value={requiredPlan}
                  onChange={(e) => setRequiredPlan(e.target.value as 'Free' | 'Premium' | 'Premium Plus')}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                >
                  <option value="Free">Free</option>
                  <option value="Premium">Premium</option>
                  <option value="Premium Plus">Premium Plus</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Credit Unlock Price (0 = plan only)</label>
                <input
                  type="number"
                  min={0}
                  value={creditPrice}
                  onChange={(e) => setCreditPrice(Math.max(0, Number(e.target.value)))}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            </div>

            {kind === 'video' && (
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Duration (e.g. 02:18)</label>
                <input
                  type="text"
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                  placeholder="02:18"
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Description</label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe this Moment…"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                {kind === 'video' ? 'Video File (.mp4, .webm, .mov)' : 'Photo File (.jpg, .png, .webp)'}
                {modalMode === 'edit' && <span className="text-lavender/60"> (leave blank to keep existing)</span>}
              </label>
              <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-white/20 bg-[#130f1a] px-4 py-2.5 text-xs text-lavender hover:border-blush/50">
                <Upload size={14} className="text-blush" />
                <span className="truncate">{mediaFile ? mediaFile.name : 'Choose media file…'}</span>
                <input
                  type="file"
                  accept={kind === 'video' ? '.mp4,.webm,.mov' : '.jpg,.jpeg,.png,.webp'}
                  onChange={(e) => setMediaFile(e.target.files?.[0] || null)}
                  className="hidden"
                />
              </label>
            </div>

            {kind === 'video' && (
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">
                  Video Cover Thumbnail (.jpg, .png, .webp) <span className="text-lavender/60">(optional)</span>
                </label>
                <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-white/20 bg-[#130f1a] px-4 py-2.5 text-xs text-lavender hover:border-blush/50">
                  <ImageIcon size={14} className="text-champagne" />
                  <span className="truncate">{previewFile ? previewFile.name : 'Choose cover image…'}</span>
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp"
                    onChange={(e) => setPreviewFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalMode(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-medium text-ivory"
              >
                {submitting ? 'Saving…' : modalMode === 'create' ? 'Upload Moment' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {aiModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Generate Moment with PixVerse"
        >
          <form
            onSubmit={handleGenerateAiMoment}
            className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/10 p-6 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-xl text-ivory flex items-center gap-2">
                <Sparkles size={18} className="text-champagne" />
                <span>Generate Moment with PixVerse</span>
              </h3>
              <button
                type="button"
                onClick={() => setAiModalOpen(false)}
                className="text-lavender hover:text-ivory"
              >
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="block text-xs text-lavender mb-1">Moment Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Emerald Poolside Silk"
                className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-sm text-ivory"
              />
            </div>

            <div>
              <label className="block text-xs text-lavender mb-1">PixVerse Image Prompt</label>
              <textarea
                rows={3}
                required
                value={aiPrompt}
                onChange={(e) => setAiPrompt(e.target.value)}
                placeholder="Describe Shanaya's outfit, setting, lighting, and expression..."
                className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-sm text-ivory"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-lavender mb-1">Collection</label>
                <input
                  type="text"
                  value={collection}
                  onChange={(e) => setCollection(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Category</label>
                <input
                  type="text"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Required Plan</label>
                <select
                  value={requiredPlan}
                  onChange={(e) => setRequiredPlan(e.target.value as any)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                >
                  <option value="Free">Free</option>
                  <option value="Premium">Premium</option>
                  <option value="Premium Plus">Premium Plus</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Credit Price (0 = Plan Only)</label>
                <input
                  type="number"
                  min={0}
                  value={creditPrice}
                  onChange={(e) => setCreditPrice(Math.max(0, Number(e.target.value) || 0))}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Aspect Ratio</label>
                <select
                  value={aiAspectRatio}
                  onChange={(e) => setAiAspectRatio(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                >
                  <option value="3:4">3:4 (Portrait)</option>
                  <option value="1:1">1:1 (Square)</option>
                  <option value="4:5">4:5 (Feed)</option>
                  <option value="16:9">16:9 (Wide)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Status</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value as any)}
                  className="w-full px-3 py-2 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory"
                >
                  <option value="published">Published</option>
                  <option value="draft">Draft</option>
                </select>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setAiModalOpen(false)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={generatingAi}
                className="px-4 py-2 rounded-xl bg-champagne text-midnight text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                {generatingAi ? 'Generating…' : 'Generate & Save Moment'}
              </button>
            </div>
          </form>
        </div>
      )}
      {/* Create / Edit Collection Modal */}
      {colModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <form onSubmit={handleSaveCollection} className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">
                {editingColId ? 'Edit Collection' : 'Create Moment Collection'}
              </h3>
              <button type="button" onClick={() => setColModalOpen(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-lavender mb-1">Collection Title</label>
                <input
                  type="text"
                  required
                  value={colTitle}
                  onChange={(e) => setColTitle(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">URL Slug (optional)</label>
                <input
                  type="text"
                  value={colSlug}
                  onChange={(e) => setColSlug(e.target.value)}
                  placeholder="auto-generated-from-title"
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs text-lavender mb-1">Description</label>
              <textarea
                rows={2}
                value={colDescription}
                onChange={(e) => setColDescription(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
              />
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 items-end">
              <label className="flex items-center gap-2 text-xs text-ivory py-2">
                <input
                  type="checkbox"
                  checked={colFeatured}
                  onChange={(e) => setColFeatured(e.target.checked)}
                />
                <span>Featured Shelf</span>
              </label>
              <div>
                <label className="block text-xs text-lavender mb-1">Featured Order</label>
                <input
                  type="number"
                  value={colFeaturedOrder}
                  onChange={(e) => setColFeaturedOrder(Number(e.target.value) || 0)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Shelf Order</label>
                <input
                  type="number"
                  value={colSortOrder}
                  onChange={(e) => setColSortOrder(Number(e.target.value) || 0)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Status</label>
                <select
                  value={colStatus}
                  onChange={(e) => setColStatus(e.target.value as any)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                >
                  <option value="published">Published</option>
                  <option value="scheduled">Scheduled</option>
                  <option value="draft">Draft</option>
                  <option value="archived">Archived</option>
                </select>
              </div>
            </div>

            {colStatus === 'scheduled' && (
              <div>
                <label className="block text-xs text-lavender mb-1">Scheduled Publish Time (Local)</label>
                <input
                  type="datetime-local"
                  required
                  value={colPublishAt}
                  onChange={(e) => setColPublishAt(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-lavender mb-1">Cover from Existing Media</label>
                <select
                  value={colCoverMediaId}
                  onChange={(e) => setColCoverMediaId(e.target.value)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                >
                  <option value="">Auto (first published item)</option>
                  {media.map((m) => (
                    <option key={m.id} value={m.id}>{m.title} ({m.kind})</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-lavender mb-1">Or Upload Custom Cover Image</label>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => setColCoverFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-lavender"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="block text-xs text-lavender">Assign &amp; Order Media Items ({colMediaIds.length} selected)</label>
              {colMediaIds.length > 0 && (
                <div className="space-y-1.5 rounded-xl bg-[#130f1a] border border-white/10 p-2.5 max-h-40 overflow-y-auto">
                  {colMediaIds.map((mid, idx) => {
                    const item = media.find((m) => m.id === mid);
                    return (
                      <div key={mid} className="flex items-center justify-between gap-2 text-xs text-ivory">
                        <span className="truncate">{idx + 1}. {item?.title || mid}</span>
                        <div className="flex items-center gap-1 shrink-0">
                          <button type="button" onClick={() => moveColMedia(mid, -1)} className="p-1 rounded bg-white/5 hover:bg-white/10"><ArrowUp size={12} /></button>
                          <button type="button" onClick={() => moveColMedia(mid, 1)} className="p-1 rounded bg-white/5 hover:bg-white/10"><ArrowDown size={12} /></button>
                          <button type="button" onClick={() => toggleColMedia(mid)} className="p-1 rounded bg-rose/10 text-rose"><X size={12} /></button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 max-h-36 overflow-y-auto rounded-xl bg-[#130f1a] border border-white/10 p-2.5">
                {media.map((m) => (
                  <label key={m.id} className="flex items-center gap-2 text-xs text-lavender hover:text-ivory cursor-pointer">
                    <input
                      type="checkbox"
                      checked={colMediaIds.includes(m.id)}
                      onChange={() => toggleColMedia(m.id)}
                    />
                    <span className="truncate">{m.title} ({m.kind}, {m.status})</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setColModalOpen(false)} className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender">Cancel</button>
              <button type="submit" disabled={submitting} className="px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-semibold text-midnight">
                {submitting ? 'Saving…' : editingColId ? 'Save Collection' : 'Create Collection'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Collection Preview Modal */}
      {previewCol && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm" role="dialog" aria-modal="true">
          <div className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-white/10">
              <div>
                <h3 className="font-serif text-base font-semibold text-ivory">{previewCol.title}</h3>
                <p className="text-[11px] font-mono text-lavender">{previewCol.status} · {previewCol.photo_count} photos · {previewCol.video_count} videos</p>
              </div>
              <button type="button" onClick={() => setPreviewCol(null)} className="text-lavender hover:text-ivory"><X size={18} /></button>
            </div>
            {previewCol.cover_image_url && (
              <img src={previewCol.cover_image_url} alt={previewCol.title} className="w-full h-52 object-cover" />
            )}
            <div className="p-4 space-y-2 text-xs text-ivory/90">
              <p>{previewCol.description || 'No description.'}</p>
              <p className="text-[11px] text-lavender">Assigned items: {previewCol.media_ids.length}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
