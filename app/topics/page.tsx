import type { Metadata } from 'next';
import { Suspense } from 'react';
import TopicsClient from '@/components/TopicsClient';
import { qualificationBanks } from '@/lib/qualifications';
export const metadata: Metadata = { alternates: { canonical: '/topics' }, title: 'Choose a topic | Pixel Progress', description: 'Choose a maths qualification and practise questions by topic, with mark schemes.' };
export default function Topics() {
  return <Suspense fallback={<p className="home-page surface-panel" role="status">Loading questions…</p>}><TopicsClient banks={qualificationBanks()} /></Suspense>;
}
