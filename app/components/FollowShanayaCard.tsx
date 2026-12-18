'use client';

import { Sparkles, Smartphone } from 'lucide-react';
import { QUIET_CHAT_SOCIAL_LINKS, SocialLinks } from './SocialLinks';
import { AppPromotionPill } from './AppPromotionPill';

export function FollowShanayaCard({ className = '' }: { className?: string }) {
  return (
    <section
      aria-label="Follow Shanaya & promoted Android app"
      className={`group/card relative overflow-hidden rounded-[22px] border border-border bg-gradient-to-br from-raised/90 via-surface to-bg p-4 shadow-sm transition-all duration-300 hover:border-accent/40 hover:shadow-glow sm:rounded-[24px] sm:p-4.5 ${className}`}
    >
      {/* Ambient decorative glow orbs */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full bg-accent/15 blur-2xl transition-transform duration-500 group-hover/card:scale-125 motion-reduce:transition-none"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-10 -left-10 h-24 w-24 rounded-full bg-champagne/10 blur-2xl transition-transform duration-500 group-hover/card:scale-125 motion-reduce:transition-none"
      />

      {/* Header */}
      <div className="relative z-10 flex items-start justify-between gap-2">
        <div>
          <p className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-accent">
            <span
              aria-hidden="true"
              className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse motion-reduce:animate-none"
            />
            Connect
          </p>
          <h3 className="mt-0.5 font-serif text-xl font-semibold leading-tight text-text">
            Follow Shanaya
          </h3>
        </div>
        <span
          aria-hidden="true"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-xl border border-border/80 bg-bg/70 text-champagne shadow-inner transition-transform duration-300 group-hover/card:rotate-12 motion-reduce:transition-none"
        >
          <Sparkles size={14} />
        </span>
      </div>

      {/* Expandable Social Links */}
      <div className="relative z-10 mt-3 flex flex-wrap items-center justify-between gap-2">
        <SocialLinks />
        <span className="text-[10px] font-medium text-muted/80 transition-opacity duration-200 group-hover/card:opacity-100">
          Hover or tap
        </span>
      </div>

      {/* Promoted App Showcase Strip */}
      <div className="relative z-10 mt-3.5 overflow-hidden rounded-2xl border border-border/80 bg-bg/60 p-2.5 backdrop-blur-sm transition-colors duration-300 hover:border-champagne/40">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-6 -bottom-6 h-20 w-20 rounded-full bg-champagne/10 blur-xl"
        />
        <div className="relative z-10 mb-2 flex items-center justify-between gap-2">
          <strong className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-champagne">
            <Smartphone size={11} />
            Promoted App
          </strong>
          <span className="rounded-full border border-border/70 bg-surface/80 px-2 py-0.5 text-[9px] font-medium text-muted">
            Android
          </span>
        </div>
        <div className="relative z-10 flex flex-wrap items-center gap-2">
          <AppPromotionPill />
          <SocialLinks
            compact
            brandName="Quiet Chat"
            instagramHref={QUIET_CHAT_SOCIAL_LINKS.instagram}
            facebookHref={QUIET_CHAT_SOCIAL_LINKS.facebook}
            instagramSubtitle="@quiet_chat"
            facebookSubtitle="Quiet Chat"
          />
        </div>
      </div>
    </section>
  );
}
