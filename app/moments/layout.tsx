import type { Metadata } from 'next';
import { buildRouteMetadata } from '../../lib/seo';
import { SeoEditorialFooter, SeoJsonLd } from '../components/SeoSection';

export async function generateMetadata(): Promise<Metadata> {
  return buildRouteMetadata('moments');
}

export default function MomentsLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SeoJsonLd routeKey="moments" />
      {children}
      <SeoEditorialFooter routeKey="moments" showFaqs />
    </>
  );
}
