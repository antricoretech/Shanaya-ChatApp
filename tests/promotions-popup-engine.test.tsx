import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import {
  PopupDisplayEngine,
  canShowPopupForFrequency,
  markPopupSeen,
  type EligiblePopup,
} from '../app/components/promotions/PopupDisplayEngine';

const pushMock = vi.fn();
vi.mock('next/navigation', () => ({
  usePathname: () => '/home',
  useRouter: () => ({ push: pushMock }),
}));

const samplePopup: EligiblePopup = {
  id: '11111111-1111-1111-1111-111111111111',
  offer_id: null,
  name: 'Launch',
  title: '15 Days of Free Access',
  description: 'Celebrate Shanaya launch.',
  cta_label: 'Explore Shanaya',
  cta_url: '/offers',
  secondary_cta_label: null,
  secondary_cta_url: null,
  close_label: 'Close',
  desktop_media_url: null,
  mobile_media_url: null,
  display_trigger: 'on_open',
  delay_seconds: 0,
  frequency: 'once_per_campaign',
  priority: 10,
};

describe('PopupDisplayEngine & frequency rules', () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it('enforces once_per_campaign, once_per_session, and daily frequency suppression', () => {
    expect(canShowPopupForFrequency(samplePopup)).toBe(true);
    markPopupSeen(samplePopup);
    expect(canShowPopupForFrequency(samplePopup)).toBe(false);

    const sessionPopup: EligiblePopup = { ...samplePopup, id: '22222222-2222-2222-2222-222222222222', frequency: 'once_per_session' };
    expect(canShowPopupForFrequency(sessionPopup)).toBe(true);
    markPopupSeen(sessionPopup);
    expect(canShowPopupForFrequency(sessionPopup)).toBe(false);

    const dailyPopup: EligiblePopup = { ...samplePopup, id: '33333333-3333-3333-3333-333333333333', frequency: 'daily' };
    expect(canShowPopupForFrequency(dailyPopup)).toBe(true);
    markPopupSeen(dailyPopup);
    expect(canShowPopupForFrequency(dailyPopup)).toBe(false);
  });

  it('renders only one highest-priority popup and dismisses cleanly on Close', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({
        enabled: true,
        items: [
          samplePopup,
          { ...samplePopup, id: '44444444-4444-4444-4444-444444444444', title: 'Second Popup', priority: 50 },
        ],
      }),
    } as Response);

    render(<PopupDisplayEngine />);
    await waitFor(() => expect(screen.getByRole('dialog')).toBeInTheDocument());
    expect(screen.getByText('15 Days of Free Access')).toBeInTheDocument();
    expect(screen.queryByText('Second Popup')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(canShowPopupForFrequency(samplePopup)).toBe(false);
  });

  it('fails gracefully when promotion service is unavailable', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('network_down'));
    render(<PopupDisplayEngine />);
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });
});
