"use client";
import { useRef, useState } from "react";
import { at, moveKey, type Layer, type Project } from "@/lib/d7";

const W = 1000, H = 150;
export default function Curves({ project: p, text, frame, layer, onSeek, onText, onCommit }: { project: Project; text: string; frame: number; layer: Layer | null; onSeek: (f: number) => void; onText: (t: string) => void; onCommit: () => void }) {
  const svg = useRef<SVGSVGElement>(null), [drag, setDrag] = useState<{ i: number; lo: number; hi: number; line: number } | null>(null);
  const N = Math.max(1, p.frames), X = (f: number) => (f / N) * W;
  const nums = layer ? layer.keys.flatMap((k) => (Array.isArray(k[1]) ? k[1] : typeof k[1] === "number" ? [k[1]] : [])) : []; let lo = nums.length ? Math.min(...nums) : 0, hi = nums.length ? Math.max(...nums) : 1; if (hi - lo < 1e-6) { lo -= 0.5; hi += 0.5; } const pad = (hi - lo) * 0.15; lo -= pad; hi += pad; if (drag) { lo = drag.lo; hi = drag.hi; }
  const Y = (v: number) => H - 12 - ((v - lo) / (hi - lo)) * (H - 24), dims = nums.length && layer && Array.isArray(layer.keys[0][1]) ? layer.keys[0][1].length : 1, col = ["#ff8a78", "#86efac", "#7dd3fc"];
  const src = layer ? text.split("\n")[layer.line - 1] ?? "" : "", m = /keys=\[([^\]]*)\]/.exec(src), sameLine = !!layer && !!m && !/[(@]/.test(m[1]) && m[1].split(",").length === layer.keys.length, edit = sameLine && dims === 1 && nums.length > 0;
  const pos = (e: React.PointerEvent) => { const r = svg.current!.getBoundingClientRect(); return [((e.clientX - r.left) / r.width) * N, hi - (((e.clientY - r.top) / r.height) * H - 12) / (H - 24) * (hi - lo)] as const; };
  const paths = Array.from({ length: layer && nums.length ? dims : 0 }, (_, c) => Array.from({ length: 251 }, (_, i) => { const v = at(layer!.keys, (i / 250) * N, p.curves, layer!.after); return `${i ? "L" : "M"}${((i / 250) * W).toFixed(1)} ${Y(Array.isArray(v) ? v[c] : Number(v)).toFixed(1)}`; }).join(""));
  return (
    <div>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="block h-[150px] w-full touch-none select-none bg-[#0f1318]" role="img" aria-label={layer ? `Curve of ${layer.path}` : "Timeline"}
        onPointerDown={(e) => { const [f] = pos(e); svg.current!.setPointerCapture(e.pointerId); const i = edit ? layer!.keys.findIndex((k) => Math.abs(X(k[0]) - X(f)) < 9 && Math.abs(Y(k[1] as number) - Y(pos(e)[1])) < 14) : -1; if (i >= 0) setDrag({ i, lo, hi, line: layer!.line }); else onSeek(Math.max(0, Math.min(N - 1, Math.round(f)))); }}
        onPointerMove={(e) => { if (!e.buttons) return; const [f, v] = pos(e); if (drag) onText(moveKey(text, drag.line, drag.i, f, v)); else onSeek(Math.max(0, Math.min(N - 1, Math.round(f)))); }} onPointerUp={() => { if (drag) { setDrag(null); onCommit(); } }}>
        {Array.from({ length: Math.floor(N / 12) + 1 }, (_, i) => <line key={i} x1={X(i * 12)} x2={X(i * 12)} y1={0} y2={H} stroke={i % 5 ? "#1a212a" : "#2b3541"} vectorEffect="non-scaling-stroke" />)}
        {p.events.map((e, i) => <rect key={i} x={X(e.t)} y={0} width={Math.max(2, X(e.duration))} height={H} fill="#ffd35c" opacity={0.22}><title>{`${e.name} at ${e.t}`}</title></rect>)}
        {paths.map((d, i) => <path key={i} d={d} fill="none" stroke={col[dims === 1 ? 0 : i]} strokeWidth={2} vectorEffect="non-scaling-stroke" />)}
        <line x1={X(frame)} x2={X(frame)} y1={0} y2={H} stroke="#fff" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
      </svg>
      {layer && nums.length > 0 && <div className="relative -mt-[150px] h-[150px] pointer-events-none">{layer.keys.flatMap((k, i) => (Array.isArray(k[1]) ? k[1] : [Number(k[1])]).map((v, c) => <span key={`${i}-${c}`} className="absolute h-[10px] w-[10px] -translate-x-1/2 -translate-y-1/2 rotate-45 border border-[#0e1116]" style={{ left: `${(k[0] / N) * 100}%`, top: `${(Y(v) / H) * 100}%`, background: edit ? "#fff" : col[c % 3] }} />))}</div>}
    </div>
  );
}
export function canDrag(text: string, l: Layer) { const m = /keys=\[([^\]]*)\]/.exec(text.split("\n")[l.line - 1] ?? ""); return !!m && !/[(@]/.test(m[1]); }
