"""Red Rescue Team's 16 finished team bases (the Pokemon-shaped houses), decoded from pret/pmd-red map data
at the same pinned revision as the Friend Areas (scripts/rescue_scenery.py), with their native animation.

Run explicitly: python scripts/export-team-bases.py. It writes PNGs to public/team-bases/ and the manifest to
src/data/team-bases.json; both are committed, so the site never fetches third-party assets at runtime.
File sets come from pret/pmd-red src/map_files_table.c (MAP_FILE_ID_TEAM_BASE_<SPECIES>_FINAL).
Artwork remains owned by its original rights holders.
"""
import hashlib, io, json, statistics, sys, urllib.request
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rescue_scenery import BASE, REV, bpa_frames, decode, palettes  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('card_residents', Path(__file__).resolve().parent / 'export-card-residents.py')
card_residents = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(card_residents)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public/team-bases'
MANIFEST = ROOT / 'src/data/team-bases.json'
CACHE = Path(__file__).resolve().parent / '.cache/team-bases'
# species: (bpl, bpc, bma, bpa) — map_files_table.c, *_FINAL exteriors.
BASES = {
    'pikachu': ('B01P01C', 'B01P01Cc', 'B01P01Cm', 'B01P01C1'), 'meowth': ('B02P01C', 'B02P01Cc', 'B02P01Cm', 'B02P01C1'),
    'eevee': ('B03P01C', 'B03P01Cc', 'B03P01Cm', 'B03P01C1'), 'skitty': ('B04P01C', 'B04P01Cc', 'B04P01Cm', 'B04P01C1'),
    'squirtle': ('B05P01C', 'B05P01Cc', 'B05P01Cm', 'B05P01C1'), 'totodile': ('B06P01C', 'B06P01Cc', 'B06P01Cm', 'B06P01C1'),
    'mudkip': ('B07P01C', 'B07P01Cc', 'B07P01Cm', 'B07P01C1'), 'psyduck': ('B08P01C', 'B08P01Cc', 'B08P01Cm', 'B08P01C1'),
    'charmander': ('B09P01C', 'B09P01Cc', 'B09P01Cm', 'B09P01C1'), 'torchic': ('B10P01C', 'B10P01Cc', 'B10P01Cm', 'B10P01C1'),
    'cyndaquil': ('B11P01C', 'B11P01Cc', 'B11P01Cm', 'B11P01C1'), 'cubone': ('B12P01C', 'B12P01Cc', 'B12P01Cm', 'B12P01C1'),
    'machop': ('B13P01C', 'B13P01Cc', 'B13P01Cm', 'B13P01C1'), 'bulbasaur': ('B14P01C', 'B14P01Cc', 'B14P01Cm', 'B14P01C1'),
    'chikorita': ('B15P01C', 'B15P01Cc', 'B15P01Cm', 'B15P01C1'), 'treecko': ('B16P01C', 'B16P01Cc', 'B16P01Cm', 'B16P01C1'),
}


# National dex of each base's Pokemon, for its overworld sprite (SpriteCollab packs in public/friend-areas/sprites).
DEX = {'pikachu': 25, 'meowth': 52, 'eevee': 133, 'skitty': 300, 'squirtle': 7, 'totodile': 158, 'mudkip': 258, 'psyduck': 54,
       'charmander': 4, 'torchic': 255, 'cyndaquil': 155, 'cubone': 104, 'machop': 66, 'bulbasaur': 1, 'chikorita': 152, 'treecko': 252}
# The yard shown on the page, in map pixels (x, y, width, height), and the mailbox every layout shares.
CROP = (140, 56, 280, 276)  # the yard: residents' walk grid covers this
# What the page shows (x, y, w, h): the wide view takes in the road junction below the yard (passers-by and
# mail flyers); the narrow one keeps phones at whole-pixel scale. Every base shares the surroundings.
VIEWS = {'wide': (24, 56, 480, 376), 'narrow': (124, 56, 304, 376)}
# Flyers that come to check the mail: Pelipper does the rounds; the others drop by.
FLYERS = {'pelipper': 279, 'wingull': 278, 'swablu': 333, 'taillow': 276, 'hoothoot': 163, 'pidgey': 16,
          'starly': 396, 'natu': 177, 'murkrow': 198, 'chatot': 441, 'pidove': 519}
# Each base's mailbox (x, y, w, h in map pixels), authored against the art (mailbox overlay check).
MAILBOXES = {
    'pikachu': (243, 243, 21, 46), 'meowth': (242, 240, 20, 50), 'eevee': (243, 237, 18, 53), 'skitty': (241, 243, 21, 46),
    'squirtle': (241, 256, 22, 33), 'totodile': (242, 252, 21, 39), 'mudkip': (241, 250, 21, 41), 'psyduck': (243, 248, 18, 42),
    'charmander': (242, 254, 20, 34), 'torchic': (242, 246, 20, 42), 'cyndaquil': (240, 255, 24, 35), 'cubone': (243, 252, 18, 36),
    'machop': (235, 256, 26, 32), 'bulbasaur': (240, 255, 25, 35), 'chikorita': (239, 248, 23, 41), 'treecko': (238, 244, 23, 46),
}
# Where residents may walk, authored per layout family against the art (x0, y0, x1, y1 in map pixels).
# A cell is walkable inside a GROUND rectangle, outside every BLOCK rectangle, with no water and
# clear of the mailbox; the grid is then shrunk by one cell. The five families share one layout each.
FAMILY = {
    'pikachu': 'lawn', 'meowth': 'lawn', 'eevee': 'lawn', 'skitty': 'lawn',
    'squirtle': 'moat', 'totodile': 'moat', 'mudkip': 'moat', 'psyduck': 'moat',
    'charmander': 'hearth', 'torchic': 'hearth', 'cyndaquil': 'hearth',
    'cubone': 'stone', 'machop': 'stone',
    'bulbasaur': 'garden', 'chikorita': 'garden', 'treecko': 'garden',
}
POLE, STUMP = (194, 109, 206, 179), (168, 142, 192, 171)
GROUND = {
    'lawn': [(173, 111, 378, 184), (193, 184, 358, 279), (240, 279, 312, 303), (265, 279, 288, 332)],
    'moat': [(173, 111, 378, 146), (173, 111, 218, 187), (333, 111, 378, 187), (217, 236, 337, 286), (240, 286, 313, 319)],
    'hearth': [(172, 111, 378, 191), (186, 191, 367, 289), (240, 289, 313, 320)],
    'stone': [(173, 111, 378, 191), (194, 191, 357, 286), (240, 286, 312, 304), (266, 286, 287, 313)],
    'garden': [(172, 111, 380, 186), (193, 186, 359, 279), (240, 279, 312, 303), (266, 279, 287, 320)],
}
BLOCK = {
    'lawn': [POLE, STUMP, (220, 129, 334, 221)],
    'moat': [POLE, STUMP, (225, 114, 329, 240)],
    'hearth': [POLE, (221, 121, 329, 225), (166, 159, 192, 186), (360, 159, 387, 186), (190, 222, 217, 250), (190, 254, 217, 281),
               (335, 222, 362, 250), (335, 254, 362, 281), (218, 281, 242, 308), (320, 281, 342, 308), (344, 134, 369, 160)],
    'stone': [POLE, (223, 122, 329, 218), (303, 239, 356, 281)],
    'garden': [POLE, (223, 106, 342, 216), (311, 237, 352, 275)],  # house, clover patch
}
WALK_CELL = 4
OWNER_NEAR = (306, 236)  # beside the door; each base's owner stands at the nearest walkable cell


def walk_grid(species, image, mailbox):
    """Rows of '1' (walkable) / '0' cells over the visible crop, and the owner's spot by the door."""
    x0, y0, w, h = CROP
    cols, rows = w // WALK_CELL, h // WALK_CELL
    family = FAMILY[species]
    water = lambda c: c[2] > 150 and c[2] > c[0] + 60 and c[2] > c[1] + 8
    mx, my, mw, mh = mailbox
    blocks = BLOCK[family] + [(mx - 2, my - 2, mx + mw + 2, my + mh + 2)]
    def open_cell(cx, cy):
        x, y = x0 + cx * WALK_CELL, y0 + cy * WALK_CELL
        corners = [(x, y), (x + WALK_CELL - 1, y), (x, y + WALK_CELL - 1), (x + WALK_CELL - 1, y + WALK_CELL - 1)]
        if not all(any(a <= px <= c and b <= py <= d for a, b, c, d in GROUND[family]) for px, py in corners):
            return False
        if any(a <= x + WALK_CELL and x <= c and b <= y + WALK_CELL and y <= d for a, b, c, d in blocks):
            return False
        return not any(water(image.getpixel((x + i, y + j))) for i in range(WALK_CELL) for j in range(WALK_CELL))
    grid = [[open_cell(cx, cy) for cx in range(cols)] for cy in range(rows)]
    shrunk = [[grid[cy][cx] and all(0 <= cy + b < rows and 0 <= cx + a < cols and grid[cy + b][cx + a]
                                    for a in (-1, 0, 1) for b in (-1, 0, 1)) for cx in range(cols)] for cy in range(rows)]
    centre = lambda cx, cy: (x0 + cx * WALK_CELL + WALK_CELL // 2, y0 + cy * WALK_CELL + WALK_CELL // 2)
    owner = min((centre(cx, cy) for cy in range(rows) for cx in range(cols) if shrunk[cy][cx]),
                key=lambda p: (p[0] - OWNER_NEAR[0]) ** 2 + (p[1] - OWNER_NEAR[1]) ** 2)
    return dict(cell=WALK_CELL, cols=cols, rows=rows, x0=x0, y0=y0, owner=list(owner), grid=[''.join('1' if c else '0' for c in row) for row in shrunk])


# Every layout's flagpole tops out here; the team flag (an ornament sprite in the game) hangs from it.
FLAG_AT = (201, 113)
# The flag: Rescue Team's plain blue ornament flag supplies the six wave frames and fold shading;
# the cloth is recoloured and the site icon (src/app/icon.png) rides the same wave.
GRAPHICS = f'https://raw.githubusercontent.com/pret/pmd-red/{REV}/graphics/ornament/'
FLAG_TEMPLATE, FLAG_TICKS = 'Flag102', 8
CLOTH, OUTLINE = (86, 140, 118), (24, 52, 43)


def fetch_url(url, name, sources):
    path = CACHE / name
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(url, timeout=60).read())
    raw = path.read_bytes()
    sources.append(dict(url=url, sha256=hashlib.sha256(raw).hexdigest()))
    return raw


def build_flag(sources):
    """A waving flag carrying the site icon, on the wave frames and shading of Rescue Team's plain flag."""
    frames = [Image.open(io.BytesIO(fetch_url(f'{GRAPHICS}{FLAG_TEMPLATE}/sprite_{n}.png', f'{FLAG_TEMPLATE}-{n}.png', sources))) for n in range(1, 7)]
    w, h = frames[0].size
    lum = lambda c: .299 * c[0] + .587 * c[1] + .114 * c[2]
    def colour(frame, x, y):
        pal = frame.getpalette(); i = frame.getpixel((x, y))
        return i, tuple(pal[i * 3:i * 3 + 3])
    tops = [[next((y for y in range(h) if colour(f, x, y)[0]), None) for x in range(w)] for f in frames]
    rest = [statistics.median_low([t[x] for t in tops if t[x] is not None] or [0]) for x in range(w)]
    # The icon, shrunk to fit the cloth and reduced to a small palette so it reads as pixel art.
    icon = Image.open(ROOT / 'src/app/icon.png').convert('RGBA')
    icon = icon.crop(icon.getbbox()); icon.thumbnail((19, 16), Image.LANCZOS)
    alpha = icon.getchannel('A').point(lambda a: 255 if a > 110 else 0)
    icon = icon.convert('RGB').quantize(10).convert('RGBA'); icon.putalpha(alpha)
    cloth = [(x, y) for y in range(h) for x in range(w) if colour(frames[0], x, y)[0] and lum(colour(frames[0], x, y)[1]) > 60]
    cx = (min(p[0] for p in cloth) + max(p[0] for p in cloth)) // 2 + 1
    cy = (min(p[1] for p in cloth) + max(p[1] for p in cloth)) // 2
    ex0, ey0 = cx - icon.width // 2, cy - icon.height // 2
    strip = Image.new('RGBA', (w * len(frames), h))
    for k, frame in enumerate(frames):
        lit = [lum(colour(frame, x, y)[1]) for y in range(h) for x in range(w) if colour(frame, x, y)[0] and lum(colour(frame, x, y)[1]) > 60]
        mean = sum(lit) / len(lit)
        for y in range(h):
            for x in range(w):
                i, c = colour(frame, x, y)
                if not i:
                    continue
                if lum(c) <= 60:
                    strip.putpixel((k * w + x, y), OUTLINE + (255,)); continue
                shade = lum(c) / mean
                px = tuple(min(255, round(v * shade)) for v in CLOTH)
                dy = (tops[k][x] - rest[x]) if tops[k][x] is not None else 0
                ix, iy = x - ex0, y - dy - ey0
                on = lambda a, b: 0 <= a < icon.width and 0 <= b < icon.height and icon.getpixel((a, b))[3]
                if on(ix, iy):
                    px = tuple(min(255, round(v * (.82 + .18 * shade))) for v in icon.getpixel((ix, iy))[:3])
                elif any(on(ix + a, iy + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    px = tuple(round(v * .62) for v in px)  # a darker rim, so the pale icon reads on the cloth
                strip.putpixel((k * w + x, y), px + (255,))
    strip.save(OUT / 'flag.png', optimize=True)
    return dict(src='/team-bases/flag.png', x=FLAG_AT[0], y=FLAG_AT[1], w=w, h=h, frames=len(frames), durations=[FLAG_TICKS] * len(frames))


def fetch(name, sources):
    path = CACHE / name
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(BASE + name, timeout=60).read())
    raw = path.read_bytes()
    sources.append(dict(url=BASE + name, sha256=hashlib.sha256(raw).hexdigest()))
    return raw


def export(species, files):
    sources = []
    bpl, bpc, bma, bpa = (fetch(n + ext, sources) for n, ext in zip(files, ('.bpl', '.bpc', '.bma', '.bpa')))
    durations, frames = bpa_frames(bpa)
    base, cycles = palettes(bpl)
    for bank, _, pal_frames in cycles:
        base[bank] = pal_frames[0]  # the native player loads the first palette frame on its first update

    def render(indices, pals):
        flat = [c for bank in pals for c in bank]
        return Image.frombytes('RGBA', indices.size, bytes(v for i in indices.tobytes() for v in flat[i]))

    first = decode(bpc, bma, frames[0])
    render(first, base).save(OUT / f'{species}.png', optimize=True)
    layers = []
    # Animated tiles: every BPA frame, cropped to the pixels those tiles draw.
    # Built from raw indices: converting the palette image would map every index through its (black) palette.
    marks = decode(bpc, bma, frames[0], extra_only=True)
    mask = Image.frombytes('L', marks.size, bytes(255 if v else 0 for v in marks.tobytes()))
    box = mask.getbbox()
    if box:  # only the visible yard is ever shown, so clip the strip to it
        cx, cy, cw, ch = VIEWS['wide']  # clip to the widest view shown
        box = (max(box[0], cx), max(box[1], cy), min(box[2], cx + cw), min(box[3], cy + ch))
    if box and len(frames) > 1:
        x, y, right, bottom = box
        w, h = right - x, bottom - y
        strip = Image.new('RGBA', (w * len(frames), h))
        for f, tiles in enumerate(frames):
            im = render(decode(bpc, bma, tiles), base).crop(box)
            im.putalpha(mask.crop(box))
            strip.paste(im, (f * w, 0))
        src = f'{species}-tiles.png'
        strip.save(OUT / src, optimize=True)
        layers.append(dict(src=f'/team-bases/{src}', x=x, y=y, w=w, h=h, frames=len(frames), durations=durations))
    # Palette cycles (water, lights), as the Friend Areas play them.
    for bank, ticks, pal_frames in cycles:
        pmask = Image.frombytes('L', first.size, bytes(255 if i // 16 == bank and i % 16 else 0 for i in first.tobytes()))
        pbox = pmask.getbbox()
        if not pbox or len(pal_frames) < 2:
            continue
        x, y, right, bottom = pbox
        w, h = right - x, bottom - y
        strip = Image.new('RGBA', (w * len(pal_frames), h))
        for f, pal in enumerate(pal_frames):
            pals = base.copy(); pals[bank] = pal
            im = render(first, pals).crop(pbox); im.putalpha(pmask.crop(pbox)); strip.paste(im, (f * w, 0))
        src = f'{species}-palette-{bank}.png'
        strip.save(OUT / src, optimize=True)
        layers.append(dict(src=f'/team-bases/{src}', x=x, y=y, w=w, h=h, frames=len(pal_frames), durations=[ticks] * len(pal_frames)))
    return dict(background=f'/team-bases/{species}.png', size=list(first.size), layers=layers,
                mailbox=list(MAILBOXES[species]), walk=walk_grid(species, render(first, base).convert('RGB'), MAILBOXES[species]),
                sources=sources)


OG = ROOT / 'src/assets/og'


def og_stills(bases, sprites):
    """Stills for the link preview (app/opengraph-image.tsx): each yard with its flag and owner, and each
    starter's idle frame for the partner, all doubled with nearest-neighbour so pixels stay crisp."""
    (OG / 'bases').mkdir(parents=True, exist_ok=True); (OG / 'partners').mkdir(parents=True, exist_ok=True)
    x0, y0, w, h = CROP
    flag = Image.open(OUT / 'flag.png').convert('RGBA').crop((0, 0, 32, 24))
    def frame(anim):
        return Image.open(ROOT / 'public' / anim['src'].lstrip('/')).convert('RGBA').crop((0, 0, anim['w'], anim['h']))
    for species, base in bases.items():
        yard = Image.open(OUT / f'{species}.png').convert('RGBA').crop((x0, y0, x0 + w, y0 + h))
        yard.alpha_composite(flag, (FLAG_AT[0] - x0, FLAG_AT[1] - y0))
        idle = sprites[species]['Idle']; ox, oy = base['walk']['owner']
        yard.alpha_composite(frame(idle), (ox - x0 - idle['w'] // 2, oy - y0 - idle['bounds'][0][3]))
        yard.resize((w * 2, h * 2), Image.NEAREST).save(OG / 'bases' / f'{species}.png', optimize=True)
        frame(idle).resize((idle['w'] * 2, idle['h'] * 2), Image.NEAREST).save(OG / 'partners' / f'{species}.png', optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    bases = {}
    for species, files in BASES.items():
        bases[species] = export(species, files)
        print(species, bases[species]['size'], [(l['frames'], l['w'], l['h']) for l in bases[species]['layers']], flush=True)
    flag_sources = []
    flyers = {name: {anim: card_residents.animation(card_residents.SPRITES / str(dex), anim) for anim in ('Walk', 'Idle')}
              for name, dex in FLYERS.items()}
    sprites = {}
    for species, dex in DEX.items():
        folder = card_residents.SPRITES / str(dex)
        if not (folder / 'AnimData.xml').exists():  # Eevee: the Transform Forest pack (public/overworld)
            folder = ROOT / 'public/overworld' / species
        sprites[species] = {name: card_residents.animation(folder, name) for name in ('Idle', 'Walk', 'Sleep')}
    og_stills(bases, sprites)
    MANIFEST.write_text(json.dumps(dict(sourceRevision=REV, animation='BPA tile frames and BPL palette cycles at native durations (60 ticks/s).',
                                        views=VIEWS, flag=build_flag(flag_sources), flagSources=flag_sources, bases=bases, sprites=sprites,
                                        flyers=flyers), indent=1) + '\n')


if __name__ == '__main__':
    main()
