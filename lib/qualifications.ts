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

export function qualificationBanks(): QualificationBank[] {
  return [
    { id: '4ma1', label: 'Edexcel IGCSE Maths', areas: igcseTaxonomy.areas, questions: reviewedQuestions(igcseIndex.questions, sourceQuality) },
    { id: 'wma11', label: 'Edexcel IAL Maths', areas: p1Taxonomy.areas, questions: reviewedQuestions(p1Index.questions, sourceQuality) },
    { id: 'wst01', label: 'Edexcel IAL Statistics 1', areas: s1Taxonomy.areas, questions: reviewedQuestions(s1Index.questions, sourceQuality) },
  ];
}
