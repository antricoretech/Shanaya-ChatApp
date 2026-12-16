'use client';

import React, { useEffect, useState } from 'react';
import { KeyRound, Plus, ShieldAlert, ShieldCheck, UserCheck, UserX } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface OperatorItem {
  id: string;
  email: string;
  display_name: string;
  role: 'super_admin' | 'content_editor' | 'support_operator' | 'auditor';
  status: 'active' | 'suspended' | 'pending_mfa';
  mfa_enabled: boolean;
  failed_login_attempts: number;
  last_login_at: string | null;
  created_at: string | null;
}

export default function AdminOperatorsPage() {
  const [operators, setOperators] = useState<OperatorItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    email: '',
    display_name: '',
    password: '',
    role: 'content_editor' as OperatorItem['role'],
  });
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadOperators = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<{ items: OperatorItem[] }>('/operators');
      setOperators(res.items || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load operators.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOperators();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ item: OperatorItem }>('/operators', {
        method: 'POST',
        body: JSON.stringify(form),
      });
      setOperators((prev) => [...prev, res.item]);
      setForm({ email: '', display_name: '', password: '', role: 'content_editor' });
      setShowCreate(false);
      setSuccess(`Created operator '${res.item.email}' (${res.item.role}).`);
    } catch (e: any) {
      setError(e?.message || 'Failed to create operator.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async (op: OperatorItem) => {
    const nextStatus = op.status === 'active' ? 'suspended' : 'active';
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ item: OperatorItem }>(`/operators/${op.id}/status`, {
        method: 'POST',
        body: JSON.stringify({ status: nextStatus }),
      });
      setOperators((prev) => prev.map((o) => (o.id === res.item.id ? res.item : o)));
      setSuccess(`Operator '${op.email}' is now ${res.item.status}.`);
    } catch (e: any) {
      setError(e?.message || 'Failed to update operator status.');
    }
  };

  const handleResetMfa = async (op: OperatorItem) => {
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ item: OperatorItem }>(`/operators/${op.id}/reset-mfa`, {
        method: 'POST',
      });
      setOperators((prev) => prev.map((o) => (o.id === res.item.id ? res.item : o)));
      setSuccess(`Reset MFA for '${op.email}'.`);
    } catch (e: any) {
      setError(e?.message || 'Failed to reset MFA.');
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Operators & MFA Management"
        subtitle="Create admin accounts, assign RBAC roles, suspend access, or reset TOTP MFA."
        action={
          <button
            type="button"
            onClick={() => setShowCreate((v) => !v)}
            className="flex items-center gap-2 rounded-xl bg-rose px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90"
          >
            <Plus size={14} /> Add Operator
          </button>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {showCreate && (
        <form onSubmit={handleCreate} className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">New Operator Account</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-xs text-ivory">Username / Email</label>
              <input
                type="text"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="editor@shanaya.local"
                className="mt-1 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="text-xs text-ivory">Display Name</label>
              <input
                type="text"
                required
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                placeholder="Content Editor"
                className="mt-1 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="text-xs text-ivory">Password</label>
              <input
                type="password"
                required
                minLength={4}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="mt-1 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="text-xs text-ivory">Role</label>
              <select
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value as OperatorItem['role'] })}
                className="mt-1 w-full rounded-xl border border-white/10 bg-[#130f1a] px-3 py-2 text-xs text-ivory"
              >
                <option value="super_admin">Super Admin</option>
                <option value="content_editor">Content Editor</option>
                <option value="support_operator">Support Operator</option>
                <option value="auditor">Auditor</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-xl border border-white/10 px-4 py-2 text-xs text-lavender"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-rose px-4 py-2 text-xs font-semibold text-white"
            >
              {saving ? 'Creating…' : 'Create Operator'}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading operators…
        </div>
      ) : (
        <div className="space-y-3">
          {operators.map((op) => (
            <div
              key={op.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-white/10 bg-[#1a1523] p-4"
            >
              <div className="flex items-start gap-3">
                <div className="rounded-xl bg-rose/15 p-2.5 text-blush">
                  <ShieldCheck size={18} />
                </div>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-ivory">{op.display_name}</p>
                    <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] uppercase text-champagne">
                      {op.role.replace('_', ' ')}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] uppercase ${
                        op.status === 'active'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-rose/15 text-blush'
                      }`}
                    >
                      {op.status}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] ${
                        op.mfa_enabled ? 'bg-emerald-500/15 text-emerald-300' : 'bg-white/5 text-lavender'
                      }`}
                    >
                      {op.mfa_enabled ? 'MFA Enabled' : 'MFA Off'}
                    </span>
                  </div>
                  <p className="text-xs text-lavender mt-0.5">{op.email}</p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {op.mfa_enabled && (
                  <button
                    type="button"
                    onClick={() => handleResetMfa(op)}
                    className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-ivory hover:bg-white/10"
                  >
                    <KeyRound size={12} /> Reset MFA
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleToggleStatus(op)}
                  className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-ivory hover:bg-white/10"
                >
                  {op.status === 'active' ? (
                    <>
                      <UserX size={12} className="text-rose" /> Suspend
                    </>
                  ) : (
                    <>
                      <UserCheck size={12} className="text-emerald-300" /> Activate
                    </>
                  )}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
