import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { landscapeLayout, landscapes } from '../lib/landscape.mjs'

const root = new URL('../', import.meta.url)

test('all active original layers share an RGBA canvas and are stacked by scene depth', async () => {
  assert.deepEqual(landscapes.day.layers, [1, 3, 2, 4])
  assert.equal(landscapes.night.folder, 'nature_6')
  assert.deepEqual(landscapes.night.layers, [1, 3])
  assert.deepEqual(landscapes.night.depths, [0, 3])
  for (const scene of Object.values(landscapes)) {
    for (const layer of scene.layers) {
      const png = await readFile(new URL(`public/backgrounds/${scene.folder}/${layer}.png`, root))
      assert.equal(png.toString('ascii', 1, 4), 'PNG')
      assert.equal(png.readUInt32BE(16), 576)
      assert.equal(png.readUInt32BE(20), 324)
      assert.equal(png[25], 6, 'RGBA preserves the supplied alpha channel')
    }
  }
})

test('shared integer scaling covers every viewport even at maximum parallax', () => {
  for (const [width, height] of [[320,740], [390,844], [768,1024], [1024,768], [1440,900], [2560,1080], [3840,2160]]) {
    for (const scroll of [-50, 0, 300, 600, 10000]) {
      const scene = landscapeLayout(width, height, scroll)
      const scale = scene.width / 576
      assert.equal(scale, Math.floor(scale))
      assert.equal(scene.height / 324, scale)
      assert.ok(scene.left <= 0 && scene.left + scene.width >= width)
      scene.offsets.forEach((offset, i) => {
        assert.equal(Math.abs(offset) % scale, 0)
        assert.ok(scene.top + offset <= 0 && scene.top + offset + scene.height >= height)
        assert.ok(Math.abs(offset) <= 16)
        if (i) assert.ok(Math.abs(offset) >= Math.abs(scene.offsets[i - 1]))
      })
      assert.ok(landscapeLayout(width, height, scroll, true).offsets.every(offset => offset === 0))
    }
  }
  assert.deepEqual(landscapeLayout(1440,900,600).offsets, landscapeLayout(1440,900,10000).offsets)
})

test('pixel rendering has no filters or autonomous animation; motion stops when hidden or reduced', async () => {
  const css = await readFile(new URL('../app/globals.css', import.meta.url), 'utf8')
  const component = await readFile(new URL('../components/AmbientLandscape.tsx', import.meta.url), 'utf8')
  assert.match(css, /image-rendering:\s*pixelated/)
  assert.match(css, /prefers-reduced-motion: reduce[\s\S]*?\.landscape-layer \{ transform: none/)
  assert.match(component, /document.hidden/)
  assert.match(component, /cancelAnimationFrame/)
  assert.match(component, /passive: true/)
  assert.match(component, /unoptimized/)
  assert.doesNotMatch(component + css, /meadow-(day|night)\.png|cloud-drift|flower-sway|star-twinkle/)
  for (const rule of css.matchAll(/\.landscape[^{}]*\{([^}]+)\}/g)) assert.doesNotMatch(rule[1], /filter:|animation:|transition:/)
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
