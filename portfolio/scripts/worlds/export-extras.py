"""Extras for the 3DS's Sapphire cartridge: Rustboro's door animations, Pokédex text, Sapphire's title screen and its song.

1. Doors (pokeemerald src/field_door.c). For each Rustboro door in src/data/rustboro.json (stitched coordinates; the
   town starts at row NORTH_ROWS), the metatile under the warp is looked up in sDoorAnimGraphicsTable: its door gfx
   (graphics/door_anims/*.png, 4bpp, 8 tiles = one 16x32 frame per 0x100 bytes), the per-tile palette numbers
   (tileset palettes: 0-5 primary, 6-12 secondary, as the field BG uses them) and the sound (DOOR_SOUND_NORMAL ->
   SE_DOOR, DOOR_SOUND_SLIDING -> SE_SLIDING_DOOR). Frames are written as a horizontal strip. A frame replaces BOTH
   layers of the two cells (DrawDoorMetatileAt draws a COVERED metatile: door tiles on the bottom layer, tile 0 on the
   top layer), so the map's 'above' layer there must be hidden while a frame shows. Colour 0 is the BG backdrop
   (palette 0 colour 0), drawn opaque as the hardware does. sDoorOpenAnimFrames / sDoorCloseAnimFrames: {time, offset}
   with offset 0xFFFF = the closed map tiles (frame -1 here) and offset/0x100 = frame index. AnimateDoorFrame draws a
   frame when its counter is 0 and moves on when the counter reaches `time`, so each frame shows for time + 1 game
   frames; the durations written are those game frames (59.7275 Hz). SE_SLIDING_DOOR is rendered with export-sfx.py's
   pipeline and the SEs' shared gain (re-derived here over every SE export-sfx renders plus this one).
2. Pokédex text: for each species folder in rustboro.json "mons", pokeemerald's own entry (src/data/pokemon/
   pokedex_text.h via pokedex_entries.h, matched by .natDexNum) for national dex 1-386, else pokeemerald-expansion's
   species_info .description (COMPOUND_STRING or a shared gXxxPokedexText). Line breaks are the game's "\n".
3. Sapphire's title screen (pret/pokeruby src/title_screen.c, SAPPHIRE + ENGLISH build), decoded into layers for the
   240x160 screen in its final state (Task_TitleScreenPhase3), with the intro (phases 1-2) described frame by frame.
4. Its song: m4aSongNumStart(0x19D) = song table entry 413 = mus_title, rendered with export-music.py's m4a engine
   pointed at pokeruby's sound data (one voice_groups.inc, mks4agb keysplit tables, its own samples).

Outputs are committed (public/rustboro/doors, public/rustboro/title, public/rustboro/music/ruby_mus_title.mp3,
public/rustboro/sfx/se_sliding_door.mp3, src/data/extras.json; sources in public/rustboro/title/sources.json).
Run explicitly: python scripts/worlds/export-extras.py [--sheet DIR] [--skip-audio]
"""
import argparse, hashlib, importlib.util, json, re, struct, sys, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PORTFOLIO = HERE.parents[1]
CACHE = HERE / '.cache'
DOORS_OUT = PORTFOLIO / 'public/rustboro/doors'
TITLE_OUT = PORTFOLIO / 'public/rustboro/title'
MUSIC_OUT = PORTFOLIO / 'public/rustboro/music'
SFX_OUT = PORTFOLIO / 'public/rustboro/sfx'
DATA = PORTFOLIO / 'src/data/extras.json'
SOURCES = TITLE_OUT / 'sources.json'
RUSTBORO = PORTFOLIO / 'src/data/rustboro.json'
EMERALD_REV = '5eff78649e7170a877b961ef0b3da13b81a16038'
EXPANSION_REV = 'f878591dfb6ae73b1da1eee27115a0461a5c8ffa'
RUBY_REV = '5784633ce4ef7ade1a7f2d2d0c288e3d5e6cdd7f'   # pret/pokeruby master on 2026-12-01
EMERALD = f'https://raw.githubusercontent.com/pret/pokeemerald/{EMERALD_REV}/'
EXPANSION = f'https://raw.githubusercontent.com/rh-hideout/pokeemerald-expansion/{EXPANSION_REV}/'
RUBY = f'https://raw.githubusercontent.com/pret/pokeruby/{RUBY_REV}/'
SUBDIR = {EMERALD: '', EXPANSION: 'expansion', RUBY: 'pokeruby'}
NORTH_ROWS = 24          # export-rustboro.py stitches Route 115's last rows above the town
FPS = 59.7275
sources = {}


def get(base, path):
    local = CACHE / SUBDIR[base] / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(base + path, headers={'User-Agent': 'Mozilla/5.0'})
        local.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    sources.setdefault(base, {}).setdefault(path, hashlib.sha256(local.read_bytes()).hexdigest())
    return local


def text(base, path):
    return get(base, path).read_text(encoding='utf-8')


def jasc(base, path):
    v = text(base, path).split()
    return [tuple(int(x) for x in v[3 + i * 3:6 + i * 3]) for i in range(int(v[2]))]


def tiles_of(img, bpp_mask=0xFF):
    """8x8 tiles of an indexed image, row-major, as (8, 8) arrays of colour indices."""
    a = np.array(img, dtype=np.int32) & bpp_mask
    h, w = a.shape
    return [a[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8] for ty in range(h // 8) for tx in range(w // 8)]


def rgba(idx, pal, transparent0=True):
    """Indexed array -> RGBA image with pal (list of rgb)."""
    lut = np.zeros((256, 4), np.uint8)
    for i, c in enumerate(pal[:256]):
        lut[i] = (*c, 255)
    if transparent0:
        lut[0, 3] = 0
    return Image.fromarray(lut[idx], 'RGBA')


def save(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)


def c_struct_array(src, name):
    body = src[src.index(name):]
    return body[body.index('{') + 1:body.index('};')]


# ---------------------------------------------------------------- 1. doors

def doors():
    src = text(EMERALD, 'src/field_door.c')
    labels = {k: int(v, 16) for k, v in re.findall(r'#define\s+(METATILE_\w+)\s+(0x[0-9A-Fa-f]+)', text(EMERALD, 'include/constants/metatile_labels.h'))}
    gfx = dict(re.findall(r'static const u8 (sDoorAnimTiles_\w+)\[\] = INCGFX_U8\("([^"]+)\.png"', src))
    pals = {k: [int(x) for x in v.split(',')] for k, v in re.findall(r'static const u8 (sDoorAnimPalettes_\w+)\[\] = \{([^}]*)\}', src)}
    frames = {}
    for name in ('sDoorOpenAnimFrames', 'sDoorCloseAnimFrames', 'sBigDoorOpenAnimFrames', 'sBigDoorCloseAnimFrames'):
        rows = re.findall(r'\{\s*(\d+)\s*,\s*(-?(?:0x[0-9A-Fa-f]+|\d+))\s*\}', c_struct_array(src, f'{name}[] ='))
        seq = []
        for t, off in rows:
            t, off = int(t), int(off, 0)
            if t == 0:
                break
            seq.append([-1 if off in (-1, 0xFFFF) else off, t + 1])     # byte offset; frame index once the size is known
        frames[name] = seq
    table = []
    for m in re.finditer(r'\{\s*(METATILE_\w+|0x[0-9A-Fa-f]+)\s*,\s*(DOOR_SOUND_\w+)\s*,\s*(\d)\s*,\s*(sDoorAnimTiles_\w+)\s*,\s*(sDoorAnimPalettes_\w+)\s*\}',
                         c_struct_array(src, 'sDoorAnimGraphicsTable[] =')):
        mt = labels[m.group(1)] if m.group(1).startswith('METATILE') else int(m.group(1), 16)
        table.append(dict(metatile=mt, label=m.group(1), sound=m.group(2), size=int(m.group(3)), tiles=m.group(4), pals=m.group(5)))

    # Rustboro's layout, tilesets and palettes (as export-rustboro.py's load()).
    events = json.loads(text(EMERALD, 'data/maps/RustboroCity/map.json'))
    layout = next(l for l in json.loads(text(EMERALD, 'data/layouts/layouts.json'))['layouts'] if l and l.get('id') == events['layout'])
    w = layout['width']
    blocks = struct.unpack(f'<{w * layout["height"]}H', get(EMERALD, layout['blockdata_filepath']).read_bytes()[:w * layout['height'] * 2])
    snake = lambda n: re.sub(r'(?<!^)(?=[A-Z])|(?<=[a-z])(?=[0-9])', '_', n.replace('gTileset_', '')).lower()
    pri, sec = f'data/tilesets/primary/{snake(layout["primary_tileset"])}', f'data/tilesets/secondary/{snake(layout["secondary_tileset"])}'
    tpal = [jasc(EMERALD, f'{pri if i < 6 else sec}/palettes/{i:02d}.pal') for i in range(13)]
    attrs = [struct.unpack(f'<{len(b) // 2}H', b) for b in (get(EMERALD, f'{d}/metatile_attributes.bin').read_bytes() for d in (pri, sec))]
    behaviours = re.findall(r'^\s*(MB_\w+)\s*(?:=\s*(0x[0-9A-Fa-f]+|\d+))?,', text(EMERALD, 'include/constants/metatile_behaviors.h'), re.M)
    bnames, n = {}, 0
    for nm, val in behaviours:
        n = int(val, 0) if val else n
        bnames[n] = nm
        n += 1
    backdrop = tpal[0][0]

    rb = json.loads(RUSTBORO.read_text(encoding='utf-8'))
    out, anims, report = [], {}, []
    for d in rb['doors']:
        x, y = d['x'], d['y'] - NORTH_ROWS
        mt = blocks[y * w + x] & 0x3FF
        attr = attrs[0][mt] if mt < 512 else attrs[1][mt - 512]
        behaviour = bnames.get(attr & 0xFF, hex(attr & 0xFF))
        entry = next((e for e in table if e['metatile'] == mt), None)
        if entry is None or behaviour != 'MB_ANIMATED_DOOR':
            report.append(f'({d["x"]},{d["y"]}) {d.get("name")}: metatile {mt:#x} {behaviour}: no door animation')
            continue
        key = gfx[entry['tiles']].rsplit('/', 1)[1]
        if key not in anims:
            img = Image.open(get(EMERALD, gfx[entry['tiles']] + '.png'))
            t = tiles_of(img, 0x0F)
            per = 8 * entry['size']
            nframes = len(t) // per
            fw, fh = 16 * entry['size'], 32
            pnums = pals[entry['pals']]
            strip = Image.new('RGBA', (fw * nframes, fh))
            used0 = False
            for f in range(nframes):
                ft = t[f * per:(f + 1) * per]
                # Tile order in a frame: per 16x16 metatile TL, TR, BL, BR; size 1 = top then bottom metatile,
                # size 2 = top-left, bottom-left, top-right, bottom-right (DrawCurrentDoorAnimFrame).
                cells = [(0, 0), (0, 16)] if entry['size'] == 1 else [(0, 0), (0, 16), (16, 0), (16, 16)]
                for c, (cx, cy) in enumerate(cells):
                    for i in range(4):
                        tile = ft[c * 4 + i]
                        pal = list(tpal[pnums[(cy // 16) * 4 + i]])
                        pal[0] = backdrop
                        used0 |= bool((tile == 0).any())
                        strip.alpha_composite(rgba(tile, pal, transparent0=False), (f * fw + cx + (i % 2) * 8, cy + (i // 2) * 8))
            save(strip, DOORS_OUT / f'{key}.png')
            anims[key] = dict(src=f'/rustboro/doors/{key}.png', frameSize=[fw, fh], frames=nframes, palettes=pnums, backdropUsed=used0)
        big = entry['size'] == 2
        idx = lambda seq: [[o if o < 0 else o // (0x100 * entry['size']), t] for o, t in seq]
        out.append(dict(x=d['x'], y=d['y'], src=anims[key]['src'], frameSize=anims[key]['frameSize'],
                        open=idx(frames['sBigDoorOpenAnimFrames' if big else 'sDoorOpenAnimFrames']),
                        close=idx(frames['sDoorCloseAnimFrames']),
                        sound='sliding_door' if entry['sound'] == 'DOOR_SOUND_SLIDING' else 'door'))
        report.append(f'({d["x"]},{d["y"]}) {d.get("name")}: metatile {mt:#x} {entry["label"]} -> {key}, palettes {pals[entry["pals"]]}, '
                      f'{entry["sound"]}')
    return out, anims, report


# ---------------------------------------------------------------- 2. Pokédex text

# Species whose description is built inside a form macro from its arguments (resolved by hand for the base form):
# SILVALLY_SPECIES_INFO(TYPE_NORMAL, ...) -> (type == TYPE_NORMAL ? gSilvallyNormalPokedexText : ...);
# OGERPON_SPECIES_INFO(Teal, ...) -> gOgerpon##Form1##MaskPokedexText.
MACRO_DEX = {'silvally': 'gSilvallyNormalPokedexText', 'ogerpon': 'gOgerponTealMaskPokedexText'}


def c_string(body):
    return ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', body)).replace('\\n', '\n').replace('\\"', '"')


def dex_text():
    gen = '\n'.join(text(EXPANSION, f'src/data/pokemon/species_info/gen_{g}_families.h') for g in range(1, 10))
    shared = text(EXPANSION, 'src/data/pokemon/species_info/shared_dex_text.h')
    shared_syms = {m.group(1): c_string(m.group(2)) for m in re.finditer(r'const u8 (g\w+PokedexText)\[\]\s*=\s*_\((.*?)\);', shared, re.S)}
    blocks = {m.group(1): m.start() for m in re.finditer(r'^\s*\[SPECIES_(\w+)\]\s*=', gen, re.M)}
    starts = sorted(blocks.values())
    macros = {m.group(1): m.group(0) for m in re.finditer(r'^#define\s+(\w+).*?(?<!\\)\n', gen, re.M | re.S)}
    alias = dict(re.findall(r'^\s*SPECIES_(\w+)\s*=\s*SPECIES_(\w+)\s*,', text(EXPANSION, 'include/constants/species.h'), re.M))
    em_text = {m.group(1): c_string(m.group(2)) for m in re.finditer(r'const u8 (g\w+PokedexText)\[\]\s*=\s*_\((.*?)\);', text(EMERALD, 'src/data/pokemon/pokedex_text.h'), re.S)}
    em_entries = text(EMERALD, 'src/data/pokemon/pokedex_entries.h')
    em_by_dex = {m.group(1): m.group(2) for m in re.finditer(r'\[NATIONAL_DEX_(\w+)\]\s*=\s*\{[^}]*?\.description\s*=\s*(g\w+PokedexText)', em_entries, re.S)}
    dex_nums = {m.group(1): i for i, m in enumerate(re.finditer(r'^\s*NATIONAL_DEX_(\w+),', text(EXPANSION, 'include/constants/pokedex.h'), re.M))}
    mons = list(json.loads(RUSTBORO.read_text(encoding='utf-8'))['mons'])
    out, missing, origin = {}, [], {'emerald': 0, 'expansion': 0}
    for name in mons:
        key = name.upper()
        while key in alias:
            key = alias[key]
        if key not in blocks:
            missing.append(f'{name}: no SPECIES_{key}')
            continue
        a = blocks[key]
        body = gen[a:next((s for s in starts if s > a), len(gen))]
        seen = set()
        while '.description' not in body or '.natDexNum' not in body:
            used = [w for w in re.findall(r'\b[A-Z][A-Z0-9_]+\b', body) if w in macros and w not in seen]
            if not used:
                break
            seen.update(used)
            body = body + ''.join(macros[w] for w in used)
        dex = re.search(r'\.natDexNum\s*=\s*NATIONAL_DEX_(\w+)', body)
        dexname = dex.group(1) if dex else None
        if dexname and dex_nums.get(dexname, 999) <= 386 and dexname in em_by_dex:
            out[name] = em_text[em_by_dex[dexname]]
            origin['emerald'] += 1
            continue
        m = re.search(r'\.description\s*=\s*COMPOUND_STRING\((.*?)\)\s*,', body, re.S)
        if m:
            out[name] = c_string(m.group(1))
        elif (m := re.search(r'\.description\s*=\s*(g\w+PokedexText)', body)) and m.group(1) in shared_syms:
            out[name] = shared_syms[m.group(1)]
        elif name in MACRO_DEX and MACRO_DEX[name] in shared_syms:
            out[name] = shared_syms[MACRO_DEX[name]]
        else:
            missing.append(f'{name}: no description')
            continue
        origin['expansion'] += 1
    return out, missing, origin


# ---------------------------------------------------------------- 3. title screen

def sine_table():
    src = text(RUBY, 'src/trig.c')
    body = src[src.index('gSineTable[]'):]
    body = body[:body.index('};')]
    return [int(float(v) * 256) for v in re.findall(r'Q_8_8\((-?[\d.]+)\)', body)]


def bg_map(entries, tiles, pals, w, h):
    """4bpp text BG tilemap (u16 entries) -> RGBA (colour 0 transparent)."""
    canvas = np.zeros((h * 8, w * 8), np.int32) - 1
    for i, e in enumerate(entries[:w * h]):
        t = tiles[e & 0x3FF] if (e & 0x3FF) < len(tiles) else np.zeros((8, 8), np.uint8)
        if e & 0x400: t = t[:, ::-1]
        if e & 0x800: t = t[::-1, :]
        x, y = (i % w) * 8, (i // w) * 8
        canvas[y:y + 8, x:x + 8] = np.where(t > 0, (e >> 12) * 16 + t, -1)
    return canvas   # palette-space indices (bank * 16 + colour), -1 = transparent


def to_rgba(canvas, palette256):
    lut = np.zeros((257, 4), np.uint8)
    for i, c in enumerate(palette256):
        lut[i] = (*c, 255)
    return Image.fromarray(lut[np.where(canvas < 0, 256, canvas)], 'RGBA')


def title():
    T = 'graphics/title_screen/'
    src = text(RUBY, 'src/title_screen.c')
    text(RUBY, 'src/data/graphics.c')         # symbol -> file (pokemon_sapphire / sapphireversion / logo_sapphire / unknown_E9F7E4 / logo_shine palette)
    logo_pal = jasc(RUBY, T + 'logo_sapphire.pal')                 # BG and OBJ palette 0-223
    dark, glow = jasc(RUBY, T + 'kyogre_dark.pal'), jasc(RUBY, T + 'kyogre_glow.pal')   # BG palettes 14, 15
    bgpal = (logo_pal + [(0, 0, 0)] * 256)[:224] + dark + glow
    shine_img = Image.open(get(RUBY, T + 'logo_shine.png'))
    shine_pal = [tuple(shine_img.getpalette()[i:i + 3]) for i in range(0, 48, 3)]   # gTitleScreenLogoShinePalette (OBJ palette 14)

    # BG2: the POKéMON logo, 256-colour affine 256x256 (unknown_E9F7E4.bin: one byte per tile).
    ltiles = tiles_of(Image.open(get(RUBY, T + 'pokemon_sapphire.png')))
    lmap = get(RUBY, 'graphics/unknown/unknown_E9F7E4.bin').read_bytes()
    logo = np.zeros((256, 256), np.int32) - 1
    for i, e in enumerate(lmap[:1024]):
        t = ltiles[e]
        logo[(i // 32) * 8:(i // 32) * 8 + 8, (i % 32) * 8:(i % 32) * 8 + 8] = np.where(t > 0, t, -1)
    ys, xs = np.nonzero(logo >= 0)
    lx0, ly0, lx1, ly1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    logo_c = logo[ly0:ly1, lx0:lx1]
    BG2X, BG2Y = 29, 0                       # REG_BG2X = -29 * 256; BG2Y ends at 0 (phase 2 slides it from -32)
    logo_img = to_rgba(logo_c, bgpal)
    save(logo_img, TITLE_OUT / 'logo.png')
    # The shine sweep: logo pixels under the shine sprite's shape (OBJ window) brightened by BLDY 8/16.
    bright = np.array(logo_img).astype(np.int32)
    bright[..., :3] = bright[..., :3] + ((255 - bright[..., :3]) * 8) // 16
    save(Image.fromarray(bright.astype(np.uint8), 'RGBA'), TITLE_OUT / 'logo-bright.png')
    flash_used = int((logo_c == 26).sum())
    mask = np.array(shine_img) & 15
    save(Image.fromarray(np.where(mask[..., None] > 0, np.array([255, 255, 255, 255], np.uint8), np.zeros(4, np.uint8)).astype(np.uint8), 'RGBA'), TITLE_OUT / 'logo-shine.png')

    # BG0: Kyogre (kyogre.png tiles, kyogre_map 32x20, palette 14 = kyogre_dark; colour 15 is the pulsing markings).
    ktiles = tiles_of(Image.open(get(RUBY, T + 'kyogre.png')), 0x0F)
    kraw = get(RUBY, T + 'kyogre_map.bin').read_bytes()
    kyo = bg_map(struct.unpack(f'<{len(kraw) // 2}H', kraw), ktiles, None, 32, 20)
    marking = kyo == 0xEF
    kyo_base = np.where(marking, -1, kyo)
    kyo_img = to_rgba(kyo_base[:, :240], bgpal)
    save(kyo_img, TITLE_OUT / 'kyogre.png')
    mk = np.zeros((160, 240, 4), np.uint8)
    mk[marking[:, :240]] = (255, 0, 0, 255)
    save(Image.fromarray(mk, 'RGBA'), TITLE_OUT / 'kyogre-markings.png')
    # BG1: the water (water_map 32x32 with palette 15 = kyogre_glow), a wrapping 256x256 text BG.
    wraw = get(RUBY, T + 'water_map.bin').read_bytes()
    water = bg_map(struct.unpack(f'<{len(wraw) // 2}H', wraw), ktiles, None, 32, 32)
    water_img = to_rgba(water, bgpal)
    save(water_img, TITLE_OUT / 'water.png')

    # Sprites. Version banner: 8bpp 64x32 halves (left tile 0, right tile 64 -> png rows 32-63), centres (98, 66) and
    # (162, 66) at VERSION_BANNER_Y_GOAL -> corners (66, 50) and (130, 50); OBJ palette = logo_sapphire.
    ver = np.array(Image.open(get(RUBY, T + 'sapphireversion.png')), np.int32)
    banner = np.concatenate([ver[:32], ver[32:]], axis=1)
    banner = np.where(banner > 0, banner, -1)
    save(to_rgba(banner, logo_pal + [(0, 0, 0)] * 32), TITLE_OUT / 'version.png')
    # PRESS START (anims 0-2) and the copyright (anims 3-7): 32x8 OBJs (shape 1 size 1), 4 tiles apart in press_start.png.
    ps = np.array(Image.open(get(RUBY, T + 'press_start.png')), np.int32) & 15
    ps = np.where(ps > 0, ps, -1)
    shine16 = shine_pal + [(0, 0, 0)] * 240
    save(to_rgba(ps[0:8, 0:96], shine16), TITLE_OUT / 'press-start.png')
    save(to_rgba(ps[0:8, 96:256], shine16), TITLE_OUT / 'copyright.png')

    # Constants from title_screen.c, checked against the source so they cannot drift.
    for needle in ('#define VERSION_BANNER_LEFT_X 98', '#define VERSION_BANNER_RIGHT_X 162', '#define VERSION_BANNER_Y 26',
                   '#define VERSION_BANNER_Y_GOAL 66', 'CreatePressStartBanner(START_BANNER_X, 108)', 'CreateCopyrightBanner(DISPLAY_WIDTH / 2, 148)',
                   'if (sprite->data[1] & 16)', 'REG_BG2X = -29 * 256', 'REG_BLDCNT = 0x2142', 'REG_BLDALPHA = 0x1F0F',
                   'ScanlineEffect_InitWave(0, DISPLAY_HEIGHT, 4, 4, 0, SCANLINE_EFFECT_REG_BG1HOFS, TRUE)', 'sprite->x += 4;',
                   'CreateSprite(&sPokemonLogoShineSpriteTemplate, 0, 68, 0)', 'if (frameNum == 160 || frameNum == 64)',
                   'gTasks[taskId].tCounter = 256', 'gTasks[taskId].tCounter = 144', 'gTasks[taskId].data[5] = 88',
                   'gTasks[taskId].data[3] = -32', 'LoadPalette(&palette, 0xEF, sizeof(palette))', '#define PLTT_BUFFER_INDEX 26',
                   'm4aSongNumStart(0x19D)', 'if ((frameNum % 4) == 0)'):
        assert needle in src, needle
    sine = sine_table()
    wave = [int(sine[(i * 4) & 0xFF] * 4 / 256) for i in range(64)]   # GenerateWave(frequency 4, amplitude 4): C truncation

    layers = [
        dict(id='backdrop', color='#000000', note='PLTT[0]; set to black when the first logo shine ends'),
        dict(id='kyogre', src='/rustboro/title/kyogre.png', x=0, y=0, bg=0, priority=3,
             note='BG0, kyogre_dark palette (14); the markings (colour 15) are a separate layer'),
        dict(id='kyogre-markings', src='/rustboro/title/kyogre-markings.png', x=0, y=0, bg=0,
             colorCycle=dict(color='#ff0000', every=4, period=256,
                             formula='f = frame counter (u8); every 4th frame: i = (f >> 2) & 31; colour = RGB5(i, 0, 0) while (f >> 2) & 32 == 0, else RGB5(31 - i, 0, 0)',
                             opacity='draw the red mask at opacity level / 31 over the black under it'),
             note='UpdateLegendaryMarkingColor: palette 14 colour 15 ramps black -> red over 128 frames and back'),
        dict(id='water', src='/rustboro/title/water.png', x=0, y=0, size=[256, 256], wrap=True, bg=1, priority=2,
             scroll=[0, -0.5], blend=dict(mode='add', alpha=15 / 16, over=['kyogre', 'kyogre-markings', 'backdrop']),
             wave=dict(axis='x', table=wave, linesPerCycle=64, shiftLinesPerFrame=1,
                       formula='per scanline L at frame f: BG1HOFS = table[(L + f) % 64] (positive = content shifted left); the wave travels up one line per frame'),
             note='BG1 (kyogre_glow palette 15). BG1VOFS += 1 every second frame (content moves up 0.5 px/frame, wraps at 256). '
                  'BLDCNT 0x2142 / BLDALPHA 0x1F0F: water = 15/16 water + 16/16 of BG0/backdrop under it (additive)'),
        dict(id='logo', src='/rustboro/title/logo.png', x=int(BG2X + lx0), y=int(BG2Y + ly0), bg=2, priority=1,
             note='BG2, 256-colour affine layer, not blended in the final state'),
        dict(id='version', src='/rustboro/title/version.png', x=98 - 32, y=66 - 16, obj=True,
             note='SAPPHIRE VERSION banner: two 64x32 256-colour OBJs (left/right halves side by side here)'),
        dict(id='press-start', src='/rustboro/title/press-start.png', x=120 - 32 - 16, y=108 - 4, obj=True, blink=16,
             blinkRule='sprite counter c starts at 0 and increments each frame before the test; visible while c & 16 (16 frames hidden, 16 shown)'),
        dict(id='copyright', src='/rustboro/title/copyright.png', x=120 - 64 - 16, y=148 - 4, obj=True, note='always visible'),
    ]
    intro = dict(
        fps=FPS,
        order=['fade in from white (BeginNormalPaletteFade delay 1, 16 -> 0; about 17 frames)',
               'phase 1 (256 frames): only BG2 (logo) and OBJs on, logo at y + 33 (REG_BG2Y = -33 * 256); a shine sweeps when phase 1 '
               'starts (no flash) and again at phase-1 frames 96 and 192 with the backdrop flash',
               'phase 2 (144 frames): logo slides up 1 px every 2nd frame from y + 32 to y (64 frames); the version banner appears after '
               '25 frames at y - 40, drops 1 px/frame to its place (40 frames) while fading in by alpha over 64 frames',
               'phase 3: BG0 (Kyogre) and BG1 (water) switch on, PRESS START and the copyright appear (final layers)'],
        logoStartY=int(33 + ly0), logoSlide=dict(fromY=int(32 + ly0), toY=int(ly0), pxPerFrame=0.5, frames=64),
        shine=dict(src='/rustboro/title/logo-shine.png', bright='/rustboro/title/logo-bright.png', y=68 - 32, size=[64, 64],
                   startX=0 - 32, dx=4, untilCenterX=272, frames=68,
                   effect='OBJ window: inside the shine shape the logo shows brightened by BLDY 8/16 (logo-bright.png)',
                   flash='flash shines: backdrop (and BG palette index 26) goes grey level +2/frame (max 31) while the shine centre x < 120, '
                         f'then -2/frame; set to black when the shine ends. Logo pixels using index 26: {flash_used}'),
        banner=dict(appearAfter=25, fromY=10, toY=50, pxPerFrame=1,
                    alpha='BLDALPHA from gUnknown_08393E64[data5 / 2], data5 = 63 -> 0: EVA 0 -> 16 over 64 frames (EVB 16 -> 0)'),
    )
    # Reference composite (final state, frame 0 of the cycle, markings at full red, PRESS START shown).
    scr = np.zeros((160, 240, 3), np.float64)
    k = np.array(kyo_img).astype(np.float64)
    a = k[..., 3:] / 255
    scr = scr * (1 - a) + k[..., :3] * a
    scr[marking[:, :240]] = (255, 0, 0)
    wv = np.array(water_img).astype(np.float64)
    for L in range(160):
        row = np.roll(wv[L % 256], -wave[L % 64], axis=0)[:240]
        on = row[:, 3] > 0
        scr[L, on] = np.minimum(255, row[on, :3] * 15 / 16 + scr[L, on])
    comp = Image.fromarray(scr.astype(np.uint8), 'RGB').convert('RGBA')
    for lay in layers[4:]:
        comp.alpha_composite(Image.open(PORTFOLIO / 'public' / lay['src'].lstrip('/')), (lay['x'], lay['y']))
    save(comp.convert('RGB'), TITLE_OUT / 'composite.png')
    return dict(size=[240, 160], fps=FPS, layers=layers, intro=intro, composite='/rustboro/title/composite.png',
                source='pret/pokeruby src/title_screen.c (SAPPHIRE, ENGLISH)')


# ---------------------------------------------------------------- 4. audio (sliding door SE, title song)

def load_sfx():
    spec = importlib.util.spec_from_file_location('export_sfx', HERE / 'export-sfx.py')
    sfx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sfx)
    return sfx


def sliding_door(sfx):
    m4a = sfx.m4a
    cfg = m4a.midi_cfg()
    assert 'SE_SLIDING_DOOR' in text(EMERALD, 'src/field_door.c')
    songs = list(dict.fromkeys(s for s, _ in sfx.SE.values())) + ['se_sliding_door']
    renders = {s: sfx.render_se(s, cfg)[0] for s in songs}
    raw_peak = max(float(np.abs(x).max()) for x in renders.values())
    gain = sfx.PEAK / raw_peak
    y = sfx.trim(renders['se_sliding_door'] * gain, m4a.RATE)
    kbps = 64 if np.abs(y[0] - y[1]).max() < 1e-6 else 96
    size, ch = sfx.encode(y, m4a.RATE, kbps, SFX_OUT / 'se_sliding_door.mp3')
    print(f'se_sliding_door: {y.shape[1] / m4a.RATE:.3f}s, SE gain {gain:.3f} (raw peak {raw_peak:.3f}), {kbps} kbps, {size / 1024:.1f} KiB')
    for s in m4a.sources:
        base = EMERALD if s['url'].startswith(EMERALD) else None
        if base:
            sources.setdefault(base, {}).setdefault(s['url'][len(base):], s['sha256'])
    return '/rustboro/sfx/se_sliding_door.mp3', dict(seconds=round(y.shape[1] / m4a.RATE, 3), bytes=size, gain=round(gain, 4))


def ruby_keysplits(src):
    """mks4agb tables: '.set KeySplitTableN, . - K' labels into one byte stream (notes outside a table's range read
    the neighbouring bytes, as on hardware)."""
    mem, labels = [], {}
    for line in src.splitlines():
        line = line.split('@')[0].strip()
        if m := re.match(r'\.set\s+(\w+)\s*,\s*\.\s*-\s*(\d+)', line):
            labels[m.group(1)] = len(mem) - int(m.group(2))
        elif m := re.match(r'\.byte\s+(\d+)', line):
            mem.append(int(m.group(1)))
    return {k: [mem[a + n] if 0 <= a + n < len(mem) else None for n in range(128)] for k, a in labels.items()}


def title_music(m4a):
    """Point export-music's engine at pokeruby and render mus_title once to its end (the game does not loop it)."""
    song_table = text(RUBY, 'sound/song_table.inc')
    songs = re.findall(r'^\s*song\s+(\w+)', song_table, re.M)
    song = songs[0x19D]
    assert song == 'mus_title', song
    m4a.REPO_CACHE[RUBY] = 'pokeruby'
    m4a.EMERALD = RUBY                      # get()/text()/read_song()/midi_cfg() now read pokeruby
    vg_src = text(RUBY, 'sound/voice_groups.inc')
    groups = {m.group(1): m.group(2) for m in re.finditer(r'^(voicegroup\d+)::[^\n]*\n(.*?)(?=^\s*\.align|^voicegroup\d+::|\Z)', vg_src, re.M | re.S)}
    orig_text = m4a.text

    def ruby_text(path):
        if path.startswith('sound/voicegroups/'):
            name = path.rsplit('/', 1)[1].removesuffix('.inc')
            label = name if name.startswith('voicegroup') else 'voicegroup' + name
            if label not in groups:
                raise FileNotFoundError(path)
            return f'voice_group {name}\n' + groups[label]
        return orig_text(path)
    m4a.text = ruby_text
    m4a.DS_SYMBOLS = dict(re.findall(r'(DirectSoundWaveData_\w+)::[^\n]*\n\s*\.incbin\s+"([^"]+)"', text(RUBY, 'sound/direct_sound_data.inc')))
    m4a.PW_SYMBOLS = dict(re.findall(r'(ProgrammableWaveData_\w+)::[^\n]*\n\s*\.incbin\s+"([^"]+)"', text(RUBY, 'sound/programmable_wave_data.inc')))
    m4a.KEYSPLITS = ruby_keysplits(text(RUBY, 'sound/keysplit_tables.inc'))
    m4a._samples.clear(); m4a._groups.clear()
    # The engine tables are Emerald's; pokeruby's are the same data (m4a_tables.c, mid2agb tables.cpp) and the same
    # sound mode (13379 Hz, 5 DirectSound channels, master volume 12, src/libs/m4a.c m4aSoundInit).
    rm = text(RUBY, 'src/libs/m4a.c')
    assert 'SOUND_MODE_FREQ_13379' in rm and '(12 << SOUND_MODE_MASVOL_SHIFT)' in rm and '(5 << SOUND_MODE_MAXCHN_SHIFT)' in rm
    text(RUBY, 'src/libs/m4a_tables.c'); text(RUBY, 'tools/mid2agb/tables.cpp')
    cfg = m4a.midi_cfg()
    eng = m4a.Engine(song, cfg[song])
    assert eng.loop == [None, None], eng.loop       # no "[" "]": the title song plays once, then the intro restarts
    eng.loop = [-1, -1]
    last = max(t for tr in eng.tracks for t in tr.events)
    ring_l, ring_r = np.zeros((m4a.DMA_PERIOD, m4a.PCM_PER_FRAME)), np.zeros((m4a.DMA_PERIOD, m4a.PCM_PER_FRAME))
    ds, cgb, f, end_frame = [], [], 0, None
    RATE = m4a.RATE
    while True:
        eng.frame = f
        eng.tempo_c += eng.tempo_i
        while eng.tempo_c >= 150:
            eng.tick()
            eng.tempo_c -= 150
        eng.cgb_frame()
        ds.append(eng.render_ds(ring_l, ring_r, f))
        a, b = round(f * m4a.FRAME * RATE), round((f + 1) * m4a.FRAME * RATE)
        chunk = np.zeros((2, b - a))
        eng.render_cgb(chunk, 0, b - a)
        cgb.append(chunk)
        f += 1
        if end_frame is None and eng.pos > last:
            end_frame = f                       # every track has hit its end: gMPlayInfo_BGM.status goes 0 here
        if end_frame is not None and not any(c.flags for c in eng.ds + eng.cgb) and not (ring_l.any() or ring_r.any()):
            break
        assert f * m4a.FRAME < 300
    d = np.array(ds)
    ds_l, ds_r = d[:, 0, :].reshape(-1) / 128.0, d[:, 1, :].reshape(-1) / 128.0
    cg = np.concatenate(cgb, axis=1)
    n = cg.shape[1]
    idx = np.minimum((np.arange(n) * m4a.PCM_FREQ / RATE).astype(np.int64), len(ds_l) - 1)
    mix = m4a.dc_block(cg + np.stack([ds_l[idx], ds_r[idx]]), 1.0 - 2 * np.pi * 20 / RATE)
    # Trim trailing silence (keep the release/reverb tail) with a short fade; start at the first sample.
    loud = np.flatnonzero(np.abs(mix).max(0) > 10 ** (-60 / 20))
    end = min(mix.shape[1], loud[-1] + 1 + round(0.05 * RATE))
    mix = mix[:, :end]
    fade = round(0.01 * RATE)
    mix[:, -fade:] *= np.linspace(1, 0, fade)
    mix *= m4a.PEAK / float(np.abs(mix).max())
    dur = mix.shape[1] / RATE
    kbps = next((k for k in (96, 80, 64, 56, 48) if dur * k * 1000 / 8 < 990_000), 48)
    size = m4a.encode_mp3(mix, MUSIC_OUT / f'ruby_{song}.mp3', kbps)
    head = float(np.abs(mix[:, :round(0.01 * RATE)]).max())
    print(f'ruby {song}: voicegroup {cfg[song]["G"]}, vol {eng.mvl}, reverb {eng.reverb}, {len(eng.tracks)} tracks, '
          f'notes {eng.stats["notes_pass1"]}/{eng.midi_notes}, dropped {eng.stats["dropped"]}; sequence ends {end_frame * m4a.FRAME:.2f}s, '
          f'file {dur:.2f}s, {kbps} kbps, {size / 1024:.0f} KiB; first 10 ms peak {head:.3f}')
    for s in m4a.sources:
        for base in (RUBY, EMERALD):
            if s['url'].startswith(base):
                sources.setdefault(base, {}).setdefault(s['url'][len(base):], s['sha256'])
                break
    return dict(src=f'/rustboro/music/ruby_{song}.mp3', loopStart=0.0, loopEnd=round(dur, 4), song=song,
                sequenceEnd=round(end_frame * m4a.FRAME, 4),
                note='pokeruby mus_title has no loop markers: the game plays it once and, when it stops, returns to the intro, '
                     'which leads back to the title and the song from the start. loopEnd is the end of the release tail '
                     '(silence), so the loop is a clean restart, not a musical seam.'), dict(bytes=size, seconds=round(dur, 2), kbps=kbps)


# ---------------------------------------------------------------- contact sheet

def contact_sheet(out_dir, door_anims, title_data):
    out_dir.mkdir(parents=True, exist_ok=True)
    S = 3
    tiles = []
    for key, a in door_anims.items():
        tiles.append((key, Image.open(PORTFOLIO / 'public' / a['src'].lstrip('/'))))
    tiles.append(('composite', Image.open(PORTFOLIO / 'public' / title_data['composite'].lstrip('/'))))
    for lay in title_data['layers']:
        if 'src' in lay:
            tiles.append((lay['id'], Image.open(PORTFOLIO / 'public' / lay['src'].lstrip('/'))))
    tiles.append(('logo-bright', Image.open(TITLE_OUT / 'logo-bright.png')))
    tiles.append(('logo-shine', Image.open(TITLE_OUT / 'logo-shine.png')))
    W = 1100
    x = y = 10; rowh = 0; placed = []
    for name, img in tiles:
        s = S if img.width * S <= 780 else 2
        im = img.convert('RGBA').resize((img.width * s, img.height * s), Image.NEAREST)
        if x + im.width > W - 10:
            x, y, rowh = 10, y + rowh + 24, 0
        placed.append((name, im, x, y)); x += im.width + 16; rowh = max(rowh, im.height)
    sheet = Image.new('RGBA', (W, y + rowh + 30), (60, 60, 70, 255))
    dr = ImageDraw.Draw(sheet)
    for name, im, x, y in placed:
        checker = Image.new('RGBA', im.size, (90, 90, 100, 255))
        cd = ImageDraw.Draw(checker)
        for cy in range(0, im.height, 8):
            for cx in range(0, im.width, 8):
                if (cx // 8 + cy // 8) % 2: cd.rectangle((cx, cy, cx + 7, cy + 7), fill=(120, 120, 130, 255))
        checker.alpha_composite(im)
        sheet.alpha_composite(checker, (x, y + 14))
        dr.text((x, y), name, fill=(255, 255, 255, 255))
    sheet.save(out_dir / 'contact.png')
    print('contact sheet:', out_dir / 'contact.png')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sheet', type=Path, help='write a contact sheet of the images here')
    ap.add_argument('--skip-audio', action='store_true', help='keep the existing audio entries (debugging)')
    args = ap.parse_args()
    door_list, door_anims, report = doors()
    print('\n'.join(report))
    dex, missing, origin = dex_text()
    print(f'dex text: {len(dex)} species ({origin}); missing {missing}')
    title_data = title()
    prev = json.loads(DATA.read_text(encoding='utf-8')) if DATA.exists() else {}
    doc = dict(doors=door_list, doorAnims=door_anims,
               doorTiming='duration = game frames at 59.7275 Hz (field_door.c time + 1); frame -1 = closed (the map\'s own tiles)',
               dexText=dex, title=title_data)
    if args.skip_audio:
        doc['sfx'] = prev.get('sfx', {}); doc['titleMusic'] = prev.get('titleMusic')
    else:
        sfx = load_sfx()
        need_sliding = any(d['sound'] == 'sliding_door' for d in door_list)
        doc['sfx'] = {}
        if need_sliding:
            doc['sfx']['sliding_door'], info = sliding_door(sfx)
        doc['sfx']['door'] = '/rustboro/sfx/se_door.mp3'
        doc['titleMusic'], info = title_music(sfx.m4a)
    doc['sources'] = '/rustboro/title/sources.json'
    DATA.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    if args.skip_audio and SOURCES.exists():
        for g in json.loads(SOURCES.read_text(encoding='utf-8')):
            for p, h in g['files'].items():
                sources.setdefault(g['base'], {}).setdefault(p, h)
    SOURCES.write_text(json.dumps([dict(base=b, files=dict(sorted(f.items()))) for b, f in sources.items()], indent=1) + '\n', encoding='utf-8')
    print(f'extras.json {DATA.stat().st_size / 1024:.0f} KiB; sources {sum(len(f) for f in sources.values())} files')
    if args.sheet:
        contact_sheet(args.sheet, door_anims, title_data)


if __name__ == '__main__':
    main()
