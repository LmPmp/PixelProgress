import type { PracticeQuestion } from './question-bank.mjs'
export function reviewedQuestions<T extends PracticeQuestion>(questions: T[], registry: unknown, root?: string): T[]
