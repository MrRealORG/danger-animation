// Three.js port of rig7/face7/camera7 for live framing. Same units and rotation order as the engine.
import * as THREE from "three";
import { DATA, type Actor, type Obj, type Project, type Lock, value, pose, faceValues, lockWeight, localTime, ease, smooth, clamp, POSE } from "./d7";

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const U = 1 / 16;
export const turn = (r: number[]) => new THREE.Quaternion().setFromEuler(new THREE.Euler(...(r.map((x) => (x * Math.PI) / 180) as [number, number, number]), "YZX"));
type Bone = { o: THREE.Vector3; q: THREE.Quaternion };
export type Skeleton = Record<string, Bone> & { __size?: never };
export type Solved = { b: Record<string, Bone>; size: Record<string, number[]>; gaze: [number, number, number] | null; errors: { part: string; error: number }[] };
const off = (b: Bone, x: number, y: number, z: number) => V(x, y, z).applyQuaternion(b.q).add(b.o);
const vec3 = (v: number | number[]) => (Array.isArray(v) ? v : [v, v, v]);

function basis(axis: THREE.Vector3, pole: THREE.Vector3) {
  const y = axis.clone().normalize().negate(); let z = pole.clone().addScaledVector(y, -pole.dot(y)); if (z.length() < 1e-5) z = V(0, 0, 1).addScaledVector(y, -y.z); z.normalize();
  const x = y.clone().cross(z).normalize(); return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, x.clone().cross(y)));
}
function twoBone(root: THREE.Vector3, target: THREE.Vector3, a: number, b: number, pole: THREE.Vector3) {
  const d = target.clone().sub(root), L = Math.max(1e-5, d.length()); d.divideScalar(L); const l = clamp(L, Math.abs(a - b) + 1e-4, (a + b) * 0.9998); const p = pole.clone().sub(root); const bend = p.addScaledVector(d, -p.dot(d)); if (bend.length() < 1e-5) bend.set(0, 0, 1); bend.normalize();
  const c = clamp((a * a + l * l - b * b) / (2 * a * l), -1, 1), s = Math.sqrt(1 - c * c), mid = root.clone().addScaledVector(d, c * a).addScaledVector(bend, s * a), end = root.clone().addScaledVector(d, l);
  return { q1: basis(mid.clone().sub(root), bend), q2: basis(end.clone().sub(mid), bend) };
}

export function solve(p: Project, a: Actor, f: number, stage: "fk" | "body" | "full" = "full"): Solved {
  const n = a.name, t = localTime(p, `actor:${n}`, f), m = pose(p, a, f), S = vec3(value(p, `${n}.scale`, t, 1 as number | number[])).map((x) => x * a.scale);
  const size: Record<string, number[]> = {}; for (const b of DATA.bones) { const v = vec3(value(p, `${n}.${b}.scale`, t, 1 as number | number[])); size[b] = v.map((x, i) => x * S[i]); }
  const I = (k: string) => m[POSE.indexOf(k)], slim = DATA.profiles[a.skin].slim, aw = slim ? 3 : 4; const stretch = (l: string) => value(p, `${n}.${l}.stretch`, t, 1);
  const la = (q: string) => 4 * U * size["arm" + q][1] * stretch("limbArm" + q), lf = (q: string) => (4 * size["fore" + q][1] + size["hand" + q][1]) * U * stretch("limbArm" + q), ll = (q: string) => 6 * U * size["leg" + q][1] * stretch("limbLeg" + q), ls = (q: string) => (4 * size["shin" + q][1] + 2 * size["foot" + q][1]) * U * stretch("limbLeg" + q);
  const yaw = value(p, `${n}.yaw`, t, a.yaw), R0 = turn([0, yaw, 0]).multiply(turn(I("spin"))), inv = R0.clone().invert(); const A: Record<string, THREE.Quaternion> = {}, K: typeof A = {}; let low = -2 * U;
  for (const q of "RL") { A[q] = R0.clone().multiply(turn(I("leg" + q))); K[q] = A[q].clone().multiply(turn(I("shin" + q))); for (const x of [-1.6, 1.6]) for (const z of [-2, 2]) low = Math.min(low, V(0, -ll(q), 0).applyQuaternion(A[q]).add(V(x * U * size["foot" + q][0], -ls(q), z * U * size["foot" + q][2]).applyQuaternion(K[q])).applyQuaternion(inv).y); }
  const root = V(...(I("root").map((x) => x * ((S[0] + S[1] + S[2]) / 3)) as [number, number, number])).applyQuaternion(turn([0, yaw, 0])).add(V(...(value(p, `${n}.position`, t, a.at) as [number, number, number])));
  if (a.pivot !== "feet") root.y += ({ hip: 12, center: 16, head: 28 }[a.pivot] ?? 0) * U * (a.scale - S[1]);
  const up = V(0, U * S[1], 0), hip = root.clone().add(V(0, a.plant ? -low : 12 * U * S[1], 0)).sub(up.clone().applyQuaternion(R0)).add(up);
  const locks = p.locks.filter((l) => l.actor === n && l.kind !== "channel"), errors: Solved["errors"] = [];
  if (stage === "full") for (const l of locks) if (l.part?.startsWith("foot")) { const w = lockWeight(l, f), q = l.part[4], L = ll(q) + ls(q); if (w > 0) { const o = hip.clone().add(V((q === "R" ? -2 : 2) * S[0] * U, 0, 0).applyQuaternion(R0)); const need = o.y - (l.to === "ground" ? root.y : 0) - L * 0.9975; if (l.to === "ground" && need > 0) hip.y -= Math.min(need, 0.12 * L) * w; } }
  for (const l of locks) if (l.part === "hip" && stage !== "fk") { const w = lockWeight(l, f); if (w > 0) hip.lerp(point(p, l.to, f), w); }
  const b: Record<string, Bone> = {}, T = R0.clone().multiply(turn(I("torso"))); b.body = { o: hip, q: R0 }; b.torso = { o: hip.clone(), q: T };
  const ofs = (k: string) => value(p, `${n}.${k}.offset`, t, [0, 0, 0]).map((x) => x * U); const hd = () => { const h = ofs("head"); return off(b.torso, h[0], 12 * U * size.torso[1] + h[1], h[2]); }; b.head = { o: hd(), q: T.clone().multiply(turn(I("head"))) };
  const arm = (q: string, x: THREE.Quaternion, y: THREE.Quaternion, o = b["arm" + q].o) => { b["arm" + q] = { o, q: x }; const e = off(b["arm" + q], 0, -la(q), 0); b["fore" + q] = { o: e, q: y }; b["hand" + q] = { o: off(b["fore" + q], 0, -lf(q), 0), q: y }; b["elbow" + q] = { o: e, q: x.clone().slerp(y, 0.5) }; };
  const leg = (q: string, x: THREE.Quaternion, y: THREE.Quaternion, o = b["leg" + q].o) => { b["leg" + q] = { o, q: x }; const e = off(b["leg" + q], 0, -ll(q), 0); b["shin" + q] = { o: e, q: y }; b["foot" + q] = { o: off(b["shin" + q], 0, -ls(q), 0), q: y }; b["knee" + q] = { o: e, q: x.clone().slerp(y, 0.5) }; };
  for (const q of "RL") { const s = q === "R" ? -1 : 1, d = ofs("arm" + q), x = T.clone().multiply(turn(I("arm" + q))); arm(q, x, x.clone().multiply(turn(I("fore" + q))), off(b.torso, s * (4 * size.torso[0] + (aw / 2) * size["arm" + q][0]) * U + d[0], (12 * size.torso[1] - 2 * size["arm" + q][1]) * U + d[1], d[2])); leg(q, A[q], K[q], off(b.body, s * 2 * S[0] * U, 0, 0)); }
  let gaze: Solved["gaze"] = null;
  if (stage !== "fk") for (const l of locks) if (l.kind === "eyes") { const w = lockWeight(l, f); if (w <= 0) continue; const tg = point(p, l.to, f), eye = () => off(b.head, 0, 2 * U * size.head[1], 4 * U * size.head[2]), d = tg.clone().sub(eye()).normalize().applyQuaternion(T.clone().invert()); const yw = (Math.atan2(d.x, Math.max(1e-3, d.z)) * 180) / Math.PI, pt = (-Math.asin(clamp(d.y, -1, 1)) * 180) / Math.PI; b.head.q = b.head.q.clone().slerp(T.clone().multiply(turn([clamp(pt, -38, 38) * l.head, clamp(yw, -68, 68) * l.head, 0])), l.head ? w * l.head ** 0.5 : 0); const c = tg.clone().sub(eye()).applyQuaternion(b.head.q.clone().invert()), r = Math.max(0.05, Math.abs(c.z)); gaze = [clamp(c.x / r / 0.55, -1, 1), clamp(c.y / r / 0.55, -1, 1), w]; }
  if (stage === "full") for (const pre of ["foot", "hand"]) for (const l of locks) {
    if (l.kind !== "limb" || !l.part?.startsWith(pre)) continue; const w = lockWeight(l, f), q = l.part[4]; if (w <= 0) continue; const now = b[l.part].o.clone(); const goal = l.to === "here" ? solve(p, a, l.range[0], "fk").b[l.part].o.clone() : l.to === "ground" ? V(now.x, root.y, now.z) : point(p, l.to, f, (size[l.part][0] + size[l.part][1] + size[l.part][2]) / 3);
    const hand = pre === "hand", o = b[(hand ? "arm" : "leg") + q].o, pole = (hand ? V(q === "R" ? -0.45 : 0.45, -0.35, -0.9).applyQuaternion(T) : V(0, -0.2, 1.2).applyQuaternion(R0)).add(o); const r = twoBone(o, now.clone().lerp(goal, w), hand ? la(q) : ll(q), hand ? lf(q) : ls(q), pole); (hand ? arm : leg)(q, r.q1, r.q2); if (w > 0.999) errors.push({ part: `${n}.${l.part}`, error: b[l.part].o.distanceTo(goal) });
  }
  return { b, size, gaze, errors };
}

// ---- sockets, props and references
const SOCK: Record<string, Record<string, [number[], number[] | null]>> = { can: { grip: [[-0.088, -0.03, -0.07], [-0.783, 0, -0.622]], top: [[0, 0.186, -0.095], [0, 1, 0]], center: [[0, 0, 0], null] }, cube: { grip: [[0, 0.5, 0], [0, 1, 0]], top: [[0, 0.5, 0], [0, 1, 0]], center: [[0, 0, 0], null] }, sofa: { seat: [[0, 0.47, 0.05], null], seatR: [[-0.92, 0.47, 0.05], null], seatL: [[0.92, 0.47, 0.05], null], grip: [[0, 0, 0], null], center: [[0, 0.5, 0], null] }, chair: { seat: [[0, 0.55, 0.02], null], grip: [[0, 0, 0], null], center: [[0, 0.5, 0], null] } };
const sock = (o: Obj, k: string) => { const s = SOCK[o.kind] ?? { grip: [[0, 0, 0], null], center: [[0, 0, 0], null] }; return s[k] ?? s.grip; };
export function objectPose(p: Project, o: Obj, f: number): { o: THREE.Vector3; q: THREE.Quaternion; s: number[] } {
  const t = localTime(p, `prop:${o.name}`, f), s = vec3(value(p, `${o.name}.scale`, t, 1 as number | number[])), ks = o.parents; let i = 0; ks.forEach((k, j) => { if (k.t <= f) i = j; });
  const att = (j: number): Bone => { const k = ks[j], fr = (ff: number): Bone => (k.parent ? frame(p, k.parent, ff) : { o: V(), q: new THREE.Quaternion() }); if (k.preserve && j) { const w0 = objectAt(j - 1, k.t), F = fr(k.t), G = fr(f), iq = F.q.clone().invert(); return { o: w0.o.clone().sub(F.o).applyQuaternion(iq).applyQuaternion(G.q).add(G.o), q: G.q.clone().multiply(iq).multiply(w0.q) }; } const G = fr(f), q = turn(value(p, `${o.name}.rotation`, t, k.rotation)), Q = k.world ? q : G.q.clone().multiply(q), P = V(...(value(p, `${o.name}.position`, t, k.offset) as [number, number, number])); if (!k.world) P.applyQuaternion(G.q); P.add(G.o); if (k.socket) { const a = sock(o, o.pivot)[0], b = sock(o, k.socket)[0]; P.add(V(...(a.map((x, c) => (x - b[c]) * s[c]) as [number, number, number])).applyQuaternion(Q)); } return { o: P, q: Q }; };
  const objectAt = (j: number, ff: number): Bone => { const q = objectPose(p, { ...o, parents: ks.slice(0, j + 1) }, ff - 1e-6); return { o: q.o, q: q.q }; };
  let r = att(i); const nx = ks[i + 1]; if (nx?.glide) { const w = smooth((f - ks[i].t) / Math.max(1e-6, nx.t - ks[i].t)), z = att(i + 1); r = { o: r.o.lerp(z.o, w), q: r.q.slerp(z.q, w) }; } else if (i && ks[i].blend) { const w = smooth((f - ks[i].t) / ks[i].blend); if (w < 1) { const z = att(i - 1); r = { o: z.o.lerp(r.o, w), q: z.q.slerp(r.q, w) }; } }
  return { ...r, s };
}
export function frame(p: Project, ref: string, f: number): Bone {
  const q = ref.split("."), o = p.objects.find((x) => x.name === q[0]); if (o) { const r = objectPose(p, o, f); return { o: q[1] ? point(p, ref, f) : r.o, q: r.q }; }
  const a = p.actors.find((x) => x.name === q[0]); if (!a) return { o: V(0, 1.4, 0), q: new THREE.Quaternion() }; const k = DATA.aliases[q[1]] ?? q[1] ?? "head", limb = /^(arm|fore|hand|leg|shin|foot|elbow|knee|feet)/.test(k), r = solve(p, a, f, q[2] === "fk" ? "fk" : limb ? "full" : "body"), h = r.b.head, z = r.size.head;
  if (k === "eyes") return { o: off(h, 0, 2 * U * z[1], 4 * U * z[2]), q: h.q }; if (k === "mouth") return { o: off(h, 0, 0.55 * U * z[1], 4.1 * U * z[2]), q: h.q }; if (k === "head") return { o: off(h, 0, 4 * U * z[1], 0), q: h.q }; if (k === "feet") return { o: r.b.footR.o.clone().lerp(r.b.footL.o, 0.5), q: r.b.body.q };
  if (k === "torso") return { o: h.o.clone().sub(V(0, 4 * U * Math.cbrt(r.size.body[0] * r.size.body[1] * r.size.body[2]), 0).applyQuaternion(r.b.torso.q)), q: r.b.torso.q }; return r.b[k] ?? r.b.head;
}
export function point(p: Project, ref: string, f: number, handSize?: number): THREE.Vector3 {
  if (/^[[(]/.test(ref)) { const s = ref.slice(1, -1).split(","); if (/^-?[\d.]/.test(s[0])) return V(...(s.map(Number) as [number, number, number])); const c = V(); s.forEach((x) => c.add(point(p, x.trim(), f))); return c.divideScalar(s.length); }
  const [h, k] = ref.split("."), o = p.objects.find((x) => x.name === h); if (o) { const r = objectPose(p, o, f), piv = sock(o, o.pivot)[0], [q, n] = sock(o, k ?? "center"), w = V(...(q.map((x, i) => (x - piv[i]) * r.s[i]) as [number, number, number])).applyQuaternion(r.q).add(r.o); if (n && handSize !== undefined) w.add(V(...(n as [number, number, number])).multiplyScalar(2 * U * handSize).applyQuaternion(r.q)); return w; }
  return frame(p, ref, f).o.clone();
}

// ---- camera
export type Cam = { eye: THREE.Vector3; target: THREE.Vector3; fov: number; roll: number; approx: boolean };
const RING: Record<string, { a: [number, number] | number; r: [number, number] | number; h: [number, number] | number }> = { orbit: { a: [0, 180], r: 3.4, h: 0 }, arc: { a: [-38, 38], r: 3.4, h: 0 }, push: { a: 0, r: [5, 1.45], h: 0 }, pull: { a: 0, r: [1.45, 5], h: 0 }, dolly: { a: 0, r: [6, 2.5], h: 0 }, crane: { a: 0, r: 3.4, h: [-0.65, 4.5] }, low: { a: 0, r: 3.4, h: -1.18 }, tracking: { a: 0, r: 3.4, h: -1.18 }, whip: { a: [-65, 65], r: 3.4, h: 0 }, flyby: { a: [-80, 88], r: 3.4, h: [1.6, -0.7] }, rise: { a: [-40, 200], r: 3.6, h: [-0.6, 2.6] }, orbital_rise: { a: [-40, 200], r: 3.6, h: [-0.6, 2.6] }, counter: { a: [40, -40], r: 3.4, h: 0.2 }, counter_orbit: { a: [40, -40], r: 3.4, h: 0.2 }, bullet: { a: [-70, 190], r: 2.8, h: [0.1, 0.7] }, bullet_time: { a: [-70, 190], r: 2.8, h: [0.1, 0.7] }, spiral: { a: [0, 320], r: [4.8, 2.2], h: [-0.6, 2.6] }, crash_zoom: { a: 0, r: 4.5, h: 0.1 }, reveal: { a: [-75, 12], r: [1.5, 5.2], h: [-0.7, 1.4] } };
export function camera(p: Project, f: number, aspect: number): Cam {
  const t = localTime(p, "camera", f), d = [...p.dirs].reverse().find((x) => x.range[0] <= f && f <= x.range[1]) ?? [...p.dirs].filter((x) => x.range[1] < f).pop(); let c: Cam = { eye: V(0, 1.7, 5.2), target: V(0, 1.4, 0), fov: 46, roll: 0, approx: false }; const T = (x: number) => Math.tan((x * Math.PI) / 360); let dolly = false;
  if (d) {
    const tt = clamp(t, d.range[0], d.range[1]), u = ease(d.ease, (tt - d.range[0]) / Math.max(1e-6, d.range[1] - d.range[0]), p.curves), g = (k: string, z: number | [number, number]) => { const v = (d.opt[k] as number | [number, number]) ?? z; return Array.isArray(v) ? v[0] + (v[1] - v[0]) * u : v; }, P = d.target ? point(p, d.target, tt) : V(0, 1.5, 0), ang = (g("angle", (RING[d.mode] ?? { a: 0 }).a) * Math.PI) / 180; c = { eye: V(), target: P, fov: g("fov", 50), roll: g("bank", 0), approx: false };
    if (d.mode === "static" || d.mode === "matchcut" || d.mode === "match_cut") { c.eye.set(...((d.opt.eye as [number, number, number]) ?? [0, 1.6, 5])); if (d.opt.look) c.target = V(...(d.opt.look as [number, number, number])); }
    else if (d.mode === "dollyzoom" || d.mode === "dolly_zoom") { dolly = true; const f0 = Array.isArray(d.opt.fov) ? (d.opt.fov as number[])[0] : 50; c.fov = value(p, "camera.fov", t, g("fov", 50)); const r = ((d.opt.radius as number) ?? 4) * (T(value(p, "camera.fov", d.range[0], f0)) / T(c.fov)); c.eye.copy(P).add(V(Math.sin(ang) * r, 0, Math.cos(ang) * r)); }
    else if (["chase", "third", "shoulder", "steadicam", "follow", "thirdperson", "swap", "shoulder_swap"].includes(d.mode)) { const q = frame(p, d.target ?? "", tt).q, w = V(0, 0, 1).applyQuaternion(q); w.y = 0; if (w.length() < 1e-3) w.set(0, 0, 1); w.normalize(); const s = V(0, 1, 0).cross(w); c.eye.copy(P).addScaledVector(w, -g("radius", 3.5)).addScaledVector(s, g("side", d.mode === "shoulder" ? 0.54 : 0)).add(V(0, g("height", 0.45), 0)); c.target = P.clone().add(w); }
    else if (Array.isArray(d.opt.points)) { const cv = new THREE.CatmullRomCurve3((d.opt.points as number[][]).map((x) => V(...(x as [number, number, number])))); c.eye = cv.getPointAt(clamp(u)); if (!d.target || d.mode === "drone" || d.mode === "fly") c.target = c.eye.clone().add(cv.getTangentAt(clamp(u)).multiplyScalar(2)); }
    else { const r = RING[d.mode]; c.approx = !r; const z = r ?? RING.orbit; c.eye.copy(P).add(V(Math.sin(ang) * g("radius", z.r), g("height", z.h), Math.cos(ang) * g("radius", z.r))); }
  }
  if (!dolly) { const mm = value(p, "camera.focal", t, 0); c.fov = mm ? (360 / Math.PI) * Math.atan(value(p, "camera.sensor", t, 24) / (2 * mm)) : value(p, "camera.fov", t, c.fov); } c.roll += value(p, "camera.roll", t, 0);
  const k = value(p, "camera.distance", t, 1); if (k !== 1) c.eye.sub(c.target).multiplyScalar(k).add(c.target);
  for (const l of p.locks as Lock[]) if (l.kind === "camera") { const w = l.blend || l.strength < 1 ? lockWeight(l, f) : +(f >= l.range[0] && f <= l.range[1]); if (w <= 0) continue; const P = point(p, l.to, f), aim = aimAt(c.eye, P, c.fov, c.roll, l.anchor, aspect); c.target.lerp(aim, w); }
  return c;
}
export function view(c: Cam) { const f = c.target.clone().sub(c.eye).normalize(), r0 = f.clone().cross(V(0, 1, 0)).normalize(), u0 = r0.clone().cross(f), k = (c.roll * Math.PI) / 180; return { f, r: r0.clone().multiplyScalar(Math.cos(k)).addScaledVector(u0, Math.sin(k)), u: u0.clone().multiplyScalar(Math.cos(k)).addScaledVector(r0, -Math.sin(k)) }; }
function aimAt(eye: THREE.Vector3, P: THREE.Vector3, fov: number, roll: number, an: [number, number], aspect: number) {
  const d = P.clone().sub(eye), L = d.length(), lens = 2 * Math.tan((fov * Math.PI) / 360), gx = (an[0] - 0.5) * lens * aspect, gy = (0.5 - an[1]) * lens; let y = Math.atan2(d.x, d.z), q = Math.asin(clamp(d.y / L, -0.999, 0.999)); const dir = (a: number, b: number) => V(Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b));
  const err = (a: number, b: number) => { const v = view({ eye: V(), target: dir(a, b), fov, roll, approx: false }), z = Math.max(1e-6, d.dot(v.f)); return [d.dot(v.r) / z - gx, d.dot(v.u) / z - gy]; };
  for (let i = 0; i < 10; i++) { const e = err(y, q), h = 1e-5, a = err(y + h, q), b = err(y, q + h), j = [(a[0] - e[0]) / h, (b[0] - e[0]) / h, (a[1] - e[1]) / h, (b[1] - e[1]) / h], D = j[0] * j[3] - j[1] * j[2]; if (Math.abs(D) < 1e-9 || Math.max(Math.abs(e[0]), Math.abs(e[1])) < 1e-7) break; y += clamp((-e[0] * j[3] + e[1] * j[1]) / D, -0.6, 0.6); q = clamp(q + clamp((e[0] * j[2] - e[1] * j[0]) / D, -0.6, 0.6), -1.55, 1.55); }
  return eye.clone().add(dir(y, q).multiplyScalar(L));
}

// ---- face parts (same construction as face7.rows, pixel mode)
export type Part = [x: number, y: number, dz: number, w: number, h: number, d: number, col: number[], glow?: number];
const lin = (c: number[]) => c.slice(0, 3).map((x) => (x / 255 <= 0.04045 ? x / 255 / 12.92 : ((x / 255 + 0.055) / 1.055) ** 2.4)); const mul = (a: number[], b: number[] | number) => a.map((x, i) => x * (Array.isArray(b) ? b[i] : b));
export function faceParts(p: Project, a: Actor, f: number, gaze: Solved["gaze"]): Part[] {
  const pr = DATA.profiles[a.skin], c = faceValues(p, a, f), out: Part[] = [], B = (...q: Part) => { if (q[3] >= 0.012 && q[4] >= 0.012) out.push(q); }; if (gaze) { c["gaze.x"] += (gaze[0] - c["gaze.x"]) * gaze[2]; c["gaze.y"] += (gaze[1] - c["gaze.y"]) * gaze[2]; }
  const skin = lin(pr.skin), dark = mul(lin(pr.brow), 0.55), [y0, y1] = pr.eyeY, [x0, x1] = pr.eyeX, es = c["eyes.scale"];
  for (const [q, s] of [["L", 1], ["R", -1]] as const) {
    let w = (x1 - x0) * es, h = (y1 - y0) * es; const cx = (s * (x0 + x1)) / 2, cy = (y0 + y1) / 2; w = Math.min(w, 2 * Math.min(Math.abs(cx) - 0.12, 3.92 - Math.abs(cx))); if (es > 1) h = Math.min(h, 2 * Math.min(cy - 0.92, 3.75 - cy)); const L = cx - w / 2, bot = cy - h / 2, top = cy + h / 2; B(cx, cy, 0.02, w, h, 0.05, lin(q === "L" ? pr.scleraL : pr.scleraR));
    const ps = c["pupil.size"], iw = clamp(w * 0.5 * ps, 0.2, w * 0.92), ih = clamp(ps < 1 ? h * (0.5 + 0.5 * ps) : h, 0.3, h), ix = L + (w - iw) * clamp((s > 0 ? 0 : 1) + c["gaze.x"]) + iw / 2, iy = ih < h - 1e-6 ? clamp(cy + c["gaze.y"] * h * 0.28, bot + ih / 2, top - ih / 2) : cy, sh = c["gaze.y"] * h * 0.2, col = q === "L" ? pr.irisL : pr.irisR; B(ix, (iy + ih / 2 + cy + sh) / 2, 0.05, iw, Math.max(0.02, iy + ih / 2 - cy - sh), 0.05, lin(col[0]), c["iris.glow"]); B(ix, (iy - ih / 2 + cy + sh) / 2, 0.05, iw, Math.max(0.02, cy + sh - iy + ih / 2), 0.05, lin(col[1]), c["iris.glow"]);
    if (c.catchlight > 0.05) B(ix - iw * 0.22, clamp(cy + h * 0.24 + sh, bot + 0.15, top - 0.16), 0.11, 0.3, 0.3, 0.05, [0.95, 0.97, 1], 0.3); const lo = clamp(c[`lid${q}.squint`] * 0.36 + 0.08 * c.cheek); let up = clamp(c[`lid${q}.close`]); up = up < 0.97 ? Math.min(up, 1 - lo) : 1; const lid = mul(skin, [0.9, 0.84, 0.82]);
    if (up > 0.02) { B(cx, top - (up * h) / 2, 0.15, w + 0.03, up * h, 0.06, lid); B(cx, Math.max(bot + 0.09, top - up * h), 0.19, w + 0.05, 0.2, 0.05, mul(dark, 0.8)); } if (lo > 0.02 && up < 0.98) B(cx, bot + (lo * h) / 2 - 0.01, 0.15, w + 0.03, lo * h, 0.06, mul(skin, [0.97, 0.9, 0.88]));
    const ln = (x1 - x0 + 0.08) * (1 - c[`brow${q}.compress`]) * c[`brow${q}.scale`], xi = x0 + c["brow.separation"] - 0.04, Y = (u: number) => pr.browY + c[`brow${q}.inner`] * (1 - u) + c[`brow${q}.outer`] * u + c[`brow${q}.bend`] * 2.8 * u * (1 - u) + Math.tan((c[`brow${q}.angle`] * Math.PI) / 180) * (u - 0.5) * ln; for (let i = 0; i < 3; i++) { const u = (i + 0.5) / 3; B(s * (xi + ln * u), clamp((Y(i / 3) + Y((i + 1) / 3)) / 2, 2.7, 6.5), pr.browDepth - 4 + 0.004 * i, (ln / 3) * 1.08, 0.44 * c[`brow${q}.scale`] * (i === 2 ? 0.78 : 1), 0.09, dark); }
    if (c.cheek > 0.04) B(s * 2.55, 0.74 + 0.16 * c.cheek, 0.015 + 0.05 * c.cheek, 1.7, 0.5 + 0.28 * c.cheek, 0.05, mul(skin, [1, 0.93 - 0.05 * c.cheek, 0.9 - 0.06 * c.cheek]));
  }
  const ms = c["mouth.scale"], rd = c["mouth.round"], pz = c["mouth.press"], op = c["jaw.open"] * (1 - pz), W = pr.mouthWidth * c["mouth.width"] * (1 - 0.4 * rd) * ms, H = op * (1.38 + 0.12 * rd) * ms, js = (c["jaw.rotate"] / 14) * 0.28, line = pr.lip ? mul(lin(pr.lip), 0.62) : mul(skin, [0.22, 0.085, 0.07]), drop = op * 0.86 * ms, mx = pr.mouth[0] + c["mouth.x"], my = pr.mouth[1] + c["mouth.y"];
  if (op > 0.015) B(js * op, (0.3 - drop) / 2 - 0.01, -0.62, 4.5, 0.3 + drop, 1.36, mul(skin, [0.96, 0.9, 0.88]));
  for (let i = 0; i < 7; i++) { const u = ((i + 0.5) / 7) * 2 - 1, q = Math.abs(u), cn = u > 0 ? c["mouth.cornerL"] : c["mouth.cornerR"], yy = my + 0.4 * ms * cn * q ** 1.7 - 0.035 * (c["mouth.cornerL"] + c["mouth.cornerR"]), bow = Math.sqrt(Math.max(0, 1 - q ** (2 + 1.2 * (1 - rd)))), cw = (W / 7) * 1.07, x = mx + (u * W) / 2, tp = Math.min(yy + H * 0.34 * bow, y0 - 0.03), bt = yy - H * 0.66 * bow - js * u * op * 0.5, hh = tp - bt, lw = 0.13 * ms, xb = x + js * op * 0.5; if (hh > 0.05) { B((x + xb) / 2, (tp + bt) / 2, 0.06, cw, hh, 0.05, [0.04, 0.007, 0.01]); const te = Math.min(hh * 0.36, 0.3 * ms * c["mouth.teeth"] * Math.min(1, op * 2.6)) * bow ** 0.4; if (te > 0.03 && q < 0.86) B(x, tp - te / 2 - 0.03, 0.09, cw * 0.93, te, 0.05, [0.8, 0.77, 0.7]); const tg = (0.1 + 0.34 * c["mouth.tongue"]) * hh * bow; if (tg > 0.03 && q < 0.72) B(xb, bt + tg / 2 + 0.02, 0.085, cw, tg, 0.05, [0.42, 0.075, 0.07]); B(x, tp + lw * 0.2, 0.125, cw, lw * 0.72, 0.05, mul(line, 1.25)); B(xb, bt - lw * 0.15, 0.125, cw, lw, 0.06, mul(line, 1.7)); } else B(x, yy, 0.1, cw, lw * (q < 0.7 ? 1.15 : 0.9), 0.05, line); }
  return out;
}
