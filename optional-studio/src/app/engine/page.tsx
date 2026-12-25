import type { Metadata } from "next";
import Link from "next/link";
import raw from "@/lib/release.json";

export const metadata: Metadata = { title: "Danger 7: renders and engine download" };
type Release = { media: Media[]; bench: Bench[]; archive: { megabytes: number; sha256: string }; docs: { file: string; about: string }[]; benchNote: string; status: { title: string; items: string[] }[] };
type Media = { file: string; poster: string; title: string; detail: string };
type Bench = { label: string; size: number; old: { median_ms: number; p95_ms: number; peak_mb: number }; new: { median_ms: number; p95_ms: number; peak_mb: number }; speedup: number; max_difference: number };

const release = raw as Release;

export default function Engine() {
  const { media, bench } = release, [film, ...demos] = media;
  return (
    <main className="mx-auto max-w-6xl px-4 pb-20 pt-4 sm:px-6">
      <nav className="mb-8 flex items-center justify-between"><span className="text-[15px] font-semibold">Danger 7</span><Link href="/" className="btn">Open the studio</Link></nav>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1.15fr)_1fr] lg:items-start">
        <figure><video className="aspect-square w-full bg-black" src={`/media/${film.file}`} poster={`/media/${film.poster}`} controls playsInline preload="none" /><figcaption className="mt-2 text-sm text-[var(--mute)]">{film.detail}</figcaption></figure>
        <div>
          <h1 className="text-3xl font-semibold leading-tight">{film.title}</h1>
          <p className="mt-3 max-w-prose leading-relaxed text-[#c3ccd6]">The same shots, cast and sound as the original. GamerGG19 now has a face rig with a single owner, and his hand stays on the can through every sip.</p>
          <a className="btn btn-hot mt-6 !min-h-11 !px-5" href="/downloads/danger-animation-v7.0.zip" download>Download the engine ({release.archive.megabytes} MB)</a>
          <pre className="mono mt-4 overflow-x-auto rounded bg-[#0a0d11] p-4 text-[13px] leading-6">{"unzip danger-animation-v7.0.zip\ncd danger-animation-v7.0\n./render.sh"}</pre>
          <p className="mono mt-3 break-all text-xs text-[var(--mute)]">SHA-256 {release.archive.sha256}</p>
          <ul className="mt-6 space-y-2 text-sm">{release.docs.map((d) => <li key={d.file}><a className="underline underline-offset-4 hover:text-white" href={`/downloads/${d.file}`}>{d.file}</a> <span className="text-[var(--mute)]">{d.about}</span></li>)}</ul>
        </div>
      </div>
      <h2 className="mb-4 mt-16 text-xl font-semibold">Demo scenes and proofs</h2>
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{demos.map((m) => <figure key={m.file}><video className="aspect-square w-full bg-black" src={`/media/${m.file}`} poster={`/media/${m.poster}`} controls playsInline preload="none" /><figcaption className="mt-2"><span className="font-medium">{m.title}</span><span className="block text-sm text-[var(--mute)]">{m.detail}</span></figcaption></figure>)}</div>
      <h2 className="mb-2 mt-16 text-xl font-semibold">Speed, old engine against v7</h2>
      <p className="mb-4 max-w-prose text-sm text-[var(--mute)]">{release.benchNote}</p>
      <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-sm"><thead className="text-[var(--mute)]"><tr className="border-b border-[var(--line)]">{["Scene", "Size", "Old median", "v7 median", "v7 p95", "Speed", "Largest pixel change"].map((h) => <th key={h} className="py-2 pr-4 font-medium">{h}</th>)}</tr></thead><tbody>{bench.map((b) => <tr key={b.label} className="border-b border-[var(--line)]"><td className="py-2 pr-4">{b.label}</td><td className="pr-4">{b.size}²</td><td className="pr-4">{(b.old.median_ms / 1000).toFixed(2)} s</td><td className="pr-4">{(b.new.median_ms / 1000).toFixed(2)} s</td><td className="pr-4">{(b.new.p95_ms / 1000).toFixed(2)} s</td><td className="pr-4">{b.speedup.toFixed(2)}×</td><td>{b.max_difference} of 255</td></tr>)}</tbody></table></div>
      <h2 className="mb-4 mt-16 text-xl font-semibold">What was verified</h2>
      <div className="grid gap-8 md:grid-cols-2">{release.status.map((s) => <section key={s.title}><h3 className="mb-2 font-medium">{s.title}</h3><ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-[#c3ccd6]">{s.items.map((i) => <li key={i}>{i}</li>)}</ul></section>)}</div>
    </main>
  );
}
