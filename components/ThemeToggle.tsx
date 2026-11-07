"use client";

export default function ThemeToggle() {
  function toggleTheme() {
    const root = document.documentElement;
    const next = root.dataset.theme === "night" ? "day" : "night";
    root.dataset.theme = next;
    try { localStorage.setItem("pixel-progress-theme", next); } catch { /* Storage can be unavailable in private contexts. */ }
  }

  return (
    <button type="button" className="theme-toggle" onClick={toggleTheme} aria-label="Toggle day and night theme" title="Toggle day and night theme">
      <svg className="theme-icon sun-icon" viewBox="0 0 24 24" aria-hidden="true" shapeRendering="crispEdges">
        <rect x="9" y="9" width="6" height="6" /><rect x="10" y="2" width="4" height="4" />
        <rect x="10" y="18" width="4" height="4" /><rect x="2" y="10" width="4" height="4" />
        <rect x="18" y="10" width="4" height="4" /><rect x="4" y="4" width="4" height="4" />
        <rect x="16" y="4" width="4" height="4" /><rect x="4" y="16" width="4" height="4" />
        <rect x="16" y="16" width="4" height="4" />
      </svg>
      <svg className="theme-icon moon-icon" viewBox="0 0 24 24" aria-hidden="true" shapeRendering="crispEdges">
        <path d="M15 2h-5v3H7v4H4v6h3v4h5v3h6v-3h3v-5h-4v-3h-3V9h-2V6h3z" />
      </svg>
      <span className="theme-day-label">Night</span><span className="theme-night-label">Day</span>
    </button>
  );
}
