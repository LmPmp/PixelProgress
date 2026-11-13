import { validMarks } from '../progress.mjs';

export const DIFFICULTIES = ['easy', 'normal', 'hard'];
export const FORMATS = ['questions', 'working'];
export const HISTORIES = ['unseen', 'attempted'];
export class PaperError extends Error {
  constructor(message, status = 422) { super(message); this.status = status; }
}
export function validateOptions(options) {
  if (!options || options.module !== 'wma11' || !DIFFICULTIES.includes(options.difficulty) ||
      !FORMATS.includes(options.format) || !HISTORIES.includes(options.history) ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(options.id ?? '')) {
    throw new PaperError('Choose a valid module, difficulty, history and paper format.', 400);
  }
}
export function historyEligibility(questions, results, config) {
  const attempted = questions.filter(q => {
    const r = results[q.id];
    return r && r.maximumMarks === q.marks && validMarks(r.marksAwarded, q.marks);
  });
  const topics = new Set(attempted.map(q => q.topic)).size;
  const areas = new Set(attempted.map(q => config.areaByTopic[q.topic])).size;
  const threshold = config.historyThreshold;
  return { attempts: attempted.length, topics, areas, threshold,
    unlocked: attempted.length >= threshold.attempts && topics >= threshold.topics && areas >= threshold.areas };
}
function seeded(seed) {
  let n = 2166136261;
  for (const char of seed) n = Math.imul(n ^ char.charCodeAt(0), 16777619);
  return () => { n += 0x6D2B79F5; let t = Math.imul(n ^ n >>> 15, 1 | n); t ^= t + Math.imul(t ^ t >>> 7, 61 | t); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
export function difficultyTarget(difficulty, config) {
  return difficulty === 'easy' ? { easy: .55, normal: .35, hard: .10 } :
    difficulty === 'hard' ? { easy: .10, normal: .35, hard: .55 } : config.normalDistribution;
}
function acceptable(s, difficulty, config) {
  if (s.picks.length < config.minQuestions || s.picks.length > config.maxQuestions) return false;
  if (Object.keys(config.areaWeights).some(area => !s.areas[area])) return false;
  if (Object.keys(s.topics).length < 6) return false;
  const n = s.picks.length;
  if (difficulty === 'easy') return s.tiers.easy / n >= .4 && s.tiers.hard / n <= .3;
  if (difficulty === 'hard') return s.tiers.hard / n >= .4 && s.tiers.easy / n <= .3 && s.longHard;
  return s.tiers.easy > 0 && s.tiers.normal > 0 && s.tiers.hard > 0;
}

/** Bounded knapsack beam: retain alternatives for each (marks, question count).
 * Total error sorts first among candidates satisfying topic/difficulty constraints.
 * Bounds are never relaxed, even when the eligible history pool is too small. */
export function selectQuestions(questions, results, options, config, seed) {
  const eligibility = historyEligibility(config.historyQuestions ?? questions, results, config);
  if (options.history === 'attempted' && !eligibility.unlocked) {
    throw new PaperError(`Previously attempted papers unlock after ${config.historyThreshold.attempts} P1 attempts across ${config.historyThreshold.topics} topics and ${config.historyThreshold.areas} areas. You have ${eligibility.attempts} attempts, ${eligibility.topics} topics and ${eligibility.areas} areas.`);
  }
  const pool = questions.filter(q => {
    if (!q.questionAssets?.length || !q.schemeAssets?.length || !DIFFICULTIES.includes(q.complexity?.tier)) return false;
    const r = results[q.id];
    // Any recorded attempt is seen, even if historical metadata no longer matches.
    return options.history === 'unseen' ? !r : r && r.maximumMarks === q.marks && validMarks(r.marksAwarded, q.marks) && r.marksAwarded < q.marks;
  });
  if (pool.length < config.minQuestions || pool.reduce((n, q) => n + q.marks, 0) < config.targetMarks - config.markTolerance) {
    throw new PaperError(`Only ${pool.length} eligible ${options.history === 'unseen' ? 'unseen' : 'previously attempted, not mastered'} questions are available. There are not enough for a complete paper. Try another history mode or attempt more P1 topics.`);
  }
  const random = seeded(seed);
  const ordered = pool.map(q => ({ q, order: random() })).sort((a,b) => a.order-b.order).map(x=>x.q);
  const target = difficultyTarget(options.difficulty, config);
  const rank = s => {
    const n = s.picks.length;
    const areaPenalty = Object.entries(config.areaWeights).reduce((v,[area,w])=>v+Math.abs((s.areas[area]??0)/s.total-w),0);
    const difficultyPenalty = DIFFICULTIES.reduce((v,k)=>v+Math.abs(s.tiers[k]/n-(target[k]??0)),0);
    return areaPenalty * 14 + difficultyPenalty * 18 + Math.max(0,n-Object.keys(s.topics).length)*.6 +
      Math.max(0,n-Object.keys(s.sources).length)*.15 + s.noise*.05/n;
  };
  const limit = config.targetMarks + config.markTolerance;
  const buckets = Array.from({ length: limit+1 }, () => Array.from({ length: config.maxQuestions+1 }, () => []));
  buckets[0][0] = [{ picks: [], total:0, areas:{}, topics:{}, sources:{}, tiers:{easy:0,normal:0,hard:0}, noise:0, longHard:false }];
  const beam = 12;
  for (const q of ordered) {
    const area = config.areaByTopic[q.topic];
    if (!area || !Number.isInteger(q.marks) || q.marks <= 0) continue;
    const noise = random();
    for (let total=limit-q.marks; total>=0; total--) {
      for (let count=config.maxQuestions-1; count>=0; count--) {
        if (!buckets[total][count].length) continue;
        const next = buckets[total+q.marks][count+1];
        for (const s of buckets[total][count]) {
          if ((s.topics[q.topic]??0)>=2 || (s.sources[q.sourcePaper]??0)>=3 || s.picks.some(p=>p.id===q.id)) continue;
          const candidate = { picks:[...s.picks,q], total:total+q.marks,
            areas:{...s.areas,[area]:(s.areas[area]??0)+q.marks}, topics:{...s.topics,[q.topic]:(s.topics[q.topic]??0)+1},
            sources:{...s.sources,[q.sourcePaper]:(s.sources[q.sourcePaper]??0)+1},
            tiers:{...s.tiers,[q.complexity.tier]:s.tiers[q.complexity.tier]+1}, noise:s.noise+noise,
            longHard:s.longHard || (q.complexity.tier==='hard' && q.marks>=10) };
          candidate.rank=rank(candidate); next.push(candidate);
        }
        if (next.length>beam) { next.sort((a,b)=>a.rank-b.rank); next.length=beam; }
      }
    }
  }
  const candidates = buckets.flat(2).filter(s => s.total >= config.targetMarks-config.markTolerance && acceptable(s,options.difficulty,config));
  candidates.sort((a,b)=>Math.abs(a.total-config.targetMarks)-Math.abs(b.total-config.targetMarks) ||
    (a.rank + Math.abs(a.picks.length-10)*.4)-(b.rank + Math.abs(b.picks.length-10)*.4));
  if (!candidates.length) throw new PaperError('The eligible questions cannot form a balanced paper within 3 marks of 75 for this difficulty. Try a different difficulty or build more history across P1 topics. No questions from another history mode have been added.');
  return candidates[0].picks.sort((a,b)=>DIFFICULTIES.indexOf(a.complexity.tier)-DIFFICULTIES.indexOf(b.complexity.tier) || a.marks-b.marks);
}

export function makeSpecification(options, questions, userId, seed, generatedAt) {
  const selected = questions.map((q,i)=>({ id:q.id, number:i+1, originalNumber:q.originalNumber, marks:q.marks,
    topic:q.topic, difficulty:q.complexity.tier, sourcePaper:q.sourcePaper,
    questionAssets:q.questionAssets, schemeAssets:q.schemeAssets }));
  return { schemaVersion:1, rendererVersion:1, catalogVersion:1, id:options.id, userId,
    qualification:'Edexcel International A Level Mathematics', module:'wma11', moduleName:'Pure Mathematics 1 (WMA11)',
    difficulty:options.difficulty, history:options.history, format:options.format, generatedAt, seed,
    questionIds:selected.map(q=>q.id), questions:selected, totalMarks:selected.reduce((sum,q)=>sum+q.marks,0), score:null };
}
export function validateScore(score, total) {
  if (!validMarks(score,total)) throw new PaperError(`Enter a whole number from 0 to ${total}.`,400);
  return score;
}
