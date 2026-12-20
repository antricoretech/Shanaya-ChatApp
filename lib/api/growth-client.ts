const REF_STORAGE_KEY = 'shanaya_referral_attr_v1';
const THIRTY_DAYS_MS = 30 * 24 * 60 * 60 * 1000;

export function captureReferralFromUrl(): string | null {
  if (typeof window === 'undefined') return null;
  const params = new URLSearchParams(window.location.search);
  const raw = params.get('ref');
  if (raw && raw.trim().length >= 3) {
    const code = raw.trim().toUpperCase().slice(0, 24);
    try {
      window.localStorage.setItem(
        REF_STORAGE_KEY,
        JSON.stringify({ code, expiresAt: Date.now() + THIRTY_DAYS_MS })
      );
    } catch {
      // ignore storage errors
    }
    return code;
  }
  return getStoredReferralCode();
}

export function getStoredReferralCode(): string | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(REF_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { code?: string; expiresAt?: number };
    if (!parsed.code || (parsed.expiresAt && Date.now() > parsed.expiresAt)) {
      window.localStorage.removeItem(REF_STORAGE_KEY);
      return null;
    }
    return parsed.code;
  } catch {
    return null;
  }
}

export function clearStoredReferralCode(): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(REF_STORAGE_KEY);
  } catch {
    // ignore
  }
}

function getCsrfToken(): string {
  if (typeof document === 'undefined') return '';
  const match = document.cookie.match(/(?:^|; )shanaya_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : '';
}

async function growthFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || 'GET').toUpperCase();
  let deviceId = '';
  if (typeof window !== 'undefined') {
    try {
      deviceId = window.localStorage.getItem('shanaya_device_id') || '';
    } catch {
      deviceId = '';
    }
  }
  const headers: Record<string, string> = {
    ...(init.body ? { 'Content-Type': 'application/json' } : {}),
    ...(deviceId ? { 'X-Device-ID': deviceId } : {}),
    ...((init.headers as Record<string, string>) || {}),
  };
  if (method !== 'GET' && method !== 'HEAD') {
    const csrf = getCsrfToken();
    if (csrf) headers['X-CSRF-Token'] = csrf;
  }
  const res = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: 'include',
    headers,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || data?.message || 'Request failed');
  }
  return data as T;
}

export interface ReferralDashboard {
  referral_code: string;
  ambassador_tier: { code: string; label: string; min_referrals: number };
  config: {
    enabled: boolean;
    inviter_credits: number;
    invitee_credits: number;
    milestone_every: number;
    milestone_bonus_credits: number;
    monthly_cap: number;
    streak_daily_credits: number;
    streak_day7_bonus: number;
  };
  stats: {
    total_invited: number;
    pending_verification: number;
    verified_awaiting_chat: number;
    rewarded: number;
    held_for_review: number;
    monthly_rewarded: number;
    total_credits_earned: number;
    milestone_progress: number;
    milestone_target: number;
  };
  friends: Array<{
    id: string;
    display_name: string;
    status: string;
    inviter_credits: number;
    milestone_bonus_credits: number;
    created_at: string;
  }>;
}

export interface LeaderboardResponse {
  period: 'week' | 'month';
  period_label: string;
  resets_at: string;
  entries: Array<{
    rank: number;
    display_name: string;
    referrals_count: number;
    credits_earned: number;
    tier: { code: string; label: string };
    is_me: boolean;
  }>;
  my_rank: number | null;
  my_referrals: number;
  my_credits: number;
}

export interface ActivePromoCampaign {
  id: string;
  code: string;
  title: string;
  festival_tag: string | null;
  campaign_type: 'claim_credits' | 'topup_bonus';
  bonus_credits: number;
  bonus_percent: number;
  audience: string;
  expires_at: string | null;
}

export interface CheckinStatus {
  current_streak: number;
  longest_streak: number;
  total_checkins: number;
  checked_in_today: boolean;
  grace_available_this_month: boolean;
  next_reward_credits: number;
  day7_bonus_credits: number;
}

export const previewReferralInvite = (code: string) =>
  growthFetch<{ valid: boolean; code?: string; inviter_name: string | null; invitee_credits: number }>(
    `/referrals/invite/${encodeURIComponent(code)}`
  );

export const getMyReferrals = () => growthFetch<ReferralDashboard>('/referrals/me');

export const getReferralLeaderboard = (period: 'week' | 'month') =>
  growthFetch<LeaderboardResponse>(`/referrals/leaderboard?period=${period}`);

export const getActivePromos = () =>
  growthFetch<{ campaigns: ActivePromoCampaign[] }>('/promos/active');

export const redeemPromoCode = (code: string) =>
  growthFetch<{ mode: string; code: string; credits_granted: number; balance?: number; message: string }>(
    '/promos/redeem',
    { method: 'POST', body: JSON.stringify({ code }) }
  );

export const getCheckinStatus = () => growthFetch<CheckinStatus>('/checkins/status');

export const claimDailyCheckin = () =>
  growthFetch<CheckinStatus & { already_checked_in: boolean; credits_granted: number; balance?: number; grace_applied: boolean; is_day7_bonus?: boolean }>(
    '/checkins/claim',
    { method: 'POST' }
  );
