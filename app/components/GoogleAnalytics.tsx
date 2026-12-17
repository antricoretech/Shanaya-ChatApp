'use client';

import { Suspense, useEffect } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { isAdminRoute, trackPageView } from '../../lib/analytics';

function RoutePageViewTracker() {
  const pathname = usePathname();
  const searchParams = useSearchParams();

  useEffect(() => {
    if (!pathname || isAdminRoute(pathname)) return;
    const query = searchParams?.toString();
    const url = query ? `${pathname}?${query}` : pathname;
    trackPageView(url);
  }, [pathname, searchParams]);

  return null;
}

export function GoogleAnalytics() {
  const pathname = usePathname();
  if (isAdminRoute(pathname)) {
    return null;
  }

  return (
    <Suspense fallback={null}>
      <RoutePageViewTracker />
    </Suspense>
  );
}
