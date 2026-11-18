import type { Metadata } from 'next';
import QualificationPapers from '@/components/QualificationPapers';

export const metadata: Metadata = {
  alternates: { canonical: '/ial/s1/papers' },
  title: 'Create an IAL Statistics 1 Past Paper | Pixel Progress',
  description: 'Build a custom Edexcel International A Level Statistics 1 (WST01) practice paper and matching mark scheme.',
};

export default function IALS1Papers() {
  return <QualificationPapers module="wst01" />;
}
