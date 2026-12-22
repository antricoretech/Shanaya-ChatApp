import type { MetadataRoute } from 'next';
import { getSiteUrl } from '../lib/seo';
import { LEGAL_POLICIES } from '../lib/legal-policies';
import { fetchPublicDiscoverPosts } from '../lib/discover-seo';

export const dynamic = 'force-dynamic';

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = getSiteUrl();
  const lastModified = new Date();
  const legalEntries: MetadataRoute.Sitemap = LEGAL_POLICIES.map((policy) => ({
    url: `${siteUrl}/legal/${policy.slug}`,
    lastModified,
    changeFrequency: 'monthly',
    priority: 0.4,
  }));
  const discoverPosts = await fetchPublicDiscoverPosts(100);
  const discoverEntries: MetadataRoute.Sitemap = discoverPosts.map((post) => ({
    url: `${siteUrl}/discover/${encodeURIComponent(post.id)}`,
    lastModified: post.created_at ? new Date(post.created_at) : lastModified,
    changeFrequency: 'weekly',
    priority: 0.75,
  }));
  return [
    { url: `${siteUrl}/home`, lastModified, changeFrequency: 'daily', priority: 1.0 },
    { url: `${siteUrl}/discover`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    ...discoverEntries,
    { url: `${siteUrl}/moments`, lastModified, changeFrequency: 'weekly', priority: 0.85 },
    { url: `${siteUrl}/chat`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    { url: `${siteUrl}/membership`, lastModified, changeFrequency: 'weekly', priority: 0.75 },
    { url: `${siteUrl}/credits`, lastModified, changeFrequency: 'weekly', priority: 0.75 },
    { url: `${siteUrl}/legal`, lastModified, changeFrequency: 'monthly', priority: 0.45 },
    ...legalEntries,
  ];
}
