export const qualificationIds = ['4ma1', 'wma11'];
export const qualificationPreferenceKey = 'pixel-progress-qualification';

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

export function homepageDestination(preferred, changeRequested = false) {
  return !changeRequested && isQualificationId(preferred) ? qualificationBase(preferred) : null;
}

export function qualificationBase(id) {
  return id === 'wma11' ? '/ial' : '/igcse';
}

export function qualificationDestination(id, page = 'home') {
  const base = qualificationBase(id);
  if (page === 'topics') return `${base}/topics`;
  if (page === 'progress') return `${base}/progress`;
  if (page === 'papers') return '/ial/papers';
  return base;
}

export function legacyTopicDestination(search, preferred) {
  const params = new URLSearchParams(search);
  const explicit = params.get('qualification');
  const question = params.get('question') ?? '';
  const questionQualification = question.startsWith('wma11-') ? 'wma11' : question ? '4ma1' : null;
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
    '/', '/account', '/igcse', '/ial', '/igcse/topics', '/ial/topics',
    '/igcse/progress', '/ial/progress', '/ial/papers', '/topics', '/profile', '/papers',
  ]);
  return allowed.has(destination.pathname) ? `${destination.pathname}${destination.search}${destination.hash}` : null;
}
