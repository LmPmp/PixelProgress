import type { Metadata } from 'next';
import QualificationTopics from '@/components/QualificationTopics';

export const metadata: Metadata = {
  alternates: { canonical: '/ial/topics' },
  title: 'IAL Maths Topics | Pixel Progress',
  description: 'Choose an Edexcel International A Level Pure Mathematics 1 topic and practise exam questions.',
};

export default function IALTopics() { return <QualificationTopics qualification="wma11" />; }
