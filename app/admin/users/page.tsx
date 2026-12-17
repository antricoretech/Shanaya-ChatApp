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
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface UserSummary {
  id: string;
  email: string;
  display_name: string;
  status: string;
  email_verified_at: string | null;
  membership_tier: string;
  created_at: string;
  updated_at: string;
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
}

function tierToCode(tierLabel: string): 'free' | 'premium' | 'premium_plus' {
  const lower = tierLabel.toLowerCase();
  if (lower.includes('plus')) return 'premium_plus';
  if (lower.includes('premium')) return 'premium';
  return 'free';
}

export default function AdminUsersPage() {
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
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

    adminFetch<UserSummary[]>(`/users?${params.toString()}`)
      .then((res) => {
        setUsers(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to load user directory.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchUsers();
  }, [statusFilter]);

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

      {/* Search, Filter & Create Bar */}
      <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col sm:flex-row gap-3 items-center justify-between">
        <form onSubmit={handleSearchSubmit} className="flex-1 w-full sm:max-w-md relative">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by email or display name…"
            className="w-full rounded-xl bg-[#130f1a] border border-white/10 pl-9 pr-4 py-2 text-xs text-ivory placeholder-lavender/40 focus:outline-none focus:border-blush"
          />
          <Search size={14} className="absolute left-3 top-2.5 text-lavender" />
        </form>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto justify-end">
          <Filter size={14} className="text-lavender shrink-0" />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory focus:outline-none focus:border-blush"
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="pending_verification">Pending Verification</option>
            <option value="deactivated">Suspended / Deactivated</option>
          </select>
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
                <th className="p-4">Email Verified</th>
                <th className="p-4">Created Date</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
                    Loading consumer user directory…
                  </td>
                </tr>
              ) : users.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-lavender">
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
                <label className="block text-lavender">
                  Membership Tier
                  <select
                    value={createForm.membership_tier}
                    onChange={(e) =>
                      setCreateForm({
                        ...createForm,
                        membership_tier: e.target.value as 'free' | 'premium' | 'premium_plus',
                      })
                    }
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="free">Free</option>
                    <option value="premium">Premium</option>
                    <option value="premium_plus">Premium Plus</option>
                  </select>
                </label>
                <label className="block text-lavender">
                  Initial Status
                  <select
                    value={createForm.status}
                    onChange={(e) =>
                      setCreateForm({
                        ...createForm,
                        status: e.target.value as 'active' | 'pending_verification' | 'deactivated',
                      })
                    }
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="active">Active</option>
                    <option value="pending_verification">Pending Verification</option>
                    <option value="deactivated">Suspended</option>
                  </select>
                </label>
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
                <label className="block text-lavender">
                  Membership Tier
                  <select
                    value={editUser.membership_tier}
                    onChange={(e) =>
                      setEditUser({
                        ...editUser,
                        membership_tier: e.target.value as 'free' | 'premium' | 'premium_plus',
                      })
                    }
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="free">Free</option>
                    <option value="premium">Premium</option>
                    <option value="premium_plus">Premium Plus</option>
                  </select>
                </label>
                <label className="block text-lavender">
                  Status
                  <select
                    value={editUser.status}
                    onChange={(e) =>
                      setEditUser({
                        ...editUser,
                        status: e.target.value as 'active' | 'pending_verification' | 'deactivated',
                      })
                    }
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="active">Active</option>
                    <option value="pending_verification">Pending Verification</option>
                    <option value="deactivated">Suspended</option>
                  </select>
                </label>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <label className="block text-lavender">
                  Preferred Language
                  <select
                    value={editUser.language_preference}
                    onChange={(e) => setEditUser({ ...editUser, language_preference: e.target.value })}
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="auto">Auto</option>
                    <option value="hinglish">Hinglish</option>
                    <option value="english">English</option>
                    <option value="hindi">Hindi</option>
                  </select>
                </label>
                <label className="block text-lavender">
                  Default Mode
                  <select
                    value={editUser.default_conversation_mode}
                    onChange={(e) => setEditUser({ ...editUser, default_conversation_mode: e.target.value })}
                    className="mt-1 w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-ivory focus:outline-none focus:border-blush"
                  >
                    <option value="auto">Auto</option>
                    <option value="romantic">Romantic</option>
                    <option value="sensual_romance">Sensual Romance</option>
                    <option value="adult_intimacy">Adult Intimacy (18+)</option>
                    <option value="playful">Playful</option>
                    <option value="deep_connection">Deep Connection</option>
                  </select>
                </label>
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
          <div className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Account Telemetry</h3>
              <button onClick={() => setSelectedUser(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Display Name</p>
                <p className="font-semibold text-ivory mt-0.5">{selectedUser.display_name}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Account Status</p>
                <p className="font-semibold text-ivory mt-0.5">{selectedUser.status}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5 col-span-2">
                <p className="text-lavender text-[11px]">Normalized Email</p>
                <p className="font-mono text-ivory mt-0.5">{selectedUser.email}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Membership Plan</p>
                <p className="font-mono font-semibold text-champagne mt-0.5">{selectedUser.membership_tier}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Conversations Total</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.conversation_count} threads</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Favorites Saved</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.favorite_count} items</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Media Assets Unlocked</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">{selectedUser.unlocked_media_count} assets</p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">Language / Mode</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">
                  {selectedUser.language_preference} · {selectedUser.default_conversation_mode}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
                <p className="text-lavender text-[11px]">18+ Opt-In / Alerts</p>
                <p className="font-mono font-semibold text-ivory mt-0.5">
                  {selectedUser.adult_intimacy_opt_in ? '18+ Enabled' : 'Standard'} · {selectedUser.release_notifications ? 'Alerts On' : 'Alerts Off'}
                </p>
              </div>
            </div>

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
