"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { adventureRecord, personal } from "@/data";
import ResumeModal from "@/components/ResumeModal";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";
import "./adventure-record.css";

/** Seen this browser session: reloads and in-page navigation go straight to the portfolio. */
const SEEN_KEY = "adventure-record-seen";
/** Fired by the site's "Save menu" button to come back to this screen. */
export const OPEN_RECORD_EVENT = "adventure-record:open";
export const openAdventureRecord = () => window.dispatchEvent(new Event(OPEN_RECORD_EVENT));

/**
 * record: the menu. opening: fade in over the site, windows expand. closing: windows snap shut.
 * card: black screen with the floor card, as on entering a dungeon. revealing: the black lifts off the site.
 */
type Phase = "record" | "opening" | "closing" | "card" | "revealing";
type Option = { label: string; hint: string; run: () => void };
/** Milliseconds per transition step; the CSS durations in adventure-record.css match these. */
const STEP = { opening: 480, closing: 200, card: 1100, revealing: 450, quick: 200 };

/**
 * The entry screen, styled on the Explorers of Sky "Adventure Record". It renders open on the server,
 * so the summary is the first paint, and closes on the client when it should not show:
 * a deep link (#section), ?portfolio, an automated browser, or an earlier view this session.
 * ?record always shows it.
 */
export default function AdventureRecord() {
  const [phase, setPhase] = useState<Phase | null>("record");
  const [stage, setStage] = useState<"resume" | "instead">("resume");
  const [cursor, setCursor] = useState(0);
  const [resume, setResume] = useState(false);
  const menu = useRef<HTMLUListElement>(null);
  const timers = useRef<number[]>([]);

  const schedule = useCallback((steps: [Phase | null, number][]) => {
    timers.current.forEach(clearTimeout);
    let at = 0;
    timers.current = steps.map(([next, delay]) => { at += delay; return window.setTimeout(() => setPhase(next), at); });
  }, []);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  /** Into the portfolio: windows close, the floor card shows, then the site is revealed. */
  const enter = useCallback(() => {
    try { sessionStorage.setItem(SEEN_KEY, "1"); } catch { /* not remembered */ }
    setResume(false);
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setPhase("revealing");
      schedule([[null, STEP.quick]]);
      return;
    }
    setPhase("closing");
    schedule([["card", STEP.closing], ["revealing", STEP.card], [null, STEP.revealing]]);
  }, [schedule]);

  /** A click or key during the transition skips straight to the site. */
  const skip = useCallback(() => {
    if (phase === "closing" || phase === "card") { setPhase("revealing"); schedule([[null, STEP.revealing]]); }
  }, [phase, schedule]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    let seen = false;
    try { seen = sessionStorage.getItem(SEEN_KEY) === "1"; } catch { /* storage blocked */ }
    const automated = navigator.webdriver;
    if ((params.has("portfolio") || location.hash.length > 1 || automated || seen) && !params.has("record")) setPhase(null);
    const reopen = () => {
      setStage("resume"); setCursor(0); setResume(false);
      setPhase("opening");
      schedule([["record", STEP.opening]]);
    };
    window.addEventListener(OPEN_RECORD_EVENT, reopen);
    return () => window.removeEventListener(OPEN_RECORD_EVENT, reopen);
  }, [schedule]);

  // While the record covers the page, the page underneath is inert and does not scroll.
  const covering = phase !== null && phase !== "revealing";
  useEffect(() => {
    if (!covering) return;
    const shell = document.querySelector<HTMLElement>(".portfolio-shell");
    const overflow = document.documentElement.style.overflow;
    shell?.setAttribute("inert", "");
    document.documentElement.style.overflow = "hidden";
    return () => { shell?.removeAttribute("inert"); document.documentElement.style.overflow = overflow; };
  }, [covering]);

  const choose = (next: "resume" | "instead") => { setStage(next); setCursor(0); };
  const options: Option[] = stage === "resume"
    ? [
        { label: "Yes", hint: "Open the full portfolio", run: () => { playSfx("confirm"); enter(); } },
        { label: "No", hint: "Show quick links instead", run: () => { playSfx("cancel"); choose("instead"); } },
      ]
    : [
        { label: "Résumé", hint: "Read the one-page résumé", run: () => { playSfx("confirm"); setResume(true); } },
        { label: "Email", hint: `Write to ${personal.email}`, run: () => { playSfx("confirm"); location.href = `mailto:${personal.email}`; } },
        { label: "LinkedIn", hint: "Open LinkedIn in a new tab", run: () => { playSfx("confirm"); window.open(personal.linkedin, "_blank", "noopener,noreferrer"); } },
        { label: "Back", hint: "Return to the question", run: () => { playSfx("cancel"); choose("resume"); } },
      ];

  const move = (next: number) => {
    if (next === cursor) return;
    setCursor(next);
    playSfx("move");
  };

  // Keep keyboard focus on the cursor's option, as the game keeps its cursor on one choice.
  useEffect(() => {
    if (phase === "record" && !resume) menu.current?.querySelectorAll("button")[cursor]?.focus({ preventScroll: true });
  }, [phase, resume, cursor, stage]);

  const onKeyDown = (event: React.KeyboardEvent) => {
    unlockSfx();
    if (phase !== "record") { skip(); return; }
    if (resume) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      move((cursor + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
    } else if (event.key === "Escape") {
      event.preventDefault();
      playSfx("cancel");
      enter();
    }
  };

  if (phase === null) return null;
  const record = adventureRecord;
  return (
    <div className="adv-overlay" data-phase={phase} role="dialog" aria-modal="true" aria-labelledby="adv-title"
      onKeyDown={onKeyDown} onPointerDown={() => { unlockSfx(); skip(); }}>
      <div className="adv-screen">
        <section className="adv-frame adv-record">
          <h2 id="adv-title" className="adv-title">Adventure Record</h2>
          <dl className="adv-fields">
            <div><dt>Name:</dt><dd><span>{record.name}</span><span className="adv-rank">{record.rank}</span></dd></div>
            <div><dt>Location:</dt><dd className="adv-place">{record.location}</dd></div>
            {record.rows.map((row, i) => <div key={row.label} className={i === 0 ? "adv-spaced" : undefined}>
              <dt>{row.label}:</dt>
              <dd>{row.value}{row.detail && <span className="adv-detail"> · {row.detail}</span>}</dd>
            </div>)}
            <div><dt>Highlights:</dt>
              <dd><ul className="adv-highlights">{record.highlights.map(h => <li key={h}>{h}</li>)}</ul></dd></div>
          </dl>
          <ul className="adv-party" aria-label="Party">
            {record.party.map(member => <li key={member.name} title={member.name}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={member.src} alt={member.name} width={40} height={40} />
            </li>)}
          </ul>
        </section>

        <div className="adv-bottom">
          <section className="adv-frame adv-prompt" aria-live="polite">
            <p>{stage === "resume" ? "OK to resume the saved adventure?" : "Then, what would you like to do instead?"}</p>
            <p className="adv-hint">{options[cursor]?.hint}</p>
          </section>
          <section className="adv-frame adv-menu">
            <ul ref={menu} role="menu" aria-label={stage === "resume" ? "Resume the adventure?" : "Quick links"}>
              {options.map((option, i) => <li key={option.label} role="none">
                <button type="button" role="menuitem" data-active={i === cursor || undefined}
                  onPointerEnter={() => move(i)} onFocus={() => setCursor(i)} onClick={option.run}>
                  {option.label}
                </button>
              </li>)}
            </ul>
          </section>
        </div>
        <p className="adv-keys">Click, or ↑↓ and Enter · Esc to skip</p>
      </div>

      <div className="adv-card" aria-hidden={phase !== "card"}>
        <p>{record.name.split(" ")[0]}&apos;s Portfolio</p>
        <p className="adv-floor">1F</p>
      </div>
      {/* The résumé is site UI, not game UI: it opens in the site's own type. */}
      {resume && <div className="adv-site font-sans"><ResumeModal onClose={() => setResume(false)} /></div>}
    </div>
  );
}
