import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Launch Offers & Special Access',
  description:
    'Explore current Shanaya launch offers, limited-time access highlights, and featured announcements.',
  alternates: { canonical: '/offers' },
  openGraph: {
    title: 'Launch Offers & Special Access | Shanaya',
    description:
      'Explore current Shanaya launch offers, limited-time access highlights, and featured announcements.',
    url: '/offers',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Launch Offers & Special Access | Shanaya',
    description:
      'Explore current Shanaya launch offers, limited-time access highlights, and featured announcements.',
  },
};

export default function OffersLayout({ children }: { children: React.ReactNode }) {
  return children;
}
