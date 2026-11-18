'use client';

import Link from 'next/link';
import { useAccount, useProgress } from '@/components/AccountProvider';
import type { QualificationId } from '@/components/AccountProvider';
import { progressSummary } from '@/lib/progress.mjs';
import { qualificationDestination } from '@/lib/qualification-routing.mjs';
import type { ProgressQuestion } from '@/components/ProgressDashboard';

export default function QualificationHome({ qualification, questions }: { qualification: QualificationId; questions: ProgressQuestion[] }) {
  const { user, loading } = useAccount();
  const progress = useProgress();
  const summary = progressSummary(questions, progress.results);
  const isIal = qualification === 'wma11' || qualification === 'wst01';
  const unitName = qualification === 'wst01' ? 'Statistics 1' : qualification === 'wma11' ? 'Pure Mathematics 1' : 'Mathematics A · 4MA1';
  const activities = [
    { href: qualificationDestination(qualification, 'topics'), icon: '▦', title: 'Revise individual topics', description: 'Choose a topic and practise exam questions.', kind: 'topics' },
    ...(qualification === 'wma11' ? [{ href: qualificationDestination(qualification, 'papers'), icon: '▤', title: 'Create a past paper', description: 'Build a Pure Mathematics 1 paper and mark scheme.', kind: 'papers' }] : []),
    { href: qualificationDestination(qualification, 'progress'), icon: '▧', title: 'My Progress', description: 'Explore your question-by-question pixel grid.', kind: 'progress' },
  ];

  return <div className={`qualification-home ${isIal ? 'ial-home' : 'igcse-home'}`}>
    <section className="qualification-home-intro"><p className="pixel-label">{isIal ? 'EDEXCEL INTERNATIONAL A LEVEL' : 'EDEXCEL INTERNATIONAL GCSE'}</p><h1>{isIal ? 'IAL Maths' : 'IGCSE Maths'}</h1><p>{unitName}</p></section>
    <div className="qualification-home-cards" aria-label="Your dashboard">
      {activities.map(activity => <Link key={activity.kind} className={`qualification-home-card home-card-${activity.kind}`} href={activity.href}>
        <span className="qualification-home-icon" aria-hidden="true">{activity.icon}</span>
        <span className="qualification-home-card-copy"><strong>{activity.title}</strong><span>{activity.description}</span>
          {activity.kind === 'progress' && user && !loading && !progress.loading && !progress.error && <small>{summary.attempted} / {summary.available} attempted · {summary.available ? Math.round(summary.attempted / summary.available * 100) : 0}% coverage</small>}
          {activity.kind === 'progress' && user && progress.loading && <small>Loading saved progress…</small>}
        </span><span className="qualification-home-arrow" aria-hidden="true">→</span>
      </Link>)}
    </div>
    <Link className="qualification-change-link" href={isIal ? '/ial' : '/?change=1'}>← {isIal ? 'Change unit' : 'Change qualification'}</Link>
  </div>;
}
