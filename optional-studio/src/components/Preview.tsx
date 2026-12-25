"use client";
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { DATA, value, localTime, type Project } from "@/lib/d7";
import { camera, faceParts, objectPose, point, solve, view } from "@/lib/rig";

const U = 1 / 16;
function box(u: number, v: number, w: number, h: number, d: number, voff = 0) {
  const g = new THREE.BoxGeometry(1, 1, 1), at = g.getAttribute("uv") as THREE.BufferAttribute; const f = [[u + d + w, v + d + voff, d, h], [u, v + d + voff, d, h], [u + d, v, w, d], [u + d + w, v, w, d], [u + d, v + d + voff, w, h], [u + 2 * d + w, v + d + voff, w, h]];
  f.forEach(([x, y, a, b], i) => { [[0, 0], [1, 0], [0, 1], [1, 1]].forEach(([p, q], j) => at.setXY(i * 4 + j, (x + p * a) / 64, 1 - (y + q * b) / 64)); }); return g;
}
type Limb = { mesh: THREE.Mesh; bone: string; size: string; off: number[]; dims: number[]; grow: number };
type World = { r: THREE.WebGLRenderer; s: THREE.Scene; c: THREE.PerspectiveCamera; o: OrbitControls; g: THREE.Group; tex: Map<string, THREE.Texture>; actors: Map<string, { limbs: Limb[]; face: THREE.Mesh[] }>; objs: Map<string, { g: THREE.Group; piv: number[] }>; key: string };
const ITEM: Record<string, number[]> = { can: [-0.088, -0.03, -0.07], cube: [0, 0.5, 0], sofa: [0, 0, 0], chair: [0, 0, 0] };

export default function Preview({ project, frame, aspect, free, guides, onError }: { project: Project; frame: number; aspect: number; free: boolean; guides: boolean; onError?: (m: string) => void }) {
  const host = useRef<HTMLDivElement>(null), world = useRef<World | null>(null), last = useRef({ project, frame, aspect, free, guides });
  const draw = () => {
    const w = world.current; if (!w) return; const { project: p, frame: f, aspect: as, free: fr, guides: gd } = last.current; const key = JSON.stringify([p.actors.map((a) => [a.name, a.skin]), p.objects.map((o) => [o.name, o.kind, o.color, o.pivot]), p.blocks, p.lights]); if (key !== w.key) build(w, p, key, () => draw());
    for (const a of p.actors) {
      const h = w.actors.get(a.name); if (!h) continue; const s = solve(p, a, f), on = value(p, `${a.name}.visible`, localTime(p, `actor:${a.name}`, f), true);
      for (const l of h.limbs) { const b = s.b[l.bone], z = s.size[l.size]; l.mesh.visible = on; l.mesh.position.set(l.off[0] * U * z[0], l.off[1] * U * z[1], l.off[2] * U * z[2]).applyQuaternion(b.q).add(b.o); l.mesh.quaternion.copy(b.q); l.mesh.scale.set((l.dims[0] + l.grow) * U * z[0], (l.dims[1] + l.grow) * U * z[1], (l.dims[2] + l.grow) * U * z[2]); }
      const ps = faceParts(p, a, f, s.gaze), hd = s.b.head, z = s.size.head; h.face.forEach((m, i) => { const q = ps[i]; m.visible = on && !!q; if (!q) return; m.position.set(q[0] * U * z[0], q[1] * U * z[1], (4 + q[2]) * U * z[2]).applyQuaternion(hd.q).add(hd.o); m.quaternion.copy(hd.q); m.scale.set(q[3] * U * z[0], q[4] * U * z[1], q[5] * U * z[2]); const mt = m.material as THREE.MeshLambertMaterial; mt.color.setRGB(q[6][0], q[6][1], q[6][2]); mt.emissive.setRGB(q[6][0], q[6][1], q[6][2]).multiplyScalar(q[7] ?? 0); });
    }
    for (const o of p.objects) { const h = w.objs.get(o.name); if (!h) continue; const q = objectPose(p, o, f), owner = p.actors.find((a) => a.name === o.with); h.g.visible = value(p, `${o.name}.visible`, f, true) && (!owner || value(p, `${owner.name}.visible`, f, true)); h.g.position.copy(q.o); h.g.quaternion.copy(q.q); h.g.scale.set(q.s[0], q.s[1], q.s[2]); }
    if (!fr) { const c = camera(p, f, as), v = view(c); w.c.position.copy(c.eye); w.c.up.copy(v.u); w.c.lookAt(c.target); w.c.fov = c.fov; w.o.target.copy(c.target); } else w.c.up.set(0, 1, 0);
    w.c.aspect = as; w.c.updateProjectionMatrix(); w.r.render(w.s, w.c);
    const cv = host.current?.querySelector<HTMLCanvasElement>("canvas[data-guides]"); if (cv) { const W = (cv.width = cv.clientWidth * 2), H = (cv.height = cv.clientHeight * 2), x = cv.getContext("2d")!; x.clearRect(0, 0, W, H); if (gd) { x.lineWidth = 2; x.strokeStyle = "rgba(255,214,90,.8)"; x.strokeRect(W * 0.05, H * 0.05, W * 0.9, H * 0.9); x.strokeStyle = "rgba(120,220,255,.7)"; x.strokeRect(W * 0.1, H * 0.1, W * 0.8, H * 0.8); w.c.updateMatrixWorld(); for (const l of p.locks) { if (f < l.range[0] || f > l.range[1] || !l.to || l.to === "here" || l.to === "ground") continue; const q = point(p, l.to, f).project(w.c); if (q.z > 1) continue; const X = ((q.x + 1) / 2) * W, Y = ((1 - q.y) / 2) * H; x.strokeStyle = l.kind === "camera" ? "#7dd3fc" : "#86efac"; x.beginPath(); x.moveTo(X - 14, Y); x.lineTo(X + 14, Y); x.moveTo(X, Y - 14); x.lineTo(X, Y + 14); x.stroke(); x.fillStyle = x.strokeStyle; x.font = "22px ui-monospace,monospace"; x.fillText(l.to, X + 16, Y - 10); } } }
  };
  useEffect(() => {
    const el = host.current!; let r: THREE.WebGLRenderer; try { r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); } catch { onError?.("This browser could not start WebGL. Editing, saving and headless rendering still work."); return; }
    r.setPixelRatio(Math.min(2, window.devicePixelRatio)); el.prepend(r.domElement); r.domElement.className = "absolute inset-0 h-full w-full"; const s = new THREE.Scene(); s.background = new THREE.Color(0x141920); s.fog = new THREE.Fog(0x141920, 14, 60); const c = new THREE.PerspectiveCamera(46, 1, 0.03, 300), o = new OrbitControls(c, r.domElement); o.addEventListener("change", () => { if (last.current.free) { r.render(s, c); } });
    const g = new THREE.Group(); s.add(g); world.current = { r, s, c, o, g, tex: new Map(), actors: new Map(), objs: new Map(), key: "" }; const fit = () => { r.setSize(el.clientWidth, el.clientHeight, false); draw(); }; const ob = new ResizeObserver(fit); ob.observe(el); fit();
    return () => { ob.disconnect(); o.dispose(); r.dispose(); r.domElement.remove(); world.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { last.current = { project, frame, aspect, free, guides }; if (world.current) world.current.o.enabled = free; draw(); });
  return <div ref={host} className="relative h-full w-full overflow-hidden bg-[#141920]"><canvas data-guides className="pointer-events-none absolute inset-0 h-full w-full" /></div>;
}

function build(w: World, p: Project, key: string, redraw: () => void) {
  w.key = key; w.g.traverse((x) => { if (x instanceof THREE.Mesh) { x.geometry.dispose(); (x.material as THREE.Material).dispose(); } }); w.g.clear(); w.actors.clear(); w.objs.clear();
  const L = (x: THREE.Object3D) => (w.g.add(x), x); L(new THREE.HemisphereLight(0xdfe8ff, 0x3a332e, 1.7)); const d = new THREE.DirectionalLight(0xfff1dd, 2.1); d.position.set(-3, 6, 7); L(d); for (const l of p.lights) { const q = new THREE.PointLight(new THREE.Color(...(l.color as [number, number, number])), l.power * 1.6, 16, 1.6); q.position.set(l.at[0], l.at[1], l.at[2]); L(q); }
  const mat = (c: number | THREE.Color, e = 0) => { const m = new THREE.MeshLambertMaterial({ color: c }); if (e) m.emissive.copy(m.color).multiplyScalar(e); return m; };
  if (!p.blocks.length) { const grid = new THREE.GridHelper(20, 20, 0x3a4656, 0x27303c); L(grid); }
  for (const b of p.blocks) { const lo = b.at.map((x, i) => Math.min(x, b.to[i])), hi = b.at.map((x, i) => Math.max(x, b.to[i]) + 1), col = /lantern|glow/.test(b.name) ? 0xcdeff2 : /deepslate/.test(b.name) ? 0x3a3a42 : /oak|planks/.test(b.name) ? 0x8a6237 : 0x7b7f86; const m = new THREE.Mesh(new THREE.BoxGeometry(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]), mat(col, /lantern|glow/.test(b.name) ? 0.8 : 0)); m.position.set((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2); L(m); const e = new THREE.GridHelper(1, 1); e.dispose(); if (hi[1] - lo[1] === 1 && hi[0] - lo[0] === hi[2] - lo[2]) { const q = new THREE.GridHelper(hi[0] - lo[0], hi[0] - lo[0], 0x565b63, 0x565b63); q.position.set(m.position.x, hi[1] + 0.004, m.position.z); L(q); } }
  for (const a of p.actors) {
    let t = w.tex.get(a.skin); if (!t) { const cv = document.createElement("canvas"); cv.width = cv.height = 64; t = new THREE.CanvasTexture(cv); t.magFilter = t.minFilter = THREE.NearestFilter; t.generateMipmaps = false; t.colorSpace = THREE.SRGBColorSpace; w.tex.set(a.skin, t); const im = new Image(), tt = t; im.onload = () => { const x = cv.getContext("2d")!; x.drawImage(im, 0, 0); const pr = DATA.profiles[a.skin]; x.fillStyle = `rgb(${pr.skin.join(",")})`; for (const s of [-pr.eyeX[1], pr.eyeX[0]]) x.fillRect(12 + s, 16 - pr.eyeY[1], pr.eyeX[1] - pr.eyeX[0], pr.eyeY[1] - pr.eyeY[0]); tt.needsUpdate = true; redraw(); }; im.src = `/skins/${a.skin}.png`; }
    const slim = DATA.profiles[a.skin].slim ? 3 : 4, limbs: Limb[] = []; const add = (u: number, v: number, u2: number, v2: number, dims: number[], bone: string, size: string, off: number[], voff = 0, grow = 0.52, sh = 0) => { for (const [x, y, gr] of [[u, v, -sh], [u2, v2, grow]]) { const m = new THREE.Mesh(box(x, y, dims[0], dims[1], dims[2], voff), new THREE.MeshLambertMaterial({ map: t, alphaTest: 0.4, side: gr > 0 ? THREE.DoubleSide : THREE.FrontSide })); w.g.add(m); limbs.push({ mesh: m, bone, size, off, dims, grow: gr }); } };
    add(16, 16, 16, 32, [8, 12, 4], "torso", "torso", [0, 6, 0]); add(0, 0, 32, 0, [8, 8, 8], "head", "head", [0, 4, 0], 0, 1);
    for (const q of ["R", "L"]) { const [u, v, u2, v2] = q === "L" ? [32, 48, 48, 48] : [40, 16, 40, 32], [x, y, x2, y2] = q === "L" ? [16, 48, 0, 48] : [0, 16, 0, 32]; add(u, v, u2, v2, [slim, 6, 4], "arm" + q, "arm" + q, [0, -1, 0]); add(u, v, u2, v2, [slim, 6, 4], "fore" + q, "fore" + q, [0, -3, 0], 6, 0.52, 0.02); add(x, y, x2, y2, [4, 6, 4], "leg" + q, "leg" + q, [0, -3, 0], 0, 0.5); add(x, y, x2, y2, [4, 6, 4], "shin" + q, "shin" + q, [0, -3, 0], 6, 0.5, 0.02); }
    const g1 = new THREE.BoxGeometry(1, 1, 1), face = Array.from({ length: 72 }, () => { const m = new THREE.Mesh(g1, new THREE.MeshLambertMaterial()); m.visible = false; w.g.add(m); return m; }); w.actors.set(a.name, { limbs, face });
  }
  for (const o of p.objects) {
    const g = new THREE.Group(), piv = o.pivot === "center" ? [0, 0, 0] : o.pivot === "top" && o.kind === "can" ? [0, 0.186, -0.095] : ITEM[o.kind] ?? [0, 0, 0], B = (geo: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number) => { const q = new THREE.Mesh(geo, m); q.position.set(x - piv[0], y - piv[1], z - piv[2]); g.add(q); return q; }; const col = o.color ? new THREE.Color(...(o.color as [number, number, number])) : new THREE.Color(0x8b5a3c);
    if (o.kind === "can") { B(new THREE.CylinderGeometry(0.113, 0.113, 0.326, 12), mat(0xe0231e, 0.12), 0, 0, 0); for (const y of [-0.169, 0.169]) B(new THREE.CylinderGeometry(0.102, 0.102, 0.02, 12), mat(0xd5d8de), 0, y, 0); B(new THREE.BoxGeometry(0.07, 0.19, 0.01), mat(0xf4ece0), 0, 0, 0.112); B(new THREE.BoxGeometry(0.05, 0.01, 0.06), mat(0x111111), 0, 0.182, 0.02); }
    else if (o.kind === "sofa") { B(new THREE.BoxGeometry(3.2, 0.45, 1.2), mat(col), 0, 0.23, 0); B(new THREE.BoxGeometry(3.2, 1, 0.3), mat(col), 0, 0.7, -0.45); }
    else if (o.kind === "chair") { B(new THREE.BoxGeometry(0.9, 0.14, 0.9), mat(col), 0, 0.48, 0); B(new THREE.BoxGeometry(0.9, 0.9, 0.14), mat(col), 0, 1, -0.38); }
    else if (o.kind === "cube") B(new THREE.BoxGeometry(1, 1, 1), mat(o.color ? col : 0x9aa0a8), 0, 0, 0); else B(new THREE.BoxGeometry(0.07, 1.1, 0.05), mat(0x9fd8ff, 0.3), 0, 0.5, 0);
    w.g.add(g); w.objs.set(o.name, { g, piv });
  }
}
