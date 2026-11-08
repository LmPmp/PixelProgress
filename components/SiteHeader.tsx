'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import ThemeToggle from '@/components/ThemeToggle';
import { useAccount } from '@/components/AccountProvider';
import { accountError } from '@/lib/firebase/client';

export default function SiteHeader() {
  const { user, loading, logout } = useAccount();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function logOut() {
    setBusy(true); setError('');
    try { await logout(); router.push('/'); }
    catch (failure) { setError(accountError(failure)); }
    finally { setBusy(false); }
  }
  return (
    <header className="app-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Pixel Progress home"><span className="brand-copy"><strong>Pixel Progress</strong></span></Link>
        <div className="header-actions">
          <nav className="site-nav" aria-label="Main navigation">
            <Link href="/">Home</Link>
            {/* Reloading also returns an open question viewer to the topic selector. */}
            <a href="/topics">Choose a Topic</a>
            <Link href="/profile">My Progress</Link>
            {loading ? <span className="nav-status">Loading…</span> : user ? <button type="button" disabled={busy} onClick={logOut}>{busy ? 'Logging out…' : 'Log out'}</button> : <Link href="/login">Log in</Link>}
          </nav>
          <ThemeToggle />
        </div>
      </div>
      {error && <p className="header-error" role="alert">{error}</p>}
    </header>
  );
}
