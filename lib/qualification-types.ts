import type { QuestionArea } from '@/components/QuestionBank';
import type { PracticeQuestion } from '@/lib/question-bank.mjs';
import type { ialUnits } from '@/lib/qualification-routing.mjs';

export type Qualification = '4ma1' | 'ial';
export type IalUnit = keyof typeof ialUnits;
export type CourseSelection =
  | { qualification: '4ma1'; unit: null }
  | { qualification: 'ial'; unit: IalUnit | null };
export interface QualificationBank { id: '4ma1' | IalUnit; areas: QuestionArea[]; questions: PracticeQuestion[] }
