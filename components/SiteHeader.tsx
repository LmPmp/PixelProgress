import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";

export default function SiteHeader() {
  return (
    <header className="app-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Pixel Progress home">
          <span className="brand-copy"><strong>Pixel Progress</strong></span>
        </Link>
        <div className="header-actions">
          <nav className="site-nav" aria-label="Main navigation">
            {/* A document navigation also resets the local question view when already on /topics. */}
            <a href="/topics">Practise</a>
          </nav>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
