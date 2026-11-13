import Link from 'next/link';
export default function QualificationSelector({ banks, selected, destination }: { banks: { id: string; label: string }[]; selected: string; destination: '/topics' | '/profile' }) {
  const selectedBank = banks.find(bank => bank.id === selected);
  return <nav className="qualification-selector surface-panel" aria-label="Qualification and module">
    <h2>Choose your qualification</h2>
    <div className="qualification-options">{banks.map(bank => <Link key={bank.id} href={`${destination}?qualification=${bank.id}`} aria-current={bank.id === selected ? 'page' : undefined}>{bank.label}</Link>)}</div>
    {selectedBank?.id === 'wma11' && <div className="qualification-options module-options" aria-label="IAL modules">
      <Link href={`${destination}?qualification=wma11`} aria-current="page">Pure 1</Link>
      <Link href="/papers">Create a Past Paper</Link>
    </div>}
  </nav>;
}
