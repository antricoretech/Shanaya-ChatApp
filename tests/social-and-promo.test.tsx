import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { FollowShanayaCard } from '../app/components/FollowShanayaCard';
import { QUIET_CHAT_SOCIAL_LINKS, SHANAYA_SOCIAL_LINKS } from '../app/components/SocialLinks';
import { QUIET_CHAT_PLAY_STORE_URL } from '../app/components/AppPromotionPill';

describe('FollowShanayaCard (SocialLinks & Quiet Chat AppPromotionPill)', () => {
  afterEach(() => {
    cleanup();
  });

  it('renders verified Instagram and Facebook external links for Shanaya and Quiet Chat', () => {
    render(<FollowShanayaCard />);
    const ig = screen.getByRole('link', { name: /Follow Shanaya on Instagram/i });
    const fb = screen.getByRole('link', { name: /Follow Shanaya on Facebook/i });
    expect(ig.getAttribute('href')).toBe(SHANAYA_SOCIAL_LINKS.instagram);
    expect(fb.getAttribute('href')).toBe(SHANAYA_SOCIAL_LINKS.facebook);
    expect(ig.getAttribute('rel')).toBe('noopener noreferrer');
    expect(fb.getAttribute('rel')).toBe('noopener noreferrer');

    const qcIg = screen.getByRole('link', { name: /Follow Quiet Chat on Instagram/i });
    const qcFb = screen.getByRole('link', { name: /Follow Quiet Chat on Facebook/i });
    expect(qcIg.getAttribute('href')).toBe(QUIET_CHAT_SOCIAL_LINKS.instagram);
    expect(qcFb.getAttribute('href')).toBe(QUIET_CHAT_SOCIAL_LINKS.facebook);
    expect(qcIg.getAttribute('rel')).toBe('noopener noreferrer');
    expect(qcFb.getAttribute('rel')).toBe('noopener noreferrer');
  });

  it('expands Quiet Chat pill on tap/click and collapses on Escape', () => {
    render(<FollowShanayaCard />);
    const trigger = screen.getByRole('button', { name: /Quiet Chat/i });
    expect(trigger.getAttribute('aria-expanded')).toBe('false');

    fireEvent.click(trigger);
    expect(trigger.getAttribute('aria-expanded')).toBe('true');

    const playLink = screen.getByRole('link', { name: /Quiet Chat on Google Play/i });
    expect(playLink.getAttribute('href')).toBe(QUIET_CHAT_PLAY_STORE_URL);
    expect(playLink.getAttribute('tabindex')).toBe('0');

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(trigger.getAttribute('aria-expanded')).toBe('false');
  });
});
