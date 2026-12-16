import type { MetadataRoute } from 'next';

export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3010';
  const lastModified = new Date();
  return [
    { url: `${siteUrl}/home`, lastModified, changeFrequency: 'daily', priority: 1.0 },
    { url: `${siteUrl}/discover`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    { url: `${siteUrl}/moments`, lastModified, changeFrequency: 'weekly', priority: 0.85 },
    { url: `${siteUrl}/chat`, lastModified, changeFrequency: 'daily', priority: 0.9 },
    { url: `${siteUrl}/membership`, lastModified, changeFrequency: 'weekly', priority: 0.7 },
  ];
}
