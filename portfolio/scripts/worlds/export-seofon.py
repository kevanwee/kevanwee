"""Seofon's House in Rustboro Flat 1 for the 3DS's Sapphire cartridge: 1F is Kevan's room, 2F the card gallery.
Cutter's House goes back to its Emerald interior (with Brendan and May visiting).

The rooms are built from pokeemerald's own tiles at the pinned revision (Rustboro Flat 1 for the walls and the
stairs, Brendan's house for the room's floor, bed and rug) with Kevan's furniture drawn on top (seofon_art.py: the
desk with the YOASOBI monitor and the Keychron, the T1 chair, the bookcase with the trophies, the coffee table with
the 1971 map, the floor-to-ceiling window at day / sunset / night). The gallery hangs the owner's binder pages and
shows a featured card from each page in a glass case. The rooftop above (Emerald's Lilycove Department Store roof)
has Yangyang at the railing; after her first words each visit her picture pops up and birds sweep in. A Hoopa ring on
2F leads to the museum (seofon_museum.py: FireRed's Pewter Museum with the rest of the owner's cards, a sorted page per stand).

Writes public/rustboro/seofon/*.png, public/rustboro/people/{brendan,may}.png and src/data/seofon.json, which the game
merges over rustboro.json (rooms, door remapping, binder pages). Ica's follower sheet (public/rustboro/mons/ica.png),
Yangyang's sheet, portrait and cutscene picture (public/rustboro/people/yangyang.png, seofon/yangyang-*.png) and the card images (public/rustboro/cards/) are made separately and only referenced here.

Run explicitly: python scripts/worlds/export-seofon.py
"""
import importlib.util, json, sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location('export_rustboro', HERE / 'export-rustboro.py')
er = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(er)
import seofon_art as art
import seofon_museum as museum

PORTFOLIO = HERE.parents[1]
OUT = PORTFOLIO / 'public/rustboro/seofon'
DATA = PORTFOLIO / 'src/data/seofon.json'
RUST = json.loads((PORTFOLIO / 'src/data/rustboro.json').read_text(encoding='utf-8'))
get, EM, legacy = er.get, er.EMERALD, er.legacy
LAYOUTS = json.loads(get(EM, 'data/layouts/layouts.json').read_text())['layouts']
T = 16


class Tiles:
    """A layout's metatiles, drawn the way export-rustboro.py draws maps."""
    def __init__(self, layout_id):
        L = next(l for l in LAYOUTS if l and l['id'] == layout_id); self.L = L
        pri, sec = er.tileset_dir(L['primary_tileset'], 'primary'), er.tileset_dir(L['secondary_tileset'], 'secondary')
        self.mp, self.ms = (legacy.load_metatiles(get(EM, f'{d}/metatiles.bin')) for d in (pri, sec))
        self.ap, self.sa = (legacy.load_attributes(get(EM, f'{d}/metatile_attributes.bin')) for d in (pri, sec))
        def tiles(folder):
            tw, _, _, _, idx = legacy.png_indexed(get(EM, f'{folder}/tiles.png').read_bytes()); return legacy.extract_tiles(idx, tw)
        self.pals = [legacy.parse_jasc_pal(get(EM, f"{pri if i < 6 else sec}/palettes/{i:02d}.pal")) for i in range(13)]
        self.tp, self.ts = tiles(pri), tiles(sec)
        self.blocks = legacy.load_map_data(get(EM, L['blockdata_filepath']), L['width'], L['height'])

    def cell(self, mid):
        img = Image.new('RGBA', (T, T), (0, 0, 0, 0)); refs, attr = legacy.lookup_metatile(mid, self.mp, self.ms, self.ap, self.sa)
        if refs:
            for top in (False, True): er.draw_metatile(img.load(), 0, 0, refs, (attr >> 12) & 0xF, top, self.tp, self.ts, self.pals, {}, 512)
        return img

    def map_cell(self, x, y): return self.cell(self.blocks[y * self.L['width'] + x] & 0x3FF)


BREN = Tiles('LAYOUT_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F')
F1, F2 = Tiles('LAYOUT_RUSTBORO_CITY_FLAT1_1F'), Tiles('LAYOUT_RUSTBORO_CITY_FLAT1_2F')
WALNUT = {(205, 197, 90): (150, 98, 66), (180, 164, 74): (128, 82, 56), (172, 139, 57): (112, 70, 48), (148, 115, 41): (90, 56, 40)}
RUG_TEAL = {(82, 82, 106): (46, 90, 92), (106, 148, 197): (63, 122, 118), (139, 189, 246): (90, 154, 142), (189, 222, 255): (127, 188, 170)}
BED_BEIGE = {(255, 255, 255): (250, 244, 228), (230, 222, 246): (226, 212, 184), (189, 189, 246): (204, 186, 152),
             (148, 148, 197): (170, 150, 116), (139, 189, 246): (236, 226, 200), (189, 222, 255): (246, 238, 216)}


def recolour(img, mapping, box=None):
    px = img.load(); x0, y0, x1, y1 = box or (0, 0, img.width, img.height)
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = px[x, y]
            if c[3] and c[:3] in mapping: px[x, y] = (*mapping[c[:3]], 255)
            elif c[3] and mapping is BED_BEIGE and c[0] - c[2] > 70 and c[0] >= c[1]:   # the bed's orange stripes
                lum = sum(c[:3]) / 3
                px[x, y] = (214, 195, 164, 255) if lum > 150 else (187, 168, 138, 255) if lum > 110 else (156, 138, 110, 255)


def cream(img, box):
    """Flat 1's yellow walls in the room's cream."""
    px = img.load()
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            r, g, b, a = px[x, y]
            if a and r > 150 and g > 140 and b < 120 and abs(r - g) < 40:
                lum = (r + g) / 2
                px[x, y] = (236, 232, 214, 255) if lum > 200 else (214, 208, 184, 255) if lum > 170 else (184, 176, 150, 255)


def grid(tiles, rows):
    g = [[int(v, 16) for v in r.split()] for r in rows.strip().splitlines()]
    im = Image.new('RGBA', (len(g[0]) * T, len(g) * T), (0, 0, 0, 255))
    for y, r in enumerate(g):
        for x, m in enumerate(r): im.alpha_composite(tiles.cell(m), (x * T, y * T))
    return im


def wall_from(flat, cols, plain=6):
    """Flat 1's back wall (rows 0-1) for the given columns: the stairs where Emerald has them (column 2), plain wall
    elsewhere (windows and furniture swapped for the plain wall at column `plain`)."""
    im = Image.new('RGBA', (len(cols) * T, 2 * T), (0, 0, 0, 0))
    for i, x in enumerate(cols):
        for y in range(2): im.alpha_composite(flat.map_cell(x if x in (1, 2, 3) else plain, y), (i * T, y * T))
    cream(im, (0, 0, im.width, im.height)); return im


# ---------------------------------------------------------------- 1F: Kevan's room
ROOM_1F = """
26e 26e 26e 26e 26e 26e 26e 26e 26e 26e 26e 26e 26e 26e
226 226 226 226 226 226 226 226 226 226 226 226 226 226
205 205 205 205 205 205 205 205 205 205 205 205 205 205
201 201 201 201 201 201 201 201 201 201 201 201 201 201
201 201 201 201 201 298 299 299 29a 201 201 201 201 201
201 201 201 201 201 2a0 2a1 2a1 2a2 201 201 201 201 201
201 201 201 201 201 2a8 2a9 2a9 2aa 201 201 201 201 201
201 201 201 201 201 201 202 203 201 201 201 201 201 201
"""
DESK, CHAIR, BOOKCASE, TABLE, BED = (4, 2), (6, 3), (8, 2), (6, 4), (12, 2)

def floor_1f(time):
    room = grid(BREN, ROOM_1F)
    recolour(room, WALNUT)
    recolour(room, RUG_TEAL, (5 * T, 4 * T, 9 * T, 7 * T))
    room.alpha_composite(wall_from(F1, [5, 1, 2, 3]), (0, 0))                 # the stairs wall, protruding on the left
    room.alpha_composite(art.glass_wall(time, w=160).image(), (4 * T, 0))     # the window across the rest
    room.alpha_composite(clock(), (0, 0))                                     # Emerald's wall clock beside the stairs
    room.alpha_composite(art.desk().image(), (DESK[0] * T + 1, 10))
    room.alpha_composite(art.bookcase().image(), (BOOKCASE[0] * T, 2))
    room.alpha_composite(art.coffee_table().image(), (TABLE[0] * T - 1, TABLE[1] * T + 6))
    room.alpha_composite(bed(), (BED[0] * T, BED[1] * T))
    return room


def cut(cell, plains, shadow=False):
    """A metatile's furniture cut off its background: compared pixel by pixel with the plain background tile that
    matches it best (same wall or floor pattern), pixels equal to the background become transparent. With
    `shadow`, the floor's darker shading around the object goes too (yellow wood or checker tones)."""
    best = max(plains, key=lambda pl: sum(cell.getpixel((i, j)) == pl.getpixel((i, j)) for i in range(T) for j in range(T)))
    out = cell.copy(); px = out.load(); bp = best.load()
    for j in range(T):
        for i in range(T):
            r, g, b, a = px[i, j]
            if px[i, j] == bp[i, j] or (shadow and r > 130 and g > 110 and b < 125 and abs(r - g) < 45): px[i, j] = (0, 0, 0, 0)
    return out

def stack(cells):
    im = Image.new('RGBA', (T, T * len(cells)), (0, 0, 0, 0))
    for k, c in enumerate(cells): im.alpha_composite(c, (0, k * T))
    return im

BREN2 = None
def clock():
    """Brendan's bedroom wall clock (pokeemerald, Littleroot Brendan's house 2F), cut off its wall."""
    global BREN2
    BREN2 = BREN2 or Tiles('LAYOUT_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F')
    walls = [BREN2.map_cell(x, y) for x in (1, 3, 4) for y in (0, 1)] + [BREN.cell(0x26e), BREN.cell(0x226)]   # plain wall, never the clock's own column
    return stack([cut(BREN2.map_cell(5, y), walls) for y in (0, 1)])

def plant():
    """Flat 1's potted plant (two tiles tall), cut off its checker floor."""
    floors = [F1.map_cell(x, y) for x in range(2, 6) for y in (5, 6, 7)]
    return stack([cut(F1.map_cell(0, y), floors, shadow=True) for y in (6, 7)])

def bed():
    """Emerald's bed (Brendan's house), cut off its floor and recoloured to Kevan's: beige frame, cream bedding."""
    floors = [BREN.cell(m) for m in (0x201, 0x205, 0x204)]
    im = stack([cut(BREN.cell(m), floors, shadow=True) for m in (0x27c, 0x284, 0x28c)])
    recolour(im, BED_BEIGE)
    return im


def blocked(w, h, cells):
    rows = [['1' if y < 2 else '0' for x in range(w)] for y in range(h)]
    for x, y in cells: rows[y][x] = '1'
    return [''.join(r) for r in rows]


# ---------------------------------------------------------------- 2F: the card gallery
PAGES = ['greninja', 'diancie', 'ceruledge', 'trainers']
PAGE_TITLES = {'greninja': 'GRENINJA', 'diancie': 'DIANCIE', 'ceruledge': 'CERULEDGE', 'trainers': 'TRAINERS'}
# one highlight from each binder page, in a glass case under its page
FEATURED = [(4, 'greninja-6'), (6, 'diancie-6'), (8, 'ceruledge-2'), (10, 'trainers-5')]
FRAME_X = [62 + i * 31 for i in range(4)]
RING_2F = (1, 4)                                          # the ring to the museum (back through it: arrive below it)
# The cards: names and printings (scripts/worlds/cards.json; images in public/rustboro/cards from LimitlessTCG's scans)
CARDS = {k: dict(name=v['name'], set=v.get('set', ''), code=v.get('code', '')) for k, v in json.loads((HERE / 'cards.json').read_text(encoding='utf-8'))['cards'].items()}

def card_image(name):
    return Image.open(PORTFOLIO / 'public/rustboro/cards' / f'{name}.jpg').convert('RGB')

def mini_card(name, w=7, h=8):
    out = Image.new('RGBA', (w + 2, h + 2), (222, 214, 176, 255)); out.paste(card_image(name).resize((w, h), Image.BOX), (1, 1)); return out

def binder_frame(page):
    """One binder page on the wall (31 x 36): a walnut frame around the page's nine cards, 3 x 3, each 9 x 10."""
    im = Image.new('RGBA', (31, 36), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 30, 35), fill=(57, 49, 58, 255)); d.rectangle((1, 1, 29, 34), fill=(74, 41, 33, 255)); d.rectangle((2, 2, 28, 33), fill=(30, 30, 38, 255))
    for i in range(9):
        r, c = divmod(i, 3); im.alpha_composite(mini_card(f'{page}-{i + 1}'), (2 + c * 9, 2 + r * 11))
    d.line((1, 1, 29, 1), fill=(140, 82, 64, 255))
    return im

def display_case(card):
    s = art.Sprite(18, 30)
    s.rect(1, 18, 16, 28, art.WOOD[1], 'base'); s.rect(1, 18, 16, 18, art.WOOD[3], 'base'); s.rect(1, 27, 16, 28, art.WOOD[0], 'base')
    s.outline(art.OUT)
    im = s.image(); d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 16, 17), fill=(190, 226, 240, 255)); d.rectangle((1, 1, 16, 17), outline=(57, 49, 58, 255))
    im.alpha_composite(mini_card(card, 8, 11), (4, 4))
    d.line((3, 3, 3, 15), fill=(255, 255, 255, 255)); d.line((13, 2, 15, 2), fill=(255, 255, 255, 255))
    return im

def floor_2f():
    room = Image.new('RGBA', (14 * T, 8 * T), (0, 0, 0, 255)); px = room.load()
    for y in range(2 * T, room.height):                                  # a soft grey-and-white checker floor
        for x in range(room.width):
            light = ((x // 8) + (y // 8)) % 2 == 0
            px[x, y] = (226, 226, 232, 255) if light else (200, 202, 212, 255)
            if y % 8 == 7 or x % 8 == 7: px[x, y] = (182, 184, 196, 255)
    for x in range(room.width): px[x, 2 * T] = (150, 150, 166, 255); px[x, 2 * T + 1] = (176, 178, 190, 255)
    room.alpha_composite(wall_from(F2, list(range(11))), (0, 0))          # Flat 1's own wall: stairs down at column 2
    room.alpha_composite(wall_from(F1, [1, 2, 3]), (11 * T, 0))             # and Flat 1's stairs up, at the right (to 3F, later)
    d = ImageDraw.Draw(room)
    d.rectangle((4 * T + 4, 2 * T + 4, 11 * T - 4, 8 * T - 1), fill=(63, 122, 118, 255))
    d.rectangle((4 * T + 6, 2 * T + 6, 11 * T - 6, 8 * T - 1), outline=(127, 188, 170, 255))
    for fx, page in zip(FRAME_X, PAGES):
        d.rectangle((fx + 11, 0, fx + 19, 1), fill=(60, 60, 70, 255))
        room.alpha_composite(binder_frame(page), (fx, 1))
    for x, card in FEATURED: room.alpha_composite(display_case(card), (x * T - 1, 3 * T + 2))
    return room


def wallclock():
    """Emerald's wall clock screen (wallclock.c): the face from clock.png + clock_view.bin in the boy's palette
    (male.pal; colour 0 transparent so the AM/PM sun or moon shows through its window), the hand sheet (minute hand,
    hour hand, the AM sun and PM moon) and sClockHandCoords, where each hand sits for every degree."""
    import re, struct
    pal = legacy.parse_jasc_pal(get(EM, 'graphics/wallclock/male.pal'))
    tw, _, _, _, idx = legacy.png_indexed(get(EM, 'graphics/wallclock/clock.png').read_bytes()); tiles = legacy.extract_tiles(idx, tw)
    raw = get(EM, 'graphics/wallclock/clock_view.bin').read_bytes(); entries = struct.unpack(f'<{len(raw) // 2}H', raw)
    face = Image.new('RGBA', (240, 160), (0, 0, 0, 0)); fp = face.load()
    for i, e in enumerate(entries):
        tx, ty = (i % 32) * 8, (i // 32) * 8
        if tx >= 240 or ty >= 160: continue
        tile = tiles[e & 0x3FF]; hf, vf = e >> 10 & 1, e >> 11 & 1
        for y in range(8):
            for x in range(8):
                c = tile[(7 - y) if vf else y][(7 - x) if hf else x]
                if c: fp[tx + x, ty + y] = (*pal[c], 255)
    face.save(OUT / 'clock-face.png', optimize=True)
    hand = Image.open(get(EM, 'graphics/wallclock/hand.png')); hp = hand.load()
    out = Image.new('RGBA', hand.size, (0, 0, 0, 0)); op = out.load()
    for y in range(hand.height):
        for x in range(hand.width):
            c = 15 - round(hp[x, y] / 17)          # gbagfx greyscale is inverted: white is colour 0
            if c: op[x, y] = (*pal[c], 255)
    # the AM sun and PM moon are 16x16 sprites in 1D tile order (tiles 128-131 and 132-135): put each in reading order
    def sprite16(first):
        im = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
        for k in range(4):
            t = first + k; sx, sy = (t % 8) * 8, (t // 8) * 8
            im.alpha_composite(out.crop((sx, sy, sx + 8, sy + 8)), ((k % 2) * 8, (k // 2) * 8))
        return im
    hands = Image.new('RGBA', (64, 160), (0, 0, 0, 0)); hands.alpha_composite(out.crop((0, 0, 64, 128)), (0, 0))
    hands.alpha_composite(sprite16(128), (0, 128)); hands.alpha_composite(sprite16(132), (16, 128))
    hands.save(OUT / 'clock-hands.png', optimize=True)
    src = get(EM, 'src/wallclock.c').read_text(encoding='utf-8'); i = src.index('sClockHandCoords[][2]')
    coords = [[int(a, 0), int(b, 0)] for a, b in re.findall(r'\{\s*(-?0x[0-9a-fA-F]+|-?\d+),\s*(-?0x[0-9a-fA-F]+|-?\d+)\}', src[i:src.index('};', i)])]
    assert len(coords) == 360
    return dict(face='/rustboro/seofon/clock-face.png', hands='/rustboro/seofon/clock-hands.png', backdrop='#%02x%02x%02x' % pal[0],
                centre=[120, 80], coords=coords, minute=[0, 0, 64, 64], hour=[0, 64, 64, 64], am=[0, 128, 16, 16], pm=[16, 128, 16, 16],
                timezone='Asia/Singapore')


# ---------------------------------------------------------------- the rooftop (the house's top floor for now)
ROOF = 'LAYOUT_LILYCOVE_CITY_DEPARTMENT_STORE_ROOFTOP'     # Emerald's Lilycove Department Store rooftop, its people left out
ROOF_STAIRS = (13, 3)                                     # its warp (the stairwell door)
YANG = (8, 2)                                             # Yangyang, at the back railing by the vending machines
# The birds that sweep in once Yangyang has spoken (each visit) (landing tile, where they fly in from in px, delay in frames)
FLOCK = [('pidgey', 6, 2, (-150, -90), 0), ('taillow', 10, 2, (150, -100), 8), ('swablu', 5, 3, (-170, -20), 16),
         ('wingull', 11, 3, (170, -40), 22), ('swellow', 6, 4, (-140, -140), 30), ('starly', 10, 4, (140, -150), 36),
         ('pelipper', 3, 6, (-180, 30), 44), ('fletchling', 12, 5, (180, 10), 50)]

def rooftop():
    """The rooftop's ground and above layers, and its collision, drawn the way export-rustboro.py draws maps."""
    t = Tiles(ROOF); L = t.L; w, h = L['width'], L['height']
    layers = []
    for top in (False, True):
        img = Image.new('RGBA', (w * T, h * T), (0, 0, 0, 0)); px = img.load()
        for y in range(h):
            for x in range(w):
                refs, attr = legacy.lookup_metatile(t.blocks[y * w + x] & 0x3FF, t.mp, t.ms, t.ap, t.sa)
                if refs: er.draw_metatile(px, x * T, y * T, refs, (attr >> 12) & 0xF, top, t.tp, t.ts, t.pals, {}, 512)
        layers.append(img)
    grid = legacy.build_collision_grid(t.blocks, w, h)
    return layers[0], layers[1], [''.join('1' if c else '0' for c in row) for row in grid], w, h


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    clock_data = wallclock()
    for time in ('day', 'sunset', 'night'): floor_1f(time).save(OUT / f'1f-{time}.png', optimize=True)
    art.chair().image().save(OUT / 'chair.png', optimize=True)
    floor_2f().save(OUT / '2f.png', optimize=True)
    empty = Image.new('RGBA', (14 * T, 8 * T), (0, 0, 0, 0)); empty.save(OUT / 'above.png', optimize=True)
    roof_ground, roof_above, roof_blocked, rw, rh = rooftop()
    roof_ground.save(OUT / 'roof.png', optimize=True); roof_above.save(OUT / 'roof-above.png', optimize=True)
    museum_rooms, museum_binders, museum_arrive = museum.build(er, OUT, RING_2F)

    # Brendan and May, visiting Cutter's House (their Emerald overworld sheets)
    people = {}
    for who in ('brendan', 'may'):
        found = er.person(f'OBJ_EVENT_GFX_{who.upper()}', path=f'graphics/object_events/pics/people/{who}/walking.png')
        src = PORTFOLIO / 'public/rustboro/people' / 'walking.png'
        dst = PORTFOLIO / 'public/rustboro/people' / f'{who}.png'
        if src.exists(): src.replace(dst)
        people[who] = (f'/rustboro/people/{who}.png', found[2])

    about = RUST['interiors']['about']
    sx = 2                                                              # Emerald's stairs column (warp at 2,1 on both floors)
    window = [dict(x=x, y=1, text="RUSTBORO glitters through the window.") for x in (7, 10, 11, 12, 13)]
    rooms = {
        'about': dict(
            width=14, height=8, name="SEOFON'S HOUSE", popup='wood',
            ground=f'/rustboro/seofon/1f-day.png', above='/rustboro/seofon/above.png',
            groundByTime={t: f'/rustboro/seofon/1f-{t}.png' for t in ('day', 'sunset', 'night')},
            blocked=blocked(14, 8, [(4, 2), (5, 2), (6, 2), (8, 2), (9, 2), (6, 4), (7, 4), (6, 5), (7, 5), (12, 2), (12, 3), (12, 4)]),
            folk=[dict(about['folk'][0], x=9, y=5, facing='left', moves=True, shiny=True, roam=[8, 3, 13, 7]),     # Teddiursa, the host, wandering
                  dict(about['folk'][1], x=10, y=6, shiny=True, roam=[0, 2, 13, 7]),                              # Froakie
                  dict(id='ica', x=2, y=5, src='/rustboro/mons/ica.png', h=32, facing='down', moves=True, looks=False, mon=True, roam=[0, 2, 4, 7])],
            host=0, exits=[dict(x=6, y=7, to=1), dict(x=7, y=7, to=1)], closed=[],
            warps=[dict(x=sx, y=1, to='about-2f', tx=sx, ty=2, dir='down')],
            seat=dict(x=CHAIR[0], y=CHAIR[1], src='/rustboro/seofon/chair.png', dx=-3, dy=-10),
            # the Keychron's RGB underglow (art.desk: every third pixel of its bottom edge), animated by the game
            rgb=dict(x=DESK[0] * T + 1 + 7, y=10 + 30, n=7, step=3),
            inspect=[
                dict(x=4, y=2, text="A laptop sits open on the desk."),
                dict(x=5, y=2, text="A KEYCHRON K8 PRO, maroon and gold keycaps, its RGB lighting rippling across the keys."),
                dict(x=6, y=2, kind='yoasobi', text="YOASOBI is playing on the monitor."),
                dict(x=8, y=2, kind='trophies', text="Law books line the shelf beside the scales of justice and a holo POKéMON card."),
                dict(x=9, y=2, kind='trophies', text="Law books line the shelf beside the scales of justice and a holo POKéMON card."),
                *[dict(x=x, y=y, text=["A 1971 topographic map of Singapore is spread across the table.",
                                       "A keepsake from the owner's Military Intelligence days."]) for x in (6, 7) for y in (4, 5)],
                *[dict(x=BED[0], y=y, text="A comfy bed. LITTLE ICA's favourite spot.") for y in (2, 3, 4)],
                *window,
                dict(x=0, y=1, kind='clock'),
            ]),
        'about-2f': dict(
            width=14, height=8, name='2F', popup='wood',
            ground='/rustboro/seofon/2f.png', above='/rustboro/seofon/above.png',
            blocked=blocked(14, 8, [(x, y) for x, _ in FEATURED for y in (3, 4)]),
            folk=[dict(id='dratini', x=12, y=5, src='/rustboro/mons/dratini.png', h=32, facing='left', moves=True, looks=False, mon=True, shiny=True, roam=[3, 2, 13, 7])],
            exits=[], closed=[],
            # a Hoopa ring in the corner by the stairs: through it, the museum
            rings=[dict(x=RING_2F[0], y=RING_2F[1], to=museum_arrive['map'], tx=museum_arrive['tx'], ty=museum_arrive['ty'], dir=museum_arrive['dir'],
                        text=["A golden ring is floating in midair… Through it, glass cases glimmer in a grand hall.", "Step through the ring?"])],
            warps=[dict(x=sx, y=1, to='about', tx=sx, ty=2, dir='down'),
                   dict(x=12, y=1, to='about-roof', tx=ROOF_STAIRS[0], ty=ROOF_STAIRS[1] + 1, dir='down')],   # the top floor for now: the roof
            inspect=[
                *[dict(x=x, y=1, kind='binder', page=page) for page, cols in zip(PAGES, ((4, 5), (6, 7), (8, 9), (10, 11))) for x in cols],
                *[dict(x=x, y=y, kind='card', card=card) for x, card in FEATURED for y in (3, 4)],
            ]),
        'about-roof': dict(
            width=rw, height=rh, name='ROOFTOP', popup='wood',
            ground='/rustboro/seofon/roof.png', above='/rustboro/seofon/roof-above.png', blocked=roof_blocked,
            # "Hear the Wind Sing" (Wuthering Waves OST, the official upload: KURO GAMES via YouTube) through YouTube's
            # embed while Seofon is up here; Littleroot's theme instead when the sound is off.
            tube=dict(id='yA8jQc2KneE', title='Hear the Wind Sing'),
            flockLines=['{NAME} is riding the wind.', '{NAME} is preening its feathers.', '{NAME} is keeping close to YANGYANG.'],
            folk=[dict(id='yangyang', x=YANG[0], y=YANG[1], src='/rustboro/people/yangyang.png', h=32, facing='down', moves=False, looks=False, mon=True,
                       portrait='/rustboro/seofon/yangyang-portrait.png', cutscene='/rustboro/seofon/yangyang-cutscene.png')],
            # ...and once her first line each visit is over and her picture has popped up, the birds sweep in
            flock=[dict(id=b, x=x, y=y, src=f'/rustboro/mons/{b}.png', h=32, facing='down', moves=False, looks=True, mon=True, fly=[ox, oy, delay])
                   for b, x, y, (ox, oy), delay in FLOCK],
            exits=[], closed=[],
            warps=[dict(x=ROOF_STAIRS[0], y=ROOF_STAIRS[1], to='about-2f', tx=12, ty=2, dir='down')],
            inspect=[dict(x=x, y=1, text="A vending machine. It's sold out of FRESH WATER.") for x in (9, 10)]),
        **museum_rooms,
        'cutters': dict(
            {k: v for k, v in about.items() if k not in ('folk', 'host')}, name="Cutter's House",
            folk=[dict(id='brendan', x=7, y=5, src=people['brendan'][0], h=people['brendan'][1], facing='left', moves=False, looks=True),
                  dict(id='may', x=9, y=2, src=people['may'][0], h=people['may'][1], facing='down', moves=False, looks=True)]),
    }
    data = dict(
        doors={'1': dict(section='about', name="Seofon's House"), '8': dict(section='cutters', name="Cutter's House")},
        music={'about-roof': 'about', 'about-museum': 'about', 'about-museum-2f': 'about'},   # 1F and 2F have entries in rustboro-music.json (export-music.py MAPS); the roof borrows 1F's
        binders={**{p: dict(title=PAGE_TITLES[p], cards=[dict(src=f'/rustboro/cards/{p}-{i}.jpg', **CARDS[f'{p}-{i}']) for i in range(1, 10)]) for p in PAGES},
                 **museum_binders},
        cards={c: dict(src=f'/rustboro/cards/{c}.jpg', **CARDS[c]) for _, c in FEATURED},
        clock=clock_data,
        rooms=rooms,
    )
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('ok', list(rooms))


if __name__ == '__main__':
    main()
