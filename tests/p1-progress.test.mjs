import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { areaQuestions, progressSummary, questionHref } from '../lib/progress.mjs';
const read = file => JSON.parse(readFileSync(new URL(file, import.meta.url), 'utf8'));
const classifications = read('../data/classifications/wma11.json');
const p1 = Object.entries(classifications).map(([id, values]) => ({ id, ...values }));
const igcse = read('../data/website/question-index.json').questions;
const areas = read('../data/taxonomy/wma11.json').areas;

test('production catalogue sync includes the correct maximum for every published GCSE and P1 question', () => {
  const catalog = JSON.parse(execFileSync(process.execPath, ['scripts/sync-progress-catalog.mjs', 'catalog-validation', '--dry-run'], {
    cwd: new URL('..', import.meta.url),
    env: { ...process.env, FIRESTORE_EMULATOR_HOST: '' },
    encoding: 'utf8',
  }));
  const published = [...igcse, ...read('../data/website/p1-question-index.json').questions];
  assert.equal(Object.keys(catalog).length, published.length);
  for (const question of published) assert.equal(catalog[question.id], question.marks, question.id);
});

test('P1 and IGCSE pixels and results are independent for the same student', () => {
  const results = { [p1[0].id]: { marksAwarded: 5, maximumMarks: 5 }, [igcse[0].id]: { marksAwarded: 1, maximumMarks: 4 } };
  assert.equal(p1.length, 201);
  assert.equal(igcse.length, 726);
  assert.equal(new Set([...p1, ...igcse].map(q => q.id)).size, 927);
  assert.deepEqual(progressSummary(p1, results), { available: 201, attempted: 1, fullMarks: 1 });
  assert.deepEqual(progressSummary(igcse, results), { available: 726, attempted: 1, fullMarks: 0 });
  const pixels = areas.flatMap(area => areaQuestions([...igcse, ...p1], area));
  assert.equal(pixels.length, 201);
  assert.equal(new Set(pixels.map(q => q.id)).size, 201);
  assert.ok(pixels.every(q => q.id.startsWith('wma11-')));
  assert.equal(questionHref(p1[0].id), `/ial/topics?question=${p1[0].id}`);
});

test('P1 question width stays readable regardless of image height', async () => {
  const { fittedSvgWidth } = await import('../lib/svg-viewer.mjs')
  const short = { width: 470, height: 200 }
  const tall = { width: 470, height: 1800 }
  assert.equal(fittedSvgWidth(tall, 700, 800, 1, true), 700)
  assert.equal(fittedSvgWidth(short, 700, 800, 1, true), 700)
  assert.equal(fittedSvgWidth(tall, 320, 800, 1, true), 320)
  assert.equal(fittedSvgWidth(tall, 700, 800, 1.25, true), 875)
})
