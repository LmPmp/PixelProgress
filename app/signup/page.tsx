import { Suspense } from 'react';
import AccountForm from '@/components/AccountForm';
export const metadata = { title: 'Create an account | Pixel Progress', robots: { index: false, follow: false } };
export default function Page() {
  return <Suspense fallback={<p className="account-page surface-panel" role="status">Loading…</p>}><AccountForm mode="signup" /></Suspense>;
}
