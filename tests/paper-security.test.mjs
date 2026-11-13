import { firestoreEndpoint, authUrl } from './firebase-emulator-config.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { initializeTestEnvironment, assertFails, assertSucceeds } from '@firebase/rules-unit-testing';
import { initializeApp as adminApp, deleteApp as deleteAdmin } from 'firebase-admin/app';
import { getFirestore as adminDb } from 'firebase-admin/firestore';
import { initializeApp, deleteApp } from 'firebase/app';
import { getAuth, connectAuthEmulator, createUserWithEmailAndPassword } from 'firebase/auth';
import { doc, getDoc, setDoc, updateDoc, getDocs, collection } from 'firebase/firestore';
import { createPaper, updateScore, authenticate, listPapers } from '../lib/papers/server.mjs';

test('verified Firebase identities own immutable papers, editable scores and paginated history',async()=>{
  const projectId='demo-pixel-progress';
  process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID=projectId;
  const environment=await initializeTestEnvironment({projectId,firestore:{...firestoreEndpoint,rules:await readFile('firestore.rules','utf8')}});
  const admin=adminApp({projectId},'paper-tests');const db=adminDb(admin);
  const app=initializeApp({projectId,apiKey:'demo-api-key'},'paper-auth');
  const auth=getAuth(app);connectAuthEmulator(auth,authUrl,{disableWarnings:true});
  try{
    const {user}=await createUserWithEmailAndPassword(auth,`paper-${Date.now()}@example.test`,'Local-test-password-123');
    const token=await user.getIdToken();
    const request=new Request('http://localhost/api/papers',{headers:{Authorization:`Bearer ${token}`}});
    assert.equal(await authenticate(request,true),user.uid);
    await assert.rejects(authenticate(new Request('http://localhost/api/papers',{headers:{Authorization:'Bearer invalid'}}),true),/session/);
    const options={id:'b0000000-0000-4000-8000-000000000001',module:'wma11',difficulty:'normal',history:'unseen',format:'questions'};
    const paper=await createPaper({...options,userId:'victim'},user.uid,db);
    assert.equal(paper.userId,user.uid);
    const owner=environment.authenticatedContext(user.uid).firestore();
    const path=['users',user.uid,'papers',paper.id];
    await assertSucceeds(getDoc(doc(owner,...path)));
    for(const caller of [owner,environment.authenticatedContext('other').firestore(),environment.unauthenticatedContext().firestore()]){
      await assertFails(setDoc(doc(caller,...path),{...paper,totalMarks:999}));
      await assertFails(updateDoc(doc(caller,...path),{score:40}));
    }
    for(const caller of [environment.authenticatedContext('other').firestore(),environment.unauthenticatedContext().firestore()]){
      await assertFails(getDoc(doc(caller,...path)));
      await assertFails(getDocs(collection(caller,'users',user.uid,'papers')));
    }
    const marked=await updateScore(user.uid,paper.id,58,db);assert.equal(marked.score,58);
    const edited=await updateScore(user.uid,paper.id,0,db);assert.deepEqual({...edited,score:null},paper);
    for(const score of [-1,76,'50',1.5])await assert.rejects(updateScore(user.uid,paper.id,score,db));
    await assert.rejects(updateScore('other',paper.id,2,db),/not found/);
    assert.deepEqual(await createPaper(options,user.uid,db),edited);
    assert.equal((await listPapers(user.uid,null,db)).papers.length,1);
    // Same timestamp exercises the stable document-ID cursor tie breaker.
    const batch=db.batch();for(let i=2;i<=23;i++){const id=`b0000000-0000-4000-8000-${String(i).padStart(12,'0')}`;batch.set(db.doc(`users/${user.uid}/papers/${id}`),{...paper,id});}await batch.commit();
    const first=await listPapers(user.uid,null,db),second=await listPapers(user.uid,first.nextCursor,db);
    assert.equal(first.papers.length,20);assert.equal(second.papers.length,3);
    assert.equal(new Set([...first.papers,...second.papers].map(p=>p.id)).size,23);
    assert.equal(second.nextCursor,null);
  }finally{await deleteApp(app);await db.terminate();await deleteAdmin(admin);await environment.cleanup();}
});
