// studio/bridge.mjs
import { createInterface } from "node:readline";

// studio/src/engine/math.ts
var TAU = Math.PI * 2;
var clamp = (x, a, b) => x < a ? a : x > b ? b : x;
var smooth = (x) => (x = clamp(x, 0, 1), x * x * (3 - 2 * x));
var rad = (d) => d * Math.PI / 180;
var mod = (a, b) => (a % b + b) % b;
var IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1];
function rotation(x = 0, y = 0, z = 0) {
  const cx = Math.cos(x), sx = Math.sin(x), cy = Math.cos(y), sy = Math.sin(y), cz = Math.cos(z), sz = Math.sin(z);
  return [cy * cz, -cy * sz * cx + sy * sx, cy * sz * sx + sy * cx, sz, cz * cx, -cz * sx, -sy * cz, sy * sz * cx + cy * sx, -sy * sz * sx + cy * cx];
}
function mul(a, b) {
  return [
    a[0] * b[0] + a[1] * b[3] + a[2] * b[6],
    a[0] * b[1] + a[1] * b[4] + a[2] * b[7],
    a[0] * b[2] + a[1] * b[5] + a[2] * b[8],
    a[3] * b[0] + a[4] * b[3] + a[5] * b[6],
    a[3] * b[1] + a[4] * b[4] + a[5] * b[7],
    a[3] * b[2] + a[4] * b[5] + a[5] * b[8],
    a[6] * b[0] + a[7] * b[3] + a[8] * b[6],
    a[6] * b[1] + a[7] * b[4] + a[8] * b[7],
    a[6] * b[2] + a[7] * b[5] + a[8] * b[8]
  ];
}
var at = (o, m, x, y, z) => [o[0] + m[0] * x + m[1] * y + m[2] * z, o[1] + m[3] * x + m[4] * y + m[5] * z, o[2] + m[6] * x + m[7] * y + m[8] * z];
var sub3 = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
var len3 = (a) => Math.hypot(a[0], a[1], a[2]);
function track(keys, t) {
  for (let i = 0; i + 1 < keys.length; i++) {
    const a = keys[i], b = keys[i + 1];
    if (t < b[0]) {
      const w = smooth((t - a[0]) / (b[0] - a[0]));
      const out = new Array(a.length - 1);
      for (let k = 1; k < a.length; k++) out[k - 1] = a[k] + (b[k] - a[k]) * w;
      return out;
    }
  }
  return keys[keys.length - 1].slice(1);
}
var scalar = (v, t, fallback = 0) => v === void 0 ? fallback : typeof v === "number" ? v : track(v, t)[0];
function catmull(path, f) {
  const n = path.length;
  if (n < 2 || f <= path[0][0]) return [path[0][1], path[0][2], path[0][3]];
  if (f >= path[n - 1][0]) return [path[n - 1][1], path[n - 1][2], path[n - 1][3]];
  let i = 0;
  while (i + 2 < n && path[i + 1][0] <= f) i++;
  const u = (f - path[i][0]) / (path[i + 1][0] - path[i][0]);
  const q = [path[Math.max(0, i - 1)], path[i], path[i + 1], path[Math.min(n - 1, i + 2)]];
  const g = (k) => 0.5 * (2 * q[1][k] + (q[2][k] - q[0][k]) * u + (2 * q[0][k] - 5 * q[1][k] + 4 * q[2][k] - q[3][k]) * u * u + (-q[0][k] + 3 * q[1][k] - 3 * q[2][k] + q[3][k]) * u ** 3);
  return [g(1), g(2), g(3)];
}
function rng(seed) {
  let s = (Math.imul(seed | 0, 2654435761) ^ 1540483477) >>> 0;
  const next = () => {
    s = s + 1831565813 >>> 0;
    let t = Math.imul(s ^ s >>> 15, 1 | s);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
  next();
  return {
    next,
    uniform: (a, b) => a + (b - a) * next(),
    normal: () => Math.sqrt(-2 * Math.log(1 - next() * 0.999999)) * Math.cos(TAU * next()),
    int: (a, b) => Math.floor(a + (b - a) * next())
  };
}

// studio/src/engine/creatures.ts
var { sin, cos, PI, abs, max, min, hypot, atan2 } = Math;
var R = rotation;
var Rig = class {
  constructor(p, o, M, s) {
    this.p = p;
    this.o = o;
    this.M = M;
    this.s = s;
  }
  p;
  o;
  M;
  s;
  at(o, M, x, y, z) {
    const s = this.s;
    return at(o, M, x * s, y * s, z * s);
  }
  box(o, M, x, y, z, hx, hy, hz, c, emit = 0, gloss = 0) {
    const s = this.s;
    this.p.plain(at(o, M, x * s, y * s, z * s), hx * s, hy * s, hz * s, M, c[0], c[1], c[2], emit, gloss, 0.7);
  }
};
function heading(d, f, bank = 0) {
  const a = d.at ?? [0, 6, -10];
  const path = d.path ?? [[0, a[0], a[1], a[2]]];
  const p = catmull(path, f), v = sub3(catmull(path, f + 1), catmull(path, f - 1));
  if (len3(v) < 1e-4) return [p, R(0, rad(d.yaw ?? 0))];
  const w = sub3(catmull(path, f + 4), catmull(path, f + 2));
  const yaw = atan2(v[0], v[2]);
  const turn = len3(w) > 1e-4 ? mod(atan2(w[0], w[2]) - yaw + PI, TAU) - PI : 0;
  return [p, mul(mul(R(0, yaw), R(-atan2(v[1], hypot(v[0], v[2])))), R(0, 0, clamp(-turn * bank, -0.7, 0.7)))];
}
var start = (d, f, p, bank = 0) => {
  const [o, M] = heading(d, f, bank);
  return new Rig(p, o, M, d.scale ?? 1);
};
var time = (d, f, fps) => f / fps * (d.rate ?? 1) + (d.phase ?? 0);
var lift = (o, y) => [o[0], o[1] + y, o[2]];
var dragon = (d, f, fps, p) => {
  const t = time(d, f, fps), s = d.scale ?? 1, rear = rad(d.pitch ?? 0);
  const [o0, M0] = heading(d, f, 3.5), M = mul(M0, R(-rear)), crane = (rear + rad(d.gaze ?? (rear ? 18 : 0))) / 6;
  const hide = d.color ?? [0.08, 0.062, 0.112], belly = d.belly ?? [0.27, 0.22, 0.34], skin = d.membrane ?? [0.27, 0.075, 0.36], eye = d.glow ?? [1, 0.18, 1.35], roar = scalar(d.roar, f);
  const flap = TAU * t * 1.05, r = new Rig(p, o0, M, s), o = at(o0, M, 0, 0.32 * sin(flap - 1.2) * s, 0);
  r.box(o, M, 0, 0, 0, 1.05, 0.92, 2.1, hide, 0, 0.05);
  r.box(o, M, 0, -0.72, 0.1, 0.8, 0.36, 1.9, belly);
  r.box(o, M, 0, 0.05, 2, 0.8, 0.72, 0.55, hide);
  for (let i = 0; i < 5; i++) r.box(o, M, 0, 1.02, 1.6 - 0.85 * i, 0.09, 0.34 - 0.02 * i, 0.24, belly);
  for (const x of [-1, 1])
    for (const z of [1.2, -1.3]) {
      const A2 = mul(M, R(0.9 + 0.12 * sin(flap + z))), q2 = r.at(o, M, x * 0.72, -0.7, z), B = mul(A2, R(-1.5)), k = r.at(q2, A2, 0, -1, 0);
      r.box(q2, A2, 0, -0.5, 0, 0.26, 0.62, 0.3, hide);
      r.box(k, B, 0, -0.42, 0, 0.2, 0.5, 0.2, hide);
      r.box(k, B, 0, -0.92, 0.16, 0.26, 0.12, 0.36, belly);
    }
  let q = r.at(o, M, 0, 0.3, 2.3), A = mul(M, R(-0.36));
  for (let i = 0; i < 6; i++) {
    A = mul(A, R(crane + 0.085 * sin(flap * 0.5 - i * 0.6) + (i > 2 ? 0.12 : -0.02), 0.06 * sin(t * 1.7 - i * 0.5)));
    r.box(q, A, 0, 0, 0.38, 0.46 - 0.03 * i, 0.44 - 0.03 * i, 0.46, hide);
    r.box(q, A, 0, 0.52 - 0.03 * i, 0.38, 0.07, 0.2, 0.16, belly);
    q = r.at(q, A, 0, 0, 0.74);
  }
  A = mul(A, R(0.12));
  r.box(q, A, 0, 0.08, 0.5, 0.58, 0.42, 0.66, hide);
  r.box(q, A, 0, 0.02, 1.5, 0.4, 0.24, 0.56, hide);
  r.box(q, A, 0, 0.3, 1.75, 0.3, 0.1, 0.2, hide);
  const J = mul(A, R(0.1 + 0.55 * roar));
  r.box(r.at(q, A, 0, -0.3, 0.5), J, 0, -0.05, 0.75, 0.38, 0.12, 0.82, belly);
  if (roar > 0.05) r.box(q, A, 0, -0.18, 1.1, 0.26, 0.1, 0.5, eye, 7 * roar);
  for (const x of [-1, 1]) {
    r.box(q, A, x * 0.5, 0.22, 0.86, 0.11, 0.1, 0.2, eye, 8);
    r.box(r.at(q, A, x * 0.36, 0.42, 0.05), mul(A, R(-0.55, 0, -x * 0.16)), 0, 0.42, 0, 0.11, 0.5, 0.12, belly);
  }
  q = r.at(o, M, 0, 0.1, -2);
  A = mul(M, R(0, PI));
  for (let i = 0; i < 11; i++) {
    A = mul(A, R(0.05 * sin(flap * 0.5 - i * 0.55) + 0.012 - rear * 0.05, 0.13 * sin(t * 1.5 - i * 0.5)));
    const w = 0.62 * (1 - i / 12.5);
    r.box(q, A, 0, 0, 0.4, w, w * 0.85, 0.47, hide);
    r.box(q, A, 0, w * 0.85 + 0.12, 0.4, 0.06, 0.18, 0.16, belly);
    q = r.at(q, A, 0, 0, 0.78);
  }
  r.box(q, A, 0, 0, 0.3, 0.62, 0.07, 0.5, belly);
  for (const x of [-1, 1]) {
    const a1 = 0.52 * sin(flap) + 0.12, a2 = -0.55 * sin(flap - 0.95) - 0.22, a3 = -0.4 * sin(flap - 1.7) - 0.15;
    q = r.at(o, M, x * 0.95, 0.62, 1);
    A = mul(M, R(0, x * 0.1, x * a1));
    for (const [i, L, ch, an] of [[0, 3.5, 3.7, a2], [1, 3.6, 3.3, a3], [2, 2.9, 2.3, 0]]) {
      r.box(q, A, x * L / 2, 0, 0, L / 2, 0.17 - 0.03 * i, 0.2 - 0.03 * i, hide);
      r.box(q, A, x * L / 2, -0.03, -ch / 2, L / 2, 0.035, ch / 2, skin, 0.05);
      r.box(q, A, x * L, -0.02, -ch * 0.46, 0.07, 0.07, ch * 0.5, belly);
      q = r.at(q, A, x * L, 0, 0);
      A = mul(A, R(0, x * 0.09, x * an));
    }
  }
};
var whale = (d, f, fps, p) => {
  const t = f / fps, r = start(d, f, p, 1.2), M = r.M, back = d.color ?? [0.06, 0.125, 0.235], belly = [0.66, 0.72, 0.78], moss = [0.1, 0.24, 0.05];
  let q = r.at(r.o, M, 0, 0, 7.4), A = mul(M, R(0, PI));
  [1.7, 2.5, 3, 3.1, 2.8, 2.2, 1.5, 0.95, 0.6].forEach((w, i) => {
    A = mul(A, R(0.034 * sin(t * 1.5 - i * 0.55)));
    r.box(q, A, 0, 0, 1, w, w * 0.78, 1.1, back, 0, 0.03);
    r.box(q, A, 0, -w * 0.62, 1, w * 0.86, w * 0.34, 1.08, belly);
    for (const k of [-0.5, 0, 0.5]) r.box(q, A, k * w, -w * 0.98, 1, 0.09, 0.06, 1, back);
    if (i >= 1 && i <= 5) {
      r.box(q, A, 0, w * 0.82, 1, w * 0.72, 0.22, 1.06, moss);
      const k = rng(i + 3);
      for (let j = 0; j < 3; j++) {
        const x = k.uniform(-w * 0.5, w * 0.5), z = k.uniform(0.2, 1.8), h = k.uniform(0.5, 1.5);
        r.box(q, A, x, w * 0.95 + h / 2, z, 0.13, h / 2, 0.13, [0.16, 0.09, 0.05]);
        r.box(q, A, x, w * 0.95 + h + 0.35, z, 0.62, 0.5, 0.62, (i + j) % 2 ? [0.95, 0.42, 0.62] : [0.85, 0.5, 0.08]);
      }
    }
    if (i === 1)
      for (const x of [-1, 1]) {
        r.box(q, A, -x * w, -0.35, 0.9, 0.08, 0.17, 0.2, [0.9, 0.95, 1], 1.2);
        const F = mul(A, R(0, x * 0.35, -x * (0.38 + 0.24 * sin(t * 1.5)))), b = r.at(q, A, x * w * 0.9, -w * 0.45, 2.4);
        r.box(b, F, x * 1.9, 0, 0.5, 1.9, 0.14, 0.85, back);
        r.box(b, F, x * 4.3, 0, 0.95, 0.9, 0.11, 0.6, back);
      }
    q = r.at(q, A, 0, 0, 2);
  });
  for (const x of [-1, 1]) r.box(q, mul(A, R(0, -x * 0.45)), x * 1.7, 0, 0.7, 1.7, 0.13, 0.8, back);
};
var crystal = (d, f, fps, p) => {
  const t = f / fps + (d.phase ?? 0), r = start(d, f, p), o = lift(r.o, 0.28 * sin(t * 2) * r.s);
  const A = mul(mul(R(0, t * 1.6), R(0.955)), R(0, 0.785)), B = mul(mul(R(0, -t * 2.3), R(0, 0, 0.955)), R(0, 0.785)), frame = [0.55, 0.6, 0.72];
  r.box(o, B, 0, 0, 0, 0.34, 0.34, 0.34, d.color ?? [1, 0.3, 1.1], d.power ?? 8);
  for (let i = 0; i < 3; i++)
    for (const u of [-1, 1])
      for (const v of [-1, 1]) {
        const c = [0, 0, 0], h = [0.055, 0.055, 0.055];
        c[(i + 1) % 3] = u * 0.78;
        c[(i + 2) % 3] = v * 0.78;
        h[i] = 0.83;
        r.box(o, A, c[0], c[1], c[2], h[0], h[1], h[2], frame, 0.25, 0.3);
      }
};
var jelly = (d, f, fps, p) => {
  const t = f / fps + (d.phase ?? 0), r = start(d, f, p), c = d.color ?? [0.2, 0.85, 1], k = 0.5 + 0.5 * sin(t * 2.3), M = R(0, t * 0.25), o = lift(r.o, 0.5 * sin(t * 1.15) * r.s);
  const tint = (g) => c.map((v) => v * g);
  [[1, 0.16], [0.92, 0.2], [0.74, 0.2], [0.46, 0.16]].forEach(([w, h], i) => {
    w *= 1 + 0.13 * (k - 0.5) * (2 - i * 0.6);
    r.box(o, M, 0, 0.22 * i + 0.05 * k, 0, w, h, w, tint(0.3 + 0.08 * i), 0.9);
  });
  r.box(o, M, 0, -0.02, 0, 0.45, 0.12, 0.45, c, 5);
  for (let j = 0; j < 7; j++) {
    const a = j * 0.898;
    let q = r.at(o, M, 0.68 * cos(a), -0.1, 0.68 * sin(a)), A = M;
    for (let n = 0; n < 5; n++) {
      A = mul(A, R(0.2 * sin(t * 2.1 - n * 0.8 + j), 0, 0.2 * cos(t * 1.8 - n * 0.7 + j)));
      r.box(q, A, 0, -0.24, 0, 0.055, 0.25, 0.055, tint(0.8 - 0.1 * n), 1.2 - 0.18 * n);
      q = r.at(q, A, 0, -0.46, 0);
    }
  }
};
var car = (d, f, fps, p) => {
  const r = start(d, f, p, 2), M = r.M, c = d.color ?? [0.05, 0.05, 0.07], n = d.neon ?? [0.05, 0.9, 1.1], o = lift(r.o, 0.06 * sin(f / fps * 3 + (d.phase ?? 0)));
  r.box(o, M, 0, 0, 0, 0.95, 0.24, 2.1, c, 0, 0.25);
  r.box(o, M, 0, 0.38, -0.25, 0.74, 0.22, 1.05, [0.02, 0.03, 0.05], 0, 0.45);
  r.box(o, M, 0, -0.28, 0, 0.8, 0.05, 1.8, n, 5);
  r.box(o, M, 0, 0.05, 2.1, 0.8, 0.07, 0.05, [1, 0.95, 0.85], 12);
  r.box(o, M, 0, 0.05, -2.1, 0.85, 0.06, 0.05, [1, 0.05, 0.05], 10);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 1.02, -0.05, -1.2, 0.14, 0.2, 0.6, c, 0, 0.2);
    r.box(o, M, x * 1.02, -0.05, -1.85, 0.1, 0.14, 0.08, n, 9);
  }
};
var golem = (d, f, fps, p) => {
  const t = f / fps, r = start(d, f, p), M = r.M, c = d.color ?? [0.09, 0.085, 0.1], e = d.glow ?? [1, 0.32, 0.04], w = (d.path?.length ?? 0) > 1 ? sin(t * 2.6) : 0.12 * sin(t * 1.5), o = lift(r.o, (2.5 + 0.08 * abs(w)) * r.s), up = scalar(d.raise, f);
  r.box(o, M, 0, 1.1, 0, 1.25, 0.95, 0.75, c);
  r.box(o, M, 0, 1.15, 0.7, 0.42, 0.42, 0.1, e, 5);
  r.box(o, M, 0, -0.1, 0, 0.75, 0.45, 0.55, c);
  r.box(o, M, 0, 2.35, 0.25, 0.5, 0.42, 0.48, c);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 0.22, 2.4, 0.72, 0.12, 0.08, 0.05, e, 8);
    const A = mul(M, R(x * w * 0.55 - up * 2.6, 0, x * 0.1));
    let q = r.at(o, M, x * 1.65, 1.75, 0);
    r.box(q, A, 0, -0.6, 0, 0.38, 0.72, 0.4, c);
    r.box(q, A, 0, -1.75, 0.08, 0.5, 0.62, 0.52, c);
    r.box(q, A, 0, -1.2, 0.05, 0.42, 0.07, 0.44, e, 4);
    const B = mul(M, R(-x * w * 0.5));
    q = r.at(o, M, x * 0.5, -0.4, 0);
    r.box(q, B, 0, -0.95, 0, 0.4, 1, 0.45, c);
    r.box(q, B, 0, -1.95, 0.12, 0.48, 0.18, 0.6, c);
  }
};
var shard_ring = (d, f, fps, p) => {
  const t = f / fps, s = d.scale ?? 1, [o] = heading(d, f), n = d.count ?? 14, rr = d.radius ?? 3, k = scalar(d.spread, f, 1);
  if (k < 0.01) return;
  for (let i = 0; i < n; i++) {
    const q = rng(i * 7 + (d.seed ?? 0) + 11), a = i * TAU / n + t * (d.spin ?? 0.8), h = q.uniform(-0.8, 0.8) * (d.height ?? 1.4), w = q.uniform(0.1, 0.3) * s * min(1, k * 2);
    const A = R(q.uniform(0, 6) + t * q.uniform(0.5, 2), q.uniform(0, 6) + t), c = i % 3 ? d.color ?? [0.05, 0.045, 0.06] : d.glow ?? [0.7, 0.2, 1.3];
    p.plain([o[0] + cos(a) * rr * k * s, o[1] + (h + 0.2 * sin(t * 2 + i)) * s, o[2] + sin(a) * rr * k * s], w, w * 1.4, w, A, c[0], c[1], c[2], i % 3 ? 0 : 2.4, 0.1, 0.7);
  }
};
function limb(r, q, A, B, a, b, w, c, foot, emit = 0) {
  r.box(q, A, 0, -a / 2, 0, w, a / 2 + w * 0.4, w * 1.1, c);
  const k = r.at(q, A, 0, -a, 0);
  r.box(k, B, 0, -b / 2, 0, w * 0.8, b / 2, w * 0.85, c);
  if (foot) r.box(k, B, 0, -b, w * 0.4, w * 1.05, w * 0.45, w * 1.5, foot, emit);
  return r.at(k, B, 0, -b, 0);
}
var phoenix = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p, 3), M = r.M, flap = t * 6.2, a = d.color ?? [1, 0.3, 0.04], b = d.glow ?? [1, 0.72, 0.18], o = r.at(r.o, M, 0, 0.18 * sin(flap - 1.3), 0);
  r.box(o, M, 0, 0, 0, 0.42, 0.4, 0.85, a, 1.1);
  r.box(o, M, 0, -0.24, 0.1, 0.3, 0.2, 0.7, b, 2.2);
  let q = r.at(o, M, 0, 0.18, 0.8), A = mul(M, R(-0.55));
  for (let i = 0; i < 3; i++) {
    A = mul(A, R(0.16 + 0.05 * sin(t * 2 - i)));
    r.box(q, A, 0, 0, 0.2, 0.2 - 0.02 * i, 0.2 - 0.02 * i, 0.26, a, 1.2);
    q = r.at(q, A, 0, 0, 0.4);
  }
  r.box(q, A, 0, 0.05, 0.2, 0.25, 0.24, 0.32, a, 1.2);
  r.box(q, A, 0, -0.02, 0.62, 0.09, 0.09, 0.2, b, 1);
  for (let i = 0; i < 3; i++) r.box(q, mul(A, R(-0.7 - i * 0.35)), 0, 0.42, 0, 0.05, 0.26, 0.09, b, 4);
  for (const x of [-1, 1]) {
    r.box(q, A, x * 0.24, 0.12, 0.3, 0.05, 0.06, 0.07, [1, 1, 0.9], 9);
    let k = r.at(o, M, x * 0.36, 0.22, 0.35), W = mul(M, R(0, x * 0.12, x * (0.62 * sin(flap) + 0.1)));
    for (const [i, L, ch, an] of [[0, 1.15, 1.25, -0.5 * sin(flap - 0.9) - 0.12], [1, 1.25, 1.1, -0.42 * sin(flap - 1.6) - 0.1], [2, 1.05, 0.75, 0]]) {
      r.box(k, W, x * L / 2, 0, 0, L / 2, 0.1 - 0.02 * i, 0.13, a, 1.3);
      for (let j = 0; j < 4; j++) r.box(k, W, x * L * (j + 0.5) * 0.25, -0.03, -ch * (0.52 + 0.06 * (j % 2)), L * 0.11, 0.03, ch * 0.52, j % 2 ? b : a, j % 2 ? 2.8 : 1.6);
      k = r.at(k, W, x * L, 0, 0);
      W = mul(W, R(0, x * 0.13, x * an));
    }
  }
  for (const x of [-0.7, 0, 0.7]) {
    let k = r.at(o, M, x * 0.3, 0, -0.8), T = mul(M, R(0, PI + x * 0.25));
    for (let i = 0; i < 7; i++) {
      T = mul(T, R(0.07 * sin(t * 3 - i * 0.6 + x) + 0.03, 0.08 * sin(t * 2.2 - i * 0.5 + x * 2)));
      r.box(k, T, 0, 0, 0.26, 0.13 - 0.012 * i, 0.03, 0.28, i % 2 ? b : a, 1.6 + 0.3 * i);
      k = r.at(k, T, 0, 0, 0.5);
    }
    r.box(k, T, 0, 0, 0.12, 0.17, 0.04, 0.2, b, 5);
  }
};
var serpent = (d, f, fps, p) => {
  const s = d.scale ?? 1, n = d.count ?? 22, a = d.at ?? [0, 0, -14], rr = d.radius ?? 7, hide = d.color ?? [0.3, 0.17, 0.09], belly = d.belly ?? [0.6, 0.42, 0.24], eye = d.glow ?? [1, 0.35, 0.05], t = time(d, f, fps), yaw = rad(d.yaw ?? 0), open = scalar(d.roar, f, 0.4 + 0.3 * sin(t * 3)), r = new Rig(p, [0, 0, 0], IDENTITY, s);
  const pos = (g) => {
    if (d.path && d.path.length > 1) return catmull(d.path, g);
    const u = g / fps * (d.rate ?? 1) * 0.62 + (d.phase ?? 0), k = cos(u) * rr;
    return [a[0] + cos(yaw) * k + sin(u * 0.5) * 1.5, a[1] + sin(u) * rr * 0.95 - 0.5, a[2] - sin(yaw) * k];
  };
  const lag = 1.05 * s * fps / (0.62 * rr * (d.rate ?? 1)) / 1;
  for (let i = n - 1; i >= 0; i--) {
    const g = f - i * (d.path ? 2.2 * s : lag), c = pos(g), v = sub3(pos(g + 0.7), pos(g - 0.7));
    const M = len3(v) < 1e-4 ? R(0, yaw) : mul(R(0, atan2(v[0], v[2])), R(-atan2(v[1], hypot(v[0], v[2])))), w = (i ? 1.02 : 1.12) * min(1, 0.45 + (n - i) * 0.09);
    r.box(c, M, 0, 0, 0, w, w, 0.62, hide, 0, 0.04);
    r.box(c, M, 0, -w * 0.72, 0, w * 0.7, w * 0.36, 0.6, belly);
    if (i % 2 === 0) for (const x of [-1, 0, 1]) r.box(c, M, x * w * 0.75, w + 0.18, -0.1, 0.1, 0.32, 0.16, belly);
    if (!i) {
      r.box(c, M, 0, 0.1, 0.85, 0.95, 0.75, 0.4, hide);
      for (const [x, y] of [[0, 1], [0, -1], [1, 0], [-1, 0]]) {
        const J = mul(M, R(-y * (0.25 + 0.6 * open), x * (0.25 + 0.6 * open))), k = r.at(c, M, x * 0.6, y * 0.6, 1.1);
        r.box(k, J, 0, 0, 0.55, x ? 0.18 : 0.55, x ? 0.55 : 0.18, 0.6, hide);
        for (const z of [0.35, 0.75, 1.1]) r.box(k, J, -x * 0.25, -y * 0.25, z, 0.07, 0.07, 0.07, [0.9, 0.86, 0.72]);
      }
      r.box(c, M, 0, 0, 1.2, 0.42, 0.42, 0.12, eye, 5 + 3 * open);
      for (const x of [-1, 1]) r.box(c, M, x * 0.9, 0.62, 0.7, 0.14, 0.13, 0.16, eye, 7);
    }
  }
};
var spider = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = r.M, c = d.color ?? [0.045, 0.035, 0.05], e = d.glow ?? [1, 0.05, 0.03], walk = (d.path?.length ?? 0) > 1 ? 1 : 0.15, o = lift(r.o, (1.05 + 0.06 * sin(t * 9) * walk) * r.s);
  r.box(o, M, 0, 0, 0.1, 0.5, 0.36, 0.55, c);
  r.box(o, M, 0, 0.32, -1.15, 0.82, 0.68, 0.85, c, 0, 0.12);
  r.box(o, M, 0, 0.9, -1.2, 0.25, 0.16, 0.5, e, 1.4);
  r.box(o, M, 0, 0.02, 0.85, 0.4, 0.32, 0.32, c);
  for (const [x, y, w] of [[0.13, 0.16, 0.08], [0.3, 0.2, 0.06], [0.12, 0, 0.05]]) for (const k of [-1, 1]) r.box(o, M, k * x, y, 1.18, w, w, 0.03, e, 9);
  for (const k of [-1, 1]) r.box(o, mul(M, R(0.35 + 0.1 * sin(t * 6))), k * 0.16, -0.42, 0.9, 0.07, 0.24, 0.07, [0.4, 0.36, 0.32]);
  for (let i = 0; i < 8; i++) {
    const x = i % 2 ? 1 : -1, j = i >> 1, ph = t * 9 + j * PI + (x > 0 ? PI / 2 : 0), yaw = (j - 1.5) * 0.5 + 0.2 * sin(ph) * walk, up = 0.95 + 0.25 * max(0, cos(ph)) * walk;
    const Y = mul(M, R(0, -x * yaw)), A = mul(Y, R(0, 0, x * up)), q = r.at(o, M, x * 0.42, 0.02, 0.45 - j * 0.28), k = r.at(q, A, x * 1.25, 0, 0), B = mul(Y, R(0, 0, -x * 1.12));
    r.box(q, A, x * 0.62, 0, 0, 0.66, 0.09, 0.09, c);
    r.box(k, B, x * 0.95, 0, 0, 1, 0.065, 0.065, c);
    r.box(k, B, x * 0.05, 0.02, 0, 0.1, 0.1, 0.1, e, 1.2);
  }
};
function beast(d, f, fps, p, o) {
  const t = time(d, f, fps), r = start(d, f, p), M = r.M, move = (d.path?.length ?? 0) > 1, w = move ? sin(t * 9) : 0, c = d.color ?? o.hide, e = d.glow ?? o.glow, L = o.leg, b = lift(r.o, (L * 1.9 + (move ? 0.1 * abs(cos(t * 9)) : 0.02 * sin(t * 2))) * r.s), B = move ? mul(M, R(0.05 * sin(t * 9 + 1))) : M;
  r.box(b, B, 0, 0.1, 0, 0.42, 0.42, 1, c, 0, 0.03);
  r.box(b, B, 0, 0.16, 0.62, 0.47, 0.5, 0.42, c);
  for (const [z, s] of [[0.78, 1], [-0.8, -1]]) for (const x of [-1, 1]) {
    const k = w * s * x * (move ? 0.62 : 0), A2 = mul(B, R(k)), bend = max(0, -k) * 0.9 + 0.12;
    limb(r, r.at(b, B, x * 0.27, -0.15, z), A2, mul(A2, R(s > 0 ? bend : -0.1 + bend)), L, L * 0.95, 0.14, c, o.fire ? e : c, o.fire ? 4 : 0);
  }
  let q = r.at(b, B, 0, 0.42, 0.9), A = mul(B, R(-0.75 + (move ? 0.08 * sin(t * 9) : 0.05 * sin(t * 1.4))));
  r.box(q, A, 0, 0, o.neck / 2, 0.24, 0.27, o.neck / 2 + 0.15, c);
  for (let i = 0; i < 4; i++) r.box(q, A, 0, 0.34 + 0.04 * sin(t * 8 - i), i * o.neck * 0.27, 0.08, 0.2, 0.14, o.mane, o.fire ? 4 : 0);
  q = r.at(q, A, 0, 0, o.neck);
  A = mul(A, R(0.72));
  r.box(q, A, 0, 0.06, 0.22, 0.27, 0.25, 0.34, c);
  r.box(q, A, 0, -0.04, 0.68, 0.16, 0.15, 0.26, c);
  r.box(q, A, 0, -0.02, 0.95, 0.08, 0.07, 0.03, [0.02, 0.02, 0.02]);
  for (const x of [-1, 1]) {
    r.box(q, A, x * 0.17, 0.4, 0.05, 0.08, 0.17, 0.06, c);
    r.box(q, A, x * 0.27, 0.13, 0.34, 0.03, 0.06, 0.08, e, 7);
    if (o.antlers) {
      const H = mul(A, R(-0.35, 0, -x * 0.5)), k = r.at(q, A, x * 0.14, 0.36, 0.05);
      r.box(k, H, 0, 0.6, 0, 0.05, 0.62, 0.05, o.mane, 0.8);
      for (const [y, z] of [[0.45, 0.24], [0.8, -0.2], [1.1, 0.2]]) r.box(k, mul(H, R(z > 0 ? 0.8 : -0.8)), 0, y * 0.72 + 0.2, z * 1.4, 0.04, 0.26, 0.04, o.mane, 0.8);
    }
  }
  q = r.at(b, B, 0, 0.35, -1);
  A = mul(B, R(0, PI));
  for (let i = 0; i < 4; i++) {
    A = mul(A, R(-0.05 + 0.1 * sin(t * 4 - i), 0.16 * sin(t * 3.4 - i * 0.7)));
    r.box(q, A, 0, 0, o.tail / 2, 0.12 - 0.012 * i, 0.12, o.tail / 2 + 0.04, o.fire ? o.mane : c, o.fire ? 3 : 0);
    q = r.at(q, A, 0, 0, o.tail);
  }
}
var ghost = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = mul(r.M, R(0.08 * sin(t * 1.3), 0, 0.08 * sin(t * 1.7))), c = d.color ?? [0.62, 0.85, 0.92], o = lift(r.o, (1.5 + 0.2 * sin(t * 1.9)) * r.s), g = 0.55;
  r.box(o, M, 0, 1, 0, 0.48, 0.5, 0.46, c, g);
  r.box(o, M, 0, 0.3, 0, 0.55, 0.4, 0.45, c, g);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 0.2, 1.05, 0.47, 0.1, 0.14, 0.03, [0.01, 0.02, 0.04]);
    r.box(o, M, x * 0.2, 1.03, 0.5, 0.04, 0.05, 0.02, d.glow ?? [0.3, 1.1, 1.2], 7);
    r.box(r.at(o, M, x * 0.5, 0.45, 0.1), mul(M, R(-1.1 + 0.25 * sin(t * 2.2 + x), 0, x * 0.3)), 0, -0.34, 0, 0.12, 0.4, 0.12, c, g);
  }
  r.box(o, M, 0, 0.76, 0.47, 0.09, 0.12, 0.03, [0.01, 0.02, 0.04]);
  for (let i = 0; i < 7; i++) {
    const a = i * TAU / 7, A = mul(M, R(0.25 * sin(t * 2.6 + i), 0, 0.25 * cos(t * 2.3 + i * 2)));
    r.box(r.at(o, M, 0.36 * cos(a), -0.05, 0.3 * sin(a)), A, 0, -0.35 - 0.1 * (i % 3), 0, 0.15, 0.42 + 0.1 * (i % 3), 0.13, c, g * 0.8);
  }
};
var mech = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = r.M, c = d.color ?? [0.1, 0.115, 0.13], tr = d.belly ?? [0.62, 0.05, 0.04], e = d.glow ?? [0.1, 0.85, 1.1], walk = (d.path?.length ?? 0) > 1, w = walk ? sin(t * 3.4) : 0.04 * sin(t), o = lift(r.o, (4.1 - 0.16 * abs(w)) * r.s), aim = mul(M, R(-0.05, 0.12 * sin(t * 0.9)));
  r.box(o, M, 0, 0, 0, 0.95, 0.4, 0.7, c, 0, 0.12);
  r.box(o, aim, 0, 1.25, 0, 1.3, 0.85, 1, c, 0, 0.12);
  r.box(o, aim, 0, 1.45, 0.95, 0.75, 0.45, 0.3, tr, 0, 0.2);
  r.box(o, aim, 0, 1.5, 1.24, 0.5, 0.16, 0.05, e, 7);
  r.box(o, aim, 0, 2.2, -0.35, 0.8, 0.22, 0.55, c);
  for (const x of [-1, 1]) {
    r.box(o, aim, x * 1.62, 1.6, 0, 0.36, 0.52, 0.62, tr, 0, 0.2);
    r.box(o, aim, x * 1.7, 0.95, 0.65, 0.24, 0.24, 0.95, c, 0, 0.25);
    for (const k2 of [-1, 1]) r.box(o, aim, x * 1.7 + k2 * 0.12, 0.95, 1.85, 0.07, 0.07, 0.4, [0.03, 0.03, 0.035], 0, 0.4);
    r.box(o, aim, x * 0.55, 2.62, -0.4, 0.3, 0.24, 0.5, c);
    for (let i = 0; i < 4; i++) r.box(o, aim, x * 0.55 + (i % 2 ? 0.13 : -0.13), 2.62 + (i > 1 ? 0.1 : -0.1), 0.12, 0.08, 0.07, 0.04, [1, 0.35, 0.05], 3);
    const k = x * w * 0.5, A = mul(M, R(-0.42 + k)), B = mul(M, R(0.38 + k * 0.4 + max(0, -k) * 0.8)), q = r.at(o, M, x * 0.85, -0.1, 0);
    r.box(q, A, 0, -0.9, 0, 0.4, 1, 0.5, c, 0, 0.1);
    r.box(q, A, x * 0.4, -0.7, 0, 0.06, 0.55, 0.3, tr);
    const n = r.at(q, A, 0, -1.85, 0);
    r.box(n, B, 0, -0.85, 0, 0.32, 0.95, 0.4, c, 0, 0.1);
    r.box(n, B, 0, 0.05, 0.2, 0.36, 0.26, 0.3, e, 1.2);
    r.box(r.at(n, B, 0, -1.8, 0), M, 0, -0.12, 0.2, 0.55, 0.2, 0.9, c, 0, 0.1);
  }
};
var drone = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p, 2), M = mul(r.M, R(0.1 * sin(t * 1.7), 0, 0.1 * sin(t * 1.3))), c = d.color ?? [0.05, 0.055, 0.065], e = d.glow ?? [1, 0.05, 0.03], o = lift(r.o, 0.16 * sin(t * 2.4) * r.s);
  r.box(o, M, 0, 0, 0, 0.36, 0.18, 0.46, c, 0, 0.3);
  r.box(o, M, 0, -0.05, 0.46, 0.13, 0.11, 0.04, e, 9);
  r.box(o, M, 0, -0.26, 0.15, 0.12, 0.1, 0.12, [0.02, 0.02, 0.025], 0, 0.4);
  for (const x of [-1, 1]) for (const z of [-1, 1]) {
    r.box(o, mul(M, R(0, x * z * 0.78)), 0, 0.04, z * 0.48, 0.05, 0.04, 0.4, c);
    const q = r.at(o, M, x * 0.62, 0.16, z * 0.62);
    r.box(q, M, 0, -0.04, 0, 0.09, 0.1, 0.09, c);
    r.box(q, mul(M, R(0, t * 41 * x * z)), 0, 0.08, 0, 0.42, 0.012, 0.045, [0.3, 0.32, 0.36], 0.1);
    r.box(q, M, 0, -0.16, 0, 0.04, 0.03, 0.04, x > 0 ? [0.1, 1, 0.2] : e, 6);
  }
};
var ufo = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p, 1), M = mul(r.M, R(0.06 * sin(t * 1.4), t * 0.5, 0.06 * cos(t * 1.1))), c = d.color ?? [0.3, 0.33, 0.38], e = d.glow ?? [0.2, 1.1, 0.55], o = lift(r.o, 0.3 * sin(t * 1.2) * r.s);
  for (const a of [0, PI / 8, PI / 4, 3 * PI / 8]) {
    const A = mul(M, R(0, a));
    r.box(o, A, 0, 0, 0, 2.5, 0.16, 1.05, c, 0, 0.35);
    r.box(o, A, 0, 0, 0, 1.05, 0.16, 2.5, c, 0, 0.35);
    r.box(o, A, 0, 0.26, 0, 1.55, 0.14, 0.65, c, 0, 0.35);
    r.box(o, A, 0, -0.24, 0, 1.2, 0.12, 0.5, c, 0, 0.35);
  }
  for (const a of [0, PI / 4]) {
    r.box(o, mul(M, R(0, a)), 0, 0.68, 0, 0.72, 0.36, 0.72, [0.08, 0.3, 0.34], 0.5, 0.6);
    r.box(o, mul(M, R(0, a)), 0, 1.06, 0, 0.45, 0.14, 0.45, [0.08, 0.3, 0.34], 0.5, 0.6);
    r.box(o, mul(M, R(0, a)), 0, -0.42, 0, 0.5, 0.06, 0.5, e, 8);
  }
  for (let i = 0; i < 12; i++) {
    const a = i * TAU / 12;
    r.box(o, M, 2.32 * cos(a), 0.02, 2.32 * sin(a), 0.11, 0.1, 0.11, e, 3 + 7 * max(0, sin(t * 7 - i)) ** 2);
  }
};
var airship = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p, 1), M = mul(r.M, R(0.02 * sin(t), 0, 0.03 * sin(t * 0.7))), c = d.color ?? [0.5, 0.05, 0.05], g = d.belly ?? [0.82, 0.74, 0.58], wood = [0.2, 0.09, 0.035], e = d.glow ?? [1, 0.6, 0.2], o = lift(r.o, 0.2 * sin(t * 0.8) * r.s);
  [1.1, 1.9, 2.35, 2.5, 2.5, 2.35, 1.9, 1.2].forEach((w, i) => {
    const z = (3.5 - i) * 1.6;
    r.box(o, M, 0, 3, z, w, w * 0.72, 0.84, i % 2 ? g : c);
    r.box(o, M, 0, 3, z, w * 0.72, w, 0.84, i % 2 ? g : c);
  });
  r.box(o, M, 0, -0.35, 0, 0.95, 0.5, 2.9, wood);
  r.box(o, M, 0, 0.2, 0, 1.1, 0.1, 3.1, [0.32, 0.16, 0.06]);
  r.box(o, M, 0, 0.55, -2.1, 0.8, 0.4, 0.8, wood);
  for (const x of [-1, 1]) {
    for (let i = 0; i < 4; i++) {
      r.box(o, M, x * 0.97, -0.3, 1.9 - i * 1.25, 0.03, 0.16, 0.22, e, 5);
      r.box(o, mul(M, R(0, 0, -x * 0.22)), x * 1.2, 0.95, 2 - i * 1.35, 0.03, 0.85, 0.03, [0.3, 0.25, 0.18]);
    }
    const q = r.at(o, M, x * 1.65, -0.2, -2.4);
    r.box(q, M, -x * 0.35, 0, 0, 0.4, 0.07, 0.1, wood);
    r.box(q, M, 0, 0, 0, 0.2, 0.2, 0.5, [0.4, 0.26, 0.08], 0, 0.4);
    r.box(q, mul(M, R(0, 0, t * 15)), 0, 0, -0.55, 0.85, 0.1, 0.04, [0.45, 0.3, 0.14]);
    r.box(o, M, x * 1.5, 3, -5.8, 0.9, 0.06, 0.8, c);
  }
  r.box(o, M, 0, 4.4, -5.8, 0.06, 0.9, 0.8, c);
  r.box(o, M, 0, 0.1, 3.3, 0.16, 0.16, 0.16, e, 10);
};
var manta = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p, 2), M = r.M, c = d.color ?? [0.04, 0.075, 0.13], e = d.glow ?? [0.1, 0.8, 1.1], b = [0.55, 0.62, 0.68], o = lift(r.o, 0.35 * sin(t * 1.1) * r.s);
  r.box(o, M, 0, 0, 0, 0.75, 0.24, 1.15, c, 0, 0.1);
  r.box(o, M, 0, -0.2, 0.05, 0.6, 0.08, 1, b);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 0.42, 0, 1.4, 0.1, 0.08, 0.36, c);
    r.box(o, M, x * 0.72, 0.1, 0.85, 0.05, 0.07, 0.09, e, 5);
    let q2 = r.at(o, M, x * 0.7, 0, 0.1), A2 = mul(M, R(0, 0, x * 0.4 * sin(t * 2.2)));
    [[1.1, 0.95], [1, 0.7], [0.85, 0.4]].forEach(([L, w], i) => {
      r.box(q2, A2, x * L / 2, 0, -0.1 * i, L / 2 + 0.03, 0.12 - 0.03 * i, w, c, 0, 0.1);
      r.box(q2, A2, x * L / 2, 0.12 - 0.03 * i, -0.1 * i, 0.05, 0.02, w * 0.6, e, 2.4);
      q2 = r.at(q2, A2, x * L, 0, -0.14);
      A2 = mul(A2, R(0, 0, x * 0.38 * sin(t * 2.2 - 0.8 * (i + 1))));
    });
  }
  let q = r.at(o, M, 0, 0, -1.1), A = mul(M, R(0, PI));
  for (let i = 0; i < 7; i++) {
    A = mul(A, R(0.05 * sin(t * 2 - i * 0.5), 0.09 * sin(t * 1.6 - i * 0.5)));
    r.box(q, A, 0, 0, 0.22, 0.07 - 7e-3 * i, 0.06, 0.24, c);
    q = r.at(q, A, 0, 0, 0.42);
  }
};
var flock = (body, wing, size, rate, emit) => (d, f, fps, p) => {
  const n = d.count ?? 16, rr = d.radius ?? 5, s = d.scale ?? 1, [c] = heading(d, f), r = new Rig(p, c, IDENTITY, s * size);
  for (let i = 0; i < n; i++) {
    const q = rng(i * 13 + (d.seed ?? 1)), k = q.uniform(0.5, 1), w = q.uniform(0.5, 1.1) * (i % 2 ? 1 : -1), a = q.uniform(0, TAU), h = q.uniform(-0.5, 0.5) * (d.height ?? 3), g = q.uniform(0, 6);
    const pos = (x) => [c[0] + cos(a + x * w) * rr * k * s, c[1] + (h + 0.6 * sin(x * 1.7 + g)) * s, c[2] + sin(a + x * w) * rr * k * s];
    const t = time(d, f, fps), o = pos(t), v = sub3(pos(t + 0.05), o), M = mul(R(0, atan2(v[0], v[2])), R(-v[1] * 2)), fl = sin(t * rate + g) * 0.9;
    r.box(o, M, 0, 0, 0, 0.13, 0.13, 0.26, d.belly ?? body);
    const col = d.color ?? wing[i % wing.length];
    for (const x of [-1, 1]) {
      const A = mul(M, R(0, 0, x * fl));
      r.box(o, A, x * 0.42, 0, 0.02, 0.36, 0.025, 0.3, col, emit);
      r.box(r.at(o, A, x * 0.74, 0, 0), mul(A, R(0, 0, -x * fl * 0.6)), x * 0.24, 0, -0.06, 0.26, 0.02, 0.2, col, emit);
    }
  }
};
var slime = (d, f, fps, p) => {
  const t = time(d, f, fps) * 1.5, r = start(d, f, p), u = mod(t, 1), air = max(0, sin(u * PI * 1.25)), y = u < 0.8 ? air * 1.3 : 0, k = u < 0.8 ? 1 + 0.18 * air : 1 - 0.3 * sin((u - 0.8) / 0.2 * PI), c = d.color ?? [0.16, 0.75, 0.2], e = d.glow ?? [0.35, 1.2, 0.35], w = 0.9 / Math.sqrt(k), o = lift(r.o, (y + 0.85 * k) * r.s), M = r.M;
  r.box(o, M, 0, 0, 0, w, 0.85 * k, w, c, 0.18, 0.3);
  r.box(o, M, 0, 0, 0, w + 0.02, 0.35 * k, w * 0.6, e, 0.7, 0.3);
  for (const x of [-1, 1]) r.box(o, M, x * 0.34, 0.24 * k, w + 0.02, 0.13, 0.16, 0.03, [0.01, 0.03, 0.01]);
  for (const x of [-1, 1]) r.box(o, M, x * 0.3, 0.3 * k, w + 0.05, 0.05, 0.05, 0.02, [1, 1, 1], 3);
  r.box(o, M, 0, -0.2 * k, w + 0.02, 0.2, 0.05, 0.03, [0.01, 0.03, 0.01]);
};
var turret = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = r.M, c = d.color ?? [0.14, 0.15, 0.17], e = d.glow ?? [1, 0.08, 0.04], o = r.o, A = mul(M, R(-0.1 + 0.1 * sin(t * 0.9), 0.8 * sin(t * 0.7)));
  for (let i = 0; i < 3; i++) r.box(o, mul(mul(M, R(0, i * TAU / 3)), R(0.6)), 0, 0.5, 0.42, 0.1, 0.75, 0.12, c);
  r.box(o, M, 0, 1.15, 0, 0.28, 0.24, 0.28, c, 0, 0.2);
  const h = r.at(o, M, 0, 1.75, 0);
  r.box(h, A, 0, 0, 0, 0.5, 0.36, 0.62, c, 0, 0.25);
  r.box(h, A, 0, 0.12, 0.64, 0.2, 0.09, 0.03, e, 9);
  for (const x of [-1, 1]) {
    r.box(h, A, x * 0.62, -0.05, 0.35, 0.12, 0.15, 0.55, [0.05, 0.05, 0.06], 0, 0.3);
    r.box(h, A, x * 0.62, -0.05, 1.25, 0.06, 0.06, 0.4, [0.02, 0.02, 0.02], 0, 0.5);
    r.box(h, A, x * 0.62, -0.05, 1.66, 0.075, 0.075, 0.04, e, max(0, sin(t * 16 + x)) * 9);
  }
};
var meteor = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), A = R(t * 1.9, t * 1.3), q = rng(d.seed ?? 4), c = d.color ?? [0.055, 0.04, 0.04], e = d.glow ?? [1, 0.36, 0.05];
  r.box(r.o, A, 0, 0, 0, 0.95, 0.85, 0.9, c);
  for (let i = 0; i < 11; i++) r.box(r.o, A, q.uniform(-0.8, 0.8), q.uniform(-0.8, 0.8), q.uniform(-0.8, 0.8), q.uniform(0.25, 0.55), q.uniform(0.25, 0.55), q.uniform(0.25, 0.55), i % 3 ? c : e, i % 3 ? 0 : 5);
};
var snowman = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = mul(r.M, R(0, 0, 0.05 * sin(t * 1.6))), o = r.o, w = [0.86, 0.9, 0.96], k = [0.015, 0.015, 0.02];
  r.box(o, M, 0, 0.55, 0, 0.72, 0.6, 0.72, w);
  r.box(o, M, 0, 1.5, 0, 0.54, 0.44, 0.54, w);
  r.box(o, M, 0, 2.25, 0, 0.4, 0.38, 0.4, w);
  r.box(o, M, 0, 2.66, 0, 0.55, 0.05, 0.55, k);
  r.box(o, M, 0, 2.95, 0, 0.36, 0.28, 0.36, k);
  r.box(o, M, 0, 1.92, 0, 0.46, 0.09, 0.46, d.color ?? [0.75, 0.03, 0.04]);
  r.box(o, M, 0, 2.2, 0.62, 0.06, 0.06, 0.24, [1, 0.35, 0.03], 0.3);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 0.15, 2.36, 0.4, 0.05, 0.05, 0.03, k);
    r.box(r.at(o, M, x * 0.5, 1.6, 0), mul(M, R(0, 0, x * (0.7 + 0.25 * sin(t * 3 + x)))), x * 0.42, 0, 0, 0.42, 0.04, 0.04, [0.12, 0.06, 0.03]);
  }
  for (const y of [1.25, 1.55, 1.8]) r.box(o, M, 0, y, 0.55, 0.05, 0.05, 0.03, k);
};
var train = (d, f, fps, p) => {
  const s = d.scale ?? 1, n = d.count ?? 5, r = new Rig(p, [0, 0, 0], IDENTITY, s), c = d.color ?? [0.42, 0.03, 0.035], g = [0.7, 0.48, 0.12], k = [0.035, 0.035, 0.045], e = d.glow ?? [1, 0.72, 0.35], a = d.at ?? [0, 1, -12], path = d.path ?? [[0, a[0], a[1], a[2]]], t = time(d, f, fps);
  const speed = path.length > 1 ? max(0.02, len3(sub3(catmull(path, f + 1), catmull(path, f - 1))) / 2) : 1;
  for (let i = 0; i < n; i++) {
    const [o, M] = heading({ ...d, path }, path.length > 1 ? f - i * 4.7 * s / speed : f), O = path.length > 1 ? o : at(o, M, 0, 0, -i * 4.7 * s), up = lift(O, 0.55 * s);
    r.box(up, M, 0, 0, 0, 0.85, 0.12, 2.1, k);
    for (const x of [-1, 1]) for (const z of [-1.4, 0, 1.4]) r.box(up, mul(M, R(t * 9)), x * 0.8, 0, z / 1, 0.08, 0.36, 0.36, k, 0, 0.3);
    if (!i) {
      r.box(up, M, 0, 0.95, 0.65, 0.62, 0.62, 1.4, k, 0, 0.25);
      r.box(up, M, 0, 1.25, -1.35, 0.85, 1, 0.7, c, 0, 0.15);
      r.box(up, M, 0, 2.3, -1.35, 0.98, 0.1, 0.85, k);
      r.box(up, M, 0, 1.95, 1.6, 0.2, 0.42, 0.2, k);
      r.box(up, M, 0, 2.4, 1.6, 0.28, 0.08, 0.28, g, 0, 0.4);
      r.box(up, M, 0, 1.75, 0.3, 0.2, 0.2, 0.2, g, 0, 0.4);
      r.box(up, M, 0, 1, 2.1, 0.24, 0.24, 0.06, [1, 0.95, 0.8], 14);
      r.box(up, mul(M, R(-0.5)), 0, -0.2, 2.35, 0.8, 0.25, 0.1, c);
      for (const x of [-1, 1]) r.box(up, M, x * 0.87, 1.6, -1.35, 0.03, 0.3, 0.35, e, 5);
    } else {
      r.box(up, M, 0, 1.2, 0, 0.9, 0.95, 2.05, c, 0, 0.15);
      r.box(up, M, 0, 2.22, 0, 0.98, 0.09, 2.15, k);
      r.box(up, M, 0, 0.62, 0, 0.93, 0.07, 2.08, g, 0, 0.35);
      for (const x of [-1, 1]) for (let j = 0; j < 4; j++) r.box(up, M, x * 0.91, 1.5, 1.35 - j * 0.9, 0.03, 0.32, 0.27, e, 5);
    }
  }
};
var chest = (d, f, fps, p) => {
  const r = start(d, f, p), M = r.M, k = scalar(d.open, f, 0.5 + 0.5 * sin(time(d, f, fps) * 1.2)), wood = d.color ?? [0.2, 0.085, 0.03], g = [0.85, 0.5, 0.1], o = r.o;
  r.box(o, M, 0, 0.35, 0, 0.7, 0.35, 0.48, wood);
  for (const x of [-0.62, 0.62]) r.box(o, M, x, 0.36, 0, 0.09, 0.37, 0.5, g, 0, 0.45);
  const A = mul(M, R(-k * 1.7)), h = r.at(o, M, 0, 0.7, -0.48);
  r.box(h, A, 0, 0.16, 0.48, 0.7, 0.17, 0.48, wood);
  for (const x of [-0.62, 0.62]) r.box(h, A, x, 0.17, 0.48, 0.09, 0.19, 0.5, g, 0, 0.45);
  r.box(h, A, 0, 0.02, 0.98, 0.1, 0.15, 0.05, g, 0, 0.45);
  if (k > 0.02) {
    r.box(o, M, 0, 0.62, 0, 0.58, 0.12, 0.38, d.glow ?? [1.2, 0.72, 0.16], 1 + 4 * k, 0.4);
    for (let i = 0; i < 6; i++) r.box(o, mul(M, R(i, i * 2)), 0, 0.78, 0, 0.12, 0.12, 0.12, i % 2 ? [1.2, 0.72, 0.16] : [0.2, 0.9, 1.1], 3 * k, 0.4);
  }
};
var gate = (d, f, fps, p) => {
  const t = time(d, f, fps), s = d.scale ?? 1, r = start(d, f, p), M = r.M, n = 18, rr = d.radius ?? 3, c = d.color ?? [0.075, 0.08, 0.1], e = d.glow ?? [0.1, 0.75, 1.3], k = scalar(d.open, f, 1), o = lift(r.o, (rr + 0.4) * s);
  for (let i = 0; i < n; i++) {
    const a = i * TAU / n, A = mul(M, R(0, 0, a));
    r.box(o, A, rr, 0, 0, 0.36, rr * 0.19, 0.42, c, 0, 0.2);
    r.box(o, A, rr + 0.3, 0, 0, 0.1, rr * 0.09, 0.5, e, 2 + 6 * max(0, sin(t * 4 - i * 0.7)) ** 3 * k);
  }
  for (let i = 0; i < 9; i++) r.box(o, mul(M, R(0, 0, -t * 0.7 + i * TAU / 9)), rr * 0.72, 0, 0, 0.12, rr * 0.13, 0.12, e, 4 * k);
  if (k > 0.02) for (let i = 0; i < 5; i++) r.box(o, mul(M, R(0, 0, t * (0.6 + i * 0.35) * (i % 2 ? 1 : -1) + i)), 0, 0, -0.05 * i, rr * (0.62 - i * 0.1) * k, rr * (0.62 - i * 0.1) * k, 0.02, e.map((v) => v * (0.3 + 0.16 * i)), 0.8 + 0.5 * i);
  r.box(r.o, M, 0, 0.15, 0, rr * 0.7, 0.2, 0.9, c);
};
var drums = (d, f, fps, p) => {
  const t = time(d, f, fps), r = start(d, f, p), M = r.M, o = r.o, c = d.color ?? [0.55, 0.03, 0.04], w = [0.8, 0.8, 0.82], g = [0.85, 0.55, 0.12], hit = (k) => max(0, sin(t * 12 + k)) * 0.04;
  for (const a of [0, PI / 4]) {
    r.box(o, mul(M, R(0, 0, a)), 0, 0.62 * cos(a), 0, 0.6, 0.6, 0.36, c, 0, 0.3);
    r.box(o, mul(M, R(0, 0, a)), 0, 0.62 * cos(a), 0.37, 0.52, 0.52, 0.02, w);
  }
  for (const [x, y, z, q] of [[-0.95, 0.85, 0.1, 0], [0.95, 0.8, 0.1, 2], [-0.4, 1.45, 0.1, 1], [0.4, 1.45, 0.1, 3]]) {
    r.box(o, M, x, y + hit(q), z, 0.32, 0.2, 0.32, c, 0, 0.3);
    r.box(o, M, x, y + 0.21 + hit(q), z, 0.29, 0.02, 0.29, w);
  }
  for (const [x, y, q] of [[-1.35, 1.75, 0.5], [1.4, 1.85, 2.5]]) {
    r.box(o, M, x, y / 2, 0, 0.03, y / 2, 0.03, [0.4, 0.4, 0.42], 0, 0.5);
    r.box(o, mul(M, R(0.12 + hit(q) * 3, 0, 0.1)), x, y, 0, 0.45, 0.02, 0.45, g, 0, 0.6);
  }
};
var throne = (d, f, _fps, p) => {
  const r = start(d, f, p), M = r.M, o = r.o, c = d.color ?? [0.055, 0.045, 0.06], g = [0.85, 0.5, 0.1], v = d.belly ?? [0.55, 0.02, 0.04], e = d.glow ?? [1, 0.1, 0.06];
  r.box(o, M, 0, 0.12, 0.2, 1.5, 0.14, 1.4, c, 0, 0.1);
  r.box(o, M, 0, 0.45, -0.1, 0.8, 0.3, 0.75, c);
  r.box(o, M, 0, 0.78, 0, 0.66, 0.07, 0.62, v);
  r.box(o, M, 0, 2, -0.75, 0.82, 1.5, 0.16, c, 0, 0.1);
  r.box(o, M, 0, 1.75, -0.58, 0.58, 0.95, 0.05, v);
  for (const x of [-1, 1]) {
    r.box(o, M, x * 0.92, 0.95, -0.05, 0.15, 0.55, 0.7, c);
    r.box(o, M, x * 0.92, 1.52, 0, 0.19, 0.07, 0.78, g, 0, 0.45);
    r.box(o, M, x * 0.88, 2.3, -0.75, 0.13, 1.8, 0.2, g, 0, 0.45);
    for (let i = 0; i < 3; i++) r.box(o, mul(M, R(0, 0, -x * (0.25 + i * 0.3))), x * (0.45 - i * 0.05), 3.5 + i * 0.18, -0.8, 0.06, 0.55, 0.08, c);
  }
  r.box(o, M, 0, 3.3, -0.7, 0.2, 0.2, 0.18, e, 7);
};
var anvil = (d, f, _fps, p) => {
  const r = start(d, f, p), M = r.M, o = r.o, c = d.color ?? [0.06, 0.062, 0.07];
  r.box(o, M, 0, 0.3, 0, 0.5, 0.3, 0.5, [0.16, 0.08, 0.035]);
  r.box(o, M, 0, 0.68, 0, 0.42, 0.09, 0.32, c, 0, 0.3);
  r.box(o, M, 0, 0.88, 0, 0.2, 0.14, 0.2, c, 0, 0.3);
  r.box(o, M, 0, 1.1, 0, 0.62, 0.12, 0.28, c, 0, 0.35);
  r.box(o, M, 0.78, 1.12, 0, 0.2, 0.08, 0.16, c, 0, 0.35);
  r.box(o, mul(M, R(0, 0.2)), -0.1, 1.25, 0, 0.42, 0.035, 0.08, d.glow ?? [1, 0.36, 0.05], 5);
};
var kind = (draw, group, size, about, plus = true) => ({ draw, about, group, plus, size });
var KINDS = {
  dragon: kind(dragon, "creature", 6, "Winged wyrm that can roar and rear up", false),
  whale: kind(whale, "creature", 9, "Sky whale carrying a garden", false),
  crystal: kind(crystal, "prop", 1, "Spinning core in a counter-rotating frame", false),
  jelly: kind(jelly, "creature", 2, "Pulsing jellyfish with trailing tentacles", false),
  car: kind(car, "vehicle", 2, "Hover car with underglow", false),
  golem: kind(golem, "creature", 5, "Stone golem with a lit core", false),
  shard_ring: kind(shard_ring, "prop", 3, "Orbiting debris for summons and gates", false),
  phoenix: kind(phoenix, "creature", 4, "Firebird with streaming tail feathers"),
  serpent: kind(serpent, "creature", 8, "Giant worm that arcs out of the ground"),
  spider: kind(spider, "creature", 3, "Eight-legged horror with a working gait"),
  wolf: kind((d, f, s, p) => beast(d, f, s, p, { hide: [0.2, 0.21, 0.24], mane: [0.1, 0.105, 0.13], glow: [1, 0.7, 0.1], leg: 0.42, neck: 0.5, tail: 0.3 }), "creature", 2, "Wolf with a full run cycle"),
  steed: kind((d, f, s, p) => beast(d, f, s, p, { hide: [0.035, 0.03, 0.04], mane: [1, 0.36, 0.05], glow: [1, 0.36, 0.05], leg: 0.72, neck: 0.95, tail: 0.36, fire: true }), "creature", 3, "Nightmare horse with burning hooves"),
  stag: kind((d, f, s, p) => beast(d, f, s, p, { hide: [0.3, 0.16, 0.07], mane: [0.75, 0.68, 0.5], glow: [0.4, 1.1, 0.9], leg: 0.68, neck: 0.8, tail: 0.12, antlers: true }), "creature", 3, "Forest stag with pale antlers"),
  ghost: kind(ghost, "creature", 2, "Drifting spirit with a ragged hem"),
  mech: kind(mech, "vehicle", 7, "Walking war machine with twin cannons"),
  drone: kind(drone, "vehicle", 1, "Quadcopter with a red eye"),
  ufo: kind(ufo, "vehicle", 4, "Saucer with chasing lights"),
  airship: kind(airship, "vehicle", 9, "Striped airship with a lit gondola"),
  manta: kind(manta, "creature", 4, "Gliding ray with luminous ribs"),
  bats: kind(flock([0.03, 0.025, 0.035], [[0.06, 0.03, 0.05]], 0.8, 17, 0), "creature", 5, "Bat swarm"),
  butterflies: kind(flock([0.03, 0.02, 0.02], [[1, 0.45, 0.06], [0.2, 0.55, 1.2], [1, 0.25, 0.65], [0.9, 0.85, 0.2]], 0.5, 11, 0.5), "creature", 4, "Butterfly swarm"),
  slime: kind(slime, "creature", 2, "Bouncing cube with squash and stretch"),
  turret: kind(turret, "vehicle", 2, "Scanning sentry gun"),
  meteor: kind(meteor, "prop", 2, "Tumbling molten rock"),
  snowman: kind(snowman, "prop", 2, "Snowman who waves"),
  train: kind(train, "vehicle", 8, "Steam train that bends along its path"),
  chest: kind(chest, "prop", 1, "Treasure chest that opens"),
  gate: kind(gate, "prop", 4, "Spinning ring portal"),
  drums: kind(drums, "prop", 2, "Drum kit that shakes with the beat"),
  throne: kind(throne, "prop", 3, "Throne of blades"),
  anvil: kind(anvil, "prop", 1, "Anvil with a glowing blade")
};

// studio/bridge.mjs
for await (const line of createInterface({ input: process.stdin })) {
  try {
    const { d, f, fps, g } = JSON.parse(line), rows = [];
    if (!Object.hasOwn(KINDS, d.kind)) throw Error("Unknown creature " + d.kind);
    KINDS[d.kind].draw(d, f, fps, { plain(c, x, y, z, m, r, b, a, e = 0, s = 0, rim = 0.7) {
      rows.push([
        ...c,
        x,
        y,
        z,
        m[0],
        m[3],
        m[6],
        m[1],
        m[4],
        m[7],
        m[2],
        m[5],
        m[8],
        0,
        0,
        1,
        1,
        1,
        0,
        0,
        -1,
        0,
        0,
        e,
        g,
        r,
        b,
        a,
        0,
        0,
        rim,
        s,
        0,
        0
      ]);
    } });
    if (rows.some((row) => !row.every(Number.isFinite))) throw Error("Invalid creature pose");
    console.log(JSON.stringify({ rows }));
  } catch (err) {
    console.log(JSON.stringify({ error: String(err) }));
  }
}
