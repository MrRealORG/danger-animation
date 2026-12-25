"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import examples from "@/lib/examples.json";
import { DATA, dropLine, faceValues, localTime, parse, setKey, value, type Val } from "@/lib/d7";
import Curves, { canDrag } from "./Curves";

const Preview = dynamic(() => import("./Preview"), { ssr: false, loading: () => <div className="grid h-full place-items-center text-sm text-[var(--mute)]">Loading preview</div> });
type Saved = { id: number; name: string; revision: number };
type Hist = { past: string[]; mark: string; future: string[] };
const push = (h: Hist, t: string) => (h.mark === t ? h : { past: [...h.past.slice(-99), h.mark], mark: t, future: [] });
type History = { revision: number; source: string; createdAt: string };
const NAMES: Record<string, string> = { "face-closeup": "Face close-up", "scale-lock": "Scaling and locks", "action-flight": "Impact and flight", "camera-fov": "Lens, lock and transfer" };
const SIZES: [string, string, number][] = [["square", "Square 1080 × 1080", 1], ["portrait", "Portrait 1080 × 1920", 9 / 16], ["landscape", "Landscape 1920 × 1080", 16 / 9], ["square4k", "Square 2160 × 2160", 1], ["portrait4k", "Portrait 2160 × 3840", 9 / 16], ["landscape4k", "Landscape 3840 × 2160", 16 / 9]];
const FACE_ROWS: [string, string[]][] = [["Mouth", ["jaw.open", "jaw.rotate", "mouth.width", "mouth.round", "mouth.cornerL", "mouth.cornerR", "mouth.teeth", "mouth.tongue"]], ["Brows", ["browL.inner", "browL.outer", "browL.angle", "browL.bend", "browR.inner", "browR.outer", "browR.angle", "browR.bend", "brow.separation"]], ["Eyes", ["gaze.x", "gaze.y", "lidL.close", "lidR.close", "lidL.squint", "lidR.squint", "pupil.size", "iris.glow", "catchlight", "cheek"]]];

function Slider({ label, v, min, max, step = 0.01, unit = "", onChange, onCommit }: { label: string; v: number; min: number; max: number; step?: number; unit?: string; onChange: (v: number) => void; onCommit: () => void }) {
  return (
    <label className="grid grid-cols-[104px_1fr_62px] items-center gap-2 text-[13px]">
      <span className="truncate text-[var(--mute)]" title={label}>{label}</span>
      <input type="range" min={min} max={max} step={step} value={Math.max(min, Math.min(max, v))} onChange={(e) => onChange(+e.target.value)} onPointerUp={onCommit} onKeyUp={onCommit} className="w-full min-w-0" />
      <span className="mono text-right text-xs">{unit === "%" ? `${Math.round(v * 100)}%` : `${+v.toFixed(2)}${unit}`}</span>
    </label>
  );
}

export default function Studio({ saved: initial }: { saved: Saved[] }) {
  const [text, setText] = useState(examples[1].source), [name, setName] = useState(NAMES[examples[1].id]), [id, setId] = useState<number | null>(null), [saved, setSaved] = useState(initial), [history, setHistory] = useState<History[]>([]);
  const [frame, setFrame] = useState(40), [play, setPlay] = useState(false), [free, setFree] = useState(false), [guides, setGuides] = useState(false), [tab, setTab] = useState("Transform"), [who, setWho] = useState(""), [bone, setBone] = useState("body"), [pick, setPick] = useState(0), [size, setSize] = useState("square"), [fps, setFps] = useState(30), [quality, setQuality] = useState("balanced"), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false), [dirty, setDirty] = useState(false), [warn, setWarn] = useState("");
  const [hist, setHist] = useState({ past: [] as string[], mark: examples[1].source, future: [] as string[] }), [good, setGood] = useState(() => parse(examples[1].source)), gutter = useRef<HTMLPreElement>(null);
  const parsed = useMemo(() => parse(text), [text]), p = parsed.issues.length ? good : parsed; // the preview holds the last valid scene while a line is being typed
  const f = Math.min(frame, p.frames - 1), subjects = [...p.actors.map((a) => a.name), ...p.objects.map((o) => o.name)], me = subjects.includes(who) ? who : subjects[0] ?? "", actor = p.actors.find((a) => a.name === me), aspect = SIZES.find((s) => s[0] === size)![2];
  const show = (t: string) => { setText(t); setDirty(true); const q = parse(t); if (!q.issues.length) setGood(q); };
  const commit = useCallback(() => setHist((h) => push(h, text)), [text]);
  const change = (t: string, now = false) => { show(t); if (now) setHist((h) => push(h, t)); };
  const undo = () => { const h = push(hist, text), t = h.past.at(-1); if (t === undefined) return; setHist({ past: h.past.slice(0, -1), mark: t, future: [...h.future, h.mark] }); show(t); };
  const redo = () => { const t = hist.future.at(-1); if (t === undefined) return; setHist({ past: [...hist.past, hist.mark], mark: t, future: hist.future.slice(0, -1) }); show(t); };
  const open = (t: string) => { setHist({ past: [], mark: t, future: [] }); show(t); setDirty(false); };
  const key = (path: string, v: Val) => change(setKey(text, path, f, v, p.frames));
  useEffect(() => { if (!play) return; let h = 0, t0 = performance.now(); const go = (t: number) => { const d = Math.floor(((t - t0) / 1000) * p.fps); if (d > 0) { t0 += (d * 1000) / p.fps; setFrame((x) => (x + d) % p.frames); } h = requestAnimationFrame(go); }; h = requestAnimationFrame(go); return () => cancelAnimationFrame(h); }, [play, p.fps, p.frames]);
  useEffect(() => { if (text === hist.mark) return; const h = setTimeout(commit, 900); return () => clearTimeout(h); }, [text, commit, hist.mark]);
  useEffect(() => { const w = (e: BeforeUnloadEvent) => { if (dirty) e.preventDefault(); }; addEventListener("beforeunload", w); return () => removeEventListener("beforeunload", w); }, [dirty]);

  const call = async (fn: () => Promise<void>) => { setBusy(true); setMsg(""); try { await fn(); } catch (e) { setMsg(e instanceof Error ? e.message : "Something went wrong"); } setBusy(false); };
  const json = async (u: string, o?: RequestInit) => { const r = await fetch(u, { ...o, headers: { "content-type": "application/json" } }); const b = await r.json().catch(() => ({})); if (!r.ok) throw new Error(b.error ?? `The server answered ${r.status}`); return b; };
  const save = () => call(async () => { const r = await json(id ? `/api/projects/${id}` : "/api/projects", { method: id ? "PUT" : "POST", body: JSON.stringify({ name, source: text }) }); setId(r.id); setDirty(false); setMsg(`Saved revision ${r.revision}`); setSaved(await json("/api/projects")); setHistory((await json(`/api/projects/${r.id}`)).history); });
  const load = (v: string) => { if (dirty && !confirm("Discard unsaved changes?")) return; setPlay(false); setFrame(0); setPick(0); if (v.startsWith("e:")) { const e = examples.find((x) => x.id === v.slice(2))!; open(e.source); setName(NAMES[e.id]); setId(null); setHistory([]); setMsg(""); } else call(async () => { const r = await json(`/api/projects/${v}`); open(r.source); setName(r.name); setId(r.id); setHistory(r.history); }); };
  const remove = () => { if (!id || !confirm(`Delete "${name}" and its revisions?`)) return; call(async () => { await json(`/api/projects/${id}`, { method: "DELETE" }); setId(null); setHistory([]); setDirty(true); setSaved(await json("/api/projects")); setMsg("Deleted. The directions are still open here."); }); };
  const file = `${name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "scene"}.d7`, cmd = `python danger7.py render ${file} --size ${size} --fps ${fps} --quality ${quality} -o ${file.replace(".d7", ".mp4")}`;
  const download = () => { const u = URL.createObjectURL(new Blob([text], { type: "text/plain" })), a = document.createElement("a"); a.href = u; a.download = file; a.click(); URL.revokeObjectURL(u); };

  const S = value(p, `${me}.scale`, f, 1 as number | number[]), t = actor ? localTime(p, `actor:${me}`, f) : f, P = (actor ? value(p, `${me}.position`, t, actor.at) : value(p, `${me}.position`, f, p.objects.find((o) => o.name === me)?.at ?? [0, 0, 0])) as number[], rot = bone === "body" ? null : value(p, `${me}.${bone}.rotation`, t, [0, 0, 0]), face = actor ? faceValues(p, actor, f) : null;
  const avail = p.layers.filter((l) => typeof l.keys[0][1] !== "boolean"), layer = avail[Math.min(pick, avail.length - 1)] ?? null, fov = value(p, "camera.fov", f, NaN), roll = value(p, "camera.roll", f, 0), dist = value(p, "camera.distance", f, 1);
  const ink = p.events.find((e) => (e.kind === "impact" || e.kind === "finishing_hit") && f >= e.t && f < e.t + e.duration), locks = p.locks, toggle = (part: string, to: string) => { const l = locks.find((x) => x.actor === me && x.part === part); change(l ? dropLine(text, l.line) : `${text.replace(/\n+$/, "")}\n0..${p.frames} lock ${me}.${part} to=${to} blend=4\n`, true); };
  const num = (v: number | number[]) => (Array.isArray(v) ? v[1] : v), sl = (label: string, path: string, v: number, min: number, max: number, o: { step?: number; unit?: string; map?: (v: number) => Val } = {}) => <Slider key={path + label} label={label} v={v} min={min} max={max} step={o.step} unit={o.unit} onChange={(x) => key(path, o.map ? o.map(x) : x)} onCommit={commit} />;

  return (
    <main className="flex min-h-screen flex-col lg:h-screen">
      <header className="flex flex-wrap items-center gap-2 border-b border-[var(--line)] bg-[var(--panel)] px-3 py-2">
        <h1 className="mr-2 text-[15px] font-semibold">Danger 7 Studio</h1>
        <select aria-label="Open a project" className="field max-w-52" value="" onChange={(e) => load(e.target.value)}><option value="" disabled>Open…</option><optgroup label="Demo scenes">{examples.map((e) => <option key={e.id} value={`e:${e.id}`}>{NAMES[e.id]}</option>)}</optgroup>{saved.length > 0 && <optgroup label="Saved">{saved.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</optgroup>}</select>
        <input aria-label="Project name" className="field w-52" value={name} maxLength={120} onChange={(e) => { setName(e.target.value); setDirty(true); }} />
        <button className="btn btn-hot" onClick={save} disabled={busy || !name.trim()}>{busy ? "Working…" : dirty || !id ? "Save" : "Saved"}</button>
        <button className="btn" onClick={undo} disabled={!hist.past.length && text === hist.mark}>Undo</button>
        <button className="btn" onClick={redo} disabled={!hist.future.length}>Redo</button>
        {history.length > 1 && <select aria-label="Restore a revision" className="field" value="" onChange={(e) => { const h = history.find((x) => x.revision === +e.target.value); if (h) change(h.source, true); }}><option value="" disabled>Revisions…</option>{history.map((h) => <option key={h.revision} value={h.revision}>{`Revision ${h.revision}`}</option>)}</select>}
        {id && <button className="btn" onClick={remove} disabled={busy}>Delete</button>}
        <span role="status" className="text-[13px] text-[var(--mute)]">{msg}</span>
        <Link href="/engine" className="btn ml-auto">Renders and engine download</Link>
      </header>

      <div className="grid min-h-0 flex-1 lg:grid-cols-[minmax(320px,1fr)_minmax(0,1.15fr)_320px]">
        <section aria-label="Directions" className="order-2 flex min-h-[360px] flex-col border-[var(--line)] lg:order-1 lg:min-h-0 lg:border-r">
          <div className="relative flex min-h-0 flex-1 bg-[#0f1318]">
            <pre ref={gutter} aria-hidden className="mono w-11 shrink-0 overflow-hidden py-3 pr-2 text-right text-[12px] leading-5 text-[#66727f]">{text.split("\n").map((_, i) => { const bad = parsed.issues.some((x) => x.line === i + 1); return <span key={i} className={bad ? "block bg-[var(--hot)] text-[#190603]" : "block"}>{i + 1}</span>; })}</pre>
            <textarea aria-label="Direction text" spellCheck={false} wrap="off" value={text} onChange={(e) => change(e.target.value)} onBlur={commit} onScroll={(e) => { if (gutter.current) gutter.current.scrollTop = e.currentTarget.scrollTop; }} className="mono min-h-0 w-full flex-1 resize-none bg-transparent py-3 pr-3 text-[12px] leading-5 text-[#dfe5ec] outline-none" />
          </div>
          <div aria-live="polite" className="max-h-40 overflow-auto border-t border-[var(--line)] px-3 py-2 text-[13px]">
            {parsed.issues.length ? parsed.issues.slice(0, 8).map((x, i) => <p key={i} className="py-0.5"><span className="mono text-[var(--hot)]">line {x.line}</span> {x.message}{x.hint && <span className="text-[var(--mute)]">. Try {x.hint}</span>}{x.legal && <span className="block text-xs text-[var(--mute)]">Legal: {x.legal}</span>}</p>) : <p className="text-[var(--mute)]">{p.layers.length} tracks, {p.layers.reduce((a, l) => a + l.keys.length, 0)} keys, {p.locks.length} locks, {p.events.length} events. No errors.{p.engineOnly.length > 0 && ` Shown only in the final render: ${p.engineOnly.join(", ")}.`}</p>}
          </div>
        </section>

        <section aria-label="Camera preview" className="order-1 flex min-h-0 min-w-0 flex-col lg:order-2">
          <div className="flex h-[62vw] max-h-[520px] min-h-[260px] items-center justify-center bg-black lg:h-auto lg:max-h-none lg:min-h-0 lg:flex-1" style={{ containerType: "size" }}>
            <div style={{ aspectRatio: aspect, width: `min(100cqw, calc(100cqh * ${aspect}))`, filter: ink ? "grayscale(1) contrast(14) brightness(1.4)" : undefined }}><Preview project={p} frame={f} aspect={aspect} free={free} guides={guides} onError={setWarn} /></div>
          </div>
          {warn && <p role="alert" className="bg-[#3a1712] px-3 py-2 text-[13px]">{warn}</p>}
          <div className="flex flex-wrap items-center gap-2 border-t border-[var(--line)] bg-[var(--panel)] px-3 py-2">
            <button className="btn w-16" onClick={() => setPlay(!play)}>{play ? "Pause" : "Play"}</button>
            <button className="btn" aria-label="Previous frame" onClick={() => { setPlay(false); setFrame(Math.max(0, f - 1)); }}>−1</button>
            <button className="btn" aria-label="Next frame" onClick={() => { setPlay(false); setFrame(Math.min(p.frames - 1, f + 1)); }}>+1</button>
            <span className="mono min-w-28 text-[13px]">{String(f).padStart(3, "0")} / {p.frames} <span className="text-[var(--mute)]">{(f / p.fps).toFixed(2)}s</span></span>
            <button className="btn ml-auto" aria-pressed={guides} onClick={() => setGuides(!guides)}>Safe areas and locks</button>
            <button className="btn" aria-pressed={free} onClick={() => setFree(!free)}>Free camera</button>
          </div>
        </section>

        <section aria-label="Inspector" className="order-3 flex min-h-0 flex-col border-[var(--line)] bg-[var(--panel)] lg:border-l">
          <div role="tablist" aria-label="Inspector" className="flex gap-1 border-b border-[var(--line)] p-2">{["Transform", "Face", "Camera", "Locks", "Render"].map((x) => <button key={x} role="tab" aria-selected={tab === x} className="btn !min-h-7 flex-1 !px-1 !text-xs" onClick={() => setTab(x)}>{x}</button>)}</div>
          <div role="tabpanel" className="min-h-0 flex-1 space-y-3 overflow-auto p-3">
            {["Transform", "Face", "Locks"].includes(tab) && <select aria-label="Subject" className="field w-full" value={me} onChange={(e) => setWho(e.target.value)}>{(tab === "Transform" ? subjects : p.actors.map((a) => a.name)).map((s) => <option key={s}>{s}</option>)}</select>}
            {tab === "Transform" && me && <>
              {sl("Size", `${me}.scale`, num(S), 0.25, 3, { unit: "%" })}
              {["X", "Y", "Z"].map((a, i) => sl(`Position ${a}`, `${me}.position`, P[i], -8, 12, { step: 0.05, map: (v) => P.map((q, j) => (j === i ? v : q)) }))}
              {actor && sl("Facing", `${me}.yaw`, value(p, `${me}.yaw`, t, actor.yaw), -180, 180, { step: 1, unit: "°" })}
              {actor && <><select aria-label="Bone" className="field w-full" value={bone} onChange={(e) => setBone(e.target.value)}><option value="body">Choose a bone</option>{DATA.bones.filter((b) => b !== "body" && !/^(hand|foot)/.test(b)).map((b) => <option key={b}>{b}</option>)}</select>
                {rot && <>{["x", "y", "z"].map((a, i) => sl(`Rotate ${a}`, `${me}.${bone}.rotation.${a}`, rot[i], -150, 150, { step: 1, unit: "°" }))}{sl("Bone size", `${me}.${bone}.scale`, num(value(p, `${me}.${bone}.scale`, t, 1 as number | number[])), 0.3, 2.5, { unit: "%" })}</>}</>}
              <p className="text-xs text-[var(--mute)]">Each slider writes a key at frame {f}. Drag keys on the curve below.</p></>}
            {tab === "Face" && face && FACE_ROWS.map(([g, ks]) => <fieldset key={g} className="space-y-2"><legend className="mb-1 text-[13px] font-semibold">{g}</legend>{ks.map((k) => sl(k, `${me}.face.${k}`, face[k], DATA.face[k][1]!, k === "iris.glow" ? 3 : DATA.face[k][2]!, { step: DATA.face[k][2]! > 10 ? 1 : 0.02 }))}</fieldset>)}
            {tab === "Face" && face && <div className="space-y-2"><p className="text-[13px] font-semibold">Add a performance here</p><div className="flex flex-wrap gap-1">{[...Object.keys(DATA.laughs), ...Object.keys(DATA.expressions).filter((x) => x !== "neutral")].map((x) => <button key={x} className="btn !min-h-7 !px-2 !text-xs" onClick={() => { const n = /laugh|chuckle/.test(x) ? 45 : 24; change(`${text.replace(/\n+$/, "")}\n${f}..${f + n} ${me}.face ${x} strength=0.8\n`, true); }}>{x.replace("_", " ")}</button>)}</div></div>}
            {tab === "Camera" && <>{sl("Field of view", "camera.fov", Number.isFinite(fov) ? fov : 46, 12, 110, { step: 1, unit: "°" })}{sl("Roll", "camera.roll", roll, -45, 45, { step: 0.5, unit: "°" })}{sl("Distance", "camera.distance", dist, 0.4, 3, { unit: "x" })}<h2 className="pt-1 text-[13px] font-semibold">Moves in this scene</h2><ul className="space-y-1 text-[13px]">{p.dirs.map((d, i) => <li key={i}><button className="btn w-full !justify-start" onClick={() => setFrame(d.range[0])}><span className="mono mr-2 text-xs">{d.range[0]}..{d.range[1]}</span>{d.mode}{d.target ? ` ${d.target}` : ""}</button></li>)}</ul></>}
            {tab === "Locks" && actor && <><div className="grid gap-2">{[["footR", "ground", "Right foot to ground"], ["footL", "ground", "Left foot to ground"], ...p.objects.filter((o) => o.kind === "can" || o.kind === "cube").flatMap((o) => [["handR", `${o.name}.grip`, `Right hand to ${o.name}`], ["handL", `${o.name}.grip`, `Left hand to ${o.name}`]]), ...subjects.filter((s) => s !== me).slice(0, 2).map((s) => ["eyes", p.objects.some((o) => o.name === s) ? `${s}.center` : `${s}.eyes`, `Eyes on ${s}`])].map(([part, to, label]) => { const on = locks.some((l) => l.actor === me && l.part === part); return <button key={label} className="btn !justify-between" aria-pressed={on} onClick={() => toggle(part, to)}><span>{label}</span><span className="text-xs">{on ? "Locked" : "Free"}</span></button>; })}</div><p className="text-xs text-[var(--mute)]">A hand that is locked to a prop follows the prop. To make the hand drive it instead, use <span className="mono">attach can to={me}.handR</span>.</p></>}
            {tab === "Render" && <div className="space-y-3 text-[13px]">
              <label className="grid gap-1">Size<select className="field" value={size} onChange={(e) => setSize(e.target.value)}>{SIZES.map((s) => <option key={s[0]} value={s[0]}>{s[1]}</option>)}</select></label>
              <label className="grid gap-1">Frame rate<select className="field" value={fps} onChange={(e) => setFps(+e.target.value)}>{[24, 30, 60, 120].map((x) => <option key={x} value={x}>{x} fps</option>)}</select></label>
              <label className="grid gap-1">Quality<select className="field" value={quality} onChange={(e) => setQuality(e.target.value)}><option value="draft">Draft, 1 sample</option><option value="balanced">Balanced, 2 × 2 samples</option><option value="high">High, 4 × 2 samples</option><option value="ultra">Ultra, 6 × 3 samples</option></select></label>
              <button className="btn btn-hot w-full" onClick={download} disabled={parsed.issues.length > 0}>Download {file}</button>
              <p className="text-[var(--mute)]">Run this from the engine folder:</p><code className="mono block overflow-x-auto whitespace-pre rounded bg-[#0f1318] p-2 text-xs">{cmd}</code><button className="btn w-full" onClick={() => navigator.clipboard.writeText(cmd).then(() => setMsg("Command copied"), () => setMsg("Select the command and copy it"))}>Copy command</button></div>}
          </div>
        </section>
      </div>

      <section aria-label="Curve graph" className="border-t border-[var(--line)] bg-[var(--panel)]">
        <div className="flex flex-wrap items-center gap-2 px-3 py-2"><select aria-label="Track" className="field mono min-w-0 max-w-full flex-1 text-xs lg:max-w-xl" value={Math.min(pick, Math.max(0, avail.length - 1))} onChange={(e) => setPick(+e.target.value)}>{avail.map((l, i) => <option key={i} value={i}>{`${l.path}${l.axis !== null ? "." + "xyz"[l.axis] : ""}${l.label ? ` (${l.label})` : ""} · line ${l.line}`}</option>)}</select><span className="text-xs text-[var(--mute)]">{layer ? (canDrag(text, layer) ? "Drag a key to change its time and value." : "These keys come from a preset or a vector. Edit the line to change them.") : "No tracks yet."}{p.events.length > 0 && " Yellow bands mark effects."}</span></div>
        <Curves project={p} text={text} frame={f} layer={layer} onSeek={(x) => { setPlay(false); setFrame(x); }} onText={change} onCommit={commit} />
      </section>
    </main>
  );
}
