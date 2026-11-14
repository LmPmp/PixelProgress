import type { Metadata } from 'next';
import QualificationTopics from '@/components/QualificationTopics';

export const metadata: Metadata = {
  alternates: { canonical: '/igcse/topics' },
  title: 'IGCSE Maths Topics | Pixel Progress',
  description: 'Choose an Edexcel International GCSE Mathematics A topic and practise past-paper questions.',
};

export default function IGCSETopics() { return <QualificationTopics qualification="4ma1" />; }
