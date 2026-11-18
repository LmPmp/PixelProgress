import type { Metadata } from 'next';
import ProfileContent from '@/components/ProfileContent';
export const metadata: Metadata = { title: 'IAL Statistics 1 Progress | Pixel Progress', robots: { index: false, follow: false } };
export default function IALS1Progress() { return <ProfileContent qualification="wst01" />; }
