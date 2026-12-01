/* Shiny Pokémon for the Sapphire cartridge. Every sprite is saved with its species' normal palette; its shiny form
   swaps each normal colour for the shiny one (scripts/worlds/export-shiny.py writes the maps, or a ready shiny PNG
   where a palette repeats a colour). Odds are the Shiny Charm's (Gen 6 on): 3 in 4096. */

/** Chance that a wild Pokémon or a legendary is shiny: the Shiny Charm's 3/4096. */
export const SHINY_ODDS = 3 / 4096;
export const rollShiny = () => Math.random() < SHINY_ODDS;
/** Sprite sets with shiny colours: overworld followers, Gen 3 fronts, and the FireRed / DP / BW2 fronts. Red/Blue had
 *  no shiny Pokémon. */
export type ShinySet = "ow" | "gen3" | "frlg" | "dp" | "bw2";
export const hasShiny = (set: string): set is ShinySet => ["ow", "gen3", "frlg", "dp", "bw2"].includes(set);

type Img = (src: string) => HTMLImageElement;
type Ready = (i: HTMLImageElement) => boolean;
let table: Record<string, Record<string, string>> | null = null;
let loading = false;
/** Fetch the shiny colour maps (once). */
export function loadShiny() {
  if (table || loading) return;
  loading = true;
  fetch("/rustboro/shiny.json").then(r => r.json()).then(t => { table = t; }).catch(() => { loading = false; });
}

const made = new Map<string, HTMLCanvasElement>();
/** The shiny form of the sprite at `src` (`species` in sprite set `set`), or null while its pieces load. */
export function shinyOf(set: ShinySet, species: string, src: string, img: Img, ready: Ready): HTMLCanvasElement | HTMLImageElement | null {
  const entry = table?.[set]?.[species];
  if (entry === undefined) return null;
  if (entry.startsWith("@")) { const i = img(entry.slice(1)); return ready(i) ? i : null; }
  const key = `${set}:${species}`;
  const done = made.get(key);
  if (done) return done;
  const base = img(src);
  if (!ready(base)) return null;
  const swap = new Map(entry ? entry.split(",").map(p => { const [a, b] = p.split(">"); return [parseInt(a, 16), parseInt(b, 16)]; }) : []);
  const c = document.createElement("canvas"); c.width = base.naturalWidth; c.height = base.naturalHeight;
  const g = c.getContext("2d")!; g.drawImage(base, 0, 0);
  const data = g.getImageData(0, 0, c.width, c.height), d = data.data;
  for (let i = 0; i < d.length; i += 4) {
    if (!d[i + 3]) continue;
    const to = swap.get((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
    if (to !== undefined) { d[i] = to >> 16; d[i + 1] = (to >> 8) & 255; d[i + 2] = to & 255; }
  }
  g.putImageData(data, 0, 0);
  made.set(key, c);
  return c;
}
