import type { QuestionArea } from '@/components/QuestionBank';
import type { PracticeQuestion } from '@/lib/question-bank.mjs';
export interface QualificationBank { id: string; label: string; areas: QuestionArea[]; questions: PracticeQuestion[] }
