'use client';

import { useEffect, useMemo, useState } from 'react';
import { useAccount } from '@/components/AccountProvider';
import { areaQuestions, progressColour, progressSummary, questionHref } from '@/lib/progress.mjs';
import { defaultIalUnit, ialUnitIds, ialUnits } from '@/lib/qualification-routing.mjs';
import type { IalUnit, Qualification, QualificationBank } from '@/lib/qualification-types';

type Topic = { id: string; name: string };
type Area = { id: string; name: string; topics: Topic[] };
type Question = { id: string; primaryTopicId: string; marks: number };
type Bank = { id: QualificationBank['id']; areas: Area[]; questions: Question[] };

type Student = {
  uid: string;
  email: string | null;
  displayName: string | null;
  createdAt?: string;
  lastSignInAt?: string | null;
  admin?: boolean;
};

type Attempt = {
  id: string;
  questionId: string;
  marksAwarded: number;
  maximumMarks: number;
  firstAttemptedAt: string | null;
  updatedAt: string | null;
};

type SavedPaper = {
  id: string;
  module: string;
  difficulty: string;
  totalMarks: number;
  generatedAt: string;
  score: number | null;
};

type StudentDetail = {
  user: Student;
  progress: Attempt[];
  papers: SavedPaper[];
};

async function adminFetch(url: string, user: NonNullable<ReturnType<typeof useAccount>['user']>) {
  const token = await user.getIdToken();
  const response = await fetch(url, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function date(value?: string | null) {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? '—'
    : parsed.toLocaleDateString('en-GB');
}

function percentage(earned: number, available: number) {
  return available > 0 ? `${Math.round(100 * earned / available)}%` : '—';
}

export default function AdminDashboard({ banks }: { banks: Bank[] }) {
  const { user, loading: accountLoading } = useAccount();

  const [students, setStudents] = useState<Student[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [selectedUid, setSelectedUid] = useState<string | null>(null);
  const [detail, setDetail] = useState<StudentDetail | null>(null);
  const [search, setSearch] = useState('');
  const [qualification, setQualification] = useState<Qualification>('4ma1');
  const [unit, setUnit] = useState<IalUnit>(defaultIalUnit);
  const [busy, setBusy] = useState(false);
  const [detailBusy, setDetailBusy] = useState(false);
  const [error, setError] = useState('');
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    if (!user) {
      setStudents([]);
      setCursor(null);
      setSelectedUid(null);
      setDetail(null);
      return;
    }

    let active = true;
    setBusy(true);
    setError('');

    // Refresh claims so newly appointed admins do not need to sign out.
    user.getIdToken(true)
      .then(() => adminFetch('/api/admin/students', user))
      .then(data => {
        if (!active) return;
        setStudents(data.users);
        setCursor(data.nextPageToken);
      })
      .catch(err => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setBusy(false);
      });

    return () => { active = false; };
  }, [user]);

  async function loadMore() {
    if (!user || !cursor || busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await adminFetch(
        `/api/admin/students?pageToken=${encodeURIComponent(cursor)}`,
        user
      );
      setStudents(previous => [
        ...previous,
        ...data.users.filter(
          (student: Student) => !previous.some(p => p.uid === student.uid)
        ),
      ]);
      setCursor(data.nextPageToken);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load users.');
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!user || !selectedUid) {
      setDetail(null);
      return;
    }

    let active = true;
    setDetail(null);
    setDetailBusy(true);
    setDetailError('');

    adminFetch(`/api/admin/students/${encodeURIComponent(selectedUid)}`, user)
      .then(data => {
        if (active) setDetail(data);
      })
      .catch(err => {
        if (active) setDetailError(err.message);
      })
      .finally(() => {
        if (active) setDetailBusy(false);
      });

    return () => { active = false; };
  }, [user, selectedUid]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return students.filter(student =>
      !term ||
      student.email?.toLowerCase().includes(term) ||
      student.displayName?.toLowerCase().includes(term)
    );
  }, [students, search]);

  const bankId = qualification === 'ial' ? unit : qualification;
  const bank = banks.find(b => b.id === bankId);
  const papers = detail?.papers.filter(paper => paper.module === bankId) ?? [];

  if (accountLoading) {
    return <main className="account-page surface-panel">Loading account…</main>;
  }

  if (!user) {
    return (
      <main className="account-page surface-panel">
        <h1>Admin Dashboard</h1>
        <p>Please log in with an administrator account.</p>
      </main>
    );
  }

  return (
    <main className="progress-page">
      <section className="surface-panel">
        <h1>Admin Dashboard</h1>
        <p>Read-only student progress and past paper records.</p>
        <p>Registered accounts loaded: {students.length}</p>
      </section>

      {error && <section className="surface-panel" role="alert">
        <p className="form-error">{error}</p>
        {error.includes('Administrator access') &&
          <p>This account does not have administrator privileges.</p>}
      </section>}

      {!error && (
        <section className="surface-panel">
          <h2>Student Directory</h2>

          <label htmlFor="admin-student-search">Search students</label>
          <input
            id="admin-student-search"
            type="search"
            placeholder="Name or email"
            value={search}
            onChange={event => setSearch(event.target.value)}
          />

          {busy && <p role="status">Loading accounts…</p>}

          <div className="attempted-questions">
            <ul>
              {filtered.map(student => (
                <li key={student.uid}>
                  <div>
                    <strong>
                      {student.displayName || student.email || 'Unnamed account'}
                    </strong>
                    {student.displayName && <span>{student.email}</span>}
                    <span>
                      Last updated {date(student.lastSignInAt)}
                      {student.admin ? ' · Admin' : ''}
                    </span>
                  </div>
                  <button
                    className="pixel-button"
                    type="button"
                    onClick={() => setSelectedUid(student.uid)}
                  >
                    View Progress
                  </button>
                </li>
              ))}
            </ul>
          </div>

          {!busy && !filtered.length && <p>No matching accounts loaded.</p>}

          {cursor && (
            <button
              type="button"
              className="pixel-button"
              disabled={busy}
              onClick={() => void loadMore()}
            >
              Load More Accounts
            </button>
          )}

          {cursor && <p>Search covers accounts loaded so far.</p>}
        </section>
      )}

      {selectedUid && (
        <section className="surface-panel">
          <button
            type="button"
            className="pixel-button"
            onClick={() => setSelectedUid(null)}
          >
            Close Student Profile
          </button>

          {detailBusy && <p role="status">Loading student progress…</p>}
          {detailError && <p role="alert" className="form-error">{detailError}</p>}

          {detail && detail.user.uid === selectedUid && (
            <>
              <h2>{detail.user.displayName || detail.user.email || 'Student'}</h2>
              <p>{detail.user.email}</p>

              <h3>Question Progress</h3>

              <div className="paper-options">
                <label>
                  Qualification
                  <select value={qualification} onChange={event => setQualification(event.target.value === 'ial' ? 'ial' : '4ma1')}>
                    <option value="4ma1">IGCSE Maths</option>
                    <option value="ial">IAL Maths</option>
                  </select>
                </label>
                {qualification === 'ial' && <label>
                  Unit
                  <select value={unit} onChange={event => setUnit(event.target.value === 'wst01' ? 'wst01' : defaultIalUnit)}>
                    {ialUnitIds.map(id => (
                      <option key={id} value={id}>{ialUnits[id].name} ({ialUnits[id].shortName})</option>
                    ))}
                  </select>
                </label>}
              </div>

              {bank && (
                <StudentProgress
                  key={`${selectedUid}-${bank.id}`}
                  bank={bank}
                  attempts={detail.progress}
                />
              )}

              <h3>Generated Past Papers</h3>

              {!papers.length
                ? <p>No saved past papers for this selection{detail.papers.length === 100 ? ' among the 100 most recent records' : ''}.</p>
                : (
                  <div className="paper-history">
                    {papers.map(paper => (
                      <article className="saved-paper" key={paper.id}>
                        <h4>
                          {qualification === 'ial' ? ialUnits[unit].name : 'IGCSE Maths'}
                          {' · '}
                          {paper.difficulty}
                        </h4>
                        <p>
                          Generated {date(paper.generatedAt)}
                          {' · '}
                          {paper.totalMarks} marks
                        </p>
                        <p>
                          {paper.score === null
                            ? 'Not marked'
                            : `Score: ${paper.score}/${paper.totalMarks} (${percentage(paper.score, paper.totalMarks)})`}
                        </p>
                      </article>
                    ))}
                  </div>
                )}

              {papers.length > 0 && detail.papers.length === 100 && (
                <p>Filtered from the 100 most recent saved papers.</p>
              )}
            </>
          )}
        </section>
      )}
    </main>
  );
}

function StudentProgress({
  bank,
  attempts,
}: {
  bank: Bank;
  attempts: Attempt[];
}) {
  const [areaId, setAreaId] = useState<string | null>(null);

  const questionMap = useMemo(
    () => new Map(bank.questions.map(q => [q.id, q])),
    [bank.questions]
  );

  const relevant = useMemo(() => {
    const byQuestion = new Map<string, Attempt>();
    const ordered = attempts.filter(a => questionMap.has(a.questionId))
      .sort((a, b) => (b.updatedAt || '').localeCompare(a.updatedAt || ''));
    for (const attempt of ordered) {
      if (!byQuestion.has(attempt.questionId)) byQuestion.set(attempt.questionId, attempt);
    }
    return [...byQuestion.values()].filter(attempt => progressColour(attempt) !== 'neutral');
  }, [attempts, questionMap]);
  const results = Object.fromEntries(relevant.map(attempt => [attempt.questionId, attempt]));
  const totals = progressSummary(bank.questions, results);

  const selectedArea = bank.areas.find(a => a.id === areaId);

  const topicNames = new Map(
    bank.areas.flatMap(area => area.topics.map(t => [t.id, t.name] as const))
  );

  const selectedAttempts = relevant.filter(a => {
    if (!selectedArea) return true;
    const question = questionMap.get(a.questionId);
    return selectedArea.topics.some(t => t.id === question?.primaryTopicId);
  });

  return (
    <div>
      <dl className="progress-totals">
        <div><dt>Attempted</dt><dd>{totals.attempted}</dd></div>
        <div><dt>Available</dt><dd>{totals.available}</dd></div>
        <div><dt>Full marks</dt><dd>{totals.fullMarks}</dd></div>
      </dl>

      <h4>Areas</h4>
      <div className="progress-areas">
        {bank.areas.map(area => {
          const counts = progressSummary(areaQuestions(bank.questions, area), results);

          return (
            <button
              type="button"
              key={area.id}
              aria-pressed={areaId === area.id}
              onClick={() => setAreaId(
                areaId === area.id ? null : area.id
              )}
            >
              <strong>{area.name}</strong>
              <span>
                {counts.attempted} / {counts.available} attempted
              </span>
            </button>
          );
        })}
      </div>

      <h4>
        Previously Attempted
        {selectedArea ? ` — ${selectedArea.name}` : ''}
      </h4>

      {!selectedAttempts.length && <p>No recorded attempts.</p>}

      <div className="attempted-questions">
        <ul>
          {selectedAttempts.map(attempt => {
            const question = questionMap.get(attempt.questionId);
            const colour = progressColour(attempt);

            return (
              <li key={attempt.id}>
                <div>
                  <a
                    href={questionHref(attempt.questionId)}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {attempt.questionId}
                  </a>
                  <span>
                    {topicNames.get(question?.primaryTopicId ?? '') ?? 'Unknown topic'}
                    {' · '}
                    {date(attempt.updatedAt)}
                  </span>
                </div>
                <strong>
                  <span className={`progress-pixel ${colour}`} />
                  {' '}
                  {attempt.marksAwarded} / {attempt.maximumMarks}
                </strong>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
