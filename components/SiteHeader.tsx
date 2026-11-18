'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import ThemeToggle from '@/components/ThemeToggle';
import { useAccount } from '@/components/AccountProvider';
import { qualificationDestination } from '@/lib/qualification-routing.mjs';

export default function SiteHeader() {
  const pathname = usePathname();
  const { preferredQualification, selectedUnit } = useAccount();
  const onIal = pathname === '/ial' || pathname.startsWith('/ial/');
  const onIgcse = pathname === '/igcse' || pathname.startsWith('/igcse/');
  const privateRoute = ['/account', '/login', '/signup', '/reset-password'].includes(pathname);
  const s1 = pathname === '/ial/s1' || pathname.startsWith('/ial/s1/');
  const preferredBank = preferredQualification === 'ial' ? selectedUnit : preferredQualification;
  const qualification = onIal ? (s1 ? 'wst01' : 'wma11') : onIgcse ? '4ma1' : privateRoute ? preferredBank : null;
  const isIalUnit = qualification === 'wma11' || qualification === 'wst01';
  const base = isIalUnit ? '/ial' : qualification === '4ma1' ? '/igcse' : '';
  return (
    <header className="app-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Pixel Progress home"><span className="brand-copy"><strong>Pixel Progress</strong></span></Link>
        <div className="header-actions">
          {(base || privateRoute) && <nav className="site-nav" aria-label="Main navigation">
            {base && qualification && <>
              {isIalUnit ? <Link href="/ial">Change unit</Link> : <Link href={base}>Home</Link>}
              <Link href={qualificationDestination(qualification, 'topics')}>Revise Topics</Link>
              {isIalUnit && <Link href={qualificationDestination(qualification, 'papers')}>Create Paper</Link>}
              <Link href={qualificationDestination(qualification, 'progress')}>My Progress</Link>
              <Link href="/account">My Account</Link>
              <Link className="change-qualification-nav" href={isIalUnit ? '/ial' : '/?change=1'}>{isIalUnit ? 'Change unit' : 'Change qualification'}</Link>
            </>}
            {!base && privateRoute && <Link href="/account">My Account</Link>}
          </nav>}
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
