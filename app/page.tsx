import type { Metadata } from "next";
import { Suspense } from 'react';
import HomeContent from "@/components/HomeContent";

export const metadata: Metadata = {
  alternates: { canonical: "/" },
  title: "Pixel Progress | Maths, one question at a time.",
  description: "Choose Edexcel IGCSE Maths or International A Level Maths and open your revision dashboard.",
};

export default function Home() { return <Suspense fallback={<p className="account-page surface-panel" role="status">Loading qualification choices…</p>}><HomeContent /></Suspense>; }
