'use client';

import React, { useEffect, useState } from 'react';
import {
  Search,
  Filter,
  ShieldAlert,
  CheckCircle,
  Ban,
  RotateCcw,
  Eye,
  X,
  Lock,
  UserPlus,
  Pencil,
  KeyRound,
  Trash2,
  Coins,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader, AdminSearchBar, AdminSelect } from '../_components/AdminUI';

interface UserSummary {
  id: string;
  email: string;
  display_name: string;
  status: string;
  email_verified_at: string | null;
  membership_tier: string;
  created_at: string;
  updated_at: string;
  risk_score?: number;
  bonus_frozen?: boolean;
  credit_balance?: number;
  last_seen_at?: string | null;
}

interface UserDetail extends UserSummary {
  conversation_count: number;
  favorite_count: number;
  unlocked_media_count: number;
  deletion_requested_at: string | null;
  language_preference: string;
  default_conversation_mode: string;
  release_notifications: boolean;
  adult_intimacy_opt_in: boolean;
  canonical_email?: string | null;
  signup_ip_hash?: string | null;
  signup_device_hash?: string | null;
  abuse_notes?: string | null;
  message_count?: number;
  generation_count?: number;
  free_messages_used?: number;
  active_session_count?: number;
  linked_accounts?: Array<{
    id: string;
    email: string;
    display_name: string;
    status: string;
    risk_score: number;
    bonus_frozen: boolean;
    match_reasons: string[];
    created_at: string;
  }>;
  recent_security_events?: Array<{
    id: string;
    event_type: string;
    risk_delta: number;
    details: Record<string, any>;
    created_at: string;
  }>;
  recent_credit_ledger?: Array<{
    id: string;
    action_type: string;
    source: string;
    amount: number;
    resulting_balance: number;
    reason: string | null;
    created_at: string;
  }>;
}

interface MultiAccountCluster {
  cluster_type: 'device' | 'ip';
  signal_hash: string;
  count: number;
  members: Array<{
    id: string;
    email: string;
    display_name: string;
    status: string;
    risk_score: number;
    bonus_frozen: boolean;
    created_at: string;
  }>;
}

function tierToCode(tierLabel: string): 'free' | 'premium' | 'premium_plus' {
  const lower = tierLabel.toLowerCase();
  if (lower.includes('plus')) return 'premium_plus';
  if (lower.includes('premium')) return 'premium';
  return 'free';
}

export default function AdminUsersPage() {
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [clusters, setClusters] = useState<MultiAccountCluster[]>([]);
  const [activeView, setActiveView] = useState<'directory' | 'clusters'>('directory');
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [verificationFilter, setVerificationFilter] = useState<'all' | 'verified' | 'unverified'>('all');
  const [riskFilter, setRiskFilter] = useState<'all' | 'high' | 'frozen'>('all');
  const [selectedUser, setSelectedUser] = useState<UserDetail | null>(null);
  const [actionUser, setActionUser] = useState<{
    id: string;
    email: string;
    action: 'suspend' | 'restore';
  } | null>(null);
  const [actionReason, setActionReason] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createForm, setCreateForm] = useState({
    display_name: '',
    email: '',
    password: '',
    membership_tier: 'free' as 'free' | 'premium' | 'premium_plus',
    status: 'active' as 'active' | 'pending_verification' | 'deactivated',
  });

  const [editUser, setEditUser] = useState<{
    id: string;
    display_name: string;
    email: string;
    membership_tier: 'free' | 'premium' | 'premium_plus';
    status: 'active' | 'pending_verification' | 'deactivated';
    language_preference: string;
    default_conversation_mode: string;
    adult_intimacy_opt_in: boolean;
  } | null>(null);

  const [resetPwdUser, setResetPwdUser] = useState<{ id: string; email: string } | null>(null);
  const [newPassword, setNewPassword] = useState('');
  const [resetReason, setResetReason] = useState('Admin password reset');

  const [deleteTarget, setDeleteTarget] = useState<UserSummary | null>(null);
  const [walletModal, setWalletModal] = useState<{
    user: UserSummary;
    balance: number;
    freeRemaining: number;
    freeLimit: number;
    subPlan: string;
    ledger: { id: string; action_type: string; source: string; amount: number; resulting_balance: number; status: string; reason: string | null; created_at: string }[];
  } | null>(null);
  const [adjustDelta, setAdjustDelta] = useState(50);
  const [adjustReason, setAdjustReason] = useState('');

  const openWalletModal = async (u: UserSummary) => {
    setActionLoading(true);
    setError(null);
    try {
      const res = await adminFetch<any>(`/credits/users/${u.id}`);
      setWalletModal({
        user: u,
        balance: res.wallet?.balance ?? 0,
        freeRemaining: res.wallet?.free_messages_remaining ?? 0,
        freeLimit: res.wallet?.free_messages_limit ?? 15,
        subPlan: res.wallet?.subscription?.plan_name ?? 'Free',
        ledger: res.ledger || [],
      });
      setAdjustDelta(50);
      setAdjustReason('');
    } catch (e: any) {
      setError(e?.message || 'Failed to load user wallet.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleCreditAdjust = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!walletModal || !adjustReason.trim() || adjustDelta === 0) return;
    setActionLoading(true);
    setError(null);
    try {
      await adminFetch(`/credits/users/${walletModal.user.id}/adjust`, {
        method: 'POST',
        body: JSON.stringify({ delta: adjustDelta, reason: adjustReason.trim() }),
      });
      setSuccess(`Adjusted ${walletModal.user.email} by ${adjustDelta > 0 ? `+${adjustDelta}` : adjustDelta} credits.`);
      await openWalletModal(walletModal.user);
    } catch (e: any) {
      setError(e?.message || 'Failed to adjust credits.');
    } finally {
      setActionLoading(false);
    }
  };

  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchUsers = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('status', statusFilter);
    if (verificationFilter !== 'all') params.set('verification_status', verificationFilter);
    if (riskFilter !== 'all') params.set('risk_filter', riskFilter);

    Promise.all([
      adminFetch<UserSummary[]>(`/users?${params.toString()}`),
      adminFetch<{ clusters: MultiAccountCluster[] }>('/users/clusters').catch(() => ({ clusters: [] })),
    ])
      .then(([res, clusterRes]) => {
        setUsers(res);
        setClusters(clusterRes.clusters || []);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to load user directory.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchUsers();
  }, [statusFilter, verificationFilter, riskFilter]);

  const handleToggleBonusFreeze = async (user: UserDetail) => {
    setActionLoading(true);
    setError(null);
    try {
      const endpoint = user.bonus_frozen ? 'unfreeze-bonus' : 'freeze-bonus';
      await adminFetch(`/users/${user.id}/${endpoint}`, {
        method: 'POST',
        body: JSON.stringify({
          reason: user.bonus_frozen ? 'Admin unfroze bonus credits' : 'Admin froze bonus credits (multi-account / abuse risk)',
        }),
      });
      setSuccess(`${user.bonus_frozen ? 'Unfroze' : 'Froze'} bonus credits for ${user.email}.`);
      const refreshed = await adminFetch<UserDetail>(`/users/${user.id}`);
      setSelectedUser(refreshed);
      fetchUsers();
    } catch (err: any) {
      setError(err?.message || 'Failed to update bonus status.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleRevokeUserSessions = async (user: UserDetail) => {
    setActionLoading(true);
    setError(null);
    try {
      await adminFetch(`/users/${user.id}/revoke-sessions`, {
        method: 'POST',
        body: JSON.stringify({ reason: 'Admin force sign-out of all active sessions' }),
      });
      setSuccess(`Revoked all active sessions for ${user.email}.`);
      const refreshed = await adminFetch<UserDetail>(`/users/${user.id}`);
      setSelectedUser(refreshed);
    } catch (err: any) {
      setError(err?.message || 'Failed to revoke sessions.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleSuspendCluster = async (cluster: MultiAccountCluster) => {
    setActionLoading(true);
    setError(null);
    try {
      const targetIds = cluster.members.slice(1).map((m) => m.id);
      if (targetIds.length === 0) return;
      await adminFetch('/users/clusters/suspend', {
        method: 'POST',
        body: JSON.stringify({
          user_ids: targetIds,
          reason: `Suspended duplicate ${cluster.cluster_type} cluster (${cluster.signal_hash})`,
        }),
      });
      setSuccess(`Suspended ${targetIds.length} duplicate accounts in ${cluster.cluster_type} cluster.`);
      fetchUsers();
    } catch (err: any) {
      setError(err?.message || 'Failed to suspend cluster.');
    } finally {
      setActionLoading(false);
    }
  };

  useEffect(() => {
    const onEsc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (deleteTarget) setDeleteTarget(null);
      else if (resetPwdUser) setResetPwdUser(null);
      else if (editUser) setEditUser(null);
      else if (showCreateModal) setShowCreateModal(false);
      else if (actionUser) setActionUser(null);
      else if (selectedUser) setSelectedUser(null);
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [deleteTarget, resetPwdUser, editUser, showCreateModal, actionUser, selectedUser]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchUsers();
  };

  const handleViewDetail = async (userId: string) => {
    try {
      const detail = await adminFetch<UserDetail>(`/users/${userId}`);
      setSelectedUser(detail);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch user details.');
    }
  };

  const executeAccountAction = async () => {
    if (!actionUser) return;
    setActionLoading(true);
    setError(null);
    setSuccess(null);

    try {
      await adminFetch(`/users/${actionUser.id}/${actionUser.action}`, {
        method: 'POST',
        body: JSON.stringify({
          reason: actionReason || `Admin ${actionUser.action} action performed.`,
        }),
      });
      setSuccess(
        `User account ${actionUser.email} successfully ${
          actionUser.action === 'suspend' ? 'suspended' : 'restored'
        }.`
      );
      setActionUser(null);
      setActionReason('');
      fetchUsers();
    } catch (err: any) {
      setError(err.message || `Failed to ${actionUser.action} user account.`);
    } finally {
      setActionLoading(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await adminFetch<UserSummary>('/users', {
        method: 'POST',
        body: JSON.stringify(createForm),
      });
      setSuccess(`Created user ${created.display_name} (${created.email}).`);
      setShowCreateModal(false);
      setCreateForm({
        display_name: '',
        email: '',
        password: '',
        membership_tier: 'free',
        status: 'active',
      });
      fetchUsers();
    } catch (err: any) {
      setError(err.message || 'Failed to create user.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleUpdateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editUser) return;
    setActionLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await adminFetch<UserSummary>(`/users/${editUser.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          display_name: editUser.display_name,
          email: editUser.email,
          membership_tier: editUser.membership_tier,
          status: editUser.status,
          language_preference: editUser.language_preference,
          default_conversation_mode: editUser.default_conversation_mode,
          adult_intimacy_opt_in: editUser.adult_intimacy_opt_in,
        }),
      });
      setSuccess(`Updated user ${updated.email}.`);
      setEditUser(null);
      fetchUsers();
    } catch (err: any) {
      setError(err.message || 'Failed to update user.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleActivateUser = async (u: UserSummary) => {
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/users/${u.id}/activate`, { method: 'POST' });
      setSuccess(`Activated account ${u.email}.`);
      fetchUsers();
    } catch (err: any) {
      setError(err.message || 'Failed to activate user.');
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetPwdUser) return;
    setActionLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/users/${resetPwdUser.id}/reset-password`, {
        method: 'POST',
        body: JSON.stringify({ new_password: newPassword, reason: resetReason }),
      });
      setSuccess(`Password reset for ${resetPwdUser.email}. Active sessions revoked.`);
      setResetPwdUser(null);
      setNewPassword('');
      setResetReason('Admin password reset');
    } catch (err: any) {
      setError(err.message || 'Failed to reset password.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeleteUser = async () => {
    if (!deleteTarget) return;
    setActionLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/users/${deleteTarget.id}`, { method: 'DELETE' });
      setSuccess(`Permanently deleted user ${deleteTarget.email}.`);
      setDeleteTarget(null);
      fetchUsers();
    } catch (err: any) {
      setError(err.message || 'Failed to delete user.');
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Consumer User Directory"
        subtitle="Create, edit, activate, reset passwords, manage memberships, and audit consumer accounts"
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Privacy Guarantee Banner */}
      <div className="p-4 rounded-xl bg-[#1d1527] border border-white/10 flex items-start gap-3">
        <Lock size={18} className="text-champagne shrink-0 mt-0.5" />
        <p className="text-xs text-lavender leading-relaxed">
          <strong className="text-ivory">Zero-Knowledge Privacy Enforcement</strong>: Consumer conversations, messages, and private memory contents are cryptographically protected and strictly isolated. Operators cannot read private messages or access memory encryption keys.
        </p>
      </div>

      {/* View Tabs */}
      <div className="flex items-center gap-2 border-b border-white/10 pb-2">
        <button
          type="button"
          onClick={() => setActiveView('directory')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition ${
            activeView === 'directory'
              ? 'bg-[#C77D96] text-[#17131E]'
              : 'bg-[#1d1527] text-lavender hover:text-ivory border border-white/10'
          }`}
        >
          User Directory ({users.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveView('clusters')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition inline-flex items-center gap-2 ${
            activeView === 'clusters'
              ? 'bg-[#C77D96] text-[#17131E]'
              : 'bg-[#1d1527] text-lavender hover:text-ivory border border-white/10'
          }`}
        >
          <ShieldAlert size={14} />
          <span>Multi-Account Clusters ({clusters.length})</span>
        </button>
      </div>

      {activeView === 'clusters' ? (
        <div className="space-y-4">
          {clusters.length === 0 ? (
            <div className="rounded-2xl bg-[#1d1527] border border-white/10 p-8 text-center text-xs text-lavender">
              No suspicious multi-account device or IP clusters detected.
            </div>
          ) : (
            clusters.map((cluster) => (
              <div
                key={`${cluster.cluster_type}-${cluster.signal_hash}`}
                className="rounded-2xl bg-[#1d1527] border border-rose/25 p-5 space-y-3 shadow-xl"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded-full bg-rose/20 text-rose text-[10px] font-mono uppercase">
                        {cluster.cluster_type} cluster · {cluster.count} accounts
                      </span>
                      <span className="text-[11px] font-mono text-lavender/70">
                        hash: {cluster.signal_hash.slice(0, 14)}…
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={actionLoading || cluster.members.length <= 1}
                    onClick={() => handleSuspendCluster(cluster)}
                    className="px-3 py-1.5 rounded-xl bg-rose/20 hover:bg-rose/30 text-rose text-xs font-semibold border border-rose/30 disabled:opacity-50"
                  >
                    Suspend {Math.max(0, cluster.members.length - 1)} Duplicate(s) & Freeze Bonus
                  </button>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {cluster.members.map((m, idx) => (
                    <div
                      key={m.id}
                      className="flex items-center justify-between rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs"
                    >
                      <div>
                        <div className="font-medium text-ivory flex items-center gap-2">
                          <span>{m.display_name}</span>
                          {idx === 0 && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px] font-mono">
                              Primary
                            </span>
                          )}
                          {m.bonus_frozen && (
                            <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px] font-mono">
                              Bonus Frozen
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-lavender font-mono">{m.email}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono text-rose">Risk {m.risk_score}</span>
                        <button
                          type="button"
                          onClick={() => handleViewDetail(m.id)}
                          className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-ivory text-[11px] border border-white/10"
                        >
                          360°
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <>
      {/* Search, Filter & Create Bar */}
      <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col sm:flex-row gap-3 items-center justify-between">
        <form onSubmit={handleSearchSubmit} className="flex-1 w-full sm:max-w-md">
          <AdminSearchBar
            value={search}
            onChange={setSearch}
            placeholder="Search by email or display name…"
            className="sm:!w-full"
          />
        </form>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto justify-end">
          <Filter size={14} className="text-lavender shrink-0" />
          <AdminSelect
            ariaLabel="Filter users by status"
            value={statusFilter}
            onChange={(val) => setStatusFilter(val)}
            className="min-w-[160px]"
            options={[
              { value: '', label: 'All Statuses' },
              { value: 'active', label: 'Active' },
              { value: 'pending_verification', label: 'Pending Verification' },
              { value: 'deactivated', label: 'Suspended / Deactivated' },
            ]}
          />
          <AdminSelect
            ariaLabel="Filter users by verification"
            value={verificationFilter}
            onChange={(val) => setVerificationFilter(val as 'all' | 'verified' | 'unverified')}
            className="min-w-[155px]"
            options={[
              { value: 'all', label: 'All Verification' },
              { value: 'verified', label: 'Verified Only' },
              { value: 'unverified', label: 'Unverified Only' },
            ]}
          />
          <AdminSelect
            ariaLabel="Filter users by risk"
            value={riskFilter}
            onChange={(val) => setRiskFilter(val as 'all' | 'high' | 'frozen')}
            className="min-w-[150px]"
            options={[
              { value: 'all', label: 'All Risk Levels' },
              { value: 'high', label: 'High Risk (40+)' },
              { value: 'frozen', label: 'Bonus Frozen' },
            ]}
          />
          <a
            href="/api/v1/admin/users/export"
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-ivory hover:bg-white/10"
          >
            <span>Export CSV</span>
          </a>
          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#C77D96] px-3.5 py-2 text-xs font-semibold text-[#17131E] transition hover:brightness-110"
          >
            <UserPlus size={14} />
            <span>New User</span>
          </button>
        </div>
      </div>

      {/* User Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
              <tr>
                <th className="p-4">User</th>
                <th className="p-4">Status</th>
                <th className="p-4">Plan Tier</th>
                <th className="p-4">Risk &amp; Credits</th>
                <th className="p-4">Email Verified</th>
                <th className="p-4">Created Date</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    Loading consumer user directory…
                  </td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    No consumer users found matching criteria.
                  </td>
                </tr>
              ) : (
                users.map((u) => {
                  const isActive = u.status === 'active';
                  const isPending = u.status === 'pending_verification';
                  const isSuspended = u.status === 'deactivated' || u.status === 'deletion_pending';

                  return (
                    <tr key={u.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="font-medium text-ivory">{u.display_name}</div>
                        <div className="text-[11px] text-lavender font-mono">{u.email}</div>
                      </td>
                      <td className="p-4">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                            isActive
                              ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                              : isSuspended
                              ? 'bg-rose/20 text-rose border border-rose/30'
                              : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                          }`}
                        >
                          {u.status}
                        </span>
                      </td>
                      <td className="p-4 font-mono text-champagne font-medium">
                        {u.membership_tier}
                      </td>
                      <td className="p-4">
                        <div className="flex flex-col gap-1">
                          <div className="flex items-center gap-1.5">
                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] font-mono ${
                                (u.risk_score ?? 0) >= 40
                                  ? 'bg-rose/20 text-rose'
                                  : (u.risk_score ?? 0) >= 20
                                  ? 'bg-amber-500/20 text-amber-300'
                                  : 'bg-emerald-500/15 text-emerald-300'
                              }`}
                            >
                              Risk {u.risk_score ?? 0}
                            </span>
                            {u.bonus_frozen && (
                              <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px] font-mono">
                                Frozen
                              </span>
                            )}
                          </div>
                          <span className="text-[11px] font-mono text-lavender/80">
                            {u.credit_balance ?? 0} credits
                          </span>
                        </div>
                      </td>
                      <td className="p-4 text-lavender">
                        {u.email_verified_at ? (
                          <span className="text-emerald-400 flex items-center gap-1">
                            <CheckCircle size={12} />
                            <span>Verified</span>
                          </span>
                        ) : (
                          <span className="text-amber-400">Pending</span>
                        )}
                      </td>
                      <td className="p-4 font-mono text-lavender/70">
                        {new Date(u.created_at).toLocaleDateString('en-IN', {
                          day: 'numeric',
                          month: 'short',
                          year: 'numeric',
                        })}
                      </td>
                      <td className="p-4 text-right">
                        <div className="inline-flex flex-wrap justify-end gap-1.5">
                          <button
                            onClick={() => handleViewDetail(u.id)}
                            title="View telemetry"
                            className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-ivory text-xs border border-white/10 inline-flex items-center gap-1"
                          >
                            <Eye size={12} />
                            <span>Details</span>
                          </button>

                          <button
                            onClick={async () => {
                              let lang = 'auto';
                              let mode = 'auto';
                              let adult = false;
                              try {
                                const detail = await adminFetch<UserDetail>(`/users/${u.id}`);
                                lang = detail.language_preference || 'auto';
                                mode = detail.default_conversation_mode || 'auto';
                                adult = Boolean(detail.adult_intimacy_opt_in);
                              } catch {}
                              setEditUser({
                                id: u.id,
                                display_name: u.display_name,
                                email: u.email,
                                membership_tier: tierToCode(u.membership_tier),
                                status:
                                  u.status === 'pending_verification' || u.status === 'deactivated'
                                    ? u.status
                                    : 'active',
                                language_preference: lang,
                                default_conversation_mode: mode,
                                adult_intimacy_opt_in: adult,
                              });
                            }}
                            title="Edit user"
                            className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-champagne text-xs border border-white/10 inline-flex items-center gap-1"
                          >
                            <Pencil size={12} />
                            <span>Edit</span>
                          </button>

                          <button
                            onClick={() => openWalletModal(u)}
                            title="Credits & Ledger"
                            className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-emerald-300 text-xs border border-white/10 inline-flex items-center gap-1"
                          >
                            <Coins size={12} />
                            <span>Credits</span>
                          </button>

                          <button
                            onClick={() => setResetPwdUser({ id: u.id, email: u.email })}
                            title="Reset password"
                            className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-blush text-xs border border-white/10 inline-flex items-center gap-1"
                          >
                            <KeyRound size={12} />
                            <span>Password</span>
                          </button>

                          {!u.email_verified_at && (
                            <button
                              onClick={async () => {
                                setError(null);
                                setSuccess(null);
                                try {
                                  await adminFetch(`/users/${u.id}/send-verification`, { method: 'POST' });
                                  setSuccess(`Sent verification code to ${u.email}.`);
                                } catch (err: any) {
                                  setError(err?.message || 'Failed to send verification email.');
                                }
                              }}
                              title="Send verification OTP"
                              className="px-2 py-1 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 text-xs border border-amber-500/30 inline-flex items-center gap-1"
                            >
                              <CheckCircle size={12} />
                              <span>Send Verify</span>
                            </button>
                          )}
                          {isPending && (
                            <button
                              onClick={() => handleActivateUser(u)}
                              className="px-2 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 text-xs border border-emerald-500/30 inline-flex items-center gap-1"
                            >
                              <CheckCircle size={12} />
                              <span>Activate</span>
                            </button>
                          )}

                          {isActive ? (
                            <button
                              onClick={() => setActionUser({ id: u.id, email: u.email, action: 'suspend' })}
                              className="px-2 py-1 rounded-lg bg-rose/10 hover:bg-rose/20 text-rose text-xs border border-rose/30 inline-flex items-center gap-1"
                            >
                              <Ban size={12} />
                              <span>Suspend</span>
                            </button>
                          ) : !isPending ? (
                            <button
                              onClick={() => setActionUser({ id: u.id, email: u.email, action: 'restore' })}
                              className="px-2 py-1 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 text-xs border border-emerald-500/30 inline-flex items-center gap-1"
                            >
                              <RotateCcw size={12} />
                              <span>Restore</span>
                            </button>
                          ) : null}

                          <button
                            onClick={() => setDeleteTarget(u)}
                            title="Delete user"
                            className="px-2 py-1 rounded-lg bg-rose/10 hover:bg-rose/25 text-[#f2a6ad] text-xs border border-rose/30 inline-flex items-center gap-1"
                          >
                            <Trash2 size={12} />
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
        </>
      )}

      {/* Create User Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form
            onSubmit={handleCreateUser}
            className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Create Consumer User</h3>
              <button type="button" onClick={() => setShowCreateModal(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            <div className="space-y-3 text-xs">
              <label className="block text-lavender">
                Display Name
                <input
                  required
                  maxLength={30}
                  value={createForm.display_name}
                  onChange={(e) => setCreateForm({ ...createForm, display_name: e.target.value })}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <label className="block text-lavender">
                Email (User ID)
                <input
                  required
                  type="email"
                  maxLength={320}
                  value={createForm.email}
                  onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <label className="block text-lavender">
                Password (min 8 characters)
                <input
                  required
                  type="password"
                  minLength={8}
                  maxLength={128}
                  value={createForm.password}
                  onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <div className="block text-lavender">
                  <span>Membership Tier</span>
                  <AdminSelect
                    ariaLabel="Create user membership tier"
                    value={createForm.membership_tier}
                    onChange={(val) =>
                      setCreateForm({
                        ...createForm,
                        membership_tier: val as 'free' | 'premium' | 'premium_plus',
                      })
                    }
                    className="mt-1"
                    options={[
                      { value: 'free', label: 'Free' },
                      { value: 'premium', label: 'Premium' },
                      { value: 'premium_plus', label: 'Premium Plus' },
                    ]}
                  />
                </div>
                <div className="block text-lavender">
                  <span>Initial Status</span>
                  <AdminSelect
                    ariaLabel="Create user initial status"
                    value={createForm.status}
                    onChange={(val) =>
                      setCreateForm({
                        ...createForm,
                        status: val as 'active' | 'pending_verification' | 'deactivated',
                      })
                    }
                    className="mt-1"
                    options={[
                      { value: 'active', label: 'Active' },
                      { value: 'pending_verification', label: 'Pending Verification' },
                      { value: 'deactivated', label: 'Suspended' },
                    ]}
                  />
                </div>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={actionLoading}
                className="px-4 py-2 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                {actionLoading ? 'Creating…' : 'Create User'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Edit User Modal */}
      {editUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form
            onSubmit={handleUpdateUser}
            className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Edit User</h3>
              <button type="button" onClick={() => setEditUser(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            <div className="space-y-3 text-xs">
              <label className="block text-lavender">
                Display Name
                <input
                  required
                  maxLength={30}
                  value={editUser.display_name}
                  onChange={(e) => setEditUser({ ...editUser, display_name: e.target.value })}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <label className="block text-lavender">
                Email (User ID)
                <input
                  required
                  type="email"
                  maxLength={320}
                  value={editUser.email}
                  onChange={(e) => setEditUser({ ...editUser, email: e.target.value })}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <div className="block text-lavender">
                  <span>Membership Tier</span>
                  <AdminSelect
                    ariaLabel="Edit user membership tier"
                    value={editUser.membership_tier}
                    onChange={(val) =>
                      setEditUser({
                        ...editUser,
                        membership_tier: val as 'free' | 'premium' | 'premium_plus',
                      })
                    }
                    className="mt-1"
                    options={[
                      { value: 'free', label: 'Free' },
                      { value: 'premium', label: 'Premium' },
                      { value: 'premium_plus', label: 'Premium Plus' },
                    ]}
                  />
                </div>
                <div className="block text-lavender">
                  <span>Status</span>
                  <AdminSelect
                    ariaLabel="Edit user status"
                    value={editUser.status}
                    onChange={(val) =>
                      setEditUser({
                        ...editUser,
                        status: val as 'active' | 'pending_verification' | 'deactivated',
                      })
                    }
                    className="mt-1"
                    options={[
                      { value: 'active', label: 'Active' },
                      { value: 'pending_verification', label: 'Pending Verification' },
                      { value: 'deactivated', label: 'Suspended' },
                    ]}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="block text-lavender">
                  <span>Preferred Language</span>
                  <AdminSelect
                    ariaLabel="Preferred Language"
                    value={editUser.language_preference}
                    onChange={(val) => setEditUser({ ...editUser, language_preference: val })}
                    className="mt-1"
                    options={[
                      { value: 'auto', label: 'Auto' },
                      { value: 'hinglish', label: 'Hinglish' },
                      { value: 'english', label: 'English' },
                      { value: 'hindi', label: 'Hindi' },
                    ]}
                  />
                </div>
                <div className="block text-lavender">
                  <span>Default Mode</span>
                  <AdminSelect
                    ariaLabel="Default Mode"
                    value={editUser.default_conversation_mode}
                    onChange={(val) => setEditUser({ ...editUser, default_conversation_mode: val })}
                    className="mt-1"
                    options={[
                      { value: 'auto', label: 'Auto' },
                      { value: 'romantic', label: 'Romantic' },
                      { value: 'sensual_romance', label: 'Sensual Romance' },
                      { value: 'adult_intimacy', label: 'Adult Intimacy (18+)' },
                      { value: 'playful', label: 'Playful' },
                      { value: 'deep_connection', label: 'Deep Connection' },
                    ]}
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 text-lavender pt-1">
                <input
                  type="checkbox"
                  checked={editUser.adult_intimacy_opt_in}
                  onChange={(e) => setEditUser({ ...editUser, adult_intimacy_opt_in: e.target.checked })}
                  className="accent-[#C77D96]"
                />
                <span>Adult Intimacy (18+) Opt-In Enabled</span>
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditUser(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={actionLoading}
                className="px-4 py-2 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                {actionLoading ? 'Saving…' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Reset Password Modal */}
      {resetPwdUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form
            onSubmit={handleResetPassword}
            className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory">Reset User Password</h3>
                <p className="text-xs text-lavender">{resetPwdUser.email}</p>
              </div>
              <button type="button" onClick={() => setResetPwdUser(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            <div className="space-y-3 text-xs">
              <label className="block text-lavender">
                New Password (min 8 characters)
                <input
                  required
                  type="password"
                  minLength={8}
                  maxLength={128}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
              <label className="block text-lavender">
                Audit Reason
                <input
                  required
                  minLength={3}
                  value={resetReason}
                  onChange={(e) => setResetReason(e.target.value)}
                  className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                />
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setResetPwdUser(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={actionLoading || newPassword.length < 8}
                className="px-4 py-2 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold hover:brightness-110 disabled:opacity-50"
              >
                {actionLoading ? 'Resetting…' : 'Set Password'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Delete User Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-rose/20 text-rose">
                <Trash2 size={20} />
              </div>
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory">Delete User Account</h3>
                <p className="text-xs text-lavender">{deleteTarget.email}</p>
              </div>
            </div>
            <p className="text-xs text-lavender leading-relaxed">
              This permanently removes the user account, revokes all active sessions, and deletes associated conversations and preferences. This action cannot be undone.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={actionLoading}
                onClick={handleDeleteUser}
                className="px-4 py-2 rounded-xl bg-rose hover:bg-rose/90 text-xs font-semibold text-ivory disabled:opacity-50"
              >
                {actionLoading ? 'Deleting…' : 'Delete Permanently'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Wallet & Ledger Modal */}
      {walletModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory">Credits &amp; Ledger — {walletModal.user.display_name}</h3>
                <p className="text-xs text-lavender">{walletModal.user.email}</p>
              </div>
              <button onClick={() => setWalletModal(null)} className="text-lavender hover:text-ivory"><X size={18} /></button>
            </div>

            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl bg-[#130f1a] border border-white/10 p-3">
                <p className="text-lavender">Purchased / Bonus</p>
                <p className="mt-1 text-xl font-semibold text-champagne">{walletModal.balance}</p>
              </div>
              <div className="rounded-xl bg-[#130f1a] border border-white/10 p-3">
                <p className="text-lavender">Free Messages Left</p>
                <p className="mt-1 text-xl font-semibold text-ivory">{walletModal.freeRemaining} / {walletModal.freeLimit}</p>
              </div>
              <div className="rounded-xl bg-[#130f1a] border border-white/10 p-3">
                <p className="text-lavender">Subscription</p>
                <p className="mt-1 text-xl font-semibold text-blush">{walletModal.subPlan}</p>
              </div>
            </div>

            <form onSubmit={handleCreditAdjust} className="rounded-xl bg-[#130f1a] border border-white/10 p-4 space-y-3">
              <p className="text-xs font-medium text-ivory">Manual Credit Adjustment (Audit Logged)</p>
              <div className="grid gap-2 sm:grid-cols-[120px_1fr_auto]">
                <input
                  type="number"
                  required
                  value={adjustDelta}
                  onChange={(e) => setAdjustDelta(Number(e.target.value))}
                  placeholder="+/- credits"
                  className="rounded-xl bg-[#1d1527] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
                <input
                  type="text"
                  required
                  minLength={3}
                  value={adjustReason}
                  onChange={(e) => setAdjustReason(e.target.value)}
                  placeholder="Mandatory reason (e.g. Support compensation)"
                  className="rounded-xl bg-[#1d1527] border border-white/10 px-3 py-2 text-xs text-ivory"
                />
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold"
                >
                  Apply
                </button>
              </div>
            </form>

            <div className="space-y-2">
              <p className="text-xs font-medium text-lavender">Recent Ledger Entries ({walletModal.ledger.length})</p>
              <div className="max-h-60 overflow-y-auto rounded-xl border border-white/10 bg-[#130f1a]">
                <table className="w-full text-left text-[11px]">
                  <thead className="border-b border-white/10 text-lavender font-mono">
                    <tr>
                      <th className="p-2.5">Action</th>
                      <th className="p-2.5">Delta</th>
                      <th className="p-2.5">Balance</th>
                      <th className="p-2.5">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {walletModal.ledger.map((l) => (
                      <tr key={l.id}>
                        <td className="p-2.5 text-ivory">{l.action_type}</td>
                        <td className={`p-2.5 font-mono ${l.amount >= 0 ? 'text-emerald-300' : 'text-blush'}`}>{l.amount > 0 ? `+${l.amount}` : l.amount}</td>
                        <td className="p-2.5 font-mono text-champagne">{l.resulting_balance}</td>
                        <td className="p-2.5 text-lavender">{l.reason || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* User Detail Modal */}
      {selectedUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory">User 360° Telemetry</h3>
                <p className="text-[11px] text-lavender font-mono">{selectedUser.email}</p>
              </div>
              <button onClick={() => setSelectedUser(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-[#130f1a] border border-white/10">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span
                  className={`px-2 py-0.5 rounded-full font-mono text-[11px] ${
                    (selectedUser.risk_score ?? 0) >= 40
                      ? 'bg-rose/20 text-rose'
                      : (selectedUser.risk_score ?? 0) >= 20
                      ? 'bg-amber-500/20 text-amber-300'
                      : 'bg-emerald-500/20 text-emerald-300'
                  }`}
                >
                  Risk Score: {selectedUser.risk_score ?? 0}/100
                </span>
                {selectedUser.bonus_frozen && (
                  <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono text-[11px]">
                    Bonus Frozen
                  </span>
                )}
                <span className="px-2 py-0.5 rounded-full bg-white/5 text-ivory font-mono text-[11px]">
                  {selectedUser.credit_balance ?? 0} Credits
                </span>
                <span className="px-2 py-0.5 rounded-full bg-white/5 text-lavender font-mono text-[11px]">
                  {selectedUser.active_session_count ?? 0} Active Sessions
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleToggleBonusFreeze(selectedUser)}
                  className="px-2.5 py-1 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 text-[11px] font-medium border border-amber-500/30 disabled:opacity-50"
                >
                  {selectedUser.bonus_frozen ? 'Unfreeze Bonus' : 'Freeze Bonus'}
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleRevokeUserSessions(selectedUser)}
                  className="px-2.5 py-1 rounded-lg bg-rose/15 hover:bg-rose/25 text-rose text-[11px] font-medium border border-rose/30 disabled:opacity-50"
                >
                  Force Revoke Sessions
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Display Name</p>
                <p className="font-semibold text-ivory mt-0.5">{selectedUser.display_name}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Account Status</p>
                <p className="font-semibold text-ivory mt-0.5">{selectedUser.status}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Membership Plan</p>
                <p className="font-mono font-semibold text-champagne mt-0.5">{selectedUser.membership_tier}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Conversations</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.conversation_count} threads</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Messages Sent</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.message_count ?? 0}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Images Generated</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.generation_count ?? 0}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Favorites / Unlocks</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">
                  {selectedUser.favorite_count} / {selectedUser.unlocked_media_count}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Language / Mode</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">
                  {selectedUser.language_preference} · {selectedUser.default_conversation_mode}
                </p>
              </div>
            </div>

            {selectedUser.linked_accounts && selectedUser.linked_accounts.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-rose">
                  Linked Sibling Accounts ({selectedUser.linked_accounts.length})
                </h4>
                <div className="space-y-1.5">
                  {selectedUser.linked_accounts.map((la) => (
                    <div
                      key={la.id}
                      className="flex items-center justify-between p-2.5 rounded-xl bg-[#130f1a] border border-rose/20 text-xs"
                    >
                      <div>
                        <span className="font-medium text-ivory">{la.display_name}</span>
                        <span className="ml-2 font-mono text-[11px] text-lavender">{la.email}</span>
                        <span className="ml-2 text-[10px] font-mono text-rose">
                          ({la.match_reasons.join(', ')})
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleViewDetail(la.id)}
                        className="px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-[11px] text-ivory"
                      >
                        Inspect
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedUser.recent_security_events && selectedUser.recent_security_events.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-ivory">Recent Security &amp; Risk Events</h4>
                <div className="space-y-1 max-h-36 overflow-y-auto">
                  {selectedUser.recent_security_events.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex items-center justify-between p-2 rounded-lg bg-[#130f1a] border border-white/5 text-[11px] font-mono"
                    >
                      <span className="text-ivory">{ev.event_type}</span>
                      <span className="text-lavender">
                        +{ev.risk_delta} risk · {new Date(ev.created_at).toLocaleString('en-IN')}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedUser.recent_credit_ledger && selectedUser.recent_credit_ledger.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-ivory">Recent Credit Ledger</h4>
                <div className="space-y-1 max-h-36 overflow-y-auto">
                  {selectedUser.recent_credit_ledger.map((tx) => (
                    <div
                      key={tx.id}
                      className="flex items-center justify-between p-2 rounded-lg bg-[#130f1a] border border-white/5 text-[11px] font-mono"
                    >
                      <span className="text-ivory">
                        {tx.action_type} ({tx.source})
                      </span>
                      <span className={tx.amount >= 0 ? 'text-emerald-300' : 'text-rose'}>
                        {tx.amount >= 0 ? `+${tx.amount}` : tx.amount} → {tx.resulting_balance}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="p-3 rounded-xl bg-champagne/10 border border-champagne/20 text-[11px] text-champagne flex items-start gap-2">
              <Lock size={14} className="shrink-0 mt-0.5" />
              <span>User private memories, prompts, and conversational messages are encrypted and excluded from operator inspection.</span>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setSelectedUser(null)}
                className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs text-ivory font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Account Action Confirmation Modal */}
      {actionUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div
                className={`p-2.5 rounded-xl ${
                  actionUser.action === 'suspend'
                    ? 'bg-rose/20 text-rose'
                    : 'bg-emerald-500/20 text-emerald-300'
                }`}
              >
                <ShieldAlert size={20} />
              </div>
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory capitalize">
                  {actionUser.action} Account
                </h3>
                <p className="text-xs text-lavender">{actionUser.email}</p>
              </div>
            </div>

            <p className="text-xs text-lavender">
              {actionUser.action === 'suspend'
                ? 'Suspending this account immediately revokes all active consumer sessions and blocks subsequent logins.'
                : 'Restoring this account sets status back to active, permitting the user to log in.'}
            </p>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                Audit Reason (required)
              </label>
              <textarea
                required
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
                placeholder="Specify administrative reason for this action…"
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-3 text-xs text-ivory placeholder-lavender/40 focus:outline-none focus:border-blush h-20"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setActionUser(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={actionLoading || actionReason.trim().length < 3}
                onClick={executeAccountAction}
                className={`px-4 py-2 rounded-xl text-xs font-medium text-ivory disabled:opacity-50 ${
                  actionUser.action === 'suspend'
                    ? 'bg-rose hover:bg-rose/90'
                    : 'bg-emerald-600 hover:bg-emerald-500'
                }`}
              >
                {actionLoading ? 'Executing…' : `Confirm ${actionUser.action}`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
