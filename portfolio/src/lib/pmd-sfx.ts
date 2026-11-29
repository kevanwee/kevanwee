/**
 * Explorers of Sky's own menu sounds. The game plays them on the DS's PSG (square-wave) channels, so they
 * are note data, not recordings: scripts/decode-pmd-sfx.py reads them from pret/pmd-sky's se_sys bank into
 * src/data/pmd-sfx.json, and this plays the same notes with matching pulse waves and envelopes.
 */
import data from "@/data/pmd-sfx.json";

export type Sfx = keyof typeof data.sounds;
type Sound = (typeof data.sounds)[Sfx];

/** Overall loudness; the game's own velocity and expression shape each note under this. */
const MASTER = .09;

let context: AudioContext | null = null;
const waves = new Map<number, PeriodicWave>();

/** Browsers start audio suspended until a click or key press; call this from one. */
export function unlockSfx() {
  try {
    context ??= new AudioContext();
    if (context.state === "suspended") void context.resume();
  } catch { /* no Web Audio */ }
}

export function playSfx(kind: Sfx) {
  // Hover before any click: stay silent rather than create a context the browser will refuse.
  if (!context || context.state === "closed") return;
  // The first click unlocks and plays at once; the context may still be resuming.
  if (context.state === "suspended") { void context.resume().then(() => render(data.sounds[kind])); return; }
  render(data.sounds[kind]);
}

/** A PSG pulse wave with duty `eighths`/8, as a Fourier series. */
function pulse(ctx: AudioContext, eighths: number) {
  let wave = waves.get(eighths);
  if (!wave) {
    const harmonics = 48, real = new Float32Array(harmonics), imag = new Float32Array(harmonics), duty = eighths / 8;
    for (let n = 1; n < harmonics; n++) real[n] = (2 / (n * Math.PI)) * Math.sin(n * Math.PI * duty);
    wave = ctx.createPeriodicWave(real, imag, { disableNormalization: true });
    waves.set(eighths, wave);
  }
  return wave;
}

function render(sound: Sound) {
  if (!context) return;
  const ctx = context, now = ctx.currentTime + .005, wave = pulse(ctx, sound.duty);
  // DSE fine tune: 255 steps per semitone.
  const tune = sound.fine / 255;
  sound.notes.forEach((note, i) => {
    const start = now + note.start / 1000, end = start + note.length / 1000;
    // One PSG channel per sound: the next note cuts this one's release short.
    const next = sound.notes[i + 1], cut = next ? now + next.start / 1000 : Infinity;
    const stop = Math.min(end + sound.release / 1000, cut);
    const level = MASTER * (note.velocity / 127) * (sound.expression / 127) * (sound.sustain / 127);
    const osc = ctx.createOscillator(), gain = ctx.createGain();
    osc.setPeriodicWave(wave);
    osc.frequency.value = 440 * 2 ** ((note.midi + tune - 69) / 12);
    gain.gain.setValueAtTime(level, start);
    gain.gain.setValueAtTime(level, Math.min(end, stop));
    gain.gain.linearRampToValueAtTime(0, stop);
    osc.connect(gain).connect(ctx.destination);
    osc.start(start);
    osc.stop(stop + .01);
  });
}
