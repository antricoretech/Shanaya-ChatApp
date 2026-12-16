'use client';

import React, { useEffect, useState } from 'react';
import { CreditCard, Save, RefreshCw, Sparkles, Image as ImageIcon, Video, CheckCircle, X } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface Plan {
  key: string;
  name: string;
  price_inr: number;
  photos_per_month: number;
  videos_per_month: number;
  perks: string[];
}

export default function AdminMembershipPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);
  const [editPlan, setEditPlan] = useState<Plan | null>(null);
  const [priceInr, setPriceInr] = useState(0);
  const [photos, setPhotos] = useState(0);
  const [videos, setVideos] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchPlans = () => {
    setLoading(true);
    adminFetch<{ simulator_enabled: boolean; plans: Plan[] }>('/membership/plans')
      .then((res) => {
        setPlans(res.plans);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch membership plans.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchPlans();
  }, []);

  const openEditModal = (p: Plan) => {
    setEditPlan(p);
    setPriceInr(p.price_inr);
    setPhotos(p.photos_per_month);
    setVideos(p.videos_per_month);
  };

  const handleSavePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editPlan) return;
    setSaving(true);
    setError(null);
    setSuccess(null);

    try {
      await adminFetch(`/membership/plans/${editPlan.key}`, {
        method: 'PUT',
        body: JSON.stringify({
          price_inr: Number(priceInr),
          photos: Number(photos),
          videos: Number(videos),
        }),
      });
      setSuccess(`Plan '${editPlan.name}' quotas and pricing successfully updated.`);
      setEditPlan(null);
      fetchPlans();
    } catch (err: any) {
      setError(err.message || `Failed to update plan ${editPlan.key}.`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Membership & Entitlements"
        subtitle="Configure monthly asset unlock limits, display pricing, and simulated subscription tiers"
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Simulator Banner */}
      <div className="p-4 rounded-xl bg-[#1d1527] border border-champagne/30 text-xs text-lavender flex items-start gap-3">
        <Sparkles size={18} className="text-champagne shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold text-ivory">Local Billing Simulator Active</p>
          <p className="mt-0.5 text-lavender/80">
            Subscription changes and tier upgrades are handled by the local simulator. Real payment gateway webhooks (Razorpay / Stripe) remain unconfigured until public production deployment.
          </p>
        </div>
      </div>

      {/* Plan Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {loading ? (
          <div className="col-span-3 p-12 text-center text-lavender">
            <RefreshCw className="animate-spin inline-block mr-2" size={18} />
            Loading plan configurations…
          </div>
        ) : (
          plans.map((p) => (
            <div key={p.key} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 flex flex-col justify-between shadow-xl">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-serif text-lg font-bold text-ivory">{p.name}</span>
                  <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-white/5 border border-white/10 text-lavender">
                    {p.key}
                  </span>
                </div>

                <div className="my-4">
                  <div className="text-2xl font-serif font-bold text-champagne">
                    ₹{p.price_inr.toLocaleString('en-IN')} <span className="text-xs font-sans text-lavender font-normal">/ month</span>
                  </div>
                </div>

                <div className="space-y-2 py-3 border-y border-white/5 text-xs text-lavender">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <ImageIcon size={14} className="text-blush" />
                      <span>Photos Quota:</span>
                    </span>
                    <span className="font-mono font-semibold text-ivory">{p.photos_per_month} / mo</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <Video size={14} className="text-purple-400" />
                      <span>Videos Quota:</span>
                    </span>
                    <span className="font-mono font-semibold text-ivory">{p.videos_per_month} / mo</span>
                  </div>
                </div>

                <div className="mt-4">
                  <p className="text-[11px] font-semibold text-lavender uppercase tracking-wider mb-2">Entitled Perks</p>
                  <ul className="space-y-1.5 text-xs text-lavender/80">
                    {p.perks.map((perk, i) => (
                      <li key={i} className="flex items-center gap-1.5">
                        <CheckCircle size={12} className="text-emerald-400 shrink-0" />
                        <span>{perk}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <button
                onClick={() => openEditModal(p)}
                className="mt-6 w-full py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-medium text-ivory transition-colors"
              >
                Configure Quotas & Price
              </button>
            </div>
          ))
        )}
      </div>

      {/* Edit Modal */}
      {editPlan && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleSavePlan} className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Configure {editPlan.name}</h3>
              <button type="button" onClick={() => setEditPlan(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                Display Price (INR)
              </label>
              <input
                type="number"
                min="0"
                max="100000"
                value={priceInr}
                onChange={(e) => setPriceInr(Number(e.target.value))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory font-mono focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                Monthly Photo Unlock Quota
              </label>
              <input
                type="number"
                min="0"
                max="1000"
                value={photos}
                onChange={(e) => setPhotos(Number(e.target.value))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory font-mono focus:outline-none focus:border-blush"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1">
                Monthly Video Unlock Quota
              </label>
              <input
                type="number"
                min="0"
                max="1000"
                value={videos}
                onChange={(e) => setVideos(Number(e.target.value))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory font-mono focus:outline-none focus:border-blush"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditPlan(null)}
                className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-lavender"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-medium text-ivory flex items-center gap-1.5"
              >
                {saving ? (
                  <>
                    <RefreshCw size={14} className="animate-spin" />
                    <span>Saving…</span>
                  </>
                ) : (
                  <>
                    <Save size={14} />
                    <span>Save Changes</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
