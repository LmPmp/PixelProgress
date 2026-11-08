'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { sendPasswordResetEmail, updateProfile, type User } from 'firebase/auth';
import { useAccount } from '@/components/AccountProvider';
import { accountError, getFirebaseClient } from '@/lib/firebase/client';

export default function AccountSettings() {
  const account = useAccount();
  const router = useRouter();
  useEffect(() => {
    if (!account.loading && !account.user && !account.error) router.replace('/login?next=%2Faccount');
  }, [account.loading, account.user, account.error, router]);
  if (account.error) return <section className="account-page surface-panel" role="alert">{account.error}</section>;
  if (!account.user || account.loading) return <p className="account-page surface-panel" role="status">Loading your account…</p>;
  return <AccountDetails key={account.user.uid} user={account.user} />;
}

function AccountDetails({ user }: { user: User }) {
  const { logout } = useAccount();
  const router = useRouter();
  const [name, setName] = useState(user.displayName ?? '');
  const [savedName, setSavedName] = useState(user.displayName ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const passwordAccount = user.providerData.some(provider => provider.providerId === 'password');
  const providers = [user.providerData.some(provider => provider.providerId === 'google.com') && 'Google', passwordAccount && 'Email/Password'].filter(Boolean).join(' and ');
  const created = user.metadata.creationTime ? new Date(user.metadata.creationTime) : null;

  async function act(action: 'name' | 'reset' | 'logout', event?: FormEvent) {
    event?.preventDefault();
    if (busy) return;
    setError(''); setMessage('');
    const client = getFirebaseClient();
    if (!client || client.auth.currentUser !== user) { setError('Please log in again to manage your account.'); return; }
    setBusy(true);
    try {
      if (action === 'name') {
        if (name.trim().length > 80) { setError('Use 80 characters or fewer.'); return; }
        await updateProfile(client.auth.currentUser, { displayName: name.trim() || null });
        setSavedName(name.trim()); setName(name.trim()); setMessage('Display name saved.');
      } else if (action === 'reset' && passwordAccount && user.email) {
        await sendPasswordResetEmail(client.auth, user.email);
        setMessage('Password reset email requested. Check your inbox for a link to choose a new password.');
      } else if (action === 'logout') {
        await logout(); router.replace('/login');
      }
    } catch (failure) { setError(accountError(failure)); }
    finally { setBusy(false); }
  }

  return <section className="account-page surface-panel">
    <h1>My Account</h1>
    <dl className="account-details">
      {savedName && <><dt>Display name</dt><dd>{savedName}</dd></>}
      <dt>Email</dt><dd>{user.email ?? 'Not provided'}</dd>
      <dt>Sign-in method</dt><dd>{providers || 'Not available'}</dd>
      {created && !Number.isNaN(created.getTime()) && <><dt>Account created</dt><dd><time dateTime={created.toISOString()}>{created.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}</time></dd></>}
    </dl>
    <form className="account-form" onSubmit={event => void act('name', event)}>
      <label>Display name<input name="displayName" autoComplete="nickname" maxLength={80} value={name} disabled={busy} onChange={event => { setName(event.target.value); setMessage(''); }} /></label>
      <p className="form-hint">Optional. Leave blank to remove your display name.</p>
      <button className="pixel-button button-primary" disabled={busy}>Save display name</button>
    </form>
    {passwordAccount && user.email && <div className="account-password">
      <h2>Password</h2><p>We’ll email you a secure link to choose a new password.</p>
      <button type="button" className="pixel-button button-secondary" disabled={busy} onClick={() => void act('reset')}>Send password reset email</button>
    </div>}
    {error && <p className="form-error" role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    <button type="button" className="pixel-button account-signout" disabled={busy} onClick={() => void act('logout')}>Sign out</button>
  </section>;
}
