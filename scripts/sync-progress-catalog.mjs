import { readFile } from 'node:fs/promises';
import { initializeApp, applicationDefault } from 'firebase-admin/app';
import { getFirestore } from 'firebase-admin/firestore';

const projectId = process.argv[2];
if (!projectId || projectId.startsWith('-')) throw new Error('Usage: node scripts/sync-progress-catalog.mjs PROJECT_ID');
const emulator = process.env.FIRESTORE_EMULATOR_HOST;
if (emulator && (!projectId.startsWith('demo-') || !/^(127\.0\.0\.1|localhost):\d+$/.test(emulator))) {
  throw new Error('Emulator catalogue writes require a demo- project and a localhost emulator.');
}
if (!emulator && projectId.startsWith('demo-')) throw new Error('A demo project requires FIRESTORE_EMULATOR_HOST.');
// Include every published qualification, matching lib/qualifications.ts.
const indexes = await Promise.all(['question-index.json', 'p1-question-index.json', 's1-question-index.json'].map(async file =>
  JSON.parse(await readFile(new URL(`../data/website/${file}`, import.meta.url), 'utf8')),
));
const questions = indexes.flatMap(index => index.questions);
if (process.argv.includes('--include-local-p1')) {
  if (!emulator || !projectId.startsWith('demo-')) throw new Error('Local P1 catalogue may only be seeded into a demo emulator.');
  const local = JSON.parse(await readFile(new URL('../data/output/ial-p1/question-index.json', import.meta.url), 'utf8'));
  questions.push(...local.questions);
}
const unique = new Map();
for (const q of questions) {
  if (!/^[a-zA-Z0-9_-]+$/.test(q.id) || !Number.isInteger(q.marks) || q.marks <= 0) throw new Error(`Invalid catalogue entry: ${q.id}`);
  if (unique.has(q.id) && unique.get(q.id) !== q.marks) throw new Error(`Conflicting marks for ${q.id}`);
  unique.set(q.id, q.marks);
}
if (process.argv.includes('--dry-run')) {
  console.log(JSON.stringify(Object.fromEntries(unique)));
} else {
  initializeApp({ projectId, ...(emulator ? {} : { credential: applicationDefault() }) });
  const db = getFirestore();
  // Upsert without deleting old IDs: previously saved results survive bank revisions.
  const entries = [...unique];
  for (let offset = 0; offset < entries.length; offset += 400) {
    const batch = db.batch();
    for (const [id, maximumMarks] of entries.slice(offset, offset + 400)) batch.set(db.doc(`questionCatalog/${id}`), { maximumMarks });
    await batch.commit();
  }
  console.log(`Published ${unique.size} question maximums to ${projectId}${emulator ? ' (local emulator)' : ''}. No student records were created.`);
  await db.terminate();
}
