import test from 'node:test';
import assert from 'node:assert/strict';
import {
  homepageDestination,
  legacyProgressDestination,
  legacyTopicDestination,
  qualificationDestination,
  readStoredQualification,
  writeStoredQualification,
  safeLoginDestination,
} from '../lib/qualification-routing.mjs';

function storage(initial = null) {
  const values = new Map(initial ? [['pixel-progress-qualification', initial]] : []);
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
}

test('new visitors stay on the qualification chooser until they make an explicit choice', () => {
  assert.equal(readStoredQualification(storage()), null);
  assert.equal(homepageDestination(null), null);
  assert.equal(legacyTopicDestination('', null), '/igcse/topics');
});

test('returning visitors follow their stored IGCSE or IAL preference', () => {
  assert.equal(homepageDestination(readStoredQualification(storage('4ma1'))), '/igcse');
  assert.equal(homepageDestination(readStoredQualification(storage('wma11'))), '/ial');
});

test('signed-in IGCSE and IAL profile preferences resolve to their own dashboards', () => {
  const profileDocument = value => ({ preferredQualification: value });
  assert.equal(homepageDestination(profileDocument('4ma1').preferredQualification), '/igcse');
  assert.equal(homepageDestination(profileDocument('wma11').preferredQualification), '/ial');
});

test('a deliberate qualification change always displays the chooser', () => {
  const preferences = storage('wma11');
  assert.equal(homepageDestination(readStoredQualification(preferences), true), null);
  writeStoredQualification(preferences, '4ma1');
  assert.equal(homepageDestination(readStoredQualification(preferences)), '/igcse');
});

test('qualification-specific direct routes remain independent of the saved preference', () => {
  assert.equal(qualificationDestination('4ma1', 'topics'), '/igcse/topics');
  assert.equal(qualificationDestination('4ma1', 'progress'), '/igcse/progress');
  assert.equal(qualificationDestination('wma11', 'topics'), '/ial/topics');
  assert.equal(qualificationDestination('wma11', 'progress'), '/ial/progress');
});

test('legacy topic and progress bookmarks retain question, query, and hash details', () => {
  assert.equal(legacyTopicDestination('?qualification=wma11&question=wma11-2025-q01&view=mark', '4ma1'), '/ial/topics?question=wma11-2025-q01&view=mark');
  assert.equal(legacyTopicDestination('?question=wma11-2025-q01', null), '/ial/topics?question=wma11-2025-q01');
  assert.equal(legacyProgressDestination('?qualification=wma11&tab=papers', '4ma1', '#my-past-papers'), '/ial/progress?tab=papers#my-past-papers');
});

test('login continuation accepts only same-site application pages', () => {
  assert.equal(safeLoginDestination('/ial/papers'), '/ial/papers');
  assert.equal(safeLoginDestination('/ial/topics?question=wma11-2025-q01'), '/ial/topics?question=wma11-2025-q01');
  assert.equal(safeLoginDestination('//attacker.example/path'), null);
  assert.equal(safeLoginDestination('/admin'), null);
});
