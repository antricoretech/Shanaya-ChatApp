'use client';

import React, { useEffect, useState } from 'react';
import { Users, Search, Filter, ShieldAlert, CheckCircle, Ban, RotateCcw, Eye, X, Lock } from 'lucide-react';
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
}

export default function AdminUsersPage() {
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedUser, setSelectedUser] = useState<UserDetail | null>(null);
  const [actionUser, setActionUser] = useState<{ id: string; email: string; action: 'suspend' | 'restore' } | null>(null);
  const [actionReason, setActionReason] = useState('');
  const [actionLoading, setActionLoading] = useState(false);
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
        body: JSON.stringify({ reason: actionReason || `Admin ${actionUser.action} action performed.` }),
      });
      setSuccess(`User account ${actionUser.email} successfully ${actionUser.action === 'suspend' ? 'suspended' : 'restored'}.`);
      setActionUser(null);
      setActionReason('');
      fetchUsers();
    } catch (err: any) {
      setError(err.message || `Failed to ${actionUser.action} user account.`);
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Consumer User Directory"
        subtitle="Audit registered accounts, membership statuses, and account suspension workflows"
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

      {/* Search and Filter Bar */}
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

        <div className="flex items-center gap-2 w-full sm:w-auto">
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
                  const isSuspended = u.status === 'deactivated' || u.status === 'deletion_pending';

                  return (
                    <tr key={u.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="font-medium text-ivory">{u.display_name}</div>
                        <div className="text-[11px] text-lavender font-mono">{u.email}</div>
                      </td>
                      <td className="p-4">
                        <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                          isActive
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                            : isSuspended
                            ? 'bg-rose/20 text-rose border border-rose/30'
                            : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                        }`}>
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
                        {new Date(u.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
                      </td>
                      <td className="p-4 text-right space-x-2">
                        <button
                          onClick={() => handleViewDetail(u.id)}
                          className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-ivory text-xs border border-white/10 inline-flex items-center gap-1"
                        >
                          <Eye size={12} />
                          <span>Details</span>
                        </button>

                        {isActive ? (
                          <button
                            onClick={() => setActionUser({ id: u.id, email: u.email, action: 'suspend' })}
                            className="px-2.5 py-1 rounded-lg bg-rose/10 hover:bg-rose/20 text-rose text-xs border border-rose/30 inline-flex items-center gap-1"
                          >
                            <Ban size={12} />
                            <span>Suspend</span>
                          </button>
                        ) : (
                          <button
                            onClick={() => setActionUser({ id: u.id, email: u.email, action: 'restore' })}
                            className="px-2.5 py-1 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 text-xs border border-emerald-500/30 inline-flex items-center gap-1"
                          >
                            <RotateCcw size={12} />
                            <span>Restore</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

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
              <div className={`p-2.5 rounded-xl ${actionUser.action === 'suspend' ? 'bg-rose/20 text-rose' : 'bg-emerald-500/20 text-emerald-300'}`}>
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
                  actionUser.action === 'suspend' ? 'bg-rose hover:bg-rose/90' : 'bg-emerald-600 hover:bg-emerald-500'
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
