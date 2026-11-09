# Layered pixel-art backgrounds

The supplied PNGs are used directly, without conversion, recolouring or compositing into replacement files. All active layers have matching 576 × 324 RGBA canvases.

Back-to-front order, determined by inspecting the artwork:

- **Day — Clouds 1:** `1.png` (opaque blue sky), `3.png` (contrail), `2.png` (distant cloud bank), `4.png` (bright foreground clouds). The three overlays have binary transparency.
- **Night — nature_6:** `1.png` (opaque stars and aurora), then `3.png` (transparent mountain foreground). This reconstructs the supplied `orig.png` composition. `2.png` is an alternative opaque starry sky without the aurora, not a transparent overlay. `orig.png` and the 2304 × 1296 `origbig.png` are reference composites, not additional layers.

The night sky uses the fixed depth and its mountain foreground uses the nearest depth. The unused Clouds 3 assets and all nature_6 reference/alternative images remain untouched.

The transparent canvases are registration information, not padding to trim. In particular, the daytime foreground includes sky-coloured regions; do not crop, tile, independently resize or horizontally drift these layers. Their original canvas coordinates are retained. Both themes use the same centred composition and viewport crop.

`lib/landscape.mjs` calculates a shared integer scale (cover plus at least 24 CSS pixels of overscan per edge) and integer positioning. Every source pixel is an equally sized square, and all layers in a scene receive identical dimensions. Mobile uses a central crop rather than distorted or mismatched layers. Images bypass Next.js conversion and use `image-rendering: pixelated`; there are no filters, blur, rotation or opacity transitions on the artwork.

Parallax is scroll-driven, not a looping animation. The sky stays fixed; sky details, distant clouds and foreground clouds move progressively more, up to approximately 2, 6 and 12 CSS pixels over the first 600 pixels of scroll, rounded to whole source pixels. Travel is capped so long pages cannot expose an edge. Updates use one animation frame per scroll/resize event batch, with passive scrolling and no React rerenders. Hidden tabs cancel pending work. Reduced motion disables offsets in both JavaScript and CSS, including changes to that preference while the page is open.

The existing panels and navigation remain above a non-interactive, screen-reader-hidden background. The original `meadow-day.png` and `meadow-night.png` files remain in place for archival purposes but are no longer referenced. The old decorative SVG clouds, flowers and twinkling stars have been removed from rendering.
