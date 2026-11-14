import type { Metadata } from 'next';
import ProfileContent from '@/components/ProfileContent';

export const metadata: Metadata = { title: 'IAL My Progress | Pixel Progress', robots: { index: false, follow: false } };

export default function IALProgress() { return <ProfileContent qualification="wma11" />; }
