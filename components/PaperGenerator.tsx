'use client';
import { useRef, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import { historyEligibility } from '@/lib/papers/selection.mjs';
import { paperRequest } from '@/lib/papers/client';
import PaperDownloads from '@/components/PaperDownloads';
import type { Difficulty, PaperSpec } from '@/lib/papers/types';
import { ialUnits, qualificationDestination } from '@/lib/qualification-routing.mjs';
import type { IalUnit } from '@/lib/qualification-types';

type Topic = { id: string; name: string };
type Props = {
  module: IalUnit;
  questions: { id: string; topic: string; marks: number }[];
  areas: { id: string; name: string; topics: Topic[] }[];
  config: {
    areaByTopic: Record<string, string>;
    historyThreshold: { attempts: number; topics: number; areas: number };
    targetMarks: number;
    maxQuestions: number;
  };
};
export default function PaperGenerator(props: Props) {
  const { user } = useAccount();
  return <GeneratorForm key={`${props.module}-${user?.uid ?? 'guest'}`} {...props} />;
}
function GeneratorForm({ module, questions, areas, config }: Props) {
  const account = useAccount(), progress = useProgress();
  const unit = ialUnits[module];
  const papersHref = qualificationDestination(module, 'papers');
  const historyHref = `${qualificationDestination(module, 'progress')}#my-past-papers`;
  const [difficulty, setDifficulty] = useState<Difficulty>('normal');
  const [history, setHistory] = useState<'unseen' | 'attempted'>('unseen');
  const [format, setFormat] = useState<'questions' | 'working'>('working');
  const [useTopics, setUseTopics] = useState(false);
  const [selectedTopics, setSelectedTopics] = useState<string[]>([]);
  const [useQuestionCount, setUseQuestionCount] = useState(false);
  const [questionCount, setQuestionCount] = useState(String(Math.min(6, config.maxQuestions)));
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [paper, setPaper] = useState<PaperSpec | null>(null);
  const pending = useRef<{ id: string; settings: string } | null>(null), locked = useRef(false);
  const eligibility = historyEligibility(questions, progress.results, config);
  const options = {
    module, difficulty, history, format,
    topicIds: useTopics ? selectedTopics : undefined,
    questionCount: useQuestionCount ? Number(questionCount) : undefined,
  };
  const settings = JSON.stringify(options);

  function toggleTopics(ids: string[], checked: boolean) {
    setSelectedTopics(current => checked
      ? [...new Set([...current, ...ids])]
      : current.filter(id => !ids.includes(id)));
  }

  async function generate(event: FormEvent) {
    event.preventDefault(); if (locked.current) return;
    locked.current = true; setBusy(true); setError('');
    if (!pending.current || pending.current.settings !== settings) pending.current = { id: crypto.randomUUID(), settings };
    try {
      const result = await paperRequest('/api/papers', account.user, { method: 'POST', body: JSON.stringify({ id: pending.current.id, ...options }) });
      setPaper(result); pending.current = null;
    } catch (failure) { setError(failure instanceof Error ? failure.message : 'Generation failed. Please retry.'); }
    finally { locked.current = false; setBusy(false); }
  }
  return <main className="paper-page">
    <section className="surface-panel">
      <h1>Create a past paper</h1><p>IAL {unit.name} ({unit.code})</p>
      {!account.user && <p><Link href={`/login?next=${encodeURIComponent(papersHref)}`}>Log in</Link> to exclude your attempted questions, save papers and record results. Anonymous papers use the available bank and are not saved.</p>}
      {paper ? <div aria-live="polite">
        <h2>Your paper is ready</h2>
        <p>{unit.name} · <span className="paper-capitalise">{paper.difficulty}</span></p>
        <dl className="paper-summary"><div><dt>Questions</dt><dd>{paper.questions.length}</dd></div><div><dt>Total marks</dt><dd>{paper.totalMarks}</dd></div><div><dt>Paper ID</dt><dd>{paper.id.slice(0, 8).toUpperCase()}</dd></div></dl>
        <PaperDownloads paper={paper} />
        {paper.userId ? <p>Saved to <Link href={historyHref}>My Past Papers</Link>.</p> : <p>Download both PDFs before leaving this page. This anonymous paper is not saved.</p>}
        <button className="pixel-button" onClick={() => setPaper(null)}>Create another paper</button>
      </div> : <form onSubmit={generate} className="paper-config">
        <fieldset disabled={busy}><legend>Difficulty</legend><div className="paper-options">{(['easy', 'normal', 'hard'] as const).map(value => <label key={value}><input type="radio" name="difficulty" checked={difficulty === value} onChange={() => setDifficulty(value)} /><span className="paper-capitalise">{value}</span></label>)}</div>
          <p>{difficulty === 'normal' ? `A mix of accessible, intermediate and demanding questions, based on complete ${unit.shortName} papers.` : difficulty === 'easy' ? 'More accessible questions with some variety.' : 'More demanding questions, including longer multistep problems.'}</p>
          <small>Difficulty is an estimated practice level, not an official examiner rating.</small>
        </fieldset>
        <fieldset disabled={busy}><legend>Question history</legend><div className="paper-options">
          <label><input type="radio" name="history" checked={history === 'unseen'} onChange={() => setHistory('unseen')} />Unseen questions</label>
          <label><input type="radio" name="history" checked={history === 'attempted'} disabled={!account.user || !eligibility.unlocked || progress.loading || !!progress.error} aria-describedby="history-explanation" onChange={() => setHistory('attempted')} />Previously attempted questions</label>
        </div><p id="history-explanation">{eligibility.unlocked && account.user ? 'Revisit questions where you scored below full marks. Mastered questions are excluded.' : `Unlock with ${config.historyThreshold.attempts} ${unit.shortName} attempts across ${config.historyThreshold.topics} topics and ${config.historyThreshold.areas} areas. Remaining: ${Math.max(0, config.historyThreshold.attempts - eligibility.attempts)} attempts, ${Math.max(0, config.historyThreshold.topics - eligibility.topics)} topics and ${Math.max(0, config.historyThreshold.areas - eligibility.areas)} areas.`}</p></fieldset>
        <fieldset disabled={busy}><legend>Topics</legend>
          <div className="paper-options">
            <label><input type="radio" name="topics" checked={!useTopics} onChange={() => setUseTopics(false)} />Random across {unit.shortName}</label>
            <label><input type="radio" name="topics" checked={useTopics} onChange={() => setUseTopics(true)} />Choose topics</label>
          </div>
          {useTopics && <div className="paper-topic-groups">
            <p>Choose one or more topics to draw questions from.</p>
            {areas.map(area => {
              const ids = area.topics.map(topic => topic.id);
              const choices = <div className="paper-options">{area.topics.map(topic => (
                <label key={topic.id}>
                  <input type="checkbox" checked={selectedTopics.includes(topic.id)} onChange={event => toggleTopics([topic.id], event.target.checked)} />
                  {topic.name}
                </label>
              ))}</div>;
              if (ids.length === 1) return <div key={area.id}>{choices}</div>;
              return <details key={area.id}>
                <summary>{area.name} ({ids.filter(id => selectedTopics.includes(id)).length}/{ids.length})</summary>
                <div className="paper-options"><label>
                  <input type="checkbox" checked={ids.every(id => selectedTopics.includes(id))} onChange={event => toggleTopics(ids, event.target.checked)} />
                  Select all in {area.name}
                </label></div>
                {choices}
              </details>;
            })}
          </div>}
        </fieldset>
        <fieldset disabled={busy}><legend>Paper length</legend>
          <div className="paper-options">
            <label><input type="radio" name="length" checked={!useQuestionCount} onChange={() => setUseQuestionCount(false)} />Around {config.targetMarks} marks</label>
            <label><input type="radio" name="length" checked={useQuestionCount} onChange={() => setUseQuestionCount(true)} />Set number of questions</label>
          </div>
          {useQuestionCount && <label className="paper-score">
            Number of questions
            <input type="number" min={1} max={config.maxQuestions} step={1} required value={questionCount} onChange={event => setQuestionCount(event.target.value)} />
          </label>}
        </fieldset>
        <fieldset disabled={busy}><legend>Paper format</legend><div className="paper-options">
          <label><input type="radio" name="format" checked={format === 'questions'} onChange={() => setFormat('questions')} />Questions only</label>
          <label><input type="radio" name="format" checked={format === 'working'} onChange={() => setFormat('working')} />Questions with working space</label>
        </div></fieldset>
        {progress.error && account.user && <p className="form-error" role="alert">{progress.error}</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="pixel-button button-primary" disabled={busy || account.loading || (useTopics && !selectedTopics.length) || (!!account.user && (progress.loading || !!progress.error))}>{busy ? 'Building your paper…' : 'Generate Paper'}</button>
      </form>}
    </section>
  </main>;
}
