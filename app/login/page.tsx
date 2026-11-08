import { Suspense } from 'react';
import AccountForm from '@/components/AccountForm';
export const metadata = { title: 'Log in | Pixel Progress', robots: { index: false, follow: false } };
export default function Page() {
  return <Suspense fallback={<p className="account-page surface-panel" role="status">Loading…</p>}><AccountForm mode="login" /></Suspense>;
}
