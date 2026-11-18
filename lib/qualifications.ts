import 'server-only';
import igcseTaxonomy from '@/data/taxonomy/4ma1.json';
import p1Taxonomy from '@/data/taxonomy/wma11.json';
import s1Taxonomy from '@/data/taxonomy/wst01.json';
import igcseIndex from '@/data/website/question-index.json';
import p1Index from '@/data/website/p1-question-index.json';
import s1Index from '@/data/website/s1-question-index.json';
import sourceQuality from '@/data/website/source-quality.json';
import { reviewedQuestions } from '@/lib/source-quality.mjs';
import type { QualificationBank } from '@/lib/qualification-types';

export const qualificationTaxonomies = { '4ma1': igcseTaxonomy, wma11: p1Taxonomy, wst01: s1Taxonomy };

export function qualificationBanks(): QualificationBank[] {
  return [
    { id: '4ma1', areas: qualificationTaxonomies['4ma1'].areas, questions: reviewedQuestions(igcseIndex.questions, sourceQuality) },
    { id: 'wma11', areas: qualificationTaxonomies.wma11.areas, questions: reviewedQuestions(p1Index.questions, sourceQuality) },
    { id: 'wst01', areas: qualificationTaxonomies.wst01.areas, questions: reviewedQuestions(s1Index.questions, sourceQuality) },
  ];
}
