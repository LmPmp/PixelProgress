import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile, stat } from 'node:fs/promises'

const root = new URL('../', import.meta.url)

test('day and night landscapes are local, panoramic assets with a shared composition ratio', async () => {
  const day = await readFile(new URL('public/backgrounds/meadow-day.png', root))
  const night = await readFile(new URL('public/backgrounds/meadow-night.png', root))
  assert.equal(day.toString('ascii', 1, 4), 'PNG')
  assert.equal(night.toString('ascii', 1, 4), 'PNG')
  const dimensions = (png) => ({ width: png.readUInt32BE(16), height: png.readUInt32BE(20) })
  const daySize = dimensions(day)
  const nightSize = dimensions(night)
  assert.ok(daySize.width > daySize.height)
  assert.ok(nightSize.width > nightSize.height)
  assert.ok(Math.abs(daySize.width / daySize.height - nightSize.width / nightSize.height) < 0.002)
  assert.ok((await stat(new URL('public/backgrounds/meadow-day.png', root))).size < 2_000_000)
  assert.ok((await stat(new URL('public/backgrounds/meadow-night.png', root))).size < 2_000_000)
})

test('background preserves aspect ratio, pauses when hidden and respects reduced motion', async () => {
  const css = await readFile(new URL('../app/globals.css', import.meta.url), 'utf8')
  const component = await readFile(new URL('../components/AmbientLandscape.tsx', import.meta.url), 'utf8')
  assert.match(css, /object-fit:\s*cover/)
  assert.match(css, /image-rendering:\s*pixelated/)
  assert.match(css, /data-page-hidden="true"[\s\S]*?animation-play-state:\s*paused/)
  assert.match(css, /prefers-reduced-motion:\s*reduce/)
  assert.match(component, /visibilitychange/)
  assert.match(component, /meadow-day\.png/)
  assert.match(css, /meadow-night\.png/)
})

test('theme toggle persists a choice and initializes before hydration from saved or system preference', async () => {
  const layout = await readFile(new URL('../app/layout.tsx', import.meta.url), 'utf8')
  const toggle = await readFile(new URL('../components/ThemeToggle.tsx', import.meta.url), 'utf8')
  assert.match(layout, /strategy="beforeInteractive"/)
  assert.match(layout, /pixel-progress-theme/)
  assert.match(layout, /prefers-color-scheme:\s*dark/)
  assert.match(toggle, /localStorage\.setItem/)
  assert.match(toggle, /dataset\.theme/)
})
