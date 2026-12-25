import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { spawn } from 'node:child_process';
import { expect, test } from '@playwright/test';

const VIEWPORTS = [
  { name: 'compact-phone', width: 320, height: 568 },
  { name: 'common-android', width: 360, height: 800 },
  { name: 'mobile', width: 375, height: 812 },
  { name: 'modern-phone', width: 390, height: 844 },
  { name: 'large-phone', width: 430, height: 932 },
  { name: 'tablet-portrait', width: 768, height: 1024 },
  { name: 'tablet-landscape', width: 1024, height: 768 },
  { name: 'laptop', width: 1366, height: 768 },
  { name: 'desktop', width: 1920, height: 1080 },
  { name: 'large-desktop', width: 2560, height: 1440 },
];

const TEST_IMAGE = fs.readFileSync(path.join(process.cwd(), 'public', 'shanaya-home-1.jpg'));

test.describe('Launch Management E2E & Viewports', () => {
  let apiServer: http.Server;
  let nextProc: ReturnType<typeof spawn>;
  let publicAvailable = false;
  let launchOffsetMs = 4000;
  const API_PORT = 38011;
  const WEB_PORT = 33011;

  test.beforeAll(async () => {
    apiServer = http.createServer((req, res) => {
      const url = (req.url || '').split('?')[0];
      if (url === '/v1/public/launch-status') {
        const now = Date.now();
        res.writeHead(200, {
          'Content-Type': 'application/json',
          'Cache-Control': 'no-store',
        });
        res.end(
          JSON.stringify({
            launchAt: new Date(now + launchOffsetMs).toISOString(),
            serverNow: new Date(now).toISOString(),
            displayTimezone: 'Asia/Kolkata',
            launched: publicAvailable,
            publicAvailable,
            status: publicAvailable ? 'live' : 'prelaunch_active',
            countdownEnabled: true,
            automaticRedirectEnabled: true,
            headline: 'Something special is coming… ♡',
            subtitle: 'Bas thoda sa intezaar… 6 baje milte hain! ❤️',
            secondaryText: 'Your private world is almost here.',
            launchTimeLabel: 'GOING LIVE TODAY AT 6:00 PM IST',
            textAlignment: 'center',
            overlayOpacity: 0.45,
            focalPointX: 50,
            focalPointY: 50,
            imageUrl: '/api/v1/public/launch-media/launch-0123456789abcdef/master.webp',
            imageVariants: {
              '480': '/api/v1/public/launch-media/launch-0123456789abcdef/480.webp',
              '1080': '/api/v1/public/launch-media/launch-0123456789abcdef/1080.webp',
            },
            imageWidth: 2048,
            imageHeight: 2048,
            blurDataUrl: null,
          }),
        );
        return;
      }
      if (url.startsWith('/v1/public/launch-media/')) {
        res.writeHead(200, { 'Content-Type': 'image/jpeg', 'Content-Length': String(TEST_IMAGE.length) });
        res.end(TEST_IMAGE);
        return;
      }
      if (url === '/v1/ready' || url === '/v1/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end('{"status":"ok"}');
        return;
      }
      res.writeHead(publicAvailable ? 200 : 503, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ok: publicAvailable }));
    });

    await new Promise<void>((resolve) => apiServer.listen(API_PORT, '127.0.0.1', resolve));

    nextProc = spawn('npm', ['run', 'start', '--', '-p', String(WEB_PORT)], {
      cwd: process.cwd(),
      env: {
        ...process.env,
        SHANAYA_API_URL: `http://127.0.0.1:${API_PORT}`,
        SHANAYA_PUBLIC_ORIGIN: `http://localhost:${WEB_PORT}`,
      },
      stdio: 'ignore',
    });

    // Wait for Next.js to listen
    for (let i = 0; i < 40; i++) {
      try {
        const r = await fetch(`http://localhost:${WEB_PORT}/api/v1/ready`);
        if (r.ok) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 500));
    }
  });

  test.afterAll(async () => {
    nextProc?.kill('SIGTERM');
    await new Promise<void>((resolve) => apiServer.close(() => resolve()));
  });

  test('gates deep links before launch and renders cleanly across all 10 viewports', async ({ page }) => {
    publicAvailable = false;
    launchOffsetMs = 600_000;

    // Direct URL /chat must redirect temporarily (307) to /?next=%2Fchat
    const resp = await page.goto(`http://localhost:${WEB_PORT}/chat`);
    expect(resp?.status()).toBe(200);
    expect(page.url()).toContain('/?next=%2Fchat');

    const imgResp = await page.request.get(`http://localhost:${WEB_PORT}/api/v1/public/launch-media/launch-0123456789abcdef/480.webp`);
    expect(imgResp.status(), await imgResp.text()).toBe(200);

    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto(`http://localhost:${WEB_PORT}/`, { waitUntil: 'networkidle' });
      await expect(page.getByText('Something special is coming… ♡')).toBeVisible();
      await expect(page.getByText('Hours')).toBeVisible();

      await expect
        .poll(
          async () =>
            page.evaluate(() => {
              const img = document.querySelector('img[alt*="Something special"]') as HTMLImageElement | null;
              return img ? img.naturalWidth : 0;
            }),
          { message: `${vp.name} image loaded`, timeout: 5000 },
        )
        .toBeGreaterThan(0);

      const metrics = await page.evaluate(() => {
        const doc = document.documentElement;
        const img = document.querySelector('img[alt*="Something special"]') as HTMLImageElement | null;
        return {
          scrollWidth: doc.scrollWidth,
          clientWidth: doc.clientWidth,
          objectFit: img ? getComputedStyle(img).objectFit : null,
          naturalWidth: img ? img.naturalWidth : 0,
        };
      });

      expect(metrics.scrollWidth, `${vp.name} horizontal overflow`).toBeLessThanOrEqual(metrics.clientWidth);
      expect(metrics.objectFit, `${vp.name} object-contain`).toBe('contain');
      expect(metrics.naturalWidth, `${vp.name} image loaded`).toBeGreaterThan(0);
    }
  });

  test('automatically releases waiting visitor at launch time without manual refresh', async ({ page }) => {
    publicAvailable = false;
    launchOffsetMs = 2000;

    await page.goto(`http://localhost:${WEB_PORT}/?next=%2Fhome`, { waitUntil: 'networkidle' });
    await expect(page.getByText('Something special is coming… ♡')).toBeVisible();

    // Flip server state to launched when countdown reaches 0
    await new Promise((r) => setTimeout(r, 1200));
    publicAvailable = true;

    await page.waitForURL(`http://localhost:${WEB_PORT}/home`, { timeout: 10000 });
    expect(page.url()).toContain('/home');
  });
});
