"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";

function CloudSprite({ className }: { className: string }) {
  return (
    <svg className={`ambient-cloud ${className}`} viewBox="0 0 160 48" aria-hidden="true" shapeRendering="crispEdges">
      <rect x="8" y="24" width="136" height="8" fill="var(--cloud-mid)" />
      <rect x="24" y="32" width="104" height="8" fill="var(--cloud-shadow)" />
      <rect x="24" y="16" width="32" height="8" fill="var(--cloud-lit)" />
      <rect x="48" y="8" width="40" height="8" fill="var(--cloud-lit)" />
      <rect x="80" y="16" width="40" height="8" fill="var(--cloud-mid)" />
      <rect x="112" y="24" width="24" height="8" fill="var(--cloud-shadow)" />
      <rect x="16" y="24" width="120" height="8" fill="var(--cloud-lit)" />
      <rect x="32" y="32" width="80" height="8" fill="var(--cloud-shadow)" />
      <rect x="32" y="16" width="24" height="8" fill="var(--cloud-lit)" />
      <rect x="56" y="8" width="24" height="8" fill="var(--cloud-lit)" />
      <rect x="80" y="16" width="24" height="8" fill="var(--cloud-mid)" />
    </svg>
  );
}

function FlowerSprite({ className }: { className: string }) {
  return (
    <svg className={`ambient-flower ${className}`} viewBox="0 0 32 56" aria-hidden="true" shapeRendering="crispEdges">
      <rect x="15" y="17" width="3" height="37" fill="var(--flower-stem)" />
      <rect x="8" y="32" width="8" height="3" fill="var(--flower-stem)" />
      <rect x="18" y="39" width="8" height="3" fill="var(--flower-stem)" />
      <rect x="5" y="30" width="6" height="4" fill="var(--flower-leaf)" />
      <rect x="22" y="37" width="6" height="4" fill="var(--flower-leaf)" />
      <rect x="12" y="2" width="8" height="7" fill="var(--flower-petal)" />
      <rect x="5" y="9" width="8" height="7" fill="var(--flower-petal)" />
      <rect x="19" y="9" width="8" height="7" fill="var(--flower-petal)" />
      <rect x="12" y="16" width="8" height="7" fill="var(--flower-petal)" />
      <rect x="12" y="9" width="8" height="7" fill="var(--flower-center)" />
    </svg>
  );
}

export default function AmbientLandscape() {
  const layerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const layer = layerRef.current;
    if (!layer) return;
    const updateVisibility = () => { layer.dataset.pageHidden = String(document.hidden); };
    updateVisibility();
    document.addEventListener("visibilitychange", updateVisibility);
    return () => document.removeEventListener("visibilitychange", updateVisibility);
  }, []);

  return (
    <div className="landscape-background" ref={layerRef} aria-hidden="true">
      <Image className="landscape-image landscape-day" src="/backgrounds/meadow-day.png" alt="" fill unoptimized sizes="100vw" preload />
      <CloudSprite className="cloud-one" />
      <CloudSprite className="cloud-two" />
      <span className="pixel-star star-one" />
      <span className="pixel-star star-two" />
      <span className="pixel-star star-three" />
      <FlowerSprite className="flower-one" />
      <FlowerSprite className="flower-two" />
      <FlowerSprite className="flower-three" />
    </div>
  );
}
