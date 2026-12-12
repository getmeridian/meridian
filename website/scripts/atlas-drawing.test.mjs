import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { corridors, dotRadius, homeView, hubs, networkInk, rad, visibleLeg } from '../src/components/atlas-network.ts';
import { registerHooks } from 'node:module';
import test from 'node:test';
import sharp from 'sharp';

// Vite supplies JSON imports in production; let Node 24 load the same asset and TS module.
const hook = registerHooks({ resolve(specifier, context, next) {
  const result = next(specifier, context);
  return specifier.endsWith('/globe-coasts.json') ? { ...result, importAttributes: { type: 'json' } } : result;
} });
const { atlasPainter } = await import('../src/components/atlas-drawing.ts');
hook.deregister();

class Path {
  d = '';
  moveTo(x, y) { this.d += `M${x},${y}`; }
  lineTo(x, y) { this.d += `L${x},${y}`; }
  closePath() { this.d += 'Z'; }
  arc(x, y, r, start, end) {
    const at = (t) => `${x + r * Math.cos(t)},${y + r * Math.sin(t)}`;
    const turn = 2 * Math.PI, sweep = (end - start + turn) % turn;
    this.d += (this.d ? 'L' : 'M') + at(start);
    if (end - start >= turn) this.d += `A${r},${r} 0 0 1 ${at(start + Math.PI)}`;
    this.d += `A${r},${r} 0 ${Number(sweep > Math.PI)} 1 ${at(end)}`;
  }
}

function frame(yaw, pitch, phase = null, lang = 'en', width = 534) {
  let land;
  const hubDots = [], flightDots = [], trails = [], names = [];
  const nothing = () => {};
  const gradient = { addColorStop: nothing };
  const ctx = new Proxy({
    createRadialGradient: () => gradient, createLinearGradient: () => gradient, createPattern: () => null,
    fill(path, rule) { if (rule === 'evenodd') land = path; },
    stroke(path) { if (path?.d && this.strokeStyle === networkInk.line && this.lineWidth > 0.7) trails.push(path); },
    arc(x, y, r) {
      if (r === dotRadius.hub) hubDots.push([x, y]);
      if (r === dotRadius.flight) flightDots.push([x, y]);
    },
    fillText(name) { names.push(name); },
  }, { get: (obj, key) => obj[key] ?? nothing });
  const painter = atlasPainter({ getContext: () => ctx, width: 534, height: 424 }, lang);
  painter.size(width); painter.draw(yaw * rad, phase, pitch * rad);
  return {
    hubDots, flightDots, trails, names,
    async landAtCentre() {
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" viewBox="270.5 212.5 1 1"><path fill-rule="evenodd" d="${land.d}"/></svg>`;
      return (await sharp(Buffer.from(svg)).ensureAlpha().raw().toBuffer())[3] > 128;
    },
  };
}

test('rotating the atlas keeps the Atlantic water, streams global flight dots, and renders no city labels', async (t) => {
  globalThis.Path2D = Path; globalThis.devicePixelRatio = 1;
  globalThis.document = { createElement: () => ({ getContext: () => ({
    beginPath() {}, moveTo() {}, lineTo() {}, arc() {}, stroke() {}, fill() {},
  }) }) };
  t.after(() => { delete globalThis.Path2D; delete globalThis.document; delete globalThis.devicePixelRatio; });

  assert.equal(await frame(-15, 26).landAtCentre(), false, 'Atlantic stays water');
  assert.equal(await frame(159, -25).landAtCentre(), true, 'central Australia is land');

  const london = hubs.find((h) => h.id === 'lon');
  assert.ok(london);
  const [lx, ly] = homeView(london.pos);
  const staticFrame = frame(0, 26, null);
  const animated = frame(0, 26, 0.42);
  const reverse = frame(180, -26, 0.42);

  assert.ok(staticFrame.hubDots.some(([a, b]) => Math.hypot(a - lx, b - ly) < 0.01), 'London hub beacon is anchored');
  assert.ok(staticFrame.trails.length > 0, 'static engraving shows calm partially-filled geodesics');
  assert.ok(animated.trails.length > 0, 'animated globe fills live geodesic arcs');
  assert.ok(reverse.trails.length > 0, 'Pacific hemisphere also carries active geodesic flows');
  assert.deepEqual(animated.names, [], 'no city name labels clutter the globe');
  assert.deepEqual(reverse.names, [], 'no city name labels on reverse face');
});

test('all corridors follow the shorter great-circle arc and hide cleanly on the far side', () => {
  assert.ok(hubs.length >= 80, 'global hub constellation spans every continent');
  assert.ok(corridors.length >= 160, 'dense global corridor mesh');
  const pac = corridors.find((c) => (c.from.id === 'hnl' && c.to.id === 'akl') || (c.from.id === 'akl' && c.to.id === 'hnl'));
  assert.ok(pac);
  const mid = pac.at(0.5);
  const longitude = Math.atan2(mid[0], mid[2]) / rad - 25;
  assert.ok(longitude > -180 && longitude < -165, 'Honolulu to Auckland crosses the Pacific, not Eurasia');
  assert.equal(visibleLeg(corridors[0].pts, (p) => [p[0], p[1], -1]).length, 0);
});

test('the static globe has the same home network as the interactive atlas', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../figures/atlas-network.mjs', import.meta.url)), '--check']);
});
