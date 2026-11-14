import { firestoreEndpoint } from './firebase-emulator-config.mjs';
import { before, after, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { initializeTestEnvironment, assertFails, assertSucceeds } from '@firebase/rules-unit-testing';
import { doc, getDoc, getDocs, collection, setDoc, updateDoc, deleteDoc, serverTimestamp, Timestamp } from 'firebase/firestore';
import { saveResult } from '../lib/firebase/save-result.mjs';
let env;
const question = { id: 'rules-test-question', marks: 4 };
before(async () => {
  env = await initializeTestEnvironment({ projectId: 'demo-pixel-progress', firestore: { ...firestoreEndpoint, rules: await readFile(new URL('../firestore.rules', import.meta.url), 'utf8') } });
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async ctx => { await setDoc(doc(ctx.firestore(), 'questionCatalog', question.id), { maximumMarks: 4 }); });
});
after(async () => { await env?.cleanup(); });
const db = uid => env.authenticatedContext(uid).firestore();
const ref = (database, uid='alice', id=question.id) => doc(database, 'users', uid, 'progress', id);
const preferencesRef = (database, uid='alice', id='settings') => doc(database, 'users', uid, 'preferences', id);
const data = (overrides={}) => ({ userId: 'alice', questionId: question.id, marksAwarded: 1, maximumMarks: 4, firstAttemptedAt: serverTimestamp(), updatedAt: serverTimestamp(), ...overrides });

test('owners can save only an IGCSE or IAL preferred qualification', async () => {
  const database = db('alice');
  await assertSucceeds(setDoc(preferencesRef(database), { preferredQualification: '4ma1' }));
  assert.equal((await getDoc(preferencesRef(database))).data().preferredQualification, '4ma1');
  await assertSucceeds(setDoc(preferencesRef(database), { preferredQualification: 'wma11' }));
  assert.equal((await getDoc(preferencesRef(database))).data().preferredQualification, 'wma11');
  for (const value of ['4ma2', 'IAL', null, 4]) {
    await assertFails(setDoc(preferencesRef(database), { preferredQualification: value }));
  }
  await assertFails(setDoc(preferencesRef(database), { preferredQualification: '4ma1', extra: true }));
  await assertFails(setDoc(preferencesRef(database, 'alice', 'other'), { preferredQualification: '4ma1' }));
  await assertFails(deleteDoc(preferencesRef(database)));
});

test('qualification preferences are private to the signed-in owner', async () => {
  const owner = db('alice');
  await assertSucceeds(setDoc(preferencesRef(owner), { preferredQualification: 'wma11' }));
  for (const database of [db('bob'), env.unauthenticatedContext().firestore()]) {
    await assertFails(getDoc(preferencesRef(database)));
    await assertFails(setDoc(preferencesRef(database), { preferredQualification: '4ma1' }));
  }
});

test('owner can create zero, read, and update one record while first-attempt time stays fixed', async () => {
  const database = db('alice');
  await assertSucceeds(saveResult(database, 'alice', question, 0));
  const first = (await getDoc(ref(database))).data();
  assert.equal(first.marksAwarded, 0);
  await assertSucceeds(saveResult(database, 'alice', question, 4));
  const updated = (await getDoc(ref(database))).data();
  assert.equal(updated.marksAwarded, 4);
  assert.equal(updated.firstAttemptedAt.toMillis(), first.firstAttemptedAt.toMillis());
  assert.ok(updated.updatedAt.toMillis() >= first.updatedAt.toMillis());
  assert.equal((await getDocs(collection(database, 'users', 'alice', 'progress'))).size, 1);
});

test('other accounts and unauthenticated callers cannot read, list, create, overwrite or delete progress', async () => {
  for (const database of [db('bob'), env.unauthenticatedContext().firestore()]) {
    await assertFails(getDoc(ref(database)));
    await assertFails(getDocs(collection(database, 'users', 'alice', 'progress')));
    await assertFails(setDoc(ref(database), data()));
    await assertFails(updateDoc(ref(database), { marksAwarded: 2 }));
    await assertFails(deleteDoc(ref(database)));
  }
  await assertFails(setDoc(ref(db('bob'), 'bob'), data()));
});

test('trusted rules reject spoofed maxima, invalid marks, extra percentages and timestamp changes', async () => {
  const database = db('alice');
  for (const marksAwarded of [-1, 5, 1.5, '2', null]) {
    await assertFails(updateDoc(ref(database), { marksAwarded, updatedAt: serverTimestamp() }));
  }
  for (const patch of [{ maximumMarks: 100 }, { questionId: 'other' }, { userId: 'bob' }, { percentage: 100 }, { firstAttemptedAt: Timestamp.fromMillis(0) }, { updatedAt: Timestamp.fromMillis(0) }]) {
    await assertFails(updateDoc(ref(database), { updatedAt: serverTimestamp(), ...patch }));
  }
  await assertFails(setDoc(ref(database, 'alice', 'unknown'), data({ questionId: 'unknown' })));
  await assertFails(setDoc(doc(database, 'questionCatalog', question.id), { maximumMarks: 100 }));
  await assertFails(getDoc(doc(database, 'questionCatalog', question.id)));
});

test('create requires all fields and server timestamps; exact 25% is allowed', async () => {
  const database = db('carol');
  await assertFails(setDoc(ref(database, 'carol'), data({ userId: 'carol', firstAttemptedAt: Timestamp.fromMillis(0) })));
  const missing = data({ userId: 'carol' }); delete missing.marksAwarded;
  await assertFails(setDoc(ref(database, 'carol'), missing));
  await assertSucceeds(saveResult(database, 'carol', question, 1));
  assert.equal((await getDoc(ref(database, 'carol'))).data().marksAwarded, 1);
});
