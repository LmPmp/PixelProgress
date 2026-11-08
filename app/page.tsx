import type { Metadata } from "next";
import Link from "next/link";
import HomeContent from "@/components/HomeContent";
import ProfileContent from "@/components/ProfileContent";

export const metadata: Metadata = {
  title: "Pixel Progress | Maths, one question at a time.",
  description: "Practise real IGCSE exam questions, organised by topic.",
};

export default function Home() {
  return (
    <HomeContent dashboard={<ProfileContent />}><div className="landing-page">
      <section className="landing-intro" aria-labelledby="landing-title">
        <h1 id="landing-title">Maths, one question at a time.</h1>
        <p>Practise real IGCSE exam questions, organised by topic.</p>
        <Link className="pixel-button button-primary landing-cta" href="/topics">Choose a topic <span aria-hidden="true">→</span></Link>
      </section>
    </div></HomeContent>
  );
}
