import type { ReactNode } from 'react';

export function UsageMeter({ label, used, max, icon }: { label: string; used: number; max: number; icon: ReactNode }) {
  const percentage = max > 0 ? Math.min(100, (used / max) * 100) : 0;
  return <div className="panel space-y-3 p-5"><div className="flex items-center justify-between"><span className="flex items-center gap-2 text-sm text-blush">{icon}{label}</span><span className="text-sm font-semibold">{Math.max(0, max - used)} left</span></div><div className="range"><div style={{ width: `${percentage}%` }}/></div><p className="text-xs text-lavender">{used} of {max} used in guest preview</p></div>;
}
