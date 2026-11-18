'use client';
import { useRef, useState } from 'react';
import { ialUnits } from '@/lib/qualification-routing.mjs';
import type { PaperSpec } from '@/lib/papers/types';
export default function PaperDownloads({ paper }: { paper: PaperSpec }) {
  const locked = useRef(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  async function download(kind: 'questions' | 'scheme') {
    if (locked.current) return;
    locked.current = true; setBusy(kind); setError('');
    try {
      const { renderPaper } = await import('@/lib/papers/pdf-v1.mjs');
      const { bytes } = await renderPaper(paper, kind);
      const url = URL.createObjectURL(new Blob([new Uint8Array(bytes)], { type: 'application/pdf' }));
      const link = document.createElement('a'); link.href = url;
      const unit = paper.module === 'wst01' ? ialUnits.wst01 : ialUnits.wma11;
      link.download = `Pixel-Progress-${unit.shortName}-${paper.id.slice(0, 8)}-${kind}.pdf`;
      document.body.appendChild(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (error) { setError(error instanceof Error ? error.message : 'The PDF could not be created. Please try again.'); }
    finally { locked.current = false; setBusy(''); }
  }
  return <>
    <div className="paper-actions">
      <button className="pixel-button button-primary" disabled={!!busy} onClick={() => void download('questions')}>{busy === 'questions' ? 'Creating PDF…' : 'Download Paper'}</button>
      <button className="pixel-button" disabled={!!busy} onClick={() => void download('scheme')}>{busy === 'scheme' ? 'Creating PDF…' : 'Download Mark Scheme'}</button>
    </div>
    {busy && <p role="status">Preparing your PDF…</p>}
    {error && <p className="form-error" role="alert">{error}</p>}
  </>;
}
