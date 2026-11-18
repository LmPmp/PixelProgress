'use client';
import Link from 'next/link';
import { useAccount } from '@/components/AccountProvider';
import { ialUnitIds, ialUnits, qualificationDestination } from '@/lib/qualification-routing.mjs';

export default function IALUnitChooser() {
  const { setPreferredQualification } = useAccount();
  return <div className="qualification-chooser">
    <section className="qualification-chooser-intro"><p className="pixel-label">EDEXCEL INTERNATIONAL A LEVEL</p><h1>Choose your unit</h1><p>Choose the unit you are studying to open its revision dashboard.</p></section>
    <div className="qualification-choices">{ialUnitIds.map(id => {
      const unit = ialUnits[id];
      return <Link key={id} className="qualification-choice-card ial-choice" href={qualificationDestination(id)} onClick={() => { void setPreferredQualification(id); }}>
        <span className="qualification-choice-icon" aria-hidden="true">▤</span><span className="qualification-choice-copy"><strong>{unit.name} ({unit.shortName})</strong><span>Edexcel International A Level Mathematics · {unit.code}</span></span><span className="qualification-choice-arrow" aria-hidden="true">→</span>
      </Link>;
    })}</div>
    <Link className="qualification-change-link" href="/?change=1">← Change qualification</Link>
  </div>;
}
