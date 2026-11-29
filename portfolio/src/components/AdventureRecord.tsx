"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { adventureRecord, personal } from "@/data";
import ResumeModal from "@/components/ResumeModal";
import "./adventure-record.css";

/** Seen this browser session: reloads and in-page navigation go straight to the portfolio. */
const SEEN_KEY = "adventure-record-seen";

type Option = { label: string; hint: string; run: () => void };

/**
 * The entry screen, styled on the Explorers of Sky "Adventure Record". It renders open on the server,
 * so the summary is the first paint, and closes on the client when it should not show:
 * a deep link (#section), ?portfolio, an automated browser, or an earlier view this session.
 * ?record always shows it.
 */
export default function AdventureRecord() {
  const [open, setOpen] = useState(true);
  const [stage, setStage] = useState<"resume" | "instead">("resume");
  const [cursor, setCursor] = useState(0);
  const [resume, setResume] = useState(false);
  const menu = useRef<HTMLUListElement>(null);

  const close = useCallback(() => {
    try { sessionStorage.setItem(SEEN_KEY, "1"); } catch { /* not remembered */ }
    setResume(false);
    setOpen(false);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    let seen = false;
    try { seen = sessionStorage.getItem(SEEN_KEY) === "1"; } catch { /* storage blocked */ }
    const skip = params.has("portfolio") || location.hash.length > 1 || navigator.webdriver || seen;
    if (skip && !params.has("record")) setOpen(false);
  }, []);

  // While open, the page underneath is inert and does not scroll.
  useEffect(() => {
    if (!open) return;
    const shell = document.querySelector<HTMLElement>(".portfolio-shell");
    const overflow = document.documentElement.style.overflow;
    shell?.setAttribute("inert", "");
    document.documentElement.style.overflow = "hidden";
    return () => { shell?.removeAttribute("inert"); document.documentElement.style.overflow = overflow; };
  }, [open]);

  const options: Option[] = stage === "resume"
    ? [
        { label: "Yes", hint: "Open the full portfolio", run: close },
        { label: "No", hint: "Show quick links instead", run: () => { setStage("instead"); setCursor(0); } },
      ]
    : [
        { label: "Résumé", hint: "Read the one-page résumé", run: () => setResume(true) },
        { label: "Email", hint: `Write to ${personal.email}`, run: () => { location.href = `mailto:${personal.email}`; } },
        { label: "LinkedIn", hint: "Open LinkedIn in a new tab", run: () => { window.open(personal.linkedin, "_blank", "noopener,noreferrer"); } },
        { label: "Back", hint: "Return to the question", run: () => { setStage("resume"); setCursor(0); } },
      ];

  // Keep keyboard focus on the cursor's option, as the game keeps its cursor on one choice.
  useEffect(() => {
    if (open && !resume) menu.current?.querySelectorAll("button")[cursor]?.focus({ preventScroll: true });
  }, [open, resume, cursor, stage]);

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (resume) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setCursor(c => (c + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
    } else if (event.key === "Escape") {
      event.preventDefault();
      close();
    }
  };

  if (!open) return null;
  const record = adventureRecord;
  return (
    <div className="adv-overlay" role="dialog" aria-modal="true" aria-labelledby="adv-title" onKeyDown={onKeyDown}>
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
                  onMouseEnter={() => setCursor(i)} onFocus={() => setCursor(i)} onClick={option.run}>
                  {option.label}
                </button>
              </li>)}
            </ul>
          </section>
        </div>
        <p className="adv-keys">↑↓ to choose · Enter to select · Esc to skip</p>
      </div>
      {/* The résumé is site UI, not game UI: it opens in the site's own type. */}
      {resume && <div className="adv-site font-sans"><ResumeModal onClose={() => setResume(false)} /></div>}
    </div>
  );
}
