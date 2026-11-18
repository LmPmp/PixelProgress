import QualificationProgress from '@/components/QualificationProgress';
import MyPastPapers from '@/components/MyPastPapers';
import { qualificationBanks } from '@/lib/qualifications';
import type { QualificationId } from '@/components/AccountProvider';

export default function ProfileContent({ qualification }: { qualification: QualificationId }) {
  const bank = qualificationBanks().find(item => item.id === qualification)!;
  const questions = bank.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber }));
  return <div className="progress-page profile-page">
    <QualificationProgress qualification={qualification} areas={bank.areas} questions={questions} />
    {(qualification === 'wma11' || qualification === 'wst01') && <MyPastPapers module={qualification} />}
  </div>;
}
