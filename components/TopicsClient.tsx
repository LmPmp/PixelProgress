'use client';
import { useSearchParams } from 'next/navigation';
import QuestionBank from '@/components/QuestionBank';
import type { QualificationBank } from '@/lib/qualification-types';
import type { QualificationId } from '@/components/AccountProvider';

export default function TopicsClient({ banks, qualification }: { banks: QualificationBank[]; qualification: QualificationId }) {
  const search = useSearchParams();
  const questionId = search.get('question');
  const bank = banks.find(bank => bank.id === qualification) ?? banks[0];
  const destination = qualification === 'wma11' ? '/ial/topics' : '/igcse/topics';
  return <>
    {!bank.questions.length ? <section className="account-page surface-panel"><h1>Pure Mathematics 1</h1><p>These questions are not available publicly yet.</p></section> : <QuestionBank key={bank.id} topicsHref={destination} areas={bank.areas} questions={bank.questions} initialQuestionId={questionId} />}
  </>;
}
