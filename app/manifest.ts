import type { MetadataRoute } from 'next';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Shanaya — Your Private World',
    short_name: 'Shanaya',
    description:
      'A private space for natural conversations, personalized memory, exclusive Moments, and curated Discover reels.',
    start_url: '/home',
    display: 'standalone',
    background_color: '#17131e',
    theme_color: '#17131e',
    icons: [
      {
        src: '/icon-192.png',
        sizes: '192x192',
        type: 'image/png',
      },
      {
        src: '/icon-512.png',
        sizes: '512x512',
        type: 'image/png',
      },
    ],
  };
}
