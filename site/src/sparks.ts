import atlasUrl from "./media/atlas.png";
import atlasIndex from "./media/atlas.json";

type Entry = [x: number, y: number, w: number, h: number, frames: number, step: number];
const index = atlasIndex as unknown as Record<string, Entry>;

interface Grain {
  x: number;
  y: number;
  vx: number;
  vy: number;
  age: number;
  life: number;
  size: number;
  angle: number;
  spin: number;
  gravity: number;
  drag: number;
  strip: HTMLCanvasElement;
  entry: Entry;
  overLife: boolean;
}

const HOT = ["#ffffff", "#ffd9a0", "#ff9a5a", "#ff5a4a", "#ff2834"];
const between = (a: number, b: number) => a + Math.random() * (b - a);
const pick = <T,>(list: T[]) => list[Math.floor(Math.random() * list.length)];

/** Page-wide particles drawn with the renderer's own sprite atlas. They land on the block ground. */
export class Sparks {
  floor: (x: number) => number = () => Infinity;
  private ctx: CanvasRenderingContext2D;
  private grains: Grain[] = [];
  private strips = new Map<string, HTMLCanvasElement>();
  private atlas = new Image();
  private last = 0;
  private frame = 0;
  private vent: (() => { x: number; y: number; w: number; rate: number } | null) | null = null;
  private owed = 0;

  constructor(private canvas: HTMLCanvasElement) {
    this.ctx = canvas.getContext("2d")!;
    this.atlas.src = atlasUrl;
    this.resize();
  }

  resize() {
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    this.canvas.width = Math.round(window.innerWidth * ratio);
    this.canvas.height = Math.round(window.innerHeight * ratio);
    this.ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  }

  /** A steady trickle of embers from a moving source. Return null to pause it. */
  smoulder(source: Sparks["vent"]) {
    this.vent = source;
    this.wake();
  }

  burst(x: number, y: number, count = 130) {
    if (!this.atlas.complete) return;
    for (let i = 0; i < count; i++) {
      const angle = between(-Math.PI * 0.94, -Math.PI * 0.06);
      const speed = between(180, 760) * (0.55 + 0.45 * Math.abs(Math.sin(angle)));
      const kind = Math.random();
      const name = kind < 0.34 ? "pixel" : kind < 0.58 ? "spark" : kind < 0.72 ? "star" : kind < 0.86 ? "crit" : "smoke";
      const smoke = name === "smoke";
      this.add(name, smoke ? pick(["#5a4448", "#3a2c30"]) : pick(HOT), {
        x: x + between(-70, 70),
        y: y + between(-6, 6),
        vx: Math.cos(angle) * speed * (smoke ? 0.3 : 1),
        vy: Math.sin(angle) * speed * (smoke ? 0.3 : 1),
        life: smoke ? between(0.6, 1.2) : between(1, 2.6),
        size: name === "pixel" ? between(4, 9) : smoke ? between(34, 70) : between(13, 26),
        spin: between(-7, 7),
        gravity: smoke ? -60 : 1150,
        drag: smoke ? 2.4 : 0.7,
        overLife: smoke,
      });
    }
    this.wake();
  }

  puff(x: number, y: number) {
    if (!this.atlas.complete) return;
    for (let i = 0; i < 14; i++) {
      const angle = between(0, Math.PI * 2);
      this.add(i % 2 ? "glint" : "pixel", pick(HOT), {
        x, y,
        vx: Math.cos(angle) * between(30, 150),
        vy: Math.sin(angle) * between(30, 150) - 60,
        life: between(0.35, 0.8),
        size: i % 2 ? between(14, 26) : between(3, 6),
        spin: 0, gravity: 260, drag: 2, overLife: i % 2 === 1,
      });
    }
    this.wake();
  }

  stop() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
  }

  private add(name: string, color: string, rest: Omit<Grain, "age" | "angle" | "strip" | "entry">) {
    if (this.grains.length > 900) return;
    this.grains.push({ ...rest, age: 0, angle: name === "smoke" ? between(0, 6) : 0, strip: this.tinted(name, color), entry: index[name] });
  }

  private tinted(name: string, color: string) {
    const key = name + color;
    const known = this.strips.get(key);
    if (known) return known;
    const [x, y, , h, frames, step] = index[name];
    const strip = document.createElement("canvas");
    strip.width = step * frames;
    strip.height = h;
    const ctx = strip.getContext("2d")!;
    const stamp = () => ctx.drawImage(this.atlas, x, y, strip.width, h, 0, 0, strip.width, h);
    stamp();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, strip.width, h);
    ctx.globalCompositeOperation = "destination-in";
    stamp();
    this.strips.set(key, strip);
    return strip;
  }

  private wake() {
    if (this.frame) return;
    this.last = performance.now();
    this.frame = requestAnimationFrame(this.tick);
  }

  private tick = (now: number) => {
    const dt = Math.min(0.04, (now - this.last) / 1000);
    this.last = now;
    const source = this.vent?.();
    if (source && this.atlas.complete) {
      this.owed += source.rate * dt;
      while (this.owed >= 1) {
        this.owed--;
        this.add("pixel", pick(HOT), {
          x: source.x + Math.random() * source.w, y: source.y,
          vx: between(-12, 12), vy: between(-58, -20),
          life: between(0.5, 1.1), size: between(2, 5), spin: 0, gravity: -26, drag: 0.5, overLife: false,
        });
      }
    }
    const { ctx } = this;
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    ctx.imageSmoothingEnabled = false;
    this.grains = this.grains.filter((g) => (g.age += dt) < g.life && g.y < window.innerHeight + 60);
    for (const g of this.grains) {
      g.vy += g.gravity * dt;
      const keep = Math.exp(-g.drag * dt);
      g.vx *= keep;
      g.vy *= keep;
      g.x += g.vx * dt;
      const next = g.y + g.vy * dt;
      const ground = g.gravity > 0 ? this.floor(g.x) - g.size / 2 : Infinity;
      if (g.vy > 0 && g.y <= ground + 1 && next > ground) {
        g.y = ground;
        g.vy *= -0.38;
        g.vx *= 0.6;
        g.spin *= 0.4;
        if (Math.abs(g.vy) < 60) g.vy = 0;
      } else g.y = next;
      g.angle += g.spin * dt;
      const k = g.age / g.life;
      const [, , w, h, frames, step] = g.entry;
      const cell = g.overLife ? Math.min(frames - 1, Math.floor(k * frames)) : 0;
      ctx.globalAlpha = Math.min(1, (1 - k) * 3);
      ctx.translate(g.x, g.y);
      ctx.rotate(g.angle);
      ctx.drawImage(g.strip, cell * step, 0, w, h, -g.size / 2, -g.size / 2, g.size, g.size);
      ctx.rotate(-g.angle);
      ctx.translate(-g.x, -g.y);
    }
    ctx.globalAlpha = 1;
    this.frame = this.grains.length || this.vent ? requestAnimationFrame(this.tick) : 0;
  };
}
