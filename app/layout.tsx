import type { Metadata } from "next";
import Script from "next/script";
import AmbientLandscape from "@/components/AmbientLandscape";
import SiteHeader from "@/components/SiteHeader";
import AccountProvider from "@/components/AccountProvider";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://pixelprogress.org"),
  title: "Pixel Progress | Edexcel 4MA1 Practice",
  description: "Topic-based practice using original Edexcel International GCSE Mathematics A past-paper questions.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased" suppressHydrationWarning>
      <body className="min-h-full">
        <Script id="pixel-progress-theme-init" strategy="beforeInteractive" dangerouslySetInnerHTML={{ __html: `try { const saved = localStorage.getItem("pixel-progress-theme"); const systemNight = window.matchMedia("(prefers-color-scheme: dark)").matches; document.documentElement.dataset.theme = saved === "day" || saved === "night" ? saved : systemNight ? "night" : "day"; } catch { document.documentElement.dataset.theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "night" : "day"; }` }} />
        <AccountProvider><div className="app-shell">
          <AmbientLandscape />
          <div className="app-interface">
            <SiteHeader />
            <main>{children}</main>
          </div>
        </div></AccountProvider>
      </body>
    </html>
  );
}
