import type { Metadata } from 'next';
import { Suspense } from 'react';
import LegacyRouteRedirect from '@/components/LegacyRouteRedirect';

export const metadata: Metadata = { title: 'Opening topic practice | Pixel Progress', robots: { index: false, follow: false } };

export default function LegacyTopics() { return <Suspense fallback={<p className="account-page surface-panel" role="status">Opening topic practice…</p>}><LegacyRouteRedirect kind="topics" /></Suspense>; }
