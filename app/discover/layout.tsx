import type { Metadata } from 'next';
import { buildRouteMetadata } from '../../lib/seo';
import { SeoEditorialFooter, SeoJsonLd } from '../components/SeoSection';

export async function generateMetadata(): Promise<Metadata> {
  return buildRouteMetadata('discover');
}

export default function DiscoverLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SeoJsonLd routeKey="discover" />
      {children}
      <SeoEditorialFooter routeKey="discover" showFaqs />
    </>
  );
}
