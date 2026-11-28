import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
export default {
  preprocess: vitePreprocess(),
  kit: {
    // A single page app served by the FastAPI backend from the same origin,
    // so the web app and the API share one link and no CORS is needed.
    adapter: adapter({ pages: 'build', assets: 'build', fallback: 'index.html' })
  }
};
