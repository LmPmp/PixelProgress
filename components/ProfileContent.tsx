import { Suspense } from 'react';
import QualificationProgress from '@/components/QualificationProgress';
import MyPastPapers from '@/components/MyPastPapers';
import { qualificationBanks } from '@/lib/qualifications';
export default function ProfileContent() {
  // Each grid receives only its qualification's metadata; existing result IDs stay untouched.
  const banks = qualificationBanks().map(bank => ({ ...bank, questions: bank.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber })) }));
  return <Suspense fallback={<p className="account-page surface-panel" role="status">Loading progress…</p>}><QualificationProgress banks={banks} /><MyPastPapers /></Suspense>;
}
