import type { Metadata } from 'next';
import { Suspense } from 'react';
import LegacyRouteRedirect from '@/components/LegacyRouteRedirect';

export const metadata: Metadata = { title: 'Opening My Progress | Pixel Progress', robots: { index: false, follow: false } };

export default function LegacyProfile() { return <Suspense fallback={<p className="account-page surface-panel" role="status">Opening My Progress…</p>}><LegacyRouteRedirect kind="progress" /></Suspense>; }
