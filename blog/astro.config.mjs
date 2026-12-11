import { defineConfig } from 'astro/config';

// GitHub Pages: served under https://kanmegnetabouguie.github.io/procurement-order-planner/
// Bilingual (EN + FR): French is the default locale at the root, English under /en/.
export default defineConfig({
  site: 'https://kanmegnetabouguie.github.io',
  base: '/procurement-order-planner',
  i18n: {
    defaultLocale: 'fr',
    locales: ['fr', 'en'],
    routing: {
      prefixDefaultLocale: false,
    },
  },
});
