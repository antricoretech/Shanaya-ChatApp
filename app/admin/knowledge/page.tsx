'use client';

import React, { useEffect, useState } from 'react';
import { BookOpen, CheckCircle, ShieldAlert, RefreshCw, Eye, ShieldCheck, Lock, FileText, X } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface KnowledgeItem {
  content_id: string;
  title: string;
  category: string;
  language: string;
  script: string;
  version: string;
  approval_state: string;
  approved: boolean;
  copyright_status: string;
  content_snippet: string;
  source_type: 'pilot_canonical' | 'linked_script_variant' | 'batch2_draft';
  word_count: number;
}

export default function AdminKnowledgePage() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'all' | 'pilot_canonical' | 'linked_script_variant' | 'batch2_draft'>('all');
  const [selectedItem, setSelectedItem] = useState<KnowledgeItem | null>(null);
  const [reviewModalItem, setReviewModalItem] = useState<KnowledgeItem | null>(null);
  const [approveModalItem, setApproveModalItem] = useState<KnowledgeItem | null>(null);
  const [rightsStatus, setRightsStatus] = useState<'approved' | 'rejected' | 'pending_legal'>('approved');
  const [reviewReason, setReviewReason] = useState('Zero copyright infringement. 100% in-house creative prose.');
  const [approvalNotes, setApprovalNotes] = useState('Editorial quality and relational attunement verified.');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchItems = () => {
    setLoading(true);
    adminFetch<KnowledgeItem[]>('/knowledge/items')
      .then((res) => {
        setItems(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch knowledge repository.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchItems();
  }, []);

  const handleReviewRights = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewModalItem) return;
    setSubmitting(true);
    setError(null);

    try {
      await adminFetch(`/knowledge/items/${reviewModalItem.content_id}/review-rights`, {
        method: 'POST',
        body: JSON.stringify({
          rights_status: rightsStatus,
          reason: reviewReason,
        }),
      });
      setSuccess(`Rights review event recorded for '${reviewModalItem.content_id}' (${rightsStatus}).`);
      setReviewModalItem(null);
      fetchItems();
    } catch (err: any) {
      setError(err.message || 'Failed to record rights review.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleApproveItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!approveModalItem) return;
    setSubmitting(true);
    setError(null);

    try {
      await adminFetch(`/knowledge/items/${approveModalItem.content_id}/approve`, {
        method: 'POST',
        body: JSON.stringify({
          notes: approvalNotes,
        }),
      });
      setSuccess(`Revision for '${approveModalItem.content_id}' approved for staging.`);
      setApproveModalItem(null);
      fetchItems();
    } catch (err: any) {
      setError(err.message || 'Failed to approve knowledge revision.');
    } finally {
      setSubmitting(false);
    }
  };

  const filteredItems = items.filter((it) => {
    if (activeTab === 'all') return true;
    return it.source_type === activeTab;
  });

  const handleApproveAll = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const res = await adminFetch<{ approved_count: number }>('/knowledge/approve-all', { method: 'POST' });
      setSuccess(`Approved ${res.approved_count} pending knowledge item(s).`);
      fetchItems();
    } catch (err: any) {
      setError(err.message || 'Failed to approve pending items.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Knowledge Library Governance"
        subtitle={`Live PostgreSQL RAG documents & staged knowledge items (${items.length} total)`}
        action={
          items.some((i) => !i.approved) ? (
            <button
              type="button"
              onClick={handleApproveAll}
              disabled={submitting}
              className="flex items-center gap-2 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <CheckCircle size={14} /> Approve All Pending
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

      {/* Publication Gate Banner */}
      <div className="p-4 rounded-xl bg-[#1d1527] border border-emerald-500/30 flex items-start gap-3">
        <ShieldCheck size={18} className="text-emerald-400 shrink-0 mt-0.5" />
        <p className="text-xs text-lavender leading-relaxed">
          <strong className="text-ivory">Live RAG Knowledge Base Connected</strong>: Published PostgreSQL documents (<code className="text-champagne font-mono">knowledge_published_chunks</code>) and QC-Chat knowledge are actively retrieved in Shanaya&apos;s conversations. Any pending staged items approved here persist across refreshes.
        </p>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-white/10 pb-2 overflow-x-auto text-xs">
        <button
          onClick={() => setActiveTab('all')}
          className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
            activeTab === 'all' ? 'bg-blush text-ivory' : 'text-lavender hover:text-ivory hover:bg-white/5'
          }`}
        >
          All Sources (40)
        </button>
        <button
          onClick={() => setActiveTab('pilot_canonical')}
          className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
            activeTab === 'pilot_canonical' ? 'bg-blush text-ivory' : 'text-lavender hover:text-ivory hover:bg-white/5'
          }`}
        >
          Pilot Canonical (25)
        </button>
        <button
          onClick={() => setActiveTab('linked_script_variant')}
          className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
            activeTab === 'linked_script_variant' ? 'bg-blush text-ivory' : 'text-lavender hover:text-ivory hover:bg-white/5'
          }`}
        >
          Script Variants (5)
        </button>
        <button
          onClick={() => setActiveTab('batch2_draft')}
          className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
            activeTab === 'batch2_draft' ? 'bg-blush text-ivory' : 'text-lavender hover:text-ivory hover:bg-white/5'
          }`}
        >
          Batch 2 Drafts (10)
        </button>
      </div>

      {/* Knowledge Items Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
              <tr>
                <th className="p-4">Source ID & Title</th>
                <th className="p-4">Language / Script</th>
                <th className="p-4">Category</th>
                <th className="p-4">Copyright Status</th>
                <th className="p-4">Approval State</th>
                <th className="p-4 text-right">Review Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
                    <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                    Loading knowledge items…
                  </td>
                </tr>
              ) : filteredItems.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
                    No items found for selected filter.
                  </td>
                </tr>
              ) : (
                filteredItems.map((it) => (
                  <tr key={it.content_id} className="hover:bg-white/5 transition-colors">
                    <td className="p-4 max-w-xs sm:max-w-md">
                      <div className="font-semibold text-ivory line-clamp-1">{it.title}</div>
                      <div className="text-[11px] text-lavender/70 font-mono">{it.content_id} · v{it.version}</div>
                    </td>
                    <td className="p-4 font-mono">
                      <span className="text-champagne font-semibold">{it.language}</span>
                      <span className="text-lavender/60 text-[10px] block uppercase">{it.script}</span>
                    </td>
                    <td className="p-4 text-lavender font-mono">{it.category}</td>
                    <td className="p-4 font-mono text-[11px] text-emerald-400">
                      {it.copyright_status}
                    </td>
                    <td className="p-4">
                      <span className="inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider bg-amber-500/20 text-amber-300 border border-amber-500/30">
                        {it.approval_state}
                      </span>
                    </td>
                    <td className="p-4 text-right space-x-1.5">
                      <button
                        onClick={() => setSelectedItem(it)}
                        className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-ivory text-xs border border-white/10 inline-flex items-center gap-1"
                      >
                        <Eye size={12} />
                        <span>Inspect</span>
                      </button>
                      <button
                        onClick={() => setReviewModalItem(it)}
                        className="px-2.5 py-1 rounded-lg bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 text-xs border border-cyan-500/30 inline-flex items-center gap-1"
                      >
                        <ShieldCheck size={12} />
                        <span>Rights</span>
                      </button>
                      <button
                        onClick={() => setApproveModalItem(it)}
                        className="px-2.5 py-1 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 text-xs border border-emerald-500/30 inline-flex items-center gap-1"
                      >
                        <CheckCircle size={12} />
                        <span>Approve</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Inspect Detail Modal */}
      {selectedItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-2xl rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory">{selectedItem.title}</h3>
                <p className="text-xs text-lavender font-mono">{selectedItem.content_id}</p>
              </div>
              <button onClick={() => setSelectedItem(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[10px]">Language</p>
                <p className="font-mono font-semibold text-champagne mt-0.5">{selectedItem.language} ({selectedItem.script})</p>
              </div>
              <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[10px]">Word Count</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedItem.word_count} words</p>
              </div>
              <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[10px]">Category</p>
                <p className="font-mono text-ivory mt-0.5 truncate">{selectedItem.category}</p>
              </div>
              <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[10px]">Approval Status</p>
                <p className="font-mono font-semibold text-amber-300 mt-0.5">{selectedItem.approval_state}</p>
              </div>
            </div>

            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-lavender uppercase tracking-wider">Source Content Excerpt</p>
              <div className="p-4 rounded-xl bg-[#130f1a] border border-white/10 text-xs text-ivory leading-relaxed font-sans max-h-60 overflow-y-auto">
                {selectedItem.content_snippet}
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setSelectedItem(null)}
                className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs text-ivory font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Review Rights Modal */}
      {reviewModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleReviewRights} className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Record Rights Review</h3>
              <button type="button" onClick={() => setReviewModalItem(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <p className="text-xs text-lavender">
              Recording a formal rights review for <strong className="text-ivory">{reviewModalItem.content_id}</strong>.
            </p>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Rights Determination</label>
              <select
                value={rightsStatus}
                onChange={(e: any) => setRightsStatus(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
              >
                <option value="approved">Approved (100% Original In-House Creative)</option>
                <option value="pending_legal">Pending Legal / External Clarification</option>
                <option value="rejected">Rejected (Unlicensed or Copyright Concern)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Reason / Provenance Evidence</label>
              <textarea
                required
                value={reviewReason}
                onChange={(e) => setReviewReason(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-3 text-xs text-ivory focus:outline-none focus:border-blush h-20"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setReviewModalItem(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-xs font-medium text-ivory"
              >
                {submitting ? 'Recording…' : 'Record Review'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Approve Modal */}
      {approveModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleApproveItem} className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Editorial Approval</h3>
              <button type="button" onClick={() => setApproveModalItem(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <p className="text-xs text-lavender">
              Authorizing editorial revision approval for <strong className="text-ivory">{approveModalItem.content_id}</strong>. This item will be flagged as verified for pre-publication staging.
            </p>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">Editorial Notes</label>
              <textarea
                required
                value={approvalNotes}
                onChange={(e) => setApprovalNotes(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-3 text-xs text-ivory focus:outline-none focus:border-blush h-20"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setApproveModalItem(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-ivory"
              >
                {submitting ? 'Approving…' : 'Approve for Staging'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
