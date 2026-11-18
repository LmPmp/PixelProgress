import type { Metadata } from 'next';
import QualificationHome from '@/components/QualificationHome';
import { qualificationBanks } from '@/lib/qualifications';

export const metadata: Metadata = { alternates: { canonical: '/ial/s1' }, title: 'IAL Statistics 1 Dashboard | Pixel Progress', description: 'Revise Edexcel International A Level Statistics 1 topics and track your progress.' };

export default function IALS1Home() {
  const bank = qualificationBanks().find(item => item.id === 'wst01')!;
  const questions = bank.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber }));
  return <QualificationHome qualification="wst01" questions={questions} />;
}
