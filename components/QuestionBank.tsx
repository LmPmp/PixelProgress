"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import MarksEntry from "@/components/MarksEntry";
import { questionHref } from "@/lib/progress.mjs";
import type { PracticeQuestion } from "@/lib/question-bank.mjs";
import { nextQuestion, questionsForTopic, topicQuestionCounts } from "@/lib/question-bank.mjs";
import { fittedSvgWidth } from "@/lib/svg-viewer.mjs";

export interface QuestionTopic { id: string; name: string }
export interface QuestionArea { id: string; name: string; topics: QuestionTopic[] }
interface QuestionBankProps { areas: QuestionArea[]; questions: PracticeQuestion[]; initialQuestionId?: string | null; topicsHref?: string }
interface SvgPageAsset { src: string; width: number; height: number }

const areaColors = ["mint", "coral", "lavender", "blue", "yellow", "aqua"];

function SvgPages({ paths, label, fitWidth = false, fallback }: { paths: SvgPageAsset[]; label: string; fitWidth?: boolean; fallback?: SvgPageAsset[] }) {
  const container = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(0);
  const [failed, setFailed] = useState(false);
  const displayedPaths = failed && fallback?.length ? fallback : paths;

  useEffect(() => {
    if (!fitWidth || !container.current) return;
    const observer = new ResizeObserver(([entry]) => setContainerWidth(entry.contentRect.width));
    observer.observe(container.current);
    return () => observer.disconnect();
  }, [fitWidth]);
  const [zoom, setZoom] = useState<number | null>(null);
  const [viewport, setViewport] = useState({ width: 1024, height: 768 });

  useEffect(() => {
    const updateViewport = () => setViewport({ width: window.innerWidth, height: window.innerHeight });
    updateViewport();
    window.addEventListener("resize", updateViewport);
    return () => window.removeEventListener("resize", updateViewport);
  }, []);

  function changeZoom(nextZoom: number) {
    setZoom(Math.min(3, Math.max(0.5, Math.round(nextZoom * 100) / 100)));
  }

  const effectiveZoom = zoom ?? (fitWidth || viewport.width <= 640 ? 1 : 1.5);

  return (
    <div className="svg-viewer">
      <div className="zoom-toolbar" aria-label={`${label} zoom controls`}>
        <button type="button" onClick={() => changeZoom(effectiveZoom / 1.25)} className="zoom-control" aria-label="Zoom out">−</button>
        <span className="zoom-value" aria-live="polite">{Math.round(effectiveZoom * 100)}%</span>
        <button type="button" onClick={() => changeZoom(effectiveZoom * 1.25)} className="zoom-control" aria-label="Zoom in">+</button>
        <button type="button" onClick={() => setZoom(1)} className="zoom-control zoom-control-wide" aria-label="Fit to screen">Fit</button>
        <button type="button" onClick={() => setZoom(null)} className="zoom-control zoom-control-wide">Reset</button>
      </div>
      <div className="svg-segments" ref={container}>
        {displayedPaths.map((asset, index) => (
          <figure className="svg-paper" key={asset.src}>
            <Image
              src={asset.src}
              alt={`${label}${displayedPaths.length > 1 ? `, segment ${index + 1} of ${displayedPaths.length}` : ""}`}
              width={asset.width}
              height={asset.height}
              unoptimized
              onError={fallback?.length && !failed ? () => setFailed(true) : undefined}
              style={{ width: `${fittedSvgWidth(asset, fitWidth ? containerWidth || viewport.width - 56 : viewport.width, viewport.height, effectiveZoom, fitWidth)}px`, height: "auto" }}
            />
          </figure>
        ))}
      </div>
    </div>
  );
}

export default function QuestionBank({ areas, questions, initialQuestionId, topicsHref = "/igcse/topics" }: QuestionBankProps) {
  const initialQuestion = questions.find(question => question.id === initialQuestionId) ?? null;
  const initialTopic = areas.flatMap(area => area.topics).find(topic => topic.id === initialQuestion?.primaryTopicId) ?? null;
  const [selectedTopic, setSelectedTopic] = useState<QuestionTopic | null>(initialTopic);
  const [currentQuestion, setCurrentQuestion] = useState<PracticeQuestion | null>(initialQuestion);
  const [remainingIds, setRemainingIds] = useState<string[]>([]);
  const [showMarkScheme, setShowMarkScheme] = useState(false);
  const [search, setSearch] = useState("");
  const [requestedQuestionId, setRequestedQuestionId] = useState(initialQuestionId);

  // Browser history and saved-question links select an exact question. Internal
  // next-question navigation keeps the existing topic and no-repeat queue.
  if (requestedQuestionId !== initialQuestionId) {
    setRequestedQuestionId(initialQuestionId);
    if (initialQuestion?.id !== currentQuestion?.id) {
      setSelectedTopic(initialTopic);
      setCurrentQuestion(initialQuestion);
      setRemainingIds([]);
      setShowMarkScheme(false);
    }
  }

  const topicIds = useMemo(() => areas.flatMap((area) => area.topics.map((topic) => topic.id)), [areas]);
  const counts = useMemo(() => topicQuestionCounts(questions, topicIds), [questions, topicIds]);

  function beginTopic(topic: QuestionTopic) {
    const pool = questionsForTopic(questions, topic.id);
    const result = nextQuestion(pool);
    setSelectedTopic(topic);
    setCurrentQuestion(result.question);
    setRemainingIds(result.remainingIds);
    setShowMarkScheme(false);
    if (result.question) window.history.pushState(null, "", questionHref(result.question.id));
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function nextRandomQuestion() {
    if (!selectedTopic || !currentQuestion) return;
    const pool = questionsForTopic(questions, selectedTopic.id);
    const result = nextQuestion(pool, remainingIds, currentQuestion.id);
    setCurrentQuestion(result.question);
    setRemainingIds(result.remainingIds);
    setShowMarkScheme(false);
    if (result.question) window.history.replaceState(null, "", questionHref(result.question.id));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const query = search.trim().toLocaleLowerCase();
  const visibleAreas = areas.map((area) => ({
    ...area,
    topics: area.topics.filter((topic) => !query || topic.name.toLocaleLowerCase().includes(query)),
  })).filter((area) => area.topics.length > 0);

  return (
    <>
      {!selectedTopic ? (
        <div className="home-page">
          {initialQuestionId && !initialQuestion && <p className="surface-panel" role="status">That question is no longer available. Choose a topic below.</p>}
          <section className="browse-section" id="browse-topics">
            <div className="section-heading">
              <div><h1>Choose a topic</h1><p className="section-intro">Practise past paper questions by topic.</p></div>
              <label className="topic-search"><span className="sr-only">Search topics</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search topics" /></label>
            </div>

            <div className="area-grid">
              {visibleAreas.map((area) => (
                <section key={area.id} className={`area-card tone-${areaColors[Math.max(0, areas.findIndex((entry) => entry.id === area.id)) % areaColors.length]}`}>
                  <div className="area-heading">
                    <h3>{area.name}</h3>
                  </div>
                  <div className="topic-list">
                    {area.topics.map((topic) => {
                      const count = counts[topic.id] ?? 0;
                      return (
                        <button key={topic.id} type="button" disabled={count === 0} onClick={() => beginTopic(topic)} className="topic-tile">
                          <span>{topic.name}</span>
                          <span className="topic-count">{count ? count.toString().padStart(2, "0") : "—"}</span>
                        </button>
                      );
                    })}
                  </div>
                </section>
              ))}
            </div>
          </section>
        </div>
      ) : (
        <div className="practice-page">
          {initialQuestionId ? <Link href={topicsHref} className="back-link">← Back to topics</Link> : <button type="button" onClick={() => { setSelectedTopic(null); setCurrentQuestion(null); setRemainingIds([]); setShowMarkScheme(false); }} className="back-link"><span aria-hidden="true">←</span> Back</button>}
          {currentQuestion ? (
            <>
              <div className="practice-heading">
                <div className="practice-title"><p className="pixel-label practice-topic">{selectedTopic.name}</p><h1>Question {currentQuestion.questionNumber}</h1></div>
                <div className="exam-meta">
                  <span className="meta-paper">{currentQuestion.exam.series} {currentQuestion.exam.year} · {currentQuestion.exam.paperCode}/{currentQuestion.exam.variant}</span>
                  <span><b>{currentQuestion.marks}</b> marks</span>
                  <span className="difficulty-meta">Difficulty <b>{currentQuestion.difficulty}</b>/5</span>
                </div>
              </div>

              <section className="question-panel pixel-panel">
                <SvgPages
                  key={currentQuestion.id.startsWith("wma11-") ? currentQuestion.id : "question"}
                  fitWidth={currentQuestion.id.startsWith("wma11-")}
                  fallback={currentQuestion.id.startsWith("wma11-") ? currentQuestion.questionSvgs : undefined}
                  paths={currentQuestion.compactQuestionSvgs?.length ? currentQuestion.compactQuestionSvgs : currentQuestion.questionSvgs}
                  label={`Question ${currentQuestion.questionNumber}`}
                />
              </section>

              <div className="practice-actions">
                <button type="button" onClick={() => setShowMarkScheme((visible) => !visible)} className="pixel-button button-secondary">{showMarkScheme ? "Hide mark scheme" : "Show mark scheme"}</button>
                <button type="button" onClick={nextRandomQuestion} className="pixel-button button-primary">Next question <span aria-hidden="true">→</span></button>
              </div>

              <MarksEntry key={currentQuestion.id} question={currentQuestion} />

              {showMarkScheme && (
                <section className="question-panel mark-scheme-panel pixel-panel" aria-live="polite">
                  <h2 className="mark-scheme-title">Mark scheme</h2>
                  <SvgPages paths={currentQuestion.markSchemeSvgs} label={`Mark scheme for question ${currentQuestion.questionNumber}`} />
                </section>
              )}
            </>
          ) : (
            <section className="empty-state pixel-panel"><h1>No questions for this topic.</h1></section>
          )}
        </div>
      )}

    </>
  );
}
