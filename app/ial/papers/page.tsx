import type { Metadata } from 'next';
import QualificationPapers from '@/components/QualificationPapers';

export const metadata: Metadata = {
  alternates: { canonical: '/ial/papers' },
  title: 'Create an IAL Past Paper | Pixel Progress',
  description: 'Build a custom Edexcel International A Level Pure Mathematics 1 practice paper and matching mark scheme.',
};

export default function IALPapers() {
  return <QualificationPapers module="wma11" />;
}
