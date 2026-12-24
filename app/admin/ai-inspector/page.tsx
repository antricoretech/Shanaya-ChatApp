'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Brain,
  Search,
  RefreshCw,
  MessageSquare,
  Plus,
  Pencil,
  Trash2,
  Clock,
  Activity,
  ShieldCheck,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Play,
  X,
  Download,
  AlertTriangle,
  Flag,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

interface ConversationSummary {
  id: string;
  owner_id: string;
  user_email: string;
  user_display_name: string;
  title: string;
  mode: string;
  message_count: number;
  user_memory_count: number;
  archived: boolean;
  updated_at: string;
}

interface AdminMemoryItem {
  id: string;
  owner_id: string;
  title: string;
  content: string;
  category: 'preference' | 'fact' | 'boundary' | 'goal' | 'other';
  origin: string;
  memory_type: 'long_term' | 'short_term';
  importance: number;
  event_at: string | null;
  expires_at: string | null;
  is_expired: boolean;
  source_conversation_id: string | null;
  last_recalled_at: string | null;
  recall_count: number;
  updated_at: string;
}

interface ConversationDetail {
  conversation: {
    id: string;
    owner_id: string;
    user_email: string;
    user_display_name: string;
    title: string;
    mode: string;
    consent: {
      private_memory_enabled: boolean;
      automatic_memory_enabled: boolean;
      semantic_enabled: boolean;
    };
  };
  transcript: {
    total: number;
    limit: number;
    offset: number;
    items: Array<{
      id: string;
      sequence: number;
      role: string;
      content: string;
      generation_id: string | null;
      created_at: string;
    }>;
  };
  memories: {
    long_term: AdminMemoryItem[];
    short_term: AdminMemoryItem[];
  };
  retrieval_diagnostics: Array<{
    id: string;
    generation_id: string | null;
    strategy: string;
    candidate_count: number;
    selected_count: number;
    selected_memory_ids: string[];
    latency_ms: number | null;
    degraded_reason: string | null;
    created_at: string;
  }>;
}

interface OperationsData {
  queue_health: {
    redis_connected: boolean;
    queue_depth: number;
    queue_key: string;
    error?: string;
  };
  stats: {
    total_memories: number;
    short_term_active: number;
    expired_pending_cleanup: number;
  };
  extraction_logs: Array<{
    id: string;
    owner_id: string;
    conversation_id: string | null;
    job_id: string | null;
    status: string;
    extracted_count: number;
    updated_count: number;
    memory_type: string;
    summary: string | null;
    error_message: string | null;
    attempts: number;
    created_at: string;
  }>;
  retrieval_diagnostics: Array<{
    id: string;
    owner_id: string;
    conversation_id: string | null;
    generation_id: string | null;
    strategy: string;
    candidate_count: number;
    selected_count: number;
    latency_ms: number | null;
    degraded_reason: string | null;
    created_at: string;
  }>;
}

interface ResponseIssueItem {
  id: string;
  signature: string;
  owner_id: string | null;
  conversation_id: string | null;
  message_id: string | null;
  generation_id: string | null;
  category: string;
  severity: string;
  status: string;
  provider: string | null;
  model: string | null;
  conversation_mode: string | null;
  occurrence_count: number;
  user_snippet: string | null;
  assistant_snippet: string | null;
  investigation_note: string | null;
  resolution_ref: string | null;
  first_seen_at: string;
  last_seen_at: string;
}

export default function AdminAiInspectorPage() {
  const [tab, setTab] = useState<'conversations' | 'issues' | 'operations'>('conversations');
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [search, setSearch] = useState('');
  const [modeFilter, setModeFilter] = useState('');
  const [loadingList, setLoadingList] = useState(true);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [transcriptQuery, setTranscriptQuery] = useState('');
  const [transcriptOffset, setTranscriptOffset] = useState(0);

  const [operations, setOperations] = useState<OperationsData | null>(null);
  const [runningQueue, setRunningQueue] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Response Issues & Refusal Monitor state
  const [issues, setIssues] = useState<ResponseIssueItem[]>([]);
  const [issueSearch, setIssueSearch] = useState('');
  const [issueCategory, setIssueCategory] = useState('');
  const [issueSeverity, setIssueSeverity] = useState('');
  const [issueStatus, setIssueStatus] = useState('');
  const [editingIssue, setEditingIssue] = useState<ResponseIssueItem | null>(null);

  // Export Modal state
  const [exportModal, setExportModal] = useState<{
    conversationId: string;
    format: 'zip' | 'json' | 'md' | 'txt' | 'csv';
    redact: boolean;
    flaggedMessageId: string;
    investigationNote: string;
  } | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const p = new URLSearchParams(window.location.search);
    const t = p.get('tab');
    if (t === 'issues' || t === 'operations' || t === 'conversations') setTab(t);
    if (p.get('category')) setIssueCategory(p.get('category') || '');
    if (p.get('severity')) setIssueSeverity(p.get('severity') || '');
    if (p.get('status')) setIssueStatus(p.get('status') || '');
  }, []);

  // Add/Edit Memory Modal
  const [memModal, setMemModal] = useState<{
    mode: 'create' | 'edit';
    id?: string;
    ownerId: string;
    title: string;
    content: string;
    category: 'preference' | 'fact' | 'boundary' | 'goal' | 'other';
    memory_type: 'long_term' | 'short_term';
    importance: number;
    expires_at: string;
  } | null>(null);
  const [savingMem, setSavingMem] = useState(false);

  const loadConversations = useCallback(() => {
    setLoadingList(true);
    setError(null);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (modeFilter) params.set('mode', modeFilter);
    adminFetch<{ items: ConversationSummary[] }>(`/ai-inspector/conversations?${params.toString()}`)
      .then((res) => {
        setConversations(res.items);
        setLoadingList(false);
        if (!selectedId && res.items.length > 0) {
          setSelectedId(res.items[0].id);
        }
      })
      .catch((err) => {
        setError(err.message || 'Failed to load conversations.');
        setLoadingList(false);
      });
  }, [search, modeFilter, selectedId]);

  const loadDetail = useCallback(
    (convId: string, qStr: string = transcriptQuery, off: number = transcriptOffset) => {
      setLoadingDetail(true);
      const params = new URLSearchParams({ limit: '50', offset: String(off) });
      if (qStr.trim()) params.set('q', qStr.trim());
      adminFetch<ConversationDetail>(`/ai-inspector/conversations/${convId}?${params.toString()}`)
        .then((res) => {
          setDetail(res);
          setLoadingDetail(false);
        })
        .catch((err) => {
          setError(err.message || 'Failed to load conversation detail.');
          setLoadingDetail(false);
        });
    },
    [transcriptQuery, transcriptOffset]
  );

  const loadOperations = useCallback(() => {
    adminFetch<OperationsData>('/ai-inspector/operations')
      .then(setOperations)
      .catch((err) => setError(err.message || 'Failed to load operations.'));
  }, []);

  const loadIssues = useCallback(() => {
    const params = new URLSearchParams();
    if (issueSearch.trim()) params.set('search', issueSearch.trim());
    if (issueCategory) params.set('category', issueCategory);
    if (issueSeverity) params.set('severity', issueSeverity);
    if (issueStatus) params.set('status', issueStatus);
    adminFetch<{ items: ResponseIssueItem[] }>(`/ai-inspector/issues?${params.toString()}`)
      .then((res) => setIssues(res.items))
      .catch((err) => setError(err.message || 'Failed to load response issues.'));
  }, [issueSearch, issueCategory, issueSeverity, issueStatus]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (selectedId) {
      loadDetail(selectedId, transcriptQuery, transcriptOffset);
    }
  }, [selectedId, transcriptQuery, transcriptOffset, loadDetail]);

  useEffect(() => {
    if (tab === 'operations') loadOperations();
    if (tab === 'issues') loadIssues();
  }, [tab, loadOperations, loadIssues]);

  const handleSaveIssue = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingIssue) return;
    try {
      await adminFetch(`/ai-inspector/issues/${editingIssue.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: editingIssue.status,
          investigation_note: editingIssue.investigation_note || '',
          resolution_ref: editingIssue.resolution_ref || '',
        }),
      });
      setEditingIssue(null);
      loadIssues();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to update issue.');
    }
  };

  const handleExportDownload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!exportModal) return;
    setExporting(true);
    try {
      const csrf = typeof window !== 'undefined' ? sessionStorage.getItem('shanaya_admin_csrf') || '' : '';
      const res = await fetch(`/api/v1/admin/ai-inspector/conversations/${exportModal.conversationId}/export`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          ...(csrf ? { 'X-CSRF-Token': csrf } : {}),
        },
        body: JSON.stringify({
          format: exportModal.format,
          redact: exportModal.redact,
          flagged_message_id: exportModal.flaggedMessageId || null,
          investigation_note: exportModal.investigationNote || null,
        }),
      });
      if (!res.ok) throw new Error(`Export failed (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `shanaya-${exportModal.format === 'zip' ? 'bundle' : 'conv'}-${exportModal.conversationId.slice(0, 8)}.${exportModal.format}`;
      a.click();
      URL.revokeObjectURL(url);
      setExportModal(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to export conversation.');
    } finally {
      setExporting(false);
    }
  };

  const handleSaveMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memModal) return;
    setSavingMem(true);
    try {
      const payload: Record<string, unknown> = {
        title: memModal.title,
        content: memModal.content,
        category: memModal.category,
        memory_type: memModal.memory_type,
        importance: memModal.importance,
        expires_at: memModal.expires_at ? new Date(memModal.expires_at).toISOString() : null,
      };
      if (memModal.mode === 'create') {
        if (detail?.conversation.id) payload.source_conversation_id = detail.conversation.id;
        await adminFetch(`/ai-inspector/users/${memModal.ownerId}/memories`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      } else if (memModal.id) {
        await adminFetch(`/ai-inspector/memories/${memModal.id}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
      }
      setMemModal(null);
      if (selectedId) loadDetail(selectedId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save memory.');
    } finally {
      setSavingMem(false);
    }
  };

  const handleDeleteMemory = async (memId: string) => {
    try {
      await adminFetch(`/ai-inspector/memories/${memId}`, { method: 'DELETE' });
      if (selectedId) loadDetail(selectedId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to delete memory.');
    }
  };

  const handleRunQueue = async () => {
    setRunningQueue(true);
    try {
      await adminFetch('/ai-inspector/operations/process-queue', { method: 'POST' });
      loadOperations();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to process memory queue.');
    } finally {
      setRunningQueue(false);
    }
  };

  const renderMemoryCard = (m: AdminMemoryItem) => (
    <div key={m.id} className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] space-y-1.5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-[#3D2430] truncate">{m.title}</p>
          <div className="flex flex-wrap gap-1 mt-0.5 text-[10px]">
            <span className="px-1.5 py-0.5 rounded bg-white border border-[#e5ddd5] text-[#5E4F61]">{m.category}</span>
            <span className="px-1.5 py-0.5 rounded bg-white border border-[#e5ddd5] font-mono text-[#7A6B7D]">
              imp {m.importance.toFixed(2)} · recalled {m.recall_count}×
            </span>
            {m.is_expired && (
              <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">Expired</span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            onClick={() =>
              setMemModal({
                mode: 'edit',
                id: m.id,
                ownerId: m.owner_id,
                title: m.title,
                content: m.content,
                category: m.category,
                memory_type: m.memory_type,
                importance: m.importance,
                expires_at: m.expires_at ? m.expires_at.slice(0, 16) : '',
              })
            }
            className="p-1 rounded hover:bg-white text-[#5E4F61]"
            title="Edit memory"
          >
            <Pencil size={12} />
          </button>
          <button
            onClick={() => handleDeleteMemory(m.id)}
            className="p-1 rounded hover:bg-rose-50 text-rose-600"
            title="Delete memory"
          >
            <Trash2 size={12} />
          </button>
        </div>
      </div>
      <p className="text-xs text-[#5E4F61]">{m.content}</p>
      {(m.event_at || m.expires_at) && (
        <p className="text-[10px] font-mono text-[#7A6B7D] flex items-center gap-1">
          <Clock size={10} />
          {m.event_at ? `Event: ${new Date(m.event_at).toLocaleDateString('en-IN')}` : ''}
          {m.expires_at ? ` · Expires: ${new Date(m.expires_at).toLocaleString('en-IN')}` : ''}
        </p>
      )}
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <Link href="/admin" className="text-xs text-[#7A6B7D] hover:text-[#8F3557] inline-flex items-center gap-1 mb-1">
            <ArrowLeft size={12} /> Command Center
          </Link>
          <div className="flex items-center gap-2.5">
            <Brain size={24} className="text-[#8F3557]" />
            <h1 className="font-serif text-3xl font-semibold text-[#3D2430]">AI Inspector &amp; Memory Manager</h1>
          </div>
          <p className="text-xs text-[#5E4F61] mt-1">
            Audit-logged transcript inspector, long/short-term memories, retrieval diagnostics, and queue health
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setTab('conversations')}
            className={`px-3 py-1.5 rounded-xl text-xs font-medium border ${
              tab === 'conversations' ? 'bg-[#8F3557] text-white border-[#8F3557]' : 'bg-white text-[#5E4F61] border-[#e5ddd5]'
            }`}
          >
            Conversations &amp; Memories
          </button>
          <button
            onClick={() => setTab('issues')}
            className={`px-3 py-1.5 rounded-xl text-xs font-medium border ${
              tab === 'issues' ? 'bg-[#8F3557] text-white border-[#8F3557]' : 'bg-white text-[#5E4F61] border-[#e5ddd5]'
            }`}
          >
            Response Issues &amp; Refusal Monitor
          </button>
          <button
            onClick={() => setTab('operations')}
            className={`px-3 py-1.5 rounded-xl text-xs font-medium border ${
              tab === 'operations' ? 'bg-[#8F3557] text-white border-[#8F3557]' : 'bg-white text-[#5E4F61] border-[#e5ddd5]'
            }`}
          >
            Extraction &amp; Worker Health
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}

      {tab === 'conversations' ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
          {/* Left: Conversation Directory */}
          <div className="xl:col-span-4 p-4 rounded-2xl bg-white border border-[#e5ddd5] space-y-3">
            <div className="flex items-center gap-2">
              <div className="relative flex-1">
                <Search size={13} className="absolute left-2.5 top-2.5 text-[#8B7D8E]" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search user email or title…"
                  className="w-full pl-8 pr-3 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] text-xs text-[#3D2430]"
                />
              </div>
              <select
                aria-label="Filter by mode"
                value={modeFilter}
                onChange={(e) => setModeFilter(e.target.value)}
                className="px-2 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] text-xs text-[#5E4F61]"
              >
                <option value="">All Modes</option>
                <option value="auto">Auto</option>
                <option value="romantic">Romantic</option>
                <option value="sensual_romance">Sensual</option>
                <option value="adult_intimacy">Adult</option>
              </select>
            </div>

            <div className="space-y-2 max-h-[68vh] overflow-y-auto pr-1">
              {loadingList ? (
                <p className="text-xs text-[#7A6B7D] py-6 text-center">Loading directory…</p>
              ) : conversations.length === 0 ? (
                <p className="text-xs text-[#7A6B7D] py-6 text-center">No matching conversations.</p>
              ) : (
                conversations.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => {
                      setSelectedId(c.id);
                      setTranscriptOffset(0);
                    }}
                    className={`w-full text-left p-3 rounded-xl border transition-colors ${
                      selectedId === c.id
                        ? 'bg-[#8F3557]/5 border-[#8F3557]'
                        : 'bg-[#FAF7F4] border-[#e5ddd5] hover:border-[#8F3557]/40'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#3D2430] truncate">{c.user_email}</span>
                      <span className="px-1.5 py-0.5 rounded bg-white border border-[#e5ddd5] text-[10px] font-mono text-[#8F3557]">
                        {c.mode}
                      </span>
                    </div>
                    <p className="text-[11px] text-[#5E4F61] truncate mt-0.5">{c.title}</p>
                    <p className="text-[10px] font-mono text-[#8B7D8E] mt-1">
                      {c.message_count} msgs · {c.user_memory_count} memories
                    </p>
                  </button>
                ))
              )}
            </div>
          </div>

          {/* Center & Right: Transcript + Memory Manager */}
          <div className="xl:col-span-8 space-y-5">
            {!detail || loadingDetail ? (
              <div className="p-10 rounded-2xl bg-white border border-[#e5ddd5] text-center text-xs text-[#7A6B7D]">
                {loadingDetail ? 'Loading audit-logged transcript & memories…' : 'Select a conversation to inspect.'}
              </div>
            ) : (
              <>
                {/* Conversation Meta & Consent */}
                <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <MessageSquare size={15} className="text-[#8F3557]" />
                      <span className="font-semibold text-sm text-[#3D2430]">{detail.conversation.user_email}</span>
                      <span className="px-2 py-0.5 rounded-full bg-[#8F3557]/10 text-[#8F3557] text-[10px] font-mono font-semibold">
                        {detail.conversation.mode}
                      </span>
                    </div>
                    <p className="text-[11px] text-[#5E4F61] mt-1 flex items-center gap-2">
                      <ShieldCheck size={12} className="text-emerald-600" />
                      Memory Consent: {detail.conversation.consent.private_memory_enabled ? 'Enabled' : 'Disabled'} ·
                      Auto-Extract: {detail.conversation.consent.automatic_memory_enabled ? 'On' : 'Off'} ·
                      Semantic: {detail.conversation.consent.semantic_enabled ? 'On' : 'Off'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() =>
                        setExportModal({
                          conversationId: detail.conversation.id,
                          format: 'zip',
                          redact: true,
                          flaggedMessageId: '',
                          investigationNote: '',
                        })
                      }
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
                    >
                      <Download size={13} className="text-[#8F3557]" /> Export Bundle
                    </button>
                    <button
                      onClick={() =>
                        setMemModal({
                          mode: 'create',
                          ownerId: detail.conversation.owner_id,
                          title: '',
                          content: '',
                          category: 'fact',
                          memory_type: 'long_term',
                          importance: 0.8,
                          expires_at: '',
                        })
                      }
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#8F3557] text-white text-xs font-medium"
                    >
                      <Plus size={13} /> Add Memory
                    </button>
                  </div>
                </div>

                {/* Memories: Long-Term & Short-Term */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] space-y-2.5">
                    <h3 className="font-serif text-base font-semibold text-[#3D2430]">
                      Long-Term Memories ({detail.memories.long_term.length})
                    </h3>
                    <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {detail.memories.long_term.length === 0 ? (
                        <p className="text-xs text-[#7A6B7D]">No long-term memories stored.</p>
                      ) : (
                        detail.memories.long_term.map(renderMemoryCard)
                      )}
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] space-y-2.5">
                    <h3 className="font-serif text-base font-semibold text-[#3D2430]">
                      Short-Term Event Memories ({detail.memories.short_term.length})
                    </h3>
                    <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {detail.memories.short_term.length === 0 ? (
                        <p className="text-xs text-[#7A6B7D]">No short-term event memories stored.</p>
                      ) : (
                        detail.memories.short_term.map(renderMemoryCard)
                      )}
                    </div>
                  </div>
                </div>

                {/* Searchable Paginated Transcript + Per-Response Recall Diagnostics */}
                <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-serif text-base font-semibold text-[#3D2430]">
                      Transcript ({detail.transcript.total} messages)
                    </h3>
                    <div className="flex items-center gap-2">
                      <input
                        value={transcriptQuery}
                        onChange={(e) => {
                          setTranscriptQuery(e.target.value);
                          setTranscriptOffset(0);
                        }}
                        placeholder="Search transcript…"
                        className="px-3 py-1 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] text-xs"
                      />
                      <button
                        disabled={transcriptOffset === 0}
                        onClick={() => setTranscriptOffset(Math.max(0, transcriptOffset - 50))}
                        className="p-1.5 rounded-lg border border-[#e5ddd5] disabled:opacity-40"
                      >
                        <ChevronLeft size={13} />
                      </button>
                      <button
                        disabled={transcriptOffset + 50 >= detail.transcript.total}
                        onClick={() => setTranscriptOffset(transcriptOffset + 50)}
                        className="p-1.5 rounded-lg border border-[#e5ddd5] disabled:opacity-40"
                      >
                        <ChevronRight size={13} />
                      </button>
                    </div>
                  </div>

                  <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                    {detail.transcript.items.map((msg) => {
                      const diag = msg.generation_id
                        ? detail.retrieval_diagnostics.find((d) => d.generation_id === msg.generation_id)
                        : undefined;
                      return (
                        <div
                          key={msg.id}
                          className={`p-3 rounded-xl border text-xs ${
                            msg.role === 'user'
                              ? 'bg-[#FAF7F4] border-[#e5ddd5]'
                              : 'bg-[#8F3557]/5 border-[#8F3557]/20'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="font-mono font-semibold uppercase text-[10px] text-[#8F3557]">{msg.role}</span>
                            <div className="flex items-center gap-2 text-[10px] font-mono text-[#7A6B7D]">
                              {diag && (
                                <span className="px-1.5 py-0.5 rounded bg-white border border-[#e5ddd5]">
                                  recall: {diag.strategy} ({diag.selected_count}/{diag.candidate_count} · {diag.latency_ms ?? 0}ms)
                                </span>
                              )}
                              <span>{new Date(msg.created_at).toLocaleString('en-IN')}</span>
                            </div>
                          </div>
                          <p className="text-[#3D2430] whitespace-pre-wrap">{msg.content}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      ) : tab === 'issues' ? (
        /* Response Issues & Refusal Monitor Tab */
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <AlertTriangle size={17} className="text-amber-600" />
              <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Response Issues &amp; Refusal Monitor</h2>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input
                value={issueSearch}
                onChange={(e) => setIssueSearch(e.target.value)}
                placeholder="Search snippet or note…"
                className="px-3 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]"
              />
              <select value={issueCategory} onChange={(e) => setIssueCategory(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]">
                <option value="">All Categories</option>
                <option value="unexpected_refusal">Unexpected Refusal</option>
                <option value="provider_refusal">Provider Refusal</option>
                <option value="unsupported_capability">Unsupported Capability</option>
                <option value="repeated_fallback">Repeated Fallback</option>
                <option value="language_drift">Language Drift</option>
                <option value="memory_inconsistency">Memory Inconsistency</option>
                <option value="empty_or_failed">Empty / Failed</option>
              </select>
              <select value={issueSeverity} onChange={(e) => setIssueSeverity(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]">
                <option value="">All Severities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <select value={issueStatus} onChange={(e) => setIssueStatus(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]">
                <option value="">All Statuses</option>
                <option value="open">Open</option>
                <option value="investigating">Investigating</option>
                <option value="resolved">Resolved</option>
                <option value="false_positive">False Positive</option>
                <option value="expected_behavior">Expected Behavior</option>
              </select>
            </div>
          </div>

          {issues.length === 0 ? (
            <p className="text-xs text-[#7A6B7D] py-8 text-center">No response issues matching the current filters.</p>
          ) : (
            <div className="space-y-2.5">
              {issues.map((iss) => (
                <div key={iss.id} className="p-3.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs">
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="px-2 py-0.5 rounded bg-[#8F3557]/10 text-[#8F3557] font-mono font-semibold">{iss.category}</span>
                      <span className={`px-2 py-0.5 rounded font-mono ${iss.severity === 'high' || iss.severity === 'critical' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'}`}>
                        {iss.severity}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-white border border-[#e5ddd5] font-mono">{iss.status}</span>
                      <span className="font-mono text-[#5E4F61]">×{iss.occurrence_count}</span>
                      {iss.conversation_mode && <span className="font-mono text-[#7A6B7D]">{iss.conversation_mode}</span>}
                    </div>
                    {iss.user_snippet && <p className="text-[#5E4F61] truncate"><strong>User:</strong> {iss.user_snippet}</p>}
                    {iss.assistant_snippet && <p className="text-[#3D2430] truncate"><strong>Shanaya:</strong> {iss.assistant_snippet}</p>}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {iss.conversation_id && (
                      <button
                        onClick={() => {
                          setSelectedId(iss.conversation_id);
                          setTab('conversations');
                        }}
                        className="px-2.5 py-1 rounded-lg bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs"
                      >
                        Open Chat
                      </button>
                    )}
                    <button
                      onClick={() => setEditingIssue(iss)}
                      className="px-2.5 py-1 rounded-lg bg-[#8F3557] text-white text-xs"
                    >
                      Investigate
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        /* Operations & Worker Health Tab */
        <div className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
              <span className="text-[11px] font-semibold uppercase text-[#7A6B7D]">Redis Memory Queue</span>
              <div className="text-2xl font-serif font-bold text-[#3D2430] mt-1">
                {operations?.queue_health.queue_depth ?? 0} queued
              </div>
              <p className="text-xs text-[#5E4F61] mt-1">
                {operations?.queue_health.redis_connected ? 'Connected' : 'Disconnected'}
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
              <span className="text-[11px] font-semibold uppercase text-[#7A6B7D]">Total Memories</span>
              <div className="text-2xl font-serif font-bold text-[#3D2430] mt-1">
                {operations?.stats.total_memories ?? 0}
              </div>
              <p className="text-xs text-[#5E4F61] mt-1">
                {operations?.stats.short_term_active ?? 0} active short-term
              </p>
            </div>
            <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
              <span className="text-[11px] font-semibold uppercase text-[#7A6B7D]">Expired Pending Cleanup</span>
              <div className="text-2xl font-serif font-bold text-[#3D2430] mt-1">
                {operations?.stats.expired_pending_cleanup ?? 0}
              </div>
              <p className="text-xs text-[#5E4F61] mt-1">Auto-excluded from recall</p>
            </div>
            <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
              <span className="text-[11px] font-semibold uppercase text-[#7A6B7D]">Worker Actions</span>
              <button
                onClick={handleRunQueue}
                disabled={runningQueue}
                className="mt-2 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-medium disabled:opacity-50"
              >
                {runningQueue ? <RefreshCw size={13} className="animate-spin" /> : <Play size={13} />}
                <span>Process Queue &amp; Purge Expired</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
              <div className="flex items-center gap-2 mb-3">
                <Activity size={16} className="text-[#8F3557]" />
                <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Memory Extraction History</h2>
              </div>
              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">Status</th>
                      <th className="pb-2">Type</th>
                      <th className="pb-2">Summary</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {(operations?.extraction_logs ?? []).map((log) => (
                      <tr key={log.id}>
                        <td className="py-2 font-mono text-[#8F3557]">{log.status}</td>
                        <td className="py-2 text-[#5E4F61]">{log.memory_type}</td>
                        <td className="py-2 text-[#3D2430]">{log.summary || log.error_message || '—'}</td>
                        <td className="py-2 font-mono text-[#8B7D8E]">
                          {new Date(log.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
              <div className="flex items-center gap-2 mb-3">
                <Brain size={16} className="text-[#8F3557]" />
                <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Retrieval Diagnostics</h2>
              </div>
              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">Strategy</th>
                      <th className="pb-2">Recalled</th>
                      <th className="pb-2">Latency</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {(operations?.retrieval_diagnostics ?? []).map((d) => (
                      <tr key={d.id}>
                        <td className="py-2 font-mono text-[#3D2430]">
                          {d.strategy}
                          {d.degraded_reason ? ` (${d.degraded_reason})` : ''}
                        </td>
                        <td className="py-2 font-mono text-[#5E4F61]">{d.selected_count} / {d.candidate_count}</td>
                        <td className="py-2 font-mono text-[#5E4F61]">{d.latency_ms ?? 0}ms</td>
                        <td className="py-2 font-mono text-[#8B7D8E]">
                          {new Date(d.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Export Bundle Modal */}
      {exportModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form onSubmit={handleExportDownload} className="w-full max-w-md p-6 rounded-2xl bg-white border border-[#e5ddd5] space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-lg font-semibold text-[#3D2430]">Export Conversation &amp; Diagnostics</h3>
              <button type="button" onClick={() => setExportModal(null)}><X size={16} /></button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Format</label>
                <select
                  value={exportModal.format}
                  onChange={(e) => setExportModal({ ...exportModal, format: e.target.value as 'zip' | 'json' | 'md' | 'txt' | 'csv' })}
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                >
                  <option value="zip">ZIP Diagnostic Bundle (7 files)</option>
                  <option value="json">JSON (Redacted + Diagnostics)</option>
                  <option value="md">Markdown Transcript</option>
                  <option value="txt">Plain Text Transcript</option>
                  <option value="csv">CSV Table</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Flag Problematic Message ID (optional)</label>
                <input
                  value={exportModal.flaggedMessageId}
                  onChange={(e) => setExportModal({ ...exportModal, flaggedMessageId: e.target.value })}
                  placeholder="UUID of problematic assistant message"
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] font-mono"
                />
              </div>
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Investigation Note</label>
                <textarea
                  rows={3}
                  value={exportModal.investigationNote}
                  onChange={(e) => setExportModal({ ...exportModal, investigationNote: e.target.value })}
                  placeholder="Describe the observed issue for VS Code + Antigravity debugging…"
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                />
              </div>
              <label className="flex items-center gap-2 text-[#3D2430]">
                <input
                  type="checkbox"
                  checked={exportModal.redact}
                  onChange={(e) => setExportModal({ ...exportModal, redact: e.target.checked })}
                />
                <span>Redact PII, emails, phones &amp; tokens (recommended)</span>
              </label>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setExportModal(null)} className="px-4 py-2 rounded-xl border border-[#e5ddd5] text-xs">Cancel</button>
              <button type="submit" disabled={exporting} className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-medium">
                {exporting ? 'Generating…' : 'Download Export'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Issue Investigation Modal */}
      {editingIssue && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form onSubmit={handleSaveIssue} className="w-full max-w-md p-6 rounded-2xl bg-white border border-[#e5ddd5] space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-lg font-semibold text-[#3D2430]">Investigate Issue ({editingIssue.category})</h3>
              <button type="button" onClick={() => setEditingIssue(null)}><X size={16} /></button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Status</label>
                <select
                  value={editingIssue.status}
                  onChange={(e) => setEditingIssue({ ...editingIssue, status: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                >
                  <option value="open">Open</option>
                  <option value="investigating">Investigating</option>
                  <option value="resolved">Resolved</option>
                  <option value="false_positive">False Positive</option>
                  <option value="expected_behavior">Expected Behavior</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Investigation Note</label>
                <textarea
                  rows={3}
                  value={editingIssue.investigation_note || ''}
                  onChange={(e) => setEditingIssue({ ...editingIssue, investigation_note: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                />
              </div>
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">PR / Commit / Test Reference</label>
                <input
                  value={editingIssue.resolution_ref || ''}
                  onChange={(e) => setEditingIssue({ ...editingIssue, resolution_ref: e.target.value })}
                  placeholder="e.g. commit 64229cab / test_response_issues"
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] font-mono"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditingIssue(null)} className="px-4 py-2 rounded-xl border border-[#e5ddd5] text-xs">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-medium">Save Resolution</button>
            </div>
          </form>
        </div>
      )}

      {/* Add/Edit Memory Modal */}
      {memModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form onSubmit={handleSaveMemory} className="w-full max-w-md p-6 rounded-2xl bg-white border border-[#e5ddd5] space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-lg font-semibold text-[#3D2430]">
                {memModal.mode === 'create' ? 'Add Memory' : 'Edit Memory'}
              </h3>
              <button type="button" onClick={() => setMemModal(null)}><X size={16} /></button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Title</label>
                <input
                  required
                  value={memModal.title}
                  onChange={(e) => setMemModal({ ...memModal, title: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                />
              </div>
              <div>
                <label className="block font-medium text-[#5E4F61] mb-1">Content</label>
                <textarea
                  required
                  rows={3}
                  value={memModal.content}
                  onChange={(e) => setMemModal({ ...memModal, content: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-[#5E4F61] mb-1">Memory Type</label>
                  <select
                    value={memModal.memory_type}
                    onChange={(e) => setMemModal({ ...memModal, memory_type: e.target.value as 'long_term' | 'short_term' })}
                    className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                  >
                    <option value="long_term">Long-Term</option>
                    <option value="short_term">Short-Term Event</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-[#5E4F61] mb-1">Category</label>
                  <select
                    value={memModal.category}
                    onChange={(e) => setMemModal({ ...memModal, category: e.target.value as AdminMemoryItem['category'] })}
                    className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                  >
                    <option value="fact">Fact</option>
                    <option value="preference">Preference</option>
                    <option value="boundary">Boundary</option>
                    <option value="goal">Goal</option>
                    <option value="other">Other</option>
                  </select>
                </div>
              </div>
              {memModal.memory_type === 'short_term' && (
                <div>
                  <label className="block font-medium text-[#5E4F61] mb-1">Expires At (optional)</label>
                  <input
                    type="datetime-local"
                    value={memModal.expires_at}
                    onChange={(e) => setMemModal({ ...memModal, expires_at: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5]"
                  />
                </div>
              )}
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setMemModal(null)} className="px-4 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                Cancel
              </button>
              <button type="submit" disabled={savingMem} className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-medium">
                {savingMem ? 'Saving…' : 'Save Memory'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
