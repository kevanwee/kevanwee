"use client";

import { useEffect, useRef, useState } from "react";
import { personal, portfolioSections } from "@/data";
import ResumeModal from "@/components/ResumeModal";
import { REQUEST_RECORD_EVENT } from "@/components/AdventureRecord";

interface Props {
  activeSection: string;
  onNavClick: (id: string) => void;
}

/**
 * Phones and tablets (below lg): a header pinned to the top with the section chips, the current section
 * highlighted and kept in view as the page scrolls. The name joins once the panel's own heading has
 * scrolled away, so it never shows twice. Desktop keeps the left panel's navigation.
 */
export default function MobileNav({ activeSection, onNavClick }: Props) {
  const [showName, setShowName] = useState(false);
  const [resume, setResume] = useState(false);
  const chips = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const heading = document.querySelector(".left-panel-zoom h1");
    if (!heading) { setShowName(true); return; }
    const observer = new IntersectionObserver(([entry]) => setShowName(!entry.isIntersecting), { rootMargin: "-56px 0px 0px 0px" });
    observer.observe(heading);
    return () => observer.disconnect();
  }, []);

  // Keep the active chip in view, scrolling only the chip row (never the page).
  useEffect(() => {
    const row = chips.current, chip = row?.querySelector<HTMLElement>(`[data-section="${activeSection}"]`);
    if (!row || !chip) return;
    const left = chip.offsetLeft - (row.clientWidth - chip.offsetWidth) / 2;
    row.scrollTo({ left: Math.max(0, left), behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }, [activeSection]);

  const [first, ...rest] = personal.name.split(" ");
  return (
    <>
      <header id="mobile-nav" className="mobile-nav sticky top-0 z-[45] border-b border-cream-200 bg-cream-50/90 backdrop-blur-md lg:hidden">
        <div className="mobile-nav-top flex items-center justify-between gap-3 px-6 md:px-12" data-show-name={showName || undefined}>
          <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} aria-label="Back to top"
            className="mobile-nav-name font-serif text-xl font-bold tracking-tight text-warm-900">
            {first} <em className="text-sage-600">{rest.join(" ")}</em>
          </button>
          <span className="flex items-center gap-2">
            <button type="button" onClick={() => window.dispatchEvent(new Event(REQUEST_RECORD_EVENT))}
              aria-label="Back to the Adventure Record" className="mobile-nav-record mobile-nav-chip relative">◀</button>
            <button type="button" onClick={() => setResume(true)}
              className="mobile-nav-chip relative rounded-full bg-[#3a6b59] px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[0.15em] text-white">
              CV
            </button>
          </span>
        </div>
        {/* Same name as the panel's list: only one of the two is displayed at any width. */}
        <nav aria-label="Page sections">
          <div ref={chips} className="mobile-nav-chips flex gap-2 overflow-x-auto px-6 pb-3 pt-1 md:px-12">
            {portfolioSections.map(({ id, label }) => {
              const active = activeSection === id;
              return (
                <button key={id} type="button" data-section={id} aria-current={active ? "true" : undefined}
                  onClick={() => onNavClick(id)}
                  className={`mobile-nav-chip relative shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors duration-200 ${
                    active ? "border-warm-900 bg-warm-900 text-white" : "border-cream-200 bg-white/70 text-warm-500"}`}>
                  {label}
                </button>
              );
            })}
          </div>
        </nav>
      </header>
      {resume && <ResumeModal onClose={() => setResume(false)} />}
    </>
  );
}
