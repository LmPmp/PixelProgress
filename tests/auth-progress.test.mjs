import { firestoreEndpoint, authUrl, firestoreAddress } from './firebase-emulator-config.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { initializeApp, deleteApp } from 'firebase/app';
import { getAuth, connectAuthEmulator, createUserWithEmailAndPassword, signOut, signInWithEmailAndPassword, sendPasswordResetEmail, confirmPasswordReset, GoogleAuthProvider, signInWithCredential, updateProfile, reload, verifyPasswordResetCode } from 'firebase/auth';
import { getFirestore, connectFirestoreEmulator, doc, getDoc, getDocs, collection, terminate } from 'firebase/firestore';
import { initializeTestEnvironment } from '@firebase/rules-unit-testing';
import { setDoc } from 'firebase/firestore';
import { saveResult } from '../lib/firebase/save-result.mjs';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

// Synthetic accounts exist only in the isolated demo project emulator, never production.
test('real Auth emulator signup/login/reset and progress survives logout/login and fresh SDK instances', async () => {
  const projectId = 'demo-pixel-progress';
  const question = { id: 'auth-test-question', marks: 6 };
  const p1Question = JSON.parse(readFileSync(new URL('../data/website/p1-question-index.json', import.meta.url), 'utf8')).questions[0];
  const environment = await initializeTestEnvironment({ projectId, firestore: { ...firestoreEndpoint } });
  await environment.withSecurityRulesDisabled(async ctx => setDoc(doc(ctx.firestore(), 'questionCatalog', question.id), { maximumMarks: 6 }));
  // Exercise the actual deployment sync: manually seeding P1 hid its omission.
  execFileSync(process.execPath, ['scripts/sync-progress-catalog.mjs', projectId], {
    env: { ...process.env, FIRESTORE_EMULATOR_HOST: firestoreAddress },
    cwd: new URL('..', import.meta.url),
  });
  const clients = [];
  function client(name) {
    const app = initializeApp({ projectId, apiKey: 'demo-api-key', authDomain: `${projectId}.firebaseapp.com` }, name);
    const auth = getAuth(app); connectAuthEmulator(auth, authUrl, { disableWarnings: true });
    const db = getFirestore(app); connectFirestoreEmulator(db, firestoreEndpoint.host, firestoreEndpoint.port);
    clients.push({ app, db }); return { auth, db };
  }
  try {
    const email = `test-${Date.now()}@example.test`;
    const password = 'Local-test-password-926';
    const first = client('first');
    const { user } = await createUserWithEmailAndPassword(first.auth, email, password);
    await updateProfile(user, { displayName: 'Pixel Student' });
    await reload(user);
    assert.equal(user.displayName, 'Pixel Student');
    assert.equal(user.providerData.some(provider => provider.providerId === 'password'), true);
    assert.ok(user.metadata.creationTime);
    await saveResult(first.db, user.uid, question, 4);
    const firstSaved = (await getDoc(doc(first.db, 'users', user.uid, 'progress', question.id))).data();
    await signOut(first.auth);
    const second = client('fresh-client');
    const loggedIn = await signInWithEmailAndPassword(second.auth, email, password);
    assert.equal(loggedIn.user.uid, user.uid);
    assert.equal(loggedIn.user.displayName, 'Pixel Student');
    assert.equal((await getDoc(doc(second.db, 'users', user.uid, 'progress', question.id))).data().marksAwarded, 4);
    await saveResult(second.db, user.uid, question, 6);
    const saved = await getDocs(collection(second.db, 'users', user.uid, 'progress'));
    assert.equal(saved.size, 1);
    assert.equal(saved.docs[0].data().marksAwarded, 6);
    assert.equal(saved.docs[0].data().firstAttemptedAt.toMillis(), firstSaved.firstAttemptedAt.toMillis());
    await saveResult(second.db, user.uid, p1Question, 2);
    assert.equal((await getDocs(collection(second.db, 'users', user.uid, 'progress'))).size, 2);
    await assert.rejects(saveResult(second.db, user.uid, { ...p1Question, marks: 10 }, 8), { code: 'permission-denied' });
    await sendPasswordResetEmail(second.auth, email);
    const codes = await (await fetch(`${authUrl}/emulator/v1/projects/${projectId}/oobCodes`)).json();
    const code = codes.oobCodes.find(code => code.email === email && code.requestType === 'PASSWORD_RESET');
    assert.ok(code);
    assert.equal(await verifyPasswordResetCode(second.auth, code.oobCode), email);
    await assert.rejects(verifyPasswordResetCode(second.auth, 'invalid-code'), { code: 'auth/invalid-action-code' });
    await confirmPasswordReset(second.auth, code.oobCode, 'Updated-test-password-927');
    await assert.rejects(confirmPasswordReset(second.auth, code.oobCode, 'Another-password-928'), { code: 'auth/invalid-action-code' });
    await signOut(second.auth);
    await assert.rejects(signInWithEmailAndPassword(second.auth, email, password));
    await signInWithEmailAndPassword(second.auth, email, 'Updated-test-password-927');
    assert.equal((await getDoc(doc(second.db, 'users', user.uid, 'progress', question.id))).data().marksAwarded, 6);
    assert.equal((await getDoc(doc(second.db, 'users', user.uid, 'progress', p1Question.id))).data().marksAwarded, 2);
    // The emulator accepts unsigned Google credentials; no real OAuth accounts are used.
    const google = client('google-client');
    const token = JSON.stringify({ sub: 'google-test-student', email: 'google-student@example.test', email_verified: true });
    const credential = GoogleAuthProvider.credential(token);
    const googleUser = (await signInWithCredential(google.auth, credential)).user;
    assert.equal(googleUser.providerData[0].providerId, 'google.com');
    assert.equal(googleUser.providerData.some(provider => provider.providerId === 'password'), false);
    await updateProfile(googleUser, { displayName: 'Google Student' });
    await reload(googleUser);
    assert.equal(googleUser.displayName, 'Google Student');
    await reload(second.auth.currentUser);
    assert.equal(second.auth.currentUser.displayName, 'Pixel Student');
    assert.equal((await getDocs(collection(google.db, 'users', googleUser.uid, 'progress'))).size, 0);
    await assert.rejects(getDoc(doc(google.db, 'users', user.uid, 'progress', question.id)), { code: 'permission-denied' });
    await assert.rejects(getDoc(doc(google.db, 'users', user.uid, 'progress', p1Question.id)), { code: 'permission-denied' });
    await assert.rejects(saveResult(google.db, user.uid, p1Question, 3), { code: 'permission-denied' });
    await saveResult(google.db, googleUser.uid, question, 3);
    await signOut(google.auth);
    await signInWithCredential(google.auth, credential);
    assert.equal((await getDoc(doc(google.db, 'users', googleUser.uid, 'progress', question.id))).data().marksAwarded, 3);
  } finally {
    for (const { app, db } of clients) { await terminate(db); await deleteApp(app); }
    await environment.cleanup();
  }
});
