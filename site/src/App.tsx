import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { downloads } from "./links";
import { PixelText } from "./PixelText";
import { opening, renders } from "./renders";
import { Sparks } from "./sparks";
import { Stage } from "./Stage";
import { cn } from "./utils/cn";

const BLOCK = 14;

/** Uneven block heights for the ground's top edge. Seeded, so it stays put between visits. */
function terrain(columns: number) {
  const out: number[] = [];
  let level = 1;
  for (let i = 0; i < columns; i++) {
    const roll = Math.abs(Math.sin(i * 127.1 + 11.7) * 43758.5453) % 1;
    if (roll < 0.2) level = Math.max(0, level - 1);
    else if (roll > 0.8) level = Math.min(3, level + 1);
    out.push(level);
  }
  return out;
}

const outline = (heights: number[], lift: number) =>
  `M0 ${4 * BLOCK}` + heights.map((h, i) => `L${i * BLOCK} ${(4 - h) * BLOCK + lift}H${(i + 1) * BLOCK}`).join("") + `V${4 * BLOCK}z`;

export default function App() {
  const calm = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const [active, setActive] = useState(() => {
    const linked = renders.findIndex((r) => `#${r.id}` === window.location.hash);
    return linked < 0 ? opening : linked;
  });
  const [playing, setPlaying] = useState(!calm);
  const [copied, setCopied] = useState(false);
  const [columns, setColumns] = useState(() => Math.ceil(window.innerWidth / BLOCK));
  const canvas = useRef<HTMLCanvasElement>(null);
  const deck = useRef<HTMLElement>(null);
  const main = useRef<HTMLAnchorElement>(null);
  const slots = useRef<(HTMLButtonElement | null)[]>([]);
  const sparks = useRef<Sparks | null>(null);
  const hot = useRef(false);
  const heights = useMemo(() => terrain(columns), [columns]);
  const render = renders[active];

  useLayoutEffect(() => {
    if (sparks.current) sparks.current.floor = (x) => (deck.current?.getBoundingClientRect().top ?? 0) - (heights[Math.floor(x / BLOCK)] ?? 0) * BLOCK;
  }, [heights]);

  useEffect(() => {
    const engine = new Sparks(canvas.current!);
    sparks.current = engine;
    engine.floor = (x) => (deck.current?.getBoundingClientRect().top ?? 0) - (terrain(Math.ceil(window.innerWidth / BLOCK))[Math.floor(x / BLOCK)] ?? 0) * BLOCK;
    if (!calm) {
      engine.smoulder(() => {
        const box = main.current?.getBoundingClientRect();
        return box && !document.hidden ? { x: box.left, y: box.top - 8, w: box.width, rate: hot.current ? 60 : 9 } : null;
      });
    }
    const resize = () => {
      engine.resize();
      setColumns(Math.ceil(window.innerWidth / BLOCK));
    };
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      engine.stop();
    };
  }, [calm]);

  const choose = useCallback(
    (i: number) => {
      const next = (i + renders.length) % renders.length;
      setActive(next);
      setCopied(false);
      window.history.replaceState(null, "", `#${renders[next].id}`);
      const box = slots.current[next]?.getBoundingClientRect();
      if (box && !calm) sparks.current?.puff(box.left + box.width / 2, box.top + box.height / 2);
      return next;
    },
    [calm],
  );

  const onKey = (event: React.KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    slots.current[choose(active + step)]?.focus();
  };

  const celebrate = (event: React.MouseEvent<HTMLAnchorElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    if (!calm) sparks.current?.burst(box.left + box.width / 2, box.top);
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(render.command);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <>
      <main className="grid h-svh min-h-[600px] grid-rows-[minmax(0,1fr)_auto] overflow-x-clip">
        <Stage render={render} playing={playing} still={calm && !playing} onToggle={() => setPlaying((p) => !p)} />

        <section ref={deck} className="relative bg-ground" aria-label="Download">
          <svg className="pointer-events-none absolute bottom-full left-0" width={columns * BLOCK} height={4 * BLOCK} shapeRendering="crispEdges" aria-hidden="true">
            <path d={outline(heights, 0)} className="fill-crust" />
            <path d={outline(heights, 4)} className="fill-ground" />
          </svg>

          <div className="mx-auto grid max-w-[1560px] items-center gap-x-10 gap-y-5 px-4 pb-5 pt-3 sm:px-8 md:grid-cols-[minmax(0,1fr)_auto] xl:grid-cols-[250px_auto_minmax(0,1fr)] xl:gap-x-12">
            <header>
              <h1 aria-label="Danger Animation">
                <PixelText text="DANGER" drop className="h-7 w-auto text-danger sm:h-[35px]" />
                <PixelText text="ANIMATION" className="mt-2.5 h-3.5 w-auto text-paper" />
              </h1>
              <p className="mt-3 max-w-[34ch] text-[15px] leading-snug text-mute text-pretty">
                Voxel films from your CPU. Now with 15 new dimensions, 74 moves, 78 particles and 28 effects.
              </p>
            </header>

            <div className="flex gap-3 pt-2.5">
              {downloads.map((d, i) => (
                <a
                  key={d.label}
                  ref={i ? undefined : main}
                  href={d.url}
                  target="_blank"
                  rel="noopener"
                  onClick={celebrate}
                  onPointerEnter={i ? undefined : () => (hot.current = true)}
                  onPointerLeave={i ? undefined : () => (hot.current = false)}
                  aria-label={`${i ? "Mirror download" : "Download"}: ${d.note}`}
                  className={cn("voxel", i ? "voxel-dark flex-1 md:flex-none" : "voxel-red flex-[1.7] md:flex-none")}
                >
                  <PixelText text={d.label} className={i ? "h-3.5 w-auto" : "h-[18px] w-auto sm:h-[21px]"} />
                  <span className="text-[13px] font-medium leading-none">{d.note}</span>
                </a>
              ))}
            </div>

            <div className="min-w-0 md:col-span-2 xl:col-span-1">
              <div className="mb-2 flex min-h-11 items-end justify-between gap-4">
                <p className="min-w-0" aria-live="polite">
                  <span className="block text-[17px] font-semibold leading-tight text-paper">
                    {render.name}
                    {render.note && <span className="ml-2 text-sm font-normal text-mute">{render.note}</span>}
                  </span>
                  <code className="mt-0.5 block break-words font-mono text-[11.5px] leading-snug text-mute sm:text-xs">
                    {render.command.split(/ (?=--)/).map((part, i) => (
                      <span key={i} className="inline-block whitespace-pre">{i ? ` ${part}` : part}</span>
                    ))}
                  </code>
                </p>
                <button
                  type="button"
                  onClick={copy}
                  className="min-h-11 shrink-0 px-2 text-sm font-medium text-paper underline decoration-crust decoration-2 underline-offset-4 transition-colors hover:decoration-danger focus-visible:outline-2 focus-visible:outline-white"
                >
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
              <div role="radiogroup" aria-label="Renders" onKeyDown={onKey} className="grid grid-cols-8 gap-1 sm:gap-1.5 lg:grid-cols-[repeat(16,minmax(0,1fr))]">
                {renders.map((r, i) => (
                  <button
                    key={r.id}
                    ref={(el) => {
                      slots.current[i] = el;
                    }}
                    type="button"
                    role="radio"
                    aria-checked={i === active}
                    aria-label={r.note ? `${r.name}, ${r.note}` : r.name}
                    title={r.name}
                    tabIndex={i === active ? 0 : -1}
                    onClick={() => choose(i)}
                    className={cn("slot", i === active && "slot-on")}
                  >
                    <img src={r.thumb} alt="" width={96} height={96} draggable={false} className="size-full object-cover" />
                    {r.id === "film" && (
                      <svg viewBox="0 0 8 8" className="absolute left-1/2 top-1/2 size-1/2 -translate-x-1/2 -translate-y-1/2 drop-shadow-[0_2px_0_#000]" fill="#fff" shapeRendering="crispEdges" aria-hidden="true">
                        <path d="M2 0h1v1h1v1h1v1h1v2H5v1H4v1H3v1H2z" />
                      </svg>
                    )}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>
      </main>
      <canvas ref={canvas} className="pointer-events-none fixed inset-0 z-20 h-screen w-screen" aria-hidden="true" />
    </>
  );
}
