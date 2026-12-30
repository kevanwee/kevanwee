"use client";

import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode, type TouchEvent } from "react";
import { createPortal } from "react-dom";
import { personal, portfolioSections } from "@/data";
import { REQUEST_RECORD_EVENT } from "@/components/AdventureRecord";
import { EmailIcon, GitHubIcon, InstagramIcon, LinkedInIcon } from "@/components/social-icons";
import "./mobile-drawer.css";

interface Props {
  open: boolean;
  activeSection: string;
  onClose: () => void;
  onNavClick: (id: string) => void;
}

const REST = "translateX(0px) perspective(900px) rotateY(0deg) scale(1)";
const TILT = "perspective(900px) rotateY(-24deg) scale(.92)";
/** The drawer's width: most of a phone, a column on a tablet. */
const drawerWidth = () => Math.min(Math.round(innerWidth * 0.72), 320);

const ICONS: Record<string, ReactNode> = {
  about: <><circle cx="12" cy="8" r="4" /><path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5" /></>,
  experience: <><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18" /></>,
  research: <><path d="M12 6.5C10 5 7 4.5 3 4.5v14c4 0 7 .5 9 2 2-1.5 5-2 9-2v-14c-4 0-7 .5-9 2Z" /><path d="M12 6.5v14" /></>,
  projects: <><rect x="3" y="3" width="7.5" height="7.5" rx="1.5" /><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5" /><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5" /><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5" /></>,
  media: <><rect x="3" y="5" width="18" height="14" rx="2.5" /><path d="m10 9 5 3-5 3Z" /></>,
  contact: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3.5 7 8.5 6 8.5-6" /></>,
};

const SOCIALS = [
  { label: "LinkedIn", href: personal.linkedin, icon: <LinkedInIcon /> },
  { label: "GitHub", href: personal.github, icon: <GitHubIcon /> },
  { label: "Instagram", href: personal.instagram, icon: <InstagramIcon /> },
  { label: "Email", href: `mailto:${personal.email}`, icon: <EmailIcon /> },
];

/**
 * The phone menu: the page (.portfolio-home) slides aside as a tilted card and uncovers this drawer behind it.
 *
 * The page is one long scrolling document, so while it is a card it is pinned to the screen and shifted up by
 * the scroll position, and the stage around it keeps the document's height. The window's scroll position never
 * changes, so there is nothing to restore.
 */
export default function MobileDrawer({ open, activeSection, onClose, onNavClick }: Props) {
  // Stays mounted until the page is back in place.
  const [shown, setShown] = useState(false);
  const drawer = useRef<HTMLDivElement>(null);
  const slide = useRef<Animation[]>([]);
  const restore = useRef<(() => void) | null>(null);
  const after = useRef<(() => void) | null>(null);
  const touch = useRef<{ x: number; y: number } | null>(null);

  useLayoutEffect(() => {
    if (open) setShown(true);
  }, [open]);

  // Turn the page into a card, and back.
  useLayoutEffect(() => {
    const card = document.querySelector<HTMLElement>(".portfolio-home"), content = card?.querySelector<HTMLElement>(".portfolio-shell");
    if (!shown || !card || !content) return;
    const root = document.documentElement, stage = card.parentElement!, width = root.clientWidth;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const overflow = root.style.overflow;
    stage.style.height = `${card.offsetHeight}px`;
    // Set where they are used: an inherited variable would restyle the whole page and delay the start.
    card.style.width = `${width}px`;
    content.style.top = `${-window.scrollY}px`;
    root.dataset.drawer = "open";
    root.style.overflow = "hidden";
    const aside = `translateX(${drawerWidth()}px)`;
    const timing: KeyframeAnimationOptions = { duration: reduced ? 0 : 520, easing: "cubic-bezier(.32,.72,0,1)", fill: "both" };
    // Two animations, so the movement runs on the compositor and stays smooth whatever the page is doing.
    const move = card.animate([{ transform: REST }, { transform: reduced ? aside : `${aside} ${TILT}` }], timing);
    const round = card.animate([{ borderRadius: "0px" }, { borderRadius: "30px" }], timing);
    slide.current = [move, round];
    // Making a page this long inert restyles all of it, so that waits until the card is moving.
    let frame = requestAnimationFrame(() => { frame = requestAnimationFrame(() => { card.inert = true; }); });
    drawer.current?.querySelector<HTMLElement>("[data-drawer-close]")?.focus({ preventScroll: true });

    restore.current = () => {
      restore.current = null;
      cancelAnimationFrame(frame);
      move.onfinish = null;
      slide.current.forEach(animation => animation.cancel());
      slide.current = [];
      card.inert = false;
      delete root.dataset.drawer;
      root.style.overflow = overflow;
      stage.style.height = "";
      card.style.width = "";
      content.style.top = "";
      setShown(false);
      const next = after.current;
      after.current = null;
      if (next) next();
      else document.getElementById("mobile-menu-button")?.focus({ preventScroll: true });
    };
    return () => restore.current?.();
  }, [shown]);

  useEffect(() => {
    const [move] = slide.current;
    if (!shown || !move) return;
    move.onfinish = open ? null : () => restore.current?.();
    // Closing goes back the way it came, a little quicker.
    for (const animation of slide.current) { animation.playbackRate = open ? 1 : -1.25; animation.play(); }
  }, [open, shown]);

  // Escape closes. So does a new width (a turned phone, a window widened to desktop), at once: the card was measured for the old one.
  useEffect(() => {
    if (!shown) return;
    const width = innerWidth;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") { event.preventDefault(); onClose(); } };
    const onResize = () => { if (innerWidth !== width) { onClose(); restore.current?.(); } };
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    return () => { document.removeEventListener("keydown", onKey); window.removeEventListener("resize", onResize); };
  }, [shown, onClose]);

  if (!shown) return null;

  /** Closes, then acts once the page is back in place. */
  const leave = (action: () => void) => { after.current = action; onClose(); };
  const onTouchStart = (event: TouchEvent) => { touch.current = { x: event.touches[0].clientX, y: event.touches[0].clientY }; };
  const onTouchEnd = (event: TouchEvent) => {
    const from = touch.current, to = event.changedTouches[0];
    touch.current = null;
    if (from && from.x - to.clientX > 48 && from.x - to.clientX > Math.abs(from.y - to.clientY) * 1.5) onClose();
  };
  /** Items arrive one after another. */
  const step = (index: number) => ({ "--step": index }) as CSSProperties;
  const [first, ...rest] = personal.name.split(" ");
  const links = portfolioSections.length + 1;

  return createPortal(
    <div ref={drawer} className="mobile-drawer" data-state={open ? "open" : "closing"} role="dialog" aria-modal="true" aria-label="Menu"
      onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
      {/* The page itself is inert, so a tap on it lands here. */}
      <button type="button" className="mobile-drawer-page" tabIndex={-1} aria-hidden="true" onClick={onClose} />
      <div className="mobile-drawer-panel" style={{ width: drawerWidth() }}>
        <button type="button" data-drawer-close className="mobile-drawer-close" onClick={onClose} aria-label="Close menu">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
        </button>
        <div className="mobile-drawer-item mobile-drawer-who" style={step(0)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/cloud-chibi.png" alt="" />
          <p className="font-serif">{first} <em>{rest.join(" ")}</em></p>
          <p>{personal.title}</p>
        </div>
        <ul>
          {portfolioSections.map(({ id, label }, index) => (
            <li key={id} className="mobile-drawer-item" style={step(index + 1)}>
              <button type="button" aria-current={activeSection === id ? "true" : undefined} onClick={() => leave(() => onNavClick(id))}>
                <svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[id]}</svg>{label}
              </button>
            </li>
          ))}
        </ul>
        <ul className="mobile-drawer-extras">
          <li className="mobile-drawer-item" style={step(links)}>
            <button type="button" onClick={() => leave(() => window.dispatchEvent(new Event(REQUEST_RECORD_EVENT)))}>
              <span className="mobile-nav-record" aria-hidden="true">◀</span>Adventure Record
            </button>
          </li>
          <li className="mobile-drawer-item" style={step(links + 1)}>
            {/* The panel's own SSH button owns the terminal and its session. */}
            <button type="button" onClick={() => leave(() => document.querySelector<HTMLElement>("[data-ssh-launcher]")?.click())}>
              <span className="mobile-drawer-ssh" aria-hidden="true">&gt;_</span>SSH terminal
            </button>
          </li>
        </ul>
        <div className="mobile-drawer-item mobile-drawer-socials" style={step(links + 2)}>
          {SOCIALS.map(({ label, href, icon }) => (
            <a key={label} href={href} aria-label={label} {...(href.startsWith("mailto:") ? {} : { target: "_blank", rel: "noopener noreferrer" })}>{icon}</a>
          ))}
        </div>
      </div>
    </div>,
    document.body,
  );
}
