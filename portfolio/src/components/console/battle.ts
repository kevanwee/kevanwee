import data from "@/data/battle.json";
import { cry, se } from "./gen3-audio";
import { drawText, measure, type Rgb } from "./gen3-text";
import { shinyOf, type ShinySet } from "./shiny";

/* A Gen 3 wild battle against a legendary, from pokeemerald's own battle art and timings
   (scripts/worlds/export-battle.py): the grey flash and wipe, the battle background sliding in with the legendary,
   its cry and healthbox, "Wild X appeared!", the lead sent out of its ball, then FIGHT / BAG / POKéMON / RUN.
   FIGHT uses the lead's moves (a legendary never faints: it holds on at 1 HP). BAG throws a Poké Ball along the
   game's own arc, bounce and shake paths, with the shakes decided by Gen 3's catch formula. RUN gets away safely. */

type Img = (src: string) => HTMLImageElement;
type Ready = (i: HTMLImageElement) => boolean;
type Pt = number[];
type Paths = {
  throw: { frames: Pt[]; events: { land: number; shrinkStart: number; closeStart: number; bounceStart: number; rest: number[]; wobbleWaitStart: number; shakes: { start: number; end: number }[] } };
  captureStars: { paths: Pt[][]; particleFrame: number };
  openParticles: Record<string, { start: number; path: Pt[] }[]>;
  sendOut: { bySpecies: Record<string, { monY: number; frames: Pt[] }> };
};
export type Lead = { species: string; name: string; level: number; maxHp: number };
export type Move = { name: string; type: string; pp: number; max: number };

/** Moves for the party (Gen 3 shows four with PP and type). Legendaries only watch, so every move here deals damage. */
const MOVES: Record<string, [string, string, number][]> = {
  diancie: [["DIAMOND STORM", "ROCK", 5], ["MOONBLAST", "FAIRY", 15], ["EARTH POWER", "GROUND", 10], ["DAZZLINGGLEAM", "FAIRY", 10]],
  yveltal: [["OBLIVION WING", "FLYING", 10], ["DARK PULSE", "DARK", 15], ["SUCKER PUNCH", "DARK", 5], ["HEAT WAVE", "FIRE", 10]],
  ceruledge: [["BITTER BLADE", "FIRE", 10], ["POLTERGEIST", "GHOST", 5], ["SHADOW SNEAK", "GHOST", 30], ["CLOSE COMBAT", "FIGHTING", 5]],
  greninja: [["WATER SHURIKEN", "WATER", 20], ["DARK PULSE", "DARK", 15], ["ICE BEAM", "ICE", 10], ["GUNK SHOT", "POISON", 5]],
  dragonite: [["EXTREMESPEED", "NORMAL", 5], ["OUTRAGE", "DRAGON", 10], ["EARTHQUAKE", "GROUND", 10], ["FIRE PUNCH", "FIRE", 15]],
  fuecoco: [["FLAMETHROWER", "FIRE", 15], ["CRUNCH", "DARK", 15], ["BODY SLAM", "NORMAL", 15], ["FIRE FANG", "FIRE", 15]],
};
const LEVEL = 70;
/** Catch rate used for every legendary. Their real rates (3, sometimes 45) make a Poké Ball near hopeless; at 255
 *  a full-HP legendary is caught about a third of the time and a weakened one almost always. */
const CATCH_RATE = 255;
const BALL = "poke";

const hex = (h: string): Rgb => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const T = data.textbox.text, HB = data.healthbox, MSG_FG = hex(T.msg.fg), MSG_SH = hex(T.msg.shadow);
const MENU_FG = hex(T.actionMenu.fg), MENU_SH = hex(T.actionMenu.shadow), HB_FG = hex(HB.text.fg), HB_SH = hex(HB.text.shadow);
const FRAMES_PER_CHAR = data.intro.textSpeed.framesPerChar.mid;
const ACTIONS = T.actionMenu.items as [string, number, number][];
const CURSOR = data.textbox.cursor.positions;
const MOVE_WIN = data.textbox.windows.moveNames;
const FLASH = data.transitions.introFlash;
const WIPE = 24;
/** Intro timeline (battle_intro.c): the window strip opens for 32 frames, then the slide runs 120 frames. */
const SLIDE_START = 33, SLIDE_END = SLIDE_START + 120, HEALTHBOX_FRAMES = 23, INTRO_END = SLIDE_END + HEALTHBOX_FRAMES;
/** A shiny legendary sparkles (Task_ShinyStars) as its healthbox slides in. */
const SHINY_DELAY = 8, SHINY_FRAMES = 40;
const BACK = data.backSprites.species as Record<string, { src: string; backPicYOffset: number }>;

let paths: Paths | null = null;
let pathsLoading = false;
function loadPaths() {
  if (paths || pathsLoading) return;
  pathsLoading = true;
  fetch(data.screen.paths).then(r => r.json()).then((p: Paths) => { paths = p; }).catch(() => { pathsLoading = false; });
}
/** Start fetching the battle's animation paths ahead of the first battle. */
export const preloadBattle = loadPaths;

/** The battle environment (battle_bg.c): Groudon, Kyogre and Rayquaza have their own; elsewhere it follows the place. */
export function envFor(species: string, place: string, grassy: boolean) {
  const special = (data.backgrounds.legendary as Record<string, string>)[species.toUpperCase()];
  if (special) return special;
  if (grassy) return "grass";
  if (/CAVE|CAVERN|CHAMBER|TOMB|RUINS|ROAD|NAVEL|SEAFOAM|CHASM|SLAB|FALLS|TEMPLE/.test(place)) return "cave";
  if (/MT\.|MOUNTAIN|PEAK/.test(place)) return "mountain";
  if (/PILLAR|TOWER|CASTLE|HALL|PLANT|MAUVILLE|CITY|SHRINE/.test(place)) return "building";
  return "plain";
}

type Step =
  | { kind: "msg"; text: string; wait: boolean; hold?: number }
  | { kind: "anim"; dur: number; tick: (t: number) => void; done?: () => void }
  | { kind: "do"; fn: () => void };

export type Battle = ReturnType<typeof startBattle>;

/** A new battle with `species` (its Pokédex sprite for the place's era at `front`), the lead POKéMON sent out. */
export function startBattle(o: { species: string; name: string; front: string; set: string; shiny: boolean; env: string; owned: boolean; lead: Lead }) {
  loadPaths();
  const maxHp = Math.floor(((2 * 100 + 31) * LEVEL) / 100) + LEVEL + 10;
  const b = {
    ...o, level: LEVEL, maxHp, hp: maxHp, shownHp: maxHp,
    moves: (MOVES[o.lead.species] ?? [["TACKLE", "NORMAL", 35]]).map(([name, type, pp]) => ({ name, type, pp, max: pp })) as Move[],
    t: 0, phase: "flash" as "flash" | "wipe" | "intro" | "run",
    steps: [] as Step[], cur: null as Step | null, stepT: 0,
    menu: null as null | { kind: "action" | "move"; cursor: number },
    text: "" as string, printed: 0,
    enemyBox: -115, playerBox: 115, enemyShown: true, enemyScale: 1, enemyCx: 176, enemyCy: 0, enemyTint: 0, enemyTintColor: "#424242", hitT: -1,
    leadShown: false, leadScale: 1, leadDy: 0,
    ball: null as null | { x: number; y: number; frame: number; angle: number }, particles: [] as { x: number; y: number; frame: number }[],
    flashWhite: 0, silence: false,
    result: null as null | "caught" | "ran",
  };
  return b;
}

const push = (b: Battle, ...steps: Step[]) => { b.steps.push(...steps); };
const msg = (text: string, wait = true, hold = 0): Step => ({ kind: "msg", text, wait, hold });

function begin(b: Battle) {
  push(b, msg(`Wild ${b.name} appeared!`), msg(`Go! ${b.lead.name}!`, false, 0), sendOut(b), { kind: "do", fn: () => { b.menu = { kind: "action", cursor: 0 }; } });
}

/** The lead leaves its ball (pokeball.c): the ball arcs out, opens, and the POKéMON grows from 0x28/0x100 to full size
 *  over 12 frames rising 16px; then the player's healthbox slides in. */
function sendOut(b: Battle): Step {
  const path = paths?.sendOut.bySpecies[b.lead.species]?.frames ?? [];
  const delay = 31, fly = path.length, open = 10, grow = 12;
  return {
    kind: "anim", dur: delay + fly + Math.max(open, grow) + HEALTHBOX_FRAMES,
    tick: t => {
      const f = t - delay;
      if (f < 0) return;
      if (f < fly) { const [x, y, frame, angle] = path[Math.floor(f)]; b.ball = { x, y, frame, angle }; return; }
      const g = f - fly;
      if (g < open) {
        const last = path[path.length - 1] ?? [72, 104, 0, 0];
        if (!b.leadShown) { b.leadShown = true; se("ball_open"); cry(b.lead.species); }
        b.ball = { x: last[0], y: last[1], frame: g < 5 ? 1 : 2, angle: 0 };
      } else b.ball = null;
      b.leadScale = Math.min(1, (0x28 + 0x12 * g) / 0x100); b.leadDy = Math.max(0, 16 - (288 / 256) * g);
      const h = g - Math.max(open, grow);
      if (h >= 0) b.playerBox = Math.max(0, 115 - 5 * h);
    },
    done: () => { b.ball = null; b.leadScale = 1; b.leadDy = 0; b.playerBox = 0; },
  };
}

/** One FIGHT turn: the move's message, the legendary blinking with the hit sound while its HP drains, then it watches. */
function fight(b: Battle, move: Move) {
  move.pp--;
  push(b, msg(`${b.lead.name} used\n${move.name}!`, false, 30),
    { kind: "anim", dur: 32, tick: t => { if (b.hitT < 0) { b.hitT = 0; se("effective"); b.hp = Math.max(1, b.hp - Math.round(b.maxHp * (0.18 + Math.random() * 0.14))); } b.hitT = t; }, done: () => { b.hitT = -1; } },
    { kind: "anim", dur: 1, tick: () => {} },
    msg(`Wild ${b.name} is watching\ncarefully!`, false, 40),
    { kind: "do", fn: () => { b.menu = { kind: "action", cursor: 0 }; } });
}

/** Gen 3's capture check (battle_script_commands.c Cmd_handleballthrow): 4 shake checks; how many pass. */
function shakes(b: Battle) {
  const a = Math.floor(((3 * b.maxHp - 2 * b.hp) * CATCH_RATE) / (3 * b.maxHp));
  if (a >= 255) return 4;
  const odds = Math.floor(1048560 / Math.sqrt(Math.sqrt(16711680 / a)));
  let n = 0;
  while (n < 4 && Math.floor(Math.random() * 65536) < odds) n++;
  return n;
}

const FAIL_TEXT = ["Oh, no!\nThe POKéMON broke free!", "Aww!\nIt appeared to be caught!", "Aargh!\nAlmost had it!", "Shoot!\nIt was so close, too!"];

/** BAG: Seofon throws a Poké Ball (battle_anim_throw.c). The ball follows the game's per-frame path: the arc, the
 *  opening flash as the legendary is drawn in, the bounces, then one shake per passed check. */
function throwBall(b: Battle, seofon: string) {
  const p = paths;
  if (!p) return;
  const n = shakes(b), caught = n === 4, ev = p.throw.events, frames = p.throw.frames;
  const restAt = n === 0 ? ev.shakes[0].start : caught ? frames.length : ev.shakes[n - 1].end;
  const breakAt = caught ? -1 : restAt + 30;
  const bounces = frames.map((f, i) => i > ev.bounceStart && f[1] === ev.rest[1] && frames[i - 1][1] < ev.rest[1] ? i : -1).filter(i => i >= 0).slice(0, 4);
  const startCx = b.enemyCx, startCy = b.enemyCy, colour = (data.balls.openFadeColor as Record<string, string>)[BALL];
  const open = p.openParticles[BALL] ?? p.openParticles.poke;
  const CLICK = frames.length + 40, FANFARE = frames.length + 95, CAUGHT_END = frames.length + 300;
  push(b, msg(`${seofon} used\nPOKé BALL!`, false, 20), {
    kind: "anim", dur: caught ? CAUGHT_END : breakAt + 24,
    tick: t => {
      const i = Math.floor(t);
      if (i === 0 && !b.ball) se("ball_throw");
      // The ball
      const f = i < restAt ? frames[Math.min(i, frames.length - 1)] : [ev.rest[0], ev.rest[1], 0, 0];
      if (breakAt < 0 || i < breakAt) b.ball = { x: f[0], y: f[1], frame: f[2], angle: f[3] };
      else b.ball = { x: ev.rest[0], y: ev.rest[1], frame: i - breakAt < 5 ? 1 : 2, angle: 0 };
      // Sounds on their frames
      const at = (k: number) => i === k && (b as { lastSe?: number }).lastSe !== k && ((b as { lastSe?: number }).lastSe = k, true);
      if (at(ev.land)) se("ball_open");
      if (at(ev.shrinkStart)) se("ball_trade");
      bounces.forEach((k, j) => { if (at(k)) se(`ball_bounce_${j + 1}` as never); });
      ev.shakes.slice(0, caught ? 3 : n).forEach(s => { if (at(s.start)) se("ball_wobble"); });
      if (caught && at(CLICK)) { se("ball_click"); b.silence = true; }
      if (caught && at(FANFARE)) se("caught");
      if (at(breakAt)) se("ball_open");
      // The legendary: drawn into the ball (tinted the ball's colour, shrinking toward it), back out if it breaks free
      const s = t - ev.shrinkStart;
      if (breakAt >= 0 && t >= breakAt) {
        const g = Math.min(1, (t - breakAt) / 12);
        b.enemyShown = true; b.enemyScale = 0.22 + 0.78 * g; b.enemyTint = 1 - g; b.enemyTintColor = colour;
        b.enemyCx = ev.rest[0] + (startCx - ev.rest[0]) * g; b.enemyCy = ev.rest[1] + (startCy - ev.rest[1]) * g;
      } else if (s >= 0) {
        const g = Math.min(1, s / 28);
        b.enemyShown = s < 28; b.enemyScale = 256 / (256 + 32 * Math.min(28, s)); b.enemyTint = Math.min(1, s / 17); b.enemyTintColor = colour;
        b.enemyCx = startCx + (frames[ev.land][0] - startCx) * g; b.enemyCy = startCy + (frames[ev.land][1] - startCy) * g;
      }
      // White flash of the background as the ball opens
      const fl = t - ev.land, bf = breakAt >= 0 ? t - breakAt : -1;
      b.flashWhite = fl >= 0 && fl < 16 ? (8 - Math.abs(fl - 8)) / 8 : bf >= 0 && bf < 16 ? (8 - Math.abs(bf - 8)) / 8 : 0;
      // Particles: on opening (and breaking free), then the capture stars
      b.particles = [];
      for (const base of [ev.land, breakAt]) {
        if (base < 0) continue;
        for (const q of open) {
          const age = i - base - q.start;
          if (age >= 0 && age < q.path.length) b.particles.push({ x: q.path[age][0], y: q.path[age][1] + (base === breakAt ? ev.rest[1] - frames[ev.land][1] : 0), frame: [0, 1, 2, 0, 2, 1][age % 6] });
        }
      }
      if (caught) for (const sp of p.captureStars.paths) {
        const age = i - CLICK;
        if (age >= 0 && age < sp.length && sp[age][2]) b.particles.push({ x: sp[age][0], y: sp[age][1], frame: p.captureStars.particleFrame });
      }
    },
    done: () => {
      b.particles = []; b.flashWhite = 0;
      if (!caught) { b.ball = null; b.enemyShown = true; b.enemyScale = 1; b.enemyTint = 0; b.enemyCx = startCx; b.enemyCy = startCy; }
    },
  });
  if (caught) {
    push(b, msg(`Gotcha!\n${b.name} was caught!`));
    if (!b.owned) push(b, msg(`${b.name}'s data was\nadded to the POKéDEX.`));
    push(b, { kind: "do", fn: () => { b.result = "caught"; } });
  } else push(b, msg(FAIL_TEXT[n], true), { kind: "do", fn: () => { b.menu = { kind: "action", cursor: 0 }; } });
}

/** Advance the battle by `dt` frames. */
export function stepBattle(b: Battle, dt: number) {
  b.t += dt;
  if (b.phase === "flash" && b.t >= FLASH.total) { b.phase = "wipe"; b.t = 0; }
  if (b.phase === "wipe" && b.t >= WIPE) { b.phase = "intro"; b.t = 0; }
  if (b.phase === "intro") {
    if (b.t >= SLIDE_END && !(b as { cried?: boolean }).cried) { (b as { cried?: boolean }).cried = true; cry(b.species); }
    if (b.shiny && b.t >= SLIDE_END + SHINY_DELAY && !(b as { sparkled?: boolean }).sparkled) { (b as { sparkled?: boolean }).sparkled = true; se("shiny"); }
    b.enemyBox = b.t < SLIDE_END ? -115 : Math.min(0, -115 + 5 * (b.t - SLIDE_END));
    if (b.t >= INTRO_END) { b.phase = "run"; b.enemyBox = 0; begin(b); }
  }
  // HP bar drains a pixel's worth a frame
  if (b.shownHp > b.hp) b.shownHp = Math.max(b.hp, b.shownHp - (b.maxHp / 48) * dt);
  if (b.phase !== "run" || b.menu || b.result) return;
  for (let guard = 0; guard < 8; guard++) {
    if (!b.cur) {
      const next = b.steps.shift();
      if (!next) return;
      b.cur = next; b.stepT = 0;
      if (next.kind === "msg") { b.text = next.text; b.printed = 0; }
      if (next.kind === "do") { b.cur = null; next.fn(); if (b.menu || b.result) return; continue; }
    }
    const c = b.cur;
    if (c.kind === "msg") {
      b.stepT += dt; b.printed = Math.min(c.text.length, b.stepT / FRAMES_PER_CHAR);
      if (!c.wait && b.printed >= c.text.length && b.stepT >= c.text.length * FRAMES_PER_CHAR + (c.hold ?? 0)) { b.cur = null; continue; }
      return;
    }
    if (c.kind === "anim") {
      b.stepT += dt; c.tick(Math.min(b.stepT, c.dur));
      if (b.stepT >= c.dur) { c.done?.(); b.cur = null; continue; }
      return;
    }
  }
}

/** A button. Returns nothing; the caller watches `result`. */
export function pressBattle(b: Battle, key: "a" | "b" | "start" | "select", seofon: string) {
  if (b.phase !== "run" || b.result) return;
  const c = b.cur;
  if (c?.kind === "msg") {
    if (key !== "a" && key !== "b") return;
    if (b.printed < c.text.length) { b.stepT = c.text.length * FRAMES_PER_CHAR; b.printed = c.text.length; return; }
    if (c.wait) { se("select"); b.cur = null; }
    return;
  }
  const m = b.menu;
  if (!m) return;
  if (m.kind === "action") {
    if (key !== "a") return;
    se("select");
    const pick = ACTIONS[m.cursor][0];
    if (pick === "FIGHT") { b.menu = { kind: "move", cursor: 0 }; return; }
    if (pick === "BAG" && !paths) return;  // the throw's paths are still loading
    b.menu = null;
    if (pick === "BAG") throwBall(b, seofon);
    else if (pick === "RUN") push(b, msg("Got away safely!"), { kind: "do", fn: () => { b.result = "ran"; } });
    else push(b, msg(`${b.lead.name} is ready\nto battle!`), { kind: "do", fn: () => { b.menu = { kind: "action", cursor: 3 }; } });
    return;
  }
  if (key === "b") { se("select"); b.menu = { kind: "action", cursor: 0 }; return; }
  if (key !== "a") return;
  const move = b.moves[m.cursor];
  if (!move) return;
  se("select");
  if (move.pp <= 0) { b.menu = null; push(b, msg("There's no PP left for\nthis move!"), { kind: "do", fn: () => { b.menu = { kind: "move", cursor: m.cursor }; } }); return; }
  b.menu = null; fight(b, move);
}

/** Arrow keys on the action / move grid (2x2). */
export function arrowBattle(b: Battle, dir: "up" | "down" | "left" | "right") {
  const m = b.menu;
  if (!m) return;
  const size = m.kind === "move" ? b.moves.length : 4;
  const col = m.cursor % 2, row = Math.floor(m.cursor / 2);
  const next = dir === "left" || dir === "right" ? row * 2 + (1 - col) : (1 - row) * 2 + col;
  if (next < size && next !== m.cursor) { m.cursor = next; se("select"); }
}

/** A tap on the canvas: picks a menu cell, otherwise acts as A. */
export function tapBattle(b: Battle, px: number, py: number, seofon: string) {
  const m = b.menu;
  if (m && py >= 120) {
    const cell = m.kind === "action" ? (px >= 128 ? (px >= 184 ? 1 : 0) + (py >= 136 ? 2 : 0) : -1) : (px < 160 ? (px >= 80 ? 1 : 0) + (py >= 136 ? 2 : 0) : -1);
    if (cell >= 0 && cell < (m.kind === "move" ? b.moves.length : 4)) { m.cursor = cell; pressBattle(b, "a", seofon); return; }
    if (m.kind === "move" && px >= 160) { pressBattle(b, "b", seofon); return; }
  }
  pressBattle(b, "a", seofon);
}

/** True while the field still shows under the battle (the flash and the wipe). */
export const showsField = (b: Battle) => b.phase === "flash" || b.phase === "wipe";

let scratch: HTMLCanvasElement | null = null;
/** An image drawn with its opaque pixels blended toward `colour` by `amount` (0-1), as a palette blend does. */
function tinted(img: CanvasImageSource, sx: number, sy: number, sw: number, sh: number, w: number, h: number, colour: string, amount: number) {
  scratch ??= document.createElement("canvas");
  scratch.width = Math.max(1, Math.ceil(w)); scratch.height = Math.max(1, Math.ceil(h));
  const c = scratch.getContext("2d")!;
  c.imageSmoothingEnabled = false;
  c.clearRect(0, 0, scratch.width, scratch.height);
  c.drawImage(img, sx, sy, sw, sh, 0, 0, w, h);
  if (amount > 0) { c.globalCompositeOperation = "source-atop"; c.globalAlpha = amount; c.fillStyle = colour; c.fillRect(0, 0, w, h); c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; }
  return scratch;
}
/** How far down a sprite's lowest opaque row is (so every legendary stands on the base), cached per image. */
const feet = new Map<string, number>();
function feetOf(img: HTMLImageElement) {
  let f = feet.get(img.src);
  if (f !== undefined) return f;
  const c = document.createElement("canvas"); c.width = img.naturalWidth; c.height = img.naturalHeight;
  const g = c.getContext("2d")!; g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data;
  f = c.height;
  scan: for (let y = c.height - 1; y >= 0; y--) for (let x = 0; x < c.width; x++) if (d[(y * c.width + x) * 4 + 3]) { f = y + 1; break scan; }
  feet.set(img.src, f);
  return f;
}

function hpBar(ctx: CanvasRenderingContext2D, img: Img, ready: Ready, x: number, y: number, hp: number, max: number) {
  const px = hp <= 0 ? 0 : Math.max(1, Math.floor((hp * 48) / max));
  const sheet = img(px > 24 ? HB.images.hpGreen : px > 9 ? HB.images.hpYellow : HB.images.hpRed);
  if (!ready(sheet)) return;
  for (let i = 0; i < 6; i++) ctx.drawImage(sheet, Math.max(0, Math.min(8, px - i * 8)) * 8, 0, 8, 8, x + i * 8, y, 8, 8);
}

/** Draw the battle (the caller draws the field underneath first while `showsField`). */
export function drawBattle(ctx: CanvasRenderingContext2D, b: Battle, img: Img, ready: Ready, tick: number) {
  if (b.phase === "flash") {  // TransitionIntro_FadeToGray: the field blends toward grey and back, three times
    const k = FLASH.blend[Math.floor(b.t) % FLASH.blend.length] / 16;
    ctx.fillStyle = FLASH.color; ctx.globalAlpha = k; ctx.fillRect(0, 0, 240, 160); ctx.globalAlpha = 1;
    return;
  }
  if (b.phase === "wipe") {  // black slices closing in from alternate sides
    ctx.fillStyle = "#000";
    const w = Math.min(240, (b.t / WIPE) * 240);
    for (let y = 0; y < 160; y += 10) ctx.fillRect((y / 10) % 2 ? 240 - w : 0, y, w, 10);
    return;
  }
  const env = (data.backgrounds.envs as Record<string, { bg: string; entry: string; introSlide: string }>)[b.env] ?? data.backgrounds.envs.plain;
  const intro = b.phase === "intro", t = b.t;
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, 240, 160);
  // Background: during the slide its top half comes in from the left and its bottom half from the right.
  const bg = img(env.bg);
  if (ready(bg)) {
    const off = intro ? Math.max(0, 240 - 2 * Math.max(0, t - SLIDE_START)) : 0;
    ctx.drawImage(bg, 0, 0, 240, 80, -off, 0, 240, 80);
    ctx.drawImage(bg, 0, 80, 240, 80, off, 80, 240, 80);
  }
  if (b.flashWhite > 0) { ctx.fillStyle = "#fff"; ctx.globalAlpha = b.flashWhite; ctx.fillRect(0, 0, 240, 112); ctx.globalAlpha = 1; }
  // Scenery strip (BG1) scrolling past during the intro.
  if (intro) {
    const entry = img(env.entry);
    if (ready(entry)) {
      const slide = env.introSlide, sp = data.intro.entryLayer.scrollXPerFrame as Record<string, number | Record<string, number>>;
      const speedRaw = sp[slide], speed = typeof speedRaw === "number" ? speedRaw : (speedRaw[b.env] ?? 8);
      const late = Math.max(0, t - SLIDE_START - 32);
      const dy = slide === "BattleIntroSlide1" ? Math.min(b.env === "long_grass" ? 80 : 56, late * (b.env === "long_grass" ? 2 : 1)) : 0;
      const alpha = slide === "BattleIntroSlide2" ? Math.max(0, 1 - Math.floor(late / 4) / 16) : slide === "BattleIntroSlide3" ? 0.5 : 1;
      const x = -((t * speed) % 256);
      ctx.globalAlpha = alpha;
      ctx.drawImage(entry, x, dy); ctx.drawImage(entry, x + 256, dy);
      ctx.globalAlpha = 1;
    }
  }
  // The legendary
  const front = img(b.front), art0 = b.shiny ? shinyOf(b.set as ShinySet, b.species, b.front, img, ready) : front;
  if (ready(front) && art0 && b.enemyShown && !(b.hitT >= 0 && Math.floor(b.hitT / 4) % 2 === 1)) {
    const k = Math.min(1, 64 / Math.max(front.naturalWidth, front.naturalHeight)), w = front.naturalWidth * k, h = front.naturalHeight * k;
    if (!b.enemyCy) { b.enemyCy = 72 - feetOf(front) * k + h / 2; }
    const slideX = intro ? -Math.max(0, 240 - 2 * Math.max(0, t - SLIDE_START)) : 0;
    const darken = intro ? (t < SLIDE_END ? 10 / 16 : Math.max(0, 10 / 16 - (t - SLIDE_END) / 16 / 2)) : 0;
    const sw = w * b.enemyScale, sh = h * b.enemyScale;
    const art = tinted(art0, 0, 0, front.naturalWidth, front.naturalHeight, Math.round(sw), Math.round(sh), darken ? "#424242" : b.enemyTintColor, darken || b.enemyTint);
    ctx.drawImage(art, Math.round(b.enemyCx + slideX - sw / 2), Math.round(b.enemyCy - sh / 2));
  }
  // Shiny sparkle: stars bursting out around the legendary
  const sparkleAge = b.phase === "intro" ? t - SLIDE_END - SHINY_DELAY : b.phase === "run" ? t + INTRO_END - SLIDE_END - SHINY_DELAY : -1;
  const sparks = img(data.balls.images.particles);
  if (b.shiny && sparkleAge >= 0 && sparkleAge < SHINY_FRAMES && ready(sparks)) {
    for (let k = 0; k < 5; k++) {
      const a = (k * 2 * Math.PI) / 5 + sparkleAge * 0.12, rad = 6 + sparkleAge * 0.7;
      ctx.drawImage(sparks, 3 * 8, 0, 8, 8, Math.round(b.enemyCx + Math.cos(a) * rad - 4), Math.round(b.enemyCy + Math.sin(a) * rad - 4), 8, 8);
    }
  }
  // The lead, from behind (bobbing while you choose)
  const back = BACK[b.lead.species], bob = b.menu ? (Math.floor(tick / 16) % 2) : 0;
  if (back && b.leadShown) {
    const sp = img(back.src);
    if (ready(sp)) {
      const s = 64 * b.leadScale, cx = 72, cy = 80 + back.backPicYOffset + b.leadDy + bob;
      ctx.drawImage(sp, 0, 0, 64, 64, Math.round(cx - s / 2), Math.round(cy + 32 - s), Math.round(s), Math.round(s));
    }
  }
  // Ball and particles
  if (b.ball) {
    const ball = img((data.balls.images as Record<string, string>)[BALL]);
    if (ready(ball)) {
      ctx.save(); ctx.translate(b.ball.x, b.ball.y); ctx.rotate((b.ball.angle * Math.PI * 2) / 256);
      ctx.drawImage(ball, b.ball.frame * 16, 0, 16, 16, -8, -8, 16, 16); ctx.restore();
    }
  }
  const parts = img(data.balls.images.particles);
  if (ready(parts)) for (const p of b.particles) ctx.drawImage(parts, p.frame * 8, 0, 8, 8, Math.round(p.x - 4), Math.round(p.y - 4), 8, 8);
  // Healthboxes
  const O = HB.opponent, P = HB.player, ob = img(HB.images.opponent), pb = img(HB.images.player);
  if (!intro || t >= SLIDE_END) {
    const dx = b.enemyBox;
    if (ready(ob)) ctx.drawImage(ob, O.topLeft[0] + dx, O.topLeft[1]);
    drawText(ctx, b.name, O.name[0] + dx, O.name[1], HB_FG, HB_SH, "small");
    drawText(ctx, `Lv${b.level}`, O.level[0] + dx, O.level[1], HB_FG, HB_SH, "small");
    hpBar(ctx, img, ready, O.hpBar[0] + dx, O.hpBar[1], b.shownHp, b.maxHp);
    const cb = img(HB.images.caughtBall);
    if (b.owned && ready(cb)) ctx.drawImage(cb, O.caughtBall[0] + dx, O.caughtBall[1]);
  }
  if (b.leadShown && b.playerBox < 115) {
    const dx = b.playerBox, dy = bob;
    if (ready(pb)) ctx.drawImage(pb, P.topLeft[0] + dx, P.topLeft[1] + dy);
    drawText(ctx, b.lead.name, P.name[0] + dx, P.name[1] + dy, HB_FG, HB_SH, "small");
    drawText(ctx, `Lv${b.lead.level}`, P.level[0] + dx - 5 * (String(b.lead.level).length - 3), P.level[1] + dy, HB_FG, HB_SH, "small");
    hpBar(ctx, img, ready, P.hpBar[0] + dx, P.hpBar[1] + dy, b.lead.maxHp, b.lead.maxHp);
    ctx.save(); ctx.beginPath(); ctx.rect(0, 96 + dy, 240, 8); ctx.clip();
    const cur = `${b.lead.maxHp}/`.padStart(4, " "), max = String(b.lead.maxHp);
    drawText(ctx, cur, P.hpCurrent[0] + dx + 24 - measure(cur, "small"), P.hpCurrent[1] + dy, HB_FG, HB_SH, "small");
    drawText(ctx, max, P.hpMax[0] + dx + 18 - measure(max, "small"), P.hpMax[1] + dy, HB_FG, HB_SH, "small");
    ctx.restore();
  }
  // Text box
  const m = b.menu, box = img(m?.kind === "action" ? data.textbox.screens.action : m?.kind === "move" ? data.textbox.screens.move : data.textbox.screens.msg);
  if (ready(box)) ctx.drawImage(box, 0, 0);
  const cursor = img(data.textbox.cursor.src);
  if (m?.kind === "action") {
    T.actionPrompt.text.replace("{NAME}", b.lead.name).split("\\n").forEach((l, i) => drawText(ctx, l, T.actionPrompt.x, T.actionPrompt.y + i * 16, MSG_FG, MSG_SH));
    ACTIONS.forEach(([label, x, y]) => drawText(ctx, label, x, y, MENU_FG, MENU_SH));
    if (ready(cursor)) ctx.drawImage(cursor, CURSOR[m.cursor][0], CURSOR[m.cursor][1]);
  } else if (m?.kind === "move") {
    b.moves.forEach((mv, i) => drawText(ctx, mv.name, MOVE_WIN[i][0], MOVE_WIN[i][1] + 1, MENU_FG, MENU_SH, measure(mv.name) > 64 ? "narrow" : "normal"));
    const mv = b.moves[m.cursor], W = data.textbox.windows;
    if (ready(cursor)) ctx.drawImage(cursor, MOVE_WIN[m.cursor][0] - 8, MOVE_WIN[m.cursor][1]);
    if (mv) {
      drawText(ctx, "PP", W.pp[0], W.pp[1] + 1, MENU_FG, MENU_SH);
      const pp = `${mv.pp}/${mv.max}`; drawText(ctx, pp, W.ppRemaining[0] + W.ppRemaining[2] - measure(pp), W.ppRemaining[1] + 1, MENU_FG, MENU_SH);
      drawText(ctx, `TYPE/${mv.type}`, W.moveType[0], W.moveType[1] + 1, MENU_FG, MENU_SH, measure(`TYPE/${mv.type}`) > W.moveType[2] ? "narrow" : "normal");
    }
  } else if (b.cur?.kind === "msg" || (b.text && !b.cur && b.phase === "run" && b.result)) {
    const shown = b.text.slice(0, Math.floor(b.printed));
    shown.split("\n").forEach((l, i) => drawText(ctx, l, T.msg.x, T.msg.y + i * 16, MSG_FG, MSG_SH));
  }
  // The intro window: only a strip in the middle shows, opening up, then the whole screen.
  if (intro && t < SLIDE_START + 12) {
    const half = t < SLIDE_START ? 1 + Math.min(32, t) : 33 + 4 * (t - SLIDE_START);
    const top = Math.max(0, 80 - half), bottom = Math.min(160, 81 + half);
    ctx.fillStyle = "#000"; ctx.fillRect(0, 0, 240, top); ctx.fillRect(0, bottom, 240, 160 - bottom);
  }
}
