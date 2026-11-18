'use client';
import Link from 'next/link';
import { useAccount } from '@/components/AccountProvider';
import { qualificationDestination } from '@/lib/qualification-routing.mjs';

const ialUnits = [
  { id: 'wma11' as const, title: 'Pure Mathematics 1 (P1)', detail: 'WMA11' },
  { id: 'wst01' as const, title: 'Statistics 1 (S1)', detail: 'WST01' },
];

export default function IALUnitChooser() {
  const { setPreferredQualification } = useAccount();
  return <div className="qualification-chooser">
    <section className="qualification-chooser-intro"><p className="pixel-label">EDEXCEL INTERNATIONAL A LEVEL</p><h1>Choose your unit</h1><p>Choose the unit you are studying to open its revision dashboard.</p></section>
    <div className="qualification-choices">{ialUnits.map(unit => <Link key={unit.id} className="qualification-choice-card ial-choice" href={qualificationDestination(unit.id)} onClick={() => { void setPreferredQualification(unit.id); }}>
      <span className="qualification-choice-icon" aria-hidden="true">▤</span><span className="qualification-choice-copy"><strong>{unit.title}</strong><span>Edexcel International A Level Mathematics · {unit.detail}</span></span><span className="qualification-choice-arrow" aria-hidden="true">→</span>
    </Link>)}</div>
    <Link className="qualification-change-link" href="/?change=1">← Change qualification</Link>
  </div>;
}
