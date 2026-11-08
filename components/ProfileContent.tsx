import ProgressDashboard from '@/components/ProgressDashboard';
import taxonomy from '@/data/taxonomy/4ma1.json';
import questionIndex from '@/data/website/question-index.json';
export default function ProfileContent() {
  // Only public metadata is passed to the client; marks require owner-authorized Firestore reads.
  const questions = questionIndex.questions.map(({ id, primaryTopicId, marks, exam, questionNumber }) => ({ id, primaryTopicId, marks, exam, questionNumber }));
  return <ProgressDashboard areas={taxonomy.areas} questions={questions} />;
}
