"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import { landscapeLayout, landscapes } from '@/lib/landscape.mjs';

export default function AmbientLandscape() {
  const layerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const layer = layerRef.current;
    if (!layer) return;
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let frame = 0;
    function paint() {
      frame = 0;
      if (!layer || document.hidden) return;
      const scene = landscapeLayout(layer.clientWidth, layer.clientHeight, window.scrollY, motion.matches);
      for (const dimension of ['width', 'height', 'left', 'top'] as const) {
        layer.style.setProperty(`--scene-${dimension}`, `${scene[dimension]}px`);
      }
      scene.offsets.forEach((offset, index) => layer.style.setProperty(`--depth-${index}`, `${offset}px`));
    }
    function schedule() {
      if (!frame && !document.hidden) frame = requestAnimationFrame(paint);
    }
    function visibility() {
      if (document.hidden) { cancelAnimationFrame(frame); frame = 0; }
      else schedule();
    }
    const resize = new ResizeObserver(schedule);
    resize.observe(layer);
    paint();
    window.addEventListener('scroll', schedule, { passive: true });
    motion.addEventListener('change', schedule);
    document.addEventListener('visibilitychange', visibility);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      window.removeEventListener('scroll', schedule);
      motion.removeEventListener('change', schedule);
      document.removeEventListener('visibilitychange', visibility);
    };
  }, []);

  return (
    <div className="landscape-background" ref={layerRef} aria-hidden="true">
      {Object.entries(landscapes).map(([theme, scene]) => (
        <div className={`landscape-scene landscape-${theme}`} key={theme}>
          {scene.layers.map((number, index) => (
            <Image key={number} className={`landscape-layer landscape-depth-${scene.depths[index]}`} src={`/backgrounds/${scene.folder}/${number}.png`} alt="" width={576} height={324} unoptimized loading="eager" draggable={false} />
          ))}
        </div>
      ))}
    </div>
  );
}
