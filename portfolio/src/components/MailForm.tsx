"use client";

import { useEffect, useRef, useState } from "react";
import { personal } from "@/data";
import { playSfx } from "@/lib/pmd-sfx";
import "./rrt-window.css";

type Status = { kind: "idle" | "sending" | "sent" | "error"; text?: string };
/** Fired when a letter has actually been sent, so Pelipper can come and collect it (TeamBase.tsx). */
export const LETTER_SENT_EVENT = "team-base:letter-sent";
const FIELDS = [
  { id: "name", label: "Your name", type: "text", max: 80, auto: "name" },
  { id: "email", label: "Your email", type: "email", max: 200, auto: "email" },
  { id: "subject", label: "Subject", type: "text", max: 140, auto: "off" },
] as const;

/**
 * The mailbox's letter form, as a Red Rescue Team menu window. Letters go through /api/mail; when the
 * backend is not configured (503) the letter opens in the visitor's own mail app instead, pre-filled.
 */
export default function MailForm({ onClose }: { onClose: () => void }) {
  const [values, setValues] = useState({ name: "", email: "", subject: "", message: "", website: "" });
  const [focus, setFocus] = useState<string>("name");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => {
    first.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { playSfx("cancel"); onClose(); } };
    window.addEventListener("keydown", key);
    const overflow = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", key); document.documentElement.style.overflow = overflow; };
  }, [onClose]);

  const set = (id: keyof typeof values) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setValues(v => ({ ...v, [id]: e.target.value }));
  const enter = (id: string) => { if (id !== focus) playSfx("move"); setFocus(id); };

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (status.kind === "sending") return;
    playSfx("confirm");
    setStatus({ kind: "sending" });
    try {
      const response = await fetch("/api/mail", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(values) });
      if (response.status === 503) {
        // No backend yet: hand the letter to the visitor's mail app, already written.
        const body = `${values.message}\n\n— ${values.name}${values.email ? ` <${values.email}>` : ""}`;
        location.href = `mailto:${personal.email}?subject=${encodeURIComponent(values.subject || "A letter from your portfolio")}&body=${encodeURIComponent(body)}`;
        setStatus({ kind: "sent", text: "Your letter is ready in your mail app. Send it from there!" });
        return;
      }
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(`${result.error || "The letter couldn't be sent."}${result.code ? ` (${result.code})` : ""}`);
      window.dispatchEvent(new Event(LETTER_SENT_EVENT));
      setStatus({ kind: "sent", text: `Your letter is on its way! ${personal.name.split(" ")[0]} will write back to ${values.email}.` });
    } catch (error) {
      playSfx("cancel");
      setStatus({ kind: "error", text: error instanceof Error ? error.message : "The letter couldn't be sent." });
    }
  };

  return (
    <div className="rrt-overlay" role="dialog" aria-modal="true" aria-labelledby="mail-title" onPointerDown={e => { if (e.target === e.currentTarget) { playSfx("cancel"); onClose(); } }}>
      <div className="rrt-window rrt-mail">
        <h2 id="mail-title" className="rrt-title">Mail <span>to {personal.name}</span></h2>
        {status.kind === "sent" ? (
          <div className="rrt-done">
            <p aria-live="polite">{status.text}</p>
            <button type="button" className="rrt-button" data-active onClick={() => { playSfx("confirm"); onClose(); }} autoFocus>OK</button>
          </div>
        ) : (
          <form onSubmit={send} noValidate={false}>
            {FIELDS.map((field, i) => (
              <label key={field.id} className="rrt-field" data-active={focus === field.id || undefined}>
                <span>{field.label}</span>
                <input ref={i === 0 ? first : undefined} type={field.type} required={field.id !== "subject"} maxLength={field.max}
                  autoComplete={field.auto} value={values[field.id]} onChange={set(field.id)} onFocus={() => enter(field.id)} />
              </label>
            ))}
            <label className="rrt-field rrt-field-message" data-active={focus === "message" || undefined}>
              <span>Message</span>
              <textarea required minLength={2} maxLength={5000} rows={5} value={values.message} onChange={set("message")} onFocus={() => enter("message")} />
            </label>
            {/* Honeypot: hidden from people and assistive tech; bots fill it in. */}
            <input className="rrt-honeypot" tabIndex={-1} autoComplete="off" aria-hidden="true" value={values.website} onChange={set("website")} />
            {status.kind === "error" && <p className="rrt-error" role="alert">{status.text}</p>}
            <div className="rrt-actions">
              <button type="submit" className="rrt-button" data-active={focus === "send" || undefined} onFocus={() => enter("send")}
                onPointerEnter={() => enter("send")} disabled={status.kind === "sending"}>
                {status.kind === "sending" ? "Sending…" : "Send"}
              </button>
              <button type="button" className="rrt-button" data-active={focus === "cancel" || undefined} onFocus={() => enter("cancel")}
                onPointerEnter={() => enter("cancel")} onClick={() => { playSfx("cancel"); onClose(); }}>Cancel</button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
