"""Trainer Card and Pokédex art for the Sapphire cartridge's mini-game, decoded from the decomps at pinned revisions.

Composed the way the games compose them:
- Trainer Card (pokeemerald src/trainer_card.c, graphics/trainer_card): the card's screen background (bg.bin on BG2)
  under the card front (front.bin on BG0), both through tiles.png with the 0-star green palettes (green.pal ->
  palettes 0-2), female_bg.pal over palette 1 (the player is a girl) and badges.png's palette in 3. Text is left
  out; the layout records where trainer_card.c prints it (WIN_CARD_TEXT starts at tile 1,1). Badges are the 2x2-tile
  cells of badges.png, the star is tile 143 with star.pal. The portrait is Rosa, Black 2/White 2's heroine:
  fuddlesworth/pokebw2 res/trainers/sprites/front/pkmn_trainer_rosa (TRAINER_SPRITE_PKMN_TRAINER_ROSA). Its
  single.png has misplaced feet, so the complete standing figure on the cell sheet is used, scaled (nearest
  neighbour) to fit Emerald's 64x64 trainer pic, bottom-aligned like Emerald's player pics.
- Pokédex (pokeemerald src/pokedex.c, graphics/pokedex): the list screen (list_underlay.bin on BG3 under list.bin on
  BG1, menu.png, bg_hoenn.pal / bg_national.pal) with the static interface sprites (interface.png: START/MENU,
  SELECT/SEARCH, SEEN/OWN) and the INFO page (info_screen.bin on BG3, screen_select_bar_main.bin on BG1 with INFO
  highlighted as HighlightScreenSelectBarItem does). Seen/own digit sprites are a separate strip.
- Dex front sprites: every species in rustboro.json's mons from pokeemerald-expansion (front.png, or anim_front.png's
  first 64x64 frame, with normal.pal), saved 4-bit indexed with colour 0 transparent. Legendaries met in other eras'
  rooms also get that game's own front sprite: Red/Blue (pokered gfx/pokemon/front, coloured with the SGB palette
  palettes.asm gives the species, the outside white made transparent), FireRed (pokefirered front.png + normal.pal),
  Diamond (pokediamond files/poketool/pokegra/pokegra: per species six members, front at 6n+3 (6n+2 female-only)
  and normal palette at 6n+4; first 80x80 frame) and Black 2 (pokebw2 res/pokemon/<species>/front_single.png).
- Species info (national number, category, height, weight) from pokeemerald-expansion's species_info headers.

Outputs are committed (public/rustboro/card, public/rustboro/dex, src/data/dex-card.json), so nothing is fetched at
runtime. Run explicitly: python scripts/worlds/export-dex-card.py
"""
import hashlib, json, re, struct, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
CARD = PORTFOLIO / 'public/rustboro/card'
DEX = PORTFOLIO / 'public/rustboro/dex'
DATA = PORTFOLIO / 'src/data/dex-card.json'
RUSTBORO = PORTFOLIO / 'src/data/rustboro.json'
CACHE = Path(__file__).resolve().parent / '.cache'

EMERALD = 'https://raw.githubusercontent.com/pret/pokeemerald/5eff78649e7170a877b961ef0b3da13b81a16038/'
FIRERED = 'https://raw.githubusercontent.com/pret/pokefirered/ce6406d8c2eaf46d543c8a2606de0c3cb1951982/'
POKERED = 'https://raw.githubusercontent.com/pret/pokered/1982c0c7c5fee5ce28c6e3406cca1f4dc6b2b9c7/'
DIAMOND = 'https://raw.githubusercontent.com/pret/pokediamond/b623abef1b4dfe204ca50aab42447ac00c134290/'
BW2 = 'https://raw.githubusercontent.com/fuddlesworth/pokebw2/d2cde5a8c886ee729c29145064dfff6f1fe558e6/'
EXPANSION = 'https://raw.githubusercontent.com/rh-hideout/pokeemerald-expansion/f878591dfb6ae73b1da1eee27115a0461a5c8ffa/'
FOLDER = {EMERALD: '', FIRERED: 'pokefirered', POKERED: 'pokered', DIAMOND: 'pokediamond', BW2: 'pokebw2', EXPANSION: 'expansion'}
sources = {}


def get(base, path):
    local = CACHE / FOLDER[base] / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(base + path, headers={'User-Agent': 'portfolio-export'})
        local.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    raw = local.read_bytes()
    sources[base + path] = hashlib.sha256(raw).hexdigest()
    return local


def jasc(base, path):
    lines = get(base, path).read_text().split()
    n = int(lines[2])
    return [tuple(int(v) for v in lines[3 + i * 3:6 + i * 3]) for i in range(n)]


def png_pal(img):
    p = img.getpalette()
    return [tuple(p[i:i + 3]) for i in range(0, len(p), 3)]


def tiles_of(img):
    px, w, h = img.load(), img.width, img.height
    return [[px[tx * 8 + x, ty * 8 + y] for y in range(8) for x in range(8)] for ty in range(h // 8) for tx in range(w // 8)]


def put(canvas, tile, x, y, pal, hflip=False, vflip=False, opaque0=False):
    px = canvas.load()
    for i, c in enumerate(tile):
        c &= 15
        if c == 0 and not opaque0: continue
        tx, ty = i % 8, i // 8
        if hflip: tx = 7 - tx
        if vflip: ty = 7 - ty
        if 0 <= x + tx < canvas.width and 0 <= y + ty < canvas.height:
            px[x + tx, y + ty] = (*pal[c], 255)


def tilemap(base, path):
    raw = get(base, path).read_bytes()
    return list(struct.unpack(f'<{len(raw) // 2}H', raw))


def draw_map(canvas, entries, width, tiles, pals, opaque0, rows=20):
    """A screen of tilemap entries (width entries per row) onto a 240x160 canvas."""
    for i, e in enumerate(entries[:width * rows]):
        x, y = i % width, i // width
        if x < 30 and (e & 0x3FF) < len(tiles):
            put(canvas, tiles[e & 0x3FF], x * 8, y * 8, pals[e >> 12], bool(e & 0x400), bool(e & 0x800), opaque0)


def save4(img, pal, path):
    """An indexed image saved as a 16-colour PNG with colour 0 transparent."""
    out = img.copy()
    flat = [v for c in pal[:16] for v in c]
    out.putpalette(flat + [0] * (768 - len(flat)))
    out.save(path, optimize=True, transparency=0, bits=4)


def save_rgba_indexed(img, path):
    """An RGBA sprite with hard-edged alpha saved as a small palettised PNG (index 0 transparent)."""
    colours = sorted({img.getpixel((x, y))[:3] for y in range(img.height) for x in range(img.width) if img.getpixel((x, y))[3]})
    assert len(colours) <= 255, len(colours)
    index = {c: i + 1 for i, c in enumerate(colours)}
    out = Image.new('P', img.size, 0)
    po, pi = out.load(), img.load()
    for y in range(img.height):
        for x in range(img.width):
            if pi[x, y][3]: po[x, y] = index[pi[x, y][:3]]
    flat = [0, 0, 0] + [v for c in colours for v in c]
    out.putpalette(flat + [0] * (768 - len(flat)))
    out.save(path, optimize=True, transparency=0, bits=4 if len(colours) < 16 else 8)


def trainer_card():
    tiles = tiles_of(Image.open(get(EMERALD, 'graphics/trainer_card/tiles.png')))
    green = jasc(EMERALD, 'graphics/trainer_card/green.pal')
    pals = [green[i * 16:i * 16 + 16] for i in range(3)] + [[(0, 0, 0)] * 16 for _ in range(13)]
    pals[1] = jasc(EMERALD, 'graphics/trainer_card/female_bg.pal')[:16]
    badges = Image.open(get(EMERALD, 'graphics/trainer_card/badges.png'))
    pals[3] = png_pal(badges)[:16]
    pals[4] = jasc(EMERALD, 'graphics/trainer_card/star.pal')[:16]
    # BG2 (priority 3) is the screen behind the card, BG0 (priority 2) the card. Both tilemaps are 30 entries wide.
    card = Image.new('RGBA', (240, 160), (0, 0, 0, 255))
    draw_map(card, tilemap(EMERALD, 'graphics/trainer_card/bg.bin'), 30, tiles, pals, True)
    draw_map(card, tilemap(EMERALD, 'graphics/trainer_card/front.bin'), 30, tiles, pals, False)
    card.convert('RGB').save(CARD / 'front.png', optimize=True)
    # Badge i is tiles 2i, 2i+1 over 16 + 2i, 17 + 2i of badges.png (DrawStarsAndBadgesOnCard).
    bt = tiles_of(badges)
    strip = Image.new('RGBA', (16 * 8, 16), (0, 0, 0, 0))
    for i in range(8):
        for k, (dx, dy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            put(strip, bt[2 * i + (k & 1) + 16 * (k >> 1)], 16 * i + dx, dy, pals[3])
    strip.save(CARD / 'badges.png', optimize=True)
    star = Image.new('RGBA', (8, 8), (0, 0, 0, 0))
    put(star, tiles[143], 0, 0, pals[4])
    star.save(CARD / 'star.png', optimize=True)

    # Rosa's trainer sprite. The cell sheet's complete figure is the right-hand 64x80 block.
    rosa = 'res/trainers/sprites/front/pkmn_trainer_rosa/'
    sheet = Image.open(get(BW2, rosa + 'sheet.png'))
    get(BW2, rosa + 'normal.pal')
    figure = sheet.convert('RGBA').crop((192, 0, 256, 80))
    figure = figure.crop(figure.getbbox())
    native = Image.new('RGBA', (80, 80), (0, 0, 0, 0))
    native.alpha_composite(figure, ((80 - figure.width) // 2, 80 - figure.height - 4))
    save_rgba_indexed(native, CARD / 'portrait-80.png')
    scale = min(64 / figure.width, 64 / figure.height, 1)
    small = figure.resize((max(1, round(figure.width * scale)), max(1, round(figure.height * scale))), Image.NEAREST)
    portrait = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    portrait.alpha_composite(small, ((64 - small.width) // 2, 64 - small.height))
    save_rgba_indexed(portrait, CARD / 'portrait.png')

    widths = json.loads((PORTFOLIO / 'src/data/gen3-ui.json').read_text(encoding='utf-8'))
    colon = widths['widths']['normal'][widths['charmap'][':']]
    win = (8, 8)  # WIN_CARD_TEXT: tilemapLeft 1, tilemapTop 1
    def at(x, y): return [win[0] + x, win[1] + y]
    layout = dict(
        note='Screen pixels (240x160). Text is FONT_NORMAL, dark grey with light grey shadow (sTrainerCardTextColors); '
             'x is the left edge unless "right" (right-aligned to that x) or "center" ([left, width]) is given; y is the text top.',
        name=dict(label='NAME: ', pos=at(16, 33), text='label then the player name in one string'),
        id=dict(label='IDNo.', y=at(0, 9)[1], center=[win[0] + 120, 96], text='"IDNo." + 5-digit ID, centred'),
        money=dict(label='MONEY', pos=at(16, 57), right=win[0] + 128, y=at(0, 57)[1], text='"¥" + amount, right-aligned'),
        pokedex=dict(label='POKéDEX', pos=at(16, 73), right=win[0] + 128, y=at(0, 73)[1], text='caught count, right-aligned'),
        time=dict(label='TIME', pos=at(16, 89), y=at(0, 89)[1], hours=win[0] + 128 - (colon + 30), colon=win[0] + 128 - (colon + 30) + 18,
                  minutes=win[0] + 128 - (colon + 30) + 18 + colon,
                  text='hours right-aligned in 3 digits at "hours", ":" at "colon" (blinks), 2-digit minutes at "minutes"'),
        portrait=dict(pos=[19 * 8 + 1, 5 * 8], size=[64, 64], text='WIN_TRAINER_PIC (tile 19,5) + sTrainerPicOffset Hoenn {1,0}'),
        badges=[[(4 + 3 * i) * 8, 15 * 8] for i in range(8)],
        badgeSize=[16, 16],
        stars=dict(pos=[15 * 8, 7 * 8], step=8, text='one star.png per star, left to right (0-4)'),
    )
    return dict(bg='/rustboro/card/front.png', portrait='/rustboro/card/portrait.png', portraitNative='/rustboro/card/portrait-80.png',
                badges='/rustboro/card/badges.png', badgeOrder='strip of 8 16x16 cells: Stone, Knuckle, Dynamo, Heat, Balance, Feather, Mind, Rain',
                star='/rustboro/card/star.png', layout=layout)


def pokedex():
    tiles = tiles_of(Image.open(get(EMERALD, 'graphics/pokedex/menu.png')))
    textbox = None
    out = {}
    for mode in ('hoenn', 'national'):
        flat = jasc(EMERALD, f'graphics/pokedex/bg_{mode}.pal')
        pals = [flat[i * 16:i * 16 + 16] if i * 16 < len(flat) else [(0, 0, 0)] * 16 for i in range(16)]
        pals = [p + [(0, 0, 0)] * (16 - len(p)) for p in pals]
        # List: BG3 underlay (priority 3), then BG1 list frame (priority 1); BG0's start menu sits offscreen (row 20+).
        lst = Image.new('RGBA', (240, 160), (*pals[0][0], 255))
        draw_map(lst, tilemap(EMERALD, 'graphics/pokedex/list_underlay.bin'), 32, tiles, pals, True)
        draw_map(lst, tilemap(EMERALD, 'graphics/pokedex/list.bin'), 32, tiles, pals, False)
        # Static interface sprites (CreateInterfaceSprites; sprite x,y are centres), palette gPokedexBgHoenn_Pal.
        it = tiles_of(Image.open(get(EMERALD, 'graphics/pokedex/interface.png')))
        spal = [p + [(0, 0, 0)] * 0 for p in [jasc(EMERALD, 'graphics/pokedex/bg_hoenn.pal')[:16]]][0]
        def sprite(tile, w, h, cx, cy, canvas):
            for ty in range(h // 8):
                for tx in range(w // 8):
                    put(canvas, it[tile + ty * (w // 8) + tx], cx - w // 2 + tx * 8, cy - h // 2 + ty * 8, spal)
        for tile, w, h, cx, cy in ((48, 32, 16, 16, 120), (56, 32, 16, 48, 120), (32, 32, 16, 16, 144), (40, 32, 16, 48, 144),
                                   (64, 64, 32, 32, 40), (96, 64, 32, 32, 72)):
            sprite(tile, w, h, cx, cy, lst)
        lst.convert('RGB').save(DEX / f'list-{mode}.png', optimize=True)
        # INFO page: BG3 info_screen.bin, BG1 screen select bar (INFO = palette 2, others palette 4).
        info = Image.new('RGBA', (240, 160), (*pals[0][0], 255))
        draw_map(info, tilemap(EMERALD, 'graphics/pokedex/info_screen.bin'), 32, tiles, pals, True)
        bar = tilemap(EMERALD, 'graphics/pokedex/screen_select_bar_main.bin')
        for i in range(4):
            for j in range(7):
                for k in (1 + i * 7 + j, 1 + i * 7 + j + 0x20):
                    bar[k] = (bar[k] % 0x1000) | (0x2000 if i == 0 else 0x4000)
        draw_map(info, bar, 32, tiles, pals, False, rows=len(bar) // 32)
        info.convert('RGB').save(DEX / f'info-{mode}.png', optimize=True)
        if mode == 'hoenn':
            digits = Image.new('RGBA', (80, 16), (0, 0, 0, 0))
            for d in range(10):
                sprite(128 + 2 * d, 8, 16, d * 8 + 4, 8, digits)
            digits.save(DEX / 'digits.png', optimize=True)
    layout = dict(
        note='Screen pixels (240x160); y is the text top. Sprite positions are the 64x64 pic\'s top-left unless "center" is given.',
        list=dict(
            text='FONT_NARROW, colour TEXT_DYNAMIC_COLOR_6 with light grey shadow',
            rows=[16 * i + 1 - 8 for i in range(11)], selectedRow=5, rowHeight=16,
            ball=17 * 8, number=18 * 8, name=22 * 8, numberFormat='No001',
            caughtBall='graphics/pokedex/caught_ball.png 8x16 at (ball, row - 1) when owned',
            sprite=dict(center=[96, 80], topLeft=[64, 48],
                        neighbours='previous/next species at y 80-53 / 80+53, squashed vertically to 0.71 (affine, SpriteCB_PokedexListMonSprite)'),
            seen=dict(label=[0, 24], digits=[[20, 40], [28, 40], [36, 40]], text='Hoenn layout; digits.png cells 8x16'),
            own=dict(label=[0, 56], digits=[[20, 72], [28, 72], [36, 72]]),
            scrollArrows=[[176, 0], [176, 152]], scrollBar=[226, 16],
            rotatingBalls='two 32x32 Poké Ball halves orbiting (0,80) at radius 40 (left out)',
        ),
        info=dict(
            text='FONT_NORMAL, colour TEXT_DYNAMIC_COLOR_6 with light grey shadow',
            number=[96, 25], numberFormat='No. 001', name=[132, 25], category=[100, 41],
            heightLabel=[96, 57], height=[129, 57], weightLabel=[96, 73], weight=[129, 73],
            description=dict(y=95, align='center', width=240),
            sprite=dict(center=[48, 56], topLeft=[16, 24]),
            footprint=[200, 64],
        ),
    )
    return layout


def gen3_sprites(mons):
    (DEX / 'gen3').mkdir(parents=True, exist_ok=True)
    tree = {t['path'] for t in json.loads((CACHE / 'expansion/tree.json').read_text())['tree']}
    def one_known(name):
        base = f'graphics/pokemon/{name}/'
        src = base + ('front.png' if base + 'front.png' in tree else 'anim_front.png')
        img = Image.open(get(EXPANSION, src))
        save4(img.crop((0, 0, 64, 64)), jasc(EXPANSION, base + 'normal.pal'), DEX / 'gen3' / f'{name}.png')
        return name
    with ThreadPoolExecutor(16) as pool:
        return list(pool.map(one_known, sorted(mons)))


def gen1_sprites(species):
    out = {}
    (DEX / 'gen1').mkdir(parents=True, exist_ok=True)
    names = re.findall(r'^\s*db PAL_(\w+)\s*;\s*(\w+)', get(POKERED, 'data/pokemon/palettes.asm').read_text(), re.M)
    pal_of = {mon.lower(): pal for pal, mon in names}
    rgb = {}
    for m in re.finditer(r'^\s*RGB\s+(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*;\s*PAL_(\w+)',
                         get(POKERED, 'data/sgb/sgb_palettes.asm').read_text(), re.M):
        v = [int(x) for x in m.groups()[:12]]
        rgb[m.group(13)] = [tuple(round(c * 255 / 31) for c in v[i:i + 3]) for i in range(0, 12, 3)]
    for name in species:
        img = Image.open(get(POKERED, f'gfx/pokemon/front/{name}.png')).convert('L')
        cols = rgb[pal_of[name]]
        shade = {255: 0, 170: 1, 85: 2, 0: 3}
        idx = [[shade[min(shade, key=lambda s: abs(s - img.getpixel((x, y))))] for x in range(img.width)] for y in range(img.height)]
        # The battle background is white, as is the sprite's own white: only white reachable from the edge is see-through.
        clear = set(); stack = [(x, y) for x in range(img.width) for y in (0, img.height - 1)] + [(x, y) for y in range(img.height) for x in (0, img.width - 1)]
        while stack:
            x, y = stack.pop()
            if (x, y) in clear or not (0 <= x < img.width and 0 <= y < img.height) or idx[y][x] != 0: continue
            clear.add((x, y)); stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        rgba = Image.new('RGBA', img.size, (0, 0, 0, 0))
        for y in range(img.height):
            for x in range(img.width):
                if (x, y) not in clear: rgba.putpixel((x, y), (*cols[idx[y][x]], 255))
        save_rgba_indexed(rgba, DEX / 'gen1' / f'{name}.png')
        out[name] = dict(src=f'/rustboro/dex/gen1/{name}.png', size=list(img.size), palette=f'PAL_{pal_of[name]}')
    return out


def frlg_sprites(species):
    out = {}
    (DEX / 'frlg').mkdir(parents=True, exist_ok=True)
    for name in species:
        img = Image.open(get(FIRERED, f'graphics/pokemon/{name}/front.png'))
        save4(img.crop((0, 0, 64, 64)), jasc(FIRERED, f'graphics/pokemon/{name}/normal.pal'), DEX / 'frlg' / f'{name}.png')
        out[name] = f'/rustboro/dex/frlg/{name}.png'
    return out


def dp_sprites(species, natdex):
    out = {}
    (DEX / 'dp').mkdir(parents=True, exist_ok=True)
    tree = json.loads(next((CACHE / 'pokediamond').glob('tree-*.json')).read_text())
    have = {t['path'].rsplit('/', 1)[1]: t.get('size', 0) for t in tree['tree'] if t['path'].startswith('files/poketool/pokegra/pokegra/')}
    for name in species:
        n = natdex[name]
        member = next(m for m in (6 * n + 3, 6 * n + 2) if have.get(f'narc_{m:04d}.png', 0))
        img = Image.open(get(DIAMOND, f'files/poketool/pokegra/pokegra/narc_{member:04d}.png'))
        pal = jasc(DIAMOND, f'files/poketool/pokegra/pokegra/narc_{6 * n + 4:04d}.pal')
        save4(img.crop((0, 0, 80, 80)), pal, DEX / 'dp' / f'{name}.png')
        out[name] = f'/rustboro/dex/dp/{name}.png'
    return out


def bw2_sprites(species):
    out = {}
    (DEX / 'bw2').mkdir(parents=True, exist_ok=True)
    for name in species:
        img = Image.open(get(BW2, f'res/pokemon/{name}/front_single.png'))
        save4(img, jasc(BW2, f'res/pokemon/{name}/normal.pal'), DEX / 'bw2' / f'{name}.png')
        out[name] = f'/rustboro/dex/bw2/{name}.png'
    return out


def species_info(mons):
    """{folder: {num, category, height, weight}} from the species_info headers, matching each folder to the first
    species whose front pic comes from it (src/data/graphics/pokemon.h)."""
    gfx = get(EXPANSION, 'src/data/graphics/pokemon.h').read_text()
    folder_of = {}
    for sym, path in re.findall(r'(gMonFrontPic_\w+)\[\]\s*=\s*INCGFX_U32\("graphics/pokemon/([\w/]+)/(?:anim_)?front\.png"', gfx):
        folder_of.setdefault(sym, path)
    consts = get(EXPANSION, 'include/constants/pokedex.h').read_text()
    body = consts[consts.index('enum NationalDexOrder') if 'enum NationalDexOrder' in consts else consts.index('NATIONAL_DEX_NONE'):]
    natnum, n = {}, -1
    for m in re.finditer(r'^\s*(NATIONAL_DEX_\w+)(?:\s*=\s*(\d+))?\s*,', body, re.M):
        n = int(m.group(2)) if m.group(2) else n + 1
        natnum.setdefault(m.group(1), n)
    info, by_dex = {}, {}
    for gen in range(1, 10):
        text = get(EXPANSION, f'src/data/pokemon/species_info/gen_{gen}_families.h').read_text(encoding='utf-8')
        # Families with many forms define their fields in a macro (ARCEUS_SPECIES_INFO(...), UNOWN_MISC_INFO(...)):
        # an entry is read together with the bodies of the macros it invokes.
        macros = {m.group(1): m.group(2) for m in re.finditer(r'#define\s+(\w+)(?:\([^)]*\))?((?:[^\n]*\\\n)+[^\n]*)', text)}
        def expand(body, depth=0):
            if depth > 3: return ''
            return ''.join(macros[n] + expand(macros[n], depth + 1) for n in dict.fromkeys(re.findall(r'\b([A-Z][A-Z0-9_]+)\b', body)) if n in macros)
        for block in re.split(r'\n\s*\[SPECIES_\w+\]\s*=', text)[1:]:
            block = re.split(r'\n#(?:define|if P_FAMILY)', block, maxsplit=1)[0]  # not the next family's macros
            block += expand(block)
            cat = re.search(r'\.categoryName\s*=\s*_\("([^"]*)"\)', block)
            h = re.search(r'\.height\s*=\s*(\d+)', block)
            w = re.search(r'\.weight\s*=\s*(\d+)', block)
            dex = re.search(r'\.natDexNum\s*=\s*(NATIONAL_DEX_\w+)', block)
            if not (cat and h and w and dex): continue
            entry = dict(num=natnum[dex.group(1)], category=cat.group(1).upper(),
                         height=f'{int(h.group(1)) / 10:.1f} m', weight=f'{int(w.group(1)) / 10:.1f} kg')
            by_dex.setdefault(dex.group(1), entry)
            pic = re.search(r'\.frontPic\s*=\s*(gMonFrontPic_\w+)', block)
            folder = folder_of.get(pic.group(1)) if pic else None
            if folder in mons and folder not in info: info[folder] = entry
    for folder in mons - set(info):  # front pics named per form (gMonFrontPic_Unown##letter): match by dex constant
        if f'NATIONAL_DEX_{folder.upper()}' in by_dex: info[folder] = by_dex[f'NATIONAL_DEX_{folder.upper()}']
    return info


def main():
    CARD.mkdir(parents=True, exist_ok=True)
    DEX.mkdir(parents=True, exist_ok=True)
    rust = json.loads(RUSTBORO.read_text(encoding='utf-8'))
    mons = set(rust['mons'])
    eras = {'gen1': [], 'frlg': [], 'dp': [], 'bw2': []}
    for key, room in rust['interiors'].items():
        if not key.startswith('legend-'): continue
        era = room.get('era')  # none: one of Emerald's own maps, so the Gen 3 sprite serves
        if era in eras and room['legend'] not in eras[era]: eras[era].append(room['legend'])

    card = trainer_card()
    layout = pokedex()
    info = species_info(mons)
    missing = sorted(mons - set(info))
    # The ~2000 per-species sprite files are listed beside the sprites, keeping dex-card.json small.
    before = dict(sources)
    done = gen3_sprites(mons)
    per_species = {u: s for u, s in sources.items() if u not in before}
    (DEX / 'gen3' / 'sources.json').write_text(json.dumps([dict(url=u, sha256=s) for u, s in sorted(per_species.items())], indent=0) + '\n', encoding='utf-8')
    for u in per_species: del sources[u]
    sources[EXPANSION + 'graphics/pokemon/<species>/{front.png | anim_front.png, normal.pal}'] = 'per file: /rustboro/dex/gen3/sources.json'
    natdex = {k: v['num'] for k, v in info.items()}
    sprites = dict(gen3='/rustboro/dex/gen3/', gen1=gen1_sprites(eras['gen1']), frlg=frlg_sprites(eras['frlg']),
                   dp=dp_sprites(eras['dp'], natdex), bw2=bw2_sprites(eras['bw2']))
    dex = dict(list='/rustboro/dex/list-hoenn.png', info='/rustboro/dex/info-hoenn.png',
               listNational='/rustboro/dex/list-national.png', infoNational='/rustboro/dex/info-national.png',
               digits='/rustboro/dex/digits.png', layout=layout, sprites=sprites, species=dict(sorted(info.items())))
    DATA.write_text(json.dumps(dict(card=card, dex=dex, sources=[dict(url=u, sha256=s) for u, s in sorted(sources.items())]),
                               indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('card ok;', len(done), 'gen3 sprites;', {k: len(v) for k, v in eras.items()}, 'eras; info', len(info), 'missing', missing)


if __name__ == '__main__':
    main()
