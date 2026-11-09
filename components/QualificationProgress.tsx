'use client';
import { useSearchParams } from 'next/navigation';
import ProgressDashboard from '@/components/ProgressDashboard';
import QualificationSelector from '@/components/QualificationSelector';
import type { ProgressQuestion } from '@/components/ProgressDashboard';
import type { QuestionArea } from '@/components/QuestionBank';
type Bank = { id: string; label: string; areas: QuestionArea[]; questions: ProgressQuestion[] };
export default function QualificationProgress({ banks }: { banks: Bank[] }) {
  const search = useSearchParams();
  const bank = banks.find(item => item.id === search.get('qualification')) ?? banks[0];
  return <><QualificationSelector banks={banks} selected={bank.id} destination="/profile" /><ProgressDashboard key={bank.id} practiceHref={`/topics?qualification=${bank.id}`} areas={bank.areas} questions={bank.questions} /></>;
}
