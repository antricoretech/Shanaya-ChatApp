import React from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LaunchExperience, type LaunchStatusPayload } from '../app/components/launch/LaunchExperience';

afterEach(cleanup);

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: vi.fn(),
  }),
}));

const BASE_PAYLOAD: LaunchStatusPayload = {
  launchAt: new Date(Date.now() + 3665 * 1000).toISOString(),
  serverNow: new Date().toISOString(),
  displayTimezone: 'Asia/Kolkata',
  launched: false,
  publicAvailable: false,
  status: 'prelaunch_active',
  countdownEnabled: true,
  automaticRedirectEnabled: true,
  headline: 'Something special is coming… ♡',
  subtitle: 'Bas thoda sa intezaar… 6 baje milte hain! ❤️',
  secondaryText: 'Your private world is almost here.',
  launchTimeLabel: 'GOING LIVE TODAY AT 6:00 PM IST',
  textAlignment: 'center',
  overlayOpacity: 0.45,
  focalPointX: 50,
  focalPointY: 50,
  imageUrl: '/api/v1/public/launch-media/launch-0123456789abcdef/master.webp',
  imageVariants: {
    '480': '/api/v1/public/launch-media/launch-0123456789abcdef/480.webp',
    '1080': '/api/v1/public/launch-media/launch-0123456789abcdef/1080.webp',
  },
  imageWidth: 2048,
  imageHeight: 2048,
  blurDataUrl: null,
};

describe('LaunchExperience', () => {
  it('renders responsive contained hero image, copy, and countdown', () => {
    render(<LaunchExperience initialData={BASE_PAYLOAD} previewMode />);
    expect(screen.getByText('Something special is coming… ♡')).toBeTruthy();
    expect(screen.getByText('GOING LIVE TODAY AT 6:00 PM IST')).toBeTruthy();
    expect(screen.getByText('Hours')).toBeTruthy();
    expect(screen.getByText('Minutes')).toBeTruthy();
    expect(screen.getByText('Seconds')).toBeTruthy();
    const img = screen.getByAltText('Something special is coming… ♡') as HTMLImageElement;
    expect(img.className).toContain('object-contain');
    expect(img.getAttribute('srcset')).toContain('480w');
    expect(img.getAttribute('srcset')).toContain('1080w');
  });

  it('renders gracefully without an image', () => {
    render(
      <LaunchExperience
        initialData={{ ...BASE_PAYLOAD, imageUrl: null, imageVariants: {} }}
        previewMode
      />,
    );
    expect(screen.getByText('Something special is coming… ♡')).toBeTruthy();
    expect(screen.queryByAltText('Something special is coming… ♡')).toBeNull();
  });
});
