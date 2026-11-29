"use client";

import { useEffect, useRef, useState } from "react";
import teamBases from "@/data/team-bases.json";
import MailForm from "@/components/MailForm";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";

type Anim = { src: string; w: number; h: number; rows: number; durations: number[]; bounds: number[][] };
type Layer = { src: string; x: number; y: number; w: number; h: number; frames: number; durations: number[] };
type Species = keyof typeof teamBases.bases;

const [CX, CY, CW, CH] = teamBases.crop;
const [MX, MY, MW, MH] = teamBases.mailbox;
const SPECIES = Object.keys(teamBases.bases) as Species[];
const SPRITES = teamBases.sprites as Record<Species, Record<"Idle" | "Walk" | "Sleep", Anim>>;
/** Where the residents stand, in map pixels: the owner beside the door, the partner on the path below. */
const OWNER = { x: 306, y: 236 };
const PATH = { x: 284, top: 238, bottom: 300 };
/** PMD sheet rows: 0 faces down, 4 faces up. */
const DOWN = 0, UP = 4;

/** Frame of an animation after `ticks` (60 per second), looping. */
function frameAt(durations: number[], ticks: number) {
  const total = durations.reduce((a, b) => a + b, 0);
  let t = ticks % total;
  for (let i = 0; i < durations.length; i++) { if (t < durations[i]) return i; t -= durations[i]; }
  return 0;
}

function paint(el: HTMLElement | null, anim: Anim, ticks: number, row: number, x: number, y: number) {
  if (!el) return;
  const f = frameAt(anim.durations, ticks), r = Math.min(row, anim.rows - 1);
  el.style.width = `${anim.w}px`; el.style.height = `${anim.h}px`;
  el.style.backgroundImage = `url(${anim.src})`;
  el.style.backgroundPosition = `-${f * anim.w}px -${r * anim.h}px`;
  // Feet on (x, y): the lowest opaque row of this facing.
  el.style.transform = `translate(${Math.round(x - CX - anim.w / 2)}px, ${Math.round(y - CY - anim.bounds[r][3])}px)`;
}

/**
 * A Red Rescue Team base (one of 16, at random each visit) with its Pokemon and a partner starter.
 * The base's own mailbox opens the mail form. Scenery and sprites are decoded and committed by
 * scripts/export-team-bases.py; nothing is fetched from third parties at runtime.
 */
export default function TeamBase() {
  const [pick, setPick] = useState<{ base: Species; partner: Species } | null>(null);
  const [mail, setMail] = useState(false);
  const [scale, setScale] = useState(1);
  const frame = useRef<HTMLDivElement>(null);
  const layers = useRef<(HTMLDivElement | null)[]>([]);
  const owner = useRef<HTMLDivElement>(null);
  const partner = useRef<HTMLDivElement>(null);
  const mailbox = useRef<HTMLButtonElement>(null);

  // Chosen on the client, so each visit draws a new base and partner.
  useEffect(() => {
    // ?base=<species> pins a base (handy for sharing one); otherwise it is drawn at random.
    const asked = new URLSearchParams(location.search).get("base") as Species | null;
    const base = asked && SPECIES.includes(asked) ? asked : SPECIES[Math.floor(Math.random() * SPECIES.length)];
    const others = SPECIES.filter(s => s !== base);
    setPick({ base, partner: others[Math.floor(Math.random() * others.length)] });
  }, []);

  // Scale the yard to the column, keeping whole map pixels crisp (image-rendering: pixelated).
  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const fit = () => setScale(el.clientWidth / CW);
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!pick) return;
    const base = teamBases.bases[pick.base] as { layers: Layer[] };
    const ownerAnims = SPRITES[pick.base], partnerAnims = SPRITES[pick.partner];
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0, last = performance.now(), ticks = 0, visible = true;
    // The partner strolls the path and pauses at each end; the owner idles and, now and then, naps.
    const walker = { y: PATH.bottom, to: PATH.top, rest: 90 };
    let nap = 0, untilNap = 1500 + Math.random() * 1500;
    const draw = () => {
      base.layers.forEach((layer, i) => {
        const el = layers.current[i];
        if (el) el.style.backgroundPosition = `-${frameAt(layer.durations, ticks) * layer.w}px 0`;
      });
      paint(owner.current, nap > 0 ? ownerAnims.Sleep : ownerAnims.Idle, ticks, DOWN, OWNER.x, OWNER.y);
      const walking = walker.rest <= 0;
      paint(partner.current, walking ? partnerAnims.Walk : partnerAnims.Idle, ticks,
        walking ? (walker.to < walker.y ? UP : DOWN) : DOWN, PATH.x, walker.y);
    };
    const step = (now: number) => {
      const dt = Math.min(4, (now - last) / (1000 / 60)); last = now; ticks += dt;
      if (walker.rest > 0) walker.rest -= dt;
      else {
        const d = walker.to - walker.y, move = Math.sign(d) * Math.min(Math.abs(d), .6 * dt);
        walker.y += move;
        if (Math.abs(walker.to - walker.y) < .5) { walker.to = walker.to === PATH.top ? PATH.bottom : PATH.top; walker.rest = 90 + Math.random() * 150; }
      }
      if (nap > 0) nap -= dt; else if ((untilNap -= dt) <= 0) { nap = 360 + Math.random() * 300; untilNap = 1800 + Math.random() * 1800; }
      draw();
      if (visible) raf = requestAnimationFrame(step);
    };
    draw();
    if (still) return;
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible) { last = performance.now(); raf = requestAnimationFrame(step); }
    });
    if (frame.current) observer.observe(frame.current);
    return () => { cancelAnimationFrame(raf); observer.disconnect(); };
  }, [pick]);

  const open = () => { unlockSfx(); playSfx("open"); setMail(true); };
  const base = pick && (teamBases.bases[pick.base] as { background: string; layers: Layer[] });
  const name = (s: Species) => s[0].toUpperCase() + s.slice(1);
  return (
    <figure className="team-base">
      <div ref={frame} className="team-base-frame" style={{ height: CH * scale }}>
        {base && pick && (
          <div className="team-base-stage" style={{ width: CW, height: CH, transform: `scale(${scale})`,
            backgroundImage: `url(${base.background})`, backgroundPosition: `-${CX}px -${CY}px` }}>
            {base.layers.map((layer, i) => (
              <div key={layer.src} ref={el => { layers.current[i] = el; }} className="team-base-layer"
                style={{ left: layer.x - CX, top: layer.y - CY, width: layer.w, height: layer.h, backgroundImage: `url(${layer.src})` }} />
            ))}
            <div ref={owner} className="team-base-sprite" aria-hidden="true" />
            <div ref={partner} className="team-base-sprite" aria-hidden="true" />
            <button ref={mailbox} type="button" className="team-base-mailbox" onClick={open}
              style={{ left: MX - CX, top: MY - CY, width: MW, height: MH }}
              aria-label={`${name(pick.base)}'s mailbox: write to Kevan`}>
              <span className="team-base-hint" aria-hidden="true">✉</span>
            </button>
          </div>
        )}
      </div>
      <figcaption className="team-base-caption">
        {pick ? <>{name(pick.base)} and {name(pick.partner)} are minding the base. <strong>Check the mailbox</strong> to send me a letter.</> : " "}
      </figcaption>
      {mail && <MailForm onClose={() => { setMail(false); mailbox.current?.focus(); }} />}
    </figure>
  );
}
