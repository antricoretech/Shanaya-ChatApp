import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AppProvider, useShanaya } from '../lib/app-context';
import { media, releases, tiers } from '../lib/data';
import { canUnlock, initialState, readPersistedState, validatePersistedState } from '../lib/state';
import { Sidebar } from '../app/components/Sidebar';
import { MobileNavigation } from '../app/components/MobileNavigation';
import { ChatInterface } from '../app/components/ChatInterface';
import { MediaGallery } from '../app/components/MediaGallery';
import { MembershipCard } from '../app/components/MembershipCard';
import { ReleaseCard } from '../app/components/ReleaseCard';
import { MediaCard } from '../app/components/MediaCard';
import { Modal } from '../app/components/Modal';

function TestApp({ children }: { children: React.ReactNode }) { return <AppProvider>{children}</AppProvider>; }
function StateProbe() {
  const { state, toggleFavorite, toggleReminder, switchPlan } = useShanaya();
  return <div><output aria-label="plan">{state.plan}</output><output aria-label="favorites">{state.favorites.join(',')}</output><output aria-label="reminders">{state.reminders.join(',')}</output><button onClick={() => toggleFavorite('rose')}>toggle favorite</button><button onClick={() => toggleReminder('moon')}>toggle reminder</button><button onClick={() => switchPlan('Premium')}>switch plan</button></div>;
}

beforeEach(() => window.localStorage.clear());
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('frontend foundation', () => {
  it('provides dedicated desktop and mobile navigation destinations', () => {
    render(<><Sidebar active="home"/><MobileNavigation active="home" menuOpen={false} onClose={vi.fn()}/></>);
    for (const route of ['/home', '/chat', '/moments', '/discover', '/membership', '/profile']) {
      expect(document.querySelector(`a[href="${route}"]`)).toBeInTheDocument();
    }
    expect(screen.getAllByRole('link', { name: 'Home' })[0]).toHaveAttribute('aria-current', 'page');
  });

  it('submits chat messages and shows the user message', async () => {
    const user = userEvent.setup();
    render(<TestApp><ChatInterface/></TestApp>);
    const input = screen.getByRole('textbox', { name: 'Message Shanaya' });
    await user.type(input, 'Tell me a story');
    await user.click(screen.getByRole('button', { name: 'Send message' }));
    expect(await screen.findByText('Tell me a story')).toBeInTheDocument();
  });

  it('toggles a media favourite in gallery state', async () => {
    const user = userEvent.setup();
    render(<TestApp><MediaGallery/></TestApp>);
    await user.click((await screen.findAllByRole('button', { name: 'Add favourite' }))[0]);
    expect(await screen.findByRole('button', { name: 'Remove favourite' })).toHaveAttribute('aria-pressed', 'true');
    await user.click(screen.getByRole('button', { name: 'favorites' }));
    expect(screen.getByRole('heading', { name: 'Golden Hour' })).toBeInTheDocument();
  });

  it('denies photo unlock when the selected plan quota is exhausted', () => {
    const saturated = { ...initialState, plan: 'Free' as const, unlocked: ['golden', 'city', 'portrait'] };
    expect(canUnlock(media.find(item => item.id === 'rose')!, saturated)).toEqual({ allowed: false, reason: 'quota' });
  });

  it('confirms and applies a mock subscription switch', async () => {
    const user = userEvent.setup();
    render(<TestApp><MembershipCard subscription={tiers[1]}/><StateProbe/></TestApp>);
    await user.click(screen.getByRole('button', { name: 'Select Premium' }));
    await user.click(screen.getByRole('button', { name: 'Confirm preview switch' }));
    expect(screen.getByLabelText('plan')).toHaveTextContent('Premium');
  });

  it('saves release reminders locally', async () => {
    const user = userEvent.setup();
    render(<TestApp><ReleaseCard release={releases[0]}/><StateProbe/></TestApp>);
    await user.click(screen.getByRole('button', { name: 'Remind me' }));
    expect(screen.getByRole('button', { name: 'Reminder saved' })).toBeInTheDocument();
    expect(screen.getByLabelText('reminders')).toHaveTextContent('moon');
  });

  it('validates corrupt and legacy browser data before use', () => {
    expect(validatePersistedState({ plan: 'unknown', unlocked: ['missing'], favorites: [false], messages: null })).toEqual(initialState);
    const migrated = validatePersistedState({ plan: 'Premium', name: 'A friend', memory: true, notifications: true, unlocked: ['rose'], favorites: ['city'], reminders: ['moon'], messages: [{ id: 7, who: 'user', text: 'hello' }] });
    expect(migrated.user.name).toBe('A friend');
    expect(migrated.preferences).toEqual({ memory: true, notifications: true });
    expect(migrated.messages[0]).toMatchObject({ id: '7', who: 'user', text: 'hello' });
    expect(readPersistedState({ getItem: () => '{broken json' })).toEqual(initialState);
  });

  it('persists updated state in browser storage', async () => {
    render(<TestApp><StateProbe/></TestApp>);
    fireEvent.click(screen.getByRole('button', { name: 'toggle favorite' }));
    await waitFor(() => expect(JSON.parse(window.localStorage.getItem('shanaya-demo-v1')!).favorites).toContain('rose'));
  });

  it('supports Space activation for a media card', async () => {
    const onOpen = vi.fn();
    const user = userEvent.setup();
    render(<MediaCard item={media[0]} unlocked={false} favorite={false} onOpen={onOpen} onFavorite={vi.fn()}/>);
    screen.getByRole('button', { name: 'View Golden Hour' }).focus();
    await user.keyboard(' ');
    expect(onOpen).toHaveBeenCalledOnce();
  });

  it('closes dialogs on Escape and restores focus', async () => {
    function Harness() {
      const [open, setOpen] = useState(false);
      return <><button onClick={() => setOpen(true)}>Open dialog</button><Modal open={open} title="Dialog title" onClose={() => setOpen(false)}><button>Dialog action</button></Modal></>;
    }
    const user = userEvent.setup();
    render(<Harness/>);
    const trigger = screen.getByRole('button', { name: 'Open dialog' });
    await user.click(trigger);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(trigger).toHaveFocus();
  });
});
