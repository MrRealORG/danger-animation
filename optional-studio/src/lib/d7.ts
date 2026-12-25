// Browser port of the Danger 7 direction language and track evaluator.
// Tables come from d7-data.json, which the Python engine exports. The headless compiler stays the authority.
import raw from "./d7-data.json";

export type Val = number | number[] | boolean;
export type Ease = string | number[];
export type Key = [number, Val, Ease?];
export type Issue = { line: number; message: string; hint?: string; legal?: string };
export type Layer = { path: string; axis: number | null; mode: "replace" | "add" | "multiply"; keys: Key[]; range?: [number, number]; blend: number; after: string; line: number; label?: string };
export type Dir = { mode: string; range: [number, number]; target?: string; opt: Record<string, number | [number, number] | number[] | number[][] | string>; ease: Ease; line: number };
export type Lock = { kind: "limb" | "eyes" | "channel" | "camera"; actor?: string; part?: string; axes?: number[]; to: string; range: [number, number]; blend: number; strength: number; anchor: [number, number]; line: number; head: number };
export type Actor = { name: string; skin: string; at: number[]; yaw: number; scale: number; plant: boolean; clips: { clip: string; at: number; length: number; speed: number; hold: boolean; blend: number }[]; pivot: string };
export type Parent = { t: number; parent: string | null; offset: number[]; rotation: number[]; glide: boolean; blend: number; socket?: string; preserve: boolean; world: boolean };
export type Obj = { name: string; kind: string; at: number[]; rotation: number[]; pivot: string; color?: number[]; parents: Parent[]; with?: string };
export type Project = { title: string; fps: number; frames: number; actors: Actor[]; objects: Obj[]; layers: Layer[]; dirs: Dir[]; locks: Lock[]; markers: Record<string, number>; curves: Record<string, Ease>; events: { name: string; t: number; kind: string; line: number; duration: number }[]; blocks: { at: number[]; to: number[]; name: string }[]; lights: { at: number[]; color: number[]; power: number }[]; look: Record<string, number | number[]>; time: { domain: string; range: [number, number]; keys: Key[]; preserve: boolean; acc: number[] }[]; issues: Issue[]; engineOnly: string[] };
type Spec = [number | null, number | null, number | null, string, string?];
type Data = {
  clips: Record<string, { frames: number; loop: boolean; poses: number[][] }>; allClips: string[]; expressions: Record<string, Record<string, number>>; visemes: Record<string, number[]>; visemeChannels: string[]; laughs: Record<string, [string, Key[]][]>;
  curves: Record<string, number[]>; face: Record<string, Spec>; faceGroups: Record<string, string[]>; faceAlias: Record<string, string>; bones: string[]; groups: Record<string, string[]>; aliases: Record<string, string>; bone: string[]; limb: string[]; actor: string[]; object: string[]; camera: Record<string, Spec>;
  recipes: string[]; impacts: string[]; shakes: string[]; glitches: string[]; overlays: string[]; profiles: Record<string, { eyeX: number[]; eyeY: number[]; skin: number[]; brow: number[]; irisL: number[][]; irisR: number[][]; scleraL: number[]; scleraR: number[]; browY: number; mouth: number[]; mouthWidth: number; lip: number[] | null; slim: boolean; browDepth: number }>;
};
export const DATA = raw as unknown as Data;
export const POSE = ["root", "spin", "torso", "head", "armR", "armL", "foreR", "foreL", "legR", "legL", "shinR", "shinL"];
const CAMERAS = ["static", "orbit", "push", "pull", "dolly", "arc", "crane", "low", "overhead", "whip", "flyby", "vertigo", "truck", "rail", "spline", "first", "third", "shoulder", "chase", "spiral", "dutch", "pendulum", "steadicam", "jib", "crash_zoom", "reveal", "dolly_arc", "match", "rise", "counter", "bullet", "projectile", "through", "dollyzoom", "drone", "spline7", "firstperson", "thirdperson", "swap", "matchcut", "follow", "dolly_zoom", "lock", "orbital_rise", "counter_orbit", "bullet_time", "zoom_through", "tracking", "match_cut", "shoulder_swap", "fly"];
const DECL = ["film", "base", "actor", "object", "marker", "curve", "look", "set", "shot", "block", "light", "option"];
export const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const smooth = (x: number) => { const u = clamp(x); return u * u * (3 - 2 * u); };

export function nearest(word: string, list: string[]): string | undefined {
  const dist = (a: string, b: string) => { const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)] as number[]); for (let j = 1; j <= b.length; j++) d[0][j] = j; for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); return d[a.length][b.length]; };
  const best = list.map((w) => [dist(word.toLowerCase(), w.toLowerCase()), w] as const).sort((a, b) => a[0] - b[0])[0];
  return best && best[0] <= Math.max(2, word.length * 0.45) ? best[1] : undefined;
}
class Fail extends Error { constructor(m: string, public hint?: string, public legal?: string) { super(m); } }

// ------------------------------------------------------------ curves and tracks
function bezier(u: number, c: number[]) {
  if (u <= 0) return 0; if (u >= 1) return 1; let lo = 0, hi = 1;
  for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (3 * m * (1 - m) * ((1 - m) * c[0] + m * c[2]) + m ** 3 < u) lo = m; else hi = m; }
  const m = (lo + hi) / 2; return 3 * m * (1 - m) * ((1 - m) * c[1] + m * c[3]) + m ** 3;
}
export function ease(e: Ease | undefined, u: number, curves: Record<string, Ease> = {}): number {
  if (typeof e === "string" && curves[e]) e = curves[e];
  if (e === "hold") return u < 1 ? 0 : 1;
  if (e === undefined || e === "auto" || e === "smooth") return smooth(u);
  if (e === "spring") { if (u <= 0) return 0; if (u >= 1) return 1; const w = 2 * Math.PI * 2.2, k = 0.38 * w, r = (x: number) => 1 - Math.exp(-k * x) * (Math.cos(w * x) + 0.38 * Math.sin(w * x)); return r(u) + (1 - r(1)) * u ** 3; }
  if (e === "bounce") { const n = 7.5625, d = 2.75; if (u >= 1) return 1; if (u < 1 / d) return n * u * u; if (u < 2 / d) return n * (u - 1.5 / d) ** 2 + 0.75; if (u < 2.5 / d) return n * (u - 2.25 / d) ** 2 + 0.9375; return n * (u - 2.625 / d) ** 2 + 0.984375; }
  return bezier(u, typeof e === "string" ? DATA.curves[e] ?? [0, 0, 1, 1] : e);
}
function monotone(t: number[], v: number[]) {
  const n = t.length, m = Array(n).fill(0) as number[]; if (n < 3) return m;
  const d = v.slice(1).map((x, i) => (x - v[i]) / (t[i + 1] - t[i]));
  for (let i = 1; i < n - 1; i++) if (d[i - 1] * d[i] > 0) { const h0 = t[i] - t[i - 1], h1 = t[i + 1] - t[i], a = 2 * h1 + h0, b = h1 + 2 * h0; m[i] = (a + b) / (a / d[i - 1] + b / d[i]); }
  return m;
}
const slopeCache = new WeakMap<Key[], number[][]>();
function slopes(keys: Key[]) {
  let s = slopeCache.get(keys); if (s) return s;
  const dim = Array.isArray(keys[0][1]) ? (keys[0][1] as number[]).length : 1; s = [];
  for (let c = 0; c < dim; c++) { const v = keys.map((k) => Number(Array.isArray(k[1]) ? k[1][c] : k[1])), out: number[] = []; let i = 0; for (let j = 0; j < keys.length; j++) if (j === keys.length - 1 || keys[j][2] === "hold") { out.push(...monotone(keys.slice(i, j + 1).map((k) => k[0]), v.slice(i, j + 1))); i = j + 1; } s.push(out); }
  slopeCache.set(keys, s); return s;
}
export function at(keys: Key[], t: number, curves: Record<string, Ease> = {}, after = "hold"): Val {
  const a = keys[0][0], b = keys[keys.length - 1][0], span = b - a;
  if (t > b && span > 0 && (after === "repeat" || after === "pingpong")) { const n = Math.floor((t - a) / span); let u = t - a - n * span; if (after === "pingpong" && n % 2) u = span - u; t = a + u; }
  if (t <= a) return keys[0][1]; if (t >= b) return keys[keys.length - 1][1];
  let i = 0; while (i < keys.length - 2 && keys[i + 1][0] <= t) i++;
  const [t0, v0, e] = keys[i], [t1, v1] = keys[i + 1], h = t1 - t0, u = (t - t0) / h;
  if (typeof v0 === "boolean") return v0;
  const one = (x: number, y: number, c: number) => {
    if (e === undefined || e === "auto") { const s = slopes(keys)[c]; return (2 * u ** 3 - 3 * u * u + 1) * x + (u ** 3 - 2 * u * u + u) * h * s[i] + (3 * u * u - 2 * u ** 3) * y + (u ** 3 - u * u) * h * s[i + 1]; }
    return x + (y - x) * ease(e, u, curves);
  };
  return Array.isArray(v0) ? v0.map((x, c) => one(x, (v1 as number[])[c], c)) : one(v0 as number, v1 as number, 0);
}

// ------------------------------------------------------------ text -> project
export function tokens(line: string): string[] {
  const out: string[] = []; let cur = "", d = 0, q = "";
  for (let i = 0; i < line.length; i++) {
    const ch = line[i]; if (q) { if (ch === q) q = ""; else cur += ch; continue; }
    if (ch === '"' || ch === "'") { q = ch; continue; }
    if (ch === "#" && !d && (!cur || cur.endsWith("=")) && !/^#[0-9a-fA-F]{6}\b/.test(line.slice(i))) break;
    if ("[(".includes(ch)) d++; if (")]".includes(ch)) d--; if (d < 0) throw new Fail(`unmatched '${ch}'`);
    if (/\s/.test(ch) && !d) { if (cur) out.push(cur); cur = ""; } else cur += ch;
  }
  if (d || q) throw new Fail("unclosed bracket or quote"); if (cur) out.push(cur); return out;
}
const split = (s: string) => { const o: string[] = []; let c = "", d = 0; for (const ch of s) { if ("[(".includes(ch)) d++; if (")]".includes(ch)) d--; if (ch === "," && !d) { o.push(c.trim()); c = ""; } else c += ch; } if (c.trim()) o.push(c.trim()); return o; };
function num(s: string, spec?: Spec, path = "value") {
  const m = /^(-?(?:\d+\.?\d*|\.\d+))(%|x|deg|mm|px|b|)$/.exec(s.trim()); if (!m) throw new Fail(`'${s}' is not a number for ${path}`, "125%, 1.25x, 1.25");
  const v = m[2] === "%" ? +m[1] / 100 : +m[1];
  if (spec && spec[1] !== null && spec[2] !== null && (v < spec[1] || v > spec[2])) throw new Fail(`${path} = ${s} is out of range`, String(clamp(v, spec[1], spec[2])), `${spec[1]} to ${spec[2]} ${spec[3]}`);
  return v;
}
const vec = (s: string, n = 3) => { const v = split(s.replace(/^[[(]|[\])]$/g, "")).map((x) => num(x)); if (n && v.length !== n) throw new Fail(`expected ${n} numbers, got '${s}'`); return v; };
const AXIS: Record<string, number> = { x: 0, y: 1, z: 2 };
const SIZE: Spec = [1, 0.01, 20, "x"];

export function resolvePath(path: string, actors: string[], objects: string[]): { path: string; axis: number | null; spec: Spec; type: string }[] {
  const [h, ...r] = path.split("."); const ax = (s?: string) => { if (s === undefined) return null; if (!(s in AXIS)) throw new Fail(`'${s}' is not an axis`, "x, y, z"); return AXIS[s]; };
  const free: Spec = [null, null, null, ""];
  const pick = (pre: string, list: string[], rest: string[]) => { if (!rest[0] || !list.includes(rest[0])) throw new Fail(`Unknown property '${rest.join(".")}' on ${pre}`, nearest(rest[0] ?? "", list), list.join(", ")); const k = rest[0]; return [{ path: `${pre}.${k}`, axis: ax(rest[1]), spec: k === "scale" ? SIZE : pre === "camera" ? DATA.camera[k] : free, type: k === "visible" ? "bool" : ["position", "rotation", "offset", "anchor", "target"].includes(k) ? "vector" : "scalar" }]; };
  if (h === "camera") return pick("camera", Object.keys(DATA.camera), r);
  if (h === "look") return [{ path, axis: null, spec: free, type: "scalar" }];
  if (objects.includes(h)) return pick(h, DATA.object, r);
  if (!actors.includes(h)) throw new Fail(`Unknown subject '${h}'`, nearest(h, ["camera", "look", ...actors, ...objects]));
  if (r[0] === "face" || (["eyes", "mouth", "brows"].includes(r[0]) && r[1] === "scale")) {
    let k = r[0] === "face" ? r.slice(1).join(".") : `${r[0]}.scale`; k = DATA.faceAlias[k] ?? k; const list = DATA.faceGroups[k] ?? [k];
    return list.map((n) => { if (!DATA.face[n]) throw new Fail(`Unknown face control '${k}'`, nearest(k, [...Object.keys(DATA.face), ...Object.keys(DATA.faceGroups)])); return { path: `${h}.face.${n}`, axis: null, spec: DATA.face[n], type: "scalar" }; });
  }
  const b = DATA.aliases[r[0]] ?? r[0];
  if (DATA.limb.includes(r[1])) return [{ path: `${h}.${b}.${r[1]}`, axis: null, spec: free, type: "scalar" }];
  if (DATA.groups[b]) return DATA.groups[b].flatMap((n) => pick(`${h}.${n}`, DATA.bone, r.slice(1)));
  if (DATA.bones.includes(b)) return pick(`${h}.${b}`, DATA.bone, r.slice(1));
  if (r.length > 1 && DATA.actor.includes(r.slice(0, 2).join("."))) return [{ path, axis: null, spec: SIZE, type: "scalar" }];
  return pick(h, [...DATA.actor, ...DATA.bones, "face"].filter((x) => DATA.actor.includes(x) || x !== r[0]), r);
}

export function parse(text: string): Project {
  const p: Project = { title: "Untitled", fps: 30, frames: 0, actors: [], objects: [], layers: [], dirs: [], locks: [], markers: {}, curves: {}, events: [], blocks: [], lights: [], look: {}, time: [], issues: [], engineOnly: [] };
  const rows: [number, string[]][] = []; let line = 0;
  const fail = (e: unknown) => { const x = e as Fail; p.issues.push({ line, message: x.message, hint: x.hint, legal: x.legal }); };
  text.split("\n").forEach((s, i) => { line = i + 1; try { const t = tokens(s); if (t.length) rows.push([i + 1, t]); } catch (e) { fail(e); } });
  const kv = (t: string[]) => { const pos: string[] = [], k: Record<string, string> = {}; for (const x of t) { const m = /^([A-Za-z_][\w.]*)=([\s\S]*)$/.exec(x); if (m) k[m[1]] = m[2]; else pos.push(x); } return { pos, k }; };
  const T = (s: string): number => {
    if (s.startsWith("@")) { const m = /^@([A-Za-z_]\w*)(?:([+-])(.+))?$/.exec(s); if (!m || !(m[1] in p.markers)) throw new Fail(`Unknown marker ${s}`, nearest(s.slice(1), Object.keys(p.markers))); return p.markers[m[1]] + (m[3] ? T(m[3]) * (m[2] === "-" ? -1 : 1) : 0); }
    const m = /^(-?\d+(?:\.\d+)?)(f|s|ms)?$/.exec(s); if (!m) throw new Fail(`'${s}' is not a time`, "48, 1.6s, @marker+2f"); return m[2] === "s" ? +m[1] * p.fps : m[2] === "ms" ? (+m[1] * p.fps) / 1000 : +m[1];
  };
  const curve = (s: string): Ease => { if (s.startsWith("bezier(") || s.startsWith("(")) { const c = vec(s.slice(s.indexOf("(")), 4); if (c[0] < 0 || c[0] > 1 || c[2] < 0 || c[2] > 1) throw new Fail("Bezier x handles must stay in 0..1"); return c; } if (/^(points|weighted|spring)\(/.test(s)) return "smooth"; if (s === "bezier") s = "soft"; const known = [...Object.keys(DATA.curves), "hold", "auto", "smooth", "spring", "bounce", ...Object.keys(p.curves)]; if (!known.includes(s)) throw new Fail(`Unknown curve '${s}'`, nearest(s, known), known.join(", ")); return s; };
  const add = (l: Layer) => {
    if (!l.range && !l.label && l.after === "hold") { const q = p.layers.find((x) => x.path === l.path && x.mode === l.mode && x.axis === l.axis && !x.range && !x.label && x.after === "hold"); if (q) { const lo = l.keys[0][0], hi = l.keys[l.keys.length - 1][0], old = q.keys.filter((k) => k[0] < lo || k[0] > hi).map((k) => [...k] as Key), pre = old.filter((k) => k[0] < lo), nw = l.keys.map((k) => [...k] as Key); if (pre.length) pre[pre.length - 1][2] = "hold"; if (pre.length < old.length) nw[nw.length - 1][2] = "hold"; q.keys = [...old, ...nw].sort((a, b) => a[0] - b[0]); return; } }
    p.layers.push(l);
  };
  const run = (stage: string[], fn: (t: string[]) => void) => { for (const [n, t] of rows) if (stage.includes(t[0])) { line = n; try { fn(t); } catch (e) { fail(e); } } };
  const need = (v: string | undefined, what: string) => { if (v === undefined) throw new Fail(`this line needs ${what}`); return v; };
  run(["film", "base"], (t) => { const { k } = kv(t.slice(1)); if (t[0] === "base") { p.engineOnly.push("base scenes open in the headless engine"); throw new Fail("`base` projects render headlessly. The browser preview needs a self-contained scene"); } if (k.fps) p.fps = +k.fps; if (k.frames) p.frames = +k.frames; if (k.seconds) p.frames = Math.round(+k.seconds * p.fps); if (k.title) p.title = k.title; });
  run(["marker", "curve"], (t) => { if (t[0] === "marker") p.markers[need(t[1], "a name")] = T(need(t[2], "a frame")); else p.curves[need(t[1], "a name")] = curve(need(t[2], "a curve")); });
  run(["actor"], (t) => { const { pos, k } = kv(t.slice(1)); const n = need(pos[0], "a name"), skin = k.skin ?? n; if (!DATA.profiles[skin]) throw new Fail(`Skin '${skin}' is not bundled with the browser preview`, nearest(skin, Object.keys(DATA.profiles)), Object.keys(DATA.profiles).join(", ")); p.actors.push({ name: n, skin, at: k.at ? vec(k.at) : [0, 0, 0], yaw: +(k.yaw ?? 0), scale: k.scale ? num(k.scale, SIZE, "scale") : 1, plant: k.plant !== "false", clips: k.clip ? [{ clip: k.clip, at: 0, length: 1e9, speed: 1, hold: false, blend: 0 }] : [], pivot: k.pivot ?? "feet" }); });
  run(["object"], (t) => { const { pos, k } = kv(t.slice(1)); const n = need(pos[0], "a name"); const at0 = k.at ? vec(k.at) : [0, 0, 0], rot = k.rotation ? vec(k.rotation) : [0, 0, 0]; p.objects.push({ name: n, kind: k.kind ?? n, at: at0, rotation: rot, pivot: k.pivot ?? "grip", color: k.color ? vec(k.color) : undefined, with: k.with, parents: [{ t: -1e9, parent: k.parent ?? null, offset: at0, rotation: rot, glide: false, blend: 0, preserve: false, world: false }] }); });
  const A = p.actors.map((a) => a.name), O = p.objects.map((o) => o.name);
  const ref = (s: string) => { if (["here", "ground", "world"].includes(s) || /^[[(]/.test(s)) return s; const h = s.split(".")[0]; if (!A.includes(h) && !O.includes(h)) throw new Fail(`Unknown reference '${s}'`, nearest(h, [...A, ...O])); return s; };
  run(["block"], (t) => { const { pos, k } = kv(t.slice(1)); const a = vec(need(k.at, "at=")); p.blocks.push({ name: pos[0], at: a, to: k.to ? vec(k.to) : a }); });
  run(["light"], (t) => { const { k } = kv(t.slice(1)); p.lights.push({ at: vec(need(k.at, "at=")), color: k.color ? vec(k.color) : [1, 0.85, 0.65], power: +(k.power ?? 1) }); });
  run(["look"], (t) => { const { k } = kv(t.slice(1)); for (const [a, b] of Object.entries(k)) p.look[a] = /^[[(]/.test(b) ? vec(b) : +b; });
  for (const [n, t0] of rows) {
    if (DECL.includes(t0[0])) continue; line = n;
    try {
      const m = /^(@?[\w.+@-]+?)\.\.(@?[\w.+@-]+)$/.exec(t0[0]); let lo: number, hi: number;
      if (m) { lo = T(m[1]); hi = T(m[2]); } else if (/^(@|-?[\d.]+(f|s|ms)?$)/.test(t0[0])) lo = hi = T(t0[0]); else throw new Fail(`Lines start with a time range, a marker or a declaration, not '${t0[0]}'`, nearest(t0[0], DECL));
      if (hi < lo) throw new Fail("range ends before it starts");
      const w = need(t0[1], "a subject"), { pos, k } = kv(t0.slice(2)), dot = w.split(".");
      if (w === "camera") {
        const mode = need(pos[0], "a camera move"); if (!CAMERAS.includes(mode)) throw new Fail(`Unknown camera move '${mode}'`, nearest(mode, CAMERAS));
        const lk = (to: string) => p.locks.push({ kind: "camera", to: ref(to), range: [lo, hi], blend: k.blend ? T(k.blend) : 0, strength: +(k.strength ?? 1), anchor: (k.anchor ? vec(k.anchor, 2) : [0.5, 0.45]) as [number, number], line: n, head: 0 });
        if (mode === "lock") { lk(pos[1] ?? k.to); continue; }
        const target = k.target ?? pos[1]; if (target) ref(target); if (hi <= lo) throw new Fail("camera moves need a range, for example 0..48");
        const opt: Dir["opt"] = {}; for (const [a, b] of Object.entries(k)) if (["angle", "radius", "height", "fov", "bank", "side"].includes(a)) { const q = b.split(".."); opt[a] = q.length === 2 ? [num(q[0]), num(q[1])] : num(b); } else if (["eye", "look", "start", "end"].includes(a)) opt[a] = vec(b); else if (a === "points") opt[a] = split(b.slice(1, -1)).map((x) => vec(x));
        p.dirs.push({ mode, range: [lo, hi], target, opt, ease: curve(k.ease ?? k.curve ?? "smooth"), line: n });
        if (k.lock) lk(k.lock === "true" ? target! : ["eyes", "head", "mouth", "torso", "handR", "handL", "grip", "center"].includes(k.lock) ? `${target!.split(".")[0]}.${k.lock}` : k.lock);
      } else if (["time", "freeze", "slow", "reverse"].includes(w)) {
        const dom = k.actor ? `actor:${k.actor}` : k.face ? `face:${k.face}` : k.prop ? `prop:${k.prop}` : pos[0] ?? "global"; if (hi <= lo) throw new Fail("time needs a range"); let keys: Key[];
        if (w === "freeze") keys = [[lo, 0], [hi, 0]]; else if (w === "reverse") keys = [[lo, -1], [hi, -1]]; else if (w === "slow") keys = [[lo, 1], [lo + (hi - lo) * 0.2, 0.3], [hi - (hi - lo) * 0.25, 0.3], [hi, 1]]; else { const r = split(need(k.rate, "rate=").replace(/^\[|\]$/g, "")); keys = r[0].includes(":") ? r.map((q) => [T(q.split(":")[0]), num(q.split(":")[1])] as Key) : r.map((q, i) => [lo + ((hi - lo) * i) / Math.max(1, r.length - 1), num(q)] as Key); }
        const N = Math.ceil((hi - lo) * 16); let acc = [0]; for (let i = 0; i < N; i++) { const h = (hi - lo) / N, a = lo + i * h; const r = (x: number) => at(keys.map((q) => [q[0], q[1], w === "freeze" || w === "reverse" ? "hold" : "smooth"] as Key), x) as number; acc.push(acc[i] + (h * (r(a) + 4 * r(a + h / 2) + r(a + h))) / 6); }
        const pd = k.preserveDuration === "true"; if (pd) { if (acc[N] <= 1e-6) throw new Fail("preserveDuration needs a positive average rate"); const s = (hi - lo) / acc[N]; acc = acc.map((x) => x * s); }
        p.time.push({ domain: dom, range: [lo, hi], keys, preserve: pd, acc });
      } else if (w === "lock") {
        const q = need(pos[0], "a body part").split("."), part = q[1] ?? "hip"; if (!A.includes(q[0])) throw new Fail(`Locks start on an actor, not '${q[0]}'`, nearest(q[0], A));
        const base = { actor: q[0], range: [lo, hi] as [number, number], blend: k.blend !== undefined ? T(k.blend) : 4, strength: /^\[/.test(k.strength ?? "") ? 1 : +(k.strength ?? 1), anchor: [0.5, 0.5] as [number, number], line: n, head: +(k.head ?? 0.55) };
        if (q[2] === "rotation") p.locks.push({ ...base, kind: "channel", part, axes: q[3] ? [AXIS[q[3]]] : [0, 1, 2], to: "" });
        else { const ok = ["handR", "handL", "footR", "footL", "hip", "eyes", "facing"]; if (!ok.includes(part)) throw new Fail(`Cannot lock '${part}'`, nearest(part, ok), ok.join(", ")); p.locks.push({ ...base, kind: part === "eyes" ? "eyes" : "limb", part, to: ref(k.to ?? "here") }); }
      } else if (w === "attach") {
        const o = p.objects.find((x) => x.name === pos[0]); if (!o) throw new Fail(`'${pos[0]}' is not an object`, nearest(pos[0] ?? "", O)); const to = ref(k.to ?? "world");
        o.parents.push({ t: lo, parent: to === "world" ? null : to, offset: k.offset ? vec(k.offset) : [0, 0, 0], rotation: k.rotation ? vec(k.rotation) : [0, 0, 0], glide: k.glide === "true", blend: k.blend ? T(k.blend) : 0, socket: k.at, preserve: k.preserve ? k.preserve === "true" : !(k.offset || k.at || k.rotation), world: k.space === "world" }); o.parents.sort((a, b) => a.t - b.t);
      } else if (["impact", "shake", "glitch", "overlay"].includes(w) || DATA.recipes.includes(w)) {
        const kinds: Record<string, string[]> = { impact: [...DATA.impacts, "white", "inverse"], shake: DATA.shakes, glitch: DATA.glitches, overlay: DATA.overlays }; if (kinds[w] && pos[0] && !kinds[w].includes(pos[0])) throw new Fail(`Unknown ${w} '${pos[0]}'`, nearest(pos[0], kinds[w]), kinds[w].join(", ")); if (k.target) ref(k.target);
        p.events.push({ name: pos[0] ? `${w} ${pos[0]}` : w, t: lo, kind: w, line: n, duration: k.duration ? T(k.duration) : hi > lo ? hi - lo : w === "finishing_hit" ? 3 : 2 });
      } else if (A.includes(w) && pos.length) {
        const a = p.actors.find((x) => x.name === w)!;
        if (pos[0] === "clip" || pos[0] === "pose") { if (!DATA.allClips.includes(pos[1])) throw new Fail(`Unknown clip '${pos[1]}'`, nearest(pos[1] ?? "", DATA.allClips)); if (!DATA.clips[pos[1]]) p.engineOnly.push(`clip ${pos[1]}`); a.clips.push({ clip: pos[1], at: lo, length: hi > lo ? (hi - lo) * +(k.speed ?? 1) : 1e9, speed: pos[0] === "pose" ? 0 : +(k.speed ?? 1), hold: k.hold === "true" || pos[0] === "pose", blend: k.blend ? T(k.blend) : 4 }); }
        else if (["follow", "breath", "move"].includes(pos[0])) p.engineOnly.push(pos[0]); else throw new Fail(`Unknown action '${pos[0]}'`, nearest(pos[0], ["clip", "pose", "follow", "move", "breath"]));
      } else if (dot[1] === "face" && dot.length === 2 && A.includes(dot[0])) {
        const f = need(pos[0], "a performance"), st = +(k.strength ?? 1), sp = +(k.speed ?? 1), L = (path: string, axis: number | null, keys: Key[], label: string) => p.layers.push({ path: `${dot[0]}.${path}`, axis, mode: "add", keys, blend: 0, after: "hold", line: n, label });
        if (f === "blink") for (const s of "LR") L(`face.lid${s}.close`, null, [[lo, 0], [lo + 2, 1, "hold"], [lo + 3, 1], [lo + 6, 0]], "blink");
        else if (["viseme", "visemes", "say"].includes(f)) { const ks = split(need(k.keys, "keys=[..]").slice(1, -1)).map((q) => { const [a, b] = q.split(":"), v = DATA.visemes[b] ? b : b?.toUpperCase(); if (!DATA.visemes[v]) throw new Fail(`Unknown viseme '${b}'`, undefined, Object.keys(DATA.visemes).join(", ")); return [T(a), v] as const; }), rest = DATA.visemes.rest; DATA.visemeChannels.forEach((c, i) => L(`face.${c}`, null, [[ks[0][0] - 4, 0, "smooth"], ...ks.map(([a, v]) => [a, (DATA.visemes[v][i] - rest[i]) * st, "smooth"] as Key), [ks[ks.length - 1][0] + 5, 0]], "viseme")); }
        else if (DATA.expressions[f]) { if (hi - lo < 4) throw new Fail(`${f} needs at least 4 frames`); const a = Math.min(6 / sp, (hi - lo) * 0.4), r = Math.min(9 / sp, (hi - lo) * 0.45); for (const [c, v] of Object.entries(DATA.expressions[f])) L(`face.${c}`, null, [[lo, 0, "smooth"], [lo + a, v * st], [hi - r, v * st, "smooth"], [hi, 0]], f); }
        else if (DATA.laughs[f]) for (const [c, ks] of DATA.laughs[f]) { const q = c.split("."); const s = (hi - lo) / 60, map = ks.map((x) => [lo + x[0] * s, (x[1] as number) * st, x[2]] as Key); if (q[0] === "b") L(`${q[1]}.rotation`, AXIS[q[2]], map, f); else if (q[0] === "o") L(`${q[1]}.offset`, AXIS[q[2]], map, f); else L(c, null, map, f); }
        else throw new Fail(`Unknown face performance '${f}'`, nearest(f, [...Object.keys(DATA.laughs), ...Object.keys(DATA.expressions), "blink", "viseme"]));
      } else if (w === "focus") p.engineOnly.push("rack focus");
      else for (const r of resolvePath(w, A, O)) {
        const V = (s: string): Val => (r.type === "bool" ? s === "true" || s === "on" : /^[[(]/.test(s) ? vec(s) : num(s, r.spec, r.path)); const e = curve(k.ease ?? k.curve ?? "auto"), ez = (x: Key): Key => (e === "auto" ? x : [x[0], x[1], e]); let keys: Key[], mode = k.mode as Layer["mode"] | undefined;
        if (k.keys) keys = split(k.keys.slice(1, -1)).map((q) => { const i = q.indexOf(":"); if (i < 0) throw new Fail(`key '${q}' needs time:value`); const [v, z] = q.slice(i + 1).split("~"); return z ? [T(q.slice(0, i)), V(v), curve(z)] : ez([T(q.slice(0, i)), V(v)]); });
        else if (k.lift || k.pulse) { const v = V(k.lift ?? k.pulse), q = (hi - lo) * 0.35; keys = [ez([lo, 0]), ez([lo + q, v]), ez([hi - q, v]), [hi, 0]]; mode = mode ?? "add"; } else if (k.add || k.by) { keys = hi > lo ? [ez([lo, 0]), [hi, V(k.add ?? k.by)]] : [[lo, V(k.add ?? k.by)]]; mode = mode ?? "add"; }
        else if (pos[0]) { const q = /^(.+?)(?:\.\.|->)(.+)$/.exec(pos[0]); if (q && (!/^[[(]/.test(pos[0]) || /\)(\.\.|->)\(/.test(pos[0]))) { if (hi <= lo) throw new Fail("a value range needs a time range, for example 6..28"); keys = [ez([lo, V(q[1])]), [hi, V(q[2])]]; } else keys = [[lo, V(pos[0])]]; } else throw new Fail(`${w} needs a value`, "1.0..1.2 or keys=[0:1,24:1.2]");
        const bad = keys.find((q) => hi > lo && (q[0] < lo - 1e-6 || q[0] > hi + 1e-6)); if (bad) throw new Fail(`key time ${bad[0]} is outside the line's range`, undefined, `${lo} to ${hi}`);
        if (r.type === "vector" && r.axis === null) keys = keys.map((q) => (Array.isArray(q[1]) ? q : [q[0], [q[1], q[1], q[1]] as number[], q[2]]));
        if (k.pivot) { const a = p.actors.find((x) => x.name === dot[0]), o = p.objects.find((x) => x.name === dot[0]); if (a && dot.length === 2) a.pivot = k.pivot; if (o) o.pivot = k.pivot; }
        add({ path: r.path, axis: r.axis, mode: mode ?? (/\.(rotation|offset)$/.test(r.path) && !O.includes(dot[0]) ? "add" : O.includes(dot[0]) && r.path.endsWith("rotation") ? "add" : "replace"), keys: [...keys].sort((a, b) => a[0] - b[0]), range: k.only === "true" ? [lo, hi] : keys.length === 1 && lo > 0 ? [lo, 1e9] : undefined, blend: k.blend ? T(k.blend) : 0, after: k.after ?? "hold", line: n });
      }
    } catch (e) { fail(e); }
  }
  for (const o of p.objects) for (const q of o.parents) if (q.parent && /\.hand[RL]$/.test(q.parent)) { const l = p.locks.find((x) => x.kind === "limb" && `${x.actor}.${x.part}` === q.parent && x.to.split(".")[0] === o.name); if (l) p.issues.push({ line: l.line, message: `circular ownership: ${q.parent} and ${o.name} each wait for the other`, hint: "remove the lock, or attach to " + q.parent + ".fk" }); }
  if (!p.frames) p.frames = Math.ceil(Math.max(48, ...p.layers.flatMap((l) => l.keys.map((k) => k[0])), ...p.dirs.map((d) => d.range[1])));
  p.engineOnly = [...new Set(p.engineOnly)]; return p;
}

// ------------------------------------------------------------ evaluation
export function localTime(p: Project, domain: string, t: number) { for (const m of p.time) if (m.domain === domain) { const [lo, hi] = m.range; if (t >= hi) t = lo + m.acc[m.acc.length - 1] + t - hi; else if (t > lo) { const x = ((t - lo) / (hi - lo)) * (m.acc.length - 1), i = Math.floor(x); t = lo + m.acc[i] + (m.acc[Math.min(i + 1, m.acc.length - 1)] - m.acc[i]) * (x - i); } } return t; }
export function value<T extends Val>(p: Project, path: string, t: number, base: T): T {
  let b: Val = base;
  for (const l of p.layers) {
    if (l.path !== path) continue; let w = 1; if (l.range) { const [a, z] = l.range; if (t < a || t > z) continue; if (l.blend) w = smooth((t - a) / l.blend) * smooth((z - t) / l.blend); }
    const v = at(l.keys, t, p.curves, l.after); if (typeof v === "boolean" || typeof b === "boolean") { if (w >= 0.5) b = v; continue; }
    const mix = (x: number, y: number) => x + ((l.mode === "add" ? x + y : l.mode === "multiply" ? x * y : y) - x) * w;
    if (l.axis !== null) { const c: number[] = Array.isArray(b) ? [...b] : [b as number, b as number, b as number]; c[l.axis] = mix(c[l.axis], v as number); b = c; }
    else if (Array.isArray(v) || Array.isArray(b)) { const c: number[] = Array.isArray(b) ? b : [b as number, b as number, b as number]; b = c.map((x, i) => mix(x, Array.isArray(v) ? v[i] : (v as number))); } else b = mix(b as number, v as number);
  }
  return b as T;
}
export function lockWeight(l: Lock, f: number) { const [a, b] = l.range; if (f < a || f > b) return 0; return l.strength * (l.blend ? smooth(a > 0 ? (f - a) / l.blend : 1) * smooth((b - f) / l.blend) : 1); }
export function pose(p: Project, a: Actor, f: number): number[][] {
  const t = localTime(p, `actor:${a.name}`, f); const rowsOf = (v: number[]) => POSE.map((_, i) => v.slice(i * 3, i * 3 + 3));
  const sample = (name: string, u: number) => { const c = DATA.clips[name], n = c.poses.length, x = c.loop ? (((u % 1) + 1) % 1) * n : clamp(u) * (n - 1), i = Math.floor(x), q = c.poses[i % n], r = c.poses[c.loop ? (i + 1) % n : Math.min(n - 1, i + 1)]; return rowsOf(q.map((v, j) => { let d = r[j] - v; if (j >= 3) d = ((((d + 180) % 360) + 360) % 360) - 180; return v + d * (x - i); })); };
  let m = sample("idle", t / 64);
  for (const c of a.clips) { const k = DATA.clips[c.clip]; if (!k) continue; const q = (t - c.at) * c.speed; if (t < c.at) continue; const span = c.length < 1e8 ? c.length : k.loop ? Infinity : k.frames; let w = c.blend ? smooth((t - c.at + 1e-6) / c.blend) : 1; if (!c.hold && q > span) w *= 1 - smooth((q - span) / Math.max(c.blend, 1e-6)); if (w <= 0) continue; const s = sample(c.clip, k.loop ? q / k.frames : Math.min(1, q / k.frames)); m = m.map((r, i) => r.map((v, j) => { let d = s[i][j] - v; if (i) d = ((((d + 180) % 360) + 360) % 360) - 180; return v + d * w; })); }
  m = m.map((r, i) => (i < 2 ? r : value(p, `${a.name}.${POSE[i]}.rotation`, t, r)));
  for (const l of p.locks) if (l.kind === "channel" && l.actor === a.name) { const w = lockWeight(l, f), i = POSE.indexOf(l.part!); if (w > 0 && i >= 0 && f !== l.range[0]) { const h = pose({ ...p, locks: [] }, a, l.range[0])[i]; m[i] = m[i].map((v, j) => (l.axes!.includes(j) ? v + (h[j] - v) * w : v)); } }
  return m;
}
export function faceValues(p: Project, a: Actor, f: number) { const t = localTime(p, `face:${a.name}`, localTime(p, `actor:${a.name}`, f)), o: Record<string, number> = {}; for (const [k, s] of Object.entries(DATA.face)) o[k] = clamp(value(p, `${a.name}.face.${k}`, t, s[0] as number), s[1]!, s[2]!); return o; }

// ------------------------------------------------------------ text edits from the inspector
const fmt = (v: Val) => (Array.isArray(v) ? `(${v.map((x) => +x.toFixed(3)).join(",")})` : typeof v === "number" ? String(+v.toFixed(3)) : String(v));
export function setKey(text: string, path: string, f: number, v: Val, frames: number): string {
  const lines = text.split("\n");
  for (let i = lines.length - 1; i >= 0; i--) {
    let t: string[]; try { t = tokens(lines[i]); } catch { continue; } if (t[1] !== path || !/\.\./.test(t[0]) || t[0].includes("@")) continue; const kk = t.find((x) => x.startsWith("keys=[")); if (!kk || kk.includes("@")) continue;
    const ks = split(kk.slice(6, -1)).map((q) => [parseFloat(q), q.slice(q.indexOf(":") + 1)] as [number, string]); const rest = t.slice(2).filter((x) => x !== kk), at0 = ks.findIndex((q) => Math.abs(q[0] - f) < 0.5); if (at0 >= 0) ks[at0] = [ks[at0][0], fmt(v)]; else ks.push([f, fmt(v)]); ks.sort((a, b) => a[0] - b[0]);
    const [lo, hi] = t[0].split("..").map(parseFloat); lines[i] = `${Math.min(lo, ks[0][0])}..${Math.max(hi, ks[ks.length - 1][0])} ${path} keys=[${ks.map((q) => q.join(":")).join(",")}]${rest.length ? " " + rest.join(" ") : ""}`; return lines.join("\n");
  }
  return `${text.replace(/\n+$/, "")}\n0..${frames} ${path} keys=[${f}:${fmt(v)}]\n`;
}
export function moveKey(text: string, line: number, index: number, t: number, v: number): string {
  const lines = text.split("\n"), s = lines[line - 1], m = /keys=\[([^\]]*)\]/.exec(s); if (!m || /[(@]/.test(m[1])) return text; const ks = split(m[1]); if (!ks[index]) return text; const [, old] = ks[index].split(":"), z = old.split("~")[1], pct = old.includes("%"); const lo = index ? parseFloat(ks[index - 1]) + 1 : -Infinity, hi = index < ks.length - 1 ? parseFloat(ks[index + 1]) - 1 : Infinity; const nt = Math.round(clamp(t, Math.max(0, lo), hi)); ks[index] = `${nt}:${pct ? +(v * 100).toFixed(1) + "%" : +v.toFixed(3)}${z ? "~" + z : ""}`;
  const r = /^(\s*)([\d.]+)\.\.([\d.]+)/.exec(s); let out = s.replace(m[0], `keys=[${ks.join(",")}]`); if (r) out = out.replace(r[0], `${r[1]}${Math.min(+r[2], parseFloat(ks[0]))}..${Math.max(+r[3], parseFloat(ks[ks.length - 1]))}`); lines[line - 1] = out; return lines.join("\n");
}
export function dropLine(text: string, line: number) { const l = text.split("\n"); l.splice(line - 1, 1); return l.join("\n"); }
