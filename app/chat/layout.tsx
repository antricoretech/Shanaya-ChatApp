import type { Metadata } from 'next';
import { buildRouteMetadata } from '../../lib/seo';
import { SeoJsonLd } from '../components/SeoSection';

export async function generateMetadata(): Promise<Metadata> {
  return buildRouteMetadata('chat');
}

export default function ChatLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SeoJsonLd routeKey="chat" />
      {children}
    </>
  );
}
