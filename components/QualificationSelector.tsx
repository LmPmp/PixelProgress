import Link from 'next/link';
export default function QualificationSelector({ banks, selected, destination }: { banks: { id: string; label: string }[]; selected: string; destination: '/topics' | '/profile' }) {
  return <nav className="qualification-selector surface-panel" aria-label="Qualification">
    <h2>Choose your qualification</h2>
    <div className="qualification-options">{banks.map(bank => <Link key={bank.id} href={`${destination}?qualification=${bank.id}`} aria-current={bank.id === selected ? 'page' : undefined}>{bank.label}</Link>)}</div>
  </nav>;
}
