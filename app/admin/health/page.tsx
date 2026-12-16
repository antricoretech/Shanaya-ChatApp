'use client';

import React, { useEffect, useState } from 'react';
import { Server, CheckCircle2, AlertTriangle, XCircle, Clock, RefreshCw, Cpu, Database, HardDrive, Mail, Bot } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface ServiceHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unavailable' | 'disabled' | 'not_configured';
  details: string;
  latency_ms?: number;
}

export default function AdminHealthPage() {
  const [services, setServices] = useState<ServiceHealth[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHealth = () => {
    setLoading(true);
    adminFetch<ServiceHealth[]>('/system/health')
      .then((res) => {
        setServices(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to probe system health.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchHealth();
  }, []);

  const getServiceIcon = (name: string) => {
    if (name.includes('PostgreSQL')) return Database;
    if (name.includes('Redis')) return HardDrive;
    if (name.includes('Mailpit')) return Mail;
    if (name.includes('LM Studio') || name.includes('Qwen')) return Bot;
    return Server;
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="System Infrastructure Health"
        subtitle="Real-time latency, readiness probes, and local process diagnostics"
        action={
          <button
            onClick={fetchHealth}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/5 border border-white/10 text-xs text-lavender hover:text-ivory"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Rerun Probes</span>
          </button>
        }
      />

      <AdminAlertBanners error={error} onClearError={() => setError(null)} />

      {/* Services Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {loading ? (
          <div className="col-span-2 p-12 text-center text-lavender">
            <RefreshCw className="animate-spin inline-block mr-2" size={18} />
            Executing local loopback health probes…
          </div>
        ) : (
          services.map((svc) => {
            const Icon = getServiceIcon(svc.name);
            const isOk = svc.status === 'healthy';
            const isDegraded = svc.status === 'degraded';
            const isDisabled = svc.status === 'disabled' || svc.status === 'not_configured';

            return (
              <div
                key={svc.name}
                className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col justify-between shadow-xl"
              >
                <div>
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-blush">
                        <Icon size={20} />
                      </div>
                      <div>
                        <h3 className="font-semibold text-sm text-ivory">{svc.name}</h3>
                        <p className="text-xs text-lavender mt-0.5">{svc.details}</p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {isOk ? (
                        <span className="flex items-center gap-1 text-[11px] font-mono font-medium text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded-full border border-emerald-500/20">
                          <CheckCircle2 size={12} />
                          <span>HEALTHY</span>
                        </span>
                      ) : isDegraded ? (
                        <span className="flex items-center gap-1 text-[11px] font-mono font-medium text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-full border border-amber-500/20">
                          <AlertTriangle size={12} />
                          <span>DEGRADED</span>
                        </span>
                      ) : isDisabled ? (
                        <span className="flex items-center gap-1 text-[11px] font-mono font-medium text-lavender/70 bg-white/5 px-2 py-0.5 rounded-full border border-white/10">
                          <Clock size={12} />
                          <span>DISABLED</span>
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-[11px] font-mono font-medium text-rose bg-rose/10 px-2 py-0.5 rounded-full border border-rose/20">
                          <XCircle size={12} />
                          <span>UNAVAILABLE</span>
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-white/5 flex items-center justify-between text-xs text-lavender">
                  <span className="text-[11px] font-mono">Response Latency</span>
                  <span className="font-mono font-semibold text-ivory">
                    {svc.latency_ms !== undefined ? `${svc.latency_ms} ms` : 'N/A'}
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Accepted Model Profile Specs */}
      <div className="p-6 rounded-2xl bg-[#1d1527] border border-white/10 space-y-4">
        <div className="flex items-center gap-2">
          <Bot size={18} className="text-champagne" />
          <h2 className="font-serif text-lg font-semibold text-ivory">AI Companion Inference Profile</h2>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
            <span className="text-lavender text-[10px]">Model Key</span>
            <p className="font-mono font-semibold text-champagne mt-0.5">shanaya-qwen3-14b</p>
          </div>
          <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
            <span className="text-lavender text-[10px]">Quantization / Artifact</span>
            <p className="font-mono text-ivory mt-0.5">Q4_K_M (9.0 GB GGUF)</p>
          </div>
          <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
            <span className="text-lavender text-[10px]">Context Window</span>
            <p className="font-mono font-semibold text-ivory mt-0.5">8,192 tokens</p>
          </div>
          <div className="p-3 rounded-xl bg-[#130f1a] border border-white/5">
            <span className="text-lavender text-[10px]">Generation Mode</span>
            <p className="font-mono font-semibold text-emerald-400 mt-0.5">Non-Thinking (reasoning: none)</p>
          </div>
        </div>
      </div>
    </div>
  );
}
