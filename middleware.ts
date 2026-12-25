import { NextRequest, NextResponse } from 'next/server';

const STATIC_OR_EXEMPT_PREFIXES = [
  '/_next/',
  '/api/v1/',
  '/audio/',
  '/admin',
  '/icon-',
];

const STATIC_EXACT = new Set([
  '/favicon.ico',
  '/apple-icon.png',
  '/logo.svg',
  '/quietchat-icon.png',
  '/bimi-logo.svg',
  '/manifest.webmanifest',
  '/robots.txt',
  '/sitemap.xml',
  '/sw.js',
]);

function isSafeRelativePath(target: string | null): string | null {
  if (!target) return null;
  if (!target.startsWith('/') || target.startsWith('//')) return null;
  if (target.startsWith('/launch')) return '/home';
  return target;
}

function buildPublicUrl(pathAndQuery: string, request: NextRequest): URL {
  const configuredOrigin = process.env.SHANAYA_PUBLIC_ORIGIN?.trim();
  if (configuredOrigin) {
    return new URL(pathAndQuery, configuredOrigin);
  }
  const forwardedHost = request.headers.get('x-forwarded-host');
  const forwardedProto = request.headers.get('x-forwarded-proto');
  if (forwardedHost) {
    const proto = (forwardedProto || 'https').split(',')[0].trim();
    const host = forwardedHost.split(',')[0].trim();
    return new URL(pathAndQuery, `${proto}://${host}`);
  }
  return new URL(pathAndQuery, request.nextUrl.origin);
}

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (
    STATIC_EXACT.has(pathname) ||
    STATIC_OR_EXEMPT_PREFIXES.some((p) => pathname === p || pathname.startsWith(p))
  ) {
    return NextResponse.next();
  }

  const upstreamBase = (process.env.SHANAYA_API_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '');
  let publicAvailable = true;

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1500);
    const res = await fetch(`${upstreamBase}/v1/public/launch-status`, {
      cache: 'no-store',
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    });
    clearTimeout(timer);
    if (res.ok) {
      const data = (await res.json()) as { publicAvailable?: boolean };
      if (typeof data.publicAvailable === 'boolean') {
        publicAvailable = data.publicAvailable;
      }
    }
  } catch {
    publicAvailable = true;
  }

  if (!publicAvailable) {
    if (pathname === '/' || pathname === '/launch') {
      const res = NextResponse.next();
      res.headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0');
      return res;
    }
    const intended = pathname + (search || '');
    const res = NextResponse.redirect(buildPublicUrl(`/?next=${encodeURIComponent(intended)}`, request), 307);
    res.headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0');
    return res;
  }

  if (pathname === '/launch') {
    const nextDest = isSafeRelativePath(request.nextUrl.searchParams.get('next')) || '/home';
    const res = NextResponse.redirect(buildPublicUrl(nextDest, request), 307);
    res.headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0');
    return res;
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
};
