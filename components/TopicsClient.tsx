'use client';
import { useSearchParams } from 'next/navigation';
import QuestionBank, { type QuestionArea } from '@/components/QuestionBank';
import type { PracticeQuestion } from '@/lib/question-bank.mjs';

export default function TopicsClient({ areas, questions }: { areas: QuestionArea[]; questions: PracticeQuestion[] }) {
  const search = useSearchParams();
  const questionId = search.get('question');
  return <QuestionBank areas={areas} questions={questions} initialQuestionId={questionId} />;
}
