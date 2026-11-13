import type { Metadata } from "next";
import Link from "next/link";
import HomeContent from "@/components/HomeContent";
import ProfileContent from "@/components/ProfileContent";
import { qualificationBanks } from "@/lib/qualifications";
import QualificationSelector from "@/components/QualificationSelector";

export const metadata: Metadata = {
  alternates: { canonical: "/" },
  title: "Pixel Progress | Maths, one question at a time.",
  description: "Practise real IGCSE exam questions, organised by topic.",
};

export default function Home() {
  const banks = qualificationBanks();
  return (
    <HomeContent dashboard={<ProfileContent />}><div className="landing-page">
      <section className="landing-intro" aria-labelledby="landing-title">
        <h1 id="landing-title">Maths, one question at a time.</h1>
        <p>Practise real IGCSE exam questions, organised by topic.</p>
        <Link className="pixel-button button-primary landing-cta" href="/topics">Choose a topic <span aria-hidden="true">→</span></Link>
      </section>
      <QualificationSelector banks={banks} selected="4ma1" destination="/topics" />
    </div></HomeContent>
  );
}
