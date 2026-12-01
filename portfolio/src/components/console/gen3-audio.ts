import sfx from "@/data/sfx.json";
import extras from "@/data/extras.json";
import { isMuted } from "./music";

/* Emerald's own sound effects and every species' cry (scripts/worlds/export-sfx.py), played through Web Audio.
   Each file is fetched the first time it's needed and kept. Follows the music toggle: muted means silent. */
type Se = keyof typeof sfx.se;
const VOLUME = 0.55;
let ctx: AudioContext | null = null;
const buffers = new Map<string, Promise<AudioBuffer | null>>();

function load(src: string) {
  let b = buffers.get(src);
  if (!b) {
    ctx ??= new AudioContext();
    const audio = ctx;
    b = fetch(src).then(r => r.arrayBuffer()).then(d => audio.decodeAudioData(d)).catch(() => null);
    buffers.set(src, b);
  }
  return b;
}

function play(src: string | undefined) {
  if (!src || isMuted()) return;
  load(src).then(data => {
    if (!data || !ctx) return;
    if (ctx.state === "suspended") void ctx.resume();
    const source = ctx.createBufferSource(), gain = ctx.createGain();
    source.buffer = data; gain.gain.value = VOLUME;
    source.connect(gain).connect(ctx.destination); source.start();
  });
}

/** A sound effect by its Emerald role: select (cursor, confirm, back, advancing text), win_open (Start menu),
 *  door, exit, wall_hit, warp_in, warp_out, ball_open, pin, save, ... */
export const se = (name: Se | "sliding_door") => play(name === "sliding_door" ? extras.sfx.sliding_door : sfx.se[name]);
/** A Pokémon's cry, by species folder name (e.g. "ho_oh"). */
export const cry = (species: string) => play((sfx.cries as Record<string, string>)[species]);
/** Fetch a sound ahead of time so the first play isn't late. */
export const preload = (name: Se) => { if (!isMuted()) void load(sfx.se[name]); };
