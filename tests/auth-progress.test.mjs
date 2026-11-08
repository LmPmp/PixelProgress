import test from 'node:test';
import assert from 'node:assert/strict';
import { initializeApp, deleteApp } from 'firebase/app';
import { getAuth, connectAuthEmulator, createUserWithEmailAndPassword, signOut, signInWithEmailAndPassword, sendPasswordResetEmail, confirmPasswordReset } from 'firebase/auth';
import { getFirestore, connectFirestoreEmulator, doc, getDoc, getDocs, collection, terminate } from 'firebase/firestore';
import { initializeTestEnvironment } from '@firebase/rules-unit-testing';
import { setDoc } from 'firebase/firestore';
import { saveResult } from '../lib/firebase/save-result.mjs';

// Synthetic accounts exist only in the isolated demo project emulator, never production.
test('real Auth emulator signup/login/reset and progress survives logout/login and fresh SDK instances', async () => {
  const projectId = 'demo-pixel-progress';
  const question = { id: 'auth-test-question', marks: 6 };
  const environment = await initializeTestEnvironment({ projectId, firestore: { host: '127.0.0.1', port: 8080 } });
  await environment.withSecurityRulesDisabled(async ctx => setDoc(doc(ctx.firestore(), 'questionCatalog', question.id), { maximumMarks: 6 }));
  const clients = [];
  function client(name) {
    const app = initializeApp({ projectId, apiKey: 'demo-api-key', authDomain: `${projectId}.firebaseapp.com` }, name);
    const auth = getAuth(app); connectAuthEmulator(auth, 'http://127.0.0.1:9099', { disableWarnings: true });
    const db = getFirestore(app); connectFirestoreEmulator(db, '127.0.0.1', 8080);
    clients.push({ app, db }); return { auth, db };
  }
  try {
    const email = `test-${Date.now()}@example.test`;
    const password = 'Local-test-password-926';
    const first = client('first');
    const { user } = await createUserWithEmailAndPassword(first.auth, email, password);
    await saveResult(first.db, user.uid, question, 4);
    const firstSaved = (await getDoc(doc(first.db, 'users', user.uid, 'progress', question.id))).data();
    await signOut(first.auth);
    const second = client('fresh-client');
    const loggedIn = await signInWithEmailAndPassword(second.auth, email, password);
    assert.equal(loggedIn.user.uid, user.uid);
    assert.equal((await getDoc(doc(second.db, 'users', user.uid, 'progress', question.id))).data().marksAwarded, 4);
    await saveResult(second.db, user.uid, question, 6);
    const saved = await getDocs(collection(second.db, 'users', user.uid, 'progress'));
    assert.equal(saved.size, 1);
    assert.equal(saved.docs[0].data().marksAwarded, 6);
    assert.equal(saved.docs[0].data().firstAttemptedAt.toMillis(), firstSaved.firstAttemptedAt.toMillis());
    await sendPasswordResetEmail(second.auth, email);
    const codes = await (await fetch(`http://127.0.0.1:9099/emulator/v1/projects/${projectId}/oobCodes`)).json();
    const code = codes.oobCodes.find(code => code.email === email && code.requestType === 'PASSWORD_RESET');
    assert.ok(code);
    await confirmPasswordReset(second.auth, code.oobCode, 'Updated-test-password-927');
    await signOut(second.auth);
    await signInWithEmailAndPassword(second.auth, email, 'Updated-test-password-927');
    assert.equal((await getDoc(doc(second.db, 'users', user.uid, 'progress', question.id))).data().marksAwarded, 6);
  } finally {
    for (const { app, db } of clients) { await terminate(db); await deleteApp(app); }
    await environment.cleanup();
  }
});
