import type { Metadata } from 'next';
import PaperGenerator from '@/components/PaperGenerator';
import { approvedCatalog } from '@/lib/papers/catalog.mjs';

export const metadata: Metadata = {
  alternates: { canonical: '/ial/papers' },
  title: 'Create an IAL Past Paper | Pixel Progress',
  description: 'Build a custom Edexcel International A Level Pure Mathematics 1 practice paper and matching mark scheme.',
};

export default function IALPapers() {
  const catalog = approvedCatalog();
  return <PaperGenerator questions={catalog.historyQuestions} config={{ areaByTopic: catalog.areaByTopic, historyThreshold: catalog.historyThreshold }} />;
}
