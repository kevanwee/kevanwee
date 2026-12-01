"""Gen 3 battle screen for the legendary encounters (backgrounds, text box, healthboxes, Poké Balls, battle
transitions, back sprites), decoded from pokeemerald at a pinned revision, plus timings and trajectories simulated
from the decomp's own fixed-point code so the web game can replay them frame for frame (60 fps, 1 frame = 1/59.73 s).

Composed the way the game composes them:
- battle backgrounds: graphics/battle_environment/<env>/tiles.png drawn through map.bin with palette.pal loaded at
  BG palette 2 (battle_bg.c DrawMainBattleBackground / sBattleEnvironmentTable). The ground "bases" are part of
  that tilemap (no separate sprite); the intro slides the top half (y < 80) and bottom half separately.
  The entry layer (anim_tiles.png + anim_map.bin on BG1, DrawBattleEntryBackground) is exported separately;
- text box: graphics/battle_interface/textbox.png through textbox_map.bin (three 32x20 screens: message, action
  menu, move menu) with textbox_0/1.pal, windows from battle_bg.c sStandardBattleWindowTemplates and text colours
  from battle_message.c sTextOnWindowsInfo_Normal;
- healthboxes: healthbox_singles_{opponent,player}.png with the ball_status_bar palette (TAG_HEALTHBOX_PAL), the
  HP/EXP bar tiles (hpbar.png, hpbar_anim.png, expbar.png) with the ball_display palette (TAG_HEALTHBAR_PAL),
  placed as battle_interface.c places them;
- Poké Balls (graphics/balls) and their open particles (particles.png + circle_impact palette);
- battle transitions' art (graphics/battle_transitions) in every palette step the transition cycles through;
- player back sprites (pokeemerald-expansion, which has later species in Gen 3 style), shiny where noted.
Outputs: public/rustboro/battle/*, src/data/battle.json (small), public/rustboro/battle/paths.json (per-frame
trajectories) and public/rustboro/battle/sources.json (url + sha256 of everything read).
Run: python scripts/worlds/export-battle.py [--mock <dir>] (the mock frames are for eyeballing only).
"""
import importlib.util, json, re, struct, sys
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('gen3_ui', HERE / 'export-gen3-ui.py')
ui = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ui)
get, BASE, EXPANSION, tiles_of = ui.get, ui.BASE, ui.EXPANSION, ui.tiles_of

PORTFOLIO = ui.PORTFOLIO
OUT = PORTFOLIO / 'public/rustboro/battle'
DATA = PORTFOLIO / 'src/data/battle.json'
URL = '/rustboro/battle/'
W, H = 240, 160
FPS = 59.7275

BACK = [('diancie', False), ('yveltal', True), ('ceruledge', True), ('greninja', True), ('dragonite', True), ('fuecoco', True)]
# backPicYOffset from the expansion's src/data/pokemon/species_info/gen_*_families.h (non-GBA-style graphics).
BACK_Y = {}


# ---------------------------------------------------------------------------------------------------------- helpers

def jasc(path, base=BASE):
    v = get(path, base).read_text(encoding='utf-8').split()
    return [tuple(int(c) for c in v[3 + i * 3:6 + i * 3]) for i in range(int(v[2]))]


def png_pal(img):
    p = img.getpalette() or []
    return [tuple(p[i:i + 3]) for i in range(0, len(p), 3)]


def gray_tiles(img):
    """Tiles of a greyscale tile sheet (gbagfx maps grey 17*k to colour index k)."""
    return [[v // 17 for v in t] for t in tiles_of(img)]


def tilemap(path, base=BASE):
    raw = get(path, base).read_bytes()
    return list(struct.unpack(f'<{len(raw) // 2}H', raw))


def entry(tm, x, y, width_tiles):
    """Tilemap entry at tile (x, y) in a GBA text BG whose map is width_tiles wide (32x32 screen blocks)."""
    if width_tiles == 64:
        return tm[(x // 32) * 1024 + y * 32 + (x % 32)]
    return tm[y * 32 + x]


def draw_map(canvas, tiles, tm, pal_of, cols, rows, width_tiles=32, x0=0, y0=0, dx=0, dy=0, opaque0=False):
    """Draw tile columns x0.. and rows y0.. of a tilemap at canvas pixel (dx, dy). pal_of(n) -> 16 colours or None."""
    px = canvas.load()
    for ty in range(rows):
        for tx in range(cols):
            e = entry(tm, x0 + tx, y0 + ty, width_tiles)
            t, pal = e & 0x3FF, pal_of(e >> 12)
            if pal is None or t >= len(tiles):
                continue
            hf, vf = e & 0x400, e & 0x800
            tile = tiles[t]
            for i, c in enumerate(tile):
                c &= 15
                if c == 0 and not opaque0:
                    continue
                x, y = i % 8, i // 8
                if hf: x = 7 - x
                if vf: y = 7 - y
                X, Y = dx + tx * 8 + x, dy + ty * 8 + y
                if 0 <= X < canvas.width and 0 <= Y < canvas.height:
                    px[X, Y] = (*pal[c], 255)


def indexed_rgba(img, pal, transparent0=True):
    out = Image.new('RGBA', img.size, (0, 0, 0, 0)); src, dst = img.load(), out.load()
    for y in range(img.height):
        for x in range(img.width):
            c = src[x, y] & 15 if img.mode == 'P' else src[x, y] // 17
            if c or not transparent0:
                dst[x, y] = (*pal[c], 255)
    return out


def save(img, name):
    img.save(OUT / name, optimize=True)
    return URL + name


def rgb_hex(c):
    return '#%02x%02x%02x' % tuple(c)


def gba(r, g, b):
    """RGB(r,g,b) 5-bit components -> 8-bit, as the .pal files store them (v * 255 / 31)."""
    return tuple(v * 255 // 31 for v in (r, g, b))


# --------------------------------------------------------------------------------------------- fixed-point helpers

SINE = []


def load_sine():
    src = get('src/trig.c').read_text(encoding='utf-8')
    body = src[src.index('gSineTable[] ='):]; body = body[body.index('{') + 1:body.index('};')]
    for v in re.findall(r'Q_8_8\((-?[\d.]+)\)', body):
        SINE.append(int(float(v) * 256))


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def Sin(i, a):  # trig.c Sin: (amplitude * gSineTable[index]) >> 8
    return (a * SINE[i]) >> 8


def Cos(i, a):
    return (a * SINE[i + 64]) >> 8


class Spr:
    """The bits of a gflib Sprite these callbacks touch: position, offset, data[0..7]."""
    def __init__(self, x, y):
        self.x, self.y, self.x2, self.y2 = x, y, 0, 0
        self.d = [0] * 8

    def pos(self):
        return [self.x + self.x2, self.y + self.y2]


def init_arc(s, duration, tx, ty, amplitude):
    """battle_anim_mons.c InitAnimArcTranslation (+ InitAnimLinearTranslation)."""
    d = s.d
    d[0], d[1], d[2], d[3], d[4], d[5] = duration, s.x, tx, s.y, ty, amplitude
    x, y = d[2] - d[1], d[4] - d[3]
    xd, yd = ((abs(x) << 8) & 0xFFFF) // d[0], ((abs(y) << 8) & 0xFFFF) // d[0]
    xd = xd | 1 if x < 0 else xd & ~1
    yd = yd | 1 if y < 0 else yd & ~1
    d[1], d[2], d[3], d[4] = xd, yd, 0, 0
    d[6], d[7] = 0x8000 // d[0], 0


def translate_linear(s):
    """battle_anim_mons.c AnimTranslateLinear. Returns True when finished."""
    d = s.d
    if not d[0]:
        return True
    x, y = (d[3] + d[1]) & 0xFFFF, (d[4] + d[2]) & 0xFFFF
    s.x2 = -(x >> 8) if d[1] & 1 else x >> 8
    s.y2 = -(y >> 8) if d[2] & 1 else y >> 8
    d[3], d[4] = s16(x), s16(y)
    d[0] -= 1
    return False


def arc_step(s):
    """battle_anim_mons.c TranslateAnimHorizontalArc."""
    if translate_linear(s):
        return True
    s.d[7] = s16(s.d[7] + s.d[6])
    s.y2 += Sin((s.d[7] >> 8) & 0xFF, s.d[5])
    return False


# -------------------------------------------------------------------------------------------------------- fonts

class Font:
    def __init__(self, name, widths_symbol):
        self.img = Image.open(get(f'graphics/fonts/{name}.png')); self.px = self.img.load()
        text = get('src/fonts.c').read_text(encoding='utf-8')
        body = text[text.index(widths_symbol):]; body = body[body.index('{') + 1:body.index('}')]
        self.widths = [int(v) for v in re.findall(r'\d+', body)]

    def glyph_px(self, g, x, y):
        # .latfont sheets: glyph g is a 16x16 cell, 16 cells per row (index 1 = text, 2 = shadow, 3 = background).
        return self.px[(g % 16) * 16 + x, (g // 16) * 16 + y]

    def draw(self, canvas, codes, x, y, fg, shadow, bg=None, height=16):
        px = canvas.load()
        for g in codes:
            if isinstance(g, tuple):  # colour change
                fg = g[0]; continue
            w = self.widths[g]
            for gy in range(height):
                for gx in range(w):
                    c = self.glyph_px(g, gx, gy)
                    col = fg if c == 1 else shadow if c == 2 else bg
                    X, Y = x + gx, y + gy
                    if col is not None and 0 <= X < canvas.width and 0 <= Y < canvas.height:
                        px[X, Y] = (*col, 255)
            x += w
        return x


CHARMAP = {}


def encode(s):
    return [CHARMAP[c] for c in s]


# ------------------------------------------------------------------------------------------------- 1. backgrounds

ENVIRONMENTS = [  # BATTLE_ENVIRONMENT_* in order, graphics dir, palette (battle_bg.c sBattleEnvironmentTable)
    ('grass', 'tall_grass', 'tall_grass/palette.pal', 'BattleIntroSlide1'),
    ('long_grass', 'long_grass', 'long_grass/palette.pal', 'BattleIntroSlide1'),
    ('sand', 'sand', 'sand/palette.pal', 'BattleIntroSlide2'),
    ('underwater', 'underwater', 'underwater/palette.pal', 'BattleIntroSlide2'),
    ('water', 'water', 'water/palette.pal', 'BattleIntroSlide2'),
    ('pond', 'pond_water', 'pond_water/palette.pal', 'BattleIntroSlide1'),
    ('mountain', 'rock', 'rock/palette.pal', 'BattleIntroSlide1'),
    ('cave', 'cave', 'cave/palette.pal', 'BattleIntroSlide1'),
    ('building', 'building', 'building/palette.pal', 'BattleIntroSlide3'),
    ('plain', 'building', 'plain/palette.pal', 'BattleIntroSlide3'),
]
# DrawMainBattleBackground's BATTLE_TYPE_GROUDON / KYOGRE / RAYQUAZA branches, and DrawBattleEntryBackground's.
SPECIAL = [
    ('groudon', 'cave', 'cave/groudon.pal', 'cave'),
    ('kyogre', 'water', 'water/kyogre.pal', 'underwater'),
    ('rayquaza', 'sky', 'sky/palette.pal', 'sky'),
]


def env_images(tiles_dir, pal_path, entry_dir):
    G = 'graphics/battle_environment/'
    pal = jasc(G + pal_path); banks = [pal[i * 16:i * 16 + 16] for i in range(3)]
    pal_of = lambda n: banks[n - 2] if 2 <= n <= 4 else None  # loaded at BG_PLTT_ID(2), 3 palettes
    tiles = tiles_of(Image.open(get(G + tiles_dir + '/tiles.png')))
    bg = Image.new('RGBA', (W, H), (0, 0, 0, 255))  # backdrop: BG palette 0 colour 0 (textbox_0.pal[0], black)
    draw_map(bg, tiles, tilemap(G + tiles_dir + '/map.bin'), pal_of, 30, 20, width_tiles=64)
    ent = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    etiles = tiles_of(Image.open(get(G + entry_dir + '/anim_tiles.png')))
    draw_map(ent, etiles, tilemap(G + entry_dir + '/anim_map.bin'), pal_of, 32, 32)
    return bg, ent


def export_backgrounds():
    out = {}
    for key, tdir, pal, slide in ENVIRONMENTS:
        bg, ent = env_images(tdir, pal, tdir)
        out[key] = dict(bg=save(bg, f'bg-{key}.png'), entry=save(ent, f'entry-{key}.png'), introSlide=slide)
    for key, tdir, pal, edir in SPECIAL:
        bg, ent = env_images(tdir, pal, edir)
        out[key] = dict(bg=save(bg, f'bg-{key}.png'), entry=save(ent, f'entry-{key}.png'), introSlide='BattleIntroSlide2' if key != 'rayquaza' else 'BattleIntroSlide1')
    return out


# ------------------------------------------------------------------------------------------------- 2. text box

def export_textbox(fonts):
    I = 'graphics/battle_interface/'
    tiles = tiles_of(Image.open(get(I + 'textbox.png')))
    p0, p1, p5 = jasc(I + 'textbox_0.pal'), jasc(I + 'textbox_1.pal'), jasc(I + 'text.pal')
    pal_of = lambda n: {0: p0, 1: p1, 5: p5}.get(n)
    tm = tilemap(I + 'textbox_map.bin')
    screens = {}
    for name, row in (('msg', 0), ('action', 20), ('move', 40)):
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_map(img, tiles, tm, pal_of, 30, 20, y0=row)
        screens[name] = img
    # PlayerHandleChooseAction: B_WIN_ACTION_MENU (17,15)+12x4 filled with palette 5 colour 14, B_WIN_ACTION_PROMPT
    # (1,15)+14x4 with palette 0 colour 15, and the cursor's blank tiles (0x1016) at the 4 cursor spots.
    a = screens['action']; px = a.load()
    for (l, t, w, h, c) in ((1, 15, 14, 4, p0[15]), (17, 15, 12, 4, p5[14])):
        for y in range(t * 8, (t + h) * 8):
            for x in range(l * 8, (l + w) * 8): px[x, y] = (*c, 255)
    for pos in range(4):
        x, y = 7 * (pos & 1) + 16, 15 + (pos & 2)
        for k in range(2):
            draw_map(a, tiles, [0x1016] * 1024, pal_of, 1, 1, dx=x * 8, dy=(y + k) * 8)
    m = screens['msg']; px = m.load()
    for y in range(15 * 8, 19 * 8):  # B_WIN_MSG (2,15)+26x4, filled with colour 15 when a message prints
        for x in range(2 * 8, 28 * 8): px[x, y] = (*p0[15], 255)
    urls = {k: save(v, f'textbox-{k}.png') for k, v in screens.items()}
    cur = Image.new('RGBA', (8, 16), (0, 0, 0, 0))
    draw_map(cur, tiles, [1, 2] + [0] * 1022, pal_of, 1, 2)  # ActionSelectionCreateCursorAt: tiles 1,2, palette 0
    urls['cursor'] = save(cur, 'cursor.png')
    return urls, dict(msg=p0, action=p5)


# ------------------------------------------------------------------------------------------------- 3. healthboxes

def export_healthboxes():
    I = 'graphics/battle_interface/'
    box_pal = png_pal(Image.open(get(I + 'ball_status_bar.png')))[:16]
    bar_pal = png_pal(Image.open(get(I + 'ball_display.png')))[:16]
    hp = tiles_of(Image.open(get(I + 'hpbar.png')))          # 0 black, 1 "H", 2 "P", 3..11 green 0..8 px
    anim = tiles_of(Image.open(get(I + 'hpbar_anim.png')))   # 0..8 yellow, 9..17 red
    exp = tiles_of(Image.open(get(I + 'expbar.png')))        # 0..8 px
    caught = tiles_of(Image.open(get(I + 'ball_caught_indicator.png')))

    def strip(tl):
        img = Image.new('RGBA', (8 * len(tl), 8), (0, 0, 0, 0))
        for i, t in enumerate(tl): ui.put(img, t, i * 8, 0, bar_pal)
        return img
    urls = dict(hpGreen=save(strip(hp[3:12]), 'hpbar-green.png'), hpYellow=save(strip(anim[0:9]), 'hpbar-yellow.png'),
                hpRed=save(strip(anim[9:18]), 'hpbar-red.png'), exp=save(strip(exp[0:9]), 'expbar.png'),
                hpLabel=save(strip(hp[1:3]), 'hp-label.png'), caughtBall=save(strip(caught), 'caught-ball.png'))
    boxes = {}
    for side, png, size in (('opponent', 'healthbox_singles_opponent.png', (128, 32)), ('player', 'healthbox_singles_player.png', (128, 64))):
        img = indexed_rgba(Image.open(get(I + png)), box_pal)
        # The healthbar sprite: [H][P][bar x6]; the bar starts with 0 px filled (the empty frame).
        bx, by = (24, 16) if side == 'opponent' else (32, 16)
        for i, t in enumerate([hp[1], hp[2]] + [hp[3]] * 6): ui.put(img, t, bx + i * 8, by, bar_pal)
        if side == 'player':
            for i in range(8): ui.put(img, exp[0], 32 + i * 8, 32, bar_pal)
        boxes[side] = save(img, f'healthbox-{side}.png')
    # Colours of the filled bar pixels: the tile with 8 px filled, middle rows.
    fills = {}
    for name, t in (('green', hp[11]), ('yellow', anim[8]), ('red', anim[17]), ('exp', exp[8])):
        rows = [[bar_pal[t[y * 8 + x] & 15] for x in range(8)] for y in range(8)]
        fills[name] = [rgb_hex(rows[y][3]) for y in range(8)]
    return urls, boxes, box_pal, bar_pal, fills


# ------------------------------------------------------------------------------------------------- 4. transitions

def export_transitions():
    T = 'graphics/battle_transitions/'
    out = {}
    # Regis: regis.png (first 53 tiles) through <regi>.bin with <regi>.pal at BG palette 15, on BG0.
    regi_tiles = tiles_of(Image.open(get(T + 'regis.png')))[:53]
    for r in ('regirock', 'regice', 'registeel'):
        pal = jasc(T + f'{r}.pal')
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_map(img, regi_tiles, tilemap(T + f'{r}.bin'), lambda n: pal if n == 15 else None, 30, 20)
        out[r] = save(img, f'transition-{r}.png')
    # Kyogre / Groudon: one frame per palette row the transition loads (pt1 rows 0-9 cycled, pt2 rows 0-13).
    for mon, rows1, rows2 in (('kyogre', 10, 14), ('groudon', 10, 14)):
        tiles = gray_tiles(Image.open(get(T + f'{mon}.png'))); tm = tilemap(T + f'{mon}.bin')
        for part, n in (('pt1', rows1), ('pt2', rows2)):
            pal = jasc(T + f'{mon}_{part}.pal')
            strip = Image.new('RGBA', (W * n, H), (0, 0, 0, 0))
            for k in range(n):
                draw_map(strip, tiles, tm, lambda p, k=k: pal[k * 16:k * 16 + 16] if p == 15 else None, 30, 20, dx=k * W)
            out[f'{mon}_{part}'] = save(strip, f'transition-{mon}-{part}.png')
    # Rayquaza: only the first 0x2000 bytes (256 tiles) of rayquaza.png are copied to VRAM (Rayquaza_Init); the
    # 256x512 map's top screen shows during the palette flash (rows 5-15), the bottom screen (BG0VOFS = 256) during
    # the tri-ring (rows 0-13).
    tiles = tiles_of(Image.open(get(T + 'rayquaza.png')))[:256]; tm = tilemap(T + 'rayquaza.bin'); pal = jasc(T + 'rayquaza.pal')
    for part, y0, rows in (('flash', 0, range(5, 16)), ('ring', 32, range(0, 14))):
        rows = list(rows)
        strip = Image.new('RGBA', (W * len(rows), H), (0, 0, 0, 0))
        for k, r in enumerate(rows):
            draw_map(strip, tiles, tm, lambda p, r=r: pal[r * 16:r * 16 + 16] if p == 15 else None, 30, 20, y0=y0, dx=k * W)
        out[f'rayquaza_{part}'] = save(strip, f'transition-rayquaza-{part}.png')
    return out


def blur_timeline():
    """battle_transition.c Blur_Main: mosaic steps every 5 frames; palette fade to black from step 10."""
    steps, delay, counter, f = [], 0, 0, 0
    while True:
        f += 1
        if delay:
            delay -= 1; continue
        delay = 4; counter += 1
        steps.append(dict(frame=f, mosaic=(counter & 15) + 1, fadeStart=counter == 10))
        if counter > 14:
            return steps


def pattern_weave_timeline():
    """PatternWeave_Blend1/Blend2/FinishAppear then PatternWeave_CircularMask (Regis): per-frame state."""
    t1, t2, delay, sin_i, amp, frames, state, f = 16, 0, 0, 0, 0x4000, [], 'blend1', 0
    radius, rdelta = 0, 0
    while True:
        f += 1
        if state == 'blend1':
            if delay == 0 or (delay := delay - 1) == 0:
                t2 += 1; delay = 2
            sin_i += 8; amp -= 256
            frames.append([f, t2, t1, amp >> 8, sin_i & 0xFF, None])
            if t2 > 15: state = 'blend2'
        elif state == 'blend2':
            if delay == 0 or (delay := delay - 1) == 0:
                t1 -= 1; delay = 2
            sin_i += 8; amp -= 256
            frames.append([f, t2, t1, amp >> 8, sin_i & 0xFF, None])
            if t1 == 0: state = 'appear'
        elif state == 'appear':
            sin_i += 8; amp -= 256
            frames.append([f, t2, t1, max(amp, 0) >> 8, sin_i & 0xFF, None])
            if amp <= 0: state, radius, rdelta = 'mask', 160, 256
        else:
            if rdelta < 4 << 8: rdelta += 128
            if radius: radius = max(0, radius - (rdelta >> 8))
            frames.append([f, t2, t1, 0, sin_i & 0xFF, radius])
            if radius == 0:
                return frames


def rayquaza_timeline():
    """Rayquaza_*: frames at which each step starts (fade timings via gflib/palette.c BeginNormalPaletteFade)."""
    radius, flag, vib, f, out = 48, False, 0, 0, []
    while True:  # Blackhole_Vibrate
        radius += (-6, 4)[vib]; vib ^= 1; f += 1; out.append(radius)
        if radius < 9: break
    speed = 256
    grow = []
    while True:  # Blackhole_GrowEnd
        if speed < 1024: speed += 128
        if radius < 160: radius += speed >> 8
        radius = min(radius, 160); grow.append(radius)
        if radius == 160: break
    return out, grow


def fade_frames(delay, start=0, target=16):
    """gflib/palette.c normal fade: y moves 2 (+|delay| if delay<0) every (delay+1) frames. Returns per-frame y."""
    step = 2 + (-delay if delay < 0 else 0); delay = max(delay, 0)
    ys, y, counter = [], start, delay
    ys.append(y)  # BeginNormalPaletteFade applies the first step immediately
    y = min(y + step, target) if target > start else max(y - step, target)
    while True:
        if counter < delay:
            counter += 1; ys.append(ys[-1]); continue
        counter = 0; ys.append(y)
        if y == target: return ys
        y = min(y + step, target) if target > start else max(y - step, target)


# ------------------------------------------------------------------------------------------------- 5. balls

BALLS = ['poke', 'great', 'safari', 'ultra', 'master', 'net', 'dive', 'nest', 'repeat', 'timer', 'luxury', 'premier']


def export_balls():
    out = {}
    for b in BALLS:
        img = Image.open(get(f'graphics/balls/{b}.png')); pal = png_pal(img)[:16]
        rgba = indexed_rgba(img, pal)
        strip = Image.new('RGBA', (48, 16), (0, 0, 0, 0))
        for k in range(3): strip.alpha_composite(rgba.crop((0, k * 16, 16, k * 16 + 16)), (k * 16, 0))
        out[b] = save(strip, f'ball-{b}.png')
    parts = Image.open(get('graphics/battle_anims/sprites/particles.png'))
    ppal = png_pal(Image.open(get('graphics/battle_anims/sprites/circle_impact.png')))[:16]
    rgba = indexed_rgba(parts, ppal)
    strip = Image.new('RGBA', (64, 8), (0, 0, 0, 0))
    for k in range(8): strip.alpha_composite(rgba.crop((0, k * 8, 8, k * 8 + 8)), (k * 8, 0))
    out['particles'] = save(strip, 'ball-particles.png')
    src = get('src/battle_anim_throw.c').read_text(encoding='utf-8')
    body = src[src.index('gBallOpenFadeColors[] ='):]; body = body[:body.index('// Garbage')]
    fade = {m[0].lower(): rgb_hex(gba(*map(int, m[1:]))) for m in re.findall(r'\[BALL_(\w+)\] = RGB\((\d+), (\d+), (\d+)\)', body)}
    return out, fade


def sim_throw(target=(176, 40), mon_y=None):
    """AnimTask_ThrowBall -> SpriteCB_Ball_Throw/_Arc (34 frames), open, mon shrink, close, bounce, wobble x3, capture.
    Returns per-frame [x, y, ballFrame(0 closed/1 half/2 open), angle units (1/256 turn, +clockwise)] and events."""
    s = Spr(32, 80)
    init_arc(s, 34, target[0], target[1] - 16, -40)
    frames, events = [], {}
    while not arc_step(s):
        frames.append(s.pos() + [0, 0])
    events['land'] = len(frames)
    s.x += s.x2; s.y += s.y2; s.x2 = s.y2 = 0
    # StartSpriteAnim(1): frame 4 (half) x5, frame 8 (open) x5, END; MonShrink starts on the 10th frame.
    anim = [1] * 5 + [2] * 5
    for k in range(10):
        frames.append(s.pos() + [anim[k], 0])
    # SpriteCB_Ball_MonShrink_Step: one frame of setup, then +32 affine param per frame until >= 1152 (28 frames),
    # one frame invisible, then the close anim (StartSpriteAnim 2: half x5, closed x5).
    events['shrinkStart'] = len(frames)
    for k in range(1 + 28 + 1):
        frames.append(s.pos() + [2, 0])
    events['closeStart'] = len(frames)
    for k in range(10):
        frames.append(s.pos() + [1 if k < 5 else 0, 0])
    # SpriteCB_Ball_Bounce(_Step)
    events['bounceStart'] = len(frames)
    s.y += Cos(0, 40); s.y2 = -Cos(0, 40)
    state, ampl, phase = 0, 40, 0
    while True:
        last = False
        if state & 0xFF == 0:
            s.y2 = -Cos(phase, ampl); phase += (state >> 8) + 4
            if phase >= 64:
                ampl -= 10; state += 257
                if state >> 8 == 4: last = True
        else:
            s.y2 = -Cos(phase, ampl); phase -= (state >> 8) + 4
            if phase <= 0: phase = 0; state &= -0x100
        frames.append(s.pos() + [0, 0])
        if last:
            s.y += Cos(64, 40); s.y2 = 0
            break
    events['rest'] = s.pos()
    # SpriteCB_Ball_Wobble: 30 frames still, then SpriteCB_Ball_Wobble_Step. Affine model: ROTATE_RIGHT/LEFT add
    # -3/+3 (1/256 turn) per unpaused frame (sprite callbacks run before AnimateSprite); StartSpriteAffineAnim resets
    # the angle to 0, ChangeSpriteAffineAnim keeps it. GBA's positive angle is counter-clockwise, so ROTATE_RIGHT's
    # -3 is a clockwise tip: we store +3 (clockwise-positive, as canvas rotate expects).
    events['wobbleWaitStart'] = len(frames)
    for k in range(30):
        frames.append(s.pos() + [0, 0])
    shakes = []
    direction, angle, rate = 1, 0, 3
    for shake in range(3):
        start = len(frames); subpx = 0
        # ROLL_1: 8 frames
        def roll(n, sub):
            nonlocal angle
            for k in range(n):
                if sub[0] > 255: s.x2 += direction; sub[0] &= 0xFF
                else: sub[0] += 176
                angle += rate
                frames.append(s.pos() + [0, angle])
        sub = [0]; roll(8, sub)
        # PIVOT_1 (1 frame): flip direction, ChangeSpriteAffineAnim -> rotate the other way, unpaused this frame.
        direction = -direction; rate = -rate; angle += rate; frames.append(s.pos() + [0, angle])
        sub = [0]; roll(13, sub)
        # PIVOT_2 falls through into ROLL_3 in the same frame: 5 frames.
        direction = -direction; rate = -rate
        sub = [0]; roll(5, sub)
        direction = -direction
        frames.append(s.pos() + [0, angle])  # BALL_NEXT_MOVE (paused)
        shakes.append(dict(start=start, end=len(frames)))
        if shake < 2:
            # BALL_WAIT_NEXT_SHAKE: 31 frames, then StartSpriteAffineAnim(3) (reset to 0) + rotate right again.
            for k in range(31):
                frames.append(s.pos() + [0, angle])
            angle, rate = 0, 3 if direction > 0 else -3
    events['shakes'] = shakes
    events['captureStart'] = len(frames)
    return frames, events


def sim_capture_stars(origin):
    """MakeCaptureStars: 3 Master Ball particle stars (frame 3) arc out over 24 frames, toggling visibility each frame."""
    src = get('src/battle_anim_throw.c').read_text(encoding='utf-8')
    body = src[src.index('sCaptureStars[] ='):]; body = body[:body.index('};')]
    stars = [tuple(map(int, m)) for m in re.findall(r'\.xOffset = (-?\d+),\s*\.yOffset = (-?\d+),\s*\.amplitude = (-?\d+)', body)]
    out = []
    for xo, yo, a in stars:
        s = Spr(*origin); init_arc(s, 24, origin[0] + xo, origin[1] + yo, a)
        path, vis = [], True
        while True:
            vis = not vis
            if arc_step(s): break
            path.append(s.pos() + [1 if vis else 0])
        out.append(path)
    return out


def sim_open_particles(origin, ball):
    """PokeBallOpenParticleAnimation (Poké/Great/Safari) and MasterBallOpenParticleAnimation, per-frame positions."""
    parts = []
    if ball == 'master':
        for j in range(2):
            for i in range(8):
                ang, r1, r2, path = i * 32, 0, 0, []
                d5, d6 = (2, 1) if j == 0 else (1, 2)
                for k in range(51):
                    path.append([origin[0] + Sin(ang, r1), origin[1] + Cos(ang, r2)])
                    ang = (ang + 8) & 0xFF; r1 += d5; r2 += d6
                parts.append(dict(start=0, path=path))
    else:
        for n in range(16):  # one particle per frame for 16 frames, 8 directions twice
            ang = (n if n < 8 else n - 8) * 32; r, path = 0, []
            path.append([origin[0], origin[1]])  # _Step1: data[1] == 0 -> switch to _Step2 next frame
            while True:
                path.append([origin[0] + Sin(ang, r), origin[1] + Cos(ang, r)])
                r += 2
                if r == 50: break
            parts.append(dict(start=n, path=path))
    return parts


def sim_sendout(back_y):
    """SpriteCB_PlayerMonSendOut_1/_2: ball from (24,68) to (72, finalY+24) over 25 arc frames with a slowed, spinning
    middle (phase 35..80: linear speed /3, phase speed /3, affine anim 4 = +25/256 turn per frame)."""
    final_y = back_y + 80 + 8  # GetBattlerSpriteFinal_Y(..., TRUE): player side +8, capped at 104
    final_y = min(final_y, H - 64 + 8)
    s = Spr(24, 68); init_arc(s, 25, 72, final_y + 24, -30)
    d, affine_param, slowed, angle, frames = s.d, 0, False, 0, []
    while True:
        hb = (d[7] >> 8) & 0xFF
        if 35 <= hb < 80:
            if not slowed:
                for k in (1, 2):
                    lo = d[k] & 1; d[k] = (int(d[k] / 3) & ~1) | lo
                slowed = True
            r4 = d[0]
            translate_linear(s)
            d[7] = s16(d[7] + d[6] // 3)
            s.y2 += Sin((d[7] >> 8) & 0xFF, d[5])
            affine_param += 1
            d[0] = r4 if affine_param % 3 else r4 - 1
            angle -= 25  # BALL_AFFINE_ANIM_4 (+25, GBA ccw) -> clockwise-positive -25
            if (d[7] >> 8) & 0xFF >= 80:
                for k in (1, 2):
                    lo = d[k] & 1; d[k] = ((d[k] * 3) & ~1) | lo
            frames.append(s.pos() + [0, angle])
        else:
            if arc_step(s):
                break
            frames.append(s.pos() + [0, angle if slowed else 0])
    return frames, final_y


# ------------------------------------------------------------------------------------------------- 6. back sprites

def export_backs():
    out = {}
    (OUT / 'back').mkdir(parents=True, exist_ok=True)
    txt = ''.join(get(f'src/data/pokemon/species_info/gen_{g}_families.h', EXPANSION).read_text(encoding='utf-8') for g in (1, 6, 9))
    for mon, shiny in BACK:
        img = Image.open(get(f'graphics/pokemon/{mon}/back.png', EXPANSION))
        pal = jasc(f'graphics/pokemon/{mon}/{"shiny" if shiny else "normal"}.pal', EXPANSION)
        rgba = indexed_rgba(img.crop((0, 0, 64, 64)), pal)
        rgba.save(OUT / 'back' / f'{mon}.png', optimize=True)
        block = re.search(r'\[SPECIES_%s\]\s*=\s*\{(.*?)\n    \},' % mon.upper(), txt, re.S).group(1)
        m = re.search(r'\.backPicYOffset\s*=\s*(?:P_GBA_STYLE_SPECIES_GFX \? \d+ : )?(\d+)', block)
        BACK_Y[mon] = int(m.group(1))
        out[mon] = dict(src=f'{URL}back/{mon}.png', shiny=shiny, backPicYOffset=BACK_Y[mon])
    return out


# ------------------------------------------------------------------------------------------------- source facts

def source_facts():
    """Values read straight from the decomp source, asserted so a different revision fails loudly."""
    bg = get('src/battle_bg.c').read_text(encoding='utf-8')
    wins = {}
    body = bg[bg.index('sStandardBattleWindowTemplates[] ='):]; body = body[:body.index('};')]
    for name, blk in re.findall(r'\[(B_WIN_\w+)\] = \{(.*?)\}', body, re.S):
        v = dict(re.findall(r'\.(\w+) = (0x[0-9a-fA-F]+|\d+)', blk)); v = {k: int(x, 0) for k, x in v.items()}
        wins[name] = v
    msg = get('src/battle_message.c').read_text(encoding='utf-8')
    body = msg[msg.index('sTextOnWindowsInfo_Normal[] ='):]; body = body[:body.index('};')]
    text = {}
    for name, blk in re.findall(r'\[(B_WIN_\w+)\] = \{(.*?)\}', body, re.S):
        text[name] = {k: (int(v) if v.isdigit() else v) for k, v in re.findall(r'\.(\w+) = ([\w()]+)', blk)}
    bi = get('src/battle_interface.c').read_text(encoding='utf-8')
    assert 'x = 44, y = 30;' in bi and 'x = 158, y = 88;' in bi
    bm = get('src/battle_main.c').read_text(encoding='utf-8')
    assert 'sprite->x2 += 2;' in bm
    return wins, text


# ------------------------------------------------------------------------------------------------- main

def main(mock_dir=None):
    OUT.mkdir(parents=True, exist_ok=True)
    load_sine()
    for line in get('charmap.txt').read_text(encoding='utf-8').splitlines():
        m = re.match(r"^'(.|\\')'\s*=\s*([0-9A-F]{2})\s*$", line)
        if m: CHARMAP.setdefault(m.group(1).replace("\\'", "'"), int(m.group(2), 16))
    for f in ('src/battle_setup.c', 'src/battle_transition.c', 'src/battle_intro.c', 'src/pokeball.c', 'src/battle_controller_player.c',
              'src/battle_controller_opponent.c', 'src/battle_anim_mons.c', 'src/battle_gfx_sfx_util.c', 'src/data.c', 'gflib/palette.c',
              'src/menu.c', 'src/strings.c', 'src/data/graphics/battle_environment.h', 'src/graphics.c', 'graphics_file_rules.mk'):
        get(f)  # cited below; recorded in sources.json
    fonts = dict(normal=Font('latin_normal', 'gFontNormalLatinGlyphWidths'), small=Font('latin_small', 'gFontSmallLatinGlyphWidths'))
    wins, wtext = source_facts()

    backgrounds = export_backgrounds()
    tb_urls, tb_pals = export_textbox(fonts)
    hb_urls, hb_boxes, box_pal, bar_pal, fills = export_healthboxes()
    tr_urls = export_transitions()
    ball_urls, ball_fade = export_balls()
    backs = export_backs()

    def rect(w):
        v = wins[w]; return [v['tilemapLeft'] * 8, (v['tilemapTop'] % 20) * 8, v['width'] * 8, v['height'] * 8]

    throw, tev = sim_throw()
    rest = tev['rest']
    stars = sim_capture_stars(rest)
    open_poke = sim_open_particles((throw[tev['land'] - 1][0], throw[tev['land'] - 1][1] - 5), 'poke')
    open_master = sim_open_particles((throw[tev['land'] - 1][0], throw[tev['land'] - 1][1] - 5), 'master')
    sendouts = {}
    for mon, _ in BACK:
        frames, fy = sim_sendout(BACK_Y[mon]); sendouts[mon] = dict(monY=fy, frames=frames)
    weave = pattern_weave_timeline()
    vib, grow = rayquaza_timeline()

    paths = dict(
        notes='Per-frame positions at 60 fps. Ball entries are [x, y, frame, angle]: x/y = sprite centre on the 240x160 screen, '
              'frame = index into ball-<type>.png (0 closed, 1 open, 2 blank), angle in 1/256 turn, clockwise-positive. '
              'Particles/stars are [x, y(, visible)] centres of 8x8 particle sprites.',
        throw=dict(frames=throw, events=tev, source='battle_anim_throw.c AnimTask_ThrowBall/SpriteCB_Ball_Arc/_MonShrink_Step/_Bounce_Step/_Wobble_Step'),
        captureStars=dict(paths=stars, particleFrame=3, source='battle_anim_throw.c MakeCaptureStars/SpriteCB_CaptureStar_Flicker'),
        openParticles=dict(poke=open_poke, master=open_master, source='battle_anim_throw.c PokeBallOpenParticleAnimation/MasterBallOpenParticleAnimation'),
        sendOut=dict(bySpecies=sendouts, source='pokeball.c SpriteCB_PlayerMonSendOut_1/_2'),
        patternWeave=dict(frames=weave, columns=['frame', 'bg0Eva', 'fieldEvb', 'amplitude', 'sinIndex', 'circleRadius'],
                          source='battle_transition.c PatternWeave_Blend1/_Blend2/_FinishAppear/_CircularMask'),
        rayquazaHole=dict(vibrate=vib, grow=grow, source='battle_transition.c Blackhole_Vibrate/Blackhole_GrowEnd'),
    )
    (OUT / 'paths.json').write_text(json.dumps(paths, separators=(',', ':')) + '\n', encoding='utf-8')

    p0, p5 = tb_pals['msg'], tb_pals['action']
    data = dict(
        screen=dict(width=W, height=H, fps=FPS, rev=ui.REV, expansionRev=EXPANSION.split('/')[-2],
                    paths=URL + 'paths.json', sources=URL + 'sources.json'),
        backgrounds=dict(
            envs=backgrounds,
            legendary=dict(GROUDON='groudon', KYOGRE='kyogre', RAYQUAZA='rayquaza'),
            notes='bg-*.png is BG3 (240x160, opaque): tiles.png via map.bin, palette at BG palette 2 (battle_bg.c DrawMainBattleBackground, '
                  'sBattleEnvironmentTable). The enemy/player ground bases are baked into it (no separate sprite). entry-*.png is BG1 '
                  '(256x256, wrapping, transparent): anim_tiles via anim_map (DrawBattleEntryBackground), drawn over everything during the '
                  'intro. Legendary types override the environment: Groudon = cave tiles + groudon.pal (entry: cave), Kyogre = water + '
                  'kyogre.pal (entry: underwater), Rayquaza = sky (entry: sky). Plain uses the building tiles with plain/palette.pal. Rows y >= 112 are empty backdrop (always covered by the text box).'),
        intro=dict(
            source='battle_main.c CB2_InitBattleInternal, battle_intro.c BattleIntroSlide1/2/3, battle_main.c SpriteCB_WildMon/_MoveWildMonToRight/_WildMonShowHealthbox, pokeball.c StartHealthboxSlideIn',
            window=dict(startTopBottom=[80, 81], openPerFrame=1, untilTop=48, thenPerFrame=4, outside='backdrop #000000'),
            bgSlide=dict(startOffset=240, perFrame=2, topHalf='rows y<80 start shifted left by 240 (enter from the left, moving right)',
                         bottomHalf='rows y>=80 start shifted right by 240 (enter from the right, moving left)'),
            entryLayer=dict(scrollXPerFrame={'BattleIntroSlide1': 6, 'BattleIntroSlide2': {'sand': 8, 'water': 8, 'underwater': 6}, 'BattleIntroSlide3': 8},
                            slide1='after 32-frame delay, BG1 moves down 1 px/frame until 56 px (long grass: 2 px/frame until 80)',
                            slide2='after 32 frames BG1 alpha-blends over BG3/OBJ, EVA 16 -> 0 one step every 4 frames; water also bobs BG1_Y = Cos2(t)/512 - 8',
                            slide3='BG1 blended 8/8 over BG3 the whole time'),
            enemy=dict(x=176, y='40 + frontPicYOffset - enemyMonElevation (sprite centre, 64x64)', startX2=-240, perFrame=2,
                       tint='OBJ palette 1 blended 10/16 toward RGB(8,8,8) #424242 while sliding; fades 10 -> 0 when it arrives'),
            healthboxSlide=dict(startX2={'opponent': -115, 'player': 115}, perFrame=5, frames=23, after='enemy x2 == 0 and its anim ended'),
            playerTrainer=dict(x=80, startX2=240, perFrame=-2, exit='linear to x=-40 over 50 frames when "Go!" shows (PlayerHandleIntroTrainerBallThrow)'),
            timeline=['frame 0: window line at y 80-81 (only BG/OBJ inside WIN0 shown)', 'frames 1-32: window opens 1 px up/down per frame to 48..113',
                      'frame 33: slide starts: BG3 halves and the wild mon move 2 px/frame for 120 frames; window opens 4 px per frame (12 frames) to full screen',
                      'slide end (~frame 153): healthbox slides in (23 frames), mon tint fades out, cry + front anim',
                      'message "Wild {NAME} appeared!" then wait for A ({PAUSE}\\p)', '"Go! {NAME}!" prints; player trainer slides out (50 frames); after 31 frames the send-out ball (paths.sendOut)',
                      'ball opens at landing: open particles, mon grows from 0x28/0x100 to 1x over 12 frames (sAffineAnim_Battler_Emerge) rising from y+16, player healthbox slides in'],
            textSpeed=dict(framesPerChar=dict(slow=8, mid=4, fast=1), source='menu.c sTextSpeedFrameDelays'),
            notes='Intro: everything is black except a horizontal strip that opens from the centre; once it is 66 px tall the two halves of '
                  'the battle background slide in from opposite sides (top from the left, bottom from the right) 2 px per frame while the '
                  'wild Pokemon (darkened) slides in with the top half and the entry layer scrolls over it. Then the healthbox slides in 5 px/frame.'),
        textbox=dict(
            screens=tb_urls,
            source='battle_bg.c sStandardBattleWindowTemplates + LoadBattleTextboxAndBackground, battle_message.c sTextOnWindowsInfo_Normal, battle_controller_player.c ActionSelectionCreateCursorAt',
            windows=dict(msg=rect('B_WIN_MSG'), actionPrompt=rect('B_WIN_ACTION_PROMPT'), actionMenu=rect('B_WIN_ACTION_MENU'),
                         moveNames=[rect(f'B_WIN_MOVE_NAME_{i}') for i in range(1, 5)], pp=rect('B_WIN_PP'), ppRemaining=rect('B_WIN_PP_REMAINING'),
                         moveType=rect('B_WIN_MOVE_TYPE'), yesNo=rect('B_WIN_YESNO')),
            text=dict(
                msg=dict(font='normal', x=16, y=121, lineHeight=16, fg=rgb_hex(p0[1]), shadow=rgb_hex(p0[6]), bg=rgb_hex(p0[15])),
                actionPrompt=dict(font='normal', x=9, y=121, lineHeight=16, fg=rgb_hex(p0[1]), shadow=rgb_hex(p0[6]), bg=rgb_hex(p0[15]), text='What will\\n{NAME} do?'),
                actionMenu=dict(font='normal', x=136, y=121, lineHeight=16, fg=rgb_hex(p5[13]), shadow=rgb_hex(p5[15]), bg=rgb_hex(p5[14]),
                                items=[['FIGHT', 136, 121], ['BAG', 192, 121], ['POKéMON', 136, 137], ['RUN', 192, 137]]),
            ),
            cursor=dict(src=tb_urls['cursor'], size=[8, 16], positions=[[128, 120], [184, 120], [128, 136], [184, 136]], order=['FIGHT', 'BAG', 'POKEMON', 'RUN']),
            notes='textbox-msg.png = BG0 screen 0 (message mode, interior already filled with colour 15). textbox-action.png = screen 1 '
                  '(BG0_Y=160) with the prompt (pal 0 colour 15) and menu (pal 5 colour 14) windows filled as PlayerHandleChooseAction leaves '
                  'them. Text is the normal font (16 px lines, shadow drawn by the font) at window x + template x, window y + 1. '
                  'Fonts/charmap/widths: src/data/gen3-ui.json + public/rustboro/ui/latin_normal.png.'),
        healthbox=dict(
            source='battle_interface.c InitBattlerHealthboxCoords/CreateBattlerHealthboxSprites/SpriteCB_HealthBar/UpdateNickInHealthbox/UpdateLvlInHealthbox/UpdateHpTextInHealthbox/MoveBattleBarGraphically/GetHPBarLevel',
            images=dict(hb_urls, **{'opponent': hb_boxes['opponent'], 'player': hb_boxes['player']}),
            opponent=dict(topLeft=[12, 14], size=[128, 32], name=[20, 17], nameWidth=56, level=[76, 17], hpLabel=[36, 30], hpBar=[52, 30, 48, 8],
                          caughtBall=[20, 30]),
            player=dict(topLeft=[126, 72], size=[128, 64], name=[142, 75], nameWidth=56, level=[198, 75], hpLabel=[158, 88], hpBar=[174, 88, 48, 8],
                        hpCurrent=[186, 93], hpMax=[206, 93], hpTextVisibleRows=[96, 104], expBar=[158, 104, 64, 8]),
            text=dict(font='small', fg=rgb_hex(box_pal[1]), shadow=rgb_hex(box_pal[3]), bg=rgb_hex(box_pal[2]),
                      male=rgb_hex(box_pal[11]), female=rgb_hex(box_pal[10]),
                      level='glyph 0x105 ("Lv", CHAR_EXTRA_SYMBOL + CHAR_LV_2) then digits left-aligned; x shifts right 5 px per missing digit (xPos = 5*(3-digits))',
                      hp='current: 3 digits right-aligned + "/" ; max: 3 digits right-aligned; only rows y >= 96 show (sprite row 3)',
                      nameClip='text rows above sprite row 5 are not copied (TextIntoHealthboxObject), so glyphs are clipped at y < topLeft.y+5'),
            hpBar=dict(pixels=48, green='> 24 px', yellow='> 9 px', red='<= 9 px (or 1 px minimum while hp > 0)', fill=fills,
                       tiles='hpbar-<colour>.png: 9 tiles, tile k = k px filled (left to right); bar = 6 tiles; px = max(1, hp*48//maxHp) if hp>0'),
            expBar=dict(pixels=64, tiles='expbar.png: 9 tiles (k px filled); bar = 8 tiles'),
            bounce='during action selection the player healthbox and player mon bob (battle_main.c DoBounceEffect)',
            notes='Healthbox PNGs are the box art with the HP label and an empty bar already placed; draw the bar fill and text on top. '
                  'Coordinates are screen pixels of the first text pixel / bar origin (text origin = where the font cell starts).'),
        transitions=dict(
            source='battle_setup.c BattleSetup_StartLegendaryBattle/StartRegiBattle/GetWildBattleTransition/sBattleTransitionTable_Wild, battle_transition.c',
            byLegendary=dict(GROUDON='GROUDON', KYOGRE='KYOGRE', RAYQUAZA='RAYQUAZA', REGIROCK='REGIROCK', REGICE='REGICE', REGISTEEL='REGISTEEL',
                             DEOXYS='BLUR', LUGIA='BLUR', HO_OH='BLUR', MEW='GRID_SQUARES', LATIAS='wild table', LATIOS='wild table', other='wild table'),
            wildTable=dict(rule='enemy level < lead level ? column 0 : column 1', normal=['SLICE', 'WHITE_BARS_FADE'], cave=['CLOCKWISE_WIPE', 'GRID_SQUARES'],
                           flash=['BLUR', 'GRID_SQUARES'], water=['WAVE', 'RIPPLE']),
            music=dict(GROUDON='MUS_VS_KYOGRE_GROUDON', KYOGRE='MUS_VS_KYOGRE_GROUDON', RAYQUAZA='MUS_VS_RAYQUAZA', REGI='MUS_VS_REGI', DEOXYS='MUS_RG_VS_DEOXYS',
                       LUGIA='MUS_RG_VS_LEGEND', HO_OH='MUS_RG_VS_LEGEND', MEW='MUS_VS_MEW'),
            introFlash=dict(color=rgb_hex(gba(11, 11, 11)), flashes=3, perFlash=16, total=48, blend=[2, 4, 6, 8, 10, 12, 14, 16, 14, 12, 10, 8, 6, 4, 2, 0],
                            source='battle_transition.c Task_Intro -> CreateIntroTask(0,0,3,2,2), TransitionIntro_FadeToGray/FadeFromGray',
                            notes='Every transition first blends the whole field toward grey (RGB 11,11,11) by 2/16 per frame up to 16/16 and back, 3 times (48 frames).'),
            art=tr_urls,
            KYOGRE=dict(steps=[['bgFadeToBlack', 'field BG palettes 0->16/16 black, +2 every 2 frames', len(fade_frames(1)) - 1],
                               ['flash', 'transition-kyogre-pt1.png frame (t%30)//3 every 3 frames, t=0..58', 59],
                               ['brighten', 'transition-kyogre-pt2.png frame t//5 every 5 frames, t=0..68', 69],
                               ['hold', 'last frame', 30], ['fadeOut', 'sprites + art to black, +2 every 2 frames', len(fade_frames(1)) - 1]],
                        notes='Field fades to black, Kyogre art (BG0, transparent elsewhere -> black) flashes through 10 palettes twice, then brightens through 14, holds 30 frames, fades to black.'),
            GROUDON=dict(steps='same as KYOGRE with transition-groudon-pt1/pt2.png (battle_transition.c Groudon_PaletteFlash/_PaletteBrighten)'),
            RAYQUAZA=dict(steps=[['bgFadeToBlack', 'field BG palettes to black (+2 every 2 frames)', len(fade_frames(1)) - 1],
                                 ['flash', 'transition-rayquaza-flash.png frame t//4 every 4 frames, t=0..40', 41],
                                 ['wait', '', 21], ['fadeArtToBlack', 'art palette to black, +2 every 3 frames', len(fade_frames(2)) - 1],
                                 ['setBlack', 'field at 8/16 black, art palette restored', 1],
                                 ['triRing', 'transition-rayquaza-ring.png frame t//3 every 3 frames, t=0..39', 40],
                                 ['blackHoleVibrate', 'BG0 off: field (8/16 black) shown outside a black disc at (120,80); radius per frame in paths.rayquazaHole.vibrate', len(vib)],
                                 ['blackHoleGrow', 'disc grows (paths.rayquazaHole.grow) to radius 160 -> all black', len(grow)]],
                          notes='VBlankCB_Rayquaza scrolls BG0 to the second tilemap screen for the ring; the disc is WIN0 with WININ=0 (black backdrop inside).'),
            REGI=dict(art={'REGIROCK': tr_urls['regirock'], 'REGICE': tr_urls['regice'], 'REGISTEEL': tr_urls['registeel']},
                      steps='paths.patternWeave.frames: per frame the art (BG0) is alpha-blended over the field with EVA=bg0Eva/16 on the art and '
                            'EVB=fieldEvb/16 on the field; each scanline y of the art is shifted horizontally by Sin((sinIndex + y*132) & 255, amplitude) '
                            '(Sin(i,a) = a*sin(i*pi/128)); then a black circular mask (WIN0, outside = black) centred (120,80) shrinks with circleRadius to 0.',
                      frames=len(weave)),
            BLUR=dict(steps=blur_timeline(), notes='Mosaic (size = value px blocks) on all field BGs, stepping every 5 frames; at step 10 a palette fade to black starts (+3/16 per frame); ends when the fade finishes.'),
            GRID_SQUARES='not exported (Mew / wild table only)',
            fade=dict(rule='gflib/palette.c BeginNormalPaletteFade(delay): blend coefficient moves 2/16 every (delay+1) frames; negative delay -> (2+|delay|)/16 per frame'),
        ),
        balls=dict(
            images=ball_urls, frameSize=[16, 16], frames=['closed', 'open', 'blank (tile 8 is empty: the ball is hidden while the mon is absorbed)'], openFadeColor=ball_fade,
            source='pokeball.c gBallSpriteTemplates/sBallAnimSequences/sAffineAnim_BallRotate, battle_anim_throw.c',
            throw=dict(start=[32, 80], target='enemy (x, 40-16) = (176, 24)', frames=34, arcAmplitude=-40, path='paths.throw'),
            open=dict(anim='frame 1 x5 then frame 2 x5', particles='Poke/Great/Safari: 16 particles (one per frame) radiating in 8 directions, radius +2/frame to 50 '
                      '(ball-particles.png frames 0,1,2,0(h-flipped),2,1 looping 1 frame each); Master: 16 stars at once in two ellipses rotating 8/256 turn per frame for 51 frames (frame 3)',
                      bgFlash='BG palettes 1-3 fade to white 0->16->0 (+2/frame)', monTint='enemy palette blends toward openFadeColor 0->16/16 over 17 frames',
                      shrink='enemy affine param 256 -> 1152 (+32/frame, 28 frames) => scale 1 -> 0.22 while rising to the ball, then invisible'),
            close='frame 1 x5, frame 0 x5', bounce='drops 40 px; 4 bounces with amplitude 40,30,20,10 (Cos-shaped, speeds up each bounce)',
            shake=dict(waitBefore=30, between=31, perShake='roll right 8 frames (3/256 turn per frame, x +1 px every ~1.5 frames), pivot 1 frame, roll left 13, roll right 5, then pause',
                       angleUnit='1/256 turn = 1.40625 deg'),
            capture=dict(afterLastShake=dict(click=40, starsAndDarken=40, undarken=60, fanfare=95, monDestroyed=315),
                         darken='ball palette blended 6/16 black at 40, faded 6 -> 0 (+2 every 3 frames) from 60', stars='paths.captureStars',
                         fadeOut='at 315 the ball blends to white and alpha-fades over 32 frames (SpriteCB_Ball_FadeOut)'),
            failure='SpriteCB_Ball_Release: 30 frames after the last shake the ball opens (particles) and the mon re-emerges',
            notes='Ball sprites are 16x16, drawn centred on (x, y) with double-size affine (rotation about the centre). Timings from SpriteCB_Ball_Wobble_Step/_Capture_Step.'),
        sendOut=dict(source='battle_controller_player.c PlayerHandleIntroTrainerBallThrow/Task_StartSendOutAnim, pokeball.c DoPokeballSendOutAnimation/SpriteCB_PlayerMonSendOut_2/SpriteCB_ReleaseMonFromBall/HandleBallAnimEnd',
                     playerMon=dict(x=72, y='80 + backPicYOffset (sprite centre)'), ballStart=[24, 68], delay='32 frames after the trainer starts sliding out',
                     emerge='mon scale 0x28/0x100 -> 1x (+0x12 per frame, 12 frames), y offset 16 px decreasing 288/256 px per frame; ball hidden when its open anim ends',
                     path='paths.sendOut.bySpecies[species].frames', note='ball target y = monY + 24 per pokeball.c; ball OAM priority 2 is behind the text box BG0 (priority 0) near the bottom'),
        backSprites=dict(species=backs, size=[64, 64], source='pokeemerald-expansion graphics/pokemon/<species>/back.png + normal/shiny.pal',
                         notes='Player mon sprite centre = (72, 80 + backPicYOffset); top-left = (40, 48 + backPicYOffset).'),
    )
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    seen, srcs = set(), []
    for s in ui.sources:
        if s['url'] not in seen: seen.add(s['url']); srcs.append(s)
    (OUT / 'sources.json').write_text(json.dumps(srcs, indent=1) + '\n', encoding='utf-8')
    print('battle ok', len(backgrounds), 'backgrounds', len(srcs), 'sources')
    if mock_dir:
        mock(Path(mock_dir), data, fonts, throw, tev, stars)


# ------------------------------------------------------------------------------------------------- verification

def mock(d, data, fonts, throw, tev, stars):
    d.mkdir(parents=True, exist_ok=True)
    pub = PORTFOLIO / 'public'
    load = lambda u: Image.open(pub / u.lstrip('/')).convert('RGBA')
    tb, hb = data['textbox'], data['healthbox']
    for env, label in (('grass', 'msg'), ('cave', 'action'), ('groudon', 'msg'), ('kyogre', 'action'), ('rayquaza', 'msg')):
        f = load(data['backgrounds']['envs'][env]['bg'])
        px = f.load()
        for y in range(8, 72):  # enemy placeholder: 64x64 centred on (176, 40)
            for x in (144, 207): px[x, y] = (255, 0, 255, 255)
        for x in range(144, 208):
            for y in (8, 71): px[x, y] = (255, 0, 255, 255)
        back = load(data['backSprites']['species']['greninja']['src'])
        f.alpha_composite(back, (40, 48 + data['backSprites']['species']['greninja']['backPicYOffset']))
        f.alpha_composite(load(hb['images']['opponent']), tuple(hb['opponent']['topLeft']))
        f.alpha_composite(load(hb['images']['player']), tuple(hb['player']['topLeft']))
        green = load(hb['images']['hpGreen']); yellow = load(hb['images']['hpYellow'])
        for i in range(6): f.alpha_composite(green.crop((64, 0, 72, 8)), (hb['opponent']['hpBar'][0] + i * 8, hb['opponent']['hpBar'][1]))
        for i in range(6): f.alpha_composite(yellow.crop((8 * (8 if i < 2 else 3 if i == 2 else 0), 0, 8 * (8 if i < 2 else 3 if i == 2 else 0) + 8, 8)), (hb['player']['hpBar'][0] + i * 8, hb['player']['hpBar'][1]))
        t = hb['text']; c = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
        fonts['small'].draw(f, encode('DIALGA') + [(c(t['male']),), CHARMAP['♂']], *hb['opponent']['name'], c(t['fg']), c(t['shadow']))
        fonts['small'].draw(f, [0x105] + encode('70'), hb['opponent']['level'][0] + 5, hb['opponent']['level'][1], c(t['fg']), c(t['shadow']))
        fonts['small'].draw(f, encode('GRENINJA') + [(c(t['male']),), CHARMAP['♂']], *hb['player']['name'], c(t['fg']), c(t['shadow']))
        fonts['small'].draw(f, [0x105] + encode('50'), hb['player']['level'][0] + 5, hb['player']['level'][1], c(t['fg']), c(t['shadow']))
        fonts['small'].draw(f, encode(' 72/'), *hb['player']['hpCurrent'], c(t['fg']), c(t['shadow']))
        fonts['small'].draw(f, encode('153'), *hb['player']['hpMax'], c(t['fg']), c(t['shadow']))
        f.alpha_composite(load(tb['screens'][label]), (0, 0))
        tt = tb['text']
        if label == 'msg':
            fonts['normal'].draw(f, encode('Wild DIALGA appeared!'), tt['msg']['x'], tt['msg']['y'], c(tt['msg']['fg']), c(tt['msg']['shadow']))
            x, y, w, h = tb['windows']['msg']
            for xx in range(x, x + w): px[xx, y] = px[xx, y + h - 1] = (255, 0, 0, 255)
            for yy in range(y, y + h): px[x, yy] = px[x + w - 1, yy] = (255, 0, 0, 255)
        else:
            a = tt['actionPrompt']
            fonts['normal'].draw(f, encode('What will'), a['x'], a['y'], c(a['fg']), c(a['shadow']))
            fonts['normal'].draw(f, encode('GRENINJA do?'), a['x'], a['y'] + 16, c(a['fg']), c(a['shadow']))
            for name, x, y in tt['actionMenu']['items']:
                fonts['normal'].draw(f, encode(name), x, y, c(tt['actionMenu']['fg']), c(tt['actionMenu']['shadow']))
            f.alpha_composite(load(tb['cursor']['src']), tuple(tb['cursor']['positions'][0]))
        f.resize((W * 3, H * 3), Image.NEAREST).save(d / f'mock-{env}-{label}.png')
    # Throw / shake strip: every 4th frame of the throw on the grass background, plus a close-up strip of shake frames.
    balls = load(data['balls']['images']['poke'])
    frames = [balls.crop((k * 16, 0, k * 16 + 16, 16)) for k in range(3)]
    f = load(data['backgrounds']['envs']['grass']['bg'])
    for i in range(0, len(throw), 3):
        x, y, fr, ang = throw[i]
        spr = frames[fr].rotate(-ang * 360 / 256, resample=Image.NEAREST, expand=True)
        f.alpha_composite(spr, (x - spr.width // 2, y - spr.height // 2))
    for p in stars:
        for x, y, v in p[::3]: f.putpixel((x, y), (255, 255, 0, 255))
    f.resize((W * 3, H * 3), Image.NEAREST).save(d / 'mock-throw-path.png')
    sh = tev['shakes'][0]
    seq = [tev['land'] + k for k in (0, 5, 9)] + list(range(sh['start'], sh['end'], 2))
    strip = Image.new('RGBA', (28 * len(seq), 28), (40, 40, 60, 255))
    for k, i in enumerate(seq):
        x, y, fr, ang = throw[i]
        spr = frames[fr].rotate(-ang * 360 / 256, resample=Image.NEAREST, expand=True)
        ox = 0 if i < tev['rest'][0] and i < sh['start'] else x - tev['rest'][0]
        strip.alpha_composite(spr, (k * 28 + 14 + (ox if i >= sh['start'] else 0) - spr.width // 2, 14 - spr.height // 2))
    strip.resize((strip.width * 5, strip.height * 5), Image.NEAREST).save(d / 'mock-shake-strip.png')
    print('mock written to', d)


if __name__ == '__main__':
    args = sys.argv[1:]
    main(args[args.index('--mock') + 1] if '--mock' in args else None)
