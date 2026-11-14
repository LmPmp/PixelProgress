'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import ThemeToggle from '@/components/ThemeToggle';
import { useAccount } from '@/components/AccountProvider';

export default function SiteHeader() {
  const pathname = usePathname();
  const { preferredQualification } = useAccount();
  const onIal = pathname === '/ial' || pathname.startsWith('/ial/');
  const onIgcse = pathname === '/igcse' || pathname.startsWith('/igcse/');
  const privateRoute = ['/account', '/login', '/signup', '/reset-password'].includes(pathname);
  const qualification = onIal ? 'wma11' : onIgcse ? '4ma1' : privateRoute ? preferredQualification : null;
  const base = qualification === 'wma11' ? '/ial' : qualification === '4ma1' ? '/igcse' : '';
  return (
    <header className="app-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Pixel Progress home"><span className="brand-copy"><strong>Pixel Progress</strong></span></Link>
        <div className="header-actions">
          {(base || privateRoute) && <nav className="site-nav" aria-label="Main navigation">
            {base && <>
              <Link href={base}>Home</Link>
              <Link href={`${base}/topics`}>Revise Topics</Link>
              {qualification === 'wma11' && <Link href="/ial/papers">Create Paper</Link>}
              <Link href={`${base}/progress`}>My Progress</Link>
              <Link href="/account">My Account</Link>
              <Link className="change-qualification-nav" href="/?change=1">Change Qualification</Link>
            </>}
            {!base && privateRoute && <Link href="/account">My Account</Link>}
          </nav>}
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
