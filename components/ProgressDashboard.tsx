'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import { areaQuestions, progressColour, progressPercentage, progressSummary, questionHref, questionLabel } from '@/lib/progress.mjs';
import type { PracticeQuestion } from '@/lib/question-bank.mjs';
import type { QuestionArea } from '@/components/QuestionBank';

export type ProgressQuestion = Pick<PracticeQuestion, 'id' | 'primaryTopicId' | 'marks' | 'exam' | 'questionNumber'>;
export default function ProgressDashboard({ areas, questions, practiceHref = "/topics" }: { areas: QuestionArea[]; questions: ProgressQuestion[]; practiceHref?: string }) {
  const account = useAccount();
  const { results, loading, error } = useProgress();
  const [areaId, setAreaId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  const summary = progressSummary(questions, results);
  const area = areas.find(item => item.id === areaId);
  const pixels = area ? areaQuestions(questions, area) : [];
  const selected = pixels.find(question => question.id === selectedId);
  const topicName = (id: string) => areas.flatMap(item => item.topics).find(topic => topic.id === id)?.name ?? id;
  const attempted = questions.filter(q => progressColour(results[q.id]) !== 'neutral')
    .sort((a, b) => (results[b.id].updatedAt?.toMillis() ?? 0) - (results[a.id].updatedAt?.toMillis() ?? 0) || a.id.localeCompare(b.id));
  const currentPage = Math.min(page, Math.max(0, Math.ceil(attempted.length / 20) - 1));

  if (account.loading) return <section className="progress-page surface-panel" role="status">Loading your account…</section>;
  if (!account.configured) return <section className="progress-page surface-panel"><h1>My Progress</h1><p>Account services are temporarily unavailable. You can still <Link href={practiceHref}>practise every question</Link>.</p></section>;
  if (account.error) return <section className="progress-page surface-panel" role="alert">{account.error}</section>;
  if (!account.user) return <section className="progress-page surface-panel"><h1>Your pixel progress</h1><p>Log in to save your marks and see your private progress across every topic.</p><div className="account-links"><Link href="/login">Log in</Link><Link href="/signup">Create an account</Link></div></section>;
  if (loading) return <section className="progress-page surface-panel" role="status">Loading your progress…</section>;
  if (error) return <section className="progress-page surface-panel"><h1>My Progress</h1><p role="alert">{error}</p><p>Your saved marks have not been changed. Try refreshing once you are connected.</p></section>;

  return (
    <div className="progress-page">
      <section className="surface-panel progress-overview">
        <h1>My Progress</h1>
        <p>Your marks, one pixel at a time.</p>
        <dl className="progress-totals">
          <div><dt>Attempted</dt><dd>{summary.attempted}</dd></div>
          <div><dt>Available</dt><dd>{summary.available}</dd></div>
          <div><dt>Full marks</dt><dd>{summary.fullMarks}</dd></div>
        </dl>
        <h2>Choose an area</h2>
        <div className="progress-areas">
          {areas.map(item => {
            const counts = progressSummary(areaQuestions(questions, item), results);
            return <button type="button" key={item.id} aria-pressed={areaId === item.id} onClick={() => { setAreaId(item.id); setSelectedId(null); }}>
              <strong>{item.name}</strong><span>{counts.attempted} / {counts.available} attempted · {counts.fullMarks} full marks</span>
            </button>;
          })}
        </div>
      </section>
      {area && <section className="surface-panel pixel-map" aria-labelledby="pixel-map-title">
        <h2 id="pixel-map-title">{area.name}</h2>
        <p>{pixels.length} questions. Select a pixel to see its question.</p>
        <ul className="pixel-legend" aria-label="Progress colours">
          <li><span className="progress-pixel neutral" />Unattempted</li>
          <li><span className="progress-pixel red" />0–25%</li>
          <li><span className="progress-pixel yellow" />Over 25%, below 100%</li>
          <li><span className="progress-pixel green" />100%</li>
        </ul>
        <div className="pixel-scroll" tabIndex={0} role="region" aria-label={`${area.name} question pixels`}>
          <div className="pixel-grid">
            {pixels.map(question => {
              const result = results[question.id];
              const description = `${questionLabel(question)} · ${topicName(question.primaryTopicId)} · ${result ? `${result.marksAwarded}/${result.maximumMarks} marks` : `Unattempted, ${question.marks} marks available`}`;
              return <button type="button" className={`progress-pixel ${progressColour(result)}`} key={question.id} aria-label={description} title={description} aria-pressed={selectedId === question.id} onClick={() => setSelectedId(question.id)} />;
            })}
          </div>
        </div>
        <div className="pixel-detail" aria-live="polite">
          {selected ? <>
            <h3>{questionLabel(selected)}</h3>
            <p>{topicName(selected.primaryTopicId)}</p>
            <p>{results[selected.id] ? `${results[selected.id].marksAwarded} / ${results[selected.id].maximumMarks} marks (${progressPercentage(results[selected.id])}%)` : `Not attempted · ${selected.marks} marks available`}</p>
            <Link href={questionHref(selected.id)}>Open question →</Link>
          </> : <p>No question selected.</p>}
        </div>
      </section>}
      <section className="surface-panel attempted-questions">
        <h2>Previously attempted</h2>
        {!attempted.length ? <p>No marks saved yet. <Link href={practiceHref}>Choose a topic</Link> to get started.</p> : <>
          <ul>{attempted.slice(currentPage * 20, currentPage * 20 + 20).map(question => <li key={question.id}>
            <div><Link href={questionHref(question.id)}>{questionLabel(question)}</Link><span>{topicName(question.primaryTopicId)}</span></div>
            <strong>{results[question.id].marksAwarded} / {results[question.id].maximumMarks}</strong>
          </li>)}</ul>
          {attempted.length > 20 && <div className="history-pagination"><button disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button><span>Page {currentPage + 1} of {Math.ceil(attempted.length / 20)}</span><button disabled={(currentPage + 1) * 20 >= attempted.length} onClick={() => setPage(currentPage + 1)}>Next</button></div>}
        </>}
      </section>
    </div>
  );
}
