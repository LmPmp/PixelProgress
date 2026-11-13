'use client';
import { useRef, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import { historyEligibility } from '@/lib/papers/selection.mjs';
import { paperRequest } from '@/lib/papers/client';
import PaperDownloads from '@/components/PaperDownloads';
import type { Difficulty, PaperSpec } from '@/lib/papers/types';
type Props = { questions: { id: string; topic: string; marks: number }[]; config: { areaByTopic: Record<string, string>; historyThreshold: { attempts: number; topics: number; areas: number } } };
export default function PaperGenerator(props: Props) {
  const { user } = useAccount();
  return <GeneratorForm key={user?.uid ?? 'guest'} {...props} />;
}
function GeneratorForm({ questions, config }: Props) {
  const account = useAccount(), progress = useProgress();
  const [difficulty, setDifficulty] = useState<Difficulty>('normal');
  const [history, setHistory] = useState<'unseen' | 'attempted'>('unseen');
  const [format, setFormat] = useState<'questions' | 'working'>('working');
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [paper, setPaper] = useState<PaperSpec | null>(null);
  const pending = useRef<{ id: string; settings: string } | null>(null), locked = useRef(false);
  const eligibility = historyEligibility(questions, progress.results, config);
  const settings = `${difficulty}:${history}:${format}`;
  async function generate(event: FormEvent) {
    event.preventDefault(); if (locked.current) return;
    locked.current = true; setBusy(true); setError('');
    if (!pending.current || pending.current.settings !== settings) pending.current = { id: crypto.randomUUID(), settings };
    try {
      const result = await paperRequest('/api/papers', account.user, { method: 'POST', body: JSON.stringify({ id: pending.current.id, module: 'wma11', difficulty, history, format }) });
      setPaper(result); pending.current = null;
    } catch (failure) { setError(failure instanceof Error ? failure.message : 'Generation failed. Please retry.'); }
    finally { locked.current = false; setBusy(false); }
  }
  return <main className="paper-page">
    <Link className="back-link" href="/topics?qualification=wma11">← Pure Mathematics 1</Link>
    <section className="surface-panel">
      <h1>Create a Past Paper</h1><p>Pure Mathematics 1 · Around 75 marks · A fresh mix of P1 topics.</p>
      {!account.user && <p><Link href="/login?next=%2Fpapers">Log in</Link> to exclude your attempted questions, save papers and record results. Anonymous papers use the available bank and are not saved.</p>}
      {paper ? <div aria-live="polite">
        <h2>Your paper is ready</h2>
        <p>Pure Mathematics 1 · <span className="paper-capitalise">{paper.difficulty}</span></p>
        <dl className="paper-summary"><div><dt>Questions</dt><dd>{paper.questions.length}</dd></div><div><dt>Total marks</dt><dd>{paper.totalMarks}</dd></div><div><dt>Paper ID</dt><dd>{paper.id.slice(0, 8).toUpperCase()}</dd></div></dl>
        <PaperDownloads paper={paper} />
        {paper.userId ? <p>Saved to <Link href="/profile?qualification=wma11#my-past-papers">My Past Papers</Link>.</p> : <p>Download both PDFs before leaving this page. This anonymous paper is not saved.</p>}
        <button className="pixel-button" onClick={() => setPaper(null)}>Create another paper</button>
      </div> : <form onSubmit={generate} className="paper-config">
        <fieldset disabled={busy}><legend>Difficulty</legend><div className="paper-options">{(['easy', 'normal', 'hard'] as const).map(value => <label key={value}><input type="radio" name="difficulty" checked={difficulty === value} onChange={() => setDifficulty(value)} /><span className="paper-capitalise">{value}</span></label>)}</div>
          <p>{difficulty === 'normal' ? 'A mix of accessible, intermediate and demanding questions, balanced against complete P1 papers.' : difficulty === 'easy' ? 'More accessible questions with some variety.' : 'More demanding questions, including longer multistep problems.'}</p>
          <small>Difficulty is an estimated practice level, not an official examiner rating.</small>
        </fieldset>
        <fieldset disabled={busy}><legend>Question history</legend><div className="paper-options">
          <label><input type="radio" name="history" checked={history === 'unseen'} onChange={() => setHistory('unseen')} />Unseen questions</label>
          <label><input type="radio" name="history" checked={history === 'attempted'} disabled={!account.user || !eligibility.unlocked || progress.loading || !!progress.error} aria-describedby="history-explanation" onChange={() => setHistory('attempted')} />Previously attempted questions</label>
        </div><p id="history-explanation">{eligibility.unlocked && account.user ? 'Revisit questions where you scored below full marks. Mastered questions are excluded.' : `Unlock with ${config.historyThreshold.attempts} P1 attempts across ${config.historyThreshold.topics} topics and ${config.historyThreshold.areas} areas. Remaining: ${Math.max(0, config.historyThreshold.attempts - eligibility.attempts)} attempts, ${Math.max(0, config.historyThreshold.topics - eligibility.topics)} topics and ${Math.max(0, config.historyThreshold.areas - eligibility.areas)} areas.`}</p></fieldset>
        <fieldset disabled={busy}><legend>Paper format</legend><div className="paper-options">
          <label><input type="radio" name="format" checked={format === 'questions'} onChange={() => setFormat('questions')} />Questions only</label>
          <label><input type="radio" name="format" checked={format === 'working'} onChange={() => setFormat('working')} />Questions with working space</label>
        </div></fieldset>
        {progress.error && account.user && <p className="form-error" role="alert">{progress.error}</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="pixel-button button-primary" disabled={busy || account.loading || (!!account.user && (progress.loading || !!progress.error))}>{busy ? 'Building your paper…' : 'Generate Paper'}</button>
      </form>}
    </section>
  </main>;
}
