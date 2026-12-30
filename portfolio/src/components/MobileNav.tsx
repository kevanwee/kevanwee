"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { personal, portfolioSections } from "@/data";
import MobileDrawer from "@/components/MobileDrawer";
import ResumeModal from "@/components/ResumeModal";

interface Props {
  activeSection: string;
  onNavClick: (id: string) => void;
}

/**
 * Phones and tablets (below lg): a header pinned to the top with the section tabs. A dark pill glides to the
 * current section, which is kept in view as the page scrolls. The name joins once the panel's own heading has
 * scrolled away, so it never shows twice. The menu button opens MobileDrawer. Desktop keeps the left panel's
 * navigation.
 */
export default function MobileNav({ activeSection, onNavClick }: Props) {
  const [showName, setShowName] = useState(false);
  const [resume, setResume] = useState(false);
  const [menu, setMenu] = useState(false);
  const closeMenu = useCallback(() => setMenu(false), []);
  // A tapped tab holds the pill until the page arrives, so it does not visit every section on the way.
  const [heading, setHeading] = useState<string | null>(null);
  const current = heading ?? activeSection;
  const goTo = (id: string) => { setHeading(id); onNavClick(id); };
  const row = useRef<HTMLDivElement>(null);
  const pill = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const title = document.querySelector(".left-panel-zoom h1");
    if (!title) { setShowName(true); return; }
    const observer = new IntersectionObserver(([entry]) => setShowName(!entry.isIntersecting), { rootMargin: "-56px 0px 0px 0px" });
    observer.observe(title);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!heading) return;
    const release = () => setHeading(null);
    // The section observer reports just after the scroll ends: wait for it, or the pill would hop back.
    let settle = 0;
    const arrived = () => { settle = window.setTimeout(release, 150); };
    // scrollend is missing in older Safari, and never fires when the page is already in place.
    const fallback = window.setTimeout(release, 1600);
    window.addEventListener("scrollend", arrived);
    for (const event of ["wheel", "touchmove"]) window.addEventListener(event, release, { passive: true });
    return () => {
      clearTimeout(settle);
      clearTimeout(fallback);
      window.removeEventListener("scrollend", arrived);
      for (const event of ["wheel", "touchmove"]) window.removeEventListener(event, release);
    };
  }, [heading]);

  // The pill is a dark copy of the row, clipped to the current tab: labels turn light exactly where it covers them.
  useLayoutEffect(() => {
    const layer = pill.current!, tabs = layer.parentElement!;
    const place = () => {
      const tab = tabs.querySelector<HTMLElement>(`[data-section="${current}"]`);
      if (!tab || !tab.offsetWidth) return;
      const left = tab.offsetLeft, right = tabs.offsetWidth - left - tab.offsetWidth;
      // Its leading edge moves faster than its trailing one, which stretches it on the way.
      layer.dataset.towards = left >= parseFloat(layer.style.getPropertyValue("--pill-left") || "0") ? "right" : "left";
      layer.style.setProperty("--pill-left", `${left}px`);
      layer.style.setProperty("--pill-right", `${right}px`);
    };
    place();
    const observer = new ResizeObserver(place);
    observer.observe(tabs);
    const ready = requestAnimationFrame(() => { layer.dataset.ready = ""; });
    return () => { observer.disconnect(); cancelAnimationFrame(ready); };
  }, [current]);

  // Keep the current tab in view, scrolling only the row (never the page).
  useEffect(() => {
    const scroller = row.current, tab = scroller?.querySelector<HTMLElement>(`[data-section="${current}"]`);
    if (!scroller || !tab) return;
    const inset = tab.parentElement!.offsetLeft;
    const left = inset + tab.offsetLeft - (scroller.clientWidth - tab.offsetWidth) / 2;
    scroller.scrollTo({ left: Math.max(0, left), behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }, [current]);

  const [first, ...rest] = personal.name.split(" ");
  return (
    <>
      <header id="mobile-nav" className="mobile-nav sticky top-0 z-[45] border-b border-cream-200 bg-cream-50/90 backdrop-blur-md lg:hidden">
        <div className="mobile-nav-top flex items-center justify-between gap-3 px-6 md:px-12" data-show-name={showName || undefined}>
          <span className="flex items-center gap-3">
            <button type="button" id="mobile-menu-button" onClick={() => setMenu(true)} aria-label="Open menu" aria-haspopup="dialog" aria-expanded={menu}
              className="mobile-nav-menu mobile-nav-chip relative"><span aria-hidden="true" /></button>
            <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} aria-label="Back to top"
              className="mobile-nav-name font-serif text-xl font-bold tracking-tight text-warm-900">
              {first} <em className="text-sage-600">{rest.join(" ")}</em>
            </button>
          </span>
          <button type="button" onClick={() => setResume(true)}
            className="mobile-nav-chip relative rounded-full bg-[#3a6b59] px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.15em] text-white">
            CV
          </button>
        </div>
        {/* Same name as the panel's list: only one of the two is displayed at any width. */}
        <nav aria-label="Page sections">
          <div ref={row} className="mobile-nav-tabs relative overflow-x-auto px-4 pb-3 pt-1 md:px-10">
            <div className="relative flex w-max gap-0.5">
              {portfolioSections.map(({ id, label }) => (
                <button key={id} type="button" data-section={id} aria-current={current === id ? "true" : undefined}
                  onClick={() => goTo(id)} className="mobile-nav-tab mobile-nav-chip relative">
                  {label}
                </button>
              ))}
              <div ref={pill} className="mobile-nav-pill" aria-hidden="true">
                {portfolioSections.map(({ id, label }) => <span key={id} className="mobile-nav-tab">{label}</span>)}
              </div>
            </div>
          </div>
        </nav>
      </header>
      <MobileDrawer open={menu} activeSection={current} onClose={closeMenu} onNavClick={goTo} />
      {resume && <ResumeModal onClose={() => setResume(false)} />}
    </>
  );
}
