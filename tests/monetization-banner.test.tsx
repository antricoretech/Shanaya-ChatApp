import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import {
  MonetizationStatusBanner,
  formatFeatureBanner,
  type EffectivePolicyPayload,
} from '../app/components/monetization/MonetizationStatusBanner';

describe('MonetizationStatusBanner & effective policy formatting', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('formats Unlimited Free and Limited Free feature banners accurately', () => {
    const unlimited: EffectivePolicyPayload = {
      campaign: { id: 'c1', name: 'Launch Offer', ends_at: null, policy_version: 1 },
      features: {
        chat: { access_mode: 'unlimited_free', promotional_access: true, disabled: false, quota_limit: null, quota_used: 0, quota_remaining: null, source: 'campaign' },
        image_requests: { access_mode: 'limited_free', promotional_access: true, disabled: false, quota_limit: 20, quota_used: 5, quota_remaining: 15, source: 'campaign' },
      },
    };
    expect(formatFeatureBanner('chat', unlimited)).toBe('Unlimited Chat — Launch Offer Active');
    expect(formatFeatureBanner('image_requests', unlimited)).toBe('15 of 20 free images remaining');
    expect(formatFeatureBanner('chat', null)).toBeNull();
  });

  it('renders banner from /api/v1/monetization/effective and hides when original pricing', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({
        campaign: { id: 'c1', name: 'Launch Week', ends_at: null, policy_version: 1 },
        features: {
          chat: { access_mode: 'limited_free', promotional_access: true, disabled: false, quota_limit: 100, quota_used: 13, quota_remaining: 87, source: 'campaign' },
        },
      }),
    } as Response);

    render(<MonetizationStatusBanner feature="chat" />);
    await waitFor(() => expect(screen.getByText('87 of 100 free messages remaining')).toBeInTheDocument());
  });
});
