import type { Metadata } from 'next';
import { buildRouteMetadata } from '../../lib/seo';
import { SeoEditorialFooter, SeoJsonLd } from '../components/SeoSection';

export async function generateMetadata(): Promise<Metadata> {
  return buildRouteMetadata('home');
}

export default function HomeLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SeoJsonLd routeKey="home" />
      {children}
      <SeoEditorialFooter routeKey="home" showFaqs />
    </>
  );
}
