import type { MetadataRoute } from 'next';
import { fetchSeoConfig, getSiteUrl } from '../lib/seo';

const DISALLOWED_PATHS = [
  '/admin',
  '/api/',
  '/profile',
  '/sign-in',
  '/register',
  '/forgot-password',
  '/reset-password',
  '/verify-email',
  '/reactivate',
];

const PUBLIC_PATHS = ['/', '/home', '/discover', '/moments', '/chat', '/membership', '/credits', '/legal'];

const AI_CRAWLERS = [
  'OAI-SearchBot',
  'GPTBot',
  'Google-Extended',
  'PerplexityBot',
  'ClaudeBot',
  'Applebot-Extended',
];

export default async function robots(): Promise<MetadataRoute.Robots> {
  const siteUrl = getSiteUrl();
  const globalCfg = await fetchSeoConfig('global');
  const allowAi = globalCfg?.extra_meta?.allow_ai_crawlers !== false;

  const rules: MetadataRoute.Robots['rules'] = [
    {
      userAgent: '*',
      allow: PUBLIC_PATHS,
      disallow: DISALLOWED_PATHS,
    },
    ...AI_CRAWLERS.map((bot) => ({
      userAgent: bot,
      ...(allowAi
        ? { allow: PUBLIC_PATHS, disallow: DISALLOWED_PATHS }
        : { disallow: ['/'] }),
    })),
  ];

  return {
    rules,
    sitemap: `${siteUrl}/sitemap.xml`,
    host: siteUrl,
  };
}
