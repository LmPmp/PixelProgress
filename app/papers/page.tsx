import PaperGenerator from '@/components/PaperGenerator';
import { approvedCatalog } from '@/lib/papers/catalog.mjs';
export const metadata = { alternates: { canonical: '/papers' }, title: 'Create a Past Paper | Pixel Progress', description: 'Build a custom Pure Mathematics 1 practice paper and matching mark scheme.' };
export default function PapersPage() {
  const catalog = approvedCatalog();
  return <PaperGenerator questions={catalog.historyQuestions} config={{ areaByTopic: catalog.areaByTopic, historyThreshold: catalog.historyThreshold }} />;
}
