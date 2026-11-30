"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";
import RustboroGame, { type Dir, type GameHandle } from "./RustboroGame";
import town from "@/data/rustboro.json";
import "./console.css";

/* The owner's red Pokemon X/Y 3DS XL as a pop-up: the lid (public/ds/cover.png, traced from their photo) swings
   open onto the black interior (public/ds/inside.png), whose screens are transparent holes with live content
   behind them. Shell coordinates are in art pixels; the console is drawn at SCALE. Art: scripts/ds/. */
const TOP = { x: 28, y: 13, w: 120, h: 80 };          // 240x160 (GBA) at 2x
const BOTTOM = { x: 40, y: 126, w: 96, h: 72 };
/** Hotspots over the drawn controls, in art pixels. */
const HOT = {
  up: { x: 13, y: 160, w: 9, h: 10 }, down: { x: 13, y: 181, w: 9, h: 10 },
  left: { x: 6, y: 175, w: 9, h: 10 }, right: { x: 21, y: 175, w: 9, h: 10 },
  a: { x: 160, y: 135, w: 10, h: 10 }, b: { x: 152, y: 143, w: 10, h: 10 },
  home: { x: 66, y: 206, w: 45, h: 9 }, start: { x: 112, y: 206, w: 26, h: 9 },
};
type Key = keyof typeof HOT;

export type Cartridge = { id: string; title: string; subtitle: string; label: string; ink: string };
export const CARTRIDGES: Cartridge[] = [
  { id: "rescue", title: "Red Rescue Team", subtitle: "Pokémon Square", label: "#c8202a", ink: "#fff" },
  { id: "ruby", title: "Ruby", subtitle: "Rustboro · Rosa", label: "#8a1a2e", ink: "#ffd9a8" },
];

type Phase = "closed" | "opening" | "boot" | "menu" | "game" | "play";
/** Cartridges that boot into their game. Both are still in progress, so each shows "not available yet";
 *  flip ruby to true once Rustboro (RustboroGame.tsx) is finished. */
const PLAYABLE: Record<string, boolean> = { ruby: false, rescue: false };
/** Asks the page to scroll to a section (page.tsx listens). */
export const NAVIGATE_EVENT = "portfolio:navigate";
const BUILDINGS = town.doors.filter((d, i, all) => d.section && all.findIndex(o => o.section === d.section) === i);
const DIRS: Key[] = ["up", "down", "left", "right"];

export default function Console3DS({ onClose }: { onClose: () => void }) {
  const [phase, setPhase] = useState<Phase>("closed");
  const [cursor, setCursor] = useState(0);
  const [game, setGame] = useState<Cartridge | null>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const gameRef = useRef<GameHandle>(null);
  const still = typeof window !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Lid opens, the screens boot, then the cartridge menu.
  useEffect(() => {
    // Closed for a beat, then the lid swings open (~0.9s) while the console settles, then the screens boot.
    const steps: [Phase, number][] = still ? [["menu", 0]] : [["opening", 450], ["boot", 1450], ["menu", 2250]];
    const timers = steps.map(([p, at]) => window.setTimeout(() => setPhase(p), at));
    dialog.current?.focus();
    const overflow = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    return () => { timers.forEach(clearTimeout); document.documentElement.style.overflow = overflow; };
  }, [still]);

  const close = useCallback(() => { playSfx("cancel"); onClose(); }, [onClose]);
  const start = (cart: Cartridge) => { setGame(cart); setPhase(PLAYABLE[cart.id] ? "play" : "game"); };
  /** Read more: close the console and let the page scroll to the building's section. */
  const toSection = useCallback((section: string) => {
    onClose();
    window.setTimeout(() => window.dispatchEvent(new CustomEvent(NAVIGATE_EVENT, { detail: section })), 60);
  }, [onClose]);
  const press = useCallback((key: Key) => {
    unlockSfx();
    if (key === "home") return close();
    if (phase === "play") {
      if (key === "a" || key === "b") gameRef.current?.press(key);
      return;
    }
    if (phase === "menu") {
      if (key === "left" || key === "right" || key === "up" || key === "down") {
        setCursor(c => (c + (key === "left" || key === "up" ? -1 : 1) + CARTRIDGES.length) % CARTRIDGES.length);
        playSfx("move");
      } else if (key === "a" || key === "start") {
        playSfx("confirm"); start(CARTRIDGES[cursor]);
      } else if (key === "b") close();
    } else if (phase === "game" && key === "b") {
      playSfx("cancel"); setGame(null); setPhase("menu");
    }
  }, [phase, cursor, close]);

  const KEYS: Record<string, Key> = {
    ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", w: "up", s: "down", a: "left", d: "right",
    Enter: "a", " ": "a", z: "a", x: "b", Backspace: "b", Escape: "home" };
  const onKeyUp = (e: React.KeyboardEvent) => {
    if (phase === "play" && DIRS.includes(KEYS[e.key])) gameRef.current?.hold(null);
  };
  const onKeyDownPlay = (e: React.KeyboardEvent) => {
    const key = KEYS[e.key];
    if (!key) return false;
    e.preventDefault();
    if (DIRS.includes(key)) { if (!e.repeat) gameRef.current?.hold(key as Dir); } else press(key);
    return true;
  };
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (phase === "play" && onKeyDownPlay(e)) return;
    const map: Record<string, Key> = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", w: "up", s: "down", a: "left", d: "right",
      Enter: "a", " ": "a", z: "a", x: "b", Backspace: "b", Escape: "home" };
    const key = map[e.key];
    if (key) { e.preventDefault(); press(key); }
  };

  const at = (r: { x: number; y: number; w: number; h: number }) => ({ left: `calc(${r.x} * var(--ds))`, top: `calc(${r.y} * var(--ds))`, width: `calc(${r.w} * var(--ds))`, height: `calc(${r.h} * var(--ds))` });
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
            <div className="ds-screen ds-bottom" style={at(BOTTOM)}>
              {phase === "play" && (
                <div className="rb-map">
                  <p>Rustboro City</p>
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
                      className="ds-cart" style={{ ["--label" as string]: cart.label, ["--ink" as string]: cart.ink }}
                      onPointerEnter={() => { if (phase === "menu" && i !== cursor) { setCursor(i); playSfx("move"); } }}
                      onClick={() => { unlockSfx(); setCursor(i); playSfx("confirm"); start(cart); }}>
                      <span className="ds-cart-label"><b>{cart.title}</b><i>{cart.subtitle}</i></span>
                    </button>
                  ))}
                </div>
              )}
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="ds-shell ds-shell-base" src="/ds/inside.png" alt="" />
            {(Object.keys(HOT) as Key[]).map(key => (
              <button key={key} type="button" className="ds-hot" style={at(HOT[key])} aria-label={key === "home" ? "HOME (close)" : `${key} button`}
                onPointerDown={() => { if (phase === "play" && DIRS.includes(key)) gameRef.current?.hold(key as Dir); }}
                onPointerUp={() => { if (phase === "play" && DIRS.includes(key)) gameRef.current?.hold(null); }}
                onPointerLeave={() => { if (phase === "play" && DIRS.includes(key)) gameRef.current?.hold(null); }}
                onClick={() => { if (!(phase === "play" && DIRS.includes(key))) press(key); }} />
            ))}
          </div>
          {/* Lid: swings on the hinge. Inside, the top screen; outside, the cover (it faces you while closed). */}
          <div className="ds-lid">
            <div className="ds-lid-inner">
              <div className="ds-screen ds-top" style={at(TOP)} aria-live="polite">
                {phase === "boot" && <div className="ds-boot">Kevan&apos;s 3DS</div>}
                {phase === "menu" && <div className="ds-insert"><span>Insert a Game Card</span><small>▼ choose below</small></div>}
                {phase === "play" && <RustboroGame ref={gameRef} onSection={toSection} onExit={() => { playSfx("cancel"); setPhase("menu"); }} />}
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
      <p className="ds-help">Arrows/WASD to choose · Enter or A to play · Esc or HOME to close</p>
    </div>,
    document.body,
  );
}
