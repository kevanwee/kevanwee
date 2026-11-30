import ui from "@/data/gen3-ui.json";

/* Gen 3 text and windows on a 240x160 canvas, from pokeemerald's own art (scripts/worlds/export-gen3-ui.py):
   the Latin fonts with their glyph widths, the field dialogue box and the standard window frame. */
export type Font = "normal" | "small" | "narrow";
export type Rgb = readonly [number, number, number];
/** Text colour pairs (glyph, shadow) from the palettes the game prints with. */
export const INK = {
  dark: [98, 98, 98], light: [213, 213, 205],                 // std_menu.pal 2/3: windows and the message box
  partyFg: [255, 255, 255], partyShadow: [115, 115, 115],     // party_menu bg.png bank 3: LIGHT_GRAY on DARK_GRAY
  bagFg: [0, 0, 0], bagShadow: [213, 213, 205], bagTan: [189, 156, 90], // menu_female.pal bank 1: list, description, pocket name
  red: [230, 8, 8], redShadow: [255, 189, 115], male: [65, 205, 255], female: [255, 156, 148],
} as const;
const SHEET: Record<Font, string> = { normal: "/rustboro/ui/latin_normal.png", small: "/rustboro/ui/latin_small.png", narrow: "/rustboro/ui/latin_narrow.png" };
const UNKNOWN = ui.charmap["?"];
/** The charmap, plus stand-ins for characters the game has no glyph for ('$' is the string terminator). */
const CHARMAP: Record<string, number> = { ...ui.charmap, "$": UNKNOWN, "▼": 0x7a, '"': 0xb1, "–": 0xae, "—": 0xae, "|": 0xba, "·": 0xaf, "←": 0x7b, "→": 0x7c };

const load = (src: string) => Object.assign(new Image(), { src });
const glyphs = { normal: load(SHEET.normal), small: load(SHEET.small), narrow: load(SHEET.narrow) };
export const art = {
  dialog: load("/rustboro/ui/dialog.png"), frame: load("/rustboro/ui/frame.png"),
  party: load("/rustboro/ui/party.png"), mainSel: load("/rustboro/ui/party-main-sel.png"), wideSel: load("/rustboro/ui/party-wide-sel.png"),
  mainSwitch: load("/rustboro/ui/party-main-switch.png"), wideSwitch: load("/rustboro/ui/party-wide-switch.png"),
  cancelSel: load("/rustboro/ui/cancel-sel.png"), pokeball: load("/rustboro/ui/pokeball.png"),
  bag: load("/rustboro/ui/bag.png"), bagSprite: load("/rustboro/ui/bag-sprite.png"), items: load("/rustboro/ui/items.png"),
  icons: Object.fromEntries(ui.party.map(m => [m, load(`/rustboro/ui/icon-${m}.png`)])) as Record<string, HTMLImageElement>,
  fronts: Object.fromEntries(ui.party.map(m => [m, load(`/rustboro/ui/front-${m}.png`)])) as Record<string, HTMLImageElement>,
  types: Object.fromEntries(ui.types.map(t => [t, load(`/rustboro/ui/type-${t}.png`)])) as Record<string, HTMLImageElement>,
  summaryInfo: load("/rustboro/ui/summary-info.png"), summarySkills: load("/rustboro/ui/summary-skills.png"),
  ribbons: load("/rustboro/ui/ribbons.png"),
  popups: Object.fromEntries(Object.entries(ui.popups).map(([k, v]) => [k, load(v.src)])) as Record<string, HTMLImageElement>,
};
export const ITEM_INDEX = Object.fromEntries(ui.items.map((n, i) => [n, i])) as Record<string, number>;

/** The font sheets recoloured per colour pair (glyph black -> fg, shadow grey -> shadow), cached. */
const tinted = new Map<string, HTMLCanvasElement>();
function sheet(font: Font, fg: Rgb, shadow: Rgb) {
  const key = `${font}${fg}${shadow}`;
  let c = tinted.get(key);
  if (c) return c;
  const img = glyphs[font];
  if (!img.complete || !img.naturalWidth) return null;
  c = document.createElement("canvas"); c.width = img.naturalWidth; c.height = img.naturalHeight;
  const ctx = c.getContext("2d")!; ctx.drawImage(img, 0, 0);
  const data = ctx.getImageData(0, 0, c.width, c.height);
  for (let i = 0; i < data.data.length; i += 4) {
    if (!data.data[i + 3]) continue;
    const col = data.data[i] < 64 ? fg : shadow;
    data.data[i] = col[0]; data.data[i + 1] = col[1]; data.data[i + 2] = col[2];
  }
  ctx.putImageData(data, 0, 0); tinted.set(key, c);
  return c;
}

const code = (ch: string) => CHARMAP[ch] ?? CHARMAP[ch.toUpperCase()] ?? UNKNOWN;
/** Width in pixels, as the game measures it (glyph widths, no kerning). */
export function measure(text: string, font: Font = "normal") {
  let w = 0; for (const ch of text) w += ui.widths[font][code(ch)] ?? 6; return w;
}
export function drawText(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, fg: Rgb = INK.dark, shadow: Rgb = INK.light, font: Font = "normal") {
  const s = sheet(font, fg, shadow);
  if (!s) return;
  for (const ch of text) {
    const c = code(ch), w = ui.widths[font][c] ?? 6;
    ctx.drawImage(s, (c % 16) * 16, Math.floor(c / 16) * 16, 16, 16, x, y, 16, 16);
    x += w;
  }
}
/** Greedy word wrap to `width` pixels. */
export function wrap(text: string, width: number, font: Font = "normal") {
  const lines: string[] = []; let line = "";
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const next = line ? `${line} ${word}` : word;
    if (measure(next, font) <= width || !line) line = next; else { lines.push(line); line = word; }
  }
  if (line) lines.push(line);
  return lines;
}
/** Text to dialogue pages of two lines (the field text box holds two). */
export function pages(text: string | string[], width = 208) {
  const out: string[][] = [];
  for (const para of Array.isArray(text) ? text : [text]) {
    const lines = wrap(para, width);
    for (let i = 0; i < lines.length; i += 2) out.push(lines.slice(i, i + 2));
  }
  return out;
}
/** Emerald's map name pop-up (map_name_popup.c): slides in from 40px up at 2px a frame, holds 120 frames, slides
 *  out. The name is centred in the 80px window in the narrow font. `t` counts frames since it appeared. */
export function drawPopup(ctx: CanvasRenderingContext2D, theme: string, name: string, t: number) {
  const img = art.popups[theme] ?? art.popups.stone, colours = (ui.popups as Record<string, { fg: number[]; shadow: number[] }>)[theme] ?? ui.popups.stone;
  const off = t < 20 ? 40 - 2 * t : t < 140 ? 0 : Math.min(40, 2 * (t - 140));
  if (img.complete) ctx.drawImage(img, 0, -off);
  drawText(ctx, name, 8 + Math.floor((80 - measure(name, "narrow")) / 2), 8 + 3 - off, colours.fg as unknown as Rgb, colours.shadow as unknown as Rgb, "narrow");
}
/** A field message box with up to two lines; `more` shows the blinking down arrow. */
export function drawDialog(ctx: CanvasRenderingContext2D, lines: string[], more: boolean, tick: number) {
  if (art.dialog.complete) ctx.drawImage(art.dialog, 0, 112);
  lines.forEach((l, i) => drawText(ctx, l, 16, 121 + i * 16));
  if (more && Math.floor(tick / 16) % 2 === 0) drawText(ctx, "▼", 220, 137, INK.red, INK.redShadow);
}
/** A standard window (frame 1) around a white area at x,y of w x h pixels. */
export function drawWindow(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number) {
  const f = art.frame;
  if (f.complete) {
    const t = (sx: number, sy: number, dx: number, dy: number, dw = 8, dh = 8) => ctx.drawImage(f, sx * 8, sy * 8, 8, 8, dx, dy, dw, dh);
    t(0, 0, x - 8, y - 8); t(1, 0, x, y - 8, w); t(2, 0, x + w, y - 8);
    t(0, 1, x - 8, y, 8, h); t(2, 1, x + w, y, 8, h);
    t(0, 2, x - 8, y + h); t(1, 2, x, y + h, w); t(2, 2, x + w, y + h);
  }
  ctx.fillStyle = "#fff"; ctx.fillRect(x, y, w, h);
}
/** A vertical list in a standard window with the ▶ cursor (Start menu, YES/NO-style choices). */
export function drawMenu(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, items: string[], cursor: number) {
  drawWindow(ctx, x, y, w, items.length * 16);
  items.forEach((label, i) => {
    if (i === cursor) drawText(ctx, "▶", x, y + i * 16 + 1);
    drawText(ctx, label, x + 8, y + i * 16 + 1);
  });
}
