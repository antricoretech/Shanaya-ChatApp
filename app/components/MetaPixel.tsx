'use client';

import { Suspense, useEffect, useRef } from 'react';
import Script from 'next/script';
import { usePathname, useSearchParams } from 'next/navigation';
import { isAdminRoute } from '../../lib/analytics';

declare global {
  interface Window {
    fbq?: (...args: unknown[]) => void;
    _fbq?: (...args: unknown[]) => void;
  }
}

const DEFAULT_META_PIXEL_IDS = '2313814255845357,4736619909885611';

function parsePixelIds(raw: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(',')) {
    const id = part.trim();
    if (/^\d+$/.test(id) && !seen.has(id)) {
      seen.add(id);
      out.push(id);
    }
  }
  return out;
}

function MetaPixelRouteTracker({ pixelIdsKey }: { pixelIdsKey: string }) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const initializedRef = useRef(false);

  useEffect(() => {
    if (!pathname || isAdminRoute(pathname) || !pixelIdsKey) return;
    // Skip first mount because the bootstrap script fires the initial PageView
    if (!initializedRef.current) {
      initializedRef.current = true;
      return;
    }
    if (typeof window !== 'undefined' && typeof window.fbq === 'function') {
      window.fbq('track', 'PageView');
    }
  }, [pathname, searchParams, pixelIdsKey]);

  return null;
}

export function MetaPixel() {
  const pathname = usePathname();
  const rawIds =
    process.env.NEXT_PUBLIC_META_PIXEL_IDS ||
    process.env.NEXT_PUBLIC_META_PIXEL_ID ||
    DEFAULT_META_PIXEL_IDS;
  const pixelIds = parsePixelIds(rawIds);

  if (pixelIds.length === 0 || isAdminRoute(pathname)) {
    return null;
  }

  const initCalls = pixelIds.map((id) => `fbq('init', '${id}');`).join('\n            ');

  return (
    <>
      <Script
        id="meta-pixel-init"
        strategy="afterInteractive"
        dangerouslySetInnerHTML={{
          __html: `
            !function(f,b,e,v,n,t,s)
            {if(f.fbq)return;n=f.fbq=function(){n.callMethod?
            n.callMethod.apply(n,arguments):n.queue.push(arguments)};
            if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
            n.queue=[];t=b.createElement(e);t.async=!0;
            t.src=v;s=b.getElementsByTagName(e)[0];
            s.parentNode.insertBefore(t,s)}(window, document,'script',
            'https://connect.facebook.net/en_US/fbevents.js');
            ${initCalls}
            fbq('track', 'PageView');
          `,
        }}
      />
      <noscript>
        {pixelIds.map((id) => (
          <img
            key={id}
            height="1"
            width="1"
            style={{ display: 'none' }}
            src={`https://www.facebook.com/tr?id=${id}&ev=PageView&noscript=1`}
            alt=""
          />
        ))}
      </noscript>
      <Suspense fallback={null}>
        <MetaPixelRouteTracker pixelIdsKey={pixelIds.join(',')} />
      </Suspense>
    </>
  );
}
