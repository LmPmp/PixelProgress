import { doc, runTransaction, serverTimestamp } from 'firebase/firestore';
import { validMarks } from '../progress.mjs';

/** Firestore rules independently check ownership, trusted maximum marks and timestamps. */
export async function saveResult(db, userId, question, marksAwarded) {
  if (!userId || !validMarks(marksAwarded, question.marks)) throw new Error('Invalid mark');
  const ref = doc(db, 'users', userId, 'progress', question.id);
  await runTransaction(db, async transaction => {
    const existing = await transaction.get(ref);
    transaction.set(ref, {
      userId,
      questionId: question.id,
      marksAwarded,
      maximumMarks: question.marks,
      firstAttemptedAt: existing.exists() ? existing.data().firstAttemptedAt : serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
  });
}
