import music from "@/data/rustboro-music.json";

/* Area music for the Sapphire cartridge: pokeemerald's songs rendered from the decomp's MIDI and instrument samples
   (scripts/worlds/export-music.py). Each song loops seamlessly between its loop points; changing area fades one
   song out and the next in. Muting is remembered per browser. */
type Song = keyof typeof music.songs;
const MUTE_KEY = "kevan-3ds-music-muted";
const VOLUME = 0.45, FADE = 0.4;

let ctx: AudioContext | null = null;
let current: { song: string; source: AudioBufferSourceNode; gain: GainNode } | null = null;
let wanted: string | null = null;
const buffers = new Map<string, Promise<AudioBuffer>>();

export function isMuted() {
  try { return localStorage.getItem(MUTE_KEY) === "1"; } catch { return false; }
}
export function setMuted(muted: boolean) {
  try { localStorage.setItem(MUTE_KEY, muted ? "1" : "0"); } catch { /* ignore */ }
  const song = wanted;
  stop();
  if (!muted && song) play(song);
  else wanted = song;
}

function buffer(song: Song) {
  let b = buffers.get(song);
  if (!b) {
    ctx ??= new AudioContext();
    const audio = ctx;
    b = fetch(music.songs[song].src).then(r => r.arrayBuffer()).then(data => audio.decodeAudioData(data));
    buffers.set(song, b);
  }
  return b;
}

/** The song for a map (town, a building's section, or none for rooms without one). */
export function songFor(map: string): string | null {
  return (music.maps as Record<string, string>)[map] ?? null;
}

/** Play a song (null for silence), crossfading from whatever is playing. */
export function play(song: string | null) {
  wanted = song;
  if (current?.song === song) return;
  if (current) {
    const old = current; current = null;
    old.gain.gain.setTargetAtTime(0, old.gain.context.currentTime, FADE / 3);
    window.setTimeout(() => { try { old.source.stop(); } catch { /* already stopped */ } }, FADE * 1000 + 50);
  }
  if (!song || isMuted() || !(song in music.songs)) return;
  buffer(song as Song).then(data => {
    if (wanted !== song || current?.song === song || !ctx) return;
    if (ctx.state === "suspended") void ctx.resume();
    const info = music.songs[song as Song];
    const source = ctx.createBufferSource(), gain = ctx.createGain();
    source.buffer = data; source.loop = true; source.loopStart = info.loopStart; source.loopEnd = info.loopEnd;
    gain.gain.value = 0; gain.gain.setTargetAtTime(VOLUME, ctx.currentTime, FADE / 3);
    source.connect(gain).connect(ctx.destination);
    source.start();
    current = { song, source, gain };
  }).catch(() => { /* audio unavailable: stay silent */ });
}

export function stop() {
  play(null);
  wanted = null;
}
