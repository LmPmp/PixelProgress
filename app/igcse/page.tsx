import type { Metadata } from 'next';
import QualificationHome from '@/components/QualificationHome';
import { qualificationBanks } from '@/lib/qualifications';

export const metadata: Metadata = {
  alternates: { canonical: '/igcse' },
  title: 'IGCSE Maths Dashboard | Pixel Progress',
  description: 'Revise Edexcel International GCSE Mathematics A topics and track your question-by-question progress.',
};

export default function IGCSEHome() {
  const bank = qualificationBanks().find(item => item.id === '4ma1')!;
  const questions = bank.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber }));
  return <QualificationHome qualification="4ma1" questions={questions} />;
}
