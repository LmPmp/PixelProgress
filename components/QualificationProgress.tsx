import ProgressDashboard, { type ProgressQuestion } from '@/components/ProgressDashboard';
import type { QuestionArea } from '@/components/QuestionBank';
import type { QualificationId } from '@/components/AccountProvider';

export default function QualificationProgress({ qualification, areas, questions }: {
  qualification: QualificationId;
  areas: QuestionArea[];
  questions: ProgressQuestion[];
}) {
  const isIal = qualification === 'wma11';
  return <ProgressDashboard
    qualificationLabel={isIal ? 'IAL Maths · Pure Mathematics 1' : 'IGCSE Maths · Mathematics A (4MA1)'}
    loginHref={`/login?next=${encodeURIComponent(isIal ? '/ial/progress' : '/igcse/progress')}`}
    practiceHref={isIal ? '/ial/topics' : '/igcse/topics'}
    areas={areas}
    questions={questions}
  />;
}
