"use client";

import Image from "next/image";
import { useState, useEffect, useRef } from "react";
import { personal, portfolioSections } from "@/data";
import MusicPlayer from "@/components/MusicPlayer";
import ResumeModal from "@/components/ResumeModal";
import { EmailIcon, GitHubIcon, InstagramIcon, LinkedInIcon } from "@/components/social-icons";
import SshLauncher from "@/components/SshLauncher";
import { ENTERED_EVENT, OPEN_RECORD_EVENT } from "@/components/AdventureRecord";
import PokeballRow from "@/components/PokeballRow";
import dynamic from "next/dynamic";

/** The 3DS pop-up loads only when its button is pressed. */
const Console3DS = dynamic(() => import("@/components/console/Console3DS"), { ssr: false });

// The question both assistants open with, built from the same data as the page
const ASK = `Tell me about ${personal.fullName}: ${personal.title} at ${personal.institution} (${personal.tagline}). Read https://kevanwee.vercel.app and summarise the experience, projects and media appearances there.`;
const ASSISTANTS = [
  { name: "Claude", url: "https://claude.ai/new?q=" },
  { name: "ChatGPT", url: "https://chatgpt.com/?q=" },
];

const NAV_ITEMS = portfolioSections;

interface LeftPanelProps {
  activeSection: string;
  onNavClick: (id: string) => void;
}

export default function LeftPanel({ activeSection, onNavClick }: LeftPanelProps) {
  const [showResume, setShowResume] = useState(false);
  const [showConsole, setShowConsole] = useState(false);
  const [mounted, setMounted] = useState(false);

  // The entrance plays as the Adventure Record lifts off the page (or at once when it is skipped),
  // and again on each return from the record.
  useEffect(() => {
    let t = 0;
    const enter = () => { clearTimeout(t); t = window.setTimeout(() => setMounted(true), 60); };
    const leave = () => { clearTimeout(t); setMounted(false); };
    if (document.documentElement.dataset.record !== "open") enter();
    window.addEventListener(ENTERED_EVENT, enter);
    window.addEventListener(OPEN_RECORD_EVENT, leave);
    return () => { clearTimeout(t); window.removeEventListener(ENTERED_EVENT, enter); window.removeEventListener(OPEN_RECORD_EVENT, leave); };
  }, []);

  // On desktop the panel keeps one layout and scales with the window height, so it always fits
  // beside the page without its own scroll bar. Browser zoom changes the height too, so it
  // scales the same way instead of switching layouts.
  const frameRef = useRef<HTMLDivElement>(null);
  const asideRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const frame = frameRef.current!, aside = asideRef.current!;
    const desktop = matchMedia("(min-width: 1024px)");
    let raf = 0;
    const fit = () => {
      raf = 0;
      if (!desktop.matches) {
        aside.style.zoom = "";
        delete frame.dataset.fit;
        return;
      }
      const style = getComputedStyle(frame);
      const available = document.documentElement.clientHeight - (parseFloat(style.top) || 0) - 24
        - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
      aside.style.zoom = "1";
      const natural = aside.getBoundingClientRect().height;
      // Below 50% text gets too small; only then does the pinned panel scroll inside itself.
      const scale = Math.max(0.5, Math.min(1, available / natural));
      aside.style.zoom = String(Math.round(scale * 1000) / 1000);
      frame.dataset.fit = natural * scale > available + 1 ? "overflow" : "fit";
    };
    const schedule = () => { if (!raf) raf = requestAnimationFrame(fit); };
    fit();
    const observer = new ResizeObserver(schedule);
    for (const child of Array.from(aside.children)) observer.observe(child);
    addEventListener("resize", schedule);
    desktop.addEventListener("change", schedule);
    document.fonts?.ready.then(schedule);
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      removeEventListener("resize", schedule);
      desktop.removeEventListener("change", schedule);
    };
  }, []);

  const fadeUp = (delay: string): React.CSSProperties => ({
    opacity: mounted ? 1 : 0,
    transform: mounted ? "none" : "translateY(16px)",
    transition: `opacity 0.65s cubic-bezier(0.22,1,0.36,1) ${delay}, transform 0.65s cubic-bezier(0.22,1,0.36,1) ${delay}`,
  });

  return (
    <>
      <div className="portfolio-panel-frame" ref={frameRef}>
      <aside className="left-panel-zoom" ref={asideRef}>
        <div>
          <div style={fadeUp("0ms")}>
            <h1 className="font-serif text-[3.35rem] font-bold leading-[1.02] tracking-tight text-warm-900 xl:text-[3.75rem]">
              <span className="block">{personal.name.split(" ")[0]}</span>
              <span className="inline-flex items-end gap-1">
                <span className="italic text-sage-600">{personal.name.split(" ")[1]}</span>
                <span className="text-warm-200">.</span>
                <Image
                  src="/cloud-chibi.png"
                  alt=""
                  width={82}
                  height={84}
                  className="-ml-1.5 mb-1 h-[84px] w-auto select-none object-contain"
                  unoptimized
                />
              </span>
            </h1>
          </div>

          <p className="mt-3.5 text-xs font-semibold uppercase tracking-[0.18em] text-warm-500" style={fadeUp("80ms")}>
            {personal.title}
          </p>
          <p className="mt-1 text-[10px] font-medium tracking-[0.12em] text-warm-300" style={fadeUp("110ms")}>
            {personal.tagline}
          </p>

          <div className="mt-5" style={fadeUp("160ms")}>
            <PokeballRow />
          </div>

          <div className="intro-divider my-7 h-px w-12 bg-cream-200" style={fadeUp("210ms")} />

          <p className="portfolio-intro max-w-[238px] text-sm leading-7 text-warm-400" style={fadeUp("260ms")}>
            {personal.description}
          </p>

          <div className="portfolio-actions mt-5 flex items-center gap-2" style={fadeUp("330ms")}>
            <button
              onClick={() => setShowResume(true)}
              className="resume-launcher inline-flex items-center gap-1.5 rounded-full border border-cream-200 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-warm-400 transition-all duration-200 hover:border-sage-300 hover:text-sage-600"
              title="View my one-page resume or full academic and professional CV"
              aria-haspopup="dialog"
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"
                className="h-3.5 w-3.5" aria-hidden="true">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
                <polyline points="14 2 14 8 20 8" />
                <line x1="16" y1="13" x2="8" y2="13" />
                <line x1="16" y1="17" x2="8" y2="17" />
                <polyline points="10 9 9 9 8 9" />
              </svg>
              Resume / CV
            </button>
            <SshLauncher className="ssh-launcher inline-flex items-center gap-1.5 rounded-full border border-cream-200 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-warm-400 transition-all duration-200 hover:border-sage-300 hover:text-sage-600" />
            {/* The owner's own red X/Y 3DS XL (pixel art traced from their photo): opens the game pop-up. */}
            <button type="button" className="ds-launcher" onClick={() => setShowConsole(true)} aria-label="Play on Kevan's 3DS" title="Play">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/ds/cover-icon.png" alt="" width={72} height={42} />
            </button>
          </div>

          {/* Opens either assistant with a question about this portfolio already typed in */}
          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-warm-300" style={fadeUp("370ms")}>
            <span>Ask about me</span>
            {ASSISTANTS.map(({ name, url }) => (
              <a
                key={name}
                href={url + encodeURIComponent(ASK)}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-full border border-cream-200 px-2.5 py-1 font-medium text-warm-400 transition-all duration-200 hover:-translate-y-px hover:border-sage-300 hover:text-sage-600 focus-visible:border-sage-300 focus-visible:text-sage-600"
              >
                {name}
                <span aria-hidden="true">↗</span>
                <span className="sr-only"> (opens a new tab)</span>
              </a>
            ))}
          </div>

          <nav className="mt-10 hidden lg:block" aria-label="Page sections" style={fadeUp("410ms")}>
            <ul className="space-y-4">
              {NAV_ITEMS.map(({ id, label }) => {
                const active = activeSection === id;
                return (
                  <li key={id}>
                    <button
                      onClick={() => onNavClick(id)}
                      className={`group flex items-center gap-4 transition-all duration-200 ${
                        active ? "text-warm-900" : "text-warm-300 hover:text-warm-700"
                      }`}
                    >
                      <span
                        className={`block h-px flex-shrink-0 transition-all duration-300 ease-out ${
                          active
                            ? "w-14 bg-sage-500"
                            : "w-6 bg-warm-200 group-hover:w-10 group-hover:bg-warm-400"
                        }`}
                      />
                      <span
                        className={`text-[11px] font-semibold uppercase tracking-[0.2em] transition-colors duration-200 ${
                          active ? "text-warm-900" : ""
                        }`}
                      >
                        {label}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </nav>
        </div>

        <div className="portfolio-panel-footer pt-6" style={fadeUp("510ms")}>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={personal.linkedin}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="LinkedIn"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full text-warm-300 transition-all duration-200 hover:-translate-y-px hover:bg-cream-100 hover:text-sage-600"
            >
              <LinkedInIcon />
            </a>
            <a
              href={personal.github}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="GitHub"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full text-warm-300 transition-all duration-200 hover:-translate-y-px hover:bg-cream-100 hover:text-sage-600"
            >
              <GitHubIcon />
            </a>
            <a
              href={personal.instagram}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Instagram"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full text-warm-300 transition-all duration-200 hover:-translate-y-px hover:bg-cream-100 hover:text-sage-600"
            >
              <InstagramIcon />
            </a>
            <a
              href={`mailto:${personal.email}`}
              aria-label="Email"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full text-warm-300 transition-all duration-200 hover:-translate-y-px hover:bg-cream-100 hover:text-sage-600"
            >
              <EmailIcon />
            </a>

            <MusicPlayer />
          </div>

          <p className="mt-4 text-[11px] text-warm-200">
            © {new Date().getFullYear()} Kevan Wee · All rights reserved
          </p>
        </div>
      </aside>
      </div>

      {showResume && <ResumeModal onClose={() => setShowResume(false)} />}
      {showConsole && <Console3DS onClose={() => setShowConsole(false)} />}
    </>
  );
}
