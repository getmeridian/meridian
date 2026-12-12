// Global city coordinates and great-circle traffic corridors for the landing Atlas.
// Illustrative global connectivity only — not locations of Meridian users or servers.
export const rad = Math.PI / 180;
export type Vec = [number, number, number];

export const world = (lon: number, lat: number): Vec => {
  const c = Math.cos(lat * rad), l = (lon + 25) * rad;
  return [c * Math.sin(l), Math.sin(lat * rad), c * Math.cos(l)];
};

export interface Hub {
  id: string;
  lon: number;
  lat: number;
  pos: Vec;
}

const hub = (id: string, lon: number, lat: number): Hub => ({ id, lon, lat, pos: world(lon, lat) });

export const hubs: Hub[] = [
  // Europe
  hub('lon', -0.12, 51.51),   // London
  hub('dub', -6.26, 53.35),   // Dublin
  hub('par', 2.35, 48.86),    // Paris
  hub('ams', 4.90, 52.37),    // Amsterdam
  hub('fra', 8.68, 50.11),    // Frankfurt
  hub('ber', 13.40, 52.52),   // Berlin
  hub('zrh', 8.54, 47.37),    // Zurich
  hub('vie', 16.37, 48.21),   // Vienna
  hub('waw', 21.01, 52.23),   // Warsaw
  hub('hel', 24.94, 60.17),   // Helsinki
  hub('sto', 18.07, 59.33),   // Stockholm
  hub('osl', 10.75, 59.91),   // Oslo
  hub('rek', -21.94, 64.15),  // Reykjavik
  hub('lis', -9.14, 38.72),   // Lisbon
  hub('mad', -3.70, 40.42),   // Madrid
  hub('rom', 12.50, 41.90),   // Rome
  hub('ath', 23.73, 37.98),   // Athens
  hub('iev', 30.52, 50.45),   // Kyiv
  hub('ist', 28.98, 41.01),   // Istanbul
  // Eurasia & Central Asia
  hub('mow', 37.62, 55.75),   // Moscow
  hub('led', 30.34, 59.93),   // St. Petersburg
  hub('tbs', 44.83, 41.72),   // Tbilisi
  hub('gyd', 49.87, 40.41),   // Baku
  hub('oms', 73.37, 54.99),   // Omsk
  hub('ovb', 82.93, 55.01),   // Novosibirsk
  hub('vvo', 131.89, 43.12),  // Vladivostok
  hub('tas', 69.24, 41.30),   // Tashkent
  hub('ala', 76.89, 43.24),   // Almaty
  // Middle East & Africa
  hub('thr', 51.39, 35.69),   // Tehran
  hub('ruh', 46.68, 24.71),   // Riyadh
  hub('doh', 51.53, 25.29),   // Doha
  hub('dxb', 55.27, 25.20),   // Dubai
  hub('cai', 31.24, 30.04),   // Cairo
  hub('cmn', -7.59, 33.57),   // Casablanca
  hub('dkr', -17.44, 14.72),  // Dakar
  hub('acc', -0.19, 5.60),    // Accra
  hub('los', 3.38, 6.52),     // Lagos
  hub('add', 38.75, 9.01),    // Addis Ababa
  hub('nbo', 36.82, -1.29),   // Nairobi
  hub('jnb', 28.05, -26.20),  // Johannesburg
  hub('cpt', 18.42, -33.93),  // Cape Town
  // South, East & Southeast Asia
  hub('del', 77.21, 28.61),   // Delhi
  hub('bom', 72.88, 19.08),   // Mumbai
  hub('blr', 77.59, 12.97),   // Bengaluru
  hub('ccu', 88.36, 22.57),   // Kolkata
  hub('bkk', 100.50, 13.76),  // Bangkok
  hub('han', 105.85, 21.03),  // Hanoi
  hub('kul', 101.69, 3.14),   // Kuala Lumpur
  hub('sin', 103.82, 1.35),   // Singapore
  hub('cgk', 106.85, -6.21),  // Jakarta
  hub('mnl', 120.98, 14.60),  // Manila
  hub('hkg', 114.17, 22.32),  // Hong Kong
  hub('pek', 116.41, 39.90),  // Beijing
  hub('sha', 121.47, 31.23),  // Shanghai
  hub('tpe', 121.56, 25.03),  // Taipei
  hub('sel', 126.98, 37.57),  // Seoul
  hub('osa', 135.50, 34.69),  // Osaka
  hub('tyo', 139.69, 35.68),  // Tokyo
  // Oceania & Pacific
  hub('per', 115.86, -31.95), // Perth
  hub('mel', 144.96, -37.81), // Melbourne
  hub('syd', 151.21, -33.87), // Sydney
  hub('bne', 153.03, -27.47), // Brisbane
  hub('akl', 174.76, -36.85), // Auckland
  hub('hnl', -157.86, 21.31), // Honolulu
  // Americas
  hub('anc', -149.90, 61.22), // Anchorage
  hub('yvr', -123.12, 49.28), // Vancouver
  hub('sea', -122.33, 47.61), // Seattle
  hub('sfo', -122.42, 37.77), // San Francisco
  hub('lax', -118.24, 34.05), // Los Angeles
  hub('den', -104.99, 39.74), // Denver
  hub('dfw', -96.80, 32.78),  // Dallas
  hub('chi', -87.63, 41.88),  // Chicago
  hub('yyz', -79.38, 43.65),  // Toronto
  hub('yul', -73.57, 45.50),  // Montreal
  hub('nyc', -74.01, 40.71),  // New York
  hub('atl', -84.39, 33.75),  // Atlanta
  hub('mia', -80.19, 25.76),  // Miami
  hub('mex', -99.13, 19.43),  // Mexico City
  hub('pty', -79.52, 8.98),   // Panama City
  hub('bog', -74.07, 4.71),   // Bogota
  hub('lim', -77.04, -12.05), // Lima
  hub('for', -38.52, -3.73),  // Fortaleza
  hub('rio', -43.17, -22.91), // Rio de Janeiro
  hub('gru', -46.63, -23.55), // Sao Paulo
  hub('bue', -58.38, -34.60), // Buenos Aires
  hub('scl', -70.67, -33.45), // Santiago
];

const byId = new Map(hubs.map((h) => [h.id, h]));

const CORRIDOR_PAIRS: [string, string][] = [
  // Trans-Atlantic (North, Mid & South)
  ['nyc', 'lon'], ['nyc', 'par'], ['nyc', 'ams'], ['nyc', 'lis'], ['nyc', 'dub'],
  ['yul', 'par'], ['yul', 'lon'], ['yyz', 'lon'], ['yyz', 'fra'], ['yyz', 'rek'],
  ['chi', 'lon'], ['chi', 'fra'], ['chi', 'rek'], ['atl', 'par'], ['atl', 'ams'],
  ['mia', 'mad'], ['mia', 'lis'], ['mia', 'lon'], ['dfw', 'mad'], ['dfw', 'lon'],
  ['sfo', 'lon'], ['sfo', 'fra'], ['lax', 'lon'], ['yvr', 'rek'], ['sea', 'rek'],
  ['mex', 'mad'], ['mex', 'par'], ['pty', 'mad'], ['bog', 'mad'], ['bog', 'lis'],
  ['lim', 'mad'], ['for', 'lis'], ['rio', 'lis'], ['rio', 'par'], ['gru', 'lis'],
  ['gru', 'mad'], ['gru', 'lon'], ['bue', 'mad'], ['bue', 'rom'], ['scl', 'mad'],
  ['nyc', 'cmn'], ['gru', 'dkr'], ['rio', 'cpt'], ['gru', 'jnb'],
  // Europe & Northern Eurasia
  ['dub', 'lon'], ['lon', 'par'], ['lon', 'ams'], ['lon', 'fra'], ['lon', 'zrh'],
  ['lon', 'sto'], ['lon', 'ist'], ['par', 'mad'], ['par', 'rom'], ['par', 'zrh'],
  ['par', 'ber'], ['ams', 'ber'], ['ams', 'osl'], ['ams', 'sto'], ['ams', 'mow'],
  ['fra', 'vie'], ['fra', 'waw'], ['fra', 'rom'], ['fra', 'ath'], ['fra', 'ist'],
  ['fra', 'dxb'], ['ber', 'waw'], ['ber', 'hel'], ['ber', 'iev'], ['zrh', 'rom'],
  ['vie', 'ath'], ['vie', 'ist'], ['waw', 'iev'], ['waw', 'mow'], ['sto', 'hel'],
  ['hel', 'led'], ['led', 'mow'], ['osl', 'rek'], ['lis', 'mad'], ['mad', 'rom'],
  ['rom', 'ath'], ['rom', 'cai'], ['ath', 'cai'], ['ath', 'ist'], ['iev', 'ist'],
  ['ist', 'tbs'], ['ist', 'mow'], ['ist', 'thr'], ['ist', 'dxb'], ['ist', 'cai'],
  ['tbs', 'gyd'], ['gyd', 'tas'], ['mow', 'oms'], ['mow', 'ala'], ['mow', 'tas'],
  ['oms', 'ovb'], ['ovb', 'ala'], ['ovb', 'pek'], ['ovb', 'vvo'], ['vvo', 'tyo'],
  ['vvo', 'sel'], ['tas', 'del'], ['ala', 'pek'], ['ala', 'bkk'], ['thr', 'fra'],
  ['thr', 'dxb'], ['thr', 'gyd'], ['thr', 'del'],
  // Middle East, Africa & Indian Ocean
  ['mad', 'cmn'], ['par', 'cmn'], ['lis', 'dkr'], ['cmn', 'dkr'], ['cmn', 'cai'],
  ['dkr', 'acc'], ['acc', 'los'], ['los', 'lon'], ['los', 'par'], ['los', 'add'],
  ['los', 'jnb'], ['cai', 'ruh'], ['cai', 'dxb'], ['cai', 'add'], ['cai', 'nbo'],
  ['ruh', 'doh'], ['doh', 'dxb'], ['doh', 'bom'], ['doh', 'nbo'], ['add', 'nbo'],
  ['add', 'dxb'], ['nbo', 'jnb'], ['nbo', 'cpt'], ['jnb', 'cpt'], ['jnb', 'per'],
  ['dxb', 'del'], ['dxb', 'bom'], ['dxb', 'blr'], ['dxb', 'sin'], ['dxb', 'hkg'],
  // South, East & Southeast Asia
  ['del', 'bom'], ['del', 'ccu'], ['del', 'bkk'], ['del', 'sin'], ['bom', 'blr'],
  ['bom', 'sin'], ['blr', 'sin'], ['ccu', 'bkk'], ['bkk', 'han'], ['bkk', 'kul'],
  ['bkk', 'sin'], ['bkk', 'hkg'], ['han', 'hkg'], ['han', 'tpe'], ['kul', 'sin'],
  ['kul', 'cgk'], ['sin', 'cgk'], ['sin', 'mnl'], ['sin', 'hkg'], ['sin', 'tpe'],
  ['sin', 'per'], ['sin', 'syd'], ['sin', 'mel'], ['cgk', 'per'], ['cgk', 'syd'],
  ['mnl', 'tpe'], ['mnl', 'tyo'], ['hkg', 'sha'], ['hkg', 'pek'], ['hkg', 'tpe'],
  ['hkg', 'tyo'], ['hkg', 'syd'], ['pek', 'sha'], ['pek', 'sel'], ['pek', 'tyo'],
  ['sha', 'osa'], ['sha', 'tyo'], ['tpe', 'osa'], ['tpe', 'sel'], ['sel', 'osa'],
  ['sel', 'tyo'], ['osa', 'tyo'],
  // Oceania & Trans-Pacific
  ['per', 'mel'], ['per', 'syd'], ['mel', 'syd'], ['mel', 'akl'], ['syd', 'bne'],
  ['syd', 'akl'], ['bne', 'akl'], ['tyo', 'syd'], ['tyo', 'bne'], ['tyo', 'hnl'],
  ['tyo', 'anc'], ['tyo', 'sfo'], ['tyo', 'lax'], ['tyo', 'yvr'], ['sel', 'sea'],
  ['sel', 'sfo'], ['hkg', 'yvr'], ['hkg', 'sfo'], ['tpe', 'lax'], ['syd', 'lax'],
  ['syd', 'hnl'], ['akl', 'hnl'], ['akl', 'lax'], ['akl', 'scl'], ['hnl', 'sfo'],
  ['hnl', 'lax'], ['hnl', 'yvr'], ['anc', 'yvr'], ['anc', 'sea'],
  // Americas
  ['yvr', 'sea'], ['yvr', 'yyz'], ['sea', 'sfo'], ['sea', 'den'], ['sea', 'chi'],
  ['sfo', 'lax'], ['sfo', 'den'], ['sfo', 'dfw'], ['sfo', 'chi'], ['sfo', 'nyc'],
  ['lax', 'dfw'], ['lax', 'mex'], ['lax', 'nyc'], ['den', 'chi'], ['den', 'dfw'],
  ['chi', 'yyz'], ['chi', 'nyc'], ['chi', 'atl'], ['yyz', 'yul'], ['yyz', 'nyc'],
  ['yul', 'nyc'], ['nyc', 'atl'], ['nyc', 'mia'], ['nyc', 'bog'], ['atl', 'mia'],
  ['atl', 'dfw'], ['dfw', 'mex'], ['mia', 'mex'], ['mia', 'pty'], ['mia', 'bog'],
  ['mia', 'lim'], ['mia', 'gru'], ['mex', 'pty'], ['mex', 'bog'], ['pty', 'bog'],
  ['pty', 'lim'], ['bog', 'lim'], ['bog', 'gru'], ['lim', 'scl'], ['lim', 'gru'],
  ['for', 'rio'], ['rio', 'gru'], ['gru', 'bue'], ['gru', 'scl'], ['bue', 'scl'],
];

export const clamp = (v: number) => Math.max(0, Math.min(1, v));
export const ease = (t: number) => t * t * (3 - 2 * t);
export const limbFade = (depth: number) => ease(clamp(depth / .23));
export const routeBands = [.05, .20, .45, .78, 1];

export interface Corridor {
  from: Hub;
  to: Hub;
  pts: Float32Array;
  at: (t: number) => Vec;
  angle: number;
}

function buildCorridor(fromId: string, toId: string): Corridor {
  const from = byId.get(fromId)!;
  const to = byId.get(toId)!;
  const a = from.pos, b = to.pos;
  const angle = Math.acos(Math.max(-1, Math.min(1, a[0]*b[0] + a[1]*b[1] + a[2]*b[2])));
  const s = Math.sin(angle);
  const steps = Math.max(8, Math.ceil(angle / (2.5 * rad)));
  const at = (t: number): Vec => {
    if (s < 1e-6) return a;
    const u = Math.sin((1 - t) * angle) / s, v = Math.sin(t * angle) / s;
    return [u*a[0] + v*b[0], u*a[1] + v*b[1], u*a[2] + v*b[2]];
  };
  const pts = new Float32Array((steps + 1) * 3);
  for (let i = 0; i <= steps; i++) pts.set(at(i / steps), i * 3);
  return { from, to, pts, at, angle };
}

export const corridors: Corridor[] = CORRIDOR_PAIRS.map(([a, b]) => buildCorridor(a, b));

export const homePitch = 26 * rad, radius = 166, cx = 271, cy = 213;
export const roll = 13 * rad;
export const networkInk = {
  shadow: '#12151f',
  line: '#eec87d',
  marker: '#f6db9e',
  server: '#dfa94f',
  dot: '#fff6dc',
};
export const dotRadius = { hub: 1.05, flight: 1.15 };

export const homeView = ([x, y, z]: Vec): Vec => {
  const v = y * Math.cos(homePitch) - z * Math.sin(homePitch);
  return [
    cx + radius * (x * Math.cos(roll) + v * Math.sin(roll)),
    cy + radius * (x * Math.sin(roll) - v * Math.cos(roll)),
    y * Math.sin(homePitch) + z * Math.cos(homePitch),
  ];
};

export type ScreenLeg = { band: number; xy: number[] };

export function visibleLeg(pts: Float32Array, project: (p: Vec) => Vec): ScreenLeg[] {
  const parts: ScreenLeg[] = [];
  let a = project([pts[0], pts[1], pts[2]]);
  for (let i = 3; i < pts.length; i += 3) {
    const b = project([pts[i], pts[i + 1], pts[i + 2]]);
    const z = Math.min(a[2], b[2]);
    if (z > 0) {
      const band = Math.min(routeBands.length - 1, Math.floor(limbFade(z) * routeBands.length));
      const last = parts[parts.length - 1];
      if (last && last.band === band) last.xy.push(b[0], b[1]);
      else parts.push({ band, xy: [a[0], a[1], b[0], b[1]] });
    }
    a = b;
  }
  return parts;
}
