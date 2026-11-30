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
import hashlib, importlib.util, json, re, struct, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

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
    'MAP_RUSTBORO_CITY_CUTTERS_HOUSE': ("Cutter's House", 'about', 'RustboroCity_CuttersHouse', 'POKEFAN_M'),
}
# Cutter's House is about Kevan, so Brendan (pokeemerald's player character) hosts it instead of Mr. Cutter.
HOST_SPRITE = {'about': ('BRENDAN', 'graphics/object_events/pics/people/brendan/walking.png')}
ELESA = (25, 41)  # by the fountain (town coordinates, before the routes are added above)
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
# Legendaries from the DS era and later meet you in a fitting Gen 3 map instead: BW2's own field sprites where the
# BW2 decomp has them, otherwise the expansion's Gen 3-style follower sprites. key: (Emerald map, species, sprite, place)
MODERN = {
    'xerneas': ('PetalburgWoods', 'xerneas', 'mon', 'PETALBURG WOODS'),
    'yveltal': ('MtPyre_Summit', 'yveltal', 'mon', 'MT. PYRE'),
    'zygarde': ('ScorchedSlab', 'zygarde', 'mon', 'SCORCHED SLAB'),
    'eternatus': ('SeafloorCavern_Room9', 'eternatus', 'mon', 'SEAFLOOR CAVERN'),
    'miraidon': ('NewMauville_Inside', 'miraidon', 'mon', 'NEW MAUVILLE'),
    'lunala': ('MeteorFalls_StevensCave', 'lunala', 'mon', 'METEOR FALLS'),
    'regigigas': ('SealedChamber_InnerRoom', 'regigigas', 'bw2', 'SEALED CHAMBER'),
    'heatran': ('FieryPath', 'heatran', 'bw2', 'FIERY PATH'),
    'cresselia': ('SouthernIsland_Exterior', 'cresselia', 'bw2', 'SOUTHERN ISLAND'),
    'volcarona': ('MagmaHideout_4F', 'volcarona', 'bw2', 'MAGMA HIDEOUT'),
    'cobalion': ('Route119', 'cobalion', 'bw2', 'ROUTE 119'),
    # Diamond/Pearl's own field sprites (scripts/worlds/export-dp-legends.py -> src/data/dp-legends.json)
    'dialga': ('SkyPillar_Outside', 'dialga', 'dp', 'SKY PILLAR'),
    'palkia': ('SeafloorCavern_Entrance', 'palkia', 'dp', 'SEAFLOOR CAVERN'),
    'giratina': ('MtPyre_6F', 'giratina', 'dp', 'MT. PYRE'),
    'arceus': ('SkyPillar_5F', 'arceus', 'dp', 'SKY PILLAR'),
    'darkrai': ('MirageTower_4F', 'darkrai', 'dp', 'MIRAGE TOWER'),
    'uxie': ('ShoalCave_LowTideEntranceRoom', 'uxie', 'dp', 'SHOAL CAVE'),
    'mesprit': ('VictoryRoad_1F', 'mesprit', 'dp', 'VICTORY ROAD'),
    'azelf': ('GraniteCave_1F', 'azelf', 'dp', 'GRANITE CAVE'),
    'shaymin': ('AlteringCave', 'shaymin', 'dp', 'ALTERING CAVE'),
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


def ring_and_arrival(room, warps):
    """The return ring goes on the first of the map's warps with open ground beside it; Seofon arrives there."""
    for rx, ry in warps:
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            x, y = rx + dx, ry + dy
            if 0 <= x < room['width'] and 0 <= y < room['height'] and room['blocked'][y][x] == '0':
                return [rx, ry], [x, y]
    raise ValueError('no warp with open ground beside it')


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
    ground.save(OUT / f'legend-{key}-ground.png', optimize=True); empty_above(f'legend-{key}-above.png', w, h)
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
    ring, arrive = ring_and_arrival(room, warps)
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
    def render(top):
        img = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)); px = img.load()
        for my in range(h):
            for mx in range(w):
                mid = blocks[my * w + mx] & 0x3FF; part = 0 if mid < 640 else 1; mid = mid if mid < 640 else mid - 640
                if mid >= len(metas[part]): continue
                refs, kind = metas[part][mid], (attrs[part][mid] >> 29) & 3
                layers_ = ([1] if kind in (LAYER_NORMAL, LAYER_SPLIT) else []) if top else ([0, 1] if kind == LAYER_COVERED else [0])
                for layer in layers_:
                    for slot in range(4):
                        ref = refs[layer * 4 + slot]; num = ref & 0x3FF
                        tile = tiles[0][num] if num < 640 and num < len(tiles[0]) else tiles[1][num - 640] if 0 <= num - 640 < len(tiles[1]) else None
                        if tile is None: continue
                        pal = pals[(ref >> 12) & 0xF] or [(0, 0, 0)] * 16
                        for ty in range(8):
                            for tx in range(8):
                                c = tile[7 - ty if ref & 0x800 else ty][7 - tx if ref & 0x400 else tx]
                                if c: px[mx * 16 + (slot % 2) * 8 + tx, my * 16 + (slot // 2) * 8 + ty] = (*pal[c], 255)
        return img
    render(False).save(OUT / f'legend-{key}-ground.png', optimize=True); render(True).save(OUT / f'legend-{key}-above.png', optimize=True)
    blocked = [''.join('1' if (blocks[y * w + x] >> 10) & 3 else '0' for x in range(w)) for y in range(h)]
    room = dict(width=w, height=h, ground=f'/rustboro/legend-{key}-ground.png', above=f'/rustboro/legend-{key}-above.png', blocked=blocked)
    ring, arrive = ring_and_arrival(room, [(w['x'], w['y']) for w in events['warp_events']])
    spot = next(o for o in events['object_events'] if o['graphics_id'] == f'OBJ_EVENT_GFX_{species.upper()}')
    pic = Image.open(get(FIRERED, f'graphics/object_events/pics/pokemon/{species}.png')); rgba = pic.convert('RGBA'); pp = rgba.load(); pi = pic.load()
    for y in range(pic.height):
        for x in range(pic.width):
            if pi[x, y] == 0: pp[x, y] = (0, 0, 0, 0)
    (OUT / 'frlg').mkdir(exist_ok=True); rgba.save(OUT / 'frlg' / f'{species}.png', optimize=True)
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


def main():
    OUT.mkdir(parents=True, exist_ok=True); (OUT / 'people').mkdir(exist_ok=True)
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
        # Tile animation frames, as pokeemerald's tileset anims define them (legacy.ANIM_DEFS: the general tileset).
        anim = {}
        if animate:
            for name, adef in legacy.ANIM_DEFS.items():
                anim[name] = {}
                for fi in sorted(set(adef['frame_cycle'])):
                    fw, _, _, _, fidx = legacy.png_indexed(get(EMERALD, f"{pri}/anim/{adef['frame_dir']}/{fi}.png").read_bytes())
                    anim[name][fi] = legacy.extract_tiles(fidx, fw)
        def overrides(step):
            out = {}
            for name, adef in legacy.ANIM_DEFS.items():
                frame = anim.get(name, {}).get(adef['frame_cycle'][step % len(adef['frame_cycle'])])
                if frame: out.update({adef['tile_start'] + i: td for i, td in enumerate(frame)})
            return out
        def render(step, top=False):
            return layers(blocks, w, h, mp, ms, ap, sa, tp, ts, pals, overrides(step), top)
        steps = [render(i) for i in range(legacy.ANIM_TOTAL_STEPS if animate else 1)]
        above = render(0, top=True)
        if save:
            steps[0].save(OUT / f'{prefix}ground.png', optimize=True)
            above.save(OUT / f'{prefix}above.png', optimize=True)
        blocked = legacy.build_collision_grid(blocks, w, h)
        out = dict(width=w, height=h, ground=f'/rustboro/{prefix}ground.png', above=f'/rustboro/{prefix}above.png',
                   blocked=[''.join('1' if b else '0' for b in row) for row in blocked], folk=folk_of(events))
        return out, events, steps, above

    town, events, steps, above = load('RustboroCity', '', animate=True, save=False)
    # Stitch the routes on: (map, crop in its tiles (x0, y0, x1, y1), where it goes in the big map's tiles).
    oy = NORTH_ROWS
    parts = [(town, steps, above, (0, 0, 40, 60), (0, oy))]
    for name, crop, at in (('Route115', (0, 80 - NORTH_ROWS, 40, 80), (0, 0)),
                           ('Route104', (0, 0, 40, SOUTH_ROWS), (0, oy + 60)),
                           ('Route116', (0, 0, EAST_COLS, 20), (40, oy))):
        r, _, rsteps, rabove = load(name, '', animate=True, save=False)
        parts.append((r, rsteps, rabove, crop, at))
    w, h = 40 + EAST_COLS, NORTH_ROWS + 60 + SOUTH_ROWS
    big_steps = [Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0)) for _ in steps]
    big_above = Image.new('RGBA', (w * 16, h * 16), (0, 0, 0, 0))
    blocked = [['1'] * w for _ in range(h)]
    for r, rsteps, rabove, (x0, y0, x1, y1), (ax, ay) in parts:
        box = (x0 * 16, y0 * 16, x1 * 16, y1 * 16)
        for k, img in enumerate(big_steps): img.paste(rsteps[k % len(rsteps)].crop(box), (ax * 16, ay * 16))
        big_above.paste(rabove.crop(box), (ax * 16, ay * 16))
        for y in range(y0, y1):
            for x in range(x0, x1): blocked[ay + y - y0][ax + x - x0] = r['blocked'][y][x]
    steps = big_steps
    steps[0].save(OUT / 'ground.png', optimize=True)
    big_above.save(OUT / 'above.png', optimize=True)
    town.update(width=w, height=h, blocked=[''.join(row) for row in blocked])
    for f in town['folk']: f['y'] += oy
    cells = [(cx, cy) for cy in range(h) for cx in range(w)
             if any(steps[k].crop((cx * 16, cy * 16, cx * 16 + 16, cy * 16 + 16)).tobytes() != steps[0].crop((cx * 16, cy * 16, cx * 16 + 16, cy * 16 + 16)).tobytes()
                    for k in range(1, len(steps)))]
    atlas = Image.new('RGBA', (16 * len(steps), 16 * max(1, len(cells))))
    for row, (cx, cy) in enumerate(cells):
        for k, frame in enumerate(steps):
            atlas.paste(frame.crop((cx * 16, cy * 16, cx * 16 + 16, cy * 16 + 16)), (k * 16, row * 16))
    atlas.save(OUT / 'anim.png', optimize=True)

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
        x, y = far_spot(room, arrive)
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
    signs = [dict(x=s['x'], y=s['y'] + oy, script=s['script']) for s in events.get('bg_events', []) if s.get('type', 'sign') == 'sign']

    # BW2 field sprites are drawn bigger than Gen 3 people; shrunk to 80% (nearest neighbour keeps the pixels crisp
    # and the palette exact) they stand as tall as Brendan. Feet stay on the bottom row of each 32x32 frame.
    bw2(get(BW2, 'res/field/actors/heroine/sprite.png')).save(OUT / 'rosa.png', optimize=True)
    bw2(get(BW2, 'res/field/actors/elesa/sprite.png')).save(OUT / 'elesa.png', optimize=True)
    # Elesa visits from Unova: a BW2 walker by the fountain (same frame order as the heroine's walking sheet).
    assert town['blocked'][ELESA[1] + oy][ELESA[0]] == '0'
    town['folk'].append(dict(id='elesa', x=ELESA[0], y=ELESA[1] + oy, src='/rustboro/elesa.png', h=32, facing='down', moves=True, looks=False, bw2=True))
    mons = export_mons()
    # Appletun and Fidough roam the whole town (its 40x60 area, not the routes).
    for species, (x, y) in TOWN_MONS.items():
        assert town['blocked'][y + oy][x] == '0', species
        town['folk'].append(dict(id=species, x=x, y=y + oy, src=f'/rustboro/mons/{species}.png', h=mons[species][0], facing='down',
                                 moves=True, looks=False, mon=True, roam=[0, oy, 39, oy + 59]))
    DATA.write_text(json.dumps(dict(
        **town, tile=16, start=[START[0], START[1] + oy], doors=doors, signs=signs, interiors={**interiors, **legends}, mons=mons,
        anim=dict(src='/rustboro/anim.png', frames=len(steps), ticks=round(legacy.ANIM_STEP_DUR * 60), cells=cells),
        # Rosa: 32x32 frames, three per direction (stand, step, step) in the order up, down, left, right;
        # walking first, then running.
        rosa=dict(src='/rustboro/rosa.png', frame=32, order=['up', 'down', 'left', 'right'], steps=3, run=12),
        sources=sources), indent=1) + '\n')
    print('Rustboro', w, h, len(doors), 'doors', len(signs), 'signs', len(cells), 'animated cells')
    for k, r in interiors.items():  # noqa
        print(' ', k, r['width'], r['height'], len(r['folk']), 'folk; host', r['folk'][r['host']]['id'], 'exits', r['exits'], 'closed', r['closed'])


if __name__ == '__main__':
    main()
