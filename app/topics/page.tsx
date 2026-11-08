import type { Metadata } from "next";
import { Suspense } from "react";
import type { QuestionArea } from "@/components/QuestionBank";
import TopicsClient from "@/components/TopicsClient";
import taxonomy from "@/data/taxonomy/4ma1.json";
import questionIndex from "@/data/website/question-index.json";
import type { PracticeQuestion } from "@/lib/question-bank.mjs";

export const metadata: Metadata = {
  title: "Choose a topic | Pixel Progress",
  description: "Practise original Edexcel International GCSE Mathematics A questions by topic, with official mark schemes.",
};

const areas: QuestionArea[] = taxonomy.areas.map((area) => ({
  id: area.id,
  name: area.name,
  topics: area.topics.map((topic) => ({ id: topic.id, name: topic.name })),
}));

const questions = questionIndex.questions as PracticeQuestion[];

export default function Topics() {
  return <Suspense fallback={<p className="home-page surface-panel" role="status">Loading questions…</p>}><TopicsClient areas={areas} questions={questions} /></Suspense>;
}
