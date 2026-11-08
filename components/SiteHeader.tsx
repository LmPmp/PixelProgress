'use client';
import Link from 'next/link';
import ThemeToggle from '@/components/ThemeToggle';
import { useAccount } from '@/components/AccountProvider';

export default function SiteHeader() {
  const { user, loading } = useAccount();
  return (
    <header className="app-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Pixel Progress home"><span className="brand-copy"><strong>Pixel Progress</strong></span></Link>
        <div className="header-actions">
          <nav className="site-nav" aria-label="Main navigation">
            <Link href="/">Home</Link>
            {/* Reloading also returns an open question viewer to the topic selector. */}
            <a href="/topics">Choose a Topic</a>
            {loading ? <span className="nav-status">Loading…</span> : user ? <><Link href="/profile">My Progress</Link><Link href="/account">My Account</Link></> : <Link href="/login">Log in</Link>}
          </nav>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
