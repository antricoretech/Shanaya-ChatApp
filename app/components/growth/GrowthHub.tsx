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
    if (status === 'rewarded') return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30';
    if (status === 'verified_awaiting_chat') return 'bg-champagne/20 text-champagne border-champagne/30';
    if (status === 'held_for_review') return 'bg-amber-500/20 text-amber-300 border-amber-500/30';
    return 'bg-white/5 text-lavender border-white/10';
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
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose/30 bg-rose/10 px-4 py-2.5 text-xs text-rose">
          {error}
        </div>
      )}

      {/* Active Festival Campaign Banner */}
      {promos.length > 0 && (
        <div className="rounded-2xl border border-[#D5AE78]/40 bg-gradient-to-r from-[#35253F]/90 to-[#17131E] p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#D5AE78]/15 p-2.5 text-[#D5AE78]">
              <Gift size={18} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-[#F2EDE9]">{promos[0].title}</span>
                {promos[0].festival_tag && (
                  <span className="px-2 py-0.5 rounded-full bg-[#D5AE78]/20 text-[#D5AE78] text-[10px] font-mono">
                    {promos[0].festival_tag}
                  </span>
                )}
              </div>
              <p className="text-[11px] text-[#F2EDE9]/70 mt-0.5">
                Code <span className="font-mono font-bold text-[#D5AE78]">{promos[0].code}</span> ·{' '}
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
            className="px-4 py-2 rounded-xl bg-[#D5AE78] text-[#17131E] text-xs font-semibold hover:brightness-110 disabled:opacity-50"
          >
            1-Click Claim
          </button>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Daily Check-In Streak + Promo Code Box */}
        <div className="space-y-4">
          {isSignedIn && checkin && (
            <div className="rounded-2xl border border-white/10 bg-[#1d1527] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Flame size={18} className="text-[#D5AE78]" />
                  <h3 className="font-serif text-base text-[#F2EDE9]">Daily Check-In Streak</h3>
                </div>
                <span className="text-xs font-mono text-[#D5AE78]">
                  Day {checkin.current_streak} · Best {checkin.longest_streak}
                </span>
              </div>
              <div className="grid grid-cols-7 gap-1.5">
                {[1, 2, 3, 4, 5, 6, 7].map((d) => {
                  const mod = checkin.current_streak % 7;
                  const filled =
                    checkin.current_streak > 0 && (mod === 0 ? true : d <= mod);
                  return (
                    <div
                      key={d}
                      className={`rounded-lg py-1.5 text-center text-[10px] font-mono border ${
                        filled
                          ? 'bg-[#C77D96]/25 border-[#C77D96] text-[#F2EDE9]'
                          : 'bg-[#130f1a] border-white/10 text-lavender/60'
                      }`}
                    >
                      D{d}
                      {d === 7 ? '★' : ''}
                    </div>
                  );
                })}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <span className="text-[11px] text-lavender">
                  {checkin.grace_available_this_month
                    ? '✓ 1 Monthly Streak Grace Day available'
                    : 'Monthly Grace Day used'}
                </span>
                <button
                  type="button"
                  disabled={busy || checkin.checked_in_today}
                  onClick={handleCheckin}
                  className="px-3.5 py-1.5 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold disabled:opacity-50"
                >
                  {checkin.checked_in_today
                    ? 'Checked In Today ✓'
                    : `Claim +${checkin.next_reward_credits} Credits`}
                </button>
              </div>
            </div>
          )}

          {/* Promo / Festival Code Box */}
          <div className="rounded-2xl border border-white/10 bg-[#1d1527] p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-[#C77D96]" />
              <h3 className="font-serif text-base text-[#F2EDE9]">Have a Festival or Offer Code?</h3>
            </div>
            <div className="flex gap-2">
              <input
                value={promoInput}
                onChange={(e) => setPromoInput(e.target.value.toUpperCase())}
                placeholder="Enter code (e.g. DIWALI2026)"
                className="flex-1 rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-[#F2EDE9] font-mono"
              />
              <button
                type="button"
                disabled={busy || !promoInput.trim()}
                onClick={() => handleRedeemCode(promoInput)}
                className="px-4 py-2 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold disabled:opacity-50"
              >
                Apply
              </button>
            </div>
          </div>

          {/* Invite Friends & Earn */}
          {isSignedIn && referrals && (
            <div className="rounded-2xl border border-white/10 bg-[#1d1527] p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Users size={18} className="text-[#C77D96]" />
                  <h3 className="font-serif text-base text-[#F2EDE9]">Invite Friends &amp; Earn</h3>
                </div>
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#D5AE78]/15 text-[#D5AE78] text-[11px] font-mono">
                  <Award size={12} /> {referrals.ambassador_tier.label}
                </span>
              </div>
              <p className="text-xs text-lavender">
                Give friends <strong className="text-[#F2EDE9]">+{referrals.config.invitee_credits} credits</strong> when they verify their email, and earn{' '}
                <strong className="text-[#D5AE78]">+{referrals.config.inviter_credits} credits</strong> after their 1st chat!
              </p>

              {/* Milestone Progress */}
              <div className="rounded-xl bg-[#130f1a] border border-white/10 p-3 space-y-1.5">
                <div className="flex justify-between text-[11px] text-lavender">
                  <span>
                    Milestone Bonus ({referrals.stats.milestone_progress}/{referrals.stats.milestone_target} to +{referrals.config.milestone_bonus_credits})
                  </span>
                  <span className="font-mono text-[#D5AE78]">
                    {referrals.stats.total_credits_earned} earned total
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-white/5 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[#D5AE78]"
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
              <div className="flex flex-wrap items-center gap-2">
                <code className="flex-1 rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-[11px] text-[#F2EDE9] truncate">
                  {shareUrl}
                </code>
                <button
                  type="button"
                  onClick={handleCopy}
                  className="px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs text-[#F2EDE9] inline-flex items-center gap-1"
                >
                  {copied ? <Check size={13} className="text-emerald-300" /> : <Copy size={13} />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  onClick={() => setShowQr(!showQr)}
                  className="p-2 rounded-xl bg-white/10 hover:bg-white/15 text-[#F2EDE9]"
                  title="Show QR Code"
                >
                  <QrCode size={14} />
                </button>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <div className="flex items-center gap-1.5">
                  <span className="text-lavender">Message:</span>
                  <button
                    type="button"
                    onClick={() => setShareLang('hinglish')}
                    className={`px-2 py-0.5 rounded ${shareLang === 'hinglish' ? 'bg-[#C77D96] text-[#17131E] font-semibold' : 'bg-white/5 text-lavender'}`}
                  >
                    Hinglish
                  </button>
                  <button
                    type="button"
                    onClick={() => setShareLang('en')}
                    className={`px-2 py-0.5 rounded ${shareLang === 'en' ? 'bg-[#C77D96] text-[#17131E] font-semibold' : 'bg-white/5 text-lavender'}`}
                  >
                    English
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(shareMessage)}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-2.5 py-1 rounded-lg bg-emerald-500/20 text-emerald-300 inline-flex items-center gap-1"
                  >
                    <Share2 size={11} /> WhatsApp
                  </a>
                  <a
                    href={`https://t.me/share/url?url=${encodeURIComponent(shareUrl)}&text=${encodeURIComponent(shareMessage)}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-2.5 py-1 rounded-lg bg-sky-500/20 text-sky-300 inline-flex items-center gap-1"
                  >
                    <Send size={11} /> Telegram
                  </a>
                </div>
              </div>

              {showQr && shareUrl && (
                <div className="rounded-xl bg-white p-3 w-fit mx-auto text-center">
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
                <div className="space-y-1.5 pt-2 border-t border-white/10">
                  <p className="text-[11px] font-semibold text-lavender uppercase">Invited Friends</p>
                  <div className="space-y-1.5 max-h-36 overflow-y-auto">
                    {referrals.friends.map((f) => (
                      <div key={f.id} className="flex items-center justify-between text-xs bg-[#130f1a] rounded-lg px-3 py-1.5">
                        <span className="text-[#F2EDE9]">{f.display_name}</span>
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
        <div className="rounded-2xl border border-white/10 bg-[#1d1527] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Trophy size={18} className="text-[#D5AE78]" />
              <h3 className="font-serif text-base text-[#F2EDE9]">Top Earners Leaderboard</h3>
            </div>
            <div className="inline-flex rounded-xl bg-[#130f1a] p-0.5 border border-white/10 text-[11px]">
              <button
                type="button"
                onClick={() => setLbPeriod('week')}
                className={`px-2.5 py-1 rounded-lg ${lbPeriod === 'week' ? 'bg-[#C77D96] text-[#17131E] font-semibold' : 'text-lavender'}`}
              >
                This Week
              </button>
              <button
                type="button"
                onClick={() => setLbPeriod('month')}
                className={`px-2.5 py-1 rounded-lg ${lbPeriod === 'month' ? 'bg-[#C77D96] text-[#17131E] font-semibold' : 'text-lavender'}`}
              >
                This Month
              </button>
            </div>
          </div>

          {leaderboard && (
            <>
              <div className="flex items-center justify-between rounded-xl bg-[#130f1a] border border-white/10 px-3.5 py-2.5 text-xs">
                <span className="text-lavender">
                  {leaderboard.my_rank
                    ? `Your Rank: #${leaderboard.my_rank} (${leaderboard.my_referrals} referrals)`
                    : 'Invite your first friend to enter the leaderboard'}
                </span>
                <span className="font-mono text-[#D5AE78]">
                  {leaderboard.period_label} · IST
                </span>
              </div>

              {leaderboard.entries.length === 0 ? (
                <div className="rounded-xl bg-[#130f1a] border border-white/5 p-6 text-center text-xs text-lavender">
                  Be the first on this {lbPeriod === 'week' ? 'week’s' : 'month’s'} leaderboard!
                </div>
              ) : (
                <div className="space-y-2">
                  {leaderboard.entries.map((entry) => (
                    <div
                      key={`${entry.rank}-${entry.display_name}`}
                      className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-xs border ${
                        entry.is_me
                          ? 'bg-[#C77D96]/15 border-[#C77D96]/40'
                          : 'bg-[#130f1a] border-white/5'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <span className="w-6 text-center font-mono font-bold text-[#D5AE78]">
                          #{entry.rank}
                        </span>
                        <div>
                          <div className="font-medium text-[#F2EDE9]">{entry.display_name}</div>
                          <div className="text-[10px] text-lavender">
                            {entry.tier.label} · {entry.referrals_count} qualified
                          </div>
                        </div>
                      </div>
                      <span className="font-mono font-semibold text-emerald-300">
                        +{entry.credits_earned} cr
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
