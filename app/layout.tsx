import type { Metadata, Viewport } from 'next';
import { Cormorant_Garamond, Plus_Jakarta_Sans } from 'next/font/google';
import './globals.css';

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-dm',
  display: 'swap',
});

const cormorant = Cormorant_Garamond({
  subsets: ['latin'],
  weight: ['500', '600', '700'],
  variable: '--font-cormorant',
  display: 'swap',
});
import { AuthProvider } from '../lib/auth-context';
import { AppProvider } from '../lib/app-context';
import { AppShell } from './components/AppShell';
import { GoogleAnalytics } from './components/GoogleAnalytics';
import { fetchSeoConfig, getSiteUrl } from '../lib/seo';

export const viewport: Viewport = {
  themeColor: '#17131e',
  width: 'device-width',
  initialScale: 1,
};

export async function generateMetadata(): Promise<Metadata> {
  const siteUrl = getSiteUrl();
  const globalCfg = await fetchSeoConfig('global');
  const siteName = globalCfg.extra_meta?.site_name || 'Shanaya';
  const titleTemplate = globalCfg.extra_meta?.title_template || '%s | Shanaya';
  const ogImage = globalCfg.og_image_url || '/shanaya-portrait.jpg';
  const googleVerification =
    globalCfg.extra_meta?.google_verification ||
    process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION ||
    'vEUNPrb7wM9jr7W9_gqBvN-bBU_wjEp7zrIoNgbaUKc';
  const bingVerification = globalCfg.extra_meta?.bing_verification || undefined;

  return {
    metadataBase: new URL(siteUrl),
    title: {
      default: globalCfg.meta_title || 'Shanaya — Your Private World',
      template: titleTemplate,
    },
    description: globalCfg.meta_description,
    keywords: globalCfg.keywords?.length ? globalCfg.keywords : undefined,
    authors: [{ name: siteName }],
    creator: siteName,
    publisher: siteName,
    alternates: {
      canonical: globalCfg.canonical_path || '/',
    },
    openGraph: {
      type: 'website',
      locale: globalCfg.extra_meta?.locale || 'en_IN',
      url: '/',
      siteName,
      title: globalCfg.og_title || globalCfg.meta_title,
      description: globalCfg.og_description || globalCfg.meta_description,
      images: [
        {
          url: ogImage,
          width: 900,
          height: 1200,
          alt: 'Shanaya Mehra',
        },
      ],
    },
    twitter: {
      card: 'summary_large_image',
      creator: globalCfg.extra_meta?.twitter_handle || undefined,
      title: globalCfg.og_title || globalCfg.meta_title,
      description: globalCfg.og_description || globalCfg.meta_description,
      images: [ogImage],
    },
    robots: {
      index: globalCfg.robots_index,
      follow: globalCfg.robots_follow,
      googleBot: {
        index: globalCfg.robots_index,
        follow: globalCfg.robots_follow,
        'max-image-preview': 'large',
        'max-snippet': -1,
        'max-video-preview': -1,
      },
    },
    verification:
      googleVerification || bingVerification
        ? {
            google: googleVerification,
            other: bingVerification ? { 'msvalidate.01': bingVerification } : undefined,
          }
        : undefined,
    icons: {
      icon: [
        { url: '/logo.svg', type: 'image/svg+xml' },
        { url: '/icon-192.png', type: 'image/png' },
      ],
      apple: '/apple-icon.png',
    },
  };
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const siteUrl = getSiteUrl();
  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebSite',
        name: 'Shanaya — Your Private World',
        url: siteUrl,
        description:
          'A private space for personal conversations, exclusive Moments, and curated Discover reels with Shanaya Mehra.',
        inLanguage: ['en', 'hi', 'gu', 'mr', 'pa'],
      },
      {
        '@type': 'Organization',
        name: 'Shanaya',
        url: siteUrl,
        logo: `${siteUrl}/icon-512.png`,
      },
      {
        '@type': 'Person',
        name: 'Shanaya Mehra',
        description:
          'A 22-year-old luxury bikini and resort wear designer based in Delhi, showcasing high-end aquatic fashion.',
        image: `${siteUrl}/shanaya-portrait.jpg`,
        homeLocation: {
          '@type': 'Place',
          name: 'Delhi, India',
        },
      },
    ],
  };

  const gtmId = process.env.NEXT_PUBLIC_GTM_ID || 'GTM-WZS2F6VG';
  const gaMeasurementId = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID || '';

  return (
    <html lang="en" className={`${plusJakarta.variable} ${cormorant.variable}`}>
      <head>
        <script async src={`https://www.googletagmanager.com/gtm.js?id=${gtmId}`} />
        <script
          dangerouslySetInnerHTML={{
            __html: `
              window.dataLayer = window.dataLayer || [];
              function gtag(){dataLayer.push(arguments);}
              window.gtag = gtag;
              gtag('js', new Date());
              ${gaMeasurementId ? `gtag('config', '${gaMeasurementId}', { send_page_view: false });` : ''}
            `,
          }}
        />
      </head>
      <body>
        <GoogleAnalytics />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
        <AuthProvider>
          <AppProvider>
            <AppShell>{children}</AppShell>
          </AppProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
