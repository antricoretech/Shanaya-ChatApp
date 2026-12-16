import type { Metadata } from 'next';
import { buildRouteMetadata } from '../../lib/seo';
import { SeoEditorialFooter, SeoJsonLd } from '../components/SeoSection';

export async function generateMetadata(): Promise<Metadata> {
  return buildRouteMetadata('membership');
}

export default function MembershipLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SeoJsonLd routeKey="membership" />
      {children}
      <SeoEditorialFooter routeKey="membership" showFaqs />
    </>
  );
}
