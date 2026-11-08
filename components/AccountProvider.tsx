'use client';

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { browserLocalPersistence, onAuthStateChanged, setPersistence, signOut, type User } from 'firebase/auth';
import { collection, onSnapshot } from 'firebase/firestore';
import { accountError, firebaseConfigured, getFirebaseClient } from '@/lib/firebase/client';
import type { Results } from '@/lib/progress.mjs';

type Account = {
  user: User | null;
  loading: boolean;
  configured: boolean;
  error: string;
  logout: () => Promise<void>;
};
const AccountContext = createContext<Account | null>(null);
const ProgressContext = createContext<{ results: Results; loading: boolean; error: string }>({ results: {}, loading: false, error: '' });
export function useAccount() {
  const value = useContext(AccountContext);
  if (!value) throw new Error('AccountProvider is required');
  return value;
}
export function useProgress() { return useContext(ProgressContext); }

function PrivateProgress({ userId, children }: { userId: string | null; children: ReactNode }) {
  const [state, setState] = useState<{ results: Results; loading: boolean; error: string }>({ results: {}, loading: !!userId, error: '' });
  useEffect(() => {
    if (!userId) return;
    const client = getFirebaseClient();
    if (!client) return;
    let active = true;
    const unsubscribe = onSnapshot(collection(client.db, 'users', userId, 'progress'), { includeMetadataChanges: true }, snapshot => {
      // Never present pending/offline writes as permanently saved results.
      if (!active || snapshot.metadata.hasPendingWrites) return;
      setState({ results: Object.fromEntries(snapshot.docs.map(doc => [doc.id, doc.data()])) as Results, loading: false, error: snapshot.metadata.fromCache ? 'Progress is offline. Reconnect to confirm your latest marks.' : '' });
    }, error => {
      if (active) setState({ results: {}, loading: false, error: accountError(error) });
    });
    return () => { active = false; unsubscribe(); };
  }, [userId]);
  return <ProgressContext.Provider value={state}>{children}</ProgressContext.Provider>;
}

export default function AccountProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(firebaseConfigured);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    let unsubscribe = () => {};
    async function initialise() {
      try {
        const client = getFirebaseClient();
        if (!client) { setLoading(false); return; }
        await setPersistence(client.auth, browserLocalPersistence);
        if (!active) return;
        unsubscribe = onAuthStateChanged(client.auth, nextUser => {
          setUser(nextUser); setLoading(false); setError('');
        }, failure => { setUser(null); setLoading(false); setError(accountError(failure)); });
      } catch (failure) {
        if (active) { setLoading(false); setError(accountError(failure)); }
      }
    }
    void initialise();
    return () => { active = false; unsubscribe(); };
  }, []);
  async function logout() {
    const client = getFirebaseClient();
    if (!client) return;
    await signOut(client.auth);
    setUser(null);
  }
  return (
    <AccountContext.Provider value={{ user, loading, configured: firebaseConfigured, error, logout }}>
      {/* Remount immediately on account changes so another student's marks cannot flash. */}
      <PrivateProgress key={user?.uid ?? 'guest'} userId={user?.uid ?? null}>{children}</PrivateProgress>
    </AccountContext.Provider>
  );
}
