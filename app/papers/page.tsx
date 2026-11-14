import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

export const metadata: Metadata = { title: 'Opening IAL Paper Generator | Pixel Progress', robots: { index: false, follow: false } };

export default function LegacyPapers() { redirect('/ial/papers'); }
