import coasts from '../assets/globe-coasts.json';
import {
  clamp, corridors, cx, cy, dotRadius, ease, homePitch, hubs, limbFade,
  networkInk, rad, radius, roll, routeBands, visibleLeg, world,
  type Corridor, type Vec,
} from './atlas-network.ts';

// Global cartographic Atlas painter — warm obsidian sea, engraved pine-emerald land,
// delicate gold great-circle corridors, and dozens of continuously moving flight/packet dots.
// Runs lazily from Hero.astro once the globe is visible and motion is allowed.
const cosRoll = Math.cos(roll), sinRoll = Math.sin(roll), maxPitch = 65 * rad;
type Shape = { world: Float32Array; view: Float64Array };
const shape = (w: Float32Array): Shape => ({ world: w, view: new Float64Array(w.length) });

function line(coords: number[], divisor = 1) {
  const out = new Float32Array(coords.length * 1.5);
  for (let i = 0; i < coords.length; i += 2) out.set(world(coords[i] / divisor, coords[i + 1] / divisor), i * 1.5);
  return out;
}

const land = coasts.map((ring) => line(ring, 10));
const grid: Float32Array[] = [];
for (let lon = -180; lon < 180; lon += 15) {
  const a: number[] = [];
  for (let lat = -90; lat <= 90; lat += 3) a.push(lon, lat);
  grid.push(line(a));
}
for (let lat = -75; lat <= 75; lat += 15) {
  if (lat === 0) continue;
  const a: number[] = [];
  for (let lon = -180; lon <= 180; lon += 3) a.push(lon, lat);
  grid.push(line(a));
}
const equator = line(Array.from({ length: 121 }, (_, i) => [-180 + 3 * i, 0]).flat());

function horizon(a: Float64Array, ai: number, b: Float64Array, bi: number): [number, number] {
  const t = a[ai + 2] / (a[ai + 2] - b[bi + 2]);
  const x = a[ai] + (b[bi] - a[ai]) * t - cx, y = a[ai + 1] + (b[bi + 1] - a[ai + 1]) * t - cy;
  const k = radius / Math.hypot(x, y);
  return [cx + x * k, cy + y * k];
}

function landPath(rings: Shape[]) {
  const path = new Path2D();
  const cuts: { a: number; enter: boolean; p: [number, number] }[] = [];
  const pieces: { start: number; end: number; pts: [number, number][] }[] = [];
  for (const { view } of rings) {
    const n = view.length / 3;
    let first = -1, all = true;
    for (let i = 0; i < n; i++) {
      if (view[i * 3 + 2] >= 0) { if (first < 0) first = i; }
      else all = false;
    }
    if (first < 0) continue;
    if (all) {
      path.moveTo(view[0], view[1]);
      for (let i = 3; i < view.length; i += 3) path.lineTo(view[i], view[i + 1]);
      path.closePath();
      continue;
    }
    let back = -1;
    for (let i = 0; i < n; i++) if (view[i * 3 + 2] < 0) { back = i; break; }
    let pts: [number, number][] | null = null, start = 0;
    for (let s = 1; s <= n; s++) {
      const i = ((back + s) % n) * 3, prev = ((back + s - 1) % n) * 3;
      const front = view[i + 2] >= 0, was = view[prev + 2] >= 0;
      if (front && !was) {
        const hit = horizon(view, prev, view, i);
        start = Math.atan2(hit[1] - cy, hit[0] - cx);
        pts = [hit, [view[i], view[i + 1]]];
        cuts.push({ a: start, enter: true, p: hit });
      } else if (front && pts) pts.push([view[i], view[i + 1]]);
      else if (!front && was && pts) {
        const hit = horizon(view, prev, view, i);
        const end = Math.atan2(hit[1] - cy, hit[0] - cx);
        pts.push(hit);
        cuts.push({ a: end, enter: false, p: hit });
        pieces.push({ start, end, pts });
        pts = null;
      }
    }
  }
  const byAngle = cuts.slice().sort((x, y) => x.a - y.a);
  const done = new Set<number>();
  for (let start = 0; start < pieces.length; start++) {
    if (done.has(start)) continue;
    let i = start;
    const p = pieces[i].pts;
    path.moveTo(p[0][0], p[0][1]);
    for (;;) {
      done.add(i);
      for (let k = 1; k < pieces[i].pts.length; k++) path.lineTo(pieces[i].pts[k][0], pieces[i].pts[k][1]);
      const end = pieces[i].end;
      const pos = byAngle.findIndex((c) => !c.enter && c.a === end);
      const next = byAngle[(pos + 1) % byAngle.length];
      path.arc(cx, cy, radius, end, next.a);
      const j = pieces.findIndex((q) => q.start === next.a);
      if (j < 0 || done.has(j)) break;
      i = j;
    }
    path.closePath();
  }
  return path;
}

function frontLine(path: Path2D, view: Float64Array) {
  let pen = false;
  for (let i = 0; i < view.length; i += 3) {
    const front = view[i + 2] >= 0;
    if (i === 0) { if (front) path.moveTo(view[0], view[1]); pen = front; continue; }
    if (pen !== front) {
      const hit = horizon(view, i - 3, view, i);
      if (front) path.moveTo(...hit); else path.lineTo(...hit);
    }
    if (front) path.lineTo(view[i], view[i + 1]);
    pen = front;
  }
}

export function atlasPainter(canvas: HTMLCanvasElement, _locale = document.documentElement?.lang || 'en') {
  const c = canvas.getContext('2d');
  if (!c) throw new Error('Canvas unavailable');
  const ctx = c;

  const hatchTile = document.createElement('canvas');
  hatchTile.width = hatchTile.height = 7;
  const ink = hatchTile.getContext('2d')!;
  ink.strokeStyle = 'rgba(18,21,31,.42)'; ink.lineWidth = .85;
  for (const offset of [-7, 0, 7]) {
    ink.beginPath(); ink.moveTo(offset - 3, 7); ink.lineTo(offset + 4, 0); ink.stroke();
  }
  const hatch = ctx.createPattern(hatchTile, 'repeat');
  hatch?.setTransform(new DOMMatrix().scale(.65));

  const waterTile = document.createElement('canvas');
  waterTile.width = waterTile.height = 4;
  const waterInk = waterTile.getContext('2d')!;
  waterInk.fillStyle = 'rgba(253,250,246,.22)';
  waterInk.beginPath(); waterInk.arc(1, 1, .38, 0, 2 * Math.PI); waterInk.fill();
  const water = ctx.createPattern(waterTile, 'repeat');

  const sea = ctx.createRadialGradient(210, 134, 6, 261, 199, 199);
  sea.addColorStop(0, '#2b3140'); sea.addColorStop(.58, '#1d222e'); sea.addColorStop(1, '#12151f');
  const earth = ctx.createLinearGradient(134, 78, 397, 365);
  earth.addColorStop(0, '#398861'); earth.addColorStop(.5, '#256849'); earth.addColorStop(1, '#184432');
  const shade = ctx.createRadialGradient(251, 186, 98, 264, 205, 174);
  shade.addColorStop(0, 'rgba(18,21,31,0)'); shade.addColorStop(.78, 'rgba(18,21,31,.16)');
  shade.addColorStop(1, 'rgba(18,21,31,.52)');

  const continents = land.map(shape), graticules = grid.map(shape), equatorialLine = shape(equator);
  let width = 0;

  // Live stochastic pool of fast, bidirectional flying packets along geodesic arcs.
  interface FlightSlot {
    corridorIdx: number;
    dir: 1 | -1;
    start: number;
    dur: number;
    wait: number;
    tail: number;
  }
  const SLOT_COUNT = 46;
  const pickFreeCorridor = (used: Set<number>) => {
    for (let tries = 0; tries < 20; tries++) {
      const idx = Math.floor(Math.random() * corridors.length);
      if (!used.has(idx)) return idx;
    }
    return Math.floor(Math.random() * corridors.length);
  };
  const spawnSlot = (now: number, used: Set<number>, stagger = false): FlightSlot => {
    const corridorIdx = pickFreeCorridor(used);
    used.add(corridorIdx);
    const arcScale = 0.72 + Math.min(1.1, corridors[corridorIdx].angle) * 0.52;
    const dur = (0.19 + Math.random() * 0.24) * arcScale; // brisk ~1.6s to 4.4s flights
    const wait = 0.03 + Math.random() * 0.22;             // random quiet pause before next flight
    const start = stagger ? now - Math.random() * (dur + wait) : now + Math.random() * 0.08;
    const dir: 1 | -1 = Math.random() < 0.5 ? 1 : -1;
    const tail = 0.20 + Math.random() * 0.16;             // delicate trailing geodesic slipstream
    return { corridorIdx, dir, start, dur, wait, tail };
  };
  let slots: FlightSlot[] | null = null;
  let lastClock: number | null = null;

  function syncSlots(clock: number): FlightSlot[] {
    if (!slots || (lastClock !== null && clock < lastClock - 0.05)) {
      const used = new Set<number>();
      slots = Array.from({ length: SLOT_COUNT }, () => spawnSlot(clock, used, true));
    } else {
      const used = new Set<number>();
      for (const s of slots) {
        if (clock < s.start + s.dur + s.wait) used.add(s.corridorIdx);
      }
      for (let i = 0; i < slots.length; i++) {
        const s = slots[i];
        if (clock >= s.start + s.dur + s.wait) {
          slots[i] = spawnSlot(clock, used, false);
        }
      }
    }
    lastClock = clock;
    return slots;
  }

  const nextRoute = (_yaw: number, _pitch: number, _after?: number, _randomize = false) => 0;

  function size(cssWidth: number) {
    const next = Math.max(1, Math.round(cssWidth * Math.min(devicePixelRatio || 1, 2)));
    if (next === width) return false;
    width = next; canvas.width = next; canvas.height = Math.round(next * 424 / 534);
    return true;
  }

  function legSegment(corridor: Corridor, fromT: number, toT: number) {
    const steps = corridor.pts.length / 3 - 1;
    const startIdx = Math.ceil(fromT * steps), endIdx = Math.floor(toT * steps);
    const midCount = Math.max(0, endIdx - startIdx + 1);
    const seg = new Float32Array((midCount + 2) * 3);
    seg.set(corridor.at(fromT), 0);
    if (midCount > 0) seg.set(corridor.pts.subarray(startIdx * 3, (endIdx + 1) * 3), 3);
    seg.set(corridor.at(toT), (midCount + 1) * 3);
    return seg;
  }

  function draw(yawRadians: number, progress: number | null, pitchRadians = homePitch, _routeIndex?: number) {
    const pitch = Math.max(-maxPitch, Math.min(maxPitch, pitchRadians));
    const cos = Math.cos(yawRadians), sin = Math.sin(yawRadians), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const xx = radius * (cos * cosRoll - sin * sp * sinRoll), xy = radius * cp * sinRoll;
    const xz = radius * (-sin * cosRoll - cos * sp * sinRoll);
    const yx = radius * (cos * sinRoll + sin * sp * cosRoll), yy = -radius * cp * cosRoll;
    const yz = radius * (-sin * sinRoll + cos * sp * cosRoll), zx = sin * cp, zz = cos * cp;

    function project(line: Shape) {
      const src = line.world, dst = line.view;
      for (let i = 0; i < src.length; i += 3) {
        const x = src[i], y = src[i + 1], z = src[i + 2];
        dst[i] = cx + xx * x + xy * y + xz * z;
        dst[i + 1] = cy + yx * x + yy * y + yz * z;
        dst[i + 2] = zx * x + sp * y + zz * z;
      }
      return dst;
    }

    function point([x, y, z]: Vec): Vec {
      return [cx + xx * x + xy * y + xz * z, cy + yx * x + yy * y + yz * z, zx * x + sp * y + zz * z];
    }

    ctx.setTransform(canvas.width / 534, 0, 0, canvas.height / 424, 0, 0);
    ctx.clearRect(0, 0, 534, 424);
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, radius + .25, 0, 2 * Math.PI); ctx.clip();

    // Ocean + archival stipple
    ctx.fillStyle = sea; ctx.fillRect(cx - 167, cy - 167, 334, 334);
    if (water) { ctx.fillStyle = water; ctx.fillRect(cx - 167, cy - 167, 334, 334); }

    // Pine-emerald continents + crisp contour coast + engraved hatch
    continents.forEach(project);
    const coast = landPath(continents);
    ctx.fillStyle = earth; ctx.fill(coast, 'evenodd');
    ctx.lineWidth = .55; ctx.strokeStyle = '#b8d7c2'; ctx.stroke(coast);
    if (hatch) { ctx.fillStyle = hatch; ctx.fill(coast, 'evenodd'); }

    // Fine graticules + gold dashed equator + sphere limb shading
    const lines = new Path2D();
    for (const line of graticules) frontLine(lines, project(line));
    ctx.strokeStyle = 'rgba(235,222,196,.30)'; ctx.lineWidth = .6; ctx.stroke(lines);
    const equatorial = new Path2D(); frontLine(equatorial, project(equatorialLine));
    ctx.setLineDash([3, 2]); ctx.strokeStyle = 'rgba(231,194,128,.78)'; ctx.lineWidth = .8; ctx.stroke(equatorial); ctx.setLineDash([]);
    ctx.fillStyle = shade; ctx.fillRect(cx - 167, cy - 167, 334, 334);
    ctx.beginPath(); ctx.arc(cx, cy, radius - .35, 0, 2 * Math.PI); ctx.strokeStyle = '#8c7752'; ctx.lineWidth = .95; ctx.stroke();

    // Whisper-thin geodesic mesh across global corridors
    const basePaths = routeBands.map(() => new Path2D());
    const fillPaths = routeBands.map(() => new Path2D());
    function addLeg(inks: Path2D[], pts: Float32Array) {
      for (const { band, xy } of visibleLeg(pts, point)) {
        const path = inks[band];
        path.moveTo(xy[0], xy[1]);
        for (let i = 2; i < xy.length; i += 2) path.lineTo(xy[i], xy[i + 1]);
      }
    }

    for (const corridor of corridors) addLeg(basePaths, corridor.pts);
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    basePaths.forEach((inkPath, band) => {
      ctx.globalAlpha = 0.12 * routeBands[band];
      ctx.strokeStyle = networkInk.line;
      ctx.lineWidth = 0.45;
      ctx.stroke(inkPath);
    });

    // Delicate cartographic hub pinpoints across ~85 global cities
    for (const h of hubs) {
      const [x, y, z] = point(h.pos);
      if (z <= 0) continue;
      const alpha = limbFade(z);
      ctx.globalAlpha = alpha * 0.18;
      ctx.fillStyle = networkInk.server;
      ctx.beginPath(); ctx.arc(x, y, 2.0, 0, 2 * Math.PI); ctx.fill();
      ctx.globalAlpha = alpha * 0.78;
      ctx.fillStyle = networkInk.marker;
      ctx.beginPath(); ctx.arc(x, y, dotRadius.hub, 0, 2 * Math.PI); ctx.fill();
    }

    // Stochastic bidirectional flying pinpoints with crisp fine-geodesic wakes
    const tips: [number, number, number][] = [];
    if (progress === null) {
      for (let i = 0; i < corridors.length; i += 6) {
        const corridor = corridors[i];
        const dir = i % 2 === 0 ? 1 : -1;
        const head = 0.25 + ((i * 0.29) % 0.6);
        const tail = Math.max(0, head - 0.26);
        const a = dir === 1 ? tail : 1 - head;
        const b = dir === 1 ? head : 1 - tail;
        addLeg(fillPaths, legSegment(corridor, a, b));
        const tipPt = point(corridor.at(dir === 1 ? b : a));
        if (tipPt[2] > 0) tips.push([tipPt[0], tipPt[1], limbFade(tipPt[2]) * 0.9]);
      }
    } else {
      const active = syncSlots(progress);
      for (const s of active) {
        const u = (progress - s.start) / s.dur;
        if (u <= 0 || u >= 1) continue;
        const corridor = corridors[s.corridorIdx];
        // Continuous flight: head crosses 0 -> 1 cleanly, trailing slipstream follows and lands smoothly.
        const headProg = clamp(u / (1 - s.tail * 0.55));
        const tailProg = clamp((u - s.tail * 0.55) / (1 - s.tail * 0.55));
        if (headProg - tailProg <= 0.006) continue;

        const segStart = s.dir === 1 ? tailProg : 1 - headProg;
        const segEnd = s.dir === 1 ? headProg : 1 - tailProg;
        addLeg(fillPaths, legSegment(corridor, segStart, segEnd));

        if (headProg < 0.995) {
          const tipT = s.dir === 1 ? headProg : 1 - headProg;
          const tip = point(corridor.at(tipT));
          if (tip[2] > 0) {
            const edgeFade = Math.min(clamp(headProg / 0.06), clamp((1 - headProg) / 0.06));
            const alpha = limbFade(tip[2]) * edgeFade;
            if (alpha > 0.03) tips.push([tip[0], tip[1], alpha]);
          }
        }
      }
    }

    fillPaths.forEach((inkPath, band) => {
      ctx.globalAlpha = 0.72 * routeBands[band];
      ctx.strokeStyle = networkInk.line;
      ctx.lineWidth = 0.95;
      ctx.stroke(inkPath);
    });

    for (const [x, y, alpha] of tips) {
      ctx.globalAlpha = alpha * 0.22;
      ctx.fillStyle = networkInk.line;
      ctx.beginPath(); ctx.arc(x, y, 2.3, 0, 2 * Math.PI); ctx.fill();
      ctx.globalAlpha = alpha * 0.95;
      ctx.fillStyle = networkInk.dot;
      ctx.beginPath(); ctx.arc(x, y, dotRadius.flight, 0, 2 * Math.PI); ctx.fill();
    }

    ctx.restore();
  }

  return { size, draw, nextRoute };
}
