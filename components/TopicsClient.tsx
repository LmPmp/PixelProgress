'use client';
import { useSearchParams } from 'next/navigation';
import QuestionBank from '@/components/QuestionBank';
import QualificationSelector from '@/components/QualificationSelector';
import type { QualificationBank } from '@/lib/qualification-types';

export default function TopicsClient({ banks }: { banks: QualificationBank[] }) {
  const search = useSearchParams();
  const questionId = search.get('question');
  const selected = questionId?.startsWith('wma11-') ? 'wma11' : search.get('qualification');
  const bank = banks.find(bank => bank.id === selected) ?? banks[0];
  return <>
    <QualificationSelector banks={banks} selected={bank.id} destination="/topics" />
    {!bank.questions.length ? <section className="account-page surface-panel"><h1>Pure Mathematics 1</h1><p>These questions are not available publicly yet.</p></section> : <QuestionBank key={bank.id} topicsHref={`/topics?qualification=${bank.id}`} areas={bank.areas} questions={bank.questions} initialQuestionId={questionId} />}
  </>;
}
