"use client";

import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import town from "@/data/rustboro.json";
import { cry, se } from "./gen3-audio";
import { isMuted, play as playMusic, songFor, stop as stopMusic } from "./music";
import gen3 from "@/data/gen3-ui.json";
import dexCard from "@/data/dex-card.json";
import extras from "@/data/extras.json";
import seofon from "@/data/seofon.json";
import { drawTitle, TITLE_READY } from "./title";
import { hasShiny, loadShiny, rollShiny, shinyOf } from "./shiny";
import { arrowBattle, drawBattle, envFor, pressBattle, preloadBattle, showsField, startBattle, stepBattle, tapBattle, type Battle } from "./battle";
import { art, drawDialog, drawPopup, drawMenu, drawText, drawWindow, INK, ITEM_INDEX, measure, pages, wrap } from "./gen3-text";
import { achievements } from "@/data/index";
import { BADGES, FOLK_QUOTES, FOLK_SPECIAL, FOLLOWER_LINES, folkLine, HOST_LINES, PARTY, POCKETS, signLine, stats } from "./rustboro-content";

/* Rustboro City on the 3DS's top screen (240x160, the GBA's own size). Seofon walks pokeemerald's real map and the
   six buildings the portfolio uses (scripts/worlds/export-rustboro.py) on their tile grids. Townsfolk wander and
   talk; each building's host sums up a section from the site's data and offers Read more. START opens Emerald's
   menu with the POKéMON and BAG screens drawn from the decomp's art (scripts/worlds/export-gen3-ui.py).
   Everything is drawn on the canvas, text included, with the game's own font. */
export type Dir = "up" | "down" | "left" | "right";
export type Button = "a" | "b" | "start" | "select";
export type GameHandle = { hold: (dir: Dir | null) => void; press: (key: Button) => void; run: (on: boolean) => void; walkTo: (section: string) => void };
type Room = { width: number; height: number; ground: string; above: string; blocked: string[]; folk: ((typeof town.folk)[number] & { bw2?: boolean; mon?: boolean; roam?: number[]; gen1?: boolean; single?: boolean; dp?: boolean; fw?: number; frames?: number; portrait?: string; fly?: number[]; cutscene?: string })[];
  exits?: { x: number; y: number; to: number }[]; closed?: number[][]; host?: number; name?: string | null;
  /** Legendary rooms: the return ring's tile, where Seofon arrives, and the legendary waiting there. */
  ring?: number[]; arrive?: number[]; legend?: string;
  /** Tileset animation: each animated 16px cell's frames, one atlas row per cell; a step every `ticks` frames. */
  anim?: { src: string; frames: number; ticks: number; cells: number[][] } | null;
  /** Water: "w" where you'd SURF, "f" up a waterfall, "." elsewhere (water is blocked to walkers). */
  water?: string[];
  /** Ledges: the direction you can hop down them ("n" "s" "e" "w"), "." elsewhere. */
  ledges?: string[];
  /** Grass that rustles underfoot: "t" tall grass, "l" long grass, "." elsewhere. */
  grass?: string[];
  /** Map name pop-up theme shown on arrival (town and the legendary rooms; buildings show none, as in the game). */
  popup?: string;
  /** Seofon's House (scripts/worlds/export-seofon.py): the ground drawn per time of day (the window), stairs to
   *  another room, the chair Seofon can sit on, and things to examine. */
  groundByTime?: Record<"day" | "sunset" | "night", string>;
  warps?: { x: number; y: number; to: string | null; tx?: number; ty?: number; dir?: Dir; text?: string }[];
  /** Hoopa rings to another room (2F to the museum and back): where they stand, where Seofon lands, and the prompt. */
  rings?: { x: number; y: number; to: string; tx: number; ty: number; dir: Dir; text: string[] }[];
  /** A keyboard's RGB underglow: `n` lights `step` px apart from (x, y), cycling through a rainbow that flows along. */
  rgb?: { x: number; y: number; n: number; step: number };
  seat?: { x: number; y: number; src: string; dx: number; dy: number };
  /** A song (YouTube video id) that plays through YouTube's embed while Seofon is in this room, sound on. */
  tube?: { id: string; title: string };
  /** Birds that fly in once a resident's cutscene ends (the rooftop), and what they say ({NAME}: the species). */
  flock?: Room["folk"];
  flockLines?: string[];
  inspect?: { x: number; y: number; text?: string | string[]; kind?: string; page?: string; card?: string }[] };
type Folk = { id: string; src: string; h: number; x: number; y: number; dir: Dir; moving: Dir | null; t: number; step: number;
  home: [number, number]; wait: number; moves: boolean; looks: boolean; bw2: boolean;
  /** A POKéMON (follower sprite), where it may wander ([x0, y0, x1, y1]), and whether it's a wild one roaming free. */
  mon: boolean; roam: number[] | null; wild: boolean;
  /** Legendary sprites from other games: Red/Blue (16x16 frames), a single front frame (FireRed, Regigigas), or
   *  Diamond/Pearl (fw x h frames: a two-frame idle, or Shaymin's walking sheet). */
  sheet: "gen1" | "single" | "dp" | null; fw: number; frames: number;
  /** A legendary out of reach (in lava or a pool Seofon can't get onto) comes ashore along these steps when he's near. */
  approach: Dir[] | null;
  /** Shiny (Shiny Charm odds); `sparkle` counts frames since its sparkle started on screen (-1: not yet). */
  shiny: boolean; sparkle: number;
  /** Flying in (the rooftop's birds): frames since arrival, where it comes from (px from its tile), its delay. */
  fly: { t: number; ox: number; oy: number; delay: number } | null;
  /** Art shown beside the dialogue box when Seofon talks to them, and the picture that pops up after (once a visit). */
  portrait: string | null; cutscene: string | null };
type Ui =
  | { kind: "none" }
  | { kind: "talk"; pages: string[][]; page: number; section?: string; cursor: number; act?: (choice: number) => void; portrait?: string; then?: () => void }
  | { kind: "cutscene"; src: string; t: number; closing: number | null; then: () => void }
  | { kind: "start"; cursor: number }
  | { kind: "party"; cursor: number; note: string | null; menu: number | null; switching: number | null }
  | { kind: "summary"; mon: number; page: number; ribbon: number }
  | { kind: "bag"; pocket: number; cursor: number; scroll: number; action: number | null }
  | { kind: "card"; badge: number | null }
  | { kind: "dex"; cursor: number; entry: boolean; era: number }
  | { kind: "title"; t: number }
  | { kind: "battle"; b: Battle }
  | { kind: "binder"; page: string; cursor: number; zoom: boolean; single?: CardInfo; t: number }
  | { kind: "clock" };

const ROOMS: Record<string, Room> = { town: town as unknown as Room, ...(town.interiors as unknown as Record<string, Room>),
  ...(seofon.rooms as unknown as Record<string, Room>) };
// Seofon's House moved into Rustboro Flat 1 (2F: the card gallery); Cutter's House is Emerald's again.
for (const [i, d] of Object.entries(seofon.doors)) Object.assign(town.doors[Number(i)], d);
const MUSIC_ALIAS = seofon.music as Record<string, string>;
type CardInfo = { src: string; name: string; set: string; code: string };
const BINDERS = seofon.binders as Record<string, { title: string; cards: CardInfo[] }>;
const CARD_INFO = seofon.cards as Record<string, CardInfo>;
const CLOCK = seofon.clock as { face: string; hands: string; backdrop: string; centre: number[]; coords: number[][]; minute: number[]; hour: number[]; am: number[]; pm: number[]; timezone: string };
/** Singapore time (the owner's), whatever the visitor's timezone: [hours 0-23, minutes]. */
const clockTime = (): [number, number] => {
  try {
    const parts = new Intl.DateTimeFormat("en-GB", { timeZone: CLOCK.timezone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date());
    return [Number(parts.find(p => p.type === "hour")?.value ?? 0), Number(parts.find(p => p.type === "minute")?.value ?? 0)];
  } catch { const d = new Date(Date.now() + 8 * 3600e3); return [d.getUTCHours(), d.getUTCMinutes()]; }
};
/** The window outside: day 7:00-17:00, sunset at dusk and dawn, night otherwise (the visitor's own clock). */
const timeOfDay = (): "day" | "sunset" | "night" => { const h = new Date().getHours(); return h >= 7 && h < 17 ? "day" : (h >= 17 && h < 19) || (h >= 5 && h < 7) ? "sunset" : "night"; };
/** YOASOBI's "Ano Yume o Nazotte" (official video, YOASOBI's channel), played through YouTube's own embed, unseen,
 *  while Seofon listens at the monitor. Only after the visitor presses A there; stops on leaving or closing. */
let yt: HTMLIFrameElement | null = null;
/** A song through YouTube's own embed (no-cookie), unseen; one at a time. */
const startTube = (id: string, title: string) => {
  if (yt) return;
  yt = document.createElement("iframe"); yt.src = `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&controls=0&playsinline=1&loop=1&playlist=${id}`;
  yt.allow = "autoplay; encrypted-media"; yt.title = title;
  Object.assign(yt.style, { position: "fixed", width: "2px", height: "2px", left: "-20px", top: "-20px", opacity: "0", pointerEvents: "none", border: "0" });
  document.body.appendChild(yt);
};
const startYoasobi = () => startTube("sAuEeM_6zpk", "YOASOBI - Ano Yume o Nazotte");
const stopYoasobi = () => { yt?.remove(); yt = null; };
const T = town.tile, VIEW_W = 240, VIEW_H = 160, FRAME = town.rosa.frame;
const WALK = 16, RUN = 8;                                  // frames per tile: Gen 3 walking and running pace
const DELTA: Record<Dir, [number, number]> = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const BACK: Record<Dir, Dir> = { up: "down", down: "up", left: "right", right: "left" };
const DIRS: Dir[] = ["up", "down", "left", "right"];
const ROW: Record<Dir, number> = Object.fromEntries(town.rosa.order.map((d, i) => [d, i])) as Record<Dir, number>;
/** Gen 3 people sheets: face down/up/left, then two walking frames each; right is left mirrored. */
const FOLK_STAND: Record<Dir, number> = { down: 0, up: 1, left: 2, right: 2 };
const FOLK_WALK: Record<Dir, number> = { down: 3, up: 5, left: 7, right: 7 };
/** Emerald's Start menu order (start_menu.c), with the player's entry under Seofon's name. */
const START_ITEMS = ["POKéDEX", "POKéMON", "BAG", "SEOFON", "EXIT"];
const START_INDEX = (item: string) => START_ITEMS.indexOf(item);
const ERA_NAMES: Record<string, string> = { gen3: "EMERALD", gen1: "RED/BLUE", frlg: "FIRERED", dp: "DIAMOND/PEARL", bw2: "BLACK 2/WHITE 2" };
const DEX = dexCard.dex as unknown as {
  list: string; info: string; digits: string;
  layout: { list: { rows: number[]; selectedRow: number; number: number; name: number; seen: { digits: number[][] }; own: { digits: number[][] } };
    info: { number: number[]; name: number[]; category: number[]; heightLabel: number[]; height: number[]; weightLabel: number[]; weight: number[]; description: { y: number } } };
  sprites: Record<string, string | Record<string, string | { src: string }>>;
  species: Record<string, { num: number; category: string; height: string; weight: string }>;
};
const CARD = dexCard.card as unknown as { bg: string; portrait: string; badges: string; star: string;
  layout: { name: { pos: number[] }; id: { y: number; center: number[] }; money: { pos: number[]; right: number; y: number };
    pokedex: { pos: number[]; right: number; y: number }; time: { pos: number[]; y: number; hours: number; colon: number; minutes: number };
    portrait: { pos: number[] }; badges: number[][]; stars: { pos: number[]; step: number } } };
const DEX_TEXT = extras.dexText as Record<string, string>;
const NAME_WORDS = new Set(Object.keys((town as unknown as { mons: Record<string, unknown> }).mons).filter(k => !k.includes("_")));
const dexCache = new Map<string, string[]>();
function dexLines(species: string) {
  let lines = dexCache.get(species);
  if (!lines) {
    lines = (DEX_TEXT[species] ?? "").split("\n").map(l => l.replace(/[A-Za-zéÉ]+/g, w => NAME_WORDS.has(w.toLowerCase()) ? w.toUpperCase() : w));
    dexCache.set(species, lines);
  }
  return lines;
}
/** The sprite a Pokédex entry shows for one of the eras it was seen in. */
const dexSprite = (species: string, era: string): string | undefined => {
  if (era === "gen3") return `${DEX.sprites.gen3}${species}.png`;
  const entry = (DEX.sprites[era] as Record<string, string | { src: string }>)?.[species];  // a path, or { src, ... } (Red/Blue)
  return typeof entry === "string" ? entry : entry?.src;
};
const CHOICES = ["READ MORE", "KEEP EXPLORING"];
const YES_NO = ["YES", "NO"];
const LEGEND_ROOMS = Object.keys(ROOMS).filter(k => k.startsWith("legend-"));
/** Legendary rooms grouped by who waits there: some legendaries have several (the lake trio and Regis appear in
 *  Emerald, DP and BW2), so rings pick a legendary first and then one of its rooms, keeping every legendary equally
 *  likely. */
const ROOMS_BY_LEGEND = LEGEND_ROOMS.reduce<Record<string, string[]>>((acc, k) => { (acc[ROOMS[k].legend!] ??= []).push(k); return acc; }, {});
const PORTALS_MIN = 2, PORTALS_MAX = 3;
/** Menu key repeat: frames before a held arrow repeats, then frames between repeats. */
const HOLD_DELAY = 20, HOLD_EVERY = 4;
/** Door animations (field_door.c): per Rustboro door, its strip of 16x32 frames and the open/close sequences
 *  ([frame, game frames]; frame -1 is the map's own closed door). Doors are always on a building's south face. */
type DoorAnim = { x: number; y: number; src: string; open: number[][]; close: number[][]; sound: string };
const DOOR_ANIMS = new Map((extras.doors as DoorAnim[]).map(d => [`${d.x},${d.y}`, d]));
const seqLength = (seq: number[][]) => seq.reduce((a, [, d]) => a + d, 0);
const seqFrame = (seq: number[][], t: number) => { let acc = 0; for (const [f, d] of seq) { if (t < acc + d) return f; acc += d; } return seq[seq.length - 1][0]; };
/** Sapphire's title screen shows once per visit to the page; reopening the 3DS goes straight back to the game. */
let titleShown = false;
/** Hopping a ledge (event_object_movement.c): JUMP_DISTANCE_FAR over 32 frames, height sJumpY_High[timer >> 1]. */
const JUMP_Y = [-4, -6, -8, -10, -11, -12, -12, -12, -11, -10, -9, -8, -6, -4, 0, 0];
const HOP: Record<Dir, string> = { up: "n", down: "s", left: "w", right: "e" };
/** Party members that can carry Seofon over water (SURF) and up waterfalls (WATERFALL). */
const SWIMMERS = ["greninja", "dragonite"];
const BAG_ROWS = 8;
const PARTY_ACTIONS = ["SUMMARY", "SWITCH", "CANCEL"];
const STAT_NAMES = [["HP", "ATTACK", "DEFENSE"], ["SP. ATK", "SP. DEF", "SPEED"]];

const inside = (r: Room, x: number, y: number) => x >= 0 && y >= 0 && x < r.width && y < r.height;
const tileOpen = (r: Room, x: number, y: number) => inside(r, x, y) && r.blocked[y][x] === "0";
const exitAt = (r: Room, x: number, y: number) => r.exits?.find(e => e.x === x && e.y === y);
const closedAt = (r: Room, x: number, y: number) => r.closed?.some(([cx, cy]) => cx === x && cy === y);
const spawnFolk = (r: Room): Folk[] => r.folk.map(f => ({
  id: f.id, src: f.src, h: f.h, x: f.x, y: f.y, dir: f.facing as Dir, moving: null, t: 0, step: 0,
  home: [f.x, f.y], wait: 60 + Math.random() * 180, moves: f.moves, looks: f.looks, bw2: Boolean(f.bw2),
  mon: Boolean(f.mon), roam: f.roam ?? null, wild: false,
  sheet: f.gen1 ? "gen1" : f.single ? "single" : f.dp ? "dp" : null, fw: f.fw ?? 16, frames: f.frames ?? 1,
  approach: r.legend === f.id ? approachFor(r, f.x, f.y) : null,
  // Legendaries can be shiny too, except in Red/Blue's rooms (Gen 1 had no shiny Pokémon).
  shiny: (f as { shiny?: boolean }).shiny === true || (r.legend === f.id && eraOf(r) !== "gen1" && rollShiny()), sparkle: -1,
  fly: f.fly ? { t: 0, ox: f.fly[0], oy: f.fly[1], delay: f.fly[2] ?? 0 } : null, portrait: f.portrait ?? null, cutscene: f.cutscene ?? null }));
/** Frames a bird takes to glide in from off screen to its tile. */
const FLY = 72;
/** Follower-style POKéMON never stand still: their two frames loop like sAnim_Go*2F (0,1,1,0), faster on the move. */
const monStep = (tick: number, moving: boolean) => [0, 1, 1, 0][Math.floor(tick / (moving ? 6 : 10)) % 4];
/** Every species' follower sprite: [frame size, asymmetric]. */
const MONS = (town as unknown as { mons: Record<string, [number, boolean]> }).mons;
/** Residents on follower-style sheets who aren't POKéMON: [frame size, asymmetric] (Yangyang's right frames are her own). */
const SHEETS: Record<string, [number, boolean]> = { yangyang: [32, true] };
/** Species that wait behind a Hoopa ring never roam the overworld, so meeting them stays a surprise. */
const LEGENDARY = new Set(Object.values(ROOMS).map(r => r.legend).filter(Boolean) as string[]);
const SPECIES = Object.keys(MONS).filter(m => !LEGENDARY.has(m));
/** Grass field effects (field_effect_objects.h): tall grass plays frames 1,2,3,4,0 for 10 frames each, long grass
 *  1,2,0,3,0,3,0; afterwards frame 0 stays in front of whoever stands in it. */
const GRASS_FX: Record<string, { src: string; seq: [number, number][] }> = {
  t: { src: "/rustboro/tall-grass.png", seq: [[1, 10], [2, 10], [3, 10], [4, 10], [0, 10]] },
  l: { src: "/rustboro/long-grass.png", seq: [[1, 3], [2, 3], [0, 4], [3, 4], [0, 4], [3, 4], [0, 4]] },
};
/** Which game's Pokédex sprite a sighting earns: the room's era (Red/Blue, FireRed, DP, BW2) or Gen 3. */
const eraOf = (r: Room) => (r as Room & { era?: string }).era ?? "gen3";
/** Species names as the games print them (folder names lose their hyphens, dots and symbols). */
const NAMES: Record<string, string> = {
  ho_oh: "HO-OH", porygon_z: "PORYGON-Z", jangmo_o: "JANGMO-O", hakamo_o: "HAKAMO-O", kommo_o: "KOMMO-O",
  chi_yu: "CHI-YU", chien_pao: "CHIEN-PAO", ting_lu: "TING-LU", wo_chien: "WO-CHIEN", mr_mime: "MR. MIME", mr_rime: "MR. RIME",
  mime_jr: "MIME JR.", type_null: "TYPE: NULL", farfetchd: "FARFETCH’D", sirfetchd: "SIRFETCH’D", flabebe: "FLABéBé",
  nidoran_f: "NIDORAN♀", nidoran_m: "NIDORAN♂",
};
const monName = (species: string) => NAMES[species] ?? species.replace(/_/g, " ").toUpperCase();
/** Wild POKéMON roaming town and the routes: up to WILD_MAX around Seofon, turning up between WILD_MIN and
 *  WILD_NEAR tiles away and wandering off home once WILD_FAR behind. */
const WILD_MAX = 5, WILD_MIN = 6, WILD_NEAR = 14, WILD_FAR = 20, WILD_RATE = 0.03;

/** If Seofon can't walk up beside the legendary at (x, y), the steps that bring it to the nearest tile he can walk to;
 *  otherwise null. Groudon stands in lava (and some legendaries across water) that these maps keep solid or only
 *  half surfable, so it comes ashore instead. */
function approachFor(r: Room, x: number, y: number): Dir[] | null {
  if (!r.arrive) return null;
  const key = (a: number, b: number) => b * r.width + a, reach = new Set([key(r.arrive[0], r.arrive[1])]), queue = [r.arrive as [number, number]];
  while (queue.length) {
    const [a, b] = queue.shift()!;
    for (const [dx, dy] of Object.values(DELTA)) if (!reach.has(key(a + dx, b + dy)) && tileOpen(r, a + dx, b + dy)) { reach.add(key(a + dx, b + dy)); queue.push([a + dx, b + dy]); }
  }
  if (Object.values(DELTA).some(([dx, dy]) => reach.has(key(x + dx, y + dy)))) return null;
  const steps = path(r, [x, y], (a, b) => reach.has(key(a, b)) && tileOpen(r, a, b) && !(r.ring && Math.abs(r.ring[0] - a) + Math.abs(r.ring[1] - b) < 2), (a, b) => inside(r, a, b));
  return steps.length ? steps : null;
}

/** Shortest 4-way walk on `room` from `from` to any tile where `goal` holds. Returns the steps. */
function path(room: Room, from: [number, number], goal: (x: number, y: number) => boolean, through?: (x: number, y: number) => boolean): Dir[] {
  const key = (x: number, y: number) => y * room.width + x;
  const prev = new Map<number, [number, Dir] | null>([[key(...from), null]]);
  const queue: [number, number][] = [from];
  while (queue.length) {
    const [x, y] = queue.shift()!;
    if (goal(x, y)) {
      const dirs: Dir[] = []; let k = key(x, y);
      for (let p = prev.get(k); p; p = prev.get(k)) { dirs.unshift(p[1]); k = p[0]; }
      return dirs;
    }
    for (const dir of DIRS) {
      const nx = x + DELTA[dir][0], ny = y + DELTA[dir][1];
      if (!prev.has(key(nx, ny)) && (tileOpen(room, nx, ny) || through?.(nx, ny))) { prev.set(key(nx, ny), [key(x, y), dir]); queue.push([nx, ny]); }
    }
  }
  return [];
}

/** The lead POKéMON walking behind Seofon (pokeemerald-expansion's followers): it steps into the tile Seofon
 *  just left, and comes out of its ball on the first step after a door. */
type Pet = { x: number; y: number; dir: Dir; moving: Dir | null; t: number; shown: boolean };
type Save = { map: string; x: number; y: number; dir: Dir; order: number[]; surf?: boolean; seen?: Record<string, string[]>; time?: number };
const PARTY_SPECIES = new Set(PARTY.map(m => m.species));
const SAVE_KEY = "kevan-3ds-sapphire-v2";
/** The Pokédex (species seen, with the eras of their sprites) and play time: kept apart from the game save, which may
 *  be reset when maps change, and never versioned away. */
const DEX_KEY = "kevan-3ds-pokedex";
type Dex = { seen: Record<string, string[]>; time: number; owned?: string[]; shiny?: Record<string, string[]> }; // v2: routes stitched on (town coordinates moved)
const FOLLOW = gen3.followers as Record<string, { size: number; asym: boolean }>;
function fresh() {
  return {
    map: "town", x: town.start[0], y: town.start[1], dir: "down" as Dir, moving: null as Dir | null, t: 0, walked: 0,
    held: null as Dir | null, queue: [] as Dir[], running: false, goal: null as string | null, pause: 0,
    folk: spawnFolk(town as Room), fade: null as { t: number; then: () => void; done: boolean } | null, tick: 0,
    ui: { kind: "none" } as Ui, order: PARTY.map((_, i) => i), target: null as Folk | null,
    /** Pokédex: species seen, with the eras of the sprites earned (gen3, gen1, frlg, dp, bw2). The party counts. */
    seen: Object.fromEntries(PARTY.map(m => [m.species, ["gen3"]])) as Record<string, string[]>,
    playFrames: 0,
    /** Legendaries caught (the party is owned too, but not listed here). Caught ones no longer wait behind rings. */
    owned: [] as string[],
    /** Species seen shiny, with the eras of the shiny sprites seen. */
    shinySeen: {} as Record<string, string[]>,
    pet: { x: town.start[0], y: town.start[1], dir: "down", moving: null, t: 0, shown: false } as Pet,
    /** The rooftop's birds have come this visit (after Yangyang's cutscene). */
    flocked: false,
    portals: [] as Portal[], back: null as { x: number; y: number; dir: Dir } | null,
    bumped: -99, jumpSteps: 0, door: null as { anim: DoorAnim; t: number; mode: "open" | "in" | "opened" | "close"; then?: () => void } | null, surfing: false, landing: false, climbing: false, popup: null as { name: string; theme: string; t: number } | null, ripples: [] as { x: number; y: number; t: number }[],
    grassFx: [] as { x: number; y: number; kind: string; t: number }[],
    /** An arrow held in a menu: long lists (Pokédex, bag) keep scrolling while it's down. */
    menuHold: null as { dir: Dir; t: number } | null,
  };
}
/** A Hoopa ring somewhere on the big map, leading to one legendary room. */
/** A ring: in town to a legendary room, in a legendary room home to town, or between rooms (`room`: a Room ring). */
type Portal = { x: number; y: number; to: string; room?: NonNullable<Room["rings"]>[number] };
/** 2-3 rings at random open tiles anywhere on the map (not by doors or where someone stands), each to a random
 *  legendary room. Placed afresh on every visit. */
function placePortals(owned: string[]): Portal[] {
  const out: Portal[] = [], r = ROOMS.town, w = r.width;
  // Only where Seofon can walk to from the start (no fenced pockets, ledge tops or islands), with open ground on
  // all sides so a ring never plugs a path, and the tile in front of it reachable too.
  const reach = new Set<number>([town.start[1] * w + town.start[0]]), queue = [town.start as [number, number]];
  while (queue.length) {
    const [x, y] = queue.shift()!;
    for (const [dx, dy] of Object.values(DELTA)) {
      const nx = x + dx, ny = y + dy, k = ny * w + nx;
      if (!reach.has(k) && tileOpen(r, nx, ny)) { reach.add(k); queue.push([nx, ny]); }
    }
  }
  const reachable = (x: number, y: number) => reach.has(y * w + x);
  const roomy = (x: number, y: number) => [-1, 0, 1].every(dx => [-1, 0, 1].every(dy => reachable(x + dx, y + dy)));
  const spots = [...reach].map(k => [k % w, Math.floor(k / w)]).filter(([x, y]) => roomy(x, y) && reachable(x, y + 2)
    && !town.doors.some(d => Math.abs(d.x - x) + Math.abs(d.y - y) < 3) && !r.folk.some(f => Math.abs(f.x - x) + Math.abs(f.y - y) < 2)
    && Math.abs(x - town.start[0]) + Math.abs(y - town.start[1]) > 3);
  const count = PORTALS_MIN + Math.floor(Math.random() * (PORTALS_MAX - PORTALS_MIN + 1));
  // A different legendary behind each ring, every legendary equally likely, then one of its rooms.
  const legends = Object.keys(ROOMS_BY_LEGEND).filter(l => !owned.includes(l));
  for (let i = legends.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [legends[i], legends[j]] = [legends[j], legends[i]]; }
  legends.length = Math.min(count, legends.length);
  for (let tries = 0; out.length < legends.length && tries < 500 && spots.length; tries++) {
    const [x, y] = spots[Math.floor(Math.random() * spots.length)];
    if (out.some(o => Math.abs(o.x - x) + Math.abs(o.y - y) < 12)) continue;
    const rooms = ROOMS_BY_LEGEND[legends[out.length]];
    out.push({ x, y, to: rooms[Math.floor(Math.random() * rooms.length)] });
  }
  return out;
}
type State = ReturnType<typeof fresh>;
/** One game for the whole visit: closing the 3DS (or following Read more) and opening it again carries on. The
 *  map, position and party order also survive a reload. */
let game: State | null = null;
function load(): State {
  if (game) return game;
  game = fresh();
  // Dev only: lets browser tests reach the game state (stripped from production builds).
  if (process.env.NODE_ENV !== "production") (window as unknown as { __sapphire: State }).__sapphire = game;
  try {
    const saved = JSON.parse(localStorage.getItem(SAVE_KEY) ?? "null") as Save | null;
    const r = saved && !saved.map.startsWith("legend-") && ROOMS[saved.map];  // a legendary room's ring moves each visit
    if (saved && r && inside(r, saved.x, saved.y) && saved.order?.length === PARTY.length && [...saved.order].sort().join() === PARTY.map((_, i) => i).join()) {
      Object.assign(game, { map: saved.map, x: saved.x, y: saved.y, dir: saved.dir, order: saved.order, folk: spawnFolk(r),
        surfing: Boolean(saved.surf && r.water?.[saved.y]?.[saved.x] !== "." && r.water) });
      game.pet = { x: saved.x, y: saved.y, dir: saved.dir, moving: null, t: 0, shown: false };
    }
    // The Pokédex and play time live under their own key, so a change to the game save never wipes them; older
    // saves that kept them inside the game save are merged in once.
    const dex = JSON.parse(localStorage.getItem(DEX_KEY) ?? "null") as Dex | null;
    game.playFrames = Math.max(dex?.time ?? 0, saved?.time ?? 0);
    for (const seen of [saved?.seen, dex?.seen]) if (seen) for (const [k, eras] of Object.entries(seen)) game.seen[k] = [...new Set([...(game.seen[k] ?? []), ...eras])];
    game.owned = (dex?.owned ?? []).filter(k => LEGENDARY.has(k));
    game.shinySeen = dex?.shiny ?? {};
  } catch { /* storage unavailable: start fresh */ }
  game.portals = placePortals(game.owned);
  keep();
  return game;
}
/** Ask the browser to keep this site's storage instead of clearing it under pressure (Chrome, Firefox); asked once. */
function keep() {
  try { if (navigator.storage?.persist) void navigator.storage.persisted().then(done => { if (!done) void navigator.storage.persist(); }); } catch { /* unsupported */ }
}
function save(g: State) {
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify({ map: g.map, x: g.x, y: g.y, dir: g.dir, order: g.order, surf: g.surfing } satisfies Save));
    localStorage.setItem(DEX_KEY, JSON.stringify({ seen: g.seen, time: Math.floor(g.playFrames), owned: g.owned, shiny: g.shinySeen } satisfies Dex));
  } catch { /* storage unavailable or full */ }
}
/** Settle anything mid-step or mid-fade so the game resumes cleanly, then save. */
function settle(g: State) {
  if (g.moving) { g.x += DELTA[g.moving][0]; g.y += DELTA[g.moving][1]; g.moving = null; g.t = 0; if (g.landing) { g.surfing = false; g.landing = false; } }
  g.climbing = false;
  if (g.pet.moving) { g.pet.x += DELTA[g.pet.moving][0]; g.pet.y += DELTA[g.pet.moving][1]; g.pet.moving = null; }
  if (g.fade) { if (!g.fade.done) g.fade.then(); g.fade = null; if (g.moving) settle(g); }
  g.held = null; g.queue = []; g.running = false; g.goal = null;
  if (g.ui.kind === "talk" || g.ui.kind === "cutscene") g.ui = { kind: "none" };
  save(g);
}
const dirTo = (dx: number, dy: number): Dir => (dx > 0 ? "right" : dx < 0 ? "left" : dy > 0 ? "down" : "up");

const RustboroGame = forwardRef<GameHandle, { onSection: (section: string) => void; onLink: (href: string) => void }>(function RustboroGame({ onSection, onLink }, ref) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const s = useRef(load()).current;
  if (!titleShown) { titleShown = true; s.ui = { kind: "title", t: 0 }; }
  const team = () => s.order.map(i => PARTY[i]);
  /** Record a shiny sighting for the Pokédex (species, era of the sprite). */
  const seeShiny = (species: string, era: string) => {
    const had = s.shinySeen[species] ?? [];
    if (!had.includes(era)) { s.shinySeen[species] = [...had, era]; save(s); }
  };
  /** A Pokédex entry's sprites: each era seen, then each era seen shiny. */
  const dexVariants = (species: string): [string, boolean][] => [
    ...(s.seen[species] ?? ["gen3"]).map(e => [e, false] as [string, boolean]),
    ...(s.shinySeen[species] ?? []).map(e => [e, true] as [string, boolean])];
  /** The Pokédex list: every species seen, in National Dex order. */
  const dexList = () => Object.keys(s.seen).filter(k => DEX.species[k]).sort((a, b) => DEX.species[a].num - DEX.species[b].num);
  const handlers = useRef({ onSection, onLink }); handlers.current = { onSection, onLink };

  const room = () => ROOMS[s.map];
  /** The rooftop's birds take off for their tiles (any whose tile Seofon or his POKéMON is on stays away). */
  const releaseFlock = () => {
    const r = room(); s.flocked = true; s.ui = { kind: "none" };
    if (!r.flock?.length) return;
    const taken = (x: number, y: number) => (s.x === x && s.y === y) || (s.pet.shown && s.pet.x === x && s.pet.y === y);
    const birds = spawnFolk({ ...r, folk: r.flock }).filter(b => !taken(b.x, b.y));
    s.folk.push(...birds);
    if (birds[0]) cry(birds[0].id);
  };
  const folkAt = (x: number, y: number) => s.folk.find(f => (f.x === x && f.y === y) ||
    (f.moving && f.x + DELTA[f.moving][0] === x && f.y + DELTA[f.moving][1] === y));
  const say = (text: string | string[], section?: string, act?: (choice: number) => void) => {
    s.queue = []; s.held = null; s.ui = { kind: "talk", pages: pages(text), page: 0, section, cursor: 0, act };
  };
  const fadeTo = (then: () => void) => { s.fade = { t: 0, then, done: false }; s.queue = []; s.held = null; };

  const enter = (door: (typeof town.doors)[number]) => {
    if (!door.section || !ROOMS[door.section]) { se("select"); say("It's locked. Nobody seems to be home…"); return; }
    const section = door.section, anim = DOOR_ANIMS.get(`${door.x},${door.y}`);
    se(anim?.sound === "sliding_door" ? "sliding_door" : "door");  // field_door.c: GetDoorSoundEffect
    const warp = () => fadeTo(() => {
      const r = ROOMS[section], mat = r.exits![door.to] ?? r.exits![0];
      Object.assign(s, { map: section, x: mat.x, y: mat.y, dir: "up", moving: null, folk: spawnFolk(r) });
      s.pet = { x: mat.x, y: mat.y, dir: "up", moving: null, t: 0, shown: false }; s.surfing = s.climbing = s.landing = false; save(s);
      announce();   // buildings with a sign of their own (Seofon's House) show it on the way in
      s.queue = ["up"];
      if (s.goal === section) s.queue.push(...toHost());
    });
    // The door opens, Seofon walks into the doorway, then the warp (Task_DoDoorWarp).
    if (anim) { s.queue = []; s.held = null; s.door = { anim, t: 0, mode: "open", then: warp }; } else warp();
  };
  const leave = (mat: { to: number }) => {
    se("exit"); stopYoasobi();  // field_screen_effect.c DoWarp
    fadeTo(() => {
      const door = town.doors[mat.to];
      Object.assign(s, { map: "town", x: door.x, y: door.y, dir: "down", moving: null, folk: spawnFolk(town as Room) });
      s.pet = { x: door.x, y: door.y, dir: "down", moving: null, t: 0, shown: false }; s.surfing = s.climbing = s.landing = false; save(s);
      const anim = DOOR_ANIMS.get(`${door.x},${door.y}`);
      if (anim) s.door = { anim, t: seqLength(anim.open), mode: "opened" };
      s.queue = ["down"];
      const next = s.goal && town.doors.find(d => d.section === s.goal);
      if (next) s.queue.push(...path(town as Room, [door.x, door.y + 1], (x, y) => x === next.x && y === next.y, (x, y) => x === next.x && y === next.y));
    });
  };
  /** Up or down the stairs to another room of the same building (DoWarp: SE_EXIT, fade). */
  const climb = (w: NonNullable<Room["warps"]>[number]) => {
    se("exit"); stopYoasobi();
    fadeTo(() => {
      const r = ROOMS[w.to!], x = w.tx!, y = w.ty!, dir = w.dir ?? "down";
      Object.assign(s, { map: w.to!, x, y, dir, moving: null, folk: spawnFolk(r), flocked: false });
      s.pet = { x, y, dir, moving: null, t: 0, shown: false }; s.surfing = s.climbing = s.landing = false; save(s);
      announce();   // the floor's name: SEOFON'S HOUSE, 2F, ROOFTOP
      if (r.tube && !isMuted()) startTube(r.tube.id, r.tube.title);
    });
  };
  /** Steps from the mat to where Seofon can speak to the host (beside them, or across a counter). */
  const toHost = (): Dir[] => {
    const r = room(), host = r.host !== undefined ? s.folk[r.host] : null;
    if (!host) return [];
    const from = s.queue.length ? [s.x, s.y - 1] as [number, number] : [s.x, s.y] as [number, number];
    const reach = (x: number, y: number) => DIRS.some(d => {
      const [dx, dy] = DELTA[d];
      return (x + dx === host.x && y + dy === host.y) || (!tileOpen(r, x + dx, y + dy) && x + 2 * dx === host.x && y + 2 * dy === host.y);
    });
    const steps = path(r, from, reach);
    s.goal = "talk";
    return steps;
  };

  const step = (dir: Dir, queued: boolean) => {
    s.dir = dir;
    const r = room(), nx = s.x + DELTA[dir][0], ny = s.y + DELTA[dir][1];
    if (s.map !== "town" && dir === "down" && exitAt(r, s.x, s.y)) { leave(exitAt(r, s.x, s.y)!); return; }
    if (s.map === "town" && !s.door) { const door = town.doors.find(d => d.x === nx && d.y === ny); if (door) { enter(door); return; } }
    const stairs = r.warps?.find(w => w.x === nx && w.y === ny);
    if (stairs && !stairs.to) { se("select"); say(stairs.text ?? "The stairs are closed for now."); return; }
    if (stairs) { climb(stairs); return; }
    if (closedAt(r, nx, ny)) { say("The upper floors are closed to visitors today."); return; }
    if (portalAt(nx, ny)) { s.queue = []; return; }
    // A ledge you face the way it drops: hop over it to the tile beyond (PlayerJumpLedge), with SE_LEDGE.
    if (!s.surfing && r.ledges?.[ny]?.[nx] === HOP[dir]) {
      const lx = nx + DELTA[dir][0], ly = ny + DELTA[dir][1];
      if (tileOpen(r, lx, ly) && !folkAt(lx, ly) && !portalAt(lx, ly)) {
        s.moving = dir; s.t = 0; s.jumpSteps = 2; s.pet.shown = false; s.queue = []; se("ledge");
      }
      return;
    }
    if (s.surfing) {
      const wt = waterAt(nx, ny);
      if (wt === "w" || (wt === "f" && s.climbing)) {
        if (!folkAt(nx, ny)) { s.moving = dir; s.t = 0; s.ripples.push({ x: s.x, y: s.y, t: 0 }); }
        return;
      }
      if (s.climbing) { s.climbing = false; }
      if (tileOpen(r, nx, ny) && !folkAt(nx, ny)) { s.moving = dir; s.t = 0; s.landing = true; } else s.queue = [];
      return;
    }
    if (folkAt(nx, ny)) { if (queued) { s.queue.unshift(dir); s.pause = 10; } return; }
    if (tileOpen(r, nx, ny)) { s.moving = dir; s.t = 0; follow(); rustle(nx, ny); }
    else { s.queue = []; if (s.tick - s.bumped > 24) { se("wall_hit"); s.bumped = s.tick; } s.pause = 12; }
  };
  /** Seofon is leaving (s.x, s.y): the follower comes out there, or walks into it if it's next to it. */
  const follow = () => {
    const p = s.pet, dx = s.x - p.x, dy = s.y - p.y;
    if (!p.shown || Math.abs(dx) + Math.abs(dy) > 1) { if (!p.shown) cry(team()[0].species); Object.assign(p, { x: s.x, y: s.y, dir: s.dir, moving: null, shown: true }); return; }
    if (dx || dy) { p.moving = dirTo(dx, dy); p.dir = p.moving; p.t = 0; rustle(s.x, s.y); }
  };
  /** The ring at a tile: in town one of the scattered rings, in a legendary room the ring home. */
  const portalAt = (x: number, y: number): Portal | null => {
    const r = room();
    const link = r.rings?.find(g => g.x === x && g.y === y);
    if (link) return { x, y, to: link.to, room: link };
    if (r.ring) return r.ring[0] === x && r.ring[1] === y ? { x, y, to: "town" } : null;
    return s.map === "town" ? s.portals.find(p => p.x === x && p.y === y) ?? null : null;
  };
  /** On or right beside a ring: kept clear so nobody stands in front of it. */
  const nearRing = (x: number, y: number) => [[0, 0], [0, 1], [0, -1], [1, 0], [-1, 0]].some(([dx, dy]) => portalAt(x + dx, y + dy));
  const travel = (portal: Portal) => {
    se("warp_in");
    fadeTo(() => {
      window.setTimeout(() => se("warp_out"), 250);
      if (portal.room) {         // a ring between rooms: straight to its landing spot, like the stairs
        const r = ROOMS[portal.to], { tx, ty, dir } = portal.room;
        stopYoasobi();
        Object.assign(s, { map: portal.to, x: tx, y: ty, dir, moving: null, folk: spawnFolk(r), flocked: false });
        if (r.tube && !isMuted()) startTube(r.tube.id, r.tube.title);
      } else if (portal.to === "town") {
        const back = s.back ?? { x: town.start[0], y: town.start[1], dir: "down" as Dir };
        Object.assign(s, { map: "town", x: back.x, y: back.y, dir: back.dir, moving: null, folk: spawnFolk(ROOMS.town) });
      } else {
        const r = ROOMS[portal.to], [ax, ay] = r.arrive!, [rx, ry] = r.ring!;
        s.back = { x: s.x, y: s.y, dir: BACK[s.dir] };
        Object.assign(s, { map: portal.to, x: ax, y: ay, dir: dirTo(ax - rx, ay - ry), moving: null, folk: spawnFolk(r) });
      }
      s.pet = { x: s.x, y: s.y, dir: s.dir, moving: null, t: 0, shown: false }; s.surfing = s.climbing = s.landing = false; save(s);
      announce();
    });
  };
  /** Show the place's name the way Emerald does on arriving somewhere new. */
  const announce = () => { const r = room(); if (r.popup && r.name) s.popup = { name: r.name, theme: r.popup, t: 0 }; };
  const waterAt = (x: number, y: number) => room().water?.[y]?.[x] ?? ".";
  /** Someone is stepping onto (x, y): if it's grass, it rustles. */
  const rustle = (x: number, y: number) => {
    const kind = room().grass?.[y]?.[x];
    if (!kind || kind === ".") return;
    s.grassFx = s.grassFx.filter(g => g.x !== x || g.y !== y); s.grassFx.push({ x, y, kind, t: 0 });
  };
  const swimmer = () => team().find(m => SWIMMERS.includes(m.species)) ?? team()[0];
  const petAt = (x: number, y: number) => s.pet.shown && ((s.pet.x === x && s.pet.y === y) ||
    (s.pet.moving !== null && s.pet.x + DELTA[s.pet.moving][0] === x && s.pet.y + DELTA[s.pet.moving][1] === y));

  /** Things in Seofon's House: the monitor (YOASOBI), the trophies, binder pages and featured cards, plain lines. */
  const examine = (thing: NonNullable<Room["inspect"]>[number]) => {
    se("select");
    if (thing.kind === "yoasobi") {
      if (yt) { stopYoasobi(); say("The music fades out."); return; }
      if (!isMuted()) startYoasobi();
      say(thing.text ?? "YOASOBI is playing on the monitor."); return;
    }
    if (thing.kind === "trophies") {
      const won = achievements.filter(a => /hackathon/i.test(a)).map(a => `A trophy: ${a.split(" – ")[1] ?? a} at the ${a.split(" – ")[0]}.`);
      say([...(Array.isArray(thing.text) ? thing.text : [thing.text ?? ""]), ...won]); return;
    }
    if (thing.kind === "binder" && thing.page) { s.queue = []; s.held = null; s.ui = { kind: "binder", page: thing.page, cursor: 0, zoom: false, t: 0 }; return; }
    if (thing.kind === "card" && thing.card) { s.queue = []; s.held = null; s.ui = { kind: "binder", page: "", cursor: 0, zoom: true, single: CARD_INFO[thing.card], t: 0 }; return; }
    if (thing.kind === "clock") { s.queue = []; s.held = null; fadeTo(() => { s.ui = { kind: "clock" }; }); return; }
    say(thing.text ?? "");
  };
  /** A: talk to whoever Seofon faces (also across a counter), or read the sign ahead. */
  const interact = () => {
    const r = room(), [dx, dy] = DELTA[s.dir], fx = s.x + dx, fy = s.y + dy;
    const who = folkAt(fx, fy) ?? (!tileOpen(r, fx, fy) ? folkAt(fx + dx, fy + dy) : undefined);
    if (who) {
      who.dir = BACK[s.dir]; who.wait = 120;
      if (who.mon || who.sheet || r.legend === who.id) cry(who.id); else se("select");  // Pokémon cry when spoken to
      const index = s.folk.indexOf(who);
      if (s.map !== "town" && index === r.host) say(HOST_LINES[s.map], s.map);
      else if (who.wild) say(who.shiny ? [`The wild ${monName(who.id)} is looking at you curiously.`, "Its colours are unlike any you have seen… It's a shiny POKéMON!"] : `The wild ${monName(who.id)} is looking at you curiously.`);
      else if (r.legend && who.id === r.legend) {  // the legendary's cry, then a wild battle (as Emerald's scripts do)
        const lead = team()[0], era = eraOf(r);
        s.queue = []; s.held = null; s.goal = null;
        const set = dexSprite(who.id, era) ? era : "gen3";
        if (who.shiny && hasShiny(set)) seeShiny(who.id, set);
        s.ui = { kind: "battle", b: startBattle({ species: who.id, name: monName(who.id), front: dexSprite(who.id, set)!, set, shiny: who.shiny && hasShiny(set),
          env: envFor(who.id, r.name ?? "", Boolean(r.grass)), owned: s.owned.includes(who.id),
          lead: { species: lead.species, name: lead.name, level: lead.level, maxHp: stats(lead).values[0] } }) };
      }
      else if (FOLK_QUOTES[who.id]) {   // one of their lines at random, with their portrait beside the box
        const lines = FOLK_QUOTES[who.id];
        say(lines[Math.floor(Math.random() * lines.length)]);
        if (who.portrait && s.ui.kind === "talk") s.ui.portrait = who.portrait;
        // The first time each visit: her picture pops up as the dialogue closes, then the birds sweep in.
        const pic = who.cutscene;
        if (pic && !s.flocked && s.ui.kind === "talk") s.ui.then = () => { s.ui = { kind: "cutscene", src: pic, t: 0, closing: null, then: releaseFlock }; };
      }
      else if (who.mon && r.flockLines && !FOLK_SPECIAL[who.id]) say(r.flockLines[Math.floor(Math.random() * r.flockLines.length)].replace("{NAME}", monName(who.id)));
      else say(FOLK_SPECIAL[who.id] ?? folkLine(s.map, index));
      return;
    }
    const thing = r.inspect?.find(i => i.x === fx && i.y === fy);
    if (thing) { examine(thing); return; }
    const wt = waterAt(fx, fy);
    if (!s.surfing && wt === "w" && !folkAt(fx, fy)) {
      se("select");
      say(["The water is dyed a deep blue…", `Would you like to use SURF? ${swimmer().name} can carry you.`], undefined, c => {
        if (c) return;
        cry(swimmer().species); s.surfing = true; s.pet.shown = false; s.moving = s.dir; s.t = 0;  // FldEff_UseSurf plays its cry
      });
      return;
    }
    if (wt === "f") {
      se("select");
      if (!s.surfing || s.dir !== "up") { say("It's a large waterfall."); return; }
      say(["It's a large waterfall.", `Would you like to use WATERFALL? ${swimmer().name} can climb it.`], undefined, c => {
        if (c) return;
        let steps = 1; while (waterAt(s.x, s.y - steps) === "f") steps++;
        s.climbing = true; s.queue = Array(steps).fill("up");
      });
      return;
    }
    const ring = portalAt(fx, fy);
    if (ring) {
      se("select");
      if (ring.room) say(ring.room.text, undefined, c => { if (c === 0) travel(ring); });
      else if (ring.to === "town") say(["The golden ring hums softly. Through it, the streets of RUSTBORO CITY shimmer.", "Go back through the ring?"], undefined, c => { if (c === 0) travel(ring); });
      else say(["A golden ring is floating in midair… It swirls with a strange, faraway power.", "Something seems to be waiting on the other side. Step through the ring?"], undefined, c => { if (c === 0) travel(ring); });
      return;
    }
    if (petAt(fx, fy) && !s.surfing) {
      const lead = team()[0], line = FOLLOWER_LINES[Math.floor(Math.random() * FOLLOWER_LINES.length)];
      s.pet.dir = BACK[s.dir]; cry(lead.species); say(line.replace("{NAME}", lead.name)); return;
    }
    const sign = s.map === "town" && town.signs.find(g => g.x === fx && g.y === fy);
    if (sign) { se("select"); say(signLine(sign.script)); }
  };

  const moveCursor = (dir: Dir) => {
    const ui = s.ui, v = dir === "up" ? -1 : dir === "down" ? 1 : 0;
    if (ui.kind === "binder") {      // the 3 x 3 page, like flipping through the binder
      if (ui.zoom) return;
      const c = ui.cursor % 3, r = Math.floor(ui.cursor / 3);
      const nc = dir === "left" ? Math.max(0, c - 1) : dir === "right" ? Math.min(2, c + 1) : c, nr = Math.max(0, Math.min(2, r + v));
      const filled = BINDERS[ui.page]?.cards.length ?? 9;      // a page that isn't full: the cursor stays on the cards
      if (nr * 3 + nc !== ui.cursor && nr * 3 + nc < filled) { ui.cursor = nr * 3 + nc; se("select"); }
      return;
    }
    if (ui.kind === "talk" && (ui.section || ui.act) && ui.page === ui.pages.length - 1 && v) { ui.cursor = ui.cursor ? 0 : 1; se("select"); }
    else if (ui.kind === "start" && v) { ui.cursor = (ui.cursor + v + START_ITEMS.length) % START_ITEMS.length; se("select"); }
    else if (ui.kind === "card") {
      if (!v) { ui.badge = ((ui.badge ?? -1) + (dir === "right" ? 1 : -1) + BADGES.length) % BADGES.length; se("select"); }
    }
    else if (ui.kind === "battle") arrowBattle(ui.b, dir);
    else if (ui.kind === "dex") {
      const list = dexList();
      if (v && list.length) { ui.cursor = (ui.cursor + v + list.length) % list.length; ui.era = 0; se("select"); }
      else if (!v && ui.entry) {
        const eras = dexVariants(list[ui.cursor]);
        if (eras.length > 1) { ui.era = (ui.era + (dir === "right" ? 1 : -1) + eras.length) % eras.length; se("select"); }
      }
    }
    else if (ui.kind === "party" && ui.menu !== null) { if (v) { ui.menu = (ui.menu + v + PARTY_ACTIONS.length) % PARTY_ACTIONS.length; se("select"); } }
    else if (ui.kind === "summary") {
      const ribbons = team()[ui.mon].ribbons ?? [];
      if (v && ui.page === 2) { ui.ribbon = (ui.ribbon + v + ribbons.length) % ribbons.length; se("select"); }
      else if (v) { ui.mon = (ui.mon + v + PARTY.length) % PARTY.length; ui.ribbon = 0; if (ui.page === 2 && !team()[ui.mon].ribbons) ui.page = 1; se("select"); }
      else {
        // INFO, SKILLS, and RIBBONS for a POKéMON that has any.
        const page = Math.max(0, Math.min(ribbons.length ? 2 : 1, ui.page + (dir === "right" ? 1 : -1)));
        if (page !== ui.page) { ui.page = page; ui.ribbon = 0; se("select"); }
      }
    }
    else if (ui.kind === "party") {
      // Emerald's party grid: the big slot on the left, five on the right, CANCEL below.
      const c = ui.cursor;
      let next = c;
      if (dir === "left" && c >= 1 && c <= 5) next = 0;
      else if (dir === "right" && c === 0) next = 1;
      else if (v) next = (c + v + 7) % 7;
      if (next !== c) { ui.cursor = next; if (ui.switching === null) ui.note = null; se("select"); }
    } else if (ui.kind === "bag") {
      if (ui.action !== null) { if (v) { ui.action = ui.action ? 0 : 1; se("select"); } return; }
      const rows = POCKETS[ui.pocket].items.length + 1;
      if (v) {
        ui.cursor = Math.max(0, Math.min(rows - 1, ui.cursor + v));
        ui.scroll = Math.max(Math.min(ui.scroll, ui.cursor), ui.cursor - BAG_ROWS + 1);
        se("select");
      } else {
        ui.pocket = (ui.pocket + (dir === "left" ? -1 : 1) + POCKETS.length) % POCKETS.length;
        ui.cursor = 0; ui.scroll = 0; se("select");
      }
    }
  };

  const press = (key: Button) => {
    const ui = s.ui;
    if (s.fade) return;
    if (ui.kind === "battle") { pressBattle(ui.b, key, "SEOFON"); return; }
    if (ui.kind === "clock") { if (key === "a" || key === "b" || key === "start") { se("select"); fadeTo(() => { s.ui = { kind: "none" }; }); } return; }
    if (ui.kind === "binder") {
      if (key === "a" && !ui.zoom) { ui.zoom = true; ui.t = 0; se("select"); }
      else if (key === "b" || key === "a" || key === "start") { se("select"); if (ui.zoom && !ui.single) ui.zoom = false; else s.ui = { kind: "none" }; }
      return;
    }
    if (ui.kind === "title") {  // A / START skips the intro, then starts the game
      if (key !== "a" && key !== "start") return;
      if (ui.t < TITLE_READY) { ui.t = TITLE_READY; return; }
      se("select"); fadeTo(() => { s.ui = { kind: "none" }; }); return;
    }
    if (ui.kind === "none") {
      if (key === "a" && !s.moving) interact();
      if (key === "start") { s.queue = []; s.held = null; s.goal = null; s.ui = { kind: "start", cursor: 0 }; se("win_open"); }
      return;
    }
    if (ui.kind === "talk") {
      const last = ui.page === ui.pages.length - 1;
      if (!last) { if (key === "a" || key === "b") { ui.page++; se("select"); } return; }
      if (ui.act && (key === "a" || key === "b")) {
        const act = ui.act, choice = key === "b" ? 1 : ui.cursor;
        s.ui = { kind: "none" }; if (choice) se("select"); act(choice); return;
      }
      if (ui.section && key === "a" && ui.cursor === 0) { se("select"); s.ui = { kind: "none" }; handlers.current.onSection(ui.section); return; }
      if (key === "a" || key === "b") { se("select"); s.ui = { kind: "none" }; ui.then?.(); }
      return;
    }
    if (ui.kind === "cutscene") { if ((key === "a" || key === "b") && ui.t >= 16 && ui.closing === null) { ui.closing = 0; se("select"); } return; }
    if (ui.kind === "start") {
      const item = START_ITEMS[ui.cursor];
      if (key === "b" || key === "start" || (key === "a" && item === "EXIT")) { se("select"); s.ui = { kind: "none" }; }
      else if (key === "a") {
        se("select");
        s.ui = item === "POKéDEX" ? { kind: "dex", cursor: 0, entry: false, era: 0 }
          : item === "POKéMON" ? { kind: "party", cursor: 0, note: null, menu: null, switching: null }
          : item === "BAG" ? { kind: "bag", pocket: 0, cursor: 0, scroll: 0, action: null }
          : { kind: "card", badge: null };
      }
      return;
    }
    if (ui.kind === "party") {
      if (ui.menu !== null) {
        if (key === "b" || (key === "a" && ui.menu === 2)) { se("select"); ui.menu = null; ui.note = null; }
        else if (key === "a" && ui.menu === 0) { se("select"); s.ui = { kind: "summary", mon: ui.cursor, page: 0, ribbon: 0 }; }
        else if (key === "a") { se("select"); ui.menu = null; ui.switching = ui.cursor; ui.note = "Move to where?"; }
        return;
      }
      if (ui.switching !== null) {
        if (key === "b" || (key === "a" && ui.cursor === 6)) { se("select"); ui.switching = null; ui.note = null; return; }
        if (key === "a") {
          const a = ui.switching, b = ui.cursor;
          [s.order[a], s.order[b]] = [s.order[b], s.order[a]];
          ui.switching = null; ui.note = null; se("select"); save(s);
        }
        return;
      }
      if (key === "b" || (key === "a" && ui.cursor === 6)) { se("select"); s.ui = { kind: "start", cursor: START_INDEX("POKéMON") }; }
      else if (key === "a") { se("select"); ui.menu = 0; ui.note = "Do what with this POKéMON?"; }
      return;
    }
    if (ui.kind === "summary") {
      if (key === "b") { se("select"); s.ui = { kind: "party", cursor: ui.mon, note: null, menu: null, switching: null }; }
      else if (key === "a") moveCursor("right");
      return;
    }
    if (ui.kind === "card") {
      // A picks a badge to read; left/right moves between them; B steps back.
      if (key === "b") { se("select"); if (ui.badge !== null) ui.badge = null; else s.ui = { kind: "start", cursor: START_INDEX("SEOFON") }; }
      else if (key === "a") { se("select"); ui.badge = ui.badge === null ? 0 : (ui.badge + 1) % BADGES.length; }
      return;
    }
    if (ui.kind === "dex") {
      const list = dexList();
      if (key === "b") { se("select"); if (ui.entry) ui.entry = false; else s.ui = { kind: "start", cursor: START_INDEX("POKéDEX") }; }
      else if (key === "a" && list.length && !ui.entry) { se("select"); ui.entry = true; ui.era = 0; }
      return;
    }
    if (ui.kind === "bag") {
      const items = POCKETS[ui.pocket].items;
      if (ui.action !== null) {
        if (key === "b" || (key === "a" && ui.action === 1)) { se("select"); ui.action = null; return; }
        if (key === "a") {
          const item = items[ui.cursor]; se("select"); s.ui = { kind: "none" };
          if (item.href) handlers.current.onLink(item.href); else if (item.section) handlers.current.onSection(item.section);
        }
        return;
      }
      if (key === "b" || (key === "a" && ui.cursor === items.length)) { se("select"); s.ui = { kind: "start", cursor: START_INDEX("BAG") }; }
      else if (key === "a") { se("select"); ui.action = 0; }
    }
  };

  useImperativeHandle(ref, () => ({
    hold: dir => {
      if (s.ui.kind !== "none") { s.menuHold = dir ? { dir, t: 0 } : null; if (dir) moveCursor(dir); return; }
      // Gen 3: a tap in a new direction only turns on the spot; holding it walks after a short beat.
      if (dir && dir !== s.dir && !s.moving && !s.held) { s.dir = dir; s.pause = 8; }
      s.held = dir; if (dir) { s.queue = []; s.goal = null; }
    },
    press,
    run: on => { s.running = on; },
    walkTo: section => {
      if (s.ui.kind !== "none" || s.fade) return;
      s.goal = section;
      if (s.map === section) { s.queue = toHost(); return; }
      if (s.map !== "town") { const mat = room().exits?.[0]; if (mat) leave(mat); return; }
      const door = town.doors.find(d => d.section === section);
      if (door) s.queue = path(town as Room, [s.x, s.y], (x, y) => x === door.x && y === door.y, (x, y) => x === door.x && y === door.y);
    },
  }));

  // Taps on the top screen: walk there, or work the window under the finger.
  const tap = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width * VIEW_W, py = (e.clientY - rect.top) / rect.height * VIEW_H;
    const ui = s.ui, row = (top: number) => Math.floor((py - top) / 16);
    if (ui.kind === "none") {
      const cam = camera(s, room());
      const tx = Math.floor((cam.x + px) / T), ty = Math.floor((cam.y + py) / T);
      const r = room(), door = s.map === "town" && town.doors.find(d => d.x === tx && d.y === ty);
      const who = folkAt(tx, ty);
      if (who) {  // tap someone: walk up beside them and talk
        s.queue = path(r, [s.x, s.y], (x, y) => Math.abs(x - who.x) + Math.abs(y - who.y) === 1);
        s.goal = "talk"; s.target = who;
        return;
      }
      s.goal = null;
      const swim = s.surfing ? (x: number, y: number) => waterAt(x, y) === "w" : null;
      s.queue = path(r, [s.x, s.y], (x, y) => x === tx && y === ty,
        (x, y) => Boolean((door && x === tx && y === ty) || swim?.(x, y)));
      return;
    }
    if (ui.kind === "talk") {
      const last = ui.page === ui.pages.length - 1;
      if ((ui.section && px >= 136 || ui.act && px >= 192) && last && py >= 72 && py < 104) ui.cursor = Math.max(0, Math.min(1, row(72)));
      press("a"); return;
    }
    if (ui.kind === "start") {
      if (px >= 168 && py >= 8 && py < 8 + START_ITEMS.length * 16) { ui.cursor = row(8); press("a"); } else press("b");
      return;
    }
    if (ui.kind === "title") { press("a"); return; }
    if (ui.kind === "clock" || ui.kind === "cutscene") { press("b"); return; }
    if (ui.kind === "binder") {
      if (ui.zoom) { press("b"); return; }
      const c = Math.floor((px - 64) / 39), r = Math.floor((py - 18) / 46);
      if (c >= 0 && c < 3 && r >= 0 && r < 3) { ui.cursor = r * 3 + c; press("a"); } else press("b");
      return;
    }
    if (ui.kind === "battle") { tapBattle(ui.b, px, py, "SEOFON"); return; }
    if (ui.kind === "card") {
      const hit = CARD.layout.badges.findIndex(([bx, by]) => px >= bx - 2 && px < bx + 18 && py >= by - 2 && py < by + 18);
      if (hit >= 0) { ui.badge = hit; se("select"); } else press("b");
      return;
    }
    if (ui.kind === "dex") {
      if (ui.entry) { if (px < 96) moveCursor(ui.era ? "left" : "right"); else press("b"); return; }
      if (px >= 130) { const r = Math.floor((py + 7) / 16) - DEX.layout.list.selectedRow; if (r === 0) press("a"); else moveCursor(r < 0 ? "up" : "down"); }
      else press("b");
      return;
    }
    if (ui.kind === "summary") {
      if (px < 80) press("b");
      else if (ui.page === 2 && py >= 25 && py < 45 && px >= 90) ui.ribbon = Math.max(0, Math.min((team()[ui.mon].ribbons?.length ?? 1) - 1, Math.floor((px - 90) / 20)));
      else moveCursor(py < 16 && px < 160 ? "left" : "right");
      return;
    }
    if (ui.kind === "party" && ui.menu !== null) {
      if (px >= 184 && py >= 96 && py < 144) { ui.menu = row(96); press("a"); } else press("b");
      return;
    }
    if (ui.kind === "party") {
      const slot = px < 92 && py >= 24 && py < 80 ? 0 : px >= 96 && py >= 8 && py < 128 ? 1 + Math.floor((py - 8) / 24) : px >= 184 && py >= 136 ? 6 : -1;
      if (slot < 0) return;
      if (slot === ui.cursor) press("a"); else { ui.cursor = slot; if (ui.switching === null) ui.note = null; se("select"); }
      return;
    }
    if (ui.kind === "bag") {
      if (ui.action !== null) { if (px >= 168 && py >= 112 && py < 144) { ui.action = row(112); press("a"); } else press("b"); return; }
      if (py < 24 && px < 112) { moveCursor(px < 64 ? "left" : "right"); return; }
      if (px >= 112 && py >= 16 && py < 16 + BAG_ROWS * 16) {
        const i = ui.scroll + row(16), rows = POCKETS[ui.pocket].items.length + 1;
        if (i >= rows) return;
        if (i === ui.cursor) press("a"); else { ui.cursor = i; se("select"); }
      }
    }
  };

  useEffect(() => {
    const ctx = canvas.current!.getContext("2d")!;
    ctx.imageSmoothingEnabled = false;
    const images = new Map<string, HTMLImageElement>();
    const img = (src: string) => { let i = images.get(src); if (!i) { i = Object.assign(new Image(), { src }); images.set(src, i); } return i; };
    Object.values(ROOMS).forEach(r => { img(r.ground); img(r.above); r.folk.forEach(f => img(f.src)); });
    const rosa = img(town.rosa.src);
    PARTY.forEach(m => img(`/rustboro/ui/follow-${m.species}.png`));
    const ready = (i: HTMLImageElement) => i.complete && i.naturalWidth > 0;
    let raf = 0, last = performance.now(), area = "";
    preloadBattle(); loadShiny();
    if (!s.popup) announce();  // the place's name when the game starts

    /** Wild POKéMON: any species from any region, roaming anywhere Seofon can walk. */
    const updateWild = () => {
      if (s.map !== "town") return;
      s.folk = s.folk.filter(f => !f.wild || f.moving || Math.abs(f.x - s.x) + Math.abs(f.y - s.y) <= WILD_FAR);
      if (s.folk.filter(f => f.wild).length >= WILD_MAX || Math.random() > WILD_RATE) return;
      const x = s.x + Math.round((Math.random() * 2 - 1) * WILD_NEAR), y = s.y + Math.round((Math.random() * 2 - 1) * WILD_NEAR);
      const d = Math.abs(x - s.x) + Math.abs(y - s.y);
      if (d < WILD_MIN || d > WILD_NEAR || !tileOpen(room(), x, y) || folkAt(x, y) || petAt(x, y) || nearRing(x, y)) return;
      const species = SPECIES[Math.floor(Math.random() * SPECIES.length)];
      s.folk.push({ id: species, src: `/rustboro/mons/${species}.png`, h: MONS[species][0], x, y, dir: DIRS[Math.floor(Math.random() * 4)],
        moving: null, t: 0, step: 0, home: [x, y], wait: 30 + Math.random() * 120, moves: true, looks: false, bw2: false, mon: true, roam: null, wild: true,
        sheet: null, fw: 32, frames: 1, approach: null, shiny: rollShiny(), sparkle: -1, fly: null, portrait: null, cutscene: null });
    };

    const updateFolk = (dt: number) => {
      updateWild();
      const r = room();
      for (const f of s.folk) {
        if (f.fly) {   // gliding in: lands facing down once its flight is over
          f.fly.t += dt;
          if (f.fly.t >= f.fly.delay + FLY) { f.fly = null; f.dir = "down"; f.wait = 60 + Math.random() * 120; }
          continue;
        }
        if (f.moving) {
          f.t += dt;
          if (f.t >= WALK) { f.x += DELTA[f.moving][0]; f.y += DELTA[f.moving][1]; f.moving = null; f.t = 0; f.step++; }
          continue;
        }
        if (s.ui.kind === "talk") continue;
        if (f.approach?.length) {  // coming ashore once Seofon is close, with its cry
          if (Math.abs(s.x - f.x) + Math.abs(s.y - f.y) > 8) continue;
          const dir = f.approach[0], nx = f.x + DELTA[dir][0], ny = f.y + DELTA[dir][1];
          f.dir = dir;
          if ((s.x === nx && s.y === ny) || (s.moving && s.x + DELTA[s.moving][0] === nx && s.y + DELTA[s.moving][1] === ny) || petAt(nx, ny)) continue;
          if (f.step === 0) cry(f.id);
          f.approach.shift(); f.moving = dir; f.t = 0;
          continue;
        }
        f.wait -= dt;
        if (f.wait > 0) continue;
        f.wait = 70 + Math.random() * 200;
        const dir = DIRS[Math.floor(Math.random() * 4)];
        if (f.moves) {
          f.dir = dir;
          const nx = f.x + DELTA[dir][0], ny = f.y + DELTA[dir][1];
          const near = f.wild ? true
            : f.roam ? nx >= f.roam[0] && ny >= f.roam[1] && nx <= f.roam[2] && ny <= f.roam[3]
            : Math.abs(nx - f.home[0]) <= 2 && Math.abs(ny - f.home[1]) <= 2;
          const rosaHere = (s.x === nx && s.y === ny) || (s.moving && s.x + DELTA[s.moving][0] === nx && s.y + DELTA[s.moving][1] === ny);
          if (near && tileOpen(r, nx, ny) && !exitAt(r, nx, ny) && !rosaHere && !folkAt(nx, ny) && !petAt(nx, ny) && !nearRing(nx, ny)) { f.moving = dir; f.t = 0; rustle(nx, ny); }
        } else if (f.looks) f.dir = dir;
      }
    };

    const drawWorld = () => {
      const r = room(), cam = camera(s, r);
      ctx.fillStyle = "#000"; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      const ground = img(r.groundByTime ? r.groundByTime[timeOfDay()] : r.ground), above = img(r.above);
      if (ready(ground)) ctx.drawImage(ground, -cam.x, -cam.y);
      if (r.rgb) {   // the Keychron's underglow: a rainbow flowing along its lights, a step every 4 frames
        const RAINBOW = ["#ff4a4a", "#ff9c4a", "#ffd84a", "#4aff8c", "#4ac4ff", "#6a6aff", "#c44aff", "#ff4ab4"];
        const shift = Math.floor(s.tick / 4);
        for (let i = 0; i < r.rgb.n; i++) {
          ctx.fillStyle = RAINBOW[(i + shift) % RAINBOW.length];
          ctx.fillRect(r.rgb.x + i * r.rgb.step - cam.x, r.rgb.y - cam.y, 1, 1);
          ctx.fillRect(r.rgb.x + i * r.rgb.step + 1 - cam.x, r.rgb.y - cam.y, 1, 1);
        }
      }
      const tiles = r.anim, anim = tiles && img(tiles.src);  // every map's own tileset animation
      const ripple = img("/rustboro/ripple.png");
      if (tiles && anim && ready(anim)) {
        const frame = Math.floor(s.tick / tiles.ticks) % tiles.frames;
        tiles.cells.forEach(([cx, cy], i) => {
          const x = cx * T - cam.x, y = cy * T - cam.y;
          if (x > -T && y > -T && x < VIEW_W && y < VIEW_H) ctx.drawImage(anim, frame * T, i * T, T, T, x, y, T, T);
        });
      }
      // Ripples on the water where the blob has been (sAnim_Ripple: frames 0,1,2,3,0,1,2,4 for 12,9,9,9,9,9,11,11).
      if (ready(ripple)) {
        const seq = [[0, 12], [1, 9], [2, 9], [3, 9], [0, 9], [1, 9], [2, 11], [4, 11]];
        const vertical = ripple.naturalHeight > ripple.naturalWidth;
        s.ripples = s.ripples.filter(rp => rp.t < 79);
        for (const rp of s.ripples) {
          let acc = 0, fr = 4;
          for (const [f, d] of seq) { if (rp.t < acc + d) { fr = f; break; } acc += d; }
          const sx = vertical ? 0 : fr * 16, sy = vertical ? fr * 16 : 0;
          ctx.drawImage(ripple, sx, sy, 16, 16, rp.x * T - cam.x, rp.y * T - cam.y + 2, 16, 16);
        }
      }
      // An opening or closing door, drawn over the map before anyone walks through it.
      let doorRect: number[] | null = null;
      if (s.door && s.map === "town") {
        const { anim, t, mode } = s.door, frame = seqFrame(mode === "close" ? anim.close : anim.open, t), sheet = img(anim.src);
        if (frame >= 0 && ready(sheet)) {
          doorRect = [anim.x * T - cam.x, (anim.y - 1) * T - cam.y];
          ctx.drawImage(sheet, frame * 16, 0, 16, 32, doorRect[0], doorRect[1], 16, 32);
        }
      }
      // Sprites, back to front by their feet.
      const sprites: { y: number; draw: () => void }[] = [];
      for (const f of s.folk) {
        const sheet = img(f.src);
        if (!ready(sheet)) continue;
        const off = f.moving ? (f.t / WALK) * T : 0;
        const x = Math.round(f.x * T + (f.moving ? DELTA[f.moving][0] * off : 0) - cam.x);
        const y = Math.round(f.y * T + (f.moving ? DELTA[f.moving][1] * off : 0) - cam.y);
        if (f.sheet) {
          const w = f.sheet === "single" ? sheet.naturalWidth : f.fw, h = f.sheet === "single" ? sheet.naturalHeight : f.h;
          // Red/Blue: down, up, left (right mirrored), drawn 4px up like the GB does. Diamond/Pearl: an idle loop,
          // or for a walking sheet (up, down, left, right x4) the first "down" frame.
          const fr = f.sheet === "gen1" ? { down: 0, up: 1, left: 2, right: 2 }[f.dir]
            : f.sheet === "dp" ? (f.frames >= 16 ? 4 : Math.floor(s.tick / 30) % f.frames) : 0;
          const flip = f.sheet === "gen1" && f.dir === "right";
          const dx = x + 8 - w / 2, dy = y + 16 - h - (f.sheet === "gen1" ? 4 : 0);
          sprites.push({ y, draw: () => {
            ctx.save();
            if (flip) { ctx.translate(dx + w, 0); ctx.scale(-1, 1); ctx.drawImage(sheet, fr * w, 0, w, h, 0, dy, w, h); }
            else ctx.drawImage(sheet, fr * w, 0, w, h, dx, dy, w, h);
            ctx.restore();
          } });
          continue;
        }
        if (f.mon) {  // a POKéMON: follower sheet, frames 0-1 down, 2-3 up, 4-5 left, right mirrored or 6-7
          const [size, asym] = MONS[f.id] ?? SHEETS[f.id] ?? [32, false];
          const sheet = (f.shiny && shinyOf("ow", f.id, f.src, img, ready)) || img(f.src);
          const base = { down: 0, up: 2, left: 4, right: asym ? 6 : 4 }[f.dir];
          const fr = base + monStep(s.tick, Boolean(f.moving));
          let mx = x + 8 - size / 2, my = y + 16 - size, flip = f.dir === "right" && !asym, shadow: [number, number] | null = null;
          if (f.fly) {   // still in the air: slides in from (ox, oy), coming down as it nears its tile, its shadow under it
            if (f.fly.t < f.fly.delay) continue;
            const k = Math.min(1, (f.fly.t - f.fly.delay) / FLY), e = 1 - (1 - k) * (1 - k), away = 1 - e;
            mx += Math.round(f.fly.ox * away); my += Math.round(f.fly.oy * away);
            shadow = [mx + size / 2, my + size - 2];
            my -= Math.round(24 * away);
            flip = f.fly.ox < 0 && !asym;   // facing the way it flies: left-facing frames, mirrored when it comes from the left
          }
          const fr2 = f.fly ? 4 + monStep(s.tick, true) : fr;
          sprites.push({ y: f.fly ? y + 64 : y, draw: () => {
            if (shadow) { ctx.fillStyle = "rgba(0,0,0,0.25)"; ctx.beginPath(); ctx.ellipse(shadow[0], shadow[1], 6, 2, 0, 0, Math.PI * 2); ctx.fill(); }
            ctx.save();
            if (flip) { ctx.translate(mx + size, 0); ctx.scale(-1, 1); ctx.drawImage(sheet, fr2 * size, 0, size, size, 0, my, size, size); }
            else ctx.drawImage(sheet, fr2 * size, 0, size, size, mx, my, size, size);
            ctx.restore();
          } });
          continue;
        }
        if (f.bw2) {  // a BW2 walker (Elesa): 32x32 frames, three per direction like Seofon's sheet
          const bwFrame = ROW[f.dir] * 3 + (f.moving && f.t < WALK / 2 ? 1 + (f.step % 2) : 0);
          sprites.push({ y, draw: () => ctx.drawImage(sheet, bwFrame * FRAME, 0, FRAME, FRAME, x - 8, y - 16, FRAME, FRAME) });
          continue;
        }
        const frame = f.moving && f.t >= WALK / 4 && f.t < (WALK * 3) / 4 ? FOLK_WALK[f.dir] + (f.step % 2) : FOLK_STAND[f.dir];
        sprites.push({ y, draw: () => {
          ctx.save();
          if (f.dir === "right") { ctx.translate(x + 16, 0); ctx.scale(-1, 1); ctx.drawImage(sheet, frame * 16, 0, 16, f.h, 0, y + 16 - f.h, 16, f.h); }
          else ctx.drawImage(sheet, frame * 16, 0, 16, f.h, x, y + 16 - f.h, 16, f.h);
          ctx.restore();
        } });
      }
      const speed = s.running || s.surfing ? RUN : WALK;
      const off = s.moving ? (s.t / speed) * T : 0;
      const px = Math.round(s.x * T + (s.moving ? DELTA[s.moving][0] * off : 0) - cam.x);
      const py = Math.round(s.y * T + (s.moving ? DELTA[s.moving][1] * off : 0) - cam.y);
      // Seofon, drawn with the BW2 heroine sheet: three frames per direction (stand, step, step), running frames after walking.
      const stepFrame = s.moving && s.t < speed / 2 ? 1 + (s.walked % 2) : 0;
      const sheetFrame = (s.running && s.moving ? town.rosa.run : 0) + ROW[s.dir] * town.rosa.steps + stepFrame;
      const blob = img("/rustboro/surf-blob.png");
      if (s.surfing && !s.landing && ready(blob)) {
        // Emerald's surf blob (south, north, west; east mirrored), bobbing a pixel; Seofon rides on top.
        const bob = Math.floor(s.tick / 16) % 2, bf = { down: 0, up: 1, left: 2, right: 2 }[s.dir];
        sprites.push({ y: py, draw: () => {
          ctx.save();
          if (s.dir === "right") { ctx.translate(px - 8 + 32, 0); ctx.scale(-1, 1); ctx.drawImage(blob, bf * 32, 0, 32, 32, 0, py - 12 + bob, 32, 32); }
          else ctx.drawImage(blob, bf * 32, 0, 32, 32, px - 8, py - 12 + bob, 32, 32);
          ctx.restore();
          if (ready(rosa)) ctx.drawImage(rosa, ROW[s.dir] * town.rosa.steps * FRAME, 0, FRAME, FRAME, px - 8, py - 22 + bob, FRAME, FRAME);
        } });
      } else if (ready(rosa)) {
        const jumpT = s.jumpSteps ? (2 - s.jumpSteps) * WALK + s.t : 0;   // frames into the 32-frame hop
        const lift = s.jumpSteps ? JUMP_Y[Math.min(15, Math.floor(jumpT / 2))] : 0;
        const shadow = img("/rustboro/shadow.png");
        if (s.jumpSteps && ready(shadow)) sprites.push({ y: py - 0.5, draw: () => ctx.drawImage(shadow, px, py + 10) });
        const seat = r.seat, seated = seat && !s.moving && s.x === seat.x && s.y === seat.y && s.dir === "up";
        sprites.push({ y: py, draw: () => ctx.drawImage(rosa, (s.jumpSteps ? ROW[s.dir] * town.rosa.steps : sheetFrame) * FRAME, 0, FRAME, FRAME, px - 8 + (seated ? seat.dx : 0), py - 16 + lift + (seated ? seat.dy : 0), FRAME, FRAME) });   // centred in the chair
      }
      if (r.seat) {   // the chair: drawn after Seofon when he sits in it, so only his head and shoulders show above the backrest
        const seat = r.seat, chair = img(seat.src), cy = seat.y * T - cam.y, seated = !s.moving && s.x === seat.x && s.y === seat.y && s.dir === "up";
        if (ready(chair)) sprites.push({ y: seated ? py + 0.5 : cy - 0.5, draw: () => ctx.drawImage(chair, seat.x * T - cam.x + seat.dx, cy + T - chair.height) });
      }
      // The follower: frames 0-1 down, 2-3 up, 4-5 left, right mirrored (or 6-7 on an asymmetric sheet);
      // walking cycles 0,1,1,0 every 6 frames like sAnim_Go*2F. Feet on the tile's bottom edge.
      const p = s.pet, lead = team()[0], meta = FOLLOW[lead.species], sheet = img(`/rustboro/ui/follow-${lead.species}.png`);
      if (p.shown && !s.surfing && meta && ready(sheet)) {
        const poff = p.moving ? (p.t / speed) * T : 0, size = meta.size;
        const fx = Math.round(p.x * T + (p.moving ? DELTA[p.moving][0] * poff : 0) - cam.x) + 8 - size / 2;
        const fy = Math.round(p.y * T + (p.moving ? DELTA[p.moving][1] * poff : 0) - cam.y) + 16 - size;
        const flip = p.dir === "right" && !meta.asym;
        const base = { down: 0, up: 2, left: 4, right: meta.asym ? 6 : 4 }[p.dir];
        const frame = base + monStep(s.tick, Boolean(p.moving));
        sprites.push({ y: fy + size - 16, draw: () => {
          ctx.save();
          if (flip) { ctx.translate(fx + size, 0); ctx.scale(-1, 1); ctx.drawImage(sheet, frame * size, 0, size, size, 0, fy, size, size); }
          else ctx.drawImage(sheet, frame * size, 0, size, size, fx, fy, size, size);
          ctx.restore();
        } });
      }
      const rings: Portal[] = r.ring ? [{ x: r.ring[0], y: r.ring[1], to: "town" }] : s.map === "town" ? s.portals : r.rings ?? [];
      for (const ring of rings) {
        const x = ring.x * T - cam.x, y = ring.y * T - cam.y;
        if (x < -32 || y < -32 || x > VIEW_W + 32 || y > VIEW_H + 32) continue;
        sprites.push({ y, draw: () => ctx.drawImage(ringFrame(s.tick), x + 8 - RING_W / 2, y + 16 - RING_H) });
      }
      // Grass rustling, drawn just in front of whoever stands in it; it stays (frame 0) while someone is there.
      const standing = (x: number, y: number) => (s.x === x && s.y === y) || (s.moving !== null && s.x + DELTA[s.moving][0] === x && s.y + DELTA[s.moving][1] === y)
        || (s.pet.shown && s.pet.x === x && s.pet.y === y) || s.folk.some(f => f.x === x && f.y === y);
      s.grassFx = s.grassFx.filter(g => g.t < GRASS_FX[g.kind].seq.reduce((a, [, d]) => a + d, 0) || standing(g.x, g.y));
      for (const g of s.grassFx) {
        const fx = GRASS_FX[g.kind], sheet = img(fx.src);
        if (!ready(sheet)) continue;
        let acc = 0, fr = 0;
        for (const [f, d] of fx.seq) { if (g.t < acc + d) { fr = f; break; } acc += d; fr = 0; }
        const gx = g.x * T - cam.x, gy = g.y * T - cam.y;
        sprites.push({ y: gy + 0.5, draw: () => ctx.drawImage(sheet, fr * 16, 0, 16, 16, gx, gy, 16, 16) });
      }
      // Pokédex: every POKéMON that comes on screen is seen (legendaries earn their room's era sprite).
      for (const f of s.folk) {
        if (!f.mon && !f.sheet && !(f.bw2 && r.legend === f.id)) continue;
        if (f.mon && !MONS[f.id]) continue;   // residents drawn on follower sheets (Ica, Yangyang) aren't POKéMON
        const sx = f.x * T - cam.x, sy = f.y * T - cam.y;
        if (sx < -T || sy < -T || sx > VIEW_W || sy > VIEW_H) continue;
        const era = r.legend === f.id ? eraOf(r) : "gen3", had = s.seen[f.id];
        if (!had?.includes(era)) { s.seen[f.id] = [...(had ?? []), era]; save(s); }
        // A shiny drawn with its follower sprite shows its colours: it sparkles with SE_SHINY the first time it's on
        // screen and counts as seen shiny.
        if (f.shiny && f.mon && f.sparkle < 0) { f.sparkle = 0; se("shiny"); seeShiny(f.id, "gen3"); }
      }
      sprites.sort((a, b) => a.y - b.y).forEach(sp => sp.draw());
      const stars = img("/rustboro/battle/ball-particles.png");
      for (const f of s.folk) {  // shiny sparkle: four stars spiralling out from the Pokémon for 40 frames
        if (f.sparkle < 0 || f.sparkle >= 40 || !ready(stars)) continue;
        const off = f.moving ? (f.t / WALK) * T : 0;
        const cx = f.x * T + (f.moving ? DELTA[f.moving][0] * off : 0) - cam.x + 8, cy = f.y * T + (f.moving ? DELTA[f.moving][1] * off : 0) - cam.y;
        for (let k = 0; k < 4; k++) {
          const a = k * Math.PI / 2 + f.sparkle * 0.15, rad = 4 + f.sparkle * 0.4;
          ctx.drawImage(stars, 3 * 8, 0, 8, 8, Math.round(cx + Math.cos(a) * rad - 4), Math.round(cy + Math.sin(a) * rad - 4), 8, 8);
        }
      }
      // pokeemerald's BG1: the top half of NORMAL and SPLIT metatiles, over every sprite (field_camera.c). While a
      // door is animating its frame replaces both layers of its two cells, so the above layer skips them.
      if (ready(above)) {
        if (doorRect) { ctx.save(); ctx.beginPath(); ctx.rect(0, 0, VIEW_W, VIEW_H); ctx.rect(doorRect[0], doorRect[1], 16, 32); ctx.clip("evenodd"); }
        ctx.drawImage(above, -cam.x, -cam.y);
        if (doorRect) ctx.restore();
      }
    };

    const drawParty = (ui: Extract<Ui, { kind: "party" }>) => {
      if (ready(art.party)) ctx.drawImage(art.party, 0, 0);
      const slotArt = (i: number, main: HTMLImageElement, wide: HTMLImageElement) => {
        if (i === 0 && ready(main)) ctx.drawImage(main, 8, 24);
        if (i >= 1 && i <= 5 && ready(wide)) ctx.drawImage(wide, 96, 8 + (i - 1) * 24);
      };
      if (ui.switching !== null) slotArt(ui.switching, art.mainSwitch, art.wideSwitch);
      if (ui.cursor === 0 && ready(art.mainSel)) ctx.drawImage(art.mainSel, 8, 24);
      if (ui.cursor >= 1 && ui.cursor <= 5 && ready(art.wideSel)) ctx.drawImage(art.wideSel, 96, 8 + (ui.cursor - 1) * 24);
      if (ui.cursor === 6 && ready(art.cancelSel)) ctx.drawImage(art.cancelSel, 184, 136);
      // Cancel: the small font beside the Poké Ball sprite CreatePokeballButtonSprite puts at (198,148), open while selected.
      if (ready(art.pokeball)) ctx.drawImage(art.pokeball, 0, ui.cursor === 6 ? 32 : 0, 32, 32, 198 - 16, 148 - 16, 32, 32);
      // Centred in the pill beside the ball (x 204-235, y 138-149; small glyphs use rows 4-11 of their cell).
      drawText(ctx, "CANCEL", 204 + Math.floor((32 - measure("CANCEL", "small")) / 2), 138 + 2 - 4, INK.partyFg, INK.partyShadow, "small");
      // sPartyMenuSpriteCoords (icon, pokeball) and sPartyBoxInfoRects, single-battle layout.
      const coords = [[16, 40, 16, 34], [104, 18, 102, 25], [104, 42, 102, 49], [104, 66, 102, 73], [104, 90, 102, 97], [104, 114, 102, 121]];
      team().forEach((mon, i) => {
        const [ix, iy, bx, by] = coords[i], left = i === 0;
        const ox = left ? 8 : 96, oy = left ? 24 : 8 + (i - 1) * 24;
        const sel = ui.cursor === i;
        if (ready(art.pokeball)) ctx.drawImage(art.pokeball, 0, sel ? 32 : 0, 32, 32, bx - 16, by - 16, 32, 32);
        const icon = art.icons[mon.species], frame = Math.floor(s.tick / (sel ? 8 : 16)) % 2;
        if (icon && ready(icon)) ctx.drawImage(icon, 0, frame * 32, 32, 32, ix - 16, iy - 16 - (sel && frame ? 4 : 0), 32, 32);
        const [nx, ny, lx, ly, gx, gy, , hy, mx, my, barX, barY] = left
          ? [24, 11, 32, 20, 64, 20, 38, 37, 53, 37, 24, 35] : [22, 3, 30, 12, 62, 12, 102, 12, 117, 12, 88, 10];
        drawText(ctx, mon.name, ox + nx, oy + ny - 3, INK.partyFg, INK.partyShadow, "small");
        drawText(ctx, `Lv${mon.level}`, ox + lx, oy + ly - 3, INK.partyFg, INK.partyShadow, "small");
        if (mon.gender) drawText(ctx, mon.gender, ox + gx, oy + gy - 3, mon.gender === "♂" ? INK.male : INK.female, INK.partyShadow, "small");
        const maxHp = stats(mon).values[0], hp = String(maxHp);
        drawText(ctx, hp, ox + mx - measure(hp, "small"), oy + hy - 3, INK.partyFg, INK.partyShadow, "small"); // ends where "/max" starts
        drawText(ctx, `/${maxHp}`, ox + mx, oy + my - 3, INK.partyFg, INK.partyShadow, "small");
        ctx.fillStyle = "rgb(115,255,172)"; ctx.fillRect(ox + barX, oy + barY, 48, 1);
        ctx.fillStyle = "rgb(90,213,131)"; ctx.fillRect(ox + barX, oy + barY + 1, 48, 2);
      });
      if (ui.menu !== null) drawMenu(ctx, 184, 96, 48, PARTY_ACTIONS, ui.menu);
      const note = ui.note ? wrap(ui.note, 160) : ["Choose a POKéMON."];
      const h = note.length * 16;
      drawWindow(ctx, 8, 152 - h, 168, h);
      note.forEach((l, i) => drawText(ctx, l, 8, 152 - h + i * 16 + 1));
    };

    /** Emerald's summary screen: POKéMON INFO and POKéMON SKILLS, laid out by sSummaryTemplate / sPage*Template,
     *  plus a RIBBONS list (Emerald keeps ribbons in the POKéNAV) for a POKéMON that has them. */
    const drawSummary = (ui: Extract<Ui, { kind: "summary" }>) => {
      const mon = team()[ui.mon], st = stats(mon), page = ui.page ? art.summarySkills : art.summaryInfo;
      const W = INK.partyFg, WS = INK.partyShadow, D = INK.dark, DS = INK.light;
      if (ready(page)) ctx.drawImage(page, 0, 0);
      drawText(ctx, ["POKéMON INFO", "POKéMON SKILLS", "RIBBONS"][ui.page], 2, 1, W, WS);
      drawText(ctx, "←→PAGE", 184, 1, W, WS);
      drawText(ctx, `No${String(mon.dex).padStart(3, "0")}`, 10, 17, W, WS);
      const front = art.fronts[mon.species];
      if (front && ready(front)) ctx.drawImage(front, 8, 31);
      drawText(ctx, `Lv${mon.level}`, 9, 97, W, WS);
      if (mon.gender) drawText(ctx, mon.gender, 64, 97, mon.gender === "♂" ? INK.male : INK.female, WS);
      drawText(ctx, mon.name, 9, 113, W, WS);
      drawText(ctx, `/${mon.name}`, 9, 129, W, WS);
      if (ui.page === 0) {
        drawText(ctx, "OT/SEOFON", 90, 31, D, DS);
        drawText(ctx, "IDNo27054", 178, 31, D, DS);
        drawText(ctx, "TYPE/", 90, 47, D, DS);
        mon.types.forEach((t, i) => { const icon = art.types[t]; if (icon && ready(icon)) ctx.drawImage(icon, 124 + i * 34, 47); });
        drawText(ctx, mon.ability[0], 90, 71, D, DS);
        drawText(ctx, mon.ability[1], 90, 87, D, DS);
        drawText(ctx, `${mon.nature} nature.`, 90, 111, D, DS);
        drawText(ctx, "Moved across time and", 90, 127, D, DS);
        drawText(ctx, "space to be with you.", 90, 143, D, DS);
      } else if (ui.page === 1) {
        const font = measure(mon.item) > 76 ? "small" : "normal";
        drawText(ctx, mon.item, 82, font === "small" ? 35 : 33, D, DS, font);
        drawText(ctx, mon.ribbons ? String(mon.ribbons.length) : "NONE", 162, 33, D, DS);
        STAT_NAMES.forEach((col, c) => col.forEach((name, r) => {
          drawText(ctx, name, c ? 178 : 82, 57 + r * 16, W, WS);
          const v = c ? String(st.values[3 + r]) : r === 0 ? `${st.values[0]}/${st.values[0]}` : String(st.values[r]);
          drawText(ctx, v, (c ? 238 : 174) - measure(v), 57 + r * 16, D, DS);
        }));
        drawText(ctx, "EXP. POINTS", 82, 113, W, WS);
        drawText(ctx, "NEXT LV.", 82, 129, W, WS);
        for (const [v, y] of [[String(st.exp), 113], [String(st.next), 129]] as const) drawText(ctx, v, 238 - measure(v), y, D, DS);
      } else {
        // Laid out like the POKéNAV's ribbon summary: the case of small icons, then the chosen ribbon big with its
        // name and description.
        const ribbons = mon.ribbons ?? [], at = (icon: string) => gen3.ribbons.indexOf(icon) * 32;
        drawWindow(ctx, 88, 24, 144, 128);
        ribbons.forEach(([, , icon], i) => {
          const x = 92 + i * 20, y = 27;
          if (i === ui.ribbon) { ctx.fillStyle = "rgb(255,213,82)"; ctx.fillRect(x - 2, y - 2, 20, 20); ctx.fillStyle = "#fff"; ctx.fillRect(x - 1, y - 1, 18, 18); }
          if (ready(art.ribbons)) ctx.drawImage(art.ribbons, at(icon), 0, 32, 32, x, y, 16, 16);
        });
        const [name, text, icon] = ribbons[ui.ribbon] ?? ["", "", ""];
        if (icon && ready(art.ribbons)) ctx.drawImage(art.ribbons, at(icon), 0, 32, 32, 92, 50, 32, 32);
        drawText(ctx, name, 128, 52, D, DS, "small");
        drawText(ctx, "RIBBON", 128, 64, D, DS, "small");
        wrap(text, 138, "small").forEach((l, i) => drawText(ctx, l, 90, 88 + i * 12, D, DS, "small"));
      }
    };

    /** Emerald's Trainer Card (trainer_card.c), front: Rosa's portrait, Seofon's name, ID, money, POKéDEX count
     *  (species seen), play time with the blinking colon, the badges and stars. Badges are the owner's milestones. */
    const drawCard = (ui: Extract<Ui, { kind: "card" }>) => {
      const L = CARD.layout, D = INK.dark, DS = INK.light;
      const bg = img(CARD.bg), portrait = img(CARD.portrait), badges = img(CARD.badges), star = img(CARD.star);
      if (ready(bg)) ctx.drawImage(bg, 0, 0);
      if (ready(portrait)) ctx.drawImage(portrait, L.portrait.pos[0], L.portrait.pos[1]);
      const id = "IDNo.27054";
      drawText(ctx, id, L.id.center[0] + Math.floor((L.id.center[1] - measure(id)) / 2), L.id.y, D, DS);
      drawText(ctx, "NAME: SEOFON", L.name.pos[0], L.name.pos[1], D, DS);
      drawText(ctx, "MONEY", L.money.pos[0], L.money.y, D, DS);
      const money = "¥2027"; drawText(ctx, money, L.money.right - measure(money), L.money.y, D, DS);
      drawText(ctx, "POKéDEX", L.pokedex.pos[0], L.pokedex.y, D, DS);
      const count = String(Object.keys(s.seen).length); drawText(ctx, count, L.pokedex.right - measure(count), L.pokedex.y, D, DS);
      drawText(ctx, "TIME", L.time.pos[0], L.time.y, D, DS);
      const mins = Math.floor(s.playFrames / 3600), hh = String(Math.min(999, Math.floor(mins / 60))), mm = String(mins % 60).padStart(2, "0");
      drawText(ctx, hh, L.time.hours + 18 - measure(hh), L.time.y, D, DS);
      if (Math.floor(s.tick / 60) % 2 === 0) drawText(ctx, ":", L.time.colon, L.time.y, D, DS);
      drawText(ctx, mm, L.time.minutes, L.time.y, D, DS);
      if (ready(star)) for (let i = 0; i < 4; i++) ctx.drawImage(star, L.stars.pos[0] + i * L.stars.step, L.stars.pos[1]);
      L.badges.forEach(([bx, by], i) => {
        if (ready(badges)) ctx.drawImage(badges, i * 16, 0, 16, 16, bx, by, 16, 16);
        if (ui.badge === i) { ctx.strokeStyle = "rgb(230,8,8)"; ctx.lineWidth = 1; ctx.strokeRect(bx - 1.5, by - 1.5, 19, 19); }
      });
      if (ui.badge !== null) drawDialog(ctx, wrap(BADGES[ui.badge], 208).slice(0, 2), false, s.tick);
    };

    /** Emerald's Pokédex (pokedex.c): the list of species seen in National Dex order with the selected one's sprite,
     *  SEEN / OWN counts, and an entry page (number, name, category, height, weight). An entry shows the sprite of
     *  every game it was met in (left/right to switch). */
    const drawDex = (ui: Extract<Ui, { kind: "dex" }>) => {
      const list = dexList(), D = INK.dark, DS = INK.light;
      const species = list[ui.cursor], info = species ? DEX.species[species] : null;
      if (!ui.entry) {
        const bg = img(DEX.list), digits = img(DEX.digits), LL = DEX.layout.list, caught = img("/rustboro/battle/caught-ball.png");
        if (ready(bg)) ctx.drawImage(bg, 0, 0);
        // Rows scroll inside the yellow panel only (its inside: x 134-235, y 14-145), as the game's window clips them.
        ctx.save(); ctx.beginPath(); ctx.rect(134, 14, 102, 132); ctx.clip();
        LL.rows.forEach((y, r) => {
          const i = ui.cursor + r - LL.selectedRow, k = list[i];
          if (i < 0 || i >= list.length || !k) return;
          drawText(ctx, `No${String(DEX.species[k].num).padStart(3, "0")}`, LL.number, y, D, DS, "narrow");
          drawText(ctx, monName(k), LL.name, y, D, DS, "narrow");
          if ((PARTY_SPECIES.has(k) || s.owned.includes(k)) && ready(caught)) ctx.drawImage(caught, 218, y + 4);  // caught: the ball at the row's end
        });
        ctx.restore();
        const path = species ? dexSprite(species, "gen3") : undefined, sprite = path ? img(path) : null;
        if (sprite && ready(sprite)) ctx.drawImage(sprite, 64, 48, 64, 64);
        const counts: [number[][], number][] = [[LL.seen.digits, list.length], [LL.own.digits, PARTY_SPECIES.size + s.owned.filter(k => !PARTY_SPECIES.has(k)).length]];
        if (ready(digits)) for (const [slots, n] of counts) {
          String(n).padStart(slots.length, " ").slice(-slots.length).split("").forEach((ch, j) => {
            if (ch !== " ") ctx.drawImage(digits, Number(ch) * 8, 0, 8, 16, slots[j][0], slots[j][1], 8, 16);
          });
        }
        return;
      }
      const bg = img(DEX.info), LI = DEX.layout.info;
      if (ready(bg)) ctx.drawImage(bg, 0, 0);
      if (!species || !info) return;
      const eras = dexVariants(species), [era, shiny] = eras[ui.era % eras.length];
      const set = dexSprite(species, era) ? era : "gen3", spritePath = dexSprite(species, set), base = spritePath ? img(spritePath) : null;
      const sprite = base && shiny && hasShiny(set) ? shinyOf(set, species, spritePath!, img, ready) : base;
      if (sprite && base && ready(base)) {  // fit the era's sprite (56px Gen 1 up to 96px BW2) into the 64x64 frame
        const k = Math.min(1, 64 / Math.max(base.naturalWidth, base.naturalHeight)), w = base.naturalWidth * k, h = base.naturalHeight * k;
        ctx.drawImage(sprite, Math.round(48 - w / 2), Math.round(56 - h / 2), Math.round(w), Math.round(h));
      }
      drawText(ctx, `No.${String(info.num).padStart(3, "0")}`, LI.number[0], LI.number[1], D, DS);
      drawText(ctx, monName(species), LI.name[0], LI.name[1], D, DS);
      drawText(ctx, `${info.category} POKéMON`, LI.category[0], LI.category[1], D, DS);
      drawText(ctx, "HT", LI.heightLabel[0], LI.heightLabel[1], D, DS); drawText(ctx, info.height, LI.height[0], LI.height[1], D, DS);
      drawText(ctx, "WT", LI.weightLabel[0], LI.weightLabel[1], D, DS); drawText(ctx, info.weight, LI.weight[0], LI.weight[1], D, DS);
      // The Pokédex's own entry text (Emerald's for No.1-386, the expansion's after), centred four lines; the game
      // prints Pokémon names in capitals, so later entries' names are capitalised to match.
      dexLines(species).forEach((l, i) => drawText(ctx, l, Math.floor((240 - measure(l)) / 2), LI.description.y + i * 16, D, DS));
      if (shiny) drawText(ctx, "SHINY", 18, 24, INK.red, INK.redShadow, "small");  // the shiny sprite, marked in the frame's corner
      if (eras.length > 1) { const tag = `← ${ERA_NAMES[era]} →`; drawText(ctx, tag, Math.max(2, 48 - Math.floor(measure(tag, "small") / 2)), 78, D, DS, "small"); }
    };

    /** A binder page from the gallery: the nine cards 3 x 3 with a cursor. A card (from the page, or a display case
     *  on the floor) pops up in a window that opens over whatever is behind it, with its name and printing below. */
    const drawBinder = (ui: Extract<Ui, { kind: "binder" }>) => {
      const book = BINDERS[ui.page];
      if (ui.single) drawWorld();
      else {
        ctx.fillStyle = "#1e2236"; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
        if (book) {
          const smooth = ctx.imageSmoothingEnabled; ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
          ctx.fillStyle = "#0f1220"; ctx.fillRect(60, 16, 120, 142);
          for (let i = 0; i < 9; i++) {      // each pocket: the card's scan, a plain card while it loads, or an empty sleeve
            const c = book.cards[i], im = c && img(c.src), x = 64 + (i % 3) * 39, y = 18 + Math.floor(i / 3) * 46;
            if (im && ready(im)) ctx.drawImage(im, x, y, 33, 44);
            else { ctx.fillStyle = c ? "#3a4060" : "#171b2c"; ctx.fillRect(x, y, 33, 44); }
          }
          ctx.imageSmoothingEnabled = smooth;
          const x = 64 + (ui.cursor % 3) * 39, y = 18 + Math.floor(ui.cursor / 3) * 46;
          ctx.strokeStyle = "#f8d858"; ctx.lineWidth = 2; ctx.strokeRect(x - 1, y - 1, 35, 46);
          drawText(ctx, book.title, Math.floor((VIEW_W - measure(book.title)) / 2), 0, INK.partyFg, INK.partyShadow);
        }
      }
      if (!ui.zoom) return;
      const card = ui.single ?? book?.cards[ui.cursor];
      if (!card) return;
      // The window grows open from the centre over 8 frames (like a Gen 3 pop-up), then the caption box appears.
      const k = Math.min(1, ui.t / 8), CW = 72, CH = 100, w = Math.max(2, Math.round(CW * k)), h = Math.max(2, Math.round(CH * k));
      const x = Math.round(120 - w / 2), y = Math.round(8 + (CH - h) / 2);
      drawWindow(ctx, x, y, w, h);
      const im = img(card.src);
      if (k === 1) {      // the scan once it has loaded (a museum card without one yet keeps the plain window); the caption either way
        const smooth = ctx.imageSmoothingEnabled; ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
        if (ready(im)) ctx.drawImage(im, x, y, CW, CH);
        ctx.imageSmoothingEnabled = smooth;
        const name = card.name.replace(/[A-Za-z']+/g, w => (w === "ex" ? w : w.toUpperCase()));   // names in capitals, as Gen 3 prints them; modern "ex" stays lower case
        drawDialog(ctx, [name, [card.set, card.code].filter(Boolean).join(" · ")], false, s.tick);
      }
      ui.t += 1;
    };
    /** Emerald's wall clock (wallclock.c), set to Singapore time: the face, the hour and minute hands turned to the
     *  time (minute hand 6 degrees a minute, hour hand 30 an hour plus half a degree a minute) and the AM or PM sign. */
    const drawClock = () => {
      ctx.fillStyle = CLOCK.backdrop; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      const face = img(CLOCK.face), hands = img(CLOCK.hands);
      if (ready(face)) ctx.drawImage(face, 0, 0);
      if (!ready(hands)) return;
      const [hh, mm] = clockTime(), [cx, cy] = CLOCK.centre;
      const sign = hh < 12 ? CLOCK.am : CLOCK.pm;
      ctx.drawImage(hands, sign[0], sign[1], sign[2], sign[3], cx - 8, cy + 30 - 8, 16, 16);   // Cos2(90) * 30: under the centre
      const hand = (rect: number[], angle: number) => {
        const [ox, oy] = CLOCK.coords[angle % 360];
        ctx.save(); ctx.translate(cx + ox, cy + oy); ctx.rotate(angle * Math.PI / 180);
        ctx.drawImage(hands, rect[0], rect[1], rect[2], rect[3], -rect[2] / 2, -rect[3] / 2, rect[2], rect[3]); ctx.restore();
      };
      hand(CLOCK.minute, mm * 6);
      hand(CLOCK.hour, (hh % 12) * 30 + Math.floor(mm / 2));
    };
    /** A cutscene picture (Yangyang, before the birds come): the screen washes pale, then a window opens from the
     *  centre over 12 frames with the picture; A or B (or 6 seconds) closes it over 10 frames and the scene goes on. */
    const drawCutscene = (ui: Extract<Ui, { kind: "cutscene" }>) => {
      drawWorld();
      const open = Math.min(1, ui.t / 12), k = ui.closing === null ? open : Math.max(0, 1 - ui.closing / 10);
      ctx.fillStyle = `rgba(232,240,255,${0.55 * k})`; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      const PW = 224, PH = 120, w = Math.max(2, Math.round(PW * k)), h = Math.max(2, Math.round(PH * k));
      const x = Math.round((VIEW_W - w) / 2), y = Math.round((VIEW_H - h) / 2);
      if (k > 0) drawWindow(ctx, x, y, w, h);
      const pic = img(ui.src);
      if (k === 1 && ready(pic)) ctx.drawImage(pic, x, y, PW, PH);
      ui.t += 1;
      if (ui.closing === null && ui.t > 360) ui.closing = 0;
      if (ui.closing !== null && (ui.closing += 1) > 10) ui.then();
    };
    const drawBag = (ui: Extract<Ui, { kind: "bag" }>) => {
      const pocket = POCKETS[ui.pocket];
      if (ready(art.bag)) ctx.drawImage(art.bag, 0, 0);
      if (ready(art.bagSprite)) ctx.drawImage(art.bagSprite, 0, pocket.frame * 64, 64, 64, 36, 34, 64, 64);
      drawText(ctx, pocket.name, 32 + (64 - measure(pocket.name)) / 2, 9, INK.bagFg, INK.bagTan);
      drawText(ctx, "←", 22, 9, INK.bagFg, INK.bagTan); drawText(ctx, "→", 100, 9, INK.bagFg, INK.bagTan);
      const rows = [...pocket.items.map(i => i.name), "CLOSE BAG"];
      rows.slice(ui.scroll, ui.scroll + BAG_ROWS).forEach((name, k) => {
        const i = ui.scroll + k, y = 16 + k * 16 + 1, item = pocket.items[i];
        if (i === ui.cursor) drawText(ctx, "▶", 112, y, INK.bagFg, INK.bagShadow);
        drawText(ctx, name, 120, y, INK.bagFg, INK.bagShadow);
        if (item?.count) drawText(ctx, `×${item.count}`, 216, y, INK.bagFg, INK.bagShadow);
      });
      const item = pocket.items[ui.cursor];
      if (item && ready(art.items)) ctx.drawImage(art.items, ITEM_INDEX[item.icon] * 24, 0, 24, 24, 8, 72, 24, 24);
      const desc = item ? (ui.action !== null ? [`${item.name} is`, "selected."] : wrap(item.text, 104).slice(0, 3)) : ["CLOSE BAG", "Return to the", "field."];
      if (item && ui.action === null && wrap(item.text, 104).length > 3) desc[2] = `${desc[2].replace(/\W*$/, "")}…`;
      desc.forEach((l, i) => drawText(ctx, l, 3, 105 + i * 16, INK.bagFg, INK.bagShadow));
      if (ui.action !== null) drawMenu(ctx, 168, 112, 56, [item?.href ? "OPEN" : "CHECK", "CANCEL"], ui.action);
    };

    const loop = (now: number) => {
      const dt = Math.min(3, (now - last) / (1000 / 60)); last = now;
      // The title song, then each area's own song (legendary rooms already play their battle theme); a capture
      // silences it for the fanfare.
      if (yt && isMuted()) stopYoasobi();   // the sound switched off: the YouTube song stops too
      const want = s.ui.kind === "title" ? "title" : (s.ui.kind === "battle" && s.ui.b.silence) || yt ? "" : s.map;
      if (area !== want) { area = want; playMusic(want === "title" ? "title" : want ? songFor(MUSIC_ALIAS[s.map] ?? s.map) : null); }
      s.tick += dt; s.playFrames += dt;
      const ui = s.ui;
      if (s.fade) {
        s.fade.t += dt;
        if (!s.fade.done && s.fade.t >= 12) { s.fade.done = true; s.fade.then(); }
        if (s.fade.t >= 24) s.fade = null;
      }
      // Holding up/down in the Pokédex or bag list scrolls on after a short beat, a row every few frames.
      const mh = s.menuHold;
      if (mh && ((ui.kind === "dex" && !ui.entry) || (ui.kind === "bag" && ui.action === null)) && (mh.dir === "up" || mh.dir === "down")) {
        const before = mh.t; mh.t += dt;
        // A held arrow stops at the ends of the list (a single press still wraps round).
        const rows = ui.kind === "dex" ? dexList().length : POCKETS[ui.pocket].items.length + 1;
        const atEnd = mh.dir === "up" ? ui.cursor === 0 : ui.cursor === rows - 1;
        if (!atEnd && mh.t >= HOLD_DELAY && Math.floor((mh.t - HOLD_DELAY) / HOLD_EVERY) > Math.floor((before - HOLD_DELAY) / HOLD_EVERY)) moveCursor(mh.dir);
      } else if (mh && ui.kind === "none") s.menuHold = null;
      if (ui.kind === "none" || ui.kind === "talk") {
        const speed = s.running || s.surfing ? RUN : WALK;
        let carry = 0;
        if (s.moving) {
          s.t += dt;
          if (s.t >= speed) {
            carry = s.t - speed;  // progress past the tile, handed to the next step so walking never pauses a frame
            s.x += DELTA[s.moving][0]; s.y += DELTA[s.moving][1]; s.moving = null; s.t = 0; s.walked++;
            if (s.landing) { s.surfing = false; s.landing = false; Object.assign(s.pet, { x: s.x, y: s.y, shown: false, moving: null }); save(s); }
            if (s.climbing && waterAt(s.x, s.y) !== "f" && !s.queue.length) s.climbing = false;
            if (s.door?.mode === "in") { const then = s.door.then; s.door = null; then?.(); }
            else if (s.door?.mode === "opened") { s.door.mode = "close"; s.door.t = 0; }
            if (s.jumpSteps > 1) { s.jumpSteps--; s.moving = s.dir; s.t = carry; carry = 0; }
            else if (s.jumpSteps === 1) { s.jumpSteps = 0; Object.assign(s.pet, { x: s.x, y: s.y, shown: false, moving: null }); rustle(s.x, s.y); }
          }
        }
        for (const rp of s.ripples) rp.t += dt;
        for (const g of s.grassFx) g.t += dt;
        // The follower steps in lockstep with Seofon: it runs on his step clock and lands on the frame he does, so his
        // next step never catches it mid-tile (a clock of its own drifted by the carried-over frames and made it snap).
        const pet = s.pet;
        if (pet.moving && !s.moving) { pet.x += DELTA[pet.moving][0]; pet.y += DELTA[pet.moving][1]; pet.moving = null; pet.t = 0; }
        if (pet.moving) pet.t = s.t;
        if (s.pause > 0) s.pause -= dt;
        const d = s.door;
        if (d) {
          d.t += dt;
          if (d.mode === "open" && d.t >= seqLength(d.anim.open)) { d.mode = "in"; s.moving = "up"; s.dir = "up"; s.t = 0; }
          if (d.mode === "close" && d.t >= seqLength(d.anim.close)) s.door = null;
        }
        if (!s.moving && !s.fade && ui.kind === "none" && s.pause <= 0 && !(s.door && s.door.mode !== "opened")) {
          const queued = !s.held && s.queue.length > 0;
          const next = s.held ?? s.queue.shift();
          if (next) step(next, queued);
          if (s.moving && s.t === 0) s.t = carry;                       // seamless from tile to tile
          if (s.pet.moving) s.pet.t = s.t;
          else if (s.goal === "talk") { s.goal = null; const host = room().host; const f = s.target ?? (host !== undefined ? s.folk[host] : null); s.target = null;
            if (f) { const dx = Math.sign(f.x - s.x), dy = Math.sign(f.y - s.y); s.dir = Math.abs(f.x - s.x) > Math.abs(f.y - s.y) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up"); interact(); } }
        }
        updateFolk(dt);
        for (const f of s.folk) if (f.sparkle >= 0 && f.sparkle < 40) f.sparkle += dt;
      }
      if (ui.kind === "title") { drawTitle(ctx, ui.t, img, ready); ui.t += dt; }
      else if (ui.kind === "battle") {
        const b = ui.b;
        if (showsField(b)) drawWorld();
        if (!s.fade) stepBattle(b, dt);
        drawBattle(ctx, b, img, ready, s.tick);
        if (b.result && !s.fade) {
          if (b.result === "caught") {  // owned: off the map, out of the rings, into the Pokédex
            const id = b.species;
            if (!s.owned.includes(id)) s.owned.push(id);
            s.folk = s.folk.filter(f => f.id !== id);
            s.portals = s.portals.filter(p => ROOMS[p.to]?.legend !== id);
            save(s);
          }
          b.result = null;
          fadeTo(() => { s.ui = { kind: "none" }; });
        }
      }
      else if (ui.kind === "party") drawParty(ui);
      else if (ui.kind === "summary") drawSummary(ui);
      else if (ui.kind === "card") drawCard(ui);
      else if (ui.kind === "dex") drawDex(ui);
      else if (ui.kind === "bag") drawBag(ui);
      else if (ui.kind === "binder") drawBinder(ui);
      else if (ui.kind === "clock") drawClock();
      else if (ui.kind === "cutscene") drawCutscene(ui);
      else {
        drawWorld();
        if (ui.kind === "talk") {
          const last = ui.page === ui.pages.length - 1;
          if (ui.portrait) { const pic = img(ui.portrait); if (ready(pic)) ctx.drawImage(pic, VIEW_W - pic.width + 2, 118 - pic.height); }
          drawDialog(ctx, ui.pages[ui.page], !last, s.tick);
          if (last && ui.section) drawMenu(ctx, 136, 72, 96, CHOICES, ui.cursor);
          else if (last && ui.act) drawMenu(ctx, 192, 72, 40, YES_NO, ui.cursor);
        }
        if (ui.kind === "start") drawMenu(ctx, 168, 8, 64, START_ITEMS, ui.cursor);
      }
      if (s.popup && (ui.kind === "none" || ui.kind === "talk")) {
        drawPopup(ctx, s.popup.theme, s.popup.name, s.popup.t);
        s.popup.t += dt; if (s.popup.t >= 160) s.popup = null;
      }
      if (s.fade) { ctx.fillStyle = `rgba(0,0,0,${Math.min(1, s.fade.t < 12 ? s.fade.t / 12 : (24 - s.fade.t) / 12)})`; ctx.fillRect(0, 0, VIEW_W, VIEW_H); }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => { cancelAnimationFrame(raf); settle(s); stopMusic(); stopYoasobi(); };
    // The loop reads everything through the state ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="rb-game">
      <canvas ref={canvas} width={VIEW_W} height={VIEW_H} className="rb-canvas" onPointerDown={tap}
        aria-label="Rustboro City. Walk Seofon into a building to look inside; press Start for the menu." />
    </div>
  );
});
export default RustboroGame;

/** A Hoopa-style ring, drawn pixel by pixel: a gold band (lit from the top left) around a purple swirl that turns. */
const RING_W = 24, RING_H = 30;
let ringCanvas: HTMLCanvasElement | null = null, ringTick = -1;
function ringFrame(tick: number) {
  const step = Math.floor(tick / 4);
  if (ringCanvas && ringTick === step) return ringCanvas;
  ringCanvas ??= Object.assign(document.createElement("canvas"), { width: RING_W, height: RING_H });
  ringTick = step;
  const ctx = ringCanvas.getContext("2d")!, img = ctx.createImageData(RING_W, RING_H), d = img.data;
  const cx = RING_W / 2 - 0.5, cy = RING_H / 2 - 1.5, rx = RING_W / 2 - 1, ry = RING_H / 2 - 2;
  const GOLD = [[255, 230, 120], [240, 190, 60], [200, 140, 30], [140, 90, 20]];
  const SWIRL = [[40, 10, 70], [90, 30, 140], [150, 70, 210], [210, 150, 255]];
  for (let y = 0; y < RING_H; y++) for (let x = 0; x < RING_W; x++) {
    const dx = (x - cx) / rx, dy = (y - cy) / ry, e = dx * dx + dy * dy, i = (y * RING_W + x) * 4;
    if (e > 1) continue;
    let c: number[];
    if (e > 0.62) c = GOLD[Math.min(3, Math.max(0, Math.round(1.5 + (dx + dy) * 1.2 + (e > 0.9 ? 1 : 0))))];
    else {
      const a = Math.atan2(dy, dx), band = Math.floor(((a / (Math.PI * 2)) * 4 + Math.sqrt(e) * 3 - step * 0.15) * 2) & 3;
      c = SWIRL[e < 0.05 ? 3 : band];
    }
    d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  return ringCanvas;
}

/** Camera on Seofon (the player tile plus the step in progress), clamped to the map; rooms smaller than the screen sit centred. */
function camera(s: { x: number; y: number; moving: Dir | null; t: number; running: boolean; surfing: boolean }, r: Room) {
  // Same pace as the step itself (surfing moves at running speed), or the camera lags and snaps each tile.
  const off = s.moving ? (s.t / (s.running || s.surfing ? RUN : WALK)) * T : 0;
  const axis = (pos: number, d: number, size: number, view: number) => {
    if (size * T <= view) return Math.round((size * T - view) / 2);
    const c = pos * T + d * off + T / 2 - view / 2;
    return Math.round(Math.max(0, Math.min(size * T - view, c)));
  };
  return { x: axis(s.x, s.moving ? DELTA[s.moving][0] : 0, r.width, VIEW_W), y: axis(s.y, s.moving ? DELTA[s.moving][1] : 0, r.height, VIEW_H) };
}
