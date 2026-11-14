import type { Metadata } from 'next';
import ProfileContent from '@/components/ProfileContent';

export const metadata: Metadata = { title: 'IGCSE My Progress | Pixel Progress', robots: { index: false, follow: false } };

export default function IGCSEProgress() { return <ProfileContent qualification="4ma1" />; }
