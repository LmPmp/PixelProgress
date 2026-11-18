import type { Metadata } from 'next';
import IALUnitChooser from '@/components/IALUnitChooser';

export const metadata: Metadata = {
  alternates: { canonical: '/ial' },
  title: 'IAL Maths Units | Pixel Progress',
  description: 'Choose an Edexcel International A Level Mathematics unit.',
};

export default function IALHome() { return <IALUnitChooser />; }
