import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeProvider, normalizeTheme, useTheme } from '../lib/theme-context';

const mockRequest = vi.fn();
let mockUser: { id: string; display_name: string } | null = null;

vi.mock('../lib/auth-context', () => ({
  useAuth: () => ({
    user: mockUser,
    transport: { request: mockRequest },
  }),
}));

function ThemeHarness() {
  const { theme, source, setTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme-val">{theme}</span>
      <span data-testid="theme-source">{source}</span>
      <button onClick={() => setTheme('rose-midnight')}>Set Rose</button>
      <button onClick={() => setTheme('atelier')}>Set Atelier</button>
    </div>
  );
}

describe('ThemeProvider & normalization', () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    mockUser = null;
    mockRequest.mockReset();
    window.localStorage.clear();
    document.cookie = 'shanaya_theme=; Path=/; Max-Age=0';
    document.documentElement.dataset.theme = 'atelier';
  });

  it('normalizes unknown values to atelier', () => {
    expect(normalizeTheme('atelier')).toBe('atelier');
    expect(normalizeTheme('rose-midnight')).toBe('rose-midnight');
    expect(normalizeTheme('invalid')).toBe('atelier');
    expect(normalizeTheme(null)).toBe('atelier');
  });

  it('defaults to atelier and switches immediately for guests', () => {
    render(
      <ThemeProvider>
        <ThemeHarness />
      </ThemeProvider>,
    );
    expect(screen.getByTestId('theme-val').textContent).toBe('atelier');
    fireEvent.click(screen.getByText('Set Rose'));
    expect(screen.getByTestId('theme-val').textContent).toBe('rose-midnight');
    expect(document.documentElement.dataset.theme).toBe('rose-midnight');
    expect(mockRequest).not.toHaveBeenCalled();
  });

  it('syncs from /me/appearance on sign-in and persists updates via PATCH', async () => {
    mockUser = { id: 'user-1', display_name: 'Niraj' };
    mockRequest
      .mockResolvedValue({ theme: 'atelier', source: 'account' })
      .mockResolvedValueOnce({ theme: 'rose-midnight', source: 'account' })
      .mockResolvedValueOnce({ theme: 'atelier', source: 'account' });

    render(
      <ThemeProvider>
        <ThemeHarness />
      </ThemeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('theme-val').textContent).toBe('rose-midnight');
    });
    expect(mockRequest).toHaveBeenCalledWith('/me/appearance');

    fireEvent.click(screen.getByText('Set Atelier'));
    await waitFor(() => {
      expect(mockRequest).toHaveBeenCalledWith('/me/appearance', {
        method: 'PATCH',
        body: JSON.stringify({ theme: 'atelier' }),
      });
    });
    expect(screen.getByTestId('theme-val').textContent).toBe('atelier');
  });
});
