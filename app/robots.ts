import type { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: '*',
      allow: '/',
      disallow: [
        '/admin',
        '/account',
        '/profile',
        '/igcse/progress',
        '/ial/progress',
        '/login',
        '/signup',
        '/reset-password',
        '/api/',
      ],
    },
    sitemap: 'https://pixelprogress.org/sitemap.xml',
    host: 'https://pixelprogress.org',
  };
}
