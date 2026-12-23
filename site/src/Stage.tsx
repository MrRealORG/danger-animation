import { useEffect, useRef, useState } from "react";
import type { Render } from "./renders";

const blobs = new Map<string, string>();

/** Safari will not play video from a data URI, so hand it a blob instead. */
function playable(uri: string) {
  if (!uri.startsWith("data:")) return uri;
  const known = blobs.get(uri);
  if (known) return known;
  const raw = atob(uri.slice(uri.indexOf(",") + 1));
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([bytes], { type: "video/mp4" }));
  blobs.set(uri, url);
  return url;
}

/** Break the outgoing frame into blocks that vanish in random order, like the renderer's own dissolve. */
function dissolve(from: HTMLVideoElement, canvas: HTMLCanvasElement) {
  const { clientWidth: w, clientHeight: h } = canvas;
  if (from.readyState < 2 || !w) return () => {};
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;
  const scale = Math.max(w / from.videoWidth, h / from.videoHeight);
  const [dw, dh] = [from.videoWidth * scale, from.videoHeight * scale];
  ctx.drawImage(from, (w - dw) / 2, (h - dh) / 2, dw, dh);
  const size = Math.max(18, Math.round(w / 44));
  const cells: { x: number; y: number; at: number }[] = [];
  for (let y = 0; y < h; y += size) for (let x = 0; x < w; x += size) cells.push({ x, y, at: Math.random() * 0.75 + (y / h) * 0.25 });
  cells.sort((a, b) => a.at - b.at);
  const start = performance.now();
  let next = 0;
  let id = requestAnimationFrame(function step(now) {
    const k = (now - start) / 420;
    while (next < cells.length && cells[next].at <= k) {
      ctx.clearRect(cells[next].x, cells[next].y, size, size);
      next++;
    }
    ctx.fillStyle = "rgba(255, 236, 226, .85)";
    for (let i = next; i < cells.length && cells[i].at <= k + 0.05; i++) ctx.fillRect(cells[i].x, cells[i].y, size, size);
    if (next < cells.length) id = requestAnimationFrame(step);
  });
  return () => {
    cancelAnimationFrame(id);
    ctx.clearRect(0, 0, w, h);
  };
}

interface Props {
  render: Render;
  playing: boolean;
  still: boolean;
  onToggle: () => void;
}

export function Stage({ render, playing, still, onToggle }: Props) {
  const small = useRef<HTMLVideoElement>(null);
  const sharp = useRef<HTMLVideoElement>(null);
  const veil = useRef<HTMLCanvasElement>(null);
  const shown = useRef("");
  const wanted = useRef(playing);
  const frozen = useRef(still);
  const [clear, setClear] = useState(false);
  wanted.current = playing;
  frozen.current = still;

  useEffect(() => {
    const a = small.current!;
    const b = sharp.current!;
    let cancel = () => {};
    let rest = 0;
    const live = b.style.opacity === "1" ? b : a;
    if (shown.current && !frozen.current) cancel = dissolve(live, veil.current!);
    shown.current = render.id;
    setClear(false);

    a.src = playable(render.small);
    if (frozen.current) a.currentTime = render.id === "film" ? 33 : 1.2;
    if (wanted.current) a.play().catch(() => {});

    const upgrade = () => {
      if (Math.abs(b.duration - a.duration) < 0.5) b.currentTime = a.currentTime;
      if (wanted.current) b.play().catch(() => {});
      setClear(true);
      rest = window.setTimeout(() => a.pause(), 400);
    };
    b.src = render.sharp;
    b.load();
    b.addEventListener("canplaythrough", upgrade, { once: true });
    return () => {
      cancel();
      window.clearTimeout(rest);
      b.removeEventListener("canplaythrough", upgrade);
    };
  }, [render]);

  useEffect(() => {
    const [a, b] = [small.current!, sharp.current!];
    if (playing) (b.style.opacity === "1" ? b : a).play().catch(() => {});
    else [a, b].forEach((video) => video.pause());
  }, [playing]);

  return (
    <section className="relative min-h-0 overflow-hidden bg-black" aria-label={`Render: ${render.name}`}>
      <video ref={small} className="absolute inset-0 size-full object-cover" muted loop playsInline preload="auto" />
      <video ref={sharp} className="absolute inset-0 size-full object-cover transition-opacity duration-200" style={{ opacity: clear ? 1 : 0 }} muted loop playsInline preload="auto" />
      <canvas ref={veil} className="pointer-events-none absolute inset-0 size-full" />
      <button
        type="button"
        onClick={onToggle}
        aria-label={playing ? "Pause render" : "Play render"}
        className="absolute right-3 top-3 grid size-11 place-items-center bg-ground/70 text-paper transition-colors hover:bg-ground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:right-5 sm:top-5"
      >
        <svg viewBox="0 0 8 8" className="size-4" fill="currentColor" shapeRendering="crispEdges" aria-hidden="true">
          {playing ? <path d="M1 0h2v8H1zM5 0h2v8H5z" /> : <path d="M1 0h2v1h1v1h1v1h1v2H5v1H4v1H3v1H1z" />}
        </svg>
      </button>
    </section>
  );
}
