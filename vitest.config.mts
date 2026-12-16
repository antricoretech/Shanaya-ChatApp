import react from '@vitejs/plugin-react';
import { configDefaults, defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./tests/setup.tsx'],
    clearMocks: true,
    exclude: [...configDefaults.exclude, 'apps/api/**', 'tests/browser/**'],
  },
});
