export interface PracticeQuestion {
  id: string
  primaryTopicId: string
  secondaryTopicIds: string[]
  difficulty: number
  questionNumber: number
  marks: number
  paperPosition: number
  exam: { series: string | null; year: number | null; paperCode: string | null; variant: string | null }
  questionSvgs: SvgPageAsset[]
  compactQuestionSvgs?: SvgPageAsset[]
  markSchemeSvgs: SvgPageAsset[]
}

export interface SvgPageAsset {
  src: string
  width: number
  height: number
}

export function questionsForTopic(questions: PracticeQuestion[], topicId: string): PracticeQuestion[]
export function topicQuestionCounts(questions: PracticeQuestion[], topicIds: string[]): Record<string, number>
export function nextQuestion(
  pool: PracticeQuestion[],
  remainingIds?: string[],
  previousId?: string | null,
  random?: () => number,
): { question: PracticeQuestion | null; remainingIds: string[] }
