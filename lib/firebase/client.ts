import { getApps, initializeApp } from 'firebase/app';
import { connectAuthEmulator, getAuth } from 'firebase/auth';
import { connectFirestoreEmulator, getFirestore } from 'firebase/firestore';

const config = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
};

export const firebaseConfigured = Object.values(config).every(Boolean);
let client: ReturnType<typeof initialise> | null = null;
function initialise() {
  const existing = getApps().find(app => app.name === 'pixel-progress');
  const app = existing ?? initializeApp(config, 'pixel-progress');
  const auth = getAuth(app);
  const db = getFirestore(app); // Memory cache only: no private progress left in IndexedDB.
  if (!existing && process.env.NEXT_PUBLIC_FIREBASE_USE_EMULATORS === 'true') {
    if (!['localhost', '127.0.0.1'].includes(window.location.hostname) || !config.projectId?.startsWith('demo-')) {
      throw new Error('Emulators require localhost and a demo- project ID.');
    }
    const authPort = Number(process.env.NEXT_PUBLIC_FIREBASE_AUTH_EMULATOR_PORT || 9099);
    const firestorePort = Number(process.env.NEXT_PUBLIC_FIREBASE_FIRESTORE_EMULATOR_PORT || 8080);
    if (![authPort, firestorePort].every(port => Number.isInteger(port) && port > 0 && port <= 65535)) {
      throw new Error('Invalid local emulator ports.');
    }
    connectAuthEmulator(auth, `http://127.0.0.1:${authPort}`, { disableWarnings: true });
    connectFirestoreEmulator(db, '127.0.0.1', firestorePort);
  }
  return { auth, db };
}

export function getFirebaseClient() {
  if (!firebaseConfigured || typeof window === 'undefined') return null;
  return client ??= initialise();
}

export function accountError(error: unknown): string {
  const code = (error as { code?: string })?.code;
  if (code === 'auth/expired-action-code' || code === 'auth/invalid-action-code') return 'This password reset link has expired or is invalid. Please request a new link.';
  if (code === 'auth/requires-recent-login') return 'Please log in again before changing your account.';
  if (code === 'auth/popup-closed-by-user' || code === 'auth/cancelled-popup-request') return 'Google sign-in was cancelled. Try again when you are ready.';
  if (code === 'auth/popup-blocked') return 'Allow pop-ups for this site, then try Google sign-in again.';
  if (code === 'auth/unauthorized-domain') return 'Google sign-in is not configured for this domain. Please contact the site owner.';
  if (code === 'auth/account-exists-with-different-credential') return 'An account already exists with this email. Log in using your existing sign-in method.';
  if (code === 'auth/network-request-failed' || code === 'unavailable') return 'Unable to connect. Check your connection and try again.';
  if (code === 'auth/too-many-requests') return 'Too many requests. Please wait before trying again.';
  if (code === 'auth/weak-password' || code === 'auth/password-does-not-meet-requirements') return 'Choose a stronger password that meets the password requirements.';
  if (code === 'auth/invalid-email') return 'Enter a valid email address.';
  if (code === 'auth/email-already-in-use') return 'Unable to create this account. Try logging in or resetting your password.';
  if (['auth/invalid-credential', 'auth/user-not-found', 'auth/wrong-password', 'auth/user-disabled'].includes(code ?? '')) return 'Unable to log in. Check your email and password, or reset your password.';
  if (code === 'permission-denied') return 'Unable to access progress. Please log in again. If this continues, contact the site owner.';
  return 'Something went wrong. Please try again.';
}
