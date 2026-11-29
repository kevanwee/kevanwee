"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import { adventureRecord, personal } from "@/data";
import ResumeModal from "@/components/ResumeModal";
import { playSfx, unlockSfx } from "@/lib/pmd-sfx";
import "./rrt-window.css";
import "./adventure-record.css";

/** Seen this browser session: reloads and in-page navigation go straight to the portfolio. Read by the gate in app/layout.tsx. */
const SEEN_KEY = "adventure-record-seen";
/** Fired to bring the record back over the site. */
export const OPEN_RECORD_EVENT = "adventure-record:open";
/** Fired as the record lifts off the site: the page's own entrance animation starts here. */
export const ENTERED_EVENT = "adventure-record:entered";
/** Fired by other controls (the mobile header) to bring the record back. */
export const REQUEST_RECORD_EVENT = "adventure-record:request";

/**
 * booting: first load; black lifts, windows open, the question types out, then the menu opens (all CSS).
 * record: the menu. opening: back from the site; fade in, windows open, the question types out.
 * closing: windows snap shut. card: black floor card. revealing: the black lifts off the site.
 */
type Phase = "booting" | "record" | "opening" | "closing" | "card" | "revealing";
type Option = { label: string; hint: string; run: () => void };
/** Milliseconds per step; adventure-record.css uses the same timings. */
const STEP = { boot: 1900, opening: 600, closing: 240, card: 1100, revealing: 600, quick: 200 };
/** Typing speed of the prompt, per character, and when typing starts after the windows open. */
const TYPE_MS = 28;
const TYPE_AFTER = { booting: 760, opening: 600 };
const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * The entry screen, styled on the Explorers of Sky "Adventure Record". It renders on the server, and an
 * inline script in app/layout.tsx hides it before first paint when it should not show.
 */
export default function AdventureRecord() {
  const [phase, setPhase] = useState<Phase | null>("booting");
  const [stage, setStage] = useState<"resume" | "instead">("resume");
  const [cursor, setCursor] = useState(0);
  const [resume, setResume] = useState(false);
  /** When the prompt starts typing (ms); 0 once the player is choosing. */
  const [typeAfter, setTypeAfter] = useState(TYPE_AFTER.booting);
  /** A key or click during the opening finishes it at once, as in the game. */
  const [instant, setInstant] = useState(false);
  /** Bumped on every reopen, so the question types out again even when it is the same question. */
  const [round, setRound] = useState(0);
  const menu = useRef<HTMLUListElement>(null);
  const timers = useRef<number[]>([]);

  const schedule = useCallback((steps: [Phase | null, number][]) => {
    timers.current.forEach(clearTimeout);
    let at = 0;
    timers.current = steps.map(([next, delay]) => { at += delay; return window.setTimeout(() => setPhase(next), at); });
  }, []);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  /** Into the portfolio: windows close, the floor card shows, then the site is revealed and makes its entrance. */
  const enter = useCallback(() => {
    try { sessionStorage.setItem(SEEN_KEY, "1"); } catch { /* not remembered */ }
    setResume(false);
    const reveal = () => {
      document.documentElement.dataset.record = "entered";
      window.dispatchEvent(new Event(ENTERED_EVENT));
    };
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setPhase("revealing"); reveal();
      schedule([[null, STEP.quick]]);
      return;
    }
    setPhase("closing");
    timers.current.forEach(clearTimeout);
    timers.current = [
      window.setTimeout(() => setPhase("card"), STEP.closing),
      window.setTimeout(() => { setPhase("revealing"); reveal(); }, STEP.closing + STEP.card),
      window.setTimeout(() => setPhase(null), STEP.closing + STEP.card + STEP.revealing),
    ];
  }, [schedule]);

  const reopen = useCallback(() => {
    unlockSfx();
    playSfx("open");
    document.documentElement.dataset.record = "open";
    window.dispatchEvent(new Event(OPEN_RECORD_EVENT));
    setStage("resume"); setCursor(0); setResume(false); setInstant(reducedMotion()); setRound(r => r + 1);
    setTypeAfter(TYPE_AFTER.opening);
    setPhase("opening");
    schedule([["record", STEP.opening]]);
  }, [schedule]);

  /** A key or click mid-transition: finish the opening, or skip the floor card. */
  const hurry = useCallback(() => {
    if (phase === "booting" || phase === "opening") { setInstant(true); setTypeAfter(0); setPhase("record"); timers.current.forEach(clearTimeout); }
    else if (phase === "closing" || phase === "card") {
      timers.current.forEach(clearTimeout);
      setPhase("revealing");
      document.documentElement.dataset.record = "entered";
      window.dispatchEvent(new Event(ENTERED_EVENT));
      timers.current = [window.setTimeout(() => setPhase(null), STEP.revealing)];
    }
  }, [phase]);

  useEffect(() => {
    // The pre-paint gate decides on full loads; a client-side return to this page has already entered.
    let seen = false;
    try { seen = sessionStorage.getItem(SEEN_KEY) === "1"; } catch { /* storage blocked */ }
    const gate = document.documentElement.dataset.record;
    if (gate === "skip" || gate === "entered" || (seen && !new URLSearchParams(location.search).has("record"))) {
      document.documentElement.dataset.record = "entered";
      setPhase(null);
      return;
    }
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setInstant(true); setTypeAfter(0); setPhase("record"); return; }
    schedule([["record", STEP.boot]]);
  }, [schedule]);

  useEffect(() => {
    window.addEventListener(REQUEST_RECORD_EVENT, reopen);
    return () => window.removeEventListener(REQUEST_RECORD_EVENT, reopen);
  }, [reopen]);

  // While the record covers the page, the page underneath is inert and does not scroll.
  const covering = phase !== null && phase !== "revealing";
  useEffect(() => {
    if (!covering) return;
    const page = document.querySelectorAll<HTMLElement>(".portfolio-shell, #mobile-nav");
    const overflow = document.documentElement.style.overflow;
    page.forEach(el => el.setAttribute("inert", ""));
    document.documentElement.style.overflow = "hidden";
    return () => { page.forEach(el => el.removeAttribute("inert")); document.documentElement.style.overflow = overflow; };
  }, [covering]);

  const choose = (next: "resume" | "instead") => { setStage(next); setCursor(0); setTypeAfter(0); setInstant(reducedMotion()); };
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

  /** Until when the current question is still typing out (performance.now() ms). */
  const typingUntil = useRef(0);
  const question = stage === "resume" ? "OK to resume the saved adventure?" : "Then, what would you like to do instead?";
  const typed = typeAfter + question.length * TYPE_MS;
  useEffect(() => { typingUntil.current = instant ? 0 : performance.now() + typed; }, [round, stage, typed, instant]);
  const typing = () => performance.now() < typingUntil.current;
  /** Set when a press finished the typing: the click that follows it must not choose an option. */
  const swallowClick = useRef(false);

  // Keys work wherever focus is while the record is up (a click on its background moves focus off the menu).
  const onKey = useRef<(event: KeyboardEvent) => void>(() => {});
  onKey.current = (event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.key === "Tab" || /^F\d+$/.test(event.key)) return;
    unlockSfx();
    if (resume) return;
    if (phase !== "record") { event.preventDefault(); hurry(); return; }
    // As in the game, a key press while the text is typing finishes it instead of choosing.
    if (typing()) { event.preventDefault(); setInstant(true); return; }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      move((cursor + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
    } else if (event.key === "Escape") {
      event.preventDefault();
      playSfx("cancel");
      enter();
    } else if ((event.key === "Enter" || event.key === " ") && !(event.target as HTMLElement).closest?.(".adv-menu")) {
      event.preventDefault();
      options[cursor]?.run();
    }
  };
  const open = phase !== null && phase !== "revealing";
  useEffect(() => {
    if (!open) return;
    const listener = (event: KeyboardEvent) => onKey.current(event);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, [open]);

  if (phase === null) {
    return <button type="button" className="adv-return" onClick={reopen} aria-label="Back to the Adventure Record">
      <span aria-hidden="true">◀</span> Adventure Record
    </button>;
  }
  const record = adventureRecord;
  const timing = { "--chars": question.length, "--type-ms": `${TYPE_MS}ms`, "--type-after": `${typeAfter}ms`, "--typed": `${typed}ms` } as CSSProperties;
  return (
    <div className="adv-overlay" data-phase={phase} data-instant={instant || undefined} style={timing}
      role="dialog" aria-modal="true" aria-labelledby="adv-title"
      onPointerDown={() => {
        unlockSfx();
        if (phase !== "record") { hurry(); swallowClick.current = true; }
        else if (typing()) { setInstant(true); swallowClick.current = true; }
        else swallowClick.current = false;
      }}>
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
            {/* Keyed by the question, so each new question types out again. */}
            <p key={`${round}-${question}`} className="adv-line">{question}</p>
            <p key={`${round}-${stage}-hint`} className="adv-hint">{options[cursor]?.hint}</p>
          </section>
          <section key={`${round}-${stage}`} className="adv-frame adv-menu">
            <ul ref={menu} role="menu" aria-label={stage === "resume" ? "Resume the adventure?" : "Quick links"}>
              {options.map((option, i) => <li key={option.label} role="none">
                <button type="button" role="menuitem" data-active={i === cursor || undefined}
                  onPointerEnter={() => move(i)} onFocus={() => setCursor(i)}
                  onClick={() => { if (swallowClick.current) { swallowClick.current = false; return; } option.run(); }}>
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
