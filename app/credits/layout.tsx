import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Credits & Wallet — Shanaya',
  description:
    'Manage your Shanaya credit balance, non-expiring credit packs, content packs, and transaction history.',
  keywords: ['Shanaya credits', 'Shanaya wallet', 'credit packs', 'exclusive Moments', 'Shanaya Mehra'],
  alternates: { canonical: '/credits' },
  openGraph: {
    title: 'Credits & Wallet — Shanaya',
    description:
      'Manage your Shanaya credit balance, non-expiring credit packs, content packs, and transaction history.',
    url: '/credits',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Credits & Wallet — Shanaya',
    description:
      'Manage your Shanaya credit balance, non-expiring credit packs, and exclusive Moments.',
  },
};

export default function CreditsLayout({ children }: { children: React.ReactNode }) {
  return children;
}
