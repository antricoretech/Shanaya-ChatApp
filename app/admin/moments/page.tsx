'use client';

import React, { useEffect, useState } from 'react';
import { Image as ImageIcon, Plus, CheckCircle, Archive, X, RefreshCw } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface MediaItem {
  id: string;
  title: string;
  collection: string;
  category: string;
  required_plan: string;
  status: string;
  created_at: string;
}

export default function AdminMomentsPage() {
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [collection, setCollection] = useState('Noir Collection');
  const [category, setCategory] = useState('lifestyle');
  const [requiredPlan, setRequiredPlan] = useState<'Free' | 'Premium' | 'Premium Plus'>('Free');
  const [description, setDescription] = useState('Synthetic local companion media asset');
  const [colorStart, setColorStart] = useState('#744d63');
  const [colorEnd, setColorEnd] = useState('#dd9f9c');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchMedia = () => {
    setLoading(true);
    adminFetch<MediaItem[]>('/media')
      .then((res) => {
        setMedia(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch media assets.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchMedia();
  }, []);

  useEffect(() => {
    if (!createModalOpen) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setCreateModalOpen(false);
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [createModalOpen]);

  const handleCreateMedia = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      await adminFetch('/media', {
        method: 'POST',
        body: JSON.stringify({
          title,
          collection,
          category,
          required_plan: requiredPlan,
          description,
          color_start: colorStart,
          color_end: colorEnd,
        }),
      });
      setSuccess(`Media asset '${title}' created and published successfully.`);
      setCreateModalOpen(false);
      setTitle('');
      fetchMedia();
    } catch (err: any) {
      setError(err.message || 'Failed to create media asset.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusToggle = async (mediaId: string, currentStatus: string) => {
    const action = currentStatus === 'published' ? 'archive' : 'publish';
    try {
      await adminFetch(`/media/${mediaId}/${action}`, { method: 'POST' });
      setSuccess(`Media status updated to ${action}d.`);
      fetchMedia();
    } catch (err: any) {
      setError(err.message || `Failed to ${action} media.`);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Moments Media Catalog"
        subtitle="Manage companion photo stories, color palettes, and tier unlock requirements"
        action={
          <button
            onClick={() => setCreateModalOpen(true)}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-ivory text-xs font-medium transition-colors"
          >
            <Plus size={16} />
            <span>Add Media Asset</span>
          </button>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Media Catalog Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
              <tr>
                <th className="p-4">Title & Collection</th>
                <th className="p-4">Category</th>
                <th className="p-4">Required Plan</th>
                <th className="p-4">Status</th>
                <th className="p-4">Created Date</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
                    <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                    Loading Moments media catalog…
                  </td>
                </tr>
              ) : media.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
                    No media assets found in catalog.
                  </td>
                </tr>
              ) : (
                media.map((m) => {
                  const isPub = m.status === 'published';
                  return (
                    <tr key={m.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="font-semibold text-ivory">{m.title}</div>
                        <div className="text-[11px] text-lavender/70 font-mono">{m.collection}</div>
                      </td>
                      <td className="p-4 text-lavender font-mono">{m.category}</td>
                      <td className="p-4">
                        <span className="font-mono text-champagne">{m.required_plan}</span>
                      </td>
                      <td className="p-4">
                        <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                          isPub
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                            : 'bg-white/10 text-lavender border border-white/10'
                        }`}>
                          {m.status}
                        </span>
                      </td>
                      <td className="p-4 text-lavender/70 font-mono">
                        {new Date(m.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
                      </td>
                      <td className="p-4 text-right">
                        <button
                          onClick={() => handleStatusToggle(m.id, m.status)}
                          className={`px-3 py-1 rounded-lg text-xs font-medium border inline-flex items-center gap-1.5 transition-colors ${
                            isPub
                              ? 'bg-rose/10 hover:bg-rose/20 text-rose border-rose/30'
                              : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                          }`}
                        >
                          {isPub ? <Archive size={12} /> : <CheckCircle size={12} />}
                          <span>{isPub ? 'Archive' : 'Publish'}</span>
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

      {/* Create Modal */}
      {createModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleCreateMedia} className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Add Moments Media</h3>
              <button type="button" onClick={() => setCreateModalOpen(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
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

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Required Membership Tier</label>
              <select
                value={requiredPlan}
                onChange={(e: any) => setRequiredPlan(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              >
                <option value="Free">Free</option>
                <option value="Premium">Premium</option>
                <option value="Premium Plus">Premium Plus</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Gradient Start (#HEX)</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={colorStart}
                    onChange={(e) => setColorStart(e.target.value)}
                    className="h-8 w-12 rounded border border-white/10 bg-transparent cursor-pointer"
                  />
                  <input
                    type="text"
                    value={colorStart}
                    onChange={(e) => setColorStart(e.target.value)}
                    className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-1.5 text-xs text-ivory font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-lavender mb-1">Gradient End (#HEX)</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={colorEnd}
                    onChange={(e) => setColorEnd(e.target.value)}
                    className="h-8 w-12 rounded border border-white/10 bg-transparent cursor-pointer"
                  />
                  <input
                    type="text"
                    value={colorEnd}
                    onChange={(e) => setColorEnd(e.target.value)}
                    className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-1.5 text-xs text-ivory font-mono"
                  />
                </div>
              </div>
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
                className="px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-medium text-ivory"
              >
                {submitting ? 'Creating SVG…' : 'Add to Catalog'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
