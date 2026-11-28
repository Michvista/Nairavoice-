import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [tailwindcss(), sveltekit()],
  server: {
    // During development the API runs on its own port.
    proxy: { '/v1': 'http://localhost:8000', '/healthz': 'http://localhost:8000' }
  },
  test: { include: ['src/**/*.test.ts'] }
});
