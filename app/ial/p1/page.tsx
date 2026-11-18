import type { Metadata } from 'next';
import QualificationHome from '@/components/QualificationHome';
import { qualificationBanks } from '@/lib/qualifications';
export const metadata: Metadata = { alternates: { canonical: '/ial/p1' }, title: 'IAL Pure Mathematics 1 Dashboard | Pixel Progress', description: 'Revise Edexcel International A Level Pure Mathematics 1 topics and track your progress.' };
export default function IALP1Home() {
  const bank = qualificationBanks().find(item => item.id === 'wma11')!;
  const questions = bank.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber }));
  return <QualificationHome qualification="wma11" questions={questions} />;
}
