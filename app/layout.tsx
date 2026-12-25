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
import { ThemeProvider } from '../lib/theme-context';
import { AppShell } from './components/AppShell';
import { ThemeBootstrap } from './components/ThemeBootstrap';
import { GoogleAnalytics } from './components/GoogleAnalytics';
import { MetaPixel } from './components/MetaPixel';
import { fetchSeoConfig, getSiteUrl } from '../lib/seo';

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#FAF7F4' },
    { media: '(prefers-color-scheme: dark)', color: '#17131E' },
  ],
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
};

export async function generateMetadata(): Promise<Metadata> {
  const siteUrl = getSiteUrl();
  const globalCfg = await fetchSeoConfig('global');
  const siteName = globalCfg.extra_meta?.site_name || 'Shanaya';
  const titleTemplate = globalCfg.extra_meta?.title_template || '%s | Shanaya';
  const ogImage = globalCfg.og_image_url || '/shanaya-portrait.jpg';
  const bingVerification = globalCfg.extra_meta?.bing_verification || undefined;

  return {
    metadataBase: new URL(siteUrl),
    title: {
      default: globalCfg.meta_title || 'Shanaya — Your Private World',
      template: titleTemplate,
    },
    description: globalCfg.meta_description,
    keywords: globalCfg.keywords?.length ? globalCfg.keywords : undefined,
    authors: [{ name: 'Antricore Tech Ventures', url: 'https://antricore.in' }],
    creator: 'Antricore Tech Ventures',
    publisher: 'Antricore Tech Ventures',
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
    verification: bingVerification
      ? {
          other: { 'msvalidate.01': bingVerification },
        }
      : undefined,
    icons: {
      icon: [
        { url: '/logo.svg', type: 'image/svg+xml' },
        { url: '/icon-192.png', type: 'image/png' },
      ],
      apple: '/apple-icon.png',
    },
    appleWebApp: {
      capable: true,
      statusBarStyle: 'default',
      title: 'Shanaya',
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
        publisher: {
          '@id': 'https://antricore.in/#organization',
        },
      },
      {
        '@type': 'Organization',
        '@id': 'https://antricore.in/#organization',
        name: 'Antricore Tech Ventures',
        url: 'https://antricore.in',
        logo: `${siteUrl}/icon-512.png`,
        brand: {
          '@type': 'Brand',
          name: 'Shanaya',
          url: siteUrl,
        },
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
  const googleSiteVerification =
    process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION || 'vEUNPrb7wM9jr7W9_gqBvN-bBU_wjEp7zrIoNgbaUKc';

  return (
    <html lang="en" data-theme="atelier" data-scroll-behavior="smooth" suppressHydrationWarning className={`${plusJakarta.variable} ${cormorant.variable}`}>
      <head>
        <ThemeBootstrap />
        <meta name="google-site-verification" content={googleSiteVerification} />
        <script async src={`https://www.googletagmanager.com/gtm.js?id=${gtmId}`} />
        <script
          dangerouslySetInnerHTML={{
            __html: `
              window.dataLayer = window.dataLayer || [];
              function gtag(){dataLayer.push(arguments);}
              window.gtag = gtag;
              gtag('js', new Date());
              ${gaMeasurementId ? `gtag('config', ${JSON.stringify(gaMeasurementId).replace(/</g, '\\u003c')}, { send_page_view: false });` : ''}
            `,
          }}
        />
      </head>
      <body>
        <GoogleAnalytics />
        <MetaPixel />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
        />
        <AuthProvider>
          <ThemeProvider>
            <AppProvider>
              <AppShell>{children}</AppShell>
            </AppProvider>
          </ThemeProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
