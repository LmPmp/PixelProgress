'use client';

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { browserLocalPersistence, onAuthStateChanged, setPersistence, signOut, type User } from 'firebase/auth';
import { collection, doc, onSnapshot, setDoc } from 'firebase/firestore';
import { accountError, firebaseConfigured, getFirebaseClient } from '@/lib/firebase/client';
import type { Results } from '@/lib/progress.mjs';
import type { CourseSelection, IalUnit, Qualification } from '@/lib/qualification-types';
import { defaultIalUnit, parseCourseSelection, qualificationSelectionKey, readStoredQualification, selectionFromLegacy, writeStoredQualification } from '@/lib/qualification-routing.mjs';

export type QualificationId = Qualification | IalUnit;
function readLocalPreference(): CourseSelection | null {
  try {
    const storage = window.localStorage;
    const stored = storage.getItem(qualificationSelectionKey);
    if (stored) {
      try {
        const selection = parseCourseSelection(JSON.parse(stored));
        if (selection) return selection;
      } catch { /* Fall back to the legacy preference if the JSON is malformed. */ }
    }
    return selectionFromLegacy(readStoredQualification(storage));
  } catch { return null; }
}
function writeLocalPreference(value: CourseSelection) {
  try {
    window.localStorage.setItem(qualificationSelectionKey, JSON.stringify(value));
    writeStoredQualification(window.localStorage, value.qualification === '4ma1' ? '4ma1' : value.unit ?? defaultIalUnit);
  } catch { /* Browser storage can be disabled. */ }
}

type Account = {
  user: User | null;
  loading: boolean;
  configured: boolean;
  error: string;
  logout: () => Promise<void>;
  preferredQualification: Qualification | null;
  selectedUnit: IalUnit | null;
  preferenceLoading: boolean;
  setPreferredQualification: (value: QualificationId) => Promise<void>;
};
const AccountContext = createContext<Account | null>(null);
const ProgressContext = createContext<{ results: Results; loading: boolean; error: string }>({ results: {}, loading: false, error: '' });
export function useAccount() {
  const value = useContext(AccountContext);
  if (!value) throw new Error('AccountProvider is required');
  return value;
}
export function useProgress() { return useContext(ProgressContext); }
export function usePreferredQualification() {
  const { preferredQualification, preferenceLoading, setPreferredQualification } = useAccount();
  return { preferredQualification, preferenceLoading, setPreferredQualification };
}
export function useCourseSelection() {
  const { preferredQualification, selectedUnit, preferenceLoading, setPreferredQualification } = useAccount();
  return { qualification: preferredQualification, unit: selectedUnit, preferenceLoading, setPreferredQualification };
}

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
  const [preferenceState, setPreferenceState] = useState<{ owner: string | null; value: CourseSelection | null; loaded: boolean }>({ owner: null, value: null, loaded: false });
  const migratedUsers = useRef(new Set<string>());
  const activeOwner = user?.uid ?? null;
  const preferenceLoading = loading || !preferenceState.loaded || preferenceState.owner !== activeOwner;
  const preferredQualification = preferenceLoading ? null : preferenceState.value?.qualification ?? null;
  const selectedUnit = preferenceLoading ? null : preferenceState.value?.unit ?? null;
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
  useEffect(() => {
    if (loading) return;
    let active = true;
    if (!user) {
      void Promise.resolve().then(() => {
        if (active) setPreferenceState({ owner: null, value: readLocalPreference(), loaded: true });
      });
      return () => { active = false; };
    }

    const client = getFirebaseClient();
    if (!client) {
      void Promise.resolve().then(() => {
        if (active) setPreferenceState({ owner: user.uid, value: null, loaded: true });
      });
      return () => { active = false; };
    }
    const preferenceRef = doc(client.db, 'users', user.uid, 'preferences', 'settings');
    const unsubscribe = onSnapshot(preferenceRef, snapshot => {
      if (!active) return;
      const data = snapshot.data();
      const savedSelection = parseCourseSelection(data?.selectedCourse);
      const value = savedSelection ?? selectionFromLegacy(data?.preferredQualification);
      if (value) {
        setPreferenceState({ owner: user.uid, value, loaded: true });
        writeLocalPreference(value);
        const preferredQualification = value.qualification === '4ma1' ? '4ma1' : value.unit ?? defaultIalUnit;
        if (!savedSelection || data?.preferredQualification !== preferredQualification) {
          void setDoc(preferenceRef, { selectedCourse: value, preferredQualification }, { merge: true });
        }
      } else {
        const local = readLocalPreference();
        setPreferenceState({ owner: user.uid, value: local, loaded: true });
        if (local && !migratedUsers.current.has(user.uid)) {
          migratedUsers.current.add(user.uid);
          void setDoc(preferenceRef, { selectedCourse: local, preferredQualification: local.qualification === '4ma1' ? '4ma1' : local.unit ?? defaultIalUnit }, { merge: true }).catch(() => {
            migratedUsers.current.delete(user.uid);
          });
        }
      }
    }, () => {
      if (active) setPreferenceState({ owner: user.uid, value: readLocalPreference(), loaded: true });
    });
    return () => { active = false; unsubscribe(); };
  }, [loading, user]);

  async function setPreferredQualification(value: QualificationId) {
    const previous = preferenceState.value;
    const selection: CourseSelection = value === '4ma1' ? { qualification: '4ma1', unit: null }
      : value === 'ial' ? { qualification: 'ial', unit: previous?.qualification === 'ial' ? previous.unit : defaultIalUnit }
      : { qualification: 'ial', unit: value };
    setPreferenceState({ owner: activeOwner, value: selection, loaded: true });
    writeLocalPreference(selection);
    if (!user) return;
    const client = getFirebaseClient();
    if (!client) return;
    try {
      await setDoc(doc(client.db, 'users', user.uid, 'preferences', 'settings'), { selectedCourse: selection, preferredQualification: selection.qualification === '4ma1' ? '4ma1' : selection.unit ?? defaultIalUnit }, { merge: true });
      migratedUsers.current.add(user.uid);
    } catch { /* The local preference remains available if the profile write is unavailable. */ }
  }
  async function logout() {
    const client = getFirebaseClient();
    if (!client) return;
    await signOut(client.auth);
    setUser(null);
  }
  return (
    <AccountContext.Provider value={{ user, loading, configured: firebaseConfigured, error, logout, preferredQualification, selectedUnit, preferenceLoading, setPreferredQualification }}>
      {/* Remount immediately on account changes so another student's marks cannot flash. */}
      <PrivateProgress key={user?.uid ?? 'guest'} userId={user?.uid ?? null}>{children}</PrivateProgress>
    </AccountContext.Provider>
  );
}
