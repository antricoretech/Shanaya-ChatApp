import type { Config } from 'tailwindcss';
export default {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}', './lib/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        raised: 'var(--raised)',
        text: 'var(--text)',
        muted: 'var(--muted)',
        accent: 'var(--accent)',
        'on-accent': 'var(--on-accent)',
        selected: 'var(--selected)',
        border: 'var(--border)',
        success: 'var(--success)',
        danger: 'var(--danger)',
        warning: 'var(--warning)',
        midnight: 'var(--bg)',
        plum: 'var(--raised)',
        rose: 'var(--accent)',
        blush: 'var(--accent)',
        ivory: 'var(--text)',
        lavender: 'var(--muted)',
        charcoal: 'var(--surface)',
        champagne: 'var(--champagne)',
      },
      fontFamily: {
        sans: ['var(--font-dm)', 'sans-serif'],
        serif: ['var(--font-cormorant)', 'Georgia', 'serif'],
      },
      boxShadow: {
        glow: 'var(--shadow-glow)',
      },
    },
  },
  plugins: [],
} satisfies Config;
