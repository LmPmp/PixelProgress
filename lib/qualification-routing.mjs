export const qualificationIds = ['4ma1', 'wma11', 'wst01'];
export const qualificationPreferenceKey = 'pixel-progress-qualification';
export const qualificationSelectionKey = 'pixel-progress-selection';
export const defaultIalUnit = 'wma11';
export const ialUnitIds = /** @type {const} */ (['wma11', 'wst01']);
export const ialUnits = {
  wma11: { name: 'Pure Mathematics 1', shortName: 'P1', code: 'WMA11' },
  wst01: { name: 'Statistics 1', shortName: 'S1', code: 'WST01' },
};

export function isQualificationId(value) {
  return qualificationIds.includes(value);
}

export function readStoredQualification(storage) {
  try {
    const value = storage.getItem(qualificationPreferenceKey);
    return isQualificationId(value) ? value : null;
  } catch { return null; }
}

export function writeStoredQualification(storage, value) {
  if (!isQualificationId(value)) return;
  try { storage.setItem(qualificationPreferenceKey, value); } catch { /* Storage may be unavailable. */ }
}

export function qualificationBase(id) {
  return id === 'wma11' || id === 'wst01' ? '/ial' : '/igcse';
}

export function qualificationDestination(id, page = 'home') {
  if (id === 'ial') return '/ial';
  if (id === 'wma11' && page === 'home') return '/ial/p1';
  if (id === 'wst01' && page === 'home') return '/ial/s1';
  const base = qualificationBase(id);
  if (id === 'wst01') return ['topics', 'progress', 'papers'].includes(page) ? `/ial/s1/${page}` : '/ial/s1';
  if (page === 'topics') return `${base}/topics`;
  if (page === 'progress') return `${base}/progress`;
  if (page === 'papers') return '/ial/papers';
  return base;
}

/**
 * @param {unknown} value
 * @returns {import('./qualification-types').CourseSelection | null}
 */
export function parseCourseSelection(value) {
  if (!value || typeof value !== 'object' || !('qualification' in value) || !('unit' in value)) return null;
  const { qualification, unit } = value;
  if (qualification === '4ma1' && unit === null) return { qualification, unit };
  if (qualification === 'ial' && (unit === null || unit === 'wma11' || unit === 'wst01')) return { qualification, unit };
  return null;
}

/**
 * @param {unknown} value
 * @returns {import('./qualification-types').CourseSelection | null}
 */
export function selectionFromLegacy(value) {
  if (value === '4ma1') return { qualification: '4ma1', unit: null };
  if (value === 'wma11' || value === 'wst01') return { qualification: 'ial', unit: value };
  return null;
}

export function homepageDestination(selection, changeRequested = false) {
  if (changeRequested || !selection) return null;
  if (typeof selection === 'string') return isQualificationId(selection) ? qualificationBase(selection) : null;
  return selection.qualification === '4ma1' ? '/igcse' : selection.unit ? qualificationDestination(selection.unit) : '/ial';
}

export function legacyTopicDestination(search, preferred) {
  const params = new URLSearchParams(search);
  const explicit = params.get('qualification');
  const question = params.get('question') ?? '';
  const questionQualification = question.startsWith('wma11-') ? 'wma11' : question.startsWith('wst01-') ? 'wst01' : question ? '4ma1' : null;
  const qualification = isQualificationId(explicit) ? explicit
    : questionQualification ?? (isQualificationId(preferred) ? preferred : '4ma1');
  params.delete('qualification');
  const query = params.toString();
  return `${qualificationDestination(qualification, 'topics')}${query ? `?${query}` : ''}`;
}

export function legacyProgressDestination(search, preferred, hash = '') {
  const params = new URLSearchParams(search);
  const explicit = params.get('qualification');
  const qualification = isQualificationId(explicit) ? explicit : isQualificationId(preferred) ? preferred : '4ma1';
  params.delete('qualification');
  const query = params.toString();
  return `${qualificationDestination(qualification, 'progress')}${query ? `?${query}` : ''}${hash}`;
}

export function safeLoginDestination(value) {
  if (!value || value.startsWith('//') || value.includes('\\')) return null;
  let destination;
  try { destination = new URL(value, 'https://pixelprogress.org'); } catch { return null; }
  if (destination.origin !== 'https://pixelprogress.org') return null;
  const allowed = new Set([
    '/', '/account', '/igcse', '/ial', '/ial/p1', '/igcse/topics', '/ial/topics',
    '/igcse/progress', '/ial/progress', '/ial/s1', '/ial/s1/topics', '/ial/s1/progress', '/ial/s1/papers', '/ial/papers', '/topics', '/profile', '/papers',
  ]);
  return allowed.has(destination.pathname) ? `${destination.pathname}${destination.search}${destination.hash}` : null;
}
