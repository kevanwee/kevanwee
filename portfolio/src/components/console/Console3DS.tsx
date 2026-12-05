"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";
import RustboroGame, { type Button, type Dir, type GameHandle } from "./RustboroGame";
import town from "@/data/rustboro.json";
import { isMuted, setMuted } from "./music";
import { CONSOLE_EVENT } from "@/components/MusicPlayer";
import "./console.css";

/* The owner's red Pokemon X/Y 3DS XL as a pop-up: the lid (public/ds/cover.png, traced from their photo) swings
   open onto the black interior (public/ds/inside.png), whose screens are transparent holes with live content
   behind them. Shell coordinates are in art pixels; the console is drawn at --ds. Art: scripts/ds/.
   Controls work like an emulator's touch overlay: the circle pad is a real stick, the D-pad slides between
   directions, and the face buttons are a GBA's A and B with SELECT / HOME / START on the bar below. */
const TOP = { x: 28, y: 13, w: 120, h: 80 };          // 240x160 (GBA) at 2x
const BOTTOM = { x: 40, y: 126, w: 96, h: 72 };
const STICK = { x: 19, y: 140, r: 11 };                // circle pad centre and radius
const DPAD = { x: 17, y: 180, r: 11 };
const FACE = { a: { x: 166, y: 135 }, b: { x: 150, y: 148 } };
const BAR = { select: { x: 39, w: 26 }, home: { x: 66, w: 45 }, start: { x: 112, w: 26 }, y: 206, h: 9 };
type Key = Dir | Button | "home";

export type Cartridge = { id: string; title: string; subtitle: string; shell: string };
export const CARTRIDGES: Cartridge[] = [
  { id: "rescue", title: "Red Rescue Team", subtitle: "Pokémon Square", shell: "rescue" },
  { id: "sapphire", title: "Sapphire", subtitle: "Rustboro City", shell: "sapphire" },
];

type Phase = "closed" | "opening" | "boot" | "menu" | "game" | "play";
/** Cartridges that boot into their game; the others show "not available yet". */
const PLAYABLE: Record<string, boolean> = { sapphire: true, rescue: false };
/** The cartridge left in the console: reopening the 3DS boots straight back into it (and survives a reload). */
const CART_KEY = "kevan-3ds-cart";
const inserted = () => { try { const id = localStorage.getItem(CART_KEY); return CARTRIDGES.find(c => c.id === id && PLAYABLE[c.id]) ?? null; } catch { return null; } };
const insert = (id: string | null) => { try { if (id) localStorage.setItem(CART_KEY, id); else localStorage.removeItem(CART_KEY); } catch { /* ignore */ } };
/** Asks the page to scroll to a section (page.tsx listens). */
export const NAVIGATE_EVENT = "portfolio:navigate";
/** The portfolio's buildings (one entry per section). Cutter's House is a plain Emerald house again, not a section. */
const BUILDINGS = town.doors.filter((d, i, all) => d.section && d.section !== "cutters" && all.findIndex(o => o.section === d.section) === i);
const DIRS: Key[] = ["up", "down", "left", "right"];
/** Keyboard, after mGBA's defaults (X is A, Z is B, Enter is START, Backspace is SELECT), plus J / K laid out like the on-screen B / A (B on the left). */
const KEYS: Record<string, Key> = {
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", w: "up", s: "down", a: "left", d: "right",
  x: "a", k: "a", " ": "a", z: "b", j: "b", Enter: "start", Backspace: "select", Escape: "home" };

/** Which way a point lies from a centre, if it's past the dead zone. */
function direction(dx: number, dy: number, dead: number): Dir | null {
  if (Math.hypot(dx, dy) < dead) return null;
  return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
}

export default function Console3DS({ onClose }: { onClose: () => void }) {
  const [phase, setPhase] = useState<Phase>("closed");
  const [cursor, setCursor] = useState(0);
  const [game, setGame] = useState<Cartridge | null>(null);
  const [stick, setStick] = useState<[number, number]>([0, 0]);
  const [down, setDown] = useState<Set<string>>(new Set());
  const [muted, setMute] = useState(isMuted);
  const dialog = useRef<HTMLDivElement>(null);
  const gameRef = useRef<GameHandle>(null);
  const held = useRef<Dir | null>(null);
  const still = typeof window !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Lid opens, the screens boot, then the cartridge menu.
  useEffect(() => {
    const resume = inserted();
    const done: Phase = resume ? "play" : "menu";
    const steps: [Phase, number][] = still ? [[done, 0]] : [["opening", 450], ["boot", 1450], [done, 2250]];
    const timers = steps.map(([p, at]) => window.setTimeout(() => { if (p === "play") { setGame(resume); setCursor(CARTRIDGES.indexOf(resume!)); } setPhase(p); }, at));
    dialog.current?.focus();
    const overflow = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    window.dispatchEvent(new CustomEvent(CONSOLE_EVENT, { detail: true }));      // the site's music pauses while the 3DS is open
    return () => {
      timers.forEach(clearTimeout); document.documentElement.style.overflow = overflow;
      window.dispatchEvent(new CustomEvent(CONSOLE_EVENT, { detail: false }));
    };
  }, [still]);

  const close = useCallback(() => { playSfx("cancel"); onClose(); }, [onClose]);
  const start = (cart: Cartridge) => { setGame(cart); setPhase(PLAYABLE[cart.id] ? "play" : "game"); if (PLAYABLE[cart.id]) insert(cart.id); };
  const toCards = () => { playSfx("cancel"); insert(null); setPhase("menu"); };
  /** Read more: close the console and let the page scroll to the section. */
  const toSection = useCallback((section: string) => {
    onClose();
    window.setTimeout(() => window.dispatchEvent(new CustomEvent(NAVIGATE_EVENT, { detail: section })), 60);
  }, [onClose]);
  const toLink = useCallback((href: string) => { window.open(href, "_blank", "noopener"); }, []);

  /** A button or direction going down (directions repeat as a hold while playing). */
  const press = useCallback((key: Key) => {
    unlockSfx();
    if (key === "home") return close();
    if (phase === "play") {
      if (DIRS.includes(key)) { held.current = key as Dir; gameRef.current?.hold(key as Dir); }
      else if (key === "select") toCards();
      else { if (key === "b") gameRef.current?.run(true); gameRef.current?.press(key as Button); }
      return;
    }
    if (phase === "menu") {
      if (DIRS.includes(key)) {
        setCursor(c => (c + (key === "left" || key === "up" ? -1 : 1) + CARTRIDGES.length) % CARTRIDGES.length);
        playSfx("move");
      } else if (key === "a" || key === "start") {
        playSfx("confirm"); start(CARTRIDGES[cursor]);
      } else if (key === "b") close();
    } else if (phase === "game" && (key === "b" || key === "select")) {
      playSfx("cancel"); setGame(null); setPhase("menu");
    }
  }, [phase, cursor, close]);
  const release = useCallback((key: Key) => {
    if (phase !== "play") return;
    if (DIRS.includes(key) && held.current === key) { held.current = null; gameRef.current?.hold(null); }
    if (key === "b") gameRef.current?.run(false);
  }, [phase]);

  // Keys light up the matching control on the console, so you can see what you pressed.
  const light = (key: Key, on: boolean) => setDown(d => { const n = new Set(d); if (on) n.add(key); else n.delete(key); return n; });
  const onKeyDown = (e: React.KeyboardEvent) => {
    const key = KEYS[e.key] ?? KEYS[e.key.toLowerCase()];
    if (!key) return;
    e.preventDefault();
    if (!e.repeat) { light(key, true); press(key); }
  };
  const onKeyUp = (e: React.KeyboardEvent) => { const key = KEYS[e.key] ?? KEYS[e.key.toLowerCase()]; if (key) { light(key, false); release(key); } };

  /** Circle pad and D-pad: drag (or slide) from the centre; the direction follows the finger. */
  const padHandlers = (centre: { x: number; y: number; r: number }, isStick: boolean) => {
    const update = (e: React.PointerEvent<HTMLDivElement>) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const scale = rect.width / (centre.r * 2);
      const dx = (e.clientX - rect.left - rect.width / 2) / scale, dy = (e.clientY - rect.top - rect.height / 2) / scale;
      if (isStick) { const m = Math.hypot(dx, dy), k = m > 4 ? 4 / m : 1; setStick([dx * k, dy * k]); }
      const dir = direction(dx, dy, isStick ? 3 : 2);
      if (dir !== held.current) {
        if (held.current) release(held.current);
        if (dir) press(dir);
        if (phase !== "play") held.current = dir;      // in menus each new direction is one press
      }
    };
    const end = () => { if (held.current) release(held.current); held.current = null; setStick([0, 0]); };
    return {
      onPointerDown: (e: React.PointerEvent<HTMLDivElement>) => { e.currentTarget.setPointerCapture(e.pointerId); update(e); },
      onPointerMove: (e: React.PointerEvent<HTMLDivElement>) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) update(e); },
      onPointerUp: end, onPointerCancel: end,
    };
  };
  const buttonHandlers = (key: Key) => ({
    onPointerDown: (e: React.PointerEvent<HTMLButtonElement>) => {
      e.currentTarget.setPointerCapture(e.pointerId); setDown(d => new Set(d).add(key)); press(key);
    },
    onPointerUp: () => { setDown(d => { const n = new Set(d); n.delete(key); return n; }); release(key); },
    onPointerCancel: () => { setDown(d => { const n = new Set(d); n.delete(key); return n; }); release(key); },
  });

  const at = (x: number, y: number, w: number, h: number) => ({ left: `calc(${x} * var(--ds))`, top: `calc(${y} * var(--ds))`, width: `calc(${w} * var(--ds))`, height: `calc(${h} * var(--ds))` });
  const round = (c: { x: number; y: number }, r: number) => at(c.x - r, c.y - r, r * 2, r * 2);
  // Rendered into <body>: the launcher sits in the left panel, whose own stacking would trap the overlay
  // beneath the mobile header.
  return createPortal(
    <div className="ds-overlay" role="dialog" aria-modal="true" aria-label="Kevan's 3DS" ref={dialog} tabIndex={-1} onKeyDown={onKeyDown} onKeyUp={onKeyUp}
      onPointerDown={e => { if (e.target === e.currentTarget) close(); }}>
      <button type="button" className="ds-close" onClick={close} aria-label="Close the 3DS">✕</button>
      <div className="ds-stage" data-phase={phase}>
        <div className="ds-console">
          {/* Base: the touch screen and controls. The shell image is clipped to the part below the hinge line. */}
          <div className="ds-base">
            <div className="ds-screen ds-bottom" style={at(BOTTOM.x, BOTTOM.y, BOTTOM.w, BOTTOM.h)}>
              {phase === "play" && (
                <div className="rb-map">
                  <p>Rustboro City <span>
                    <button type="button" className="rb-cards" aria-pressed={!muted} aria-label={muted ? "Turn music on" : "Turn music off"}
                      onClick={() => { unlockSfx(); setMuted(!muted); setMute(!muted); }}>{muted ? "♪ Off" : "♪ On"}</button>{" "}
                    <button type="button" className="rb-cards" onClick={toCards}>◀ Cards</button></span></p>
                  <ul>{BUILDINGS.map(b => (
                    <li key={b.section}><button type="button" onClick={() => { unlockSfx(); playSfx("move"); gameRef.current?.walkTo(b.section!); }}>
                      {b.name}<span>{b.section}</span></button></li>
                  ))}</ul>
                </div>
              )}
              {(phase === "menu" || phase === "game") && (
                <div className="ds-menu" role="listbox" aria-label="Game cards">
                  {CARTRIDGES.map((cart, i) => (
                    <button key={cart.id} type="button" role="option" aria-selected={i === cursor} data-active={i === cursor || undefined}
                      className="ds-cart" data-shell={cart.shell}
                      onPointerEnter={() => { if (phase === "menu" && i !== cursor) { setCursor(i); playSfx("move"); } }}
                      onClick={() => { unlockSfx(); setCursor(i); playSfx("confirm"); start(cart); }}>
                      <span className="ds-cart-label"><b>{cart.title}</b><i>{cart.subtitle}</i></span>
                      <span className="ds-cart-strip">GAME BOY ADVANCE</span>
                    </button>
                  ))}
                  <span className="ds-cursor" aria-hidden style={{ left: `calc(50% + ${(cursor - (CARTRIDGES.length - 1) / 2) * 49} * var(--ds))` }} />
                </div>
              )}
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="ds-shell ds-shell-base" src="/ds/inside.png" alt="" />
            <div className="ds-stick" style={round(STICK, STICK.r)} role="slider" aria-label="Circle pad" aria-valuetext={held.current ?? "centre"}
              {...padHandlers(STICK, true)}>
              <span style={{ transform: `translate(calc(${stick[0]} * var(--ds)), calc(${stick[1]} * var(--ds)))` }} />
            </div>
            <div className="ds-dpad" style={round(DPAD, DPAD.r)} aria-label="D-pad" data-dir={(DIRS as string[]).find(d => down.has(d as Key)) ?? undefined}
              {...padHandlers(DPAD, false)} />
            <div className="ds-face" style={at(140, 124, 35, 36)} />
            {(["b", "a"] as const).map(key => (
              <button key={key} type="button" className="ds-emu" data-down={down.has(key) || undefined} style={round(FACE[key], 7)}
                aria-label={`${key.toUpperCase()} button`} {...buttonHandlers(key)}>{key.toUpperCase()}</button>
            ))}
            {(["select", "home", "start"] as const).map(key => (
              <button key={key} type="button" className="ds-bar" data-down={down.has(key) || undefined} style={at(BAR[key].x, BAR.y, BAR[key].w, BAR.h)}
                aria-label={key === "home" ? "HOME (close)" : key.toUpperCase()} {...buttonHandlers(key)}>{key.toUpperCase()}</button>
            ))}
          </div>
          {/* Lid: swings on the hinge. Inside, the top screen; outside, the cover (it faces you while closed). */}
          <div className="ds-lid">
            <div className="ds-lid-inner">
              <div className="ds-screen ds-top" style={at(TOP.x, TOP.y, TOP.w, TOP.h)} aria-live="polite">
                {phase === "boot" && <div className="ds-boot">Kevan&apos;s 3DS</div>}
                {phase === "menu" && <div className="ds-insert"><span>Insert a Game Card</span><small>▼ choose below</small></div>}
                {phase === "play" && <RustboroGame ref={gameRef} onSection={toSection} onLink={toLink} />}
                {phase === "game" && game && <div className="ds-insert"><span>{game.title}</span><small>Not available yet · coming soon</small></div>}
              </div>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="ds-shell" src="/ds/inside.png" alt="" />
            </div>
            <div className="ds-lid-outer">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/ds/cover.png" alt="" />
            </div>
          </div>
        </div>
      </div>
      <p className="ds-help">{phase === "play"
        ? "Arrows/WASD move · K, X or Space = A · J or Z = B (hold to run) · Enter = START · Backspace = SELECT (cards) · Esc = HOME"
        : "Arrows/WASD to choose · K, X or Enter to play · Esc or HOME to close"}</p>
    </div>,
    document.body,
  );
}
