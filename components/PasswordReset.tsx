'use client';

import { useEffect, useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { confirmPasswordReset, verifyPasswordResetCode } from 'firebase/auth';
import AccountForm from '@/components/AccountForm';
import { accountError, getFirebaseClient } from '@/lib/firebase/client';

export default function PasswordReset() {
  const search = useSearchParams();
  const mode = search.get('mode');
  const code = search.get('oobCode');
  if (mode === null && code === null) return <AccountForm mode="reset" />;
  return <ResetCompletion key={`${mode}:${code}`} code={mode === 'resetPassword' ? code : null} />;
}

function ResetCompletion({ code }: { code: string | null }) {
  const [checking, setChecking] = useState(true);
  const [valid, setValid] = useState(false);
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [complete, setComplete] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    async function verify() {
      try {
        const client = getFirebaseClient();
        if (!code) throw { code: 'auth/invalid-action-code' };
        if (!client) throw new Error('Configuration unavailable');
        await verifyPasswordResetCode(client.auth, code);
        if (active) setValid(true);
      } catch (failure) { if (active) setError(accountError(failure)); }
      finally { if (active) setChecking(false); }
    }
    void verify();
    return () => { active = false; };
  }, [code]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!valid || !code || busy) return;
    setError('');
    if (password !== confirmation) { setError('Your passwords do not match.'); return; }
    const client = getFirebaseClient();
    if (!client) return;
    setBusy(true);
    try {
      await confirmPasswordReset(client.auth, code, password);
      setPassword(''); setConfirmation(''); setComplete(true);
    } catch (failure) {
      setError(accountError(failure));
      if (['auth/expired-action-code', 'auth/invalid-action-code', 'auth/user-disabled', 'auth/user-not-found'].includes((failure as { code?: string }).code ?? '')) setValid(false);
    } finally { setBusy(false); }
  }

  return <section className="account-page surface-panel">
    <h1>Choose a new password</h1>
    {checking ? <p role="status">Checking your reset link…</p> : complete ? <><p role="status">Your password has been changed. Log in with your new password.</p><Link href="/login">Log in</Link></> : <>
      {valid && <form className="account-form" onSubmit={submit}>
        <label>New password<input name="password" type="password" autoComplete="new-password" minLength={12} required disabled={busy} value={password} onChange={event => setPassword(event.target.value)} /></label>
        <p className="form-hint">Use at least 12 characters.</p>
        <label>Confirm password<input name="confirmation" type="password" autoComplete="new-password" required disabled={busy} value={confirmation} onChange={event => setConfirmation(event.target.value)} /></label>
        <button className="pixel-button button-primary" disabled={busy}>{busy ? 'Saving…' : 'Save new password'}</button>
      </form>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {!valid && <Link href="/reset-password">Request a new reset link</Link>}
    </>}
  </section>;
}
