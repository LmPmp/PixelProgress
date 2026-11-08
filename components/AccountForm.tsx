'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { createUserWithEmailAndPassword, sendPasswordResetEmail, signInWithEmailAndPassword } from 'firebase/auth';
import { useAccount } from '@/components/AccountProvider';
import { accountError, getFirebaseClient } from '@/lib/firebase/client';

type Mode = 'login' | 'signup' | 'reset';
export default function AccountForm({ mode }: { mode: Mode }) {
  const account = useAccount();
  const router = useRouter();
  const search = useSearchParams();
  const requested = search.get('next');
  // Only return to a local question URL or profile; never accept arbitrary redirects.
  const destination = requested && /^\/topics(?:\?question=[a-zA-Z0-9_-]+)?$/.test(requested) ? requested : '/profile';
  const suffix = `?next=${encodeURIComponent(destination)}`;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const title = mode === 'signup' ? 'Create an account' : mode === 'reset' ? 'Reset your password' : 'Log in';

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(''); setMessage('');
    if (mode === 'signup' && password !== confirmation) { setError('Your passwords do not match.'); return; }
    const client = getFirebaseClient();
    if (!client || account.loading || busy) return;
    setBusy(true);
    try {
      if (mode === 'reset') {
        await sendPasswordResetEmail(client.auth, email.trim());
        setMessage('If an account exists for this email, a password reset link has been sent. Check your inbox.');
      } else {
        if (mode === 'signup') await createUserWithEmailAndPassword(client.auth, email.trim(), password);
        else await signInWithEmailAndPassword(client.auth, email.trim(), password);
        setPassword(''); setConfirmation('');
        router.replace(destination);
      }
    } catch (failure) {
      if (mode === 'reset' && (failure as { code?: string }).code === 'auth/user-not-found') {
        setMessage('If an account exists for this email, a password reset link has been sent. Check your inbox.');
      } else setError(accountError(failure));
    } finally { setBusy(false); }
  }

  return (
    <section className="account-page surface-panel">
      <h1>{title}</h1>
      {!account.configured ? <p role="status">Accounts are not available yet. You can still <Link href="/topics">practise every question</Link>.</p> : account.user && mode !== 'reset' ? <p>You are logged in. <Link href={destination}>Continue</Link></p> : (
        <form onSubmit={submit} className="account-form">
          <p>{mode === 'reset' ? 'We’ll email you a link to choose a new password.' : 'Save your marks and see your private pixel progress.'}</p>
          <label>Email<input type="email" name="email" autoComplete="email" required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} /></label>
          {mode !== 'reset' && <label>Password<input type="password" name="password" autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} minLength={mode === 'signup' ? 12 : undefined} required value={password} onChange={e => setPassword(e.target.value)} /></label>}
          {mode === 'signup' && <><p className="form-hint">Use at least 12 characters. We only ask for your email and password.</p><label>Confirm password<input type="password" name="confirmation" autoComplete="new-password" required value={confirmation} onChange={e => setConfirmation(e.target.value)} /></label></>}
          <button className="pixel-button button-primary" disabled={busy || account.loading || !!account.error}>{busy ? 'Please wait…' : title}</button>
          {(error || account.error) && <p className="form-error" role="alert">{error || account.error}</p>}
          {message && <p role="status">{message}</p>}
          <div className="account-links">
            {mode !== 'login' && <Link href={`/login${suffix}`}>Log in</Link>}
            {mode !== 'signup' && <Link href={`/signup${suffix}`}>Create an account</Link>}
            {mode === 'login' && <Link href={`/reset-password${suffix}`}>Forgot password?</Link>}
          </div>
        </form>
      )}
    </section>
  );
}
