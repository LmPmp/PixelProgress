import { applicationDefault, cert, getApps, initializeApp } from 'firebase-admin/app';
import { getAuth } from 'firebase-admin/auth';
import { getFirestore } from 'firebase-admin/firestore';
import { paperCatalog } from './catalog.mjs';
import { defaultIalUnit } from '../qualification-routing.mjs';
import { PaperError, validateOptions, validateSelection, selectQuestions, makeSpecification, validateScore } from './selection.mjs';

function admin() {
  const projectId=process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID;
  if(!projectId) throw new PaperError('Account storage is not configured. Anonymous papers are still available.',503);
  if(process.env.FIRESTORE_EMULATOR_HOST || process.env.FIREBASE_AUTH_EMULATOR_HOST){
    if(process.env.NODE_ENV==='production' || !projectId.startsWith('demo-') ||
       ![process.env.FIRESTORE_EMULATOR_HOST,process.env.FIREBASE_AUTH_EMULATOR_HOST].every(x=>/^(127\.0\.0\.1|localhost):\d+$/.test(x??''))) throw new PaperError('Invalid emulator configuration.',503);
  }
  return getApps().find(app=>app.name==='paper-server') ?? initializeApp({ projectId,
    ...(process.env.FIREBASE_AUTH_EMULATOR_HOST?{}:{ credential:process.env.FIREBASE_SERVICE_ACCOUNT_JSON?cert(JSON.parse(process.env.FIREBASE_SERVICE_ACCOUNT_JSON)):applicationDefault() }) },'paper-server');
}
export async function authenticate(request,required=false){
  const authorization=request.headers.get('authorization');
  if(!authorization){if(required) throw new PaperError('Log in to access your saved papers.',401);return null;}
  if(!/^Bearer \S+$/.test(authorization)) throw new PaperError('Please log in again.',401);
  try { return (await getAuth(admin()).verifyIdToken(authorization.slice(7),true)).uid; }
  catch(error){ if(error instanceof PaperError) throw error; throw new PaperError('Your session could not be verified. Please log in again. If this continues, account storage may need configuration.',401); }
}
export async function requestJson(request){
  const text=await request.text();
  if(text.length>4096) throw new PaperError('Request is too large.',413);
  try{return JSON.parse(text);}catch{throw new PaperError('Invalid request.',400);}
}
export function paperResponse(value,status=200){return Response.json(value,{status,headers:{'Cache-Control':'private, no-store'}});}
export function paperFailure(error){
  if(error instanceof PaperError) return paperResponse({error:error.message},error.status);
  console.error('Paper request failed:',error instanceof Error?error.message:'unknown error');
  return paperResponse({error:'The paper service is unavailable. Please retry; your existing papers have not changed.'},503);
}
const validId=id=>/^[0-9a-f-]{36}$/.test(id);
function paperRef(db,uid,id){if(!validId(id)) throw new PaperError('Invalid paper ID.',400);return db.collection('users').doc(uid).collection('papers').doc(id);}
function replayPaper(spec, module) {
  if ((spec.module ?? defaultIalUnit) !== module) {
    throw new PaperError('This paper ID is already used for another unit. Create a new paper.', 409);
  }
  return spec;
}
export async function createPaper(options,uid,db=uid?getFirestore(admin()):null){
  validateOptions(options);
  if(!uid && options.history!=='unseen') throw new PaperError('Log in to use your question history.',401);
  const ref=uid?paperRef(db,uid,options.id):null;
  if(ref){const existing=await ref.get();if(existing.exists) return replayPaper(existing.data(),options.module);}
  const config=paperCatalog(options.module);
  validateSelection(options,config);
  const results=uid?Object.fromEntries((await db.collection('users').doc(uid).collection('progress').get()).docs.map(d=>[d.id,d.data()])):{};
  const seed=options.id; // UUID v4 supplies 122 random bits; retrying the same ID never creates another record.
  const selected=selectQuestions(config.questions,results,options,config,seed);
  const spec=makeSpecification(options,selected,uid,seed,new Date().toISOString());
  if(ref){
    try{await ref.create(spec);}catch(error){if(error.code===6)return replayPaper((await ref.get()).data(),options.module);throw error;}
  }
  return spec;
}
export async function listPapers(uid,cursor,db=getFirestore(admin())){
  let query=db.collection('users').doc(uid).collection('papers').orderBy('generatedAt','desc').orderBy('__name__','desc').limit(21);
  if(cursor){
    if(!validId(cursor))throw new PaperError('Invalid page cursor.',400);
    const doc=await paperRef(db,uid,cursor).get();
    if(!doc.exists)throw new PaperError('The previous page is no longer available.',400);
    query=query.startAfter(doc);
  }
  const docs=(await query.get()).docs;
  return {papers:docs.slice(0,20).map(d=>d.data()),nextCursor:docs.length>20?docs[19].id:null};
}
export async function updateScore(uid,id,score,db=getFirestore(admin())){
  const ref=paperRef(db,uid,id);
  return db.runTransaction(async transaction=>{
    const doc=await transaction.get(ref);
    if(!doc.exists)throw new PaperError('Paper not found.',404);
    const spec=doc.data();
    validateScore(score,spec.totalMarks);
    transaction.update(ref,{score});
    return {...spec,score};
  });
}
