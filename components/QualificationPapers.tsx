import PaperGenerator from '@/components/PaperGenerator';
import { paperCatalog } from '@/lib/papers/catalog.mjs';
import { qualificationTaxonomies } from '@/lib/qualifications';
import type { IalUnit } from '@/lib/qualification-types';

export default function QualificationPapers({ module }: { module: IalUnit }) {
  const catalog = paperCatalog(module);
  const availableTopics = new Set(catalog.questions.flatMap(question => [question.topic, ...question.secondaryTopics]));
  const areas = qualificationTaxonomies[module].areas.map(area => ({
    id: area.id,
    name: area.name,
    topics: area.topics
      .filter(topic => availableTopics.has(topic.id))
      .map(({ id, name }) => ({ id, name })),
  })).filter(area => area.topics.length > 0);

  return <PaperGenerator
    module={module}
    questions={catalog.historyQuestions}
    areas={areas}
    config={{
      areaByTopic: catalog.areaByTopic,
      historyThreshold: catalog.historyThreshold,
      targetMarks: catalog.targetMarks,
      maxQuestions: catalog.maxQuestions,
    }}
  />;
}
