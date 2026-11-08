'use client';
import type { ReactNode } from 'react';
import { useAccount } from '@/components/AccountProvider';
export default function HomeContent({ children, dashboard }: { children: ReactNode; dashboard: ReactNode }) {
  const { user, loading } = useAccount();
  if (loading) return <p className="account-page surface-panel" role="status">Loading…</p>;
  return user ? dashboard : children;
}
