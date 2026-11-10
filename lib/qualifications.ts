import 'server-only';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import igcseTaxonomy from '@/data/taxonomy/4ma1.json';
import p1Taxonomy from '@/data/taxonomy/wma11.json';
import igcseIndex from '@/data/website/question-index.json';
import sourceQuality from '@/data/website/source-quality.json';
import { reviewedQuestions } from '@/lib/source-quality.mjs';
import type { QualificationBank } from '@/lib/qualification-types';

// P1 artwork and its index are local staging artifacts, never production inputs.
export function localP1Enabled() {
  // Local exam assets are available in the normal `npm run dev` workflow.
  // Production always excludes them; the asset route additionally restricts
  // requests to localhost/127.0.0.1.
  return process.env.NODE_ENV === 'development';
}

export function qualificationBanks(): QualificationBank[] {
  let questions: QualificationBank['questions'] = [];
  if (localP1Enabled()) {
    try {
      const index = JSON.parse(readFileSync(path.join(process.cwd(), 'data/output/ial-p1/question-index.json'), 'utf8'));
      if (index.qualificationCode !== 'WMA11' || index.publicationStatus !== 'local-only-rights-pending') throw new Error('Unexpected P1 index');
      questions = index.questions;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    }
  }
  return [
    { id: '4ma1', label: 'Edexcel IGCSE Maths', areas: igcseTaxonomy.areas, questions: reviewedQuestions(igcseIndex.questions, sourceQuality) },
    { id: 'wma11', label: 'Edexcel IAL Maths', areas: p1Taxonomy.areas, questions: reviewedQuestions(questions, sourceQuality) },
  ];
}
