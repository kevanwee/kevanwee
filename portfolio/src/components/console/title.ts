import extras from "@/data/extras.json";

/* Pokémon Sapphire's title screen (pret/pokeruby title_screen.c, layers by scripts/worlds/export-extras.py):
   fade in from white, the logo with three shines (the last two flashing the backdrop), the logo sliding up while the
   SAPPHIRE VERSION banner drops in, then Kyogre with its markings glowing red, the bubbling water washing over it
   (additive, scrolling up, waving per scanline), PRESS START blinking and the copyright line. */
type Layer = { id: string; src?: string; x?: number; y?: number; blink?: number };
const L = Object.fromEntries((extras.title.layers as Layer[]).map(l => [l.id, l])) as Record<string, Layer>;
const WAVE = (extras.title.layers as unknown as { id: string; wave?: { table: number[] } }[]).find(l => l.id === "water")!.wave!.table;
const FADE = 17, PHASE1 = 256, PHASE2 = 144;
/** Frame at which the full title screen is up (after the intro). */
export const TITLE_READY = FADE + PHASE1 + PHASE2;
const SHINES = [0, 96, 192];   // phase-1 frames when a shine starts; the last two flash the backdrop
const SHINE_FRAMES = 68;

type Img = (src: string) => HTMLImageElement;
let scratch: HTMLCanvasElement | null = null;

export function drawTitle(ctx: CanvasRenderingContext2D, t: number, img: Img, ready: (i: HTMLImageElement) => boolean) {
  const at = (id: string) => { const l = L[id]; const i = img(l.src!); return ready(i) ? i : null; };
  const p1 = t - FADE, p2 = t - FADE - PHASE1, final = t >= TITLE_READY;
  // Backdrop: black, flashing grey during the second and third shines.
  let grey = 0;
  for (const [k, start] of SHINES.entries()) {
    const f = p1 - start;
    if (k > 0 && f >= 0 && f < SHINE_FRAMES) { const centre = -32 + f * 4; grey = centre < 120 ? Math.min(31, f * 2) : Math.max(0, 31 - (f - 38) * 2); }
  }
  const g = Math.round(grey / 31 * 160);
  ctx.fillStyle = `rgb(${g},${g},${g})`; ctx.fillRect(0, 0, 240, 160);

  if (final) {
    const kyogre = at("kyogre"), marks = at("kyogre-markings"), water = at("water");
    if (kyogre) ctx.drawImage(kyogre, 0, 0);
    if (marks) {  // UpdateLegendaryMarkingColor: black -> red over 128 frames and back
      const f = Math.floor(t / 4) & 63, level = f < 32 ? f : 63 - f;
      ctx.globalAlpha = level / 31; ctx.drawImage(marks, 0, 0); ctx.globalAlpha = 1;
    }
    if (water) {  // additive at 15/16, scrolling up half a pixel a frame, each scanline waved sideways
      ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 15 / 16;
      const sy = Math.floor(t * 0.5);
      for (let y = 0; y < 160; y++) {
        const row = (y + sy) % 256, dx = WAVE[(y + Math.floor(t)) % WAVE.length];
        ctx.drawImage(water, 0, row, 256, 1, -dx, y, 256, 1);
        if (dx > 0) ctx.drawImage(water, 0, row, 256, 1, 256 - dx, y, 256, 1);
      }
      ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    }
  }

  // The logo: low during phase 1, sliding up in phase 2.
  const logo = at("logo");
  const logoY = p2 < 0 ? 36 : Math.max(3, 35 - p2 * 0.5);
  if (logo && p1 >= 0) {
    ctx.drawImage(logo, L.logo.x!, Math.round(logoY));
    // Shines: a diagonal band moving right 4px a frame, brightening the logo inside it.
    for (const start of SHINES) {
      const f = p1 - start;
      if (f < 0 || f >= SHINE_FRAMES || p2 >= 0) continue;
      const shine = img(extras.title.intro.shine.src), bright = img(extras.title.intro.shine.bright);
      if (!ready(shine) || !ready(bright)) continue;
      scratch ??= Object.assign(document.createElement("canvas"), { width: 240, height: 160 });
      const s = scratch.getContext("2d")!;
      s.clearRect(0, 0, 240, 160); s.globalCompositeOperation = "source-over";
      s.drawImage(shine, -32 + f * 4 - 32, 36);
      s.globalCompositeOperation = "source-in"; s.drawImage(bright, L.logo.x!, Math.round(logoY));
      ctx.drawImage(scratch, 0, 0);
    }
  }
  // The banner: appears 25 frames into phase 2, dropping from y 10 to 50 and fading in over 64 frames.
  const version = at("version");
  if (version && p2 >= 25) {
    const f = p2 - 25;
    ctx.globalAlpha = Math.min(1, f / 64); ctx.drawImage(version, L.version.x!, Math.min(50, 10 + f)); ctx.globalAlpha = 1;
  }
  if (final) {
    const press = at("press-start"), copy = at("copyright");
    if (press && Math.floor((t - TITLE_READY) / 16) % 2 === 1) ctx.drawImage(press, L["press-start"].x!, L["press-start"].y!);
    if (copy) ctx.drawImage(copy, L.copyright.x!, L.copyright.y!);
  }
  // Fade in from white.
  if (t < FADE) { ctx.fillStyle = `rgba(255,255,255,${1 - t / FADE})`; ctx.fillRect(0, 0, 240, 160); }
}
