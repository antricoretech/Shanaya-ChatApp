import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { DiscoverReelsFeed } from '../../components/DiscoverReelsFeed';
import { fetchPublicDiscoverPost, fetchPublicDiscoverPosts } from '../../../lib/discover-seo';
import { getSiteUrl } from '../../../lib/seo';

export const dynamic = 'force-dynamic';

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const decodedId = decodeURIComponent(id);
  const siteUrl = getSiteUrl();
  const post = await fetchPublicDiscoverPost(decodedId);

  if (!post) {
    return {
      title: 'Discover — Shanaya',
      alternates: { canonical: `${siteUrl}/discover` },
    };
  }

  const title = `${post.title} — Shanaya`;
  const description =
    post.caption?.trim() ||
    'Explore this curated look and exclusive Moment from Shanaya Mehra.';
  const rawImage = post.poster_url || post.media_urls?.[0] || '/shanaya-portrait.jpg';
  const ogImage = rawImage.startsWith('http')
    ? rawImage
    : `${siteUrl}${rawImage.startsWith('/') ? '' : '/'}${rawImage}`;
  const canonicalUrl = `${siteUrl}/discover/${encodeURIComponent(post.id)}`;

  return {
    title,
    description,
    alternates: { canonical: canonicalUrl },
    openGraph: {
      title,
      description,
      url: canonicalUrl,
      type: 'article',
      images: [{ url: ogImage, alt: post.title }],
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: [ogImage],
    },
  };
}

export default async function DiscoverPostPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const decodedId = decodeURIComponent(id);
  const allPosts = await fetchPublicDiscoverPosts(100);
  const post = allPosts.find((item) => item.id === decodedId) ?? null;
  if (!post) {
    notFound();
  }
  const orderedPosts = [post, ...allPosts.filter((item) => item.id !== post.id)];

  const siteUrl = getSiteUrl();
  const canonicalUrl = `${siteUrl}/discover/${encodeURIComponent(post.id)}`;
  const rawImage = post.poster_url || post.media_urls?.[0] || '/shanaya-portrait.jpg';
  const imageUrl = rawImage.startsWith('http')
    ? rawImage
    : `${siteUrl}${rawImage.startsWith('/') ? '' : '/'}${rawImage}`;

  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': post.kind === 'reel' ? 'VideoObject' : 'ImageObject',
    name: post.title,
    description: post.caption || post.title,
    url: canonicalUrl,
    contentUrl: imageUrl,
    thumbnailUrl: imageUrl,
    uploadDate: post.created_at || undefined,
    creditText: 'Shanaya Mehra',
    copyrightNotice: `© ${new Date().getFullYear()} Shanaya. All rights reserved.`,
    license: `${siteUrl}/legal/terms`,
    acquireLicensePage: `${siteUrl}/legal/terms`,
    creator: {
      '@type': 'Person',
      name: 'Shanaya Mehra',
    },
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c'),
        }}
      />
      <DiscoverReelsFeed initialPostId={post.id} initialPosts={orderedPosts} />
    </>
  );
}
