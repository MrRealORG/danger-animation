const low = import.meta.glob("./media/low/*.mp4", { eager: true, import: "default" }) as Record<string, string>;
const thumbs = import.meta.glob("./media/thumb/*.webp", { eager: true, import: "default" }) as Record<string, string>;

export interface Render {
  id: string;
  name: string;
  /** The exact command that produced the clip. */
  command: string;
  note?: string;
  thumb: string;
  /** Small copy that ships inside the page, so there is always something moving. */
  small: string;
  /** Sharp copy, swapped in once it can play. */
  sharp: string;
}

const demo = (dimension: string, move: string, effect: string, particle?: string) =>
  `python danger.py demo --dimension ${dimension} --move ${move} --effect ${effect}${particle ? ` --particle ${particle}` : ""} --seconds 2.5 --preset hd`;

const list: [id: string, name: string, command: string][] = [
  ["film", "Overdrive, the film", "python danger.py reel --scene Overdrive.json --preset hd --samples 3 --shutter 150"],
  ["nether", "Nether", demo("nether", "slam", "groundslam")],
  ["end", "End", demo("end", "summon", "blackhole")],
  ["skylands", "Skylands", demo("skylands", "backflip", "firework")],
  ["frost", "Frost", demo("frost", "cast", "freeze")],
  ["desert", "Desert", demo("desert", "dance", "twister")],
  ["volcano", "Volcano", demo("volcano", "roar", "lavaburst")],
  ["crystal", "Crystal", demo("crystal", "charge", "powerup")],
  ["mushroom", "Mushroom", demo("mushroom", "meditate", "heal")],
  ["reef", "Reef", demo("reef", "swim", "shield")],
  ["cherry", "Cherry", demo("cherry", "victory", "party")],
  ["neon", "Neon", demo("neon", "roundhouse", "lightning")],
  ["moon", "Moon", demo("moon", "spin_jump", "meteor")],
  ["sculk", "Sculk", demo("sculk", "idle", "portal")],
  ["glitch", "Glitch", demo("glitch", "robot", "tear", "hologram")],
  ["autumn", "Autumn", demo("autumn", "wave", "levelup")],
];

/** The film flashes hard, so visitors choose it. A calm clip greets them instead. */
export const opening = list.findIndex(([id]) => id === "frost");

export const renders: Render[] = list.map(([id, name, command]) => ({
  id,
  name,
  command,
  note: id === "film" ? "38 seconds, flashing lights" : undefined,
  thumb: thumbs[`./media/thumb/${id}.webp`],
  small: low[`./media/low/${id}.mp4`],
  sharp: id === "film" ? "./media/Overdrive-HD.mp4" : `./media/dimensions/${id}.mp4`,
}));
