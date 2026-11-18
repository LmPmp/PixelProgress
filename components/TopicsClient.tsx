'use client';
import { useSearchParams } from 'next/navigation';
import QuestionBank from '@/components/QuestionBank';
import type { QualificationBank } from '@/lib/qualification-types';
import type { QualificationId } from '@/components/AccountProvider';
import { qualificationDestination } from '@/lib/qualification-routing.mjs';

export default function TopicsClient({ banks, qualification }: { banks: QualificationBank[]; qualification: QualificationId }) {
  const search = useSearchParams();
  const questionId = search.get('question');
  const bank = banks.find(bank => bank.id === qualification) ?? banks[0];
  const destination = qualificationDestination(bank.id, 'topics');
  return <>
    {!bank.questions.length ? <section className="account-page surface-panel"><h1>{qualification === 'wst01' ? 'Statistics 1' : qualification === 'wma11' ? 'Pure Mathematics 1' : 'Mathematics A'}</h1><p>Past paper questions are not available yet.</p></section> : <QuestionBank key={bank.id} topicsHref={destination} areas={bank.areas} questions={bank.questions} initialQuestionId={questionId} />}
  </>;
}
