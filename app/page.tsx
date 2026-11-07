import type { Metadata } from "next";
import QuestionBank, { type QuestionArea } from "@/components/QuestionBank";
import taxonomy from "@/data/taxonomy/4ma1.json";
import questionIndex from "@/data/website/question-index.json";
import type { PracticeQuestion } from "@/lib/question-bank.mjs";

export const metadata: Metadata = {
  title: "4MA1 Maths Bank | Past-paper question practice",
  description: "Practise original Edexcel International GCSE Mathematics A questions by topic, with official mark schemes.",
};

const areas: QuestionArea[] = taxonomy.areas.map((area) => ({
  id: area.id,
  name: area.name,
  topics: area.topics.map((topic) => ({ id: topic.id, name: topic.name })),
}));

const questions = questionIndex.questions as PracticeQuestion[];

export default function Home() {
  return <QuestionBank areas={areas} questions={questions} />;
}
