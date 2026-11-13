export type Difficulty = 'easy' | 'normal' | 'hard';
export type PaperAsset = { src: string; sha256: string; width: number; height: number };
export type PaperQuestion = { id: string; number: number; originalNumber: number; marks: number; topic: string; difficulty: Difficulty; sourcePaper: string; questionAssets: PaperAsset[]; schemeAssets: PaperAsset[] };
export type PaperSpec = { schemaVersion: number; rendererVersion: number; catalogVersion: number; id: string; userId: string | null; qualification: string; module: string; moduleName: string; difficulty: Difficulty; history: 'unseen' | 'attempted'; format: 'questions' | 'working'; generatedAt: string; seed: string; questionIds: string[]; questions: PaperQuestion[]; totalMarks: number; score: number | null };
