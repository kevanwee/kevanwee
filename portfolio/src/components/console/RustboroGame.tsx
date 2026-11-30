"use client";

import { useEffect, useImperativeHandle, useRef, useState, forwardRef } from "react";
import town from "@/data/rustboro.json";
import { playSfx } from "@/lib/pmd-sfx";

/* Rustboro City on the 3DS's top screen (240x160, the GBA's own size): Rosa walks the real pokeemerald map
   (scripts/worlds/export-rustboro.py) on its tile grid, the camera follows her, and walking into a door opens
   that building's section. Input comes from the console (keyboard, its D-pad and A/B) and from taps. */
export type Dir = "up" | "down" | "left" | "right";
export type GameHandle = { hold: (dir: Dir | null) => void; press: (key: "a" | "b") => void; walkTo: (section: string) => void };
type Door = (typeof town.doors)[number];

const T = town.tile, VIEW_W = 240, VIEW_H = 160, FRAME = town.rosa.frame;
const STEP_FRAMES = 16;                                  // one tile in 16 frames: the Gen 3 walking pace
const DELTA: Record<Dir, [number, number]> = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const ROW: Record<Dir, number> = Object.fromEntries(town.rosa.order.map((d, i) => [d, i])) as Record<Dir, number>;
/** What each building holds (interiors with someone to talk to come next). */
const SECTION_LINE: Record<string, string> = {
  projects: "Kevan's projects are on display inside.", research: "Kevan's research papers are on the board.",
  experience: "Kevan's experience is on the wall.", contact: "Leave Kevan a message at the counter.",
  media: "Kevan's media appearances are on the shelves.", about: "Kevan lives here. Come say hi!",
};
const doorAt = (x: number, y: number) => town.doors.find(d => d.x === x && d.y === y);
const open = (x: number, y: number) => x >= 0 && y >= 0 && x < town.width && y < town.height && town.blocked[y][x] === "0";

/** Shortest walk (4-way) to a tile next to `goal` from below, avoiding blocked tiles; doors end the path. */
function path(from: [number, number], goal: [number, number]): Dir[] {
  const key = (x: number, y: number) => y * town.width + x;
  const prev = new Map<number, [number, Dir] | null>([[key(...from), null]]);
  const queue: [number, number][] = [from];
  while (queue.length) {
    const [x, y] = queue.shift()!;
    if (x === goal[0] && y === goal[1]) {
      const dirs: Dir[] = []; let k = key(x, y);
      for (let p = prev.get(k); p; p = prev.get(k)) { dirs.unshift(p[1]); k = p[0]; }
      return dirs;
    }
    for (const dir of ["up", "down", "left", "right"] as Dir[]) {
      const nx = x + DELTA[dir][0], ny = y + DELTA[dir][1];
      const isGoal = nx === goal[0] && ny === goal[1];
      if ((open(nx, ny) || isGoal) && !prev.has(key(nx, ny))) { prev.set(key(nx, ny), [key(x, y), dir]); queue.push([nx, ny]); }
    }
  }
  return [];
}

const RustboroGame = forwardRef<GameHandle, { onSection: (section: string) => void; onExit: () => void }>(function RustboroGame({ onSection, onExit }, ref) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const state = useRef({ x: town.start[0], y: town.start[1], dir: "down" as Dir, moving: null as Dir | null, t: 0, held: null as Dir | null, queue: [] as Dir[], walked: 0 });
  const [talk, setTalk] = useState<{ door: Door; choice: 0 | 1 } | null>(null);
  const talkRef = useRef(talk); talkRef.current = talk;

  const step = (dir: Dir) => {
    const s = state.current;
    s.dir = dir;
    const nx = s.x + DELTA[dir][0], ny = s.y + DELTA[dir][1];
    const door = doorAt(nx, ny);
    if (door) { s.queue = []; s.held = null; playSfx("confirm"); setTalk({ door, choice: 0 }); return; }
    if (open(nx, ny)) { s.moving = dir; s.t = 0; } else s.queue = [];
  };

  useImperativeHandle(ref, () => ({
    hold: dir => {
      const t = talkRef.current;
      if (t) {                                             // in a dialogue, up/down picks an option
        if (t.door.section && (dir === "up" || dir === "down")) { setTalk({ ...t, choice: t.choice ? 0 : 1 }); playSfx("move"); }
        return;
      }
      state.current.held = dir; if (dir) state.current.queue = [];
    },
    press: key => {
      const t = talkRef.current;
      if (!t) { if (key === "b") onExit(); return; }
      if (key === "a" && t.door.section && t.choice === 0) { playSfx("confirm"); onSection(t.door.section); return; }
      playSfx("cancel"); setTalk(null);                    // Keep exploring / close a message
    },
    walkTo: section => {
      const door = town.doors.find(d => d.section === section);
      if (!door || talkRef.current) return;
      state.current.queue = path([state.current.x, state.current.y], [door.x, door.y]);
    },
  }), [onExit, onSection]);

  // Tap the top screen to walk there.
  const tap = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (talkRef.current) return;
    const rect = e.currentTarget.getBoundingClientRect(), s = state.current;
    const cam = camera(s);
    const tx = Math.floor((cam.x + (e.clientX - rect.left) / rect.width * VIEW_W) / T);
    const ty = Math.floor((cam.y + (e.clientY - rect.top) / rect.height * VIEW_H) / T);
    s.queue = path([s.x, s.y], [tx, ty]);
  };

  useEffect(() => {
    const ctx = canvas.current!.getContext("2d")!;
    ctx.imageSmoothingEnabled = false;
    const load = (src: string) => Object.assign(new Image(), { src });
    const ground = load("/rustboro/ground.png"), above = load("/rustboro/above.png"), rosa = load(town.rosa.src);
    let raf = 0, last = performance.now();
    const loop = (now: number) => {
      const dt = Math.min(3, (now - last) / (1000 / 60)); last = now;
      const s = state.current;
      if (s.moving) {
        s.t += dt;
        if (s.t >= STEP_FRAMES) { s.x += DELTA[s.moving][0]; s.y += DELTA[s.moving][1]; s.moving = null; s.t = 0; s.walked++; }
      }
      if (!s.moving && !talkRef.current) {
        const next = s.held ?? s.queue.shift();
        if (next) step(next);
      }
      const cam = camera(s);
      ctx.clearRect(0, 0, VIEW_W, VIEW_H);
      if (ground.complete) ctx.drawImage(ground, -cam.x, -cam.y);
      // Rosa: feet on the bottom of her tile; a walking frame mid-step, standing otherwise.
      const off = s.moving ? (s.t / STEP_FRAMES) * T : 0;
      const px = s.x * T + (s.moving ? DELTA[s.moving][0] * off : 0), py = s.y * T + (s.moving ? DELTA[s.moving][1] * off : 0);
      const frame = s.moving ? (s.walked % 2) * 2 + (s.t < STEP_FRAMES / 2 ? 1 : 0) : 0;
      if (rosa.complete) ctx.drawImage(rosa, (ROW[s.dir] * town.rosa.steps + frame) * FRAME, 0, FRAME, FRAME, Math.round(px - 8 - cam.x), Math.round(py - 16 - cam.y), FRAME, FRAME);
      if (above.complete) ctx.drawImage(above, -cam.x, -cam.y);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <div className="rb-game">
      <canvas ref={canvas} width={VIEW_W} height={VIEW_H} className="rb-canvas" onPointerDown={tap} aria-label="Rustboro City. Walk Rosa into a building to open that section." />
      {talk && (
        <div className="rb-talk" role="dialog" aria-live="polite">
          {talk.door.section ? <>
            <p><b>{talk.door.name}</b> · {SECTION_LINE[talk.door.section] ?? "Come on in!"}</p>
            <ul>{(["Read more", "Keep exploring"] as const).map((label, i) => (
              <li key={label}><button type="button" data-active={talk.choice === i || undefined}
                onPointerEnter={() => setTalk({ ...talk, choice: i as 0 | 1 })}
                onClick={() => (i === 0 ? onSection(talk.door.section!) : setTalk(null))}>{label}</button></li>
            ))}</ul>
          </> : <p>Nobody seems to be home…</p>}
        </div>
      )}
    </div>
  );
});
export default RustboroGame;

/** Camera centred on Rosa (her tile plus the step in progress), clamped to the map. */
function camera(s: { x: number; y: number; moving: Dir | null; t: number }) {
  const off = s.moving ? (s.t / STEP_FRAMES) * T : 0;
  const cx = s.x * T + (s.moving ? DELTA[s.moving][0] * off : 0) + T / 2 - VIEW_W / 2;
  const cy = s.y * T + (s.moving ? DELTA[s.moving][1] * off : 0) + T / 2 - VIEW_H / 2;
  return { x: Math.round(Math.max(0, Math.min(town.width * T - VIEW_W, cx))), y: Math.round(Math.max(0, Math.min(town.height * T - VIEW_H, cy))) };
}
