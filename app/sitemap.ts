import type { MetadataRoute } from 'next';

export default function sitemap(): MetadataRoute.Sitemap {
  const base = 'https://pixelprogress.org';

  return [
    { url: base, changeFrequency: 'weekly', priority: 1 },
    { url: `${base}/igcse`, changeFrequency: 'weekly', priority: 0.9 },
    { url: `${base}/igcse/topics`, changeFrequency: 'weekly', priority: 0.9 },
    { url: `${base}/ial`, changeFrequency: 'weekly', priority: 0.8 },
    { url: `${base}/ial/topics`, changeFrequency: 'weekly', priority: 0.8 },
    { url: `${base}/ial/papers`, changeFrequency: 'monthly', priority: 0.7 },
    { url: `${base}/ial/s1/papers`, changeFrequency: 'monthly', priority: 0.7 },
  ];
}
