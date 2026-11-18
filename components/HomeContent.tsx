'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useAccount } from '@/components/AccountProvider';
import { homepageDestination } from '@/lib/qualification-routing.mjs';

export default function HomeContent() {
  const router = useRouter();
  const search = useSearchParams();
  const { preferredQualification, selectedUnit, preferenceLoading, setPreferredQualification } = useAccount();
  const changeRequested = search.get('change') === '1';

  useEffect(() => {
    const destination = homepageDestination(preferredQualification === '4ma1' ? { qualification: '4ma1' } : preferredQualification === 'ial' ? { qualification: 'ial', unit: selectedUnit } : null, changeRequested);
    if (!preferenceLoading && destination) router.replace(destination);
  }, [changeRequested, preferenceLoading, preferredQualification, selectedUnit, router]);

  function choose(id: '4ma1' | 'ial') {
    void setPreferredQualification(id);
    router.push(id === '4ma1' ? '/igcse' : '/ial');
  }

  return <div className="qualification-chooser">
    <section className="qualification-chooser-intro"><p className="pixel-label">PIXEL PROGRESS · PICK YOUR COURSE</p><h1>Choose your qualification</h1><p>Choose the maths course you are studying to open your revision dashboard.</p></section>
    <div className="qualification-choices">
      <button type="button" className="qualification-choice-card igcse-choice" onClick={() => choose('4ma1')}>
        <span className="qualification-choice-icon" aria-hidden="true">▦</span><span className="qualification-choice-copy"><strong>IGCSE Maths</strong><span>Edexcel International GCSE Mathematics A</span></span><span className="qualification-choice-arrow" aria-hidden="true">→</span>
      </button>
      <button type="button" className="qualification-choice-card ial-choice" onClick={() => choose('ial')}>
        <span className="qualification-choice-icon" aria-hidden="true">▤</span><span className="qualification-choice-copy"><strong>IAL Maths</strong><span>Edexcel International A Level Mathematics</span></span><span className="qualification-choice-arrow" aria-hidden="true">→</span>
      </button>
    </div>
  </div>;
}
