'use client';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useAccount } from '@/components/AccountProvider';
import { paperRequest } from '@/lib/papers/client';
import { validMarks } from '@/lib/progress.mjs';
import { defaultIalUnit, ialUnits, qualificationDestination } from '@/lib/qualification-routing.mjs';
import type { IalUnit } from '@/lib/qualification-types';
import type { PaperSpec } from '@/lib/papers/types';
import PaperDownloads from '@/components/PaperDownloads';
export default function MyPastPapers({ module }: { module: IalUnit }) {
  const { user, loading } = useAccount();
  if (loading || !user) return null;
  return <PaperHistory key={`${user.uid}-${module}`} module={module} />;
}
function PaperHistory({ module }: { module: IalUnit }) {
  const { user } = useAccount();
  const [papers, setPapers] = useState<PaperSpec[]>([]), [loading, setLoading] = useState(true);
  const [error, setError] = useState(''), [cursor, setCursor] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const lock = useRef(false);
  const unit = ialUnits[module];
  const modulePapers = papers.filter(paper => (paper.module ?? defaultIalUnit) === module);
  useEffect(() => {
    let active = true;
    void paperRequest('/api/papers', user).then(data => { if (active) { setPapers(data.papers); setCursor(data.nextCursor); setError(''); } }).catch(e => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user, reload]);
  async function more() {
    if (lock.current || !cursor) return;
    lock.current = true; setLoading(true); setError('');
    try { const data = await paperRequest(`/api/papers?cursor=${cursor}`, user); setPapers(old => [...old, ...data.papers]); setCursor(data.nextCursor); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not load papers.'); }
    finally { setLoading(false); lock.current = false; }
  }
  return <section id="my-past-papers" className="profile-past-papers surface-panel" aria-labelledby="my-past-papers-title">
    <div className="profile-past-papers-heading"><h2 id="my-past-papers-title">My Past Papers</h2><Link className="pixel-button button-secondary" href={qualificationDestination(module, 'papers')}>Create a new paper <span aria-hidden="true">→</span></Link></div>
    {loading && <p role="status">Loading papers…</p>}
    {error && <div role="alert"><p className="form-error">{error}</p><button className="pixel-button" onClick={() => { setLoading(true); setReload(n => n + 1); }}>Retry</button></div>}
    {!loading && !error && !modulePapers.length && <p>{cursor ? `No ${unit.shortName} papers among the records loaded so far.` : `Your generated ${unit.shortName} papers will appear here.`}</p>}
    <div className="paper-history">{modulePapers.map(paper => <SavedPaper key={paper.id} paper={paper} unitName={unit.name} onSaved={updated => setPapers(old => old.map(p => p.id === updated.id ? updated : p))} />)}</div>
    {cursor && <button className="pixel-button" disabled={loading} onClick={() => void more()}>Load older papers</button>}
  </section>;
}
function SavedPaper({ paper, unitName, onSaved }: { paper: PaperSpec; unitName: string; onSaved: (paper: PaperSpec) => void }) {
  const { user } = useAccount();
  const [editing, setEditing] = useState(false), [score, setScore] = useState('');
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const lock = useRef(false);
  async function save(event: FormEvent) {
    event.preventDefault(); if (lock.current) return;
    if (!/^\d+$/.test(score) || !validMarks(Number(score), paper.totalMarks)) { setError(`Enter a whole number from 0 to ${paper.totalMarks}.`); return; }
    lock.current = true; setBusy(true); setError('');
    try { onSaved(await paperRequest(`/api/papers/${paper.id}`, user, { method: 'PATCH', body: JSON.stringify({ score: Number(score) }) })); setEditing(false); }
    catch (e) { setError(e instanceof Error ? e.message : 'Score could not be saved.'); }
    finally { setBusy(false); lock.current = false; }
  }
  return <article className="saved-paper">
    <div className="saved-paper-info"><h3>{unitName}</h3><dl className="saved-paper-meta">
      <div><dt>Difficulty</dt><dd className="paper-capitalise">{paper.difficulty}</dd></div>
      <div><dt>Date</dt><dd><time dateTime={paper.generatedAt}>{paper.generatedAt.slice(0, 10)}</time></dd></div>
      <div><dt>Total marks</dt><dd>{paper.totalMarks}</dd></div>
      <div><dt>Recorded score</dt><dd aria-live="polite">{paper.score === null ? 'Not marked' : `${paper.score} / ${paper.totalMarks} (${(paper.score / paper.totalMarks * 100).toFixed(1)}%)`}</dd></div>
    </dl></div>
    <div className="saved-paper-actions"><PaperDownloads paper={paper} />
    {editing ? <form className="paper-score" onSubmit={save}>
      <label htmlFor={`score-${paper.id}`}>Your score</label><input id={`score-${paper.id}`} type="number" min={0} max={paper.totalMarks} step={1} required value={score} disabled={busy} onChange={e => setScore(e.target.value)} />
      <span>/ {paper.totalMarks}</span><button className="pixel-button button-primary" disabled={busy}>{busy ? 'Saving…' : 'Save score'}</button>
      <button type="button" className="pixel-button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
    </form> : <button className="pixel-button" onClick={() => { setScore(paper.score === null ? '' : String(paper.score)); setError(''); setEditing(true); }}>{paper.score === null ? 'Record Score' : 'Edit Score'}</button>}
    {error && <p role="alert" className="form-error">{error}</p>}</div>
  </article>;
}
