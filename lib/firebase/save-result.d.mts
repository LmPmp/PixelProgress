import type { Firestore } from 'firebase/firestore';
export function saveResult(db: Firestore, userId: string, question: { id: string; marks: number }, marksAwarded: number): Promise<void>;
