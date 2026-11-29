/**
 * Menu sounds for the Adventure Record, synthesised in the browser in the style of the Mystery Dungeon
 * menus (short square-wave blips). No game audio ships with the site. To use ripped sounds instead,
 * put them in public/sfx/ and list them in FILES; a listed file replaces its synthesised blip.
 */
export type Sfx = "move" | "confirm" | "cancel";

const FILES: Partial<Record<Sfx, string>> = {};
/** Notes per sound: [frequency Hz, start s, length s]. */
const NOTES: Record<Sfx, [number, number, number][]> = {
  move: [[1568, 0, .035]],
  confirm: [[1319, 0, .045], [1976, .05, .07]],
  cancel: [[988, 0, .045], [659, .05, .07]],
};
const VOLUME = .045;

let context: AudioContext | null = null;
const clips = new Map<Sfx, HTMLAudioElement>();

/** Browsers start audio suspended until a click or key press; call this from one. */
export function unlockSfx() {
  try {
    context ??= new AudioContext();
    if (context.state === "suspended") void context.resume();
  } catch { /* no Web Audio */ }
}

export function playSfx(kind: Sfx) {
  const file = FILES[kind];
  if (file) {
    let clip = clips.get(kind);
    if (!clip) { clip = new Audio(file); clip.volume = .5; clips.set(kind, clip); }
    clip.currentTime = 0;
    void clip.play().catch(() => { /* not yet allowed */ });
    return;
  }
  // Hover before any click: stay silent rather than create a context the browser will refuse.
  if (!context || context.state === "closed") return;
  // The first click unlocks and plays at once; the context may still be resuming.
  if (context.state === "suspended") { void context.resume().then(() => blip(kind)); return; }
  blip(kind);
}

function blip(kind: Sfx) {
  if (!context) return;
  const now = context.currentTime;
  for (const [frequency, start, length] of NOTES[kind]) {
    const osc = context.createOscillator(), gain = context.createGain();
    osc.type = "square";
    osc.frequency.value = frequency;
    gain.gain.setValueAtTime(VOLUME, now + start);
    gain.gain.exponentialRampToValueAtTime(.0001, now + start + length);
    osc.connect(gain).connect(context.destination);
    osc.start(now + start);
    osc.stop(now + start + length + .01);
  }
}
