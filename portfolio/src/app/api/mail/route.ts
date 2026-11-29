/**
 * The contact form's backend (components/MailForm.tsx): sends a visitor's letter to the owner's inbox
 * through Resend's HTTP API, with the visitor's address as Reply-To.
 *
 * Configure in Vercel (Project Settings → Environment Variables), never in code:
 *   RESEND_API_KEY  a Resend API key with sending access
 *   CONTACT_TO      the inbox that receives letters
 *   CONTACT_FROM    optional; defaults to Resend's shared sender, which only delivers to the Resend
 *                   account's own address until a domain is verified
 * Without RESEND_API_KEY and CONTACT_TO the route answers 503 and the form falls back to the
 * visitor's mail app.
 */
export const runtime = "nodejs";

const LIMITS = { name: 80, email: 200, subject: 140, message: 5000 };
const EMAIL = /^[^\s@<>()[\]\\,;:"]+@[^\s@<>()[\]\\,;:"]+\.[^\s@<>()[\]\\,;:"]{2,}$/;
/** Per-instance, best-effort: five letters per address per ten minutes. Serverless instances do not share it. */
const WINDOW_MS = 10 * 60 * 1000, PER_WINDOW = 5;
const recent = new Map<string, number[]>();

function limited(key: string) {
  const now = Date.now(), times = (recent.get(key) ?? []).filter(t => now - t < WINDOW_MS);
  times.push(now);
  recent.set(key, times);
  if (recent.size > 5000) recent.clear();
  return times.length > PER_WINDOW;
}

const clean = (value: unknown, max: number) => typeof value === "string" ? value.replace(/\r/g, "").trim().slice(0, max) : "";
/** Single-line fields (name, email, subject) never carry line breaks. */
const line = (value: unknown, max: number) => clean(value, max).replace(/\s+/g, " ");
const escape = (text: string) => text.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

export async function POST(request: Request) {
  const key = process.env.RESEND_API_KEY, to = process.env.CONTACT_TO;
  if (!key || !to) return Response.json({ error: "Mail is not set up yet." }, { status: 503 });

  let body: Record<string, unknown>;
  try { body = await request.json(); } catch { return Response.json({ error: "Invalid request." }, { status: 400 }); }
  // Honeypot: a field people never see. Bots that fill it get a quiet success and no email.
  if (clean(body.website, 200)) return Response.json({ ok: true });

  const name = line(body.name, LIMITS.name), email = line(body.email, LIMITS.email);
  const subject = line(body.subject, LIMITS.subject) || "A letter from your portfolio";
  const message = clean(body.message, LIMITS.message);
  if (!name || !EMAIL.test(email) || message.length < 2) {
    return Response.json({ error: "Please add your name, a valid email and a message." }, { status: 400 });
  }
  const ip = request.headers.get("x-forwarded-for")?.split(",")[0].trim() || "unknown";
  if (limited(ip) || limited(email.toLowerCase())) {
    return Response.json({ error: "That's a lot of mail at once. Please try again in a few minutes." }, { status: 429 });
  }

  const text = `${message}\n\n— ${name} <${email}>\nSent from the portfolio contact form.`;
  const html = `<p style="white-space:pre-wrap">${escape(message)}</p><p>— ${escape(name)} &lt;${escape(email)}&gt;<br><small>Sent from the portfolio contact form.</small></p>`;
  try {
    const response = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        from: process.env.CONTACT_FROM || "Portfolio mailbox <onboarding@resend.dev>",
        to: [to], reply_to: email, subject: `[Portfolio] ${subject}`, text, html,
      }),
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) {
      // Resend's reason goes to the server log (Vercel → Logs). Visitors get only its short code, which
      // names the failure (e.g. invalid_api_key, validation_error) without any addresses.
      const detail = await response.json().catch(() => ({})) as { name?: string; message?: string };
      console.error("Resend rejected the letter", response.status, detail.name, detail.message);
      return Response.json({ error: "The mail couldn't be delivered just now.", code: detail.name ?? `http_${response.status}` }, { status: 502 });
    }
    return Response.json({ ok: true });
  } catch (error) {
    console.error("Resend unreachable", error);
    return Response.json({ error: "The mail couldn't be delivered just now.", code: "unreachable" }, { status: 502 });
  }
}
