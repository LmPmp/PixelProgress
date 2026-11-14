'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import { areaQuestions, progressColour, progressPercentage, progressSummary, questionHref, questionLabel } from '@/lib/progress.mjs';
import type { PracticeQuestion } from '@/lib/question-bank.mjs';
import type { QuestionArea } from '@/components/QuestionBank';

export type ProgressQuestion = Pick<PracticeQuestion, 'id' | 'primaryTopicId' | 'marks' | 'exam' | 'questionNumber'>;

export default function ProgressDashboard({
  areas,
  questions,
  qualificationLabel,
  loginHref,
  practiceHref = '/igcse/topics',
}: {
  areas: QuestionArea[];
  questions: ProgressQuestion[];
  qualificationLabel: string;
  loginHref: string;
  practiceHref?: string;
}) {
  const account = useAccount();
  const { results, loading, error } = useProgress();
  const [areaId, setAreaId] = useState<string | null>(areas[0]?.id ?? null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const summary = progressSummary(questions, results);
  const coverage = summary.available ? Math.round(summary.attempted / summary.available * 100) : 0;
  const area = areas.find(item => item.id === areaId) ?? areas[0];
  const pixels = area ? areaQuestions(questions, area) : [];
  const areaSummary = progressSummary(pixels, results);
  const selected = pixels.find(question => question.id === selectedId);
  const selectedResult = selected ? results[selected.id] : undefined;
  const selectedPercentage = progressPercentage(selectedResult);
  const topicName = (id: string) => areas.flatMap(item => item.topics).find(topic => topic.id === id)?.name ?? id;

  if (account.loading) return <section className="surface-panel progress-message" role="status">Loading your account…</section>;
  if (!account.configured) return <section className="surface-panel progress-message"><h1>My Progress</h1><p>Account services are temporarily unavailable. You can still <Link href={practiceHref}>practise every question</Link>.</p></section>;
  if (account.error) return <section className="surface-panel progress-message" role="alert">{account.error}</section>;
  if (!account.user) return <section className="surface-panel progress-message"><h1>My Progress</h1><p>Log in to save your marks and see your pixel progress across every topic.</p><div className="account-links"><Link href={loginHref}>Log in</Link><Link href="/signup">Create an account</Link></div></section>;
  if (loading) return <section className="surface-panel progress-message" role="status">Loading your progress…</section>;
  if (error) return <section className="surface-panel progress-message"><h1>My Progress</h1><p role="alert">{error}</p><p>Your saved marks have not been changed. Try refreshing once you are connected.</p></section>;

  return <div className="progress-dashboard">
    <header className="progress-header">
      <div><h1>My Progress</h1></div>
      <span className="progress-qualification-label">{qualificationLabel}</span>
    </header>

    <dl className="progress-totals progress-stats">
      <div><dt>Questions Attempted</dt><dd>{summary.attempted}<span> / {summary.available}</span></dd></div>
      <div><dt>Full Marks</dt><dd>{summary.fullMarks}</dd></div>
      <div><dt>Coverage</dt><dd>{coverage}<span>%</span></dd></div>
    </dl>

    <section className="pixel-map" aria-labelledby="pixel-map-title">
      <div className="pixel-map-heading"><div><h2 id="pixel-map-title">Your Pixel Progress</h2><p>Each pixel is one question.</p></div></div>
      <div className="progress-areas" role="group" aria-label="Choose an area">
        {areas.map(item => {
          const counts = progressSummary(areaQuestions(questions, item), results);
          return <button type="button" key={item.id} aria-pressed={area?.id === item.id} onClick={() => { setAreaId(item.id); setSelectedId(null); }}>
            <strong>{item.name}</strong><span>{counts.attempted}/{counts.available}</span>
          </button>;
        })}
      </div>

      {area && <div className="pixel-area" key={area.id}>
        <div className="pixel-area-heading"><h3>{area.name}</h3><span>{areaSummary.attempted} / {areaSummary.available} attempted</span></div>
        <ul className="pixel-legend" aria-label="Progress colours">
          <li><span className="progress-pixel neutral" aria-hidden="true" />Unattempted</li>
          <li><span className="progress-pixel red" aria-hidden="true" />0–25%</li>
          <li><span className="progress-pixel yellow" aria-hidden="true" />26–99%</li>
          <li><span className="progress-pixel green" aria-hidden="true" />100%</li>
        </ul>
        <div className="pixel-scroll" tabIndex={0} role="region" aria-label={`${area.name} question pixels`}>
          <div className="pixel-grid">
            {pixels.map(question => {
              const result = results[question.id];
              const hasScore = progressPercentage(result) !== null;
              const description = `${questionLabel(question)} · ${topicName(question.primaryTopicId)} · ${hasScore ? `${result.marksAwarded}/${result.maximumMarks} marks` : `Unattempted, ${question.marks} marks available`}`;
              return <button type="button" className={`progress-pixel ${progressColour(result)}`} key={question.id} aria-label={description} title={description} aria-pressed={selectedId === question.id} onClick={() => setSelectedId(question.id)} />;
            })}
          </div>
        </div>
        <div className="pixel-detail" aria-live="polite">
          {selected ? <>
            <div><p className="pixel-detail-label">Selected question</p><h4>{questionLabel(selected)}</h4><p>{topicName(selected.primaryTopicId)}</p></div>
            <div className="pixel-detail-result">{selectedResult && selectedPercentage !== null ? <><strong>{selectedResult.marksAwarded} / {selectedResult.maximumMarks}</strong><span>{selectedPercentage}% · {selected.marks} marks available</span></> : <><strong>Not attempted</strong><span>{selected.marks} marks available</span></>}</div>
            <Link href={questionHref(selected.id)}>Open question &amp; mark scheme <span aria-hidden="true">→</span></Link>
          </> : <p className="pixel-detail-empty">Select a pixel to view its question details.</p>}
        </div>
      </div>}
    </section>
  </div>;
}
