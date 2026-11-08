import type { PracticeQuestion } from './question-bank.mjs';
export interface QuestionResult {
  userId: string;
  questionId: string;
  marksAwarded: number;
  maximumMarks: number;
  firstAttemptedAt: { toMillis(): number };
  updatedAt: { toMillis(): number };
}
export type Results = Record<string, QuestionResult>;
export function validMarks(marks: unknown, maximum: number): boolean;
export function progressColour(result?: QuestionResult): 'neutral' | 'green' | 'red' | 'yellow';
export function progressPercentage(result?: QuestionResult): number | null;
export function areaQuestions<T extends { id: string; primaryTopicId: string }>(questions: T[], area: { topics: { id: string }[] }): T[];
export function progressSummary(questions: { id: string }[], results: Results): { available: number; attempted: number; fullMarks: number };
export function questionLabel(question: Pick<PracticeQuestion, 'exam' | 'questionNumber'>): string;
export function questionHref(id: string): string;
