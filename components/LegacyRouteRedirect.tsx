'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { usePreferredQualification } from '@/components/AccountProvider';
import { legacyProgressDestination, legacyTopicDestination } from '@/lib/qualification-routing.mjs';

export default function LegacyRouteRedirect({ kind }: { kind: 'topics' | 'progress' }) {
  const router = useRouter();
  const search = useSearchParams();
  const { preferredQualification, preferenceLoading } = usePreferredQualification();
  const query = search.toString();
  const hasExplicitDestination = search.has('qualification') || (kind === 'topics' && search.has('question'));

  useEffect(() => {
    if (preferenceLoading && !hasExplicitDestination) return;
    const destination = kind === 'topics'
      ? legacyTopicDestination(query, preferredQualification)
      : legacyProgressDestination(query, preferredQualification, window.location.hash);
    router.replace(destination);
  }, [hasExplicitDestination, kind, preferenceLoading, preferredQualification, query, router]);

  return <p className="account-page surface-panel" role="status">Opening your {kind === 'topics' ? 'topic practice' : 'progress'} page…</p>;
}
