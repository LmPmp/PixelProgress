import { qualificationDestination } from './qualification-routing.mjs';

/** Progress is derived from unique bank IDs and primary classifications only. */
export function validMarks(marks, maximum) {
  return Number.isInteger(marks) && Number.isInteger(maximum) && maximum > 0 && marks >= 0 && marks <= maximum;
}

export function progressColour(result) {
  if (!result || !validMarks(result.marksAwarded, result.maximumMarks)) return 'neutral';
  if (result.marksAwarded === result.maximumMarks) return 'green';
  return result.marksAwarded * 4 <= result.maximumMarks ? 'red' : 'yellow';
}

export function progressPercentage(result) {
  return result && validMarks(result.marksAwarded, result.maximumMarks)
    ? Math.round(result.marksAwarded / result.maximumMarks * 100) : null;
}

export function areaQuestions(questions, area) {
  const topics = new Set(area.topics.map(topic => topic.id));
  return [...new Map(questions.filter(q => topics.has(q.primaryTopicId)).map(q => [q.id, q])).values()]
    .sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

export function progressSummary(questions, results) {
  const unique = [...new Map(questions.map(q => [q.id, q])).values()];
  return {
    available: unique.length,
    attempted: unique.filter(q => progressColour(results[q.id]) !== 'neutral').length,
    fullMarks: unique.filter(q => progressColour(results[q.id]) === 'green').length,
  };
}

export function questionLabel(question) {
  const exam = question.exam;
  return `${exam.series ?? ''} ${exam.year ?? ''} · ${exam.paperCode ?? ''}/${exam.variant ?? ''} · Q${question.questionNumber}`;
}

export function questionHref(id) {
  const base = qualificationDestination(id.split('-', 1)[0], 'topics');
  return `${base}?question=${encodeURIComponent(id)}`;
}
