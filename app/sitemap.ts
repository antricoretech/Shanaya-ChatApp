import type { MetadataRoute } from 'next';
import { getSiteUrl } from '../lib/seo';
import { LEGAL_POLICIES } from '../lib/legal-policies';

export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = getSiteUrl();
  const lastModified = new Date();
  const legalEntries: MetadataRoute.Sitemap = LEGAL_POLICIES.map((policy) => ({
    url: `${siteUrl}/legal/${policy.slug}`,
    lastModified,
    changeFrequency: 'monthly',
    priority: 0.4,
  }));
  return [
    { url: `${siteUrl}/home`, lastModified, changeFrequency: 'daily', priority: 1.0 },
    { url: `${siteUrl}/discover`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    { url: `${siteUrl}/moments`, lastModified, changeFrequency: 'weekly', priority: 0.85 },
    { url: `${siteUrl}/chat`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    { url: `${siteUrl}/membership`, lastModified, changeFrequency: 'weekly', priority: 0.75 },
    { url: `${siteUrl}/credits`, lastModified, changeFrequency: 'weekly', priority: 0.75 },
    { url: `${siteUrl}/legal`, lastModified, changeFrequency: 'monthly', priority: 0.45 },
    ...legalEntries,
  ];
}
