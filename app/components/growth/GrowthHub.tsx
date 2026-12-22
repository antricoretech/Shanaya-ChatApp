'use client';

import React, { useEffect, useState } from 'react';
import {
  Award,
  Check,
  Copy,
  Flame,
  Gift,
  QrCode,
  Send,
  Share2,
  Sparkles,
  Trophy,
  Users,
} from 'lucide-react';
import {
  ActivePromoCampaign,
  CheckinStatus,
  claimDailyCheckin,
  getActivePromos,
  getCheckinStatus,
  getMyReferrals,
  getReferralLeaderboard,
  LeaderboardResponse,
  redeemPromoCode,
  ReferralDashboard,
} from '../../../lib/api/growth-client';

interface GrowthHubProps {
  isSignedIn: boolean;
  onBalanceUpdated?: () => void;
}

export function GrowthHub({ isSignedIn, onBalanceUpdated }: GrowthHubProps) {
  const [referrals, setReferrals] = useState<ReferralDashboard | null>(null);
  const [leaderboard, setLeaderboard] = useState<LeaderboardResponse | null>(null);
  const [lbPeriod, setLbPeriod] = useState<'week' | 'month'>('week');
  const [promos, setPromos] = useState<ActivePromoCampaign[]>([]);
  const [checkin, setCheckin] = useState<CheckinStatus | null>(null);

  const [promoInput, setPromoInput] = useState('');
  const [copied, setCopied] = useState(false);
  const [showQr, setShowQr] = useState(false);
  const [shareLang, setShareLang] = useState<'en' | 'hinglish'>('hinglish');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadData = async (period = lbPeriod) => {
    try {
      const [lb, pr] = await Promise.all([
        getReferralLeaderboard(period).catch(() => null),
        getActivePromos().catch(() => ({ campaigns: [] })),
      ]);
      if (lb) setLeaderboard(lb);
      setPromos(pr.campaigns || []);
      if (isSignedIn) {
        const [ref, chk] = await Promise.all([
          getMyReferrals().catch(() => null),
          getCheckinStatus().catch(() => null),
        ]);
        if (ref) setReferrals(ref);
        if (chk) setCheckin(chk);
      }
    } catch {
      // ignore non-blocking growth fetch errors
    }
  };

  useEffect(() => {
    void loadData(lbPeriod);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isSignedIn, lbPeriod]);

  const shareUrl =
    typeof window !== 'undefined' && referrals?.referral_code
      ? `${window.location.origin}/register?ref=${referrals.referral_code}`
      : '';

  const shareMessage =
    shareLang === 'hinglish'
      ? `Hey! Shanaya ke saath meri private chat & exclusive Moments try karo — mere link se join karo aur +${referrals?.config.invitee_credits ?? 50} free credits pao: ${shareUrl}`
      : `Join me on Shanaya! Use my personal invite link to unlock +${referrals?.config.invitee_credits ?? 50} bonus credits after verifying your email: ${shareUrl}`;

  const handleCopy = async () => {
    if (!shareUrl) return;
    await navigator.clipboard.writeText(shareUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleRedeemCode = async (codeToClaim: string) => {
    if (!isSignedIn) {
      setError('Please sign in to claim festival & promo codes.');
      return;
    }
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await redeemPromoCode(codeToClaim);
      setFeedback(res.message);
      setPromoInput('');
      onBalanceUpdated?.();
      await loadData();
    } catch (e: any) {
      setError(e?.message || 'Could not redeem code.');
    } finally {
      setBusy(false);
    }
  };

  const handleCheckin = async () => {
    if (!isSignedIn) return;
    setBusy(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await claimDailyCheckin();
      if (res.already_checked_in) {
        setFeedback('You have already claimed today’s check-in reward!');
      } else {
        const graceNote = res.grace_applied ? ' (Monthly Grace Day saved your streak!)' : '';
        const day7Note = res.is_day7_bonus ? ' 🎉 7-Day Streak Bonus unlocked!' : '';
        setFeedback(`Day ${res.current_streak} check-in complete! +${res.credits_granted} credits added.${graceNote}${day7Note}`);
        onBalanceUpdated?.();
      }
      setCheckin(res);
    } catch (e: any) {
      setError(e?.message || 'Failed to claim daily check-in.');
    } finally {
      setBusy(false);
    }
  };

  const statusPill = (status: string) => {
    if (status === 'rewarded') return 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30';
    if (status === 'verified_awaiting_chat') return 'bg-amber-500/15 text-amber-700 dark:text-[#D5AE78] border-amber-500/30';
    if (status === 'held_for_review') return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30';
    return 'bg-[var(--raised)] text-[var(--muted)] border-[var(--border)]';
  };

  const statusLabel = (status: string) => {
    if (status === 'rewarded') return '1st Chat Sent ✓';
    if (status === 'verified_awaiting_chat') return 'Verified · Awaiting 1st Chat';
    if (status === 'held_for_review') return 'Under Review';
    if (status === 'rejected') return 'Declined';
    return 'Signed Up · Pending Verify';
  };

  return (
    <section className="space-y-4">
      {feedback && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-700 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-700 dark:text-rose">
          {error}
        </div>
      )}

      {/* Active Festival Campaign Banner */}
      {promos.length > 0 && (
        <div className="rounded-[20px] border border-[var(--accent)]/35 bg-[var(--surface)] p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[var(--accent)]/15 p-2.5 text-[var(--accent)]">
              <Gift size={18} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-[var(--text)]">{promos[0].title}</span>
                {promos[0].festival_tag && (
                  <span className="px-2 py-0.5 rounded-full bg-[var(--accent)]/15 text-[var(--accent)] text-[10px] font-mono font-semibold">
                    {promos[0].festival_tag}
                  </span>
                )}
              </div>
              <p className="text-[11px] text-[var(--muted)] mt-0.5">
                Code <span className="font-mono font-bold text-[var(--accent)]">{promos[0].code}</span> ·{' '}
                {promos[0].campaign_type === 'claim_credits'
                  ? `+${promos[0].bonus_credits} Free Credits`
                  : `+${promos[0].bonus_percent}% Top-Up Bonus`}
              </p>
            </div>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => handleRedeemCode(promos[0].code)}
            className="px-4 py-2 rounded-full bg-[var(--accent)] text-[var(--accent-ink)] text-xs font-semibold hover:opacity-95 disabled:opacity-50 transition"
          >
            1-Click Claim
          </button>
        </div>
      )}

      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        {/* Daily Check-In Streak + Promo Code Box */}
        <div className="min-w-0 space-y-4">
          {isSignedIn && checkin && (
            <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Flame size={18} className="text-[var(--accent)]" />
                  <h3 className="font-serif text-base font-semibold text-[var(--text)]">Daily Check-In Streak</h3>
                </div>
                <span className="text-xs font-mono font-semibold text-[var(--accent)]">
                  Day {checkin.current_streak} · Best {checkin.longest_streak}
                </span>
              </div>
              <div className="grid grid-cols-7 gap-1 sm:gap-1.5">
                {[1, 2, 3, 4, 5, 6, 7].map((d) => {
                  const mod = checkin.current_streak % 7;
                  const filled =
                    checkin.current_streak > 0 && (mod === 0 ? true : d <= mod);
                  return (
                    <div
                      key={d}
                      className={`min-w-0 rounded-lg py-1.5 text-center text-xs font-mono border ${
                        filled
                          ? 'bg-[var(--accent)]/20 border-[var(--accent)] text-[var(--text)] font-semibold'
                          : 'bg-[var(--raised)] border-[var(--border)] text-[var(--muted)]'
                      }`}
                    >
                      D{d}
                      {d === 7 ? '★' : ''}
                    </div>
                  );
                })}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <span className="text-xs text-[var(--muted)]">
                  {checkin.grace_available_this_month
                    ? '✓ 1 Monthly Streak Grace Day available'
                    : 'Monthly Grace Day used'}
                </span>
                <button
                  type="button"
                  disabled={busy || checkin.checked_in_today}
                  onClick={handleCheckin}
                  className="px-4 py-1.5 rounded-full bg-[var(--accent)] text-[var(--accent-ink)] text-xs font-semibold disabled:opacity-50 transition"
                >
                  {checkin.checked_in_today
                    ? 'Checked In Today ✓'
                    : `Claim +${checkin.next_reward_credits} Credits`}
                </button>
              </div>
            </div>
          )}

          {/* Promo / Festival Code Box */}
          <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-[var(--accent)]" />
              <h3 className="font-serif text-base font-semibold text-[var(--text)]">Have a Festival or Offer Code?</h3>
            </div>
            <div className="flex min-w-0 gap-2">
              <input
                value={promoInput}
                onChange={(e) => setPromoInput(e.target.value.toUpperCase())}
                placeholder="Enter code (e.g. DIWALI2026)"
                className="min-w-0 flex-1 rounded-xl bg-[var(--raised)] border border-[var(--border)] px-3 py-2 text-xs sm:text-sm text-[var(--text)] placeholder:text-[var(--muted)] font-mono focus:outline-none focus:border-[var(--accent)]"
              />
              <button
                type="button"
                disabled={busy || !promoInput.trim()}
                onClick={() => handleRedeemCode(promoInput)}
                className="shrink-0 px-4 py-2 rounded-full bg-[var(--accent)] text-[var(--accent-ink)] text-xs font-semibold disabled:opacity-50 transition"
              >
                Apply
              </button>
            </div>
          </div>

          {/* Invite Friends & Earn */}
          {isSignedIn && referrals && (
            <div className="min-w-0 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Users size={18} className="text-[var(--accent)]" />
                  <h3 className="font-serif text-base font-semibold text-[var(--text)]">Invite Friends &amp; Earn</h3>
                </div>
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[var(--accent)]/15 text-[var(--accent)] text-xs font-mono font-semibold">
                  <Award size={12} /> {referrals.ambassador_tier.label}
                </span>
              </div>
              <p className="text-xs text-[var(--muted)]">
                Give friends <strong className="text-[var(--text)]">+{referrals.config.invitee_credits} credits</strong> when they verify their email, and earn{' '}
                <strong className="text-[var(--accent)]">+{referrals.config.inviter_credits} credits</strong> after their 1st chat!
              </p>

              {/* Milestone Progress */}
              <div className="rounded-xl bg-[var(--raised)] border border-[var(--border)] p-3 space-y-1.5">
                <div className="flex justify-between text-[11px] text-[var(--muted)]">
                  <span>
                    Milestone Bonus ({referrals.stats.milestone_progress}/{referrals.stats.milestone_target} to +{referrals.config.milestone_bonus_credits})
                  </span>
                  <span className="font-mono font-semibold text-[var(--accent)]">
                    {referrals.stats.total_credits_earned} earned total
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-[var(--border)] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[var(--accent)]"
                    style={{
                      width: `${Math.max(
                        6,
                        (referrals.stats.milestone_progress / referrals.stats.milestone_target) * 100
                      )}%`,
                    }}
                  />
                </div>
              </div>

              {/* Share Kit */}
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <code className="min-w-0 w-full flex-1 rounded-xl bg-[var(--raised)] border border-[var(--border)] px-3 py-2 text-xs text-[var(--text)] truncate">
                  {shareUrl}
                </code>
                <button
                  type="button"
                  onClick={handleCopy}
                  className="px-3 py-2 rounded-xl bg-[var(--raised)] border border-[var(--border)] hover:border-[var(--accent)] text-xs text-[var(--text)] inline-flex items-center gap-1"
                >
                  {copied ? <Check size={13} className="text-emerald-600 dark:text-emerald-300" /> : <Copy size={13} />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  onClick={() => setShowQr(!showQr)}
                  className="p-2 rounded-xl bg-[var(--raised)] border border-[var(--border)] hover:border-[var(--accent)] text-[var(--text)]"
                  title="Show QR Code"
                >
                  <QrCode size={14} />
                </button>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <div className="flex items-center gap-1.5">
                  <span className="text-[var(--muted)]">Message:</span>
                  <button
                    type="button"
                    onClick={() => setShareLang('hinglish')}
                    className={`px-2.5 py-0.5 rounded-full transition ${shareLang === 'hinglish' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'bg-[var(--raised)] text-[var(--muted)] border border-[var(--border)]'}`}
                  >
                    Hinglish
                  </button>
                  <button
                    type="button"
                    onClick={() => setShareLang('en')}
                    className={`px-2.5 py-0.5 rounded-full transition ${shareLang === 'en' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'bg-[var(--raised)] text-[var(--muted)] border border-[var(--border)]'}`}
                  >
                    English
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(shareMessage)}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-[var(--raised)] text-[var(--text)] border border-[var(--border)] hover:border-[var(--accent)] inline-flex items-center gap-1.5 text-xs font-medium"
                  >
                    <Share2 size={12} className="text-emerald-400" /> WhatsApp
                  </a>
                  <a
                    href={`https://t.me/share/url?url=${encodeURIComponent(shareUrl)}&text=${encodeURIComponent(shareMessage)}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-[var(--raised)] text-[var(--text)] border border-[var(--border)] hover:border-[var(--accent)] inline-flex items-center gap-1.5 text-xs font-medium"
                  >
                    <Send size={12} className="text-sky-400" /> Telegram
                  </a>
                </div>
              </div>

              {showQr && shareUrl && (
                <div className="rounded-xl bg-white border border-[var(--border)] p-3 w-fit mx-auto text-center shadow-sm">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`https://api.qrserver.com/v1/create-qr-code/?size=140x140&data=${encodeURIComponent(shareUrl)}`}
                    alt="Referral QR Code"
                    width={140}
                    height={140}
                  />
                  <p className="text-[10px] text-neutral-700 mt-1 font-mono">{referrals.referral_code}</p>
                </div>
              )}

              {referrals.friends.length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-[var(--border)]">
                  <p className="text-[11px] font-semibold text-[var(--muted)] uppercase">Invited Friends</p>
                  <div className="space-y-1.5 max-h-36 overflow-y-auto">
                    {referrals.friends.map((f) => (
                      <div key={f.id} className="flex items-center justify-between text-xs bg-[var(--raised)] border border-[var(--border)] rounded-lg px-3 py-1.5">
                        <span className="text-[var(--text)]">{f.display_name}</span>
                        <span className={`px-2 py-0.5 rounded-full border text-[10px] font-mono ${statusPill(f.status)}`}>
                          {statusLabel(f.status)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Weekly / Monthly Top Earners Leaderboard */}
        <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <Trophy size={17} className="shrink-0 text-[#D5AE78]" />
              <h3 className="truncate font-serif text-base font-semibold text-[var(--text)]">Top Earners</h3>
            </div>
            <div className="inline-flex shrink-0 whitespace-nowrap rounded-full bg-[var(--raised)] p-0.5 border border-[var(--border)] text-xs">
              <button
                type="button"
                onClick={() => setLbPeriod('week')}
                className={`whitespace-nowrap px-3 py-1 rounded-full transition ${lbPeriod === 'week' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--muted)] hover:text-[var(--text)]'}`}
              >
                Week
              </button>
              <button
                type="button"
                onClick={() => setLbPeriod('month')}
                className={`whitespace-nowrap px-3 py-1 rounded-full transition ${lbPeriod === 'month' ? 'bg-[var(--accent)] text-[var(--accent-ink)] font-semibold' : 'text-[var(--muted)] hover:text-[var(--text)]'}`}
              >
                Month
              </button>
            </div>
          </div>

          {leaderboard && (
            <>
              <div className="flex items-center justify-between gap-2 rounded-xl bg-[var(--raised)] border border-[var(--border)] px-3.5 py-2.5 text-xs">
                <span className="min-w-0 truncate text-[var(--text)]">
                  {leaderboard.my_rank
                    ? `Your Rank: #${leaderboard.my_rank} (${leaderboard.my_referrals} qualified)`
                    : 'Your Rank: Unranked'}
                </span>
                <span className="shrink-0 whitespace-nowrap rounded-full bg-[var(--surface)] border border-[var(--border)] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#D5AE78]">
                  {leaderboard.period_label} · IST
                </span>
              </div>

              {leaderboard.entries.length === 0 ? (
                <div className="space-y-2.5">
                  <div className="grid grid-cols-3 gap-2">
                    {[
                      { rank: '#1', label: 'Gold', ring: 'border-[#D5AE78]/60 text-[#D5AE78]', bg: 'bg-[#D5AE78]/10' },
                      { rank: '#2', label: 'Silver', ring: 'border-slate-300/40 text-slate-300', bg: 'bg-slate-400/10' },
                      { rank: '#3', label: 'Bronze', ring: 'border-amber-600/45 text-amber-400', bg: 'bg-amber-600/10' },
                    ].map((slot) => (
                      <div
                        key={slot.rank}
                        className="flex flex-col items-center justify-center gap-1 rounded-2xl border border-dashed border-[var(--border)] bg-[var(--raised)]/60 px-2 py-3 text-center"
                      >
                        <span className={`inline-flex h-7 w-7 items-center justify-center rounded-full border text-xs font-mono font-bold ${slot.ring} ${slot.bg}`}>
                          {slot.rank}
                        </span>
                        <span className="text-[11px] font-medium text-[var(--text)]">{slot.label} Spot</span>
                        <span className="text-[10px] text-[var(--muted)]">Open</span>
                      </div>
                    ))}
                  </div>
                  <p className="text-center text-xs text-[var(--muted)]">
                    Share your invite link above to claim the <strong className="text-[#D5AE78]">#1</strong> spot this {lbPeriod === 'week' ? 'week' : 'month'}.
                  </p>
                </div>
              ) : (
                <div className="space-y-2">
                  {leaderboard.entries.map((entry) => {
                    const rankBadge =
                      entry.rank === 1
                        ? 'bg-[#D5AE78]/20 border-[#D5AE78]/60 text-[#D5AE78]'
                        : entry.rank === 2
                          ? 'bg-slate-300/15 border-slate-300/40 text-slate-200'
                          : entry.rank === 3
                            ? 'bg-amber-600/20 border-amber-500/45 text-amber-300'
                            : 'bg-[var(--surface)] border-[var(--border)] text-[var(--muted)]';
                    const initial = entry.display_name.trim().charAt(0).toUpperCase() || 'S';
                    return (
                      <div
                        key={`${entry.rank}-${entry.display_name}`}
                        className={`flex items-center justify-between gap-2 rounded-2xl px-3 py-2.5 text-xs border ${
                          entry.is_me
                            ? 'bg-[var(--accent)]/12 border-[var(--accent)]/45'
                            : 'bg-[var(--raised)] border-[var(--border)]'
                        }`}
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border font-mono text-[11px] font-bold ${rankBadge}`}>
                            #{entry.rank}
                          </span>
                          <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--surface)] border border-[var(--border)] font-serif text-xs font-semibold text-[var(--text)]">
                            {initial}
                          </span>
                          <div className="min-w-0">
                            <div className="truncate font-medium text-[var(--text)]">
                              {entry.display_name} {entry.is_me ? '(You)' : ''}
                            </div>
                            <div className="text-[11px] text-[var(--muted)]">
                              {entry.tier.label} · {entry.referrals_count} qualified
                            </div>
                          </div>
                        </div>
                        <span className="shrink-0 whitespace-nowrap rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 font-mono text-xs font-semibold text-emerald-400">
                          +{entry.credits_earned} cr
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
