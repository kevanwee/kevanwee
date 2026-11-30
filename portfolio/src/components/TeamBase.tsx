"use client";

import { useEffect, useRef, useState } from "react";
import teamBases from "@/data/team-bases.json";
import cardResidents from "@/data/card-residents.json";
import MailForm, { LETTER_SENT_EVENT } from "@/components/MailForm";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";

type Anim = { src: string; w: number; h: number; rows: number; durations: number[]; bounds: number[][] };
type Layer = { src: string; x: number; y: number; w: number; h: number; frames: number; durations: number[] };
type Species = keyof typeof teamBases.bases;
type Walk = { cell: number; cols: number; rows: number; x0: number; y0: number; owner: number[]; grid: string[] };
type Base = { background: string; layers: Layer[]; mailbox: number[]; walk: Walk };
type View = [number, number, number, number];
type Point = { x: number; y: number; pause?: number; face?: number };

const VIEWS = teamBases.views as Record<"wide" | "narrow", View>;
const FLAG = teamBases.flag as Layer;
const SPECIES = Object.keys(teamBases.bases) as Species[];
const SPRITES = teamBases.sprites as Record<Species, Record<"Idle" | "Walk" | "Sleep", Anim>>;
const FLYERS = teamBases.flyers as Record<string, Record<"Walk" | "Idle", Anim>>;
/** Passers-by come from the PMD cast pool used on the project cards (Idle/Walk/Sleep sheets). */
const PASSERS = Object.fromEntries(Object.entries(cardResidents.sprites).map(([k, v]) => [k, v.animations])) as Record<string, Record<"Walk" | "Idle", Anim>>;
/** PMD sheet rows: 0 faces down, then clockwise in eighths (2 right, 4 up, 6 left). */
const DOWN = 0, UP = 4;
const facing = (dx: number, dy: number) => (Math.round(Math.atan2(dx, dy) / (Math.PI / 4)) + 8) % 8;
const rand = (min: number, max: number) => min + Math.random() * (max - min);
const pickOne = <T,>(items: readonly T[]) => items[Math.floor(Math.random() * items.length)];

/* The street below every base (map pixels): a road crossing west-east with a branch south at the junction.
   Passers-by keep to the right: eastbound on the lower lane, westbound on the upper, north/south either side. */
const LANE = { east: 378, west: 362, north: 284, south: 266 };
const GATE: Point = { x: 276, y: 334, pause: 0, face: UP };

/* The owner stands beside the door (each base's walk.owner, on solid ground); the partner wanders anywhere the
   base's walk grid allows (scripts/export-team-bases.py: authored ground, no water, house, walls or hedges). */
function walkable(walk: Walk, x: number, y: number) {
  const c = Math.floor((x - walk.x0) / walk.cell), r = Math.floor((y - walk.y0) / walk.cell);
  return r >= 0 && r < walk.rows && c >= 0 && c < walk.cols && walk.grid[r][c] === "1";
}
/** A straight walk is allowed when every point along it, checked every 2px, is walkable. */
function clear(walk: Walk, x0: number, y0: number, x1: number, y1: number) {
  const steps = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 2));
  for (let i = 0; i <= steps; i++) if (!walkable(walk, x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)) return false;
  return true;
}
/** A random walkable point, preferring the front yard where the partner can be seen. */
function anywhere(walk: Walk, near?: { x: number; y: number }, reach = 70) {
  const w = walk.cols * walk.cell, h = walk.rows * walk.cell;
  for (let n = 0; n < 200; n++) {
    const x = near ? near.x + (Math.random() - .5) * 2 * reach : walk.x0 + Math.random() * w;
    const y = near ? near.y + (Math.random() - .5) * 2 * reach : walk.y0 + h * .55 + Math.random() * h * .4;
    if (walkable(walk, x, y) && (!near || clear(walk, near.x, near.y, x, y))) return { x, y };
  }
  return near ?? { x: 284, y: 290 };
}

/** A passer-by's route through the junction, entering and leaving just outside the view. */
function route([vx, vy, vw, vh]: View): Point[] {
  const W = vx - 24, E = vx + vw + 24, S = vy + vh + 30;
  const from = pickOne(["west", "east", "south"] as const);
  const to = pickOne((["west", "east", "south"] as const).filter(e => e !== from));
  const start: Record<typeof from, Point> = { west: { x: W, y: LANE.east }, east: { x: E, y: LANE.west }, south: { x: LANE.north, y: S } };
  const end: Record<typeof to, Point> = { west: { x: W, y: LANE.west }, east: { x: E, y: LANE.east }, south: { x: LANE.south, y: S } };
  const path: Point[] = [start[from]];
  // Turn at the junction onto the exit's lane.
  if (from === "south") path.push({ x: LANE.north, y: to === "west" ? LANE.west : LANE.east });
  else if (to === "south") path.push({ x: LANE.south, y: start[from].y });
  // Now and then someone stops at the gate to look in, then carries on.
  if (Math.random() < .22) {
    const at = path[path.length - 1];
    path.push({ x: GATE.x, y: at.y }, { ...GATE, pause: rand(80, 200) }, { x: GATE.x, y: at.y });
  }
  path.push(end[to]);
  return path;
}

/** Frame of an animation after `ticks` (60 per second), looping. */
function frameAt(durations: number[], ticks: number) {
  const total = durations.reduce((a, b) => a + b, 0);
  let t = ticks % total;
  for (let i = 0; i < durations.length; i++) { if (t < durations[i]) return i; t -= durations[i]; }
  return 0;
}

/** Draw a sheet frame with its feet on (x, y) map pixels, lifted `lift` px, in front of anything further up. */
function paint(el: HTMLElement | null, anim: Anim, ticks: number, row: number, x: number, y: number, [vx, vy]: View, lift = 0) {
  if (!el) return;
  const f = frameAt(anim.durations, ticks), r = Math.min(row, anim.rows - 1);
  el.style.width = `${anim.w}px`; el.style.height = `${anim.h}px`;
  el.style.backgroundImage = `url(${anim.src})`;
  el.style.backgroundPosition = `-${f * anim.w}px -${r * anim.h}px`;
  el.style.transform = `translate(${Math.round(x - vx - anim.w / 2)}px, ${Math.round(y - vy - anim.bounds[r][3] - lift)}px)`;
  el.style.zIndex = String(lift ? 900 : Math.round(y));
}

function sprite(stage: HTMLElement, className = "team-base-sprite") {
  const el = document.createElement("div");
  el.className = className; el.setAttribute("aria-hidden", "true");
  stage.appendChild(el);
  return el;
}

/**
 * A Red Rescue Team base (one of 16, at random each visit) with its Pokemon and a partner starter, the street
 * below busy with passers-by, and flyers calling at the mailbox: Pelipper collects the post (and always comes for
 * a letter just sent). The base's mailbox opens the mail form. Scenery and sprites are decoded and committed by
 * scripts/export-team-bases.py; nothing is fetched from third parties at runtime.
 */
export default function TeamBase() {
  const [pick, setPick] = useState<{ base: Species; partner: Species } | null>(null);
  const [mail, setMail] = useState(false);
  const [fit, setFit] = useState<{ view: View; scale: number }>({ view: VIEWS.wide, scale: 1 });
  const frame = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const layers = useRef<(HTMLDivElement | null)[]>([]);
  const owner = useRef<HTMLDivElement>(null);
  const partner = useRef<HTMLDivElement>(null);
  const mailbox = useRef<HTMLButtonElement>(null);
  const hint = useRef<HTMLSpanElement>(null);

  // Chosen on the client, so each visit draws a new base and partner.
  useEffect(() => {
    // ?base=<species> pins a base (handy for sharing one); otherwise it is drawn at random.
    const asked = new URLSearchParams(location.search).get("base") as Species | null;
    const base = asked && SPECIES.includes(asked) ? asked : pickOne(SPECIES);
    setPick({ base, partner: pickOne(SPECIES.filter(s => s !== base)) });
  }, []);

  // The wide view when the column has room, the narrow one on phones; scaled so map pixels stay crisp.
  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const measure = () => {
      const view = el.clientWidth < 520 ? VIEWS.narrow : VIEWS.wide;
      setFit({ view, scale: el.clientWidth / view[2] });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const host = stage.current;
    if (!pick || !host) return;
    const view = fit.view;
    const base = teamBases.bases[pick.base] as Base;
    const layersAll = [...base.layers, FLAG];
    const ownerAnims = SPRITES[pick.base], partnerAnims = SPRITES[pick.partner];
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const [mx, my, mw, mh] = base.mailbox;
    let raf = 0, last = performance.now(), ticks = 0, visible = true;

    // The partner wanders the yard (never into water, the house or the mailbox) with pauses; the owner
    // idles by the door and, now and then, naps.
    const start = anywhere(base.walk);
    const walker = { ...start, to: start, rest: 60, row: DOWN };
    let nap = 0, untilNap = 1500 + Math.random() * 1500;

    // Passers-by on the street.
    const crowd = cardResidents.pool.filter(s => s !== pick.base && s !== pick.partner);
    type Passer = { el: HTMLElement; anims: Record<"Walk" | "Idle", Anim>; x: number; y: number; path: Point[]; speed: number; row: number; wait: number };
    const passers: Passer[] = [];
    const most = view === VIEWS.wide ? 4 : 3;
    let nextPasser = 40;
    const addPasser = () => {
      const species = pickOne(crowd.filter(s => !passers.some(p => p.anims === PASSERS[s])));
      const path = route(view);
      passers.push({ el: sprite(host), anims: PASSERS[species], x: path[0].x, y: path[0].y, path: path.slice(1), speed: rand(.4, .7), row: DOWN, wait: 0 });
    };

    // Flyers calling at the mailbox: in from the top-right, hover at the box, out to the top-left.
    type Visit = { el: HTMLElement; shadow: HTMLElement; envelope: HTMLElement; anims: Record<"Walk" | "Idle", Anim>;
      collects: boolean; x: number; y: number; alt: number; phase: "in" | "hover" | "out"; wait: number; row: number };
    let visit: Visit | null = null;
    let nextVisit = rand(480, 900), pelipperNext = false;
    const box = { x: mx + mw / 2, y: my + mh + 3 };
    const flyIn = (collects: boolean) => {
      const species = collects ? "pelipper" : pickOne(Object.keys(FLYERS).filter(s => s !== "pelipper"));
      visit = { el: sprite(host), shadow: sprite(host, "team-base-shadow"), envelope: sprite(host, "team-base-envelope"),
        anims: FLYERS[species], collects, x: view[0] + view[2] + 40, y: view[1] + 30, alt: 46, phase: "in", wait: 0, row: DOWN };
      visit.envelope.textContent = "✉";
    };
    const onLetter = () => { pelipperNext = true; nextVisit = Math.min(nextVisit, 45); };
    window.addEventListener(LETTER_SENT_EVENT, onLetter);

    const draw = () => {
      layersAll.forEach((layer, i) => {
        const el = layers.current[i];
        if (el) el.style.backgroundPosition = `-${frameAt(layer.durations, ticks) * layer.w}px 0`;
      });
      paint(owner.current, nap > 0 ? ownerAnims.Sleep : ownerAnims.Idle, ticks, DOWN, base.walk.owner[0], base.walk.owner[1], view);
      paint(partner.current, walker.rest <= 0 ? partnerAnims.Walk : partnerAnims.Idle, ticks, walker.row, walker.x, walker.y, view);
      for (const p of passers) paint(p.el, p.wait > 0 ? p.anims.Idle : p.anims.Walk, ticks, p.row, p.x, p.y, view);
      if (visit) {
        const v: Visit = visit, bob = Math.sin(ticks / 9) * 1.5;
        paint(v.el, v.anims.Walk, ticks, v.row, v.x, v.y, view, v.alt + bob);
        const s = Math.max(.35, 1 - v.alt / 80);
        v.shadow.style.transform = `translate(${Math.round(v.x - view[0] - 9)}px, ${Math.round(v.y - view[1] - 3)}px) scale(${s})`;
        v.envelope.hidden = !(v.collects && v.phase === "out");
        v.envelope.style.transform = `translate(${Math.round(v.x - view[0] - 4)}px, ${Math.round(v.y - view[1] - v.alt - bob + 2)}px)`;
      }
    };

    const step = (now: number) => {
      const dt = Math.min(4, (now - last) / (1000 / 60)); last = now; ticks += dt;
      // Partner and owner.
      if (walker.rest > 0) {
        walker.rest -= dt;
        if (walker.rest <= 0) walker.to = anywhere(base.walk, walker);
      } else {
        const dx = walker.to.x - walker.x, dy = walker.to.y - walker.y, dist = Math.hypot(dx, dy);
        if (dist < .6) { walker.rest = 80 + Math.random() * 200; walker.row = Math.random() < .6 ? DOWN : walker.row; }
        else { const move = Math.min(dist, .6 * dt); walker.x += dx / dist * move; walker.y += dy / dist * move; walker.row = facing(dx, dy); }
      }
      if (nap > 0) nap -= dt; else if ((untilNap -= dt) <= 0) { nap = 360 + Math.random() * 300; untilNap = 1800 + Math.random() * 1800; }
      // Street.
      if ((nextPasser -= dt) <= 0) { if (passers.length < most) addPasser(); nextPasser = rand(150, 380); }
      for (let i = passers.length - 1; i >= 0; i--) {
        const p = passers[i];
        if (p.wait > 0) { p.wait -= dt; continue; }
        const to = p.path[0];
        if (!to) { p.el.remove(); passers.splice(i, 1); continue; }
        const dx = to.x - p.x, dy = to.y - p.y, dist = Math.hypot(dx, dy);
        if (dist < .6) {
          p.path.shift();
          if (to.pause) { p.wait = to.pause; p.row = to.face ?? p.row; }
        } else {
          const move = Math.min(dist, p.speed * dt);
          p.x += dx / dist * move; p.y += dy / dist * move; p.row = facing(dx, dy);
        }
      }
      // Mail flyers.
      if (!visit && (nextVisit -= dt) <= 0) { flyIn(pelipperNext || Math.random() < .4); pelipperNext = false; }
      if (visit) {
        const v: Visit = visit;
        const target = v.phase === "in" ? box : v.phase === "out" ? { x: view[0] - 50, y: view[1] + 10 } : null;
        if (v.phase === "hover") {
          v.row = DOWN; v.alt += (14 - v.alt) * .08 * dt;
          if ((v.wait -= dt) <= 0) {
            v.phase = "out";
            if (v.collects && hint.current) hint.current.style.visibility = "hidden";  // the post is collected
          }
        } else if (target) {
          const dx = target.x - v.x, dy = target.y - v.y, dist = Math.hypot(dx, dy);
          v.alt += ((v.phase === "in" ? 18 : 60) - v.alt) * .03 * dt;
          // Arrive before moving: stepping onto the target exactly would leave a zero-length direction next frame.
          if (dist >= 1) {
            const move = Math.min(dist, 1.3 * dt);
            v.x += dx / dist * move; v.y += dy / dist * move; v.row = facing(dx, dy);
          } else {
            if (v.phase === "in") { v.phase = "hover"; v.wait = v.collects ? rand(100, 140) : rand(60, 90); }
            else {
              v.el.remove(); v.shadow.remove(); v.envelope.remove(); visit = null;
              nextVisit = rand(1500, 3000);
              setTimeout(() => { if (hint.current) hint.current.style.visibility = ""; }, 4000);  // new post arrives
            }
          }
        }
      }
      draw();
      if (visible) raf = requestAnimationFrame(step);
    };

    draw();
    if (still) return () => window.removeEventListener(LETTER_SENT_EVENT, onLetter);
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible) { last = performance.now(); raf = requestAnimationFrame(step); }
    });
    if (frame.current) observer.observe(frame.current);
    return () => {
      cancelAnimationFrame(raf); observer.disconnect(); window.removeEventListener(LETTER_SENT_EVENT, onLetter);
      passers.forEach(p => p.el.remove());
      const v = visit as Visit | null;
      if (v) { v.el.remove(); v.shadow.remove(); v.envelope.remove(); }
    };
  }, [pick, fit.view]);

  const open = () => { unlockSfx(); playSfx("open"); setMail(true); };
  const base = pick && (teamBases.bases[pick.base] as Base);
  const [vx, vy, vw, vh] = fit.view;
  const [MX, MY, MW, MH] = base?.mailbox ?? [0, 0, 0, 0];
  const name = (s: Species) => s[0].toUpperCase() + s.slice(1);
  return (
    <figure className="team-base">
      <div ref={frame} className="team-base-frame" style={{ height: vh * fit.scale }}>
        {base && pick && (
          <div ref={stage} className="team-base-stage" style={{ width: vw, height: vh, transform: `scale(${fit.scale})`,
            backgroundImage: `url(${base.background})`, backgroundPosition: `-${vx}px -${vy}px` }}>
            {[...base.layers, FLAG].map((layer, i) => (
              <div key={layer.src} ref={el => { layers.current[i] = el; }} className="team-base-layer"
                style={{ left: layer.x - vx, top: layer.y - vy, width: layer.w, height: layer.h, backgroundImage: `url(${layer.src})` }} />
            ))}
            <div ref={owner} className="team-base-sprite" aria-hidden="true" />
            <div ref={partner} className="team-base-sprite" aria-hidden="true" />
            <button ref={mailbox} type="button" className="team-base-mailbox" onClick={open}
              style={{ left: MX - vx, top: MY - vy, width: MW, height: MH }}
              aria-label={`${name(pick.base)}'s mailbox: write to Kevan`}>
              <span ref={hint} className="team-base-hint" aria-hidden="true">✉</span>
            </button>
          </div>
        )}
      </div>
      <figcaption className="team-base-caption">
        {pick ? <>{name(pick.base)} and {name(pick.partner)} are minding the base. <strong>Check the mailbox</strong> to send me a letter.</> : " "}
      </figcaption>
      {mail && <MailForm onClose={() => { setMail(false); mailbox.current?.focus(); }} />}
    </figure>
  );
}
