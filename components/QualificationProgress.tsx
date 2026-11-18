import ProgressDashboard, { type ProgressQuestion } from '@/components/ProgressDashboard';
import type { QuestionArea } from '@/components/QuestionBank';
import type { QualificationId } from '@/components/AccountProvider';

export default function QualificationProgress({ qualification, areas, questions }: {
  qualification: QualificationId;
  areas: QuestionArea[];
  questions: ProgressQuestion[];
}) {
  const isIal = qualification === 'wma11' || qualification === 'wst01';
  const unit = qualification === 'wst01' ? 'Statistics 1' : qualification === 'wma11' ? 'Pure Mathematics 1' : 'Mathematics A (4MA1)';
  return <ProgressDashboard
    qualificationLabel={`IAL Maths · ${unit}`}
    loginHref={`/login?next=${encodeURIComponent(qualification === 'wst01' ? '/ial/s1/progress' : isIal ? '/ial/progress' : '/igcse/progress')}`}
    practiceHref={qualification === 'wst01' ? '/ial/s1/topics' : isIal ? '/ial/topics' : '/igcse/topics'}
    areas={areas}
    questions={questions}
  />;
}
