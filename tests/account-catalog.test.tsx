import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

const mocks = vi.hoisted(() => {
  const request = vi.fn();
  return { request, transport: { request }, user: { id: 'account-1', display_name: 'Test Friend' } };
});
vi.mock('../lib/auth-context', () => ({ useAuth: () => ({ user: mocks.user, transport: mocks.transport }) }));

import { AccountHome } from '../app/components/account/AccountHome';
import { AccountMediaGallery } from '../app/components/account/AccountMediaGallery';
import { AccountDiscover } from '../app/components/account/AccountDiscover';
import { AccountMembership } from '../app/components/account/AccountMembership';

afterEach(() => cleanup());
beforeEach(() => { window.localStorage.clear(); mocks.request.mockReset(); });

describe('account-backed product screens', () => {
  it('shows dashboard API data without browser demo plan or quota values', async () => {
    mocks.request.mockImplementation(async path => path === '/dashboard'
      ? { recent_conversations: [], upcoming_releases: [], featured_media: [] }
      : { recorded_plan: 'free', plan: { name: 'Free' }, status: 'active', payment_status: 'not_required',
          current_period_start: '2026-11-14T00:00:00Z', current_period_end: '2026-12-14T00:00:00Z',
          cancel_at_period_end: false, usage: { photos_used: 0, videos_used: 0, photos_limit: 3, videos_limit: 1 },
          billing_simulator_enabled: true });
    render(<AccountHome/>);
    expect(await screen.findByText('Free · active')).toBeInTheDocument();
    expect(screen.getByText('Photos 0/3 · Videos 0/1')).toBeInTheDocument();
    for (const [label, id] of [['Romantic Noir', 'romance'], ['Surprise me', 'surprise'], ['Late-night talk', 'late-night'], ['Whisper Sweet', 'whisper']]) {
      expect(screen.getByRole('link', { name: new RegExp(label) })).toHaveAttribute('href', `/chat?starter=${id}`);
    }
    expect(screen.queryByText(/PHOTO CREDITS LEFT/i)).not.toBeInTheDocument();
    expect(window.localStorage.length).toBe(0);
  });

  it('links each featured account Moment directly to its detail in the gallery', async () => {
    const record = { id: '00000000-0000-4000-8000-000000000021', title: 'Rose Garden', kind: 'photo', collection: 'Daily Moments', required_plan: 'Free', category: 'Daily Moments', description: 'Synthetic preview.', duration: null, image_url: '/api/v1/media/asset?variant=preview', is_unlocked: false, synthetic: true };
    mocks.request.mockImplementation(async (path: string) => path === '/dashboard'
      ? { recent_conversations: [], upcoming_releases: [], featured_media: [record] }
      : { recorded_plan: 'free', plan: { name: 'Free' }, status: 'active', payment_status: 'not_required',
          current_period_start: '2026-11-14T00:00:00Z', current_period_end: '2026-12-14T00:00:00Z',
          cancel_at_period_end: false, usage: { photos_used: 0, videos_used: 0, photos_limit: 3, videos_limit: 1 },
          billing_simulator_enabled: false });
    render(<AccountHome/>);
    expect(await screen.findByRole('link', { name: /Rose Garden/ })).toHaveAttribute('href', `/moments?media=${record.id}`);
  });

  it('loads and changes favourites through the account API', async () => {
    const record = { id: '00000000-0000-4000-8000-000000000001', title: 'Rose Garden', kind: 'photo', collection: 'Daily Moments', required_plan: 'Free', category: 'Daily Moments', description: 'Synthetic preview.', duration: null, image_url: '/api/v1/media/item/asset?variant=preview', is_favorite: false, is_unlocked: false, synthetic: true };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string; body?: unknown }) => {
      if (path === '/media') return [record];
      if (path.endsWith('/favorite') && options?.method === 'POST') return undefined;
      return [];
    });
    const user = userEvent.setup();
    render(<AccountMediaGallery/>);
    await user.click(await screen.findByRole('button', { name: 'Add favourite' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith(`/media/${record.id}/favorite`, { method: 'POST' }));
    expect(await screen.findByRole('button', { name: 'Remove favourite' })).toHaveAttribute('aria-pressed', 'true');
    expect(window.localStorage.length).toBe(0);
  });

  it('opens a requested featured Moment after the account gallery loads', async () => {
    const record = { id: '00000000-0000-4000-8000-000000000022', title: 'Rose Garden', kind: 'photo', collection: 'Daily Moments', required_plan: 'Free', category: 'Daily Moments', description: 'Synthetic preview.', duration: null, image_url: '/api/v1/media/asset?variant=preview', is_favorite: false, is_unlocked: false, synthetic: true };
    mocks.request.mockImplementation(async (path: string) => path === '/media' ? [record] : []);
    window.history.replaceState({}, '', `/moments?media=${record.id}`);
    render(<AccountMediaGallery/>);
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveTextContent('Rose Garden');
    await waitFor(() => expect(window.location.search).toBe(''));
  });

  it('unlocks media through the server and updates account state', async () => {
    const record = { id: '00000000-0000-4000-8000-000000000003', title: 'Rose Garden', kind: 'photo', collection: 'Daily Moments', required_plan: 'Free', category: 'Daily Moments', description: 'Synthetic preview.', duration: null, image_url: '/api/v1/media/item/asset?variant=preview', is_favorite: false, is_unlocked: false, synthetic: true };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === '/media') return [record];
      if (path.endsWith('/unlock') && options?.method === 'POST') return { media_id: record.id, unlocked_at: new Date().toISOString(), plan_code: 'free', usage: { photos_used: 1, videos_used: 0, photos_limit: 3, videos_limit: 1 } };
      return [];
    });
    const user = userEvent.setup();
    render(<AccountMediaGallery/>);
    await user.click(await screen.findByRole('button', { name: 'View Rose Garden' }));
    await user.click(screen.getByRole('button', { name: 'Unlock photo' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith(`/membership/media/${record.id}/unlock`, { method: 'POST' }));
    expect(await screen.findByText('Full Moment unlocked on your account.')).toBeInTheDocument();
    expect(window.localStorage.length).toBe(0);
  });

  it('switches an account plan only through the local simulator API', async () => {
    const free = { code: 'free', name: 'Free', price_inr_example: 0, photo_unlocks_per_period: 3, video_unlocks_per_period: 1, features: ['Release calendar'] };
    const premium = { code: 'premium', name: 'Premium', price_inr_example: 399, photo_unlocks_per_period: 20, video_unlocks_per_period: 5, features: ['Premium collections'] };
    const current = { recorded_plan: 'free', plan: free, status: 'active', payment_status: 'not_required', current_period_start: '2026-11-14T00:00:00Z', current_period_end: '2026-12-14T00:00:00Z', cancel_at_period_end: false, usage: { photos_used: 0, videos_used: 0, photos_limit: 3, videos_limit: 1 }, billing_simulator_enabled: true };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string; body?: { plan_code?: string } }) => {
      if (path === '/membership/plans') return { plans: [free, premium], billing_simulator_enabled: true };
      if (path === '/membership/me') return current;
      if (path === '/membership/simulator/switch') return { ...current, recorded_plan: 'premium', plan: premium, payment_status: 'simulated_success', usage: { photos_used: 0, videos_used: 0, photos_limit: 20, videos_limit: 5 } };
      return undefined;
    });
    const user = userEvent.setup();
    render(<AccountMembership/>);
    await user.click(await screen.findByRole('button', { name: 'Select Premium' }));
    await user.click(screen.getByRole('button', { name: 'Confirm simulated switch' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/membership/simulator/switch', expect.objectContaining({ method: 'POST', body: expect.objectContaining({ plan_code: 'premium' }) })));
    expect(await screen.findByText('Premium · active')).toBeInTheDocument();
    expect(screen.getByText(/no payment processor, card data, or money is involved/i)).toBeInTheDocument();
    expect(window.localStorage.length).toBe(0);
  });

  it('saves release interests and reminders with durable API requests', async () => {
    const release = { id: '00000000-0000-4000-8000-000000000002', title: 'Moonlit Stories', kind: 'Photo collection', category: 'Stories', release_at: '2026-11-18T19:00:00+05:30', required_plan: 'Premium', description: 'Synthetic release.', image_url: null, reminded: false, synthetic: true };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string; body?: unknown }) => {
      if (path === '/releases') return { items: [release] };
      if (path === '/releases/reminders') return [];
      if (path === '/releases/interests') return options?.method === 'PUT' ? options.body : { categories: [] };
      if (path.endsWith('/reminder') && options?.method === 'POST') return { id: 'reminder', release_id: release.id, release_title: release.title, due_at: release.release_at, status: 'pending' };
      return undefined;
    });
    const user = userEvent.setup();
    render(<AccountDiscover/>);
    const storyButtons = await screen.findAllByRole('button', { name: 'Stories' });
    await user.click(storyButtons[0]);
    await user.click(screen.getByRole('button', { name: 'Save interests' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/releases/interests', { method: 'PUT', body: { categories: ['Stories'] } }));
    await user.click(screen.getByRole('button', { name: 'Email me before release' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith(`/releases/${release.id}/reminder`, { method: 'POST', body: {} }));
    expect(window.localStorage.length).toBe(0);
  });
});
