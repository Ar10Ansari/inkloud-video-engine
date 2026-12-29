// Parts for a rubber-hose cartoon figure in the style of 1930s cartoons: glove, shoe, pie-cut eye, eight mouths. Canvas 2D, needs ink.js (which has hose() for arms and legs). Pixels at scale 1.
//   glove(g,x,y,angle,'open'|'fist'|'point'|'thumb'|'flat',side,scale)    wrist at x,y; fingers point along angle; side 1 or -1 = where the thumb goes
//   shoe(g,x,y,dir,rot)                                                   sole on y; dir 1 looks right, -1 left
//   eye(g,x,y,rx,ry,[lookx,looky],lid,{tilt,pupil,lidCol})                look -1..1, lid 0 open .. 1 shut
//   mouth(g,x,y,halfWidth,'smile'|'flat'|'frown'|'wobble'|'grin'|'open'|'scream'|'grit',open)    open 0..1 = how wide
// Draw your own body and join the parts with hose(g,shoulder,wrist,bend,side,width,colour) from ink.js. The reel's own character is not included on purpose: make a new one
import { C, TAU, shape, ink, curve, poly, oval, box, blobs, hose, line, brush, inside, glow, boil, hash, lerp, clamp, rng } from './ink.js';
const PAPER = '#fffaf0', SKIN = '#d9cdf8';
export function glove(g, x, y, ang, type = 'open', side = 1, s = 1) {      // wrist at x,y; fingers point along ang; side: which way the thumb goes
  g.save(); g.translate(x, y); g.rotate(ang); g.scale(s, s * -side);
  const F = {
    open: [[14, 0, 40, 0, 56], [44, 20, 82, 38, 25], [52, 2, 100, 5, 26], [46, -17, 90, -28, 24], [20, 22, 26, 60, 24]],
    fist: [[16, 0, 44, 0, 62], [52, 18, 56, 18, 26], [58, 0, 60, 0, 26], [52, -17, 56, -17, 25], [22, 18, 48, 26, 22]],
    point: [[16, 0, 42, 0, 60], [44, 16, 112, 17, 27], [54, -4, 58, -4, 25], [48, -19, 52, -19, 24], [18, 22, 40, 38, 22]],
    thumb: [[16, 0, 44, 0, 62], [56, 14, 58, 14, 25], [60, -3, 62, -3, 25], [52, -19, 54, -19, 24], [30, 20, 26, 74, 27]],
    flat: [[14, 0, 50, 0, 56], [50, 16, 104, 18, 25], [54, 0, 114, 0, 25], [50, -16, 102, -18, 24], [18, 22, 44, 48, 23]],
  }[type];
  blobs(g, F, PAPER, 8, SKIN);
  g.lineCap = 'round'; g.strokeStyle = C.ink; g.lineWidth = 4.5;
  if (type === 'open' || type === 'flat') for (const k of [-10, 2, 14]) { g.beginPath(); g.moveTo(20, k); g.lineTo(38, k * 1.15); g.stroke(); }
  else for (const k of [-9, 8]) { g.beginPath(); g.moveTo(50, k); g.quadraticCurveTo(62, k + 1, 70, k); g.stroke(); }
  ink(g, oval(-2, 0, 15, 33), PAPER, 7); g.restore();
}
export function shoe(g, x, y, dir = 1, rot = 0) {
  g.save(); g.translate(x, y); g.rotate(rot); g.scale(dir, 1);
  shape(g, [[-34, -8], [-34, -44], [-8, -58], [24, -48], [66, -42], [90, -20], [84, 0], [30, 3], [-22, 2]], C.plum, 8, { amp: .5 });
  brush(g, [[-20, -40], [2, -47], [26, -40]], 9, C.lilac); line(g, [[-32, -9], [30, -7], [86, -9]], 6, C.ink, .3); g.restore();
}
export function eye(g, x, y, rx, ry, look = [0, 0], lid = 0, o = {}) {
  const p = oval(x, y, rx, ry, o.rot || 0); ink(g, p, PAPER, 0);
  inside(g, p, q => {
    const px = x + look[0] * rx * .48, py = y + look[1] * ry * .45, r = (o.pupil || 1) * rx * .5, h = r * 1.55;
    q.fillStyle = C.ink; q.fill(oval(px, py, r, h));
    q.fillStyle = PAPER; q.beginPath(); q.moveTo(px, py + h * .05); q.lineTo(px + r * 1.6, py - h * .95); q.lineTo(px + r * 1.7, py - h * .1); q.closePath(); q.fill();      // the pie cut
    if (lid > 0) { const ly = y - ry + lid * ry * 2, t = o.tilt || 0; q.fillStyle = o.lidCol || C.brass; q.beginPath(); q.moveTo(x - rx - 9, y - ry - 20); q.lineTo(x + rx + 9, y - ry - 20); q.lineTo(x + rx + 9, ly + t * ry); q.quadraticCurveTo(x, ly + 8, x - rx - 9, ly - t * ry); q.closePath(); q.fill(); q.strokeStyle = C.ink; q.lineWidth = 7; q.stroke(); }
  });
  g.strokeStyle = C.ink; g.lineWidth = o.line || 8; g.stroke(p);
}
export function mouth(g, x, y, w, type, mo = .5) {
  const dark = '#5a1140', tongue = '#f0567f';
  if (type === 'smile') { line(g, [[x - w, y - 12], [x - w * .5, y + 13], [x, y + 21], [x + w * .5, y + 13], [x + w, y - 12]], 8); for (const k of [-1, 1]) line(g, [[x + k * (w - 9), y - 23], [x + k * (w + 9), y - 13], [x + k * (w + 5), y + 1]], 6); }
  if (type === 'flat') line(g, [[x - w * .75, y + 5], [x - w * .3, y - 3], [x + w * .2, y + 5], [x + w * .75, y - 2]], 8);
  if (type === 'frown') { line(g, [[x - w * .85, y + 16], [x - w * .4, y - 7], [x + w * .4, y - 7], [x + w * .85, y + 16]], 8); line(g, [[x - 13, y + 23], [x, y + 20], [x + 13, y + 23]], 5); }
  if (type === 'wobble') line(g, [-1, -.6, -.2, .2, .6, 1].map((k, i) => [x + k * w * .85, y + (i % 2 ? 9 : -9) * (boil.n % 2 ? 1 : -1)]), 8);
  if (type === 'grin') { const h = 26 + mo * 62, p = curve([[x - w, y - 14], [x, y - 2], [x + w, y - 14], [x + w * .72, y + h * .72], [x, y + h], [x - w * .72, y + h * .72]], true, .9); ink(g, p, dark, 8); inside(g, p, q => { q.fillStyle = tongue; q.fill(oval(x + 5, y + h, w * .55, h * .42)); q.fillStyle = PAPER; q.fill(box(x - w, y - 26, w * 2, 30 + h * .08, 4)); q.strokeStyle = C.ink; q.lineWidth = 5; q.stroke(box(x - w - 9, y - 40, w * 2 + 18, 44 + h * .08, 4)); }); g.strokeStyle = C.ink; g.lineWidth = 8; g.stroke(p); }
  if (type === 'open' || type === 'scream') { const rx = type === 'open' ? w * .5 : w, ry = type === 'open' ? 12 + mo * 44 : 40 + mo * 100, p = oval(x, y + ry * .3, rx, ry); ink(g, p, dark, 8); inside(g, p, q => { q.fillStyle = tongue; q.fill(oval(x, y + ry * 1.25, rx * .72, ry * .55)); if (type === 'scream') { q.fillStyle = PAPER; q.fill(box(x - rx, y - ry * .85, rx * 2, ry * .32, 6)); q.fillStyle = tongue; q.fill(oval(x, y - ry * .25, 9, 26)); } }); g.stroke(p); }
  if (type === 'grit') { const h = 40, p = box(x - w * .95, y - 16, w * 1.9, h, 16); ink(g, p, PAPER, 8); line(g, [[x - w * .9, y + 4], [x + w * .9, y + 4]], 5, C.ink, .5); for (let k = -2; k <= 2; k++) line(g, [[x + k * w * .36, y - 14], [x + k * w * .36, y + 22]], 5, C.ink, .4); }
}
