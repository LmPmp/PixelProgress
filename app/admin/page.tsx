import type { Metadata } from 'next';
import AdminDashboard from '@/components/AdminDashboard';
import { qualificationBanks } from '@/lib/qualifications';

export const metadata: Metadata = {
  title: 'Admin Dashboard | Pixel Progress',
  robots: { index: false, follow: false },
};

export default function AdminPage() {
  const banks = qualificationBanks().map(bank => ({
    id: bank.id,
    label: bank.label,
    areas: bank.areas.map(area => ({
      id: area.id,
      name: area.name,
      topics: area.topics.map(topic => ({
        id: topic.id,
        name: topic.name,
      })),
    })),
    questions: bank.questions.map(question => ({
      id: question.id,
      primaryTopicId: question.primaryTopicId,
      marks: question.marks,
    })),
  }));

  return <AdminDashboard banks={banks} />;
}
