"""Rustboro City for the 3DS's Sapphire cartridge (components/console/RustboroGame.tsx).

Decodes pokeemerald's Rustboro City and the six buildings the portfolio uses at a pinned revision with the
portfolio's legacy renderer (genpokemon/gen_pokemon_roam_mauville.py): each map's ground layer, the layer drawn
above the player (roofs, treetops), metatile collision, door warps, signs and townsfolk (object events with their
Gen 3 sprites; story characters hidden by flags are left out). Tile animation (flowers, water, water edges)
follows pokeemerald's tileset anims: the changing 16px cells are packed into one atlas. The player (Seofon) is drawn with the 'heroine'
field actor from fuddlesworth/pokebw2 at a pinned revision (24 frames: walk 0-11, run 12-23; actor 247 is only
her running sheet). Outputs are committed (public/rustboro, src/data/rustboro.json), so nothing is fetched at
runtime. Run explicitly: python scripts/worlds/export-rustboro.py
"""
import hashlib, importlib.util, json, math, re, struct, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tileset_anims  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
OUT = PORTFOLIO / 'public/rustboro'
DATA = PORTFOLIO / 'src/data/rustboro.json'
CACHE = Path(__file__).resolve().parent / '.cache'
EMERALD_REV = '5eff78649e7170a877b961ef0b3da13b81a16038'
BW2_REV = 'd2cde5a8c886ee729c29145064dfff6f1fe558e6'
EMERALD = f'https://raw.githubusercontent.com/pret/pokeemerald/{EMERALD_REV}/'
BW2 = f'https://raw.githubusercontent.com/fuddlesworth/pokebw2/{BW2_REV}/'
# Which building is which portfolio section, by the door warp's destination map, and who in it speaks for the
# section (the object event's graphics id).
SECTIONS = {
    'MAP_RUSTBORO_CITY_DEVON_CORP_1F': ('Devon Corporation', 'projects', 'RustboroCity_DevonCorp_1F', 'WOMAN_3'),
    'MAP_RUSTBORO_CITY_POKEMON_SCHOOL': ("Trainers' School", 'research', 'RustboroCity_PokemonSchool', 'GENTLEMAN'),
    'MAP_RUSTBORO_CITY_GYM': ('Rustboro Gym', 'experience', 'RustboroCity_Gym', 'ROXANNE'),
    'MAP_RUSTBORO_CITY_POKEMON_CENTER_1F': ('Pokémon Center', 'contact', 'RustboroCity_PokemonCenter_1F', 'NURSE'),
    'MAP_RUSTBORO_CITY_MART': ('Poké Mart', 'media', 'RustboroCity_Mart', 'MART_EMPLOYEE'),
    'MAP_RUSTBORO_CITY_CUTTERS_HOUSE': ("Seofon's House", 'about', 'RustboroCity_CuttersHouse', 'POKEFAN_M'),
}
# Cutter's House is Seofon's House here, about Kevan. Its host is a Pokémon instead of Mr. Cutter (HOST_MON: Teddiursa,
# in his spot, staying put so it can always be found), and the house's other resident gives way to Froakie, who
# wanders the room (HOUSE_MONS). Both shiny, like the owner's (Adventure Record).
HOST_MON = {'about': 'teddiursa'}
HOUSE_MONS = {'about': ['froakie']}
HOST_SPRITE = {}
# Rustboro's own neighbours (its map.json connections), stitched on for room to roam: the south end of Route 115
# above, the north end of Route 104 below and the west end of Route 116 to the right. How much of each is kept:
NORTH_ROWS, SOUTH_ROWS, EAST_COLS = 24, 30, 40
# Pokémon wandering town (follower sprites, by species folder) and where they start (town coordinates).
TOWN_MONS = {'appletun': (20, 33), 'fidough': (12, 48)}
# Where the Hoopa rings lead: Emerald's legendary maps, each with its legendary where the map's object event puts it.
# key: (map, species follower sprite, object event graphics id to stand at, place name)
LEGENDS = {
    'sky-pillar': ('SkyPillar_Top', 'rayquaza', 'RAYQUAZA_STILL', 'SKY PILLAR'),
    'marine-cave': ('MarineCave_End', 'kyogre', 'KYOGRE_FRONT', 'MARINE CAVE'),
    'terra-cave': ('TerraCave_End', 'groudon', 'GROUDON_FRONT', 'TERRA CAVE'),
    'southern-island': ('SouthernIsland_Interior', 'latios', 'VAR_0', 'SOUTHERN ISLAND'),
    'desert-ruins': ('DesertRuins', 'regirock', 'REGIROCK', 'DESERT RUINS'),
    'island-cave': ('IslandCave', 'regice', 'REGICE', 'ISLAND CAVE'),
    'ancient-tomb': ('AncientTomb', 'registeel', 'REGISTEEL', 'ANCIENT TOMB'),
    'faraway-island': ('FarawayIsland_Interior', 'mew', 'MEW', 'FARAWAY ISLAND'),
    'birth-island': ('BirthIsland_Exterior', 'deoxys', 'DEOXYS_TRIANGLE', 'BIRTH ISLAND'),
    'navel-rock-top': ('NavelRock_Top', 'ho_oh', 'HOOH', 'NAVEL ROCK'),
    'navel-rock-bottom': ('NavelRock_Bottom', 'lugia', 'LUGIA', 'NAVEL ROCK'),
}
# More rings, other eras. Legendaries with pixel overworld art of their own meet you in their own game's world:
# Red/Blue's Kanto maps drawn with pokered's tiles, SGB palette and Gen 1 sprites (key: map, map const, tileset,
# species, sprite, SGB palette), and FireRed's Kanto with its own sprites (key: map, species).
POKERED = 'https://raw.githubusercontent.com/pret/pokered/1982c0c7c5fee5ce28c6e3406cca1f4dc6b2b9c7/'
FIRERED = 'https://raw.githubusercontent.com/pret/pokefirered/ce6406d8c2eaf46d543c8a2606de0c3cb1951982/'
SGB = {'PAL_CAVE': [(31, 29, 31), (21, 14, 9), (18, 24, 22), (3, 2, 2)], 'PAL_ROUTE': [(31, 29, 31), (21, 28, 11), (20, 26, 31), (3, 2, 2)]}
GEN1 = {
    'red-seafoam': ('SeafoamIslandsB4F', 'SEAFOAM_ISLANDS_B4F', 'cavern', 'articuno', 'bird', 'PAL_CAVE', 'SEAFOAM ISLANDS'),
    'red-power-plant': ('PowerPlant', 'POWER_PLANT', 'facility', 'zapdos', 'bird', 'PAL_ROUTE', 'POWER PLANT'),
    'red-victory-road': ('VictoryRoad2F', 'VICTORY_ROAD_2F', 'cavern', 'moltres', 'bird', 'PAL_CAVE', 'VICTORY ROAD'),
    'red-cerulean-cave': ('CeruleanCaveB1F', 'CERULEAN_CAVE_B1F', 'cavern', 'mewtwo', 'monster', 'PAL_CAVE', 'CERULEAN CAVE'),
}
FRLG = {
    'fr-mt-ember': ('MtEmber_Summit', 'moltres', 'MT. EMBER'),
    'fr-seafoam': ('SeafoamIslands_B4F', 'articuno', 'SEAFOAM ISLANDS'),
    'fr-power-plant': ('PowerPlant', 'zapdos', 'POWER PLANT'),
    'fr-cerulean-cave': ('CeruleanCave_B1F', 'mewtwo', 'CERULEAN CAVE'),
}
# Diamond/Pearl and Black 2/White 2 legendaries meet you in their own games' maps, rendered top-down from the DS
# models (scripts/worlds/export-ds-maps.py -> src/data/ds-maps.json), with their own field sprites. Later legendaries
# (no pixel overworld art of their own) wait in a fitting Gen 3 map with the expansion's sprites.
# key: (Emerald map, species, sprite, place)
MODERN = {
    'xerneas': ('PetalburgWoods', 'xerneas', 'mon', 'PETALBURG WOODS'),
    'yveltal': ('MtPyre_Summit', 'yveltal', 'mon', 'MT. PYRE'),
    'zygarde': ('ScorchedSlab', 'zygarde', 'mon', 'SCORCHED SLAB'),
    'eternatus': ('SeafloorCavern_Room9', 'eternatus', 'mon', 'SEAFLOOR CAVERN'),
    'miraidon': ('NewMauville_Inside', 'miraidon', 'mon', 'NEW MAUVILLE'),
    'lunala': ('MeteorFalls_StevensCave', 'lunala', 'mon', 'METEOR FALLS'),
}
EXPANSION = 'https://raw.githubusercontent.com/rh-hideout/pokeemerald-expansion/f878591dfb6ae73b1da1eee27115a0461a5c8ffa/'
EXPANSION_TREE = 'https://api.github.com/repos/rh-hideout/pokeemerald-expansion/git/trees/f878591dfb6ae73b1da1eee27115a0461a5c8ffa?recursive=1'

START = (17, 40)  # outside the Pokémon Center
# Story characters (hidden by flags in normal play) stay out; everyone else lives in town.
STORY = {'OBJ_EVENT_GFX_AQUA_MEMBER_M', 'OBJ_EVENT_GFX_SCIENTIST_1', 'OBJ_EVENT_GFX_VAR_0', 'OBJ_EVENT_GFX_ITEM_BALL'}

spec = importlib.util.spec_from_file_location('legacy', ROOT / 'genpokemon/gen_pokemon_roam_mauville.py')
legacy = importlib.util.module_from_spec(spec); spec.loader.exec_module(legacy)
sources = []


def get(base, path):
    local = CACHE / {EXPANSION: 'expansion', POKERED: 'pokered', FIRERED: 'pokefirered'}.get(base, '') / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(urllib.request.urlopen(base + path, timeout=60).read())
    raw = local.read_bytes()
    sources.append(dict(url=base + path, sha256=hashlib.sha256(raw).hexdigest()))
    return local


def tileset_dir(name, kind):
    """gTileset_PokemonCenter -> data/tilesets/secondary/pokemon_center"""
    snake = re.sub(r'(?<!^)(?=[A-Z])|(?<=[a-z])(?=[0-9])', '_', name.replace('gTileset_', '')).lower()  # SeviiIslands123 -> sevii_islands_123
    return f'data/tilesets/{kind}/{snake}'


def person(gfx, path=None):
    """A Gen 3 people sheet (16px wide frames: face down/up/left, walk down x2, up x2, left x2) with palette
    index 0 made transparent; returns its public path and frame height."""
    pic = gfx.replace('OBJ_EVENT_GFX_', '').lower(); sheet = None
    for folder in ([path] if path else ['people', 'people/gym_leaders']):
        try:
            sheet = Image.open(get(EMERALD, folder if path else f'graphics/object_events/pics/{folder}/{pic}.png'))
            break
        except urllib.error.HTTPError:
            continue
    if sheet is None:
        return None
    rgba = sheet.convert('RGBA'); idx = sheet.load(); px = rgba.load()
    for y in range(sheet.height):
        for x in range(sheet.width):
            if idx[x, y] == 0: px[x, y] = (0, 0, 0, 0)
    rgba.save(OUT / 'people' / f'{pic}.png', optimize=True)
    return pic, f'/rustboro/people/{pic}.png', sheet.height


LAYER_NORMAL, LAYER_COVERED, LAYER_SPLIT = 0, 1, 2
ANIM_STEP = 8  # game frames per animation step: every tileset animation used here changes on a multiple of 8


def draw_metatile(px, ox, oy, refs, kind, top, tp, ts, pals, overrides, split):
    """One metatile's layers under (top=False) or over (top=True) the sprites, as field_camera.c's DrawMetatile
    assigns them: bottom tiles under; top tiles over for NORMAL and SPLIT, under for COVERED."""
    parts = ([1] if kind in (LAYER_NORMAL, LAYER_SPLIT) else []) if top else ([0, 1] if kind == LAYER_COVERED else [0])
    for layer in parts:
        for slot in range(4):
            ref = refs[layer * 4 + slot]; num = ref & 0x3FF
            tile = overrides.get(num) or (tp[num] if num < split and num < len(tp) else ts[num - split] if 0 <= num - split < len(ts) else None)
            if tile is None: continue
            pal = pals[(ref >> 12) & 0xF] or [(0, 0, 0)] * 16
            hf, vf = ref & 0x400, ref & 0x800
            for ty in range(8):
                for tx in range(8):
                    c = tile[7 - ty if vf else ty][7 - tx if hf else tx]
                    if c: px[ox + (slot % 2) * 8 + tx, oy + (slot // 2) * 8 + ty] = (*pal[c], 255)


def behaviour_value(base, kind, name):
    consts = get(base, 'include/constants/metatile_behaviors.h').read_text()
    if kind == 'emerald':
        body = consts[consts.index('enum {') + 6:]; body = body[:body.index('}')]; n = 0
        for item in [x.strip() for x in body.split(',') if x.strip()]:
            nm = item.split('=')[0].strip()
            if '=' in item: n = int(item.split('=')[1].strip(), 0)
            if nm == name: return n
            n += 1
    m = re.search(rf'#define {name} (0x[0-9A-Fa-f]+|\d+)', consts)
    return int(m.group(1), 0) if m else None


def water_rows(w, h, behaviour, surf, waterfall):
    """'w' where you'd Surf, 'f' up a waterfall, '.' elsewhere."""
    return [''.join('f' if behaviour(x, y) == waterfall else 'w' if behaviour(x, y) in surf else '.' for x in range(w)) for y in range(h)]


def reachable(room):
    """Tiles Seofon can reach from the arrival tile, walking or surfing (waterfalls climbable)."""
    w, h, water = room['width'], room['height'], room.get('water')
    def ok(x, y): return 0 <= x < w and 0 <= y < h and (room['blocked'][y][x] == '0' or (water and water[y][x] in 'wf'))
    start = tuple(room['arrive']); seen = {start}; queue = [start]
    while queue:
        x, y = queue.pop(0)
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            n = (x + dx, y + dy)
            if n not in seen and ok(*n) and list(n) != room['ring']: seen.add(n); queue.append(n)
    return seen


def perch_reachably(room):
    """Make sure the legendary can be talked to: if no reachable tile is beside it (Ho-Oh atop Navel Rock),
    it moves to the reachable tile nearest where it was (a perch on the edge of where you can go)."""
    legend = room['folk'][0]; lx, ly = legend['x'], legend['y']
    reach = reachable(room)
    if any((lx + dx, ly + dy) in reach for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))): return
    far = [t for t in reach if abs(t[0] - room['arrive'][0]) + abs(t[1] - room['arrive'][1]) >= 3] or list(reach)
    x, y = min(far, key=lambda t: (t[0] - lx) ** 2 + (t[1] - ly) ** 2)
    legend.update(x=x, y=y)
    print('  moved', legend['id'], 'from', (lx, ly), 'to', (x, y), 'so it can be reached')


def surfable_behaviours(base, kind):
    """Behaviour values the game lets you Surf on (so you can't walk there): Emerald's sTileBitAttributes entries
    with TILE_FLAG_SURFABLE, FireRed's sBehaviorSurfable plus its too-fast water."""
    consts = get(base, 'include/constants/metatile_behaviors.h').read_text()
    values = {}
    if kind == 'emerald':
        body = consts[consts.index('enum {') + 6:]; body = body[:body.index('}')]; n = 0
        for item in [x.strip() for x in body.split(',') if x.strip()]:
            name = item.split('=')[0].strip()
            if '=' in item: n = int(item.split('=')[1].strip(), 0)
            values[name] = n; n += 1
        src = get(base, 'src/metatile_behavior.c').read_text()
        names = re.findall(r'\[(MB_\w+)\]\s*=[^,\n]*TILE_FLAG_SURFABLE', src)
    else:
        values = {m.group(1): int(m.group(2), 0) for m in re.finditer(r'#define (MB_\w+) (0x[0-9A-Fa-f]+|\d+)', consts)}
        src = get(base, 'src/metatile_behavior.c').read_text()
        table = src[src.index('sBehaviorSurfable'):]; table = table[:table.index('};')]
        names = re.findall(r'\[(MB_\w+)\]\s*=\s*TRUE', table) + ['MB_FAST_WATER']
    return {values[n] for n in names if n in values}


def anim_cells(w, h, ground_refs, animated):
    """Cells whose under-sprite tiles include an animated tile (ground_refs(x, y) -> the tile refs drawn there)."""
    return [(x, y) for y in range(h) for x in range(w) if any((r & 0x3FF) in animated for r in ground_refs(x, y))]


def save_anim(prefix, cells, frames, ticks):
    """Pack the animated cells' frames (frames[cell][step] = 16x16 image) into one atlas; return the JSON entry."""
    if not cells: return None
    steps = len(frames[0])
    atlas = Image.new('RGBA', (16 * steps, 16 * len(cells)), (0, 0, 0, 0))
    for row, cell_frames in enumerate(frames):
        for k, img in enumerate(cell_frames): atlas.paste(img, (k * 16, row * 16))
    atlas.save(OUT / f'{prefix}anim.png', optimize=True)
    return dict(src=f'/rustboro/{prefix}anim.png', frames=steps, ticks=ticks, cells=[list(c) for c in cells])


def layers(blocks, w, h, mp, ms, ap, sa, tp, ts, pals, overrides, top):
    """Draw a map the way field_camera.c's DrawMetatile layers it. Every metatile's bottom four tiles go under the
    sprites. Its top four go over them for NORMAL and SPLIT metatiles (BG1) and under them for COVERED ones (BG2).
    top=False is everything under the sprites; top=True is the layer over them."""
    img = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)); px = img.load()
    for my in range(h):
        for mx in range(w):
            refs, attr = legacy.lookup_metatile(blocks[my * w + mx] & 0x3FF, mp, ms, ap, sa)
            if refs is None: continue
            kind = (attr >> 12) & 0xF
            if top: parts = [1] if kind in (LAYER_NORMAL, LAYER_SPLIT) else []
            else: parts = [0, 1] if kind == LAYER_COVERED else [0]
            for layer in parts:
                for slot in range(4):
                    ref = refs[layer * 4 + slot]; num = ref & 0x3FF
                    tile = overrides.get(num) or (tp[num] if num < 512 else ts[num - 512] if num - 512 < len(ts) else None)
                    if tile is None or num >= 512 and num - 512 >= len(ts): continue
                    pal = pals[(ref >> 12) & 0xF] or [(0, 0, 0)] * 16
                    hf, vf = ref & 0x400, ref & 0x800
                    for ty in range(8):
                        for tx in range(8):
                            c = tile[7 - ty if vf else ty][7 - tx if hf else tx]
                            if c: px[mx * 16 + (slot % 2) * 8 + tx, my * 16 + (slot // 2) * 8 + ty] = (*pal[c], 255)
    return img


def bw2(path, scale=0.8):
    src = Image.open(path).convert('RGBA'); n = src.width // 32; size = round(32 * scale)
    out = Image.new('RGBA', (32 * n, 32), (0, 0, 0, 0))
    for i in range(n):
        frame = src.crop((i * 32, 0, i * 32 + 32, 32)).resize((size, size), Image.NEAREST)
        out.alpha_composite(frame, (i * 32 + (32 - size) // 2, 32 - size))
    return out


def far_spot(room, start, reach=9):
    """An open tile about `reach` steps' walk from `start` (or the farthest one), for a legendary to wait on."""
    w, h, seen, queue, best = room['width'], room['height'], {tuple(start): 0}, [tuple(start)], tuple(start)
    while queue:
        x, y = queue.pop(0)
        if seen[(x, y)] > seen[best] and seen[best] < reach: best = (x, y)
        for dx, dy in ((0, -1), (1, 0), (-1, 0), (0, 1)):
            n = (x + dx, y + dy)
            if 0 <= n[0] < w and 0 <= n[1] < h and n not in seen and room['blocked'][n[1]][n[0]] == '0':
                seen[n] = seen[(x, y)] + 1; queue.append(n)
    return list(best)


def climax_spot(room, start, ring):
    """Where a legendary should wait in a map that has no spot of its own: the far end of the walk from the ring
    (a summit, an altar, the deepest chamber), on open ground with room all around it so it never blocks a path."""
    w, h = room['width'], room['height']
    def open_(x, y): return 0 <= x < w and 0 <= y < h and room['blocked'][y][x] == '0'
    dist, queue = {tuple(start): 0}, [tuple(start)]
    while queue:
        x, y = queue.pop(0)
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            n = (x + dx, y + dy)
            if n not in dist and open_(*n) and list(n) != ring: dist[n] = dist[(x, y)] + 1; queue.append(n)
    def roomy(t): return sum(open_(t[0] + dx, t[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
    near = {t: d for t, d in dist.items() if d <= 35} or dist  # a walk, not a trek (Route 119 is 140 tiles long)
    best = max(near, key=lambda t: (roomy(t) >= 8, roomy(t) >= 6, near[t]))
    return list(best)


def ring_and_arrival(room, warps):
    """Where the return ring stands and Seofon arrives: by one of the map's warps (or the nearest dry ground to one),
    choosing the spot whose arrival side opens onto the most room, so the ring never seals a corridor."""
    w, h = room['width'], room['height']
    def open_(x, y): return 0 <= x < w and 0 <= y < h and room['blocked'][y][x] == '0'
    def room_from(start, ring):
        seen, queue = {start}, [start]
        while queue and len(seen) < 400:
            x, y = queue.pop(0)
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                n = (x + dx, y + dy)
                if n not in seen and n != ring and open_(*n): seen.add(n); queue.append(n)
        return len(seen)
    spots = []
    for wx, wy in warps:  # the warp, or failing that the nearest open tiles to it
        seen, queue, found = {(wx, wy)}, [(wx, wy)], []
        while queue and len(found) < 6:
            x, y = queue.pop(0)
            if open_(x, y) or (x, y) == (wx, wy): found.append((x, y))
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                n = (x + dx, y + dy)
                if 0 <= n[0] < w and 0 <= n[1] < h and n not in seen: seen.add(n); queue.append(n)
        for rx, ry in found:
            for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0)):
                a_ = (rx + dx, ry + dy)
                if open_(*a_): spots.append((room_from(a_, (rx, ry)), -abs(rx - wx) - abs(ry - wy), [rx, ry], list(a_)))
        if spots and max(s_[0] for s_ in spots) >= 40: break
    if not spots: raise ValueError('no open ground in this map')
    _, _, ring, arrive = max(spots, key=lambda s_: (s_[0], s_[1]))
    return ring, arrive


def empty_above(name, w, h):
    Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)).save(OUT / name, optimize=True)


def gen1_room(key, map_name, const, tileset, species, sprite, palette, place):
    """A Red/Blue map: 32x32 blocks of 8x8 tiles (gfx/blocksets, maps/*.blk), walkable where the bottom-left tile of
    each 16x16 step is in the tileset's passable list (data/tilesets/collision_tile_ids.asm), coloured with the SGB
    palette pokered's SetPal_Overworld picks for it. The legendary keeps its Gen 1 overworld sprite."""
    sizes = get(POKERED, 'constants/map_constants.asm').read_text()
    bw, bh = (int(v) for v in re.search(rf'map_const {const},\s*(\d+),\s*(\d+)', sizes).groups())
    colours = [tuple(round(c * 255 / 31) for c in rgb) for rgb in SGB[palette]]
    def shades(img):  # pokered PNGs are 2bpp greyscale: white is colour 0, black colour 3
        grey = img.convert('L'); return [[3 - round(grey.getpixel((x, y)) / 85) for x in range(grey.width)] for y in range(grey.height)]
    tiles = shades(Image.open(get(POKERED, f'gfx/tilesets/{tileset}.png')))
    per_row = len(tiles[0]) // 8
    bst = get(POKERED, f'gfx/blocksets/{tileset}.bst').read_bytes(); blk = get(POKERED, f'maps/{map_name}.blk').read_bytes()
    coll_text = get(POKERED, 'data/tilesets/collision_tile_ids.asm').read_text()
    label = coll_text.index(f'{tileset.capitalize()}_Coll::')
    passable = {int(v, 16) for v in re.findall(r'\$([0-9a-fA-F]{2})', coll_text[label:].split('\n', 2)[1])}
    ground = Image.new('RGBA', (bw * 32, bh * 32)); px = ground.load()
    w, h = bw * 2, bh * 2
    blocked = [['1'] * w for _ in range(h)]
    gwater = [['.'] * w for _ in range(h)]
    for by in range(bh):
        for bx in range(bw):
            ids = bst[blk[by * bw + bx] * 16:][:16]
            for i, t in enumerate(ids):
                tx, ty = (t % per_row) * 8, (t // per_row) * 8
                for y in range(8):
                    for x in range(8):
                        px[bx * 32 + (i % 4) * 8 + x, by * 32 + (i // 4) * 8 + y] = (*colours[tiles[ty + y][tx + x]], 255)
            for q in range(4):  # the four 16x16 steps of this block
                qx, qy = q % 2, q // 2
                if ids[(qy * 2 + 1) * 4 + qx * 2] in passable: blocked[by * 2 + qy][bx * 2 + qx] = '0'
                elif ids[(qy * 2 + 1) * 4 + qx * 2] == 0x14: gwater[by * 2 + qy][bx * 2 + qx] = 'w'  # Surf (pokered's water tile)
    ground.save(OUT / f'legend-{key}-ground.png', optimize=True); empty_above(f'legend-{key}-above.png', w, h)
    # Water: UpdateMovingBgTiles rotates tile $14's rows right three times, then left, one pixel per update.
    sway = [1, 2, 3, 2, 1, 0, -1, 0]
    water_cells, water_frames = [], []
    for by in range(bh):
        for bx in range(bw):
            ids = bst[blk[by * bw + bx] * 16:][:16]
            for q in range(4):
                qx, qy = q % 2, q // 2
                quad = [ids[(qy * 2 + r) * 4 + qx * 2 + c] for r in range(2) for c in range(2)]
                if 0x14 not in quad: continue
                cf = []
                for shift in sway:
                    img = ground.crop((bx * 32 + qx * 16, by * 32 + qy * 16, bx * 32 + qx * 16 + 16, by * 32 + qy * 16 + 16)); ip = img.load()
                    for i, t in enumerate(quad):
                        if t != 0x14: continue
                        tx, ty = (t % per_row) * 8, (t // per_row) * 8
                        for y in range(8):
                            for x in range(8):
                                ip[(i % 2) * 8 + x, (i // 2) * 8 + y] = (*colours[tiles[ty + y][tx + (x - shift) % 8]], 255)
                    cf.append(img)
                water_cells.append((bx * 2 + qx, by * 2 + qy)); water_frames.append(cf)
    objects = get(POKERED, f'data/maps/objects/{map_name}.asm').read_text()
    warps = [(int(a), int(b)) for a, b in re.findall(r'warp_event\s+(\d+),\s*(\d+)', objects)]
    legend = re.search(rf'object_event\s+(\d+),\s*(\d+),\s*SPRITE_{sprite.upper()},\s*\w+,\s*(\w+)', objects)
    lx, ly, facing = int(legend.group(1)), int(legend.group(2)), legend.group(3).lower()
    sheet = shades(Image.open(get(POKERED, f'gfx/sprites/{sprite}.png')))
    strip = Image.new('RGBA', (16 * (len(sheet) // 16), 16), (0, 0, 0, 0)); sp = strip.load()
    for y in range(len(sheet)):
        for x in range(16):
            c = sheet[y][x]
            if c: sp[(y // 16) * 16 + x, y % 16] = (*colours[c], 255)
    (OUT / 'gen1').mkdir(exist_ok=True); strip.save(OUT / 'gen1' / f'{species}.png', optimize=True)
    room = dict(width=w, height=h, ground=f'/rustboro/legend-{key}-ground.png', above=f'/rustboro/legend-{key}-above.png',
                blocked=[''.join(r) for r in blocked])
    if any(c == 'w' for row in gwater for c in row): room['water'] = [''.join(r) for r in gwater]
    ring, arrive = ring_and_arrival(room, warps)
    anim = save_anim(f'legend-{key}-', water_cells, water_frames, 21)
    if anim: room['anim'] = anim
    room.update(name=place, exits=[], closed=[], ring=ring, arrive=arrive, legend=species, era='gen1',
                folk=[dict(id=species, x=lx, y=ly, src=f'/rustboro/gen1/{species}.png', h=16, facing=facing if facing in ('up', 'down', 'left', 'right') else 'down',
                           moves=False, looks=False, gen1=True)])
    return room


def frlg_room(key, map_name, species, place, layouts):
    """A FireRed map, layered like Emerald's but with FRLG's split (640 primary tiles and metatiles, 7 primary
    palettes) and 32-bit metatile attributes (layer type in bits 29-30). The legendary keeps its FRLG sprite."""
    events = json.loads(get(FIRERED, f'data/maps/{map_name}/map.json').read_text())
    layout = next(l for l in layouts if l and l.get('id') == events['layout'])
    w, h = layout['width'], layout['height']
    raw = get(FIRERED, layout['blockdata_filepath']).read_bytes(); blocks = list(struct.unpack(f'<{w * h}H', raw[:w * h * 2]))
    pri, sec = tileset_dir(layout['primary_tileset'], 'primary'), tileset_dir(layout['secondary_tileset'], 'secondary')
    metas = [legacy.load_metatiles(get(FIRERED, f'{d}/metatiles.bin')) for d in (pri, sec)]
    attrs = []
    for d in (pri, sec):
        data = get(FIRERED, f'{d}/metatile_attributes.bin').read_bytes(); attrs.append(list(struct.unpack(f'<{len(data) // 4}I', data)))
    tiles = []
    for d in (pri, sec):
        tw, _, _, _, idx = legacy.png_indexed(get(FIRERED, f'{d}/tiles.png').read_bytes()); tiles.append(legacy.extract_tiles(idx, tw))
    pals = [legacy.parse_jasc_pal(get(FIRERED, f"{pri if i < 7 else sec}/palettes/{i:02d}.pal")) for i in range(13)]
    entries = FR_ANIMS.get(layout['primary_tileset'], []) + FR_ANIMS.get(layout['secondary_tileset'], [])
    cycle = tileset_anims.cycle(entries) if entries else ANIM_STEP
    def at(step): return tileset_anims.overrides_at(entries, cycle * 64 + step * ANIM_STEP + ANIM_STEP - 1, fr_tiles)
    def meta(x, y):
        mid = blocks[y * w + x] & 0x3FF; part = 0 if mid < 640 else 1; mid = mid if mid < 640 else mid - 640
        return (metas[part][mid], attrs[part][mid]) if mid < len(metas[part]) else (None, 0)
    def render(over, top):
        img = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)); px = img.load()
        for y in range(h):
            for x in range(w):
                refs, attr = meta(x, y)
                if refs: draw_metatile(px, x * 16, y * 16, refs, (attr >> 29) & 3, top, tiles[0], tiles[1], pals, over, 640)
        return img
    base = at(0)
    ground = render(base, False); ground.save(OUT / f'legend-{key}-ground.png', optimize=True)
    render(base, True).save(OUT / f'legend-{key}-above.png', optimize=True)
    animated = {e['dest'] + i for e in entries for i in range(e['count'])}
    def under_refs(x, y):
        refs, attr = meta(x, y)
        return (refs[:8] if (attr >> 29) & 3 == LAYER_COVERED else refs[:4]) if refs else []
    cells = anim_cells(w, h, under_refs, animated); frames = []
    for x, y in cells:
        refs, attr = meta(x, y); cf = []
        for step in range(max(1, cycle // ANIM_STEP)):
            img = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
            draw_metatile(img.load(), 0, 0, refs, (attr >> 29) & 3, False, tiles[0], tiles[1], pals, at(step), 640)
            cf.append(img)
        frames.append(cf)
    blocked = [''.join('1' if (blocks[y * w + x] >> 10) & 3 or (meta(x, y)[1] & 0x1FF) in FR_SURF else '0' for x in range(w)) for y in range(h)]
    water = water_rows(w, h, lambda x, y: (meta(x, y)[1] & 0x1FF) if meta(x, y)[0] else -1, FR_SURF, FR_WATERFALL)
    room = dict(width=w, height=h, ground=f'/rustboro/legend-{key}-ground.png', above=f'/rustboro/legend-{key}-above.png', blocked=blocked)
    if any(c != '.' for row in water for c in row): room['water'] = water
    ring, arrive = ring_and_arrival(room, [(w['x'], w['y']) for w in events['warp_events']])
    spot = next(o for o in events['object_events'] if o['graphics_id'] == f'OBJ_EVENT_GFX_{species.upper()}')
    pic = Image.open(get(FIRERED, f'graphics/object_events/pics/pokemon/{species}.png')); rgba = pic.convert('RGBA'); pp = rgba.load(); pi = pic.load()
    for y in range(pic.height):
        for x in range(pic.width):
            if pi[x, y] == 0: pp[x, y] = (0, 0, 0, 0)
    (OUT / 'frlg').mkdir(exist_ok=True); rgba.save(OUT / 'frlg' / f'{species}.png', optimize=True)
    anim = save_anim(f'legend-{key}-', cells, frames, ANIM_STEP)
    if anim: room['anim'] = anim
    room.update(name=place, exits=[], closed=[], ring=ring, arrive=arrive, legend=species, era='frlg',
                folk=[dict(id=species, x=spot['x'], y=spot['y'], src=f'/rustboro/frlg/{species}.png', h=pic.height, facing='down',
                           moves=False, looks=False, single=True)])
    return room


def export_mons():
    """Every species' follower sprite from pokeemerald-expansion (graphics/pokemon/<species>/overworld.png with its
    overworld_normal.pal), saved indexed with colour 0 transparent. Returns {species: [frame size, asymmetric]}:
    frames are 0-1 down, 2-3 up, 4-5 left, and 6-7 right on asymmetric sheets (right mirrors left otherwise)."""
    tree = CACHE / 'expansion' / 'tree.json'
    if not tree.exists():
        tree.parent.mkdir(parents=True, exist_ok=True)
        tree.write_bytes(urllib.request.urlopen(EXPANSION_TREE, timeout=60).read())
    names = sorted(t['path'].split('/')[2] for t in json.loads(tree.read_text())['tree']
                   if re.fullmatch(r'graphics/pokemon/[a-z0-9_]+/overworld\.png', t['path']))
    (OUT / 'mons').mkdir(exist_ok=True)
    def one(name):
        sheet = Image.open(get(EXPANSION, f'graphics/pokemon/{name}/overworld.png'))
        try:
            lines = get(EXPANSION, f'graphics/pokemon/{name}/overworld_normal.pal').read_text().split()
        except urllib.error.HTTPError:
            return name, None  # no follower palette: left out
        pal = [int(v) for v in lines[3:3 + int(lines[2]) * 3]]
        out = sheet.copy(); out.putpalette(pal + [0] * (768 - len(pal)))
        out.save(OUT / 'mons' / f'{name}.png', optimize=True, transparency=0, bits=4)  # 16 colours, like the source
        return name, [sheet.height, sheet.width // sheet.height >= 8]
    with ThreadPoolExecutor(16) as pool:
        mons = {k: v for k, v in pool.map(one, names) if v}
    for name in {n for ns in HOUSE_MONS.values() for n in ns} | set(HOST_MON.values()):  # shiny sheets for the house Pokémon
        sheet = Image.open(get(EXPANSION, f'graphics/pokemon/{name}/overworld.png'))
        lines = get(EXPANSION, f'graphics/pokemon/{name}/overworld_shiny.pal').read_text().split()
        pal = [int(v) for v in lines[3:3 + int(lines[2]) * 3]]
        out = sheet.copy(); out.putpalette(pal + [0] * (768 - len(pal)))
        out.save(OUT / 'mons' / f'{name}-shiny.png', optimize=True, transparency=0, bits=4)
    return mons


def folk_of(events):
    folk = []
    for o in events['object_events']:
        if o['graphics_id'] in STORY or str(o.get('flag', '0')) not in ('0', ''):
            continue
        found = person(o['graphics_id'])
        if not found: continue
        pic, src, fh = found
        move = o['movement_type'].replace('MOVEMENT_TYPE_', '').lower()
        folk.append(dict(id=pic, x=o['x'], y=o['y'], src=src, h=fh,
                         facing=next((d for d in ('down', 'up', 'left', 'right') if move.endswith(d)), 'down'),
                         moves=move.startswith('wander'), looks=move == 'look_around'))
    return folk


EM_ANIMS = FR_ANIMS = {}
EM_SURF = FR_SURF = set()
EM_WATERFALL = FR_WATERFALL = None
EM_JUMP = {}
_tile_cache = {}


def em_tiles(png):
    if png not in _tile_cache:
        tw, _, _, _, idx = legacy.png_indexed(get(EMERALD, png).read_bytes()); _tile_cache[png] = legacy.extract_tiles(idx, tw)
    return _tile_cache[png]


def fr_tiles(png):
    key = 'fr:' + png
    if key not in _tile_cache:
        tw, _, _, _, idx = legacy.png_indexed(get(FIRERED, png).read_bytes()); _tile_cache[key] = legacy.extract_tiles(idx, tw)
    return _tile_cache[key]


def main():
    global EM_ANIMS, FR_ANIMS, EM_SURF, FR_SURF, EM_WATERFALL, FR_WATERFALL, EM_JUMP
    OUT.mkdir(parents=True, exist_ok=True); (OUT / 'people').mkdir(exist_ok=True)
    EM_ANIMS, FR_ANIMS = tileset_anims.parse(get, EMERALD, 512), tileset_anims.parse(get, FIRERED, 640)
    EM_SURF, FR_SURF = surfable_behaviours(EMERALD, 'emerald'), surfable_behaviours(FIRERED, 'firered')
    EM_WATERFALL, FR_WATERFALL = behaviour_value(EMERALD, 'emerald', 'MB_WATERFALL'), behaviour_value(FIRERED, 'firered', 'MB_WATERFALL')
    EM_JUMP = {d: behaviour_value(EMERALD, 'emerald', f'MB_JUMP_{n}') for d, n in (('e', 'EAST'), ('w', 'WEST'), ('n', 'NORTH'), ('s', 'SOUTH'))}
    # The shadow under someone mid-jump (FLDEFF_SHADOW, shadow_medium 16x8; no palette of its own: the player's).
    sh = Image.open(get(EMERALD, 'graphics/field_effects/pics/shadow_medium.png')); may = legacy.parse_jasc_pal(get(EMERALD, 'graphics/object_events/palettes/may.pal'))
    shimg = Image.new('RGBA', sh.size, (0, 0, 0, 0)); sp = shimg.load(); si = sh.load()
    for y in range(sh.height):
        for x in range(sh.width):
            if si[x, y]: sp[x, y] = (*may[si[x, y]], 255)
    shimg.save(OUT / 'shadow.png', optimize=True)
    # The surf blob Seofon rides (field effect: 32x32 frames facing south, north, west; east is west mirrored).
    # Its sprite template has no palette (TAG_NONE): it borrows the player's, so it's coloured with May's.
    blob = Image.open(get(EMERALD, 'graphics/field_effects/pics/surf_blob.png')); rgba = Image.new('RGBA', blob.size, (0, 0, 0, 0))
    may = legacy.parse_jasc_pal(get(EMERALD, 'graphics/object_events/palettes/may.pal')); bp = rgba.load(); bi = blob.load()
    for y in range(blob.height):
        for x in range(blob.width):
            if bi[x, y]: bp[x, y] = (*may[bi[x, y]], 255)
    rgba.save(OUT / 'surf-blob.png', optimize=True)
    # Grass field effects (tall and long grass rustling as someone steps in; general palette 1, 16x16 frames).
    for name in ('tall_grass', 'long_grass'):
        pic = Image.open(get(EMERALD, f'graphics/field_effects/pics/{name}.png'))
        gp = legacy.parse_jasc_pal(get(EMERALD, 'graphics/field_effects/palettes/general_1.pal'))
        img = Image.new('RGBA', pic.size, (0, 0, 0, 0)); ip = img.load(); pi = pic.load()
        for y in range(pic.height):
            for x in range(pic.width):
                if pi[x, y]: ip[x, y] = (*gp[pi[x, y]], 255)
        img.save(OUT / f'{name.replace("_", "-")}.png', optimize=True)
    # Ripples left on the water behind the blob: the ripple field effect (five 16x16 frames, general palette 1).
    rip = Image.open(get(EMERALD, 'graphics/field_effects/pics/ripple.png')); pal = legacy.parse_jasc_pal(get(EMERALD, 'graphics/field_effects/palettes/general_1.pal'))
    out = Image.new('RGBA', rip.size, (0, 0, 0, 0)); op = out.load(); ri = rip.load()
    for y in range(rip.height):
        for x in range(rip.width):
            if ri[x, y]: op[x, y] = (*pal[ri[x, y]], 255)
    out.save(OUT / 'ripple.png', optimize=True)
    layouts = json.loads(get(EMERALD, 'data/layouts/layouts.json').read_text())['layouts']

    def load(map_name, prefix, animate=False, save=True):
        events = json.loads(get(EMERALD, f'data/maps/{map_name}/map.json').read_text())
        layout = next(l for l in layouts if l and l.get('id') == events['layout'])
        w, h = layout['width'], layout['height']
        blocks = legacy.load_map_data(get(EMERALD, layout['blockdata_filepath']), w, h)
        pri, sec = tileset_dir(layout['primary_tileset'], 'primary'), tileset_dir(layout['secondary_tileset'], 'secondary')
        mp, ms = (legacy.load_metatiles(get(EMERALD, f'{d}/metatiles.bin')) for d in (pri, sec))
        ap, sa = (legacy.load_attributes(get(EMERALD, f'{d}/metatile_attributes.bin')) for d in (pri, sec))
        def tiles(folder):
            tw, _, _, _, idx = legacy.png_indexed(get(EMERALD, f'{folder}/tiles.png').read_bytes())
            return legacy.extract_tiles(idx, tw)
        pals = [legacy.parse_jasc_pal(get(EMERALD, f"{pri if i < 6 else sec}/palettes/{i:02d}.pal")) for i in range(13)]
        tp, ts = tiles(pri), tiles(sec)
        # Tile animation, as the tilesets' own anims define it (tileset_anims.c via tileset_anims.py).
        entries = EM_ANIMS.get(layout['primary_tileset'], []) + EM_ANIMS.get(layout['secondary_tileset'], [])
        cycle = tileset_anims.cycle(entries) if entries else ANIM_STEP
        steady = cycle * 64  # any time well into the loop
        def at(step): return tileset_anims.overrides_at(entries, steady + step * ANIM_STEP + ANIM_STEP - 1, em_tiles)
        def meta(x, y): return legacy.lookup_metatile(blocks[y * w + x] & 0x3FF, mp, ms, ap, sa)
        def render(over, top):
            img = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)); px = img.load()
            for y in range(h):
                for x in range(w):
                    refs, attr = meta(x, y)
                    if refs: draw_metatile(px, x * 16, y * 16, refs, (attr >> 12) & 0xF, top, tp, ts, pals, over, 512)
            return img
        base = at(0)
        ground, above = render(base, False), render(base, True)
        if save:
            ground.save(OUT / f'{prefix}ground.png', optimize=True)
            above.save(OUT / f'{prefix}above.png', optimize=True)
        animated = {e['dest'] + i for e in entries for i in range(e['count'])}
        def under_refs(x, y):
            refs, attr = meta(x, y)
            return (refs[:8] if (attr >> 12) & 0xF == LAYER_COVERED else refs[:4]) if refs else []
        cells = anim_cells(w, h, under_refs, animated)
        frames = []
        for x, y in cells:
            refs, attr = meta(x, y); cell_frames = []
            for step in range(max(1, cycle // ANIM_STEP)):
                img = ground.crop((x * 16, y * 16, x * 16 + 16, y * 16 + 16)); img.paste((0, 0, 0, 0), (0, 0, 16, 16))
                draw_metatile(img.load(), 0, 0, refs, (attr >> 12) & 0xF, False, tp, ts, pals, at(step), 512)
                cell_frames.append(img)
            frames.append(cell_frames)
        # Collision: the map's own bits, plus water you'd need Surf for (the metatile behaviour, attribute low byte).
        blocked = legacy.build_collision_grid(blocks, w, h)
        for y in range(h):
            for x in range(w):
                refs, attr = meta(x, y)
                if refs and (attr & 0xFF) in EM_SURF: blocked[y][x] = True
        out = dict(width=w, height=h, ground=f'/rustboro/{prefix}ground.png', above=f'/rustboro/{prefix}above.png',
                   blocked=[''.join('1' if b else '0' for b in row) for row in blocked], folk=folk_of(events))
        water = water_rows(w, h, lambda x, y: (meta(x, y)[1] & 0xFF) if meta(x, y)[0] else -1, EM_SURF, EM_WATERFALL)
        if any(c != '.' for row in water for c in row): out['water'] = water
        # Grass that rustles underfoot: 't' tall grass (MB_TALL_GRASS), 'l' long grass (MB_LONG_GRASS).
        grass = [''.join({2: 't', 3: 'l'}.get(meta(x, y)[1] & 0xFF if meta(x, y)[0] else -1, '.') for x in range(w)) for y in range(h)]
        if any(c != '.' for row in grass for c in row): out['grass'] = grass
        # Ledges you hop down one way (MB_JUMP_EAST/WEST/NORTH/SOUTH): the direction of the hop, 'e' 'w' 'n' 's'.
        hop = {EM_JUMP[k]: k for k in EM_JUMP}
        ledges = [''.join(hop.get(meta(x, y)[1] & 0xFF if meta(x, y)[0] else -1, '.') for x in range(w)) for y in range(h)]
        if any(c != '.' for row in ledges for c in row): out['ledges'] = ledges
        anim = dict(cells=cells, frames=frames)
        # The layout's border block: 2x2 metatiles the engine repeats beyond the map's edges (fieldmap.c).
        border_ids = struct.unpack('<4H', get(EMERALD, layout['border_filepath']).read_bytes()[:8])
        border = [Image.new('RGBA', (32, 32), (0, 0, 0, 0)), Image.new('RGBA', (32, 32), (0, 0, 0, 0))]
        for i, e in enumerate(border_ids):
            refs, attr = legacy.lookup_metatile(e & 0x3FF, mp, ms, ap, sa)
            if refs:
                for top, img in ((False, border[0]), (True, border[1])):
                    draw_metatile(img.load(), (i % 2) * 16, (i // 2) * 16, refs, (attr >> 12) & 0xF, top, tp, ts, pals, base, 512)
        anim['border'] = border
        if save:
            saved = save_anim(prefix, cells, frames, ANIM_STEP)
            if saved: out['anim'] = saved
        return out, events, (ground, anim), above

    town, events, (ground, anim), above = load('RustboroCity', '', save=False)
    # Stitch the routes on: (map, crop in its tiles (x0, y0, x1, y1), where it goes in the big map's tiles).
    oy = NORTH_ROWS
    parts = [(town, ground, anim, above, (0, 0, 40, 60), (0, oy))]
    for name, crop, at in (('Route115', (0, 80 - NORTH_ROWS, 40, 80), (0, 0)),
                           ('Route104', (0, 0, 40, SOUTH_ROWS), (0, oy + 60)),
                           ('Route116', (0, 0, EAST_COLS, 20), (40, oy))):
        r, _, (rground, ranim), rabove = load(name, '', save=False)
        parts.append((r, rground, ranim, rabove, crop, at))
    w, h = 40 + EAST_COLS, NORTH_ROWS + 60 + SOUTH_ROWS
    big_ground = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0))
    big_above = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0))
    blocked = [['1'] * w for _ in range(h)]
    water = [['.'] * w for _ in range(h)]
    grass = [['.'] * w for _ in range(h)]
    ledges = [['.'] * w for _ in range(h)]
    cells, frames = [], []
    steps = 1
    for *_, ranim, _a, _c, _at in parts: steps = math.lcm(steps, len(ranim['frames'][0]) if ranim['frames'] else 1)
    for r, rground, ranim, rabove, (x0, y0, x1, y1), (ax, ay) in parts:
        box = (x0 * 16, y0 * 16, x1 * 16, y1 * 16)
        big_ground.paste(rground.crop(box), (ax * 16, ay * 16))
        big_above.paste(rabove.crop(box), (ax * 16, ay * 16))
        for y in range(y0, y1):
            for x in range(x0, x1):
                blocked[ay + y - y0][ax + x - x0] = r['blocked'][y][x]
                if r.get('water'): water[ay + y - y0][ax + x - x0] = r['water'][y][x]
                if r.get('grass'): grass[ay + y - y0][ax + x - x0] = r['grass'][y][x]
                if r.get('ledges'): ledges[ay + y - y0][ax + x - x0] = r['ledges'][y][x]
        for (cx, cy), cf in zip(ranim['cells'], ranim['frames']):
            if x0 <= cx < x1 and y0 <= cy < y1:
                cells.append((ax + cx - x0, ay + cy - y0)); frames.append([cf[k % len(cf)] for k in range(steps)])
    # Nowhere is left empty: outside every stitched map, Rustboro's border block repeats (trees), solid,
    # the way the game draws past a map's edge.
    covered = [[False] * w for _ in range(h)]
    for r, rground, ranim, rabove, (x0, y0, x1, y1), (ax, ay) in parts:
        for y in range(y1 - y0):
            for x in range(x1 - x0): covered[ay + y][ax + x] = True
    bground, babove = anim['border']
    for y in range(h):
        for x in range(w):
            if covered[y][x]: continue
            box = ((x % 2) * 16, (y % 2) * 16, (x % 2) * 16 + 16, (y % 2) * 16 + 16)
            big_ground.paste(bground.crop(box), (x * 16, y * 16)); big_above.alpha_composite(babove.crop(box), (x * 16, y * 16))
            blocked[y][x] = '1'
    big_ground.save(OUT / 'ground.png', optimize=True)
    big_above.save(OUT / 'above.png', optimize=True)
    town.update(width=w, height=h, blocked=[''.join(row) for row in blocked], water=[''.join(row) for row in water],
                grass=[''.join(row) for row in grass], ledges=[''.join(row) for row in ledges],
                anim=save_anim('', cells, frames, ANIM_STEP))
    for f in town['folk']: f['y'] += oy

    doors, interiors = [], {}
    for i, warp in enumerate(events['warp_events']):
        name, section, inside, host = SECTIONS.get(warp['dest_map'], (None, None, None, None))
        doors.append(dict(x=warp['x'], y=warp['y'] + oy, name=name, section=section, to=int(warp['dest_warp_id'])))
        if not section or section in interiors:
            continue
        room, revents, _, _ = load(inside, f'{section}-')
        exits, closed = [], []
        for warp_in in revents['warp_events']:
            if warp_in['dest_map'] == 'MAP_RUSTBORO_CITY':
                exits.append(dict(x=warp_in['x'], y=warp_in['y'], to=int(warp_in['dest_warp_id'])))
            else:  # stairs to the upper floors: closed to visitors
                closed.append([warp_in['x'], warp_in['y']])
        index = next(j for j, f in enumerate(room['folk']) if f['id'] == host.lower())
        if section in HOST_SPRITE:  # a different face for the host (same spot, facing and behaviour)
            pic, src, fh = person(HOST_SPRITE[section][0], HOST_SPRITE[section][1])
            room['folk'][index].update(id=pic, src=src, h=fh)
        if section in HOST_MON:  # a Pokémon hosts: same spot and facing, no wandering
            species = HOST_MON[section]
            room['folk'][index].update(id=species, src=f'/rustboro/mons/{species}-shiny.png', h=32, mon=True, moves=False, looks=False)
        if section in HOUSE_MONS:  # just the host, plus the house Pokémon roaming the room
            host_folk = room['folk'][index]; room['folk'] = [host_folk]; index = 0
            taken = {(host_folk['x'], host_folk['y'])} | {(e['x'], e['y']) for e in exits}
            spots = [(x, y) for y in range(1, room['height'] - 2) for x in range(1, room['width'] - 1)
                     if room['blocked'][y][x] == '0' and all(abs(x - a) + abs(y - b) > 1 for a, b in taken)]
            for k, species in enumerate(HOUSE_MONS[section]):
                x, y = spots[(k * len(spots)) // len(HOUSE_MONS[section]) + len(spots) // 4]
                taken.add((x, y))
                room['folk'].append(dict(id=species, x=x, y=y, src=f'/rustboro/mons/{species}-shiny.png', h=32, facing='down',
                                         moves=True, looks=False, mon=True, roam=[0, 0, room['width'] - 1, room['height'] - 1]))
        room.update(name=name, exits=exits, closed=closed, host=index)
        interiors[section] = room
    # Legendary rooms: the return ring stands on the map's entrance warp and Seofon arrives on the open tile beside it.
    legends = {}
    for key, (map_name, species, gfx, place) in LEGENDS.items():
        room, revents, _, _ = load(map_name, f'legend-{key}-')
        spot = next(o for o in revents['object_events'] if o['graphics_id'] == f'OBJ_EVENT_GFX_{gfx}')
        ring, arrive = ring_and_arrival(room, [(w['x'], w['y']) for w in revents['warp_events']])
        room.update(name=place, exits=[], closed=[], ring=ring, arrive=arrive, legend=species,
                    folk=[dict(id=species, x=spot['x'], y=spot['y'], src=f'/rustboro/mons/{species}.png', h=32, facing='down',
                               moves=False, looks=False, mon=True)])
        legends[f'legend-{key}'] = room
    for key, args in GEN1.items():
        legends[f'legend-{key}'] = gen1_room(key, *args)
    fr_layouts = json.loads(get(FIRERED, 'data/layouts/layouts.json').read_text())['layouts']
    for key, (map_name, species, place) in FRLG.items():
        legends[f'legend-{key}'] = frlg_room(key, map_name, species, place, fr_layouts)
    (OUT / 'bw2').mkdir(exist_ok=True)
    for key, (map_name, species, sprite, place) in MODERN.items():
        room, revents, _, _ = load(map_name, f'legend-{key}-')
        ring, arrive = ring_and_arrival(room, [(w['x'], w['y']) for w in revents['warp_events']])
        x, y = climax_spot(room, arrive, ring)
        if sprite == 'bw2':  # BW2's own field sprite, shrunk like Seofon's to Gen 3 size
            src = get(BW2, f'res/field/actors/{species}/sprite.png'); sheet = Image.open(src)
            if sheet.width == sheet.height:  # one big frame (Regigigas)
                big = sheet.convert('RGBA'); size = round(sheet.width * 0.8)
                big.resize((size, size), Image.NEAREST).save(OUT / 'bw2' / f'{species}.png', optimize=True)
                look = dict(single=True, h=size)
            else:
                bw2(src).save(OUT / 'bw2' / f'{species}.png', optimize=True); look = dict(bw2=True, h=32)
            folk = dict(id=species, x=x, y=y, src=f'/rustboro/bw2/{species}.png', facing='down', moves=False, looks=False, **look)
        elif sprite == 'dp':
            dp = json.loads((PORTFOLIO / 'src/data/dp-legends.json').read_text())[species]
            folk = dict(id=species, x=x, y=y, src=dp['src'], h=dp['frame'][1], fw=dp['frame'][0], frames=dp['frames'], facing='down', moves=False, looks=False, dp=True)
        else:
            folk = dict(id=species, x=x, y=y, src=f'/rustboro/mons/{species}.png', h=32, facing='down', moves=False, looks=False, mon=True)
        room.update(name=place, exits=[], closed=[], ring=ring, arrive=arrive, legend=species, folk=[folk])
        legends[f'legend-{key}'] = room
    ds = json.loads((PORTFOLIO / 'src/data/ds-maps.json').read_text())
    dp_sprites = json.loads((PORTFOLIO / 'src/data/dp-legends.json').read_text())
    # Legendaries with a BW2 field sprite of their own (res/field/actors); the rest use the expansion's.
    bw2_actors = {'volcarona', 'cobalion', 'terrakion', 'virizion', 'heatran', 'regigigas', 'cresselia', 'regice', 'regirock', 'registeel'}
    # The Moor of Icirrus was a stand-in for Virizion (an NPC who tells its legend); Route 11 is its real spot.
    skip = {'bw2-moor-of-icirrus-virizion'}
    for key, m in ds.items():
        if key == 'sources' or key in skip: continue
        room = dict(width=m['width'], height=m['height'], ground=m['ground'], above=m['above'], blocked=m['blocked'])
        if m.get('water'): room['water'] = m['water']
        ring, arrive = ring_and_arrival(room, [tuple(m['arrive'])])
        species, (x, y) = m['legend'], m['spot']
        if m['game'] == 'dp' and species in dp_sprites:
            d = dp_sprites[species]
            folk = dict(id=species, x=x, y=y, src=d['src'], h=d['frame'][1], fw=d['frame'][0], frames=d['frames'], facing='down', moves=False, looks=False, dp=True)
        elif m['game'] == 'bw2' and species in bw2_actors:
            bw2(get(BW2, f'res/field/actors/{species}/sprite.png')).save(OUT / 'bw2' / f'{species}.png', optimize=True)
            folk = dict(id=species, x=x, y=y, src=f'/rustboro/bw2/{species}.png', h=32, facing='down', moves=False, looks=False, bw2=True)
        else:
            folk = dict(id=species, x=x, y=y, src=f'/rustboro/mons/{species}.png', h=32, facing='down', moves=False, looks=False, mon=True)
        room.update(name=m['name'], exits=[], closed=[], ring=ring, arrive=arrive, legend=species, era=m['game'], folk=[folk])
        legends[f'legend-{key}'] = room
    # Each place's map name pop-up theme: Emerald's maps from map_name_popup.c (sMapSectionToThemeId, by the map's
    # region_map_section); the rest picked to suit (caves stone, buildings marble, islands and fields wood).
    popup_src = get(EMERALD, 'src/map_name_popup.c').read_text()
    themes = {m.group(1): m.group(2).lower() for m in re.finditer(r'\[(MAPSEC_\w+)(?: - KANTO_MAPSEC_COUNT)?\] = MAPPOPUP_THEME_(\w+)', popup_src)}
    em_maps = {**{f'legend-{k}': v[0] for k, v in LEGENDS.items()}, **{f'legend-{k}': v[0] for k, v in MODERN.items()}}
    other = {'power-plant': 'marble', 'hall-of-origin': 'marble', 'spear-pillar': 'stone2', 'fullmoon': 'wood', 'newmoon': 'wood',
             'flower-paradise': 'wood', 'moor': 'wood', 'relic-castle': 'brick'}
    for key, room in legends.items():
        if key in em_maps:
            sec = json.loads(get(EMERALD, f'data/maps/{em_maps[key]}/map.json').read_text())['region_map_section']
            room['popup'] = themes.get(sec, 'stone')
        else:
            room['popup'] = next((t for k, t in other.items() if k in key), 'stone')
    town['popup'] = themes.get('MAPSEC_RUSTBORO_CITY', 'marble'); town['name'] = 'RUSTBORO CITY'
    for key, room in legends.items(): perch_reachably(room)
    signs = [dict(x=s['x'], y=s['y'] + oy, script=s['script']) for s in events.get('bg_events', []) if s.get('type', 'sign') == 'sign']

    # BW2 field sprites are drawn bigger than Gen 3 people; shrunk to 80% (nearest neighbour keeps the pixels crisp
    # and the palette exact) they stand as tall as Brendan. Feet stay on the bottom row of each 32x32 frame.
    bw2(get(BW2, 'res/field/actors/heroine/sprite.png')).save(OUT / 'rosa.png', optimize=True)
    bw2(get(BW2, 'res/field/actors/elesa/sprite.png')).save(OUT / 'elesa.png', optimize=True)
    # Elesa visits from Unova: a BW2 walker by the fountain (same frame order as the heroine's walking sheet).
    # She patrols a straight stretch of open street near the Pokémon Center where nothing can hide her: every tile
    # and the one above it (her head) free of the over-sprite layer, nobody else standing there, no doors beside it.
    def clear(x, y):
        if town['blocked'][y][x] != '0' or any(d['x'] == x and abs(d['y'] - y) <= 1 for d in doors): return False
        if any(f['x'] == x and f['y'] == y for f in town['folk']): return False
        tile = big_above.crop((x * 16, (y - 1) * 16, x * 16 + 16, y * 16 + 16))
        return tile.getchannel('A').getbbox() is None
    runs = []
    for y in range(oy + 2, oy + 58):
        x = 1
        while x < 39:
            if clear(x, y):
                x1 = x
                while x1 + 1 < 39 and clear(x1 + 1, y): x1 += 1
                if x1 - x >= 5: runs.append((abs(y - (START[1] + oy)) + abs((x + x1) / 2 - START[0]), y, x, min(x1, x + 8)))
                x = x1 + 1
            else: x += 1
    _, ey, ex0, ex1 = min(runs)
    town['folk'].append(dict(id='elesa', x=(ex0 + ex1) // 2, y=ey, src='/rustboro/elesa.png', h=32, facing='left', moves=True, looks=False,
                             bw2=True, roam=[ex0, ey, ex1, ey]))
    print('Elesa patrols', (ex0, ey), '-', (ex1, ey))
    mons = export_mons()
    # Appletun and Fidough roam the whole town (its 40x60 area, not the routes).
    for species, (x, y) in TOWN_MONS.items():
        assert town['blocked'][y + oy][x] == '0', species
        town['folk'].append(dict(id=species, x=x, y=y + oy, src=f'/rustboro/mons/{species}.png', h=mons[species][0], facing='down',
                                 moves=True, looks=False, mon=True, roam=[0, oy, 39, oy + 59]))
    DATA.write_text(json.dumps(dict(
        **town, tile=16, start=[START[0], START[1] + oy], doors=doors, signs=signs, interiors={**interiors, **legends}, mons=mons,
        # Rosa: 32x32 frames, three per direction (stand, step, step) in the order up, down, left, right;
        # walking first, then running.
        rosa=dict(src='/rustboro/rosa.png', frame=32, order=['up', 'down', 'left', 'right'], steps=3, run=12),
        sources=sources), indent=1) + '\n')
    print('Rustboro', w, h, len(doors), 'doors', len(signs), 'signs', len(cells), 'animated cells,', steps, 'steps')
    for k, r in interiors.items():  # noqa
        print(' ', k, r['width'], r['height'], len(r['folk']), 'folk; host', r['folk'][r['host']]['id'], 'exits', r['exits'], 'closed', r['closed'])


if __name__ == '__main__':
    main()
