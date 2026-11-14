import { Suspense } from 'react';
import TopicsClient from '@/components/TopicsClient';
import { qualificationBanks } from '@/lib/qualifications';
import type { QualificationId } from '@/components/AccountProvider';

export default function QualificationTopics({ qualification }: { qualification: QualificationId }) {
  return <Suspense fallback={<p className="home-page surface-panel" role="status">Loading questions…</p>}><TopicsClient banks={qualificationBanks()} qualification={qualification} /></Suspense>;
}
