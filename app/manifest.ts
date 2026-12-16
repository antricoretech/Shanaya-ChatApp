import type { MetadataRoute } from 'next';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Shanaya — Your Private World',
    short_name: 'Shanaya',
    description:
      'A safe space to unwind with a playful spark. Private conversations, Moments, and Discover reels.',
    start_url: '/home',
    display: 'standalone',
    background_color: '#17131e',
    theme_color: '#17131e',
    icons: [
      {
        src: '/shanaya-portrait.jpg',
        sizes: '512x512',
        type: 'image/jpeg',
      },
    ],
  };
}
