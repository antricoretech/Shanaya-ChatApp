'use client';

import React, { useEffect, useState } from 'react';
import { Sparkles } from 'lucide-react';

export interface FeaturePolicy {
  access_mode: 'original' | 'unlimited_free' | 'limited_free' | 'disabled';
  promotional_access: boolean;
  disabled: boolean;
  quota_limit: number | null;
  quota_used: number;
  quota_remaining: number | null;
  source: string;
}

export interface EffectivePolicyPayload {
  campaign: {
    id: string;
    name: string;
    ends_at: string | null;
    policy_version: number;
  } | null;
  features: Record<string, FeaturePolicy>;
}

export function formatFeatureBanner(
  feature: 'chat' | 'image_requests' | 'moments_photos' | 'moments_videos' | 'content_packs',
  policy: EffectivePolicyPayload | null,
): string | null {
  if (!policy?.campaign) return null;
  const f = policy.features?.[feature];
  if (!f || !f.promotional_access) return null;
  if (f.access_mode === 'unlimited_free') {
    if (feature === 'chat') return `Unlimited Chat — ${policy.campaign.name} Active`;
    if (feature === 'image_requests') return `Image requests are free during ${policy.campaign.name}`;
    return `Free access active — ${policy.campaign.name}`;
  }
  if (f.access_mode === 'limited_free' && f.quota_limit !== null && f.quota_remaining !== null) {
    const unit = feature === 'chat' ? 'messages' : feature === 'image_requests' ? 'images' : 'items';
    return `${f.quota_remaining} of ${f.quota_limit} free ${unit} remaining`;
  }
  return null;
}

export function MonetizationStatusBanner({
  feature,
}: {
  feature: 'chat' | 'image_requests' | 'moments_photos' | 'moments_videos' | 'content_packs';
}) {
  const [policy, setPolicy] = useState<EffectivePolicyPayload | null>(null);

  useEffect(() => {
    let active = true;
    void fetch('/api/v1/monetization/effective', { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (active && d) setPolicy(d); })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  const text = formatFeatureBanner(feature, policy);
  if (!text) return null;

  return (
    <div className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent)]/30 bg-[var(--accent)]/10 px-3 py-1 text-[11px] font-medium text-[var(--accent)]">
      <Sparkles size={12} /> <span>{text}</span>
    </div>
  );
}
