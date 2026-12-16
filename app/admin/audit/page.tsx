'use client';

import React, { useEffect, useState } from 'react';
import { History, Search, Filter, RefreshCw, Eye, X, Shield } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface AuditLog {
  id: string;
  admin_user_id: string | null;
  admin_email: string;
  role: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, any>;
  ip_address: string | null;
  created_at: string;
}

export default function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState('');
  const [selectedLog, setSelectedLog] = useState<AuditLog | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchLogs = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (actionFilter) params.set('action', actionFilter);

    adminFetch<AuditLog[]>(`/audit-logs?${params.toString()}`)
      .then((res) => {
        setLogs(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch audit trail.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchLogs();
  }, [actionFilter]);

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Administrative Audit Trail"
        subtitle="Immutable log of all operator authentications, permissions reviews, catalog mutations, and account actions"
        action={
          <button
            onClick={fetchLogs}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/5 border border-white/10 text-xs text-lavender hover:text-ivory"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Refresh Logs</span>
          </button>
        }
      />

      <AdminAlertBanners error={error} onClearError={() => setError(null)} />

      {/* Filter Bar */}
      <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Filter size={14} className="text-lavender" />
          <select
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-1.5 text-xs text-ivory focus:outline-none focus:border-blush"
          >
            <option value="">All Action Types</option>
            <option value="login_success">login_success</option>
            <option value="login_failed">login_failed</option>
            <option value="logout">logout</option>
            <option value="user_suspend">user_suspend</option>
            <option value="user_restore">user_restore</option>
            <option value="media_create">media_create</option>
            <option value="media_publish">media_publish</option>
            <option value="release_create">release_create</option>
            <option value="release_publish">release_publish</option>
            <option value="plan_update">plan_update</option>
            <option value="knowledge_approve">knowledge_approve</option>
            <option value="knowledge_rights_review">knowledge_rights_review</option>
            <option value="reminder_retry">reminder_retry</option>
          </select>
        </div>
        <span className="text-xs font-mono text-lavender">{logs.length} entries loaded</span>
      </div>

      {/* Audit Log Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono text-[11px] border-b border-white/10">
              <tr>
                <th className="p-4">Timestamp</th>
                <th className="p-4">Action</th>
                <th className="p-4">Operator</th>
                <th className="p-4">Role</th>
                <th className="p-4">Resource</th>
                <th className="p-4">IP Address</th>
                <th className="p-4 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                    Loading audit trail…
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-lavender">
                    No audit records found matching criteria.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-white/5 transition-colors">
                    <td className="p-4 font-mono text-lavender/70 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString('en-IN', {
                        day: 'numeric',
                        month: 'short',
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </td>
                    <td className="p-4 font-mono font-semibold text-blush">{log.action}</td>
                    <td className="p-4 font-medium text-ivory">{log.admin_email}</td>
                    <td className="p-4">
                      <span className="font-mono text-[10px] uppercase text-champagne bg-champagne/10 px-2 py-0.5 rounded-full border border-champagne/20">
                        {log.role}
                      </span>
                    </td>
                    <td className="p-4 text-lavender font-mono">
                      {log.resource_type}{log.resource_id ? ` · ${log.resource_id}` : ''}
                    </td>
                    <td className="p-4 font-mono text-lavender/60">{log.ip_address || 'loopback'}</td>
                    <td className="p-4 text-right">
                      <button
                        onClick={() => setSelectedLog(log)}
                        className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-ivory text-xs border border-white/10 inline-flex items-center gap-1"
                      >
                        <Eye size={12} />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Inspect Modal */}
      {selectedLog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div>
                <h3 className="font-serif text-lg font-semibold text-ivory font-mono text-blush">
                  {selectedLog.action}
                </h3>
                <p className="text-xs text-lavender font-mono">Event ID: {selectedLog.id}</p>
              </div>
              <button onClick={() => setSelectedLog(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                  <span className="text-lavender text-[10px]">Administrator</span>
                  <p className="font-medium text-ivory mt-0.5 truncate">{selectedLog.admin_email}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-[#130f1a] border border-white/5">
                  <span className="text-lavender text-[10px]">Assigned Role</span>
                  <p className="font-mono text-champagne mt-0.5">{selectedLog.role}</p>
                </div>
              </div>

              <div>
                <span className="text-lavender text-xs uppercase tracking-wider block mb-1">Payload / Details JSON</span>
                <pre className="p-3 rounded-xl bg-[#130f1a] border border-white/10 text-[11px] font-mono text-ivory overflow-x-auto max-h-48">
                  {JSON.stringify(selectedLog.details, null, 2)}
                </pre>
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setSelectedLog(null)}
                className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs text-ivory font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
