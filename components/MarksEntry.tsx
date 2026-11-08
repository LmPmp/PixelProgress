'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import { accountError, getFirebaseClient } from '@/lib/firebase/client';
import { saveResult } from '@/lib/firebase/save-result.mjs';
import { questionHref, validMarks } from '@/lib/progress.mjs';

export default function MarksEntry({ question }: { question: { id: string; marks: number } }) {
  const { user, loading, configured } = useAccount();
  const progress = useProgress();
  const existing = progress.results[question.id];
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const value = draft ?? (existing ? String(existing.marksAwarded) : '');
  if (!configured || loading) return null;
  if (!user) return <p className="marks-entry surface-panel"><Link href={`/login?next=${encodeURIComponent(questionHref(question.id))}`}>Log in</Link> to save your mark.</p>;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(''); setError('');
    if (!/^\d+$/.test(value) || !validMarks(Number(value), question.marks)) { setError(`Enter a whole number from 0 to ${question.marks}.`); return; }
    const client = getFirebaseClient();
    if (!client || !user || client.auth.currentUser?.uid !== user.uid || busy) return;
    setBusy(true);
    try {
      await saveResult(client.db, user.uid, question, Number(value));
      setMessage('Mark saved.');
      setDraft(null);
    } catch (failure) { setError(accountError(failure)); }
    finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="marks-entry surface-panel">
      <div className="marks-entry-controls">
        <label htmlFor={`mark-${question.id}`}>Your mark:</label>
        <input id={`mark-${question.id}`} type="number" inputMode="numeric" min="0" max={question.marks} step="1" required value={value} disabled={busy || progress.loading || !!progress.error} onChange={e => { setDraft(e.target.value); setMessage(''); setError(''); }} />
        <span>/ {question.marks}</span>
        <button className="pixel-button button-primary" disabled={busy || progress.loading || !!progress.error}>{busy ? 'Saving…' : existing ? 'Update mark' : 'Submit'}</button>
      </div>
      {progress.loading && <p role="status">Loading your mark…</p>}
      {(error || progress.error) && <p role="alert" className="form-error">{error || progress.error}</p>}
      {message && <p role="status">{message}</p>}
    </form>
  );
}
