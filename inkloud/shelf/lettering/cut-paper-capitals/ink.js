// Ink, paint and small maths. Everything is drawn in 1080x1920 units.
export const C = { ink: '#160b48', cream: '#fff6e4', white: '#f6f9ff', brass: '#f8b83f', brassD: '#e0803a', brassL: '#ffe9a6', plum: '#6a35b4', plumD: '#43208a',
  navy: '#1b1464', deep: '#0f0a3c', violet: '#7a55d8', lilac: '#b9a6f6', cyan: '#35d0f2', sky: '#59a8f4', blue: '#2f6be0', ice: '#c9f1ff', pink: '#ee6fa8', red: '#f2543d', mag: '#a23bb5' };
export const TAU = Math.PI * 2, clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), lerp = (a, b, t) => a + (b - a) * t;
export const out3 = t => 1 - (1 - clamp(t)) ** 3, in3 = t => clamp(t) ** 3, io = t => { t = clamp(t); return t * t * (3 - 2 * t); };
export const over = t => { t = clamp(t); const s = 1.9; return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2; };      // eases in past the mark, then back
export const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
export function rng(seed) { let a = seed * 7919 + 13; return (lo = 0, hi = 1) => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return lo + (hi - lo) * (((t ^ (t >>> 14)) >>> 0) / 4294967296); }; }
export const boil = { n: 0, t: 0 };                                       // n: number of the current drawing; lines breathe with it
const wob = (pts, amp, seed = 0) => amp ? pts.map(([x, y], i) => [x + (hash(i * 3.7 + seed + (boil.n % 3) * 17) - .5) * 2 * amp, y + (hash(i * 5.3 + seed + (boil.n % 3) * 29 + 9) - .5) * 2 * amp]) : pts;

export function curve(pts, closed = true, ten = 1) {                      // smooth path through points
  const p = new Path2D(), n = pts.length, at = i => closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)];
  p.moveTo(...pts[0]);
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2), k = ten / 6;
    p.bezierCurveTo(b[0] + (c[0] - a[0]) * k, b[1] + (c[1] - a[1]) * k, c[0] - (d[0] - b[0]) * k, c[1] - (d[1] - b[1]) * k, c[0], c[1]);
  }
  if (closed) p.closePath();
  return p;
}
export function poly(pts, r = 4) {                                        // straight-cut path with slightly soft corners
  const p = new Path2D(), n = pts.length, mid = (a, b, d) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, k = Math.min(.5, d / l); return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]; };
  for (let i = 0; i < n; i++) { const a = pts[(i + n - 1) % n], b = pts[i], c = pts[(i + 1) % n], s = mid(b, a, r), e = mid(b, c, r); i ? p.lineTo(...s) : p.moveTo(...s); p.quadraticCurveTo(b[0], b[1], ...e); }
  p.closePath(); return p;
}
export const oval = (x, y, rx, ry = rx, rot = 0) => { const p = new Path2D(); p.ellipse(x, y, Math.max(.1, rx), Math.max(.1, ry), rot, 0, TAU); return p; };
export const box = (x, y, w, h, r = 10) => { const p = new Path2D(); p.roundRect(x, y, w, h, r); return p; };

// fill + ink line; the line is heavier to the lower right, as if inked by hand
export function ink(g, path, fill, line = 9, o = {}) {
  g.lineJoin = g.lineCap = 'round'; g.strokeStyle = g.fillStyle = o.ink || C.ink; g.lineWidth = line;
  if (line && !o.flat) { g.save(); g.translate(line * .28, line * .42); if (fill) g.fill(path); g.stroke(path); g.restore(); }
  if (fill) { g.fillStyle = fill; g.fill(path, o.rule || 'nonzero'); }
  if (line) g.stroke(path);
  return path;
}
export const shape = (g, pts, fill, line = 9, o = {}) => ink(g, (o.poly ? poly : curve)(wob(pts, o.amp ?? 1.1, o.seed || 0), o.poly ? o.r ?? 6 : true), fill, line, o);
export function inside(g, path, fn) { g.save(); g.clip(path); fn(g); g.restore(); }
export function glow(g, x, y, r, col, a = 1) { const q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, col); q.addColorStop(1, col.slice(0, 7) + '00'); g.save(); g.globalAlpha *= a; g.fillStyle = q; g.fillRect(x - r, y - r, 2 * r, 2 * r); g.restore(); }
export function line(g, pts, w = 6, col = C.ink, amp = .8) { g.lineCap = g.lineJoin = 'round'; g.strokeStyle = col; g.lineWidth = w; g.stroke(curve(wob(pts, amp, pts.length), false)); }
export function brush(g, pts, w, col = C.ink) {                           // pointed at both ends
  const n = pts.length, L = [], R = [];
  pts.forEach(([x, y], i) => { const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, h = w / 2 * Math.sin(Math.PI * (i + .15) / (n - .7)); L.push([x - (b[1] - a[1]) / l * h, y + (b[0] - a[0]) / l * h]); R.unshift([x + (b[1] - a[1]) / l * h, y - (b[0] - a[0]) / l * h]); });
  g.fillStyle = col; g.fill(curve([...L, ...R]));
}
// rubber hose: bend > 0 bows away from the body (side = -1 left, 1 right)
export function hosePath(a, b, bend = 0, side = 1) {
  const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1; let nx = dy / l, ny = -dx / l;
  if (Math.abs(nx) < .2 ? ny < 0 : nx * side < 0) { nx = -nx; ny = -ny; }
  const p = new Path2D(); p.moveTo(...a); p.bezierCurveTo(a[0] + dx * .2 + nx * bend * 1.3, a[1] + dy * .2 + ny * bend * 1.3, a[0] + dx * .8 + nx * bend * 1.3, a[1] + dy * .8 + ny * bend * 1.3, b[0], b[1]); return p;
}
export function hose(g, a, b, bend, side, w = 30, col = C.brass, lw = 8, hi = C.brassL) {
  const p = hosePath(a, b, bend, side); g.lineCap = 'round'; g.strokeStyle = C.ink; g.lineWidth = w + lw * 2; g.stroke(p); g.strokeStyle = col; g.lineWidth = w; g.stroke(p);
  if (hi) { g.save(); g.translate(-w * .16, -w * .18); g.strokeStyle = hi; g.globalAlpha *= .8; g.lineWidth = w * .2; g.stroke(p); g.restore(); }
}
// several parts drawn as one silhouette. part: [ax, ay, bx, by, width]
export function blobs(g, parts, fill, lw = 8, sh = null) {
  g.lineCap = 'round';
  const go = (extra, col) => { g.strokeStyle = col; for (const [ax, ay, bx, by, w] of parts) { g.lineWidth = w + extra; g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx + .01, by); g.stroke(); } };
  g.save(); g.translate(lw * .25, lw * .4); go(lw * 2, C.ink); g.restore(); go(lw * 2, C.ink); if (sh) { go(0, sh); g.save(); g.translate(-3, -4); go(-7, fill); g.restore(); } else go(0, fill);
}
const store = new Map();
export function cached(g, key, paint) {                                   // still backgrounds are painted once per size
  const cv = g.canvas, k = cv.width / 1080, id = key + cv.width; let c = store.get(id);
  if (!c) { c = new OffscreenCanvas(cv.width, cv.height); const q = c.getContext('2d'); q.scale(k, k); paint(q); store.set(id, c); }
  g.drawImage(c, 0, 0, 1080, 1920);
}
