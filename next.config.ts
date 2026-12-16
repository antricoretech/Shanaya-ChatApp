import type { NextConfig } from 'next';
const nextConfig: NextConfig = {
  // Keep local product runs away from the repository's historical .next data.
  distDir: process.env.SHANAYA_NEXT_DIST_DIR || '.next',
  compress: true,
  images: {
    formats: ['image/avif', 'image/webp'],
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
        ],
      },
    ];
  },
};
export default nextConfig;
