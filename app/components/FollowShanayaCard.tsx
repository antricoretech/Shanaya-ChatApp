'use client';

import { SocialLinks } from './SocialLinks';
import { AppPromotionPill } from './AppPromotionPill';

export function FollowShanayaCard({ className = '' }: { className?: string }) {
  return (
    <section
      aria-label="Follow Shanaya & promoted Android app"
      className={`panel space-y-3 p-4 sm:p-5 ${className}`}
    >
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-[10px] font-medium uppercase tracking-[0.18em] text-accent">
            Connect
          </p>
          <h3 className="font-serif text-xl font-semibold text-text">
            Follow Shanaya
          </h3>
        </div>
      </div>

      <SocialLinks />

      <div className="flex items-center justify-between gap-3 border-t border-border pt-3">
        <div className="min-w-0 flex-1">
          <strong className="block text-xs font-semibold text-text">Promoted app</strong>
          <small className="block text-[11px] text-muted">Explore on Android</small>
        </div>
        <AppPromotionPill />
      </div>
    </section>
  );
}
