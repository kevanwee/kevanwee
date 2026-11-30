"""Nintendo DS legendary maps, flattened to Gen 3-style top-down map data for the 3DS console's mini-games.

Diamond/Pearl maps come from pret/pokediamond at a pinned revision. A map header (arm9/src/map_header.c) names the
map's area data (which texture set and prop models it loads), its map matrix (which 32x32-tile land data blocks
make it up) and its event data. Each land data block (files/fielddata/land_data) is a header of four sizes, then the
tile attributes (32x32 u16: bit 15 collision, low byte the tile behaviour), the props (model id, position, rotation,
scale), the block's NSBMD model and its BDHC height plates; layouts as pret/pokeplatinum documents them
(src/overlay005/land_data.c, map_prop.c, bdhc.c), which Diamond/Pearl share. Water is the behaviours that
pokeplatinum's sTileBehaviorFlags marks surfable (src/map_tile_behavior.c), and 0x13 is the waterfall.

Black 2/White 2 maps come from fuddlesworth/pokebw2 at a pinned revision, which ships each map model as a GLB (its
textures as PNGs beside it, its props as placed nodes) with its collision terrain as CSV (tile_type: flags in bits
16-23, of which 0x01 is collision and 0x02 water; the tile class in the low 16 bits, as include/field/map/
map_attribute.h names them) and its events as JSON.

Each map is rasterised orthographically from straight above at 16 pixels per tile (ds_raster.py), with the models'
own textures sampled nearest-neighbour. The ground layer keeps what lies at or below head height over each walkable
tile's floor; what rises above that over walkable tiles (arches, canopies, bridges overhead) goes to the above layer,
drawn over sprites. Writes public/rustboro/ds/<key>-ground.png, <key>-above.png and src/data/ds-maps.json; every
source file's url and sha256 is recorded there. Outputs are committed, so nothing is fetched at runtime.
Run explicitly: python scripts/worlds/export-ds-maps.py [key ...]
"""
import hashlib, io, json, math, re, struct, sys, urllib.error, urllib.request
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ds_glb, ds_nitro  # noqa: E402
from ds_raster import Canvas  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
OUT = PORTFOLIO / 'public/rustboro/ds'
DATA = PORTFOLIO / 'src/data/ds-maps.json'
CACHE = Path(__file__).resolve().parent / '.cache'
REPOS = {
    'pokediamond': ('pret/pokediamond', 'b623abef1b4dfe204ca50aab42447ac00c134290'),
    'pokebw2': ('fuddlesworth/pokebw2', 'd2cde5a8c886ee729c29145064dfff6f1fe558e6'),
    'pokeemerald': ('pret/pokeemerald', '5eff78649e7170a877b961ef0b3da13b81a16038'),
}
TILE = 16
HEAD = 20  # world units above a tile's floor that still count as ground (the player is ~1.5 tiles tall)

# key: (map constant, display name, species, the legendary's object event sprite: constant or raw id)
DP_MAPS = {
    # Spear Pillar's legendary is object 102, a variable sprite the script sets to the version's (Dialga/Palkia)
    'dp-spear-pillar-dialga': ('MAP_MOUNT_CORONET_SPEAR_PILLAR', 'SPEAR PILLAR', 'dialga', 102),
    'dp-spear-pillar-palkia': ('MAP_MOUNT_CORONET_SPEAR_PILLAR', 'SPEAR PILLAR', 'palkia', 102),
    'dp-turnback-cave-giratina': ('MAP_TURNBACK_CAVE_GIRATINA_ROOM', 'TURNBACK CAVE', 'giratina', 'SPRITE_SPPOKE10'),
    'dp-hall-of-origin-arceus': ('MAP_HALL_OF_ORIGIN', 'HALL OF ORIGIN', 'arceus', 'SPRITE_SPPOKE6'),
    'dp-stark-mountain-heatran': ('MAP_STARK_MOUNTAIN_INTERIOR_3', 'STARK MOUNTAIN', 'heatran', 'SPRITE_SPPOKE11'),
    'dp-snowpoint-temple-regigigas': ('MAP_SNOWPOINT_TEMPLE_B5F', 'SNOWPOINT TEMPLE', 'regigigas', 'SPRITE_SSPOKE12'),
    'dp-fullmoon-island-cresselia': ('MAP_FULLMOON_ISLAND_INTERIOR', 'FULLMOON ISLAND', 'cresselia', 'SPRITE_SPPOKE9'),
    'dp-newmoon-island-darkrai': ('MAP_NEWMOON_ISLAND_INTERIOR', 'NEWMOON ISLAND', 'darkrai', 'SPRITE_SPPOKE7'),
    'dp-verity-cavern-mesprit': ('MAP_VERITY_CAVERN', 'VERITY CAVERN', 'mesprit', 'SPRITE_SPPOKE2'),
    'dp-valor-cavern-azelf': ('MAP_VALOR_CAVERN', 'VALOR CAVERN', 'azelf', 'SPRITE_SPPOKE3'),
    'dp-acuity-cavern-uxie': ('MAP_ACUITY_CAVERN', 'ACUITY CAVERN', 'uxie', 'SPRITE_SPPOKE1'),
    'dp-flower-paradise-shaymin': ('MAP_FLOWER_PARADISE', 'FLOWER PARADISE', 'shaymin', 'SPRITE_SPPOKE8'),
}
# DP tile behaviours (pokeplatinum include/constants/field/map_tile_behaviors.h): those sTileBehaviorFlags marks
# surfable, minus the bridges over water (walked on), and the waterfall.
DP_SURF = {0x10, 0x11, 0x12, 0x14, 0x15, 0x19, 0x22, 0x2A, 0x50, 0x51, 0x52, 0x53}
DP_WATERFALL = 0x13

sources = {}


# ------------------------------------------------------------------------------------------------------- fetching
def fetch(repo, path, rev=None):
    name, sha = REPOS[repo]
    sha = rev or sha
    url = f'https://raw.githubusercontent.com/{name}/{sha}/{path}'
    dest = CACHE / repo / path
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'portfolio-export'})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    data = dest.read_bytes()
    sources[url] = hashlib.sha256(data).hexdigest()
    return data


def dp_tree():
    """The pinned pokediamond tree's paths (to find NARC members, whose extensions vary)."""
    name, sha = REPOS['pokediamond']
    dest = CACHE / 'pokediamond' / f'tree-{sha}.json'
    url = f'https://api.github.com/repos/{name}/git/trees/{sha}?recursive=1'
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'portfolio-export'})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    data = dest.read_bytes()
    sources[url] = hashlib.sha256(data).hexdigest()
    return [e['path'] for e in json.loads(data)['tree']]


_TREE = None


def dp_member(folder, index):
    global _TREE
    if _TREE is None:
        _TREE = {}
        for p in dp_tree():
            m = re.match(r'(.*)/narc_(\d{4})\.\w+$', p)
            if m:
                _TREE[(m[1], int(m[2]))] = p
    return fetch('pokediamond', _TREE[(folder, index)])


# ------------------------------------------------------------------------------------------------------- shared
def to_rgba(img):
    return Image.fromarray(img, 'RGBA')


def bfs(blocked, water, start):
    """Tiles reachable from start walking (blocked '0') or surfing (water 'w'/'f')."""
    h, w = len(blocked), len(blocked[0])
    ok = lambda x, y: blocked[y][x] == '0' or (water and water[y][x] in 'wf')
    seen = {start}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and ok(nx, ny):
                seen.add((nx, ny))
                q.append((nx, ny))
    return seen


def nearest(cands, target):
    return min(cands, key=lambda c: (abs(c[0] - target[0]) + abs(c[1] - target[1]), c[1], c[0]))


MARGIN = 5  # tiles of scenery kept around the reachable area
# Stand-ins for BW2 props whose model pokebw2 doesn't ship (it extracts only the exterior bundles): pokeemerald's
# Strength boulder and breakable rock object sprites (16x16, first frame), coloured with their object event palette
# (both use OBJ_EVENT_PAL_TAG_NPC_1, graphics/object_events/palettes/npc_1.pal).
STAND_INS = {'boulder': 'graphics/object_events/pics/misc/pushable_boulder.png',
             'rock': 'graphics/object_events/pics/misc/breakable_rock.png'}
_SPRITES = {}


def stand_in(kind):
    if kind not in _SPRITES:
        pal = fetch('pokeemerald', 'graphics/object_events/palettes/npc_1.pal').decode().split()
        cols = [tuple(int(v) for v in pal[3 + i * 3:6 + i * 3]) for i in range(int(pal[2]))]
        pic = Image.open(io.BytesIO(fetch('pokeemerald', STAND_INS[kind])))
        idx = np.array(pic)[:16, :16]
        rgba = np.zeros((16, 16, 4), np.uint8)
        for i, c in enumerate(cols):
            rgba[idx == i] = c + (255,)
        rgba[idx == 0, 3] = 0
        _SPRITES[kind] = rgba
    return _SPRITES[kind]


def paste_tile(img, x, y, sprite):
    t = img[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE]
    a = sprite[..., 3:4] / 255.0
    t[..., :3] = (t[..., :3] * (1 - a) + sprite[..., :3] * a).astype(np.uint8)
    t[..., 3] = np.maximum(t[..., 3], sprite[..., 3])


def invisible_walls(blocked, water, depth, skip):
    """Blocked, dry tiles whose top surface is flat and level with a walkable neighbour's floor: they render as
    plain floor, so nothing shows why they block (skip: prop footprints, which get stand-ins)."""
    h, w = len(blocked), len(blocked[0])

    def level(x, y):
        d = depth[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE]
        d = d[np.isfinite(d)]
        return (float(np.median(d)), float(d.max() - d.min())) if d.size > 200 else (None, None)

    out = []
    for y in range(h):
        for x in range(w):
            if blocked[y][x] != '1' or water[y][x] != '.' or (x, y) in skip:
                continue
            lv, spread = level(x, y)
            if lv is None or spread > 2:
                continue
            nb = [level(x + dx, y + dy)[0] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if 0 <= x + dx < w and 0 <= y + dy < h and blocked[y + dy][x + dx] == '0']
            nb = [v for v in nb if v is not None]
            if nb and min(abs(v - lv) for v in nb) <= 2:
                out.append((x, y))
    return out




def finish(key, game, name, species, ground, above, blocked, water, arrive_hint, spot_hint, extra, depth=None,
           props=(), stand_ins=()):
    """Blocks tiles without geometry, picks arrival/spot tiles on walkable, mutually reachable ground (walking or
    surfing), crops to the reachable area plus a margin of scenery, and writes the images; returns the entry."""
    h, w = len(blocked), len(blocked[0])
    blocked = [list(r) for r in blocked]
    water = [list(r) for r in water]
    content = ground[8::16, 8::16, 3] > 0
    above = above.copy()
    for y in range(h):  # drop stray slivers (a canopy's edge pixel or two) from the above layer
        for x in range(w):
            t = above[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE]
            if 0 < (t[..., 3] > 0).sum() < 12:
                t[:] = 0
    for y in range(h):
        for x in range(w):
            if not content[y, x]:
                blocked[y][x] = '1'
                water[y][x] = '.'
    walk = [(x, y) for y in range(h) for x in range(w) if blocked[y][x] == '0']
    assert walk, key
    arrive = nearest(walk, arrive_hint)
    region = bfs(blocked, water, arrive)
    spot = nearest([c for c in walk if c in region and c != arrive], spot_hint)
    ys, xs = np.nonzero(content)
    x0 = max(min(c[0] for c in region) - MARGIN, xs.min())
    x1 = min(max(c[0] for c in region) + MARGIN + 1, xs.max() + 1)
    y0 = max(min(c[1] for c in region) - MARGIN, ys.min())
    y1 = min(max(c[1] for c in region) + MARGIN + 1, ys.max() + 1)
    x0, x1, y0, y1 = int(x0), int(x1), int(y0), int(y1)
    crop = lambda img: img[y0 * TILE:y1 * TILE, x0 * TILE:x1 * TILE]
    full_blocked, full_water = blocked, water
    blocked = [''.join(r[x0:x1]) for r in blocked[y0:y1]]
    water = [''.join(r[x0:x1]) for r in water[y0:y1]]
    arrive = (arrive[0] - x0, arrive[1] - y0)
    spot = (spot[0] - x0, spot[1] - y0)
    assert spot in bfs(blocked, water, arrive)
    walls = []
    if depth is not None:
        foot = {(x, y) for p in props for (x, y) in p['footprint']}
        walls = [(x - x0, y - y0) for x, y in invisible_walls([list(r) for r in full_blocked], full_water, depth, foot)
                 if x0 <= x < x1 and y0 <= y < y1]
    to_rgba(crop(ground)).save(OUT / f'{key}-ground.png', optimize=True)
    to_rgba(crop(above)).save(OUT / f'{key}-above.png', optimize=True)
    entry = dict(game=game, name=name, width=x1 - x0, height=y1 - y0, ground=f'/rustboro/ds/{key}-ground.png',
                 above=f'/rustboro/ds/{key}-above.png', blocked=blocked)
    if any(c != '.' for row in water for c in row):
        entry['water'] = water
    entry.update(arrive=list(arrive), legend=species, spot=list(spot))
    inside = lambda x, y: x0 <= x < x1 and y0 <= y < y1
    entry['props'] = [[x - x0, y - y0, kind] for x, y, kind in stand_ins if inside(x, y)]
    extra = dict(extra)
    src = extra.setdefault('source', {})
    src['crop'] = [x0, y0]
    if props:
        # every prop the zone places: tile of its origin, model (res_id and name), whether its model was rendered,
        # and the blocked tiles it stands on
        src['placedProps'] = [dict(tile=[p['tile'][0] - x0, p['tile'][1] - y0], resId=p['id'], model=p['name'],
                                   rendered=p['rendered'],
                                   footprint=[[x - x0, y - y0] for x, y in p['footprint'] if inside(x, y)])
                              for p in props if inside(*p['tile'])]
    if walls:
        src['invisibleWalls'] = [list(t) for t in walls]
    print(f'    {key}: {len(entry["props"])} stand-ins, {len(walls)} invisible-wall tiles {walls[:12]}')
    entry.update(extra)
    return entry


# ------------------------------------------------------------------------------------------------------- DP
def dp_headers():
    """map constant -> (id, area data, matrix, events) from arm9/src/map_header.c."""
    text = fetch('pokediamond', 'arm9/src/map_header.c').decode()
    body = text[text.index('sMapHeaders[] = {'):]
    out = {}
    i = 0
    for line in body.splitlines()[1:]:
        m = re.match(r'\s*\{(.*)\},\s*//\s*(MAP_\w+)', line)
        if not m:
            if line.startswith('};'):
                break
            continue
        num = lambda s: int(re.search(r'narc_(\d+)_bin', s)[1]) if 'narc_' in s else int(s, 0)
        f = [x.strip() for x in re.sub(r'ENCDATA\([^)]*\)', 'ENC', m[1]).split(',')]
        out[m[2]] = dict(id=i, area=num(f[0]), matrix=num(f[2]), events=num(f[9]))
        i += 1
    return out


def dp_sprites():
    text = fetch('pokediamond', 'include/constants/sprites.h').decode()
    return {m[1]: int(m[2]) for m in re.finditer(r'#define\s+(SPRITE_\w+)\s+(\d+)', text)}


def dp_matrix(index):
    d = dp_member('files/fielddata/mapmatrix/map_matrix', index)
    w, h, has_hdr, has_alt, nl = d[:5]
    p = 5 + nl
    hdr = alt = None
    if has_hdr:
        hdr = struct.unpack_from(f'<{w * h}H', d, p)
        p += w * h * 2
    if has_alt:
        alt = d[p:p + w * h]
        p += w * h
    land = struct.unpack_from(f'<{w * h}H', d, p)
    return w, h, hdr, alt, land


def dp_events(index):
    d = dp_member('files/fielddata/eventdata/zone_event_release', index)
    p = 0
    nbg = struct.unpack_from('<I', d, p)[0]
    p += 4 + nbg * 20
    nobj = struct.unpack_from('<I', d, p)[0]
    p += 4
    objs = []
    for i in range(nobj):
        f = struct.unpack_from('<14Hi', d, p)
        objs.append(dict(id=f[0], sprite=f[1], flag=f[4], x=f[12], z=f[13], y=f[14]))
        p += 32
    nw = struct.unpack_from('<I', d, p)[0]
    p += 4
    warps = []
    for i in range(nw):
        x, z, dest, dw, _ = struct.unpack_from('<4HI', d, p)
        warps.append(dict(x=x, z=z, dest=dest))
        p += 12
    return objs, warps


class Bdhc:
    """Diamond/Pearl's height data. Older than Platinum's plate format (pokeplatinum docs/maps/bdhc.md): a 0x44-byte
    header whose (stride, count) pairs from 0x08 give the 3D points (fx32 x, y, z), the normals and the triangles
    (u16 three point indices, u16 normal index, fx32 plane constant), which follow it in that order."""

    def __init__(self, d):
        assert d[:4] == b'BDHC', d[:4]
        npt, nnr, ntr = (struct.unpack_from('<H', d, o)[0] for o in (10, 14, 18))
        p = 0x44
        self.pts = np.array(struct.unpack_from(f'<{npt * 3}i', d, p), float).reshape(-1, 3) / 4096
        p += npt * 12 + nnr * 12
        self.tris = [struct.unpack_from('<3H', d, p + i * 12) for i in range(ntr)]

    def heights(self, x, z):
        out = []
        for t in self.tris:
            a, b, c = (self.pts[i] for i in t)
            d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
            if abs(d) < 1e-9:
                continue
            u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
            v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                out.append(a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]))
        return out


def material_draw_args(mat, tex0s, model_tex):
    """Texture image, wrap flags and translucency for a material, from the model's own TEX0 or the texture sets."""
    img = None
    fmt = None
    for t in ([model_tex] if model_tex else []) + tex0s:
        if t is not None and mat.tex in t.textures:
            img, fmt = t.decode(mat.tex, mat.pal)
            break
    tp = mat.tex_param
    wrap = (bool(tp >> 16 & 1), bool(tp >> 17 & 1), bool(tp >> 18 & 1), bool(tp >> 19 & 1))
    translucent = mat.alpha < 31 or fmt in (1, 6)
    return img, wrap, translucent


def batch_colours(b):
    mat = b.material
    if b.col is not None:
        return b.col
    if b.nrm is not None and mat.lights:
        dif = np.array(mat.diffuse) / 255.0
        amb = np.array(mat.ambient) / 255.0
        light = np.array([0.0, 0.8, 0.6])
        ndl = np.clip(b.nrm @ light, 0, 1)[..., None]
        return np.clip(amb + dif * ndl + 0.15, 0, 1)
    return None


def draw_model(canvas, model, tex0s, model_tex, xform, cap=None, above=False, order=0):
    """Draws every batch of a Model through xform (4x4)."""
    for k, b in enumerate(model.batches()):
        img, wrap, translucent = material_draw_args(b.material, tex0s, model_tex)
        pos = b.pos @ xform[:3, :3].T + xform[:3, 3]
        uv = b.uv * np.array(b.material.scale) + np.array(b.material.trans)
        pa = b.material.alpha / 31.0
        # Front faces seen from above have a negative signed area in image space (x right, z down); a material
        # that renders front faces only (polygon attr bit 7 without bit 6) hides the rest.
        pa_bits = b.material.poly_attr
        cull = None
        if (pa_bits >> 7) & 1 and not (pa_bits >> 6) & 1:
            cull = CULL_FRONT
        elif (pa_bits >> 6) & 1 and not (pa_bits >> 7) & 1:
            cull = -CULL_FRONT
        canvas.draw(pos, uv, batch_colours(b), img, wrap, translucent=translucent, cull=cull, cap=cap,
                    above=above, poly_alpha=pa if translucent else 1.0, order_key=order + k * 1e-3)


CULL_FRONT = -1


def dp_map(key, spec, headers, sprites):
    const, name, species, sprite_const = spec
    hd = headers[const]
    mw, mh, hdr, alt, land = dp_matrix(hd['matrix'])
    cells = [(i % mw, i // mw) for i in range(mw * mh)
             if land[i] != 0xFFFF and (hdr is None or hdr[i] == hd['id'])]
    cx0, cz0 = min(c[0] for c in cells), min(c[1] for c in cells)
    cx1, cz1 = max(c[0] for c in cells) + 1, max(c[1] for c in cells) + 1
    W, H = (cx1 - cx0) * 32, (cz1 - cz0) * 32
    area = struct.unpack_from('<4H', dp_member('files/fielddata/areadata/area_data', hd['area']), 0)
    prop_set, tex_set = area[0], area[1]
    map_tex = ds_nitro.tex0_of(dp_member('files/fielddata/areadata/area_map_tex/map_tex_set', tex_set))
    prop_tex = ds_nitro.tex0_of(dp_member('files/fielddata/areadata/area_build_model/areabm_texset', prop_set))
    blocked = [['1'] * W for _ in range(H)]
    water = [['.'] * W for _ in range(H)]
    floor = np.full((H * TILE, W * TILE), np.inf, np.float32)  # head-height cap per pixel; inf over blocked tiles
    blocks = []
    for (cx, cz) in cells:
        d = dp_member('files/fielddata/land_data/land_data_release', land[cz * mw + cx])
        sz_attr, sz_props, sz_model, sz_bdhc = struct.unpack_from('<4I', d, 0)
        p = 16
        attrs = struct.unpack_from('<1024H', d, p)
        p += sz_attr
        props = []
        for i in range(sz_props // 0x30):
            f = struct.unpack_from('<10i', d, p + i * 0x30)
            props.append((f[0], np.array(f[1:4]) / 4096, np.array(f[7:10]) / 4096))
        p += sz_props
        model_data = d[p:p + sz_model]
        p += sz_model
        bdhc = Bdhc(d[p:p + sz_bdhc])
        ox, oz = (cx - cx0) * 32, (cz - cz0) * 32
        for ty in range(32):
            for tx in range(32):
                a = attrs[ty * 32 + tx]
                beh, col = a & 0xFF, a >> 15
                gx, gy = ox + tx, oz + ty
                if beh == DP_WATERFALL:
                    water[gy][gx] = 'f'
                elif beh in DP_SURF:
                    water[gy][gx] = 'w'
                elif not col:
                    blocked[gy][gx] = '0'
                if blocked[gy][gx] == '0':
                    hs = bdhc.heights(tx * 16 - 256 + 8, ty * 16 - 256 + 8)
                    if hs:
                        floor[gy * 16:gy * 16 + 16, gx * 16:gx * 16 + 16] = max(hs) + HEAD
        blocks.append((cx, cz, model_data, props, alt[cz * mw + cx] if alt else 0))
    ground = Canvas(W * TILE, H * TILE)
    top = Canvas(W * TILE, H * TILE)
    for canvas, above in ((ground, False), (top, True)):
        for order, (cx, cz, model_data, props, altitude) in enumerate(blocks):
            # block centre in canvas pixels: blocks are 512 units, model space -256..256
            bx, bz = (cx - cx0) * 512 + 256, (cz - cz0) * 512 + 256
            models, mtex = ds_nitro.models_of(model_data)
            xf = np.eye(4)
            xf[:3, 3] = (bx, altitude * 16, bz)
            for m in models:
                draw_model(canvas, m, [map_tex], mtex, xf, cap=floor, above=above, order=order)
            for mid, ppos, pscale in props:
                pm, ptex = ds_nitro.models_of(prop_model(mid))
                pxf = np.eye(4)
                pxf[:3, :3] = np.diag(np.where(pscale == 0, 1, pscale))
                pxf[:3, 3] = ppos + (bx, altitude * 16, bz)
                for m in pm:
                    draw_model(canvas, m, [prop_tex], ptex, pxf, cap=floor, above=above, order=order + 0.5)
        canvas.flush()
    objs, warps = dp_events(hd['events'])
    sid = sprites[sprite_const] if isinstance(sprite_const, str) else sprite_const
    leg = [o for o in objs if o['sprite'] == sid]
    if leg:
        spot_hint = (leg[0]['x'] - cx0 * 32, leg[0]['z'] - cz0 * 32)
    else:
        spot_hint = (W // 2, H // 2)
    if warps:
        arrive_hint = (warps[0]['x'] - cx0 * 32, warps[0]['z'] - cz0 * 32)
    else:
        arrive_hint = (W // 2, H - 1)
    print(f'  {key}: {W}x{H} cells {cells} area {hd["area"]} (tex {tex_set}, props {prop_set}) '
          f'legend obj {leg[:1]} warps {[(w["x"], w["z"]) for w in warps]}')
    return finish(key, 'dp', name, species, ground.image(), top.image(), blocked, water, arrive_hint, spot_hint,
                  dict(source=dict(map=const, matrix=hd['matrix'], events=hd['events'],
                                   legendObject=bool(leg))), depth=ground.depth)


_PROPS = {}


# ------------------------------------------------------------------------------------------------------- BW2
# key: (zone (res/field/zones, events), display name, species, legendary: its npc script, ('prop', res_id),
# or None for the species' OBJ_CODE_[POKEMON_]<SPECIES> object; options: window = chunks kept around the
# legendary when the zone lies on a big matrix such as the overworld)
BW2_MAPS = {
    'bw2-relic-castle-volcarona': ('relic_castle_23', 'RELIC CASTLE', 'volcarona', 'RelicCastle23_Npc_VolcaronaBattle'),
    'bw2-guidance-chamber-cobalion': ('guidance_chamber', 'GUIDANCE CHAMBER', 'cobalion', 'GuidanceChamber_Npc_Cobalion'),
    # the Moor is where the trio meet Keldeo; its legend spot is the npc who tells of them
    'bw2-moor-of-icirrus-virizion': ('moor_of_icirrus', 'MOOR OF ICIRRUS', 'virizion', 'MoorOfIcirrus_Npc_ArtistLegend'),
    'bw2-giant-chasm-kyurem': ('giant_chasm_6', 'GIANT CHASM', 'kyurem', 'GiantChasm6_Npc_KyuremAfter'),
    # Dragonspiral Tower's roof: one 'legendary dragon' object, Reshiram or Zekrom by version
    'bw2-dragonspiral-tower-reshiram': ('dragonspiral_tower_9', 'DRAGONSPIRAL TOWER', 'reshiram',
                                        'DragonspiralTower9_Npc_LegendaryDragon'),
    'bw2-dragonspiral-tower-zekrom': ('dragonspiral_tower_9', 'DRAGONSPIRAL TOWER', 'zekrom',
                                      'DragonspiralTower9_Npc_LegendaryDragon'),
    # Landorus has no object event (its encounter is scripted at the shrine): the spot is before the shrine prop
    'bw2-abundant-shrine-landorus': ('abundant_shrine', 'ABUNDANT SHRINE', 'landorus', ('prop', 177)),
    'bw2-twist-mountain-regigigas': ('twist_mountain_8', 'TWIST MOUNTAIN', 'regigigas',
                                     'TwistMountain8_Npc_RegigigasStatue'),
    'bw2-iceberg-chamber-regice': ('iceberg_chamber', 'ICEBERG CHAMBER', 'regice', 'IcebergChamber_Npc_Regice'),
    'bw2-rock-peak-chamber-regirock': ('rock_peak_chamber', 'ROCK PEAK CHAMBER', 'regirock',
                                       'RockPeakChamber_Npc_RegirockBattle'),
    'bw2-iron-chamber-registeel': ('iron_chamber', 'IRON CHAMBER', 'registeel', 'IronChamber_Npc_RegisteelBattle'),
    'bw2-reversal-mountain-heatran': ('reversal_mountain_5', 'REVERSAL MOUNTAIN', 'heatran',
                                      'ReversalMountain5_Npc_HeatranBattle'),
    'bw2-cave-of-being-uxie': ('cave_of_being', 'CAVE OF BEING', 'uxie', None),
    'bw2-cave-of-being-mesprit': ('cave_of_being', 'CAVE OF BEING', 'mesprit', None),
    'bw2-cave-of-being-azelf': ('cave_of_being', 'CAVE OF BEING', 'azelf', None),
    'bw2-celestial-tower-mesprit': ('celestial_tower', 'CELESTIAL TOWER', 'mesprit',
                                    'CelestialTower_Npc_PokemonMesprit'),
    'bw2-marvelous-bridge-cresselia': ('marvelous_bridge', 'MARVELOUS BRIDGE', 'cresselia',
                                       'MarvelousBridge_Npc_CresseliaBattle', {'window': 1}),
    'bw2-route-11-virizion': ('route_11', 'ROUTE 11', 'virizion', 'Route11_Npc_VirizionBattle', {'window': 1}),
    'bw2-route-13-cobalion': ('route_13', 'ROUTE 13', 'cobalion', 'Route13_Npc_CobalionBattle', {'window': 1}),
    'bw2-route-22-terrakion': ('route_22', 'ROUTE 22', 'terrakion', 'Route22_Npc_TerrakionBattle', {'window': 1}),
    'bw2-route-23-azelf': ('route_23', 'ROUTE 23', 'azelf', 'Route23_Npc_AzelfBattle', {'window': 1}),
    'bw2-nacrene-city-uxie': ('nacrene_city', 'NACRENE CITY', 'uxie', 'NacreneCity_Npc_UxieBattle', {'window': 1}),
}
# BW2 tile classes (include/field/map/map_attribute.h): surfable water, and the waterfall
BW2_SURF = {0x3D, 0x3E, 0x3F, 0x42, 0x43, 0x94, 0x95, 0x96, 0x97}
BW2_WATERFALL = 0x40
BW2_STRENGTH_HOLE = 0x1D  # walkable here: the mini-game has no Strength boulders, so the holes count as filled


def bw2_try(path):
    try:
        return fetch('pokebw2', path)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def bw2_listing(path):
    """Names in a folder of the pinned pokebw2 tree (GitHub contents API; the recursive tree is truncated)."""
    name, sha = REPOS['pokebw2']
    url = f'https://api.github.com/repos/{name}/contents/{path}?ref={sha}'
    dest = CACHE / 'pokebw2' / 'listings' / (path.replace('/', '__') + '.json')
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'portfolio-export'})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    data = dest.read_bytes()
    sources[url] = hashlib.sha256(data).hexdigest()
    return [e['name'] for e in json.loads(data)]


def bw2_prop_models(zone):
    """res_id -> prop folder, from the zone's area's prop bundle (zones/<zone>.json -> areas/<area>.json)."""
    area = json.loads(fetch('pokebw2', f'res/field/zones/{zone}.json'))['area']
    info = json.loads(fetch('pokebw2', f'res/field/areas/{area[len("AREA_"):].lower()}.json'))
    bundle = info['prop_bundle'] or ''
    if not bundle.startswith('FIELD_PROPS_EXTERIOR_'):
        return {}, bundle
    folder = 'res/field/props/exterior/models/' + bundle[len('FIELD_PROPS_EXTERIOR_'):].lower()
    out = {}
    for n in bw2_listing(folder):
        meta = json.loads(fetch('pokebw2', f'{folder}/{n}/data.json'))
        out[meta['res_id']] = f'{folder}/{n}'
    return out, bundle


def bw2_map(key, spec):
    zone, name, species, legend = spec[:4]
    opts = spec[4] if len(spec) > 4 else {}
    zinfo = json.loads(fetch('pokebw2', f'res/field/zones/{zone}.json'))
    mx = json.loads(fetch('pokebw2', f'res/field/matrices/{zinfo["matrix"][len("MAP_MATRIX_"):].lower()}.json'))
    matrix = mx['maps']
    events = json.loads(fetch('pokebw2', f'res/field/events/{zone}.json'))
    if legend is None:
        models = (f'OBJ_CODE_POKEMON_{species.upper()}', f'OBJ_CODE_{species.upper()}')
        leg = [n for n in events['npcs'] if n['model'] in models]
        legend = leg[0]['model'] if leg else None
    elif isinstance(legend, str):
        leg = [n for n in events['npcs'] if n.get('script') == legend]
    else:
        leg = []
    sel = [(c, r) for r in range(len(matrix)) for c in range(len(matrix[0]))
           if matrix[r][c] and matrix[r][c].startswith('MAP_MODEL_')]
    if 'window' in opts:
        # a zone on a big matrix (the overworld): the legendary's chunk and its zone's chunks within the window
        lx, lz = leg[0]['grid']['x'] // 32, leg[0]['grid']['z'] // 32
        zones = mx.get('zones')
        want = 'ZONE_' + zone.upper()
        sel = [(c, r) for c, r in sel if abs(c - lx) <= opts['window'] and abs(r - lz) <= opts['window']
               and (zones is None or zones[r][c] == want or (c, r) == (lx, lz))]
        # fill holes in the kept rectangle with whatever chunk lies there (a neighbouring zone's edge)
        c0, c1 = min(c for c, _ in sel), max(c for c, _ in sel)
        r0, r1 = min(r for _, r in sel), max(r for _, r in sel)
        sel = [(c, r) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)
               if matrix[r][c] and matrix[r][c].startswith('MAP_MODEL_')]
    cx0, cz0 = min(c for c, _ in sel), min(r for _, r in sel)
    cols, rows = max(c for c, _ in sel) - cx0 + 1, max(r for _, r in sel) - cz0 + 1
    W, H = cols * 32, rows * 32
    blocked = [['1'] * W for _ in range(H)]
    water = [['.'] * W for _ in range(H)]
    cells = []
    classes = {}
    props, bundle, placed, missing = None, None, [], []
    prop_spots = []
    prop_list = []
    for (gc, gr) in sel:
        if True:
            m = matrix[gr][gc]
            c, r = gc - cx0, gr - cz0
            folder = 'res/field/maps/models/' + m[len('MAP_MODEL_'):].lower()
            glb = fetch('pokebw2', folder + '/model.glb')
            base = folder + '/'
            load = lambda uri, base=base: Image.open(io.BytesIO(fetch('pokebw2', norm(base + uri))))
            bats, gj = ds_glb.batches(glb, load)
            for node in gj['nodes']:
                m = re.match(r'bw2_prop_\d+_id_(\d+)$', node.get('name', ''))
                if not m:
                    continue
                if props is None:
                    props, bundle = bw2_prop_models(zone)
                pf = props.get(int(m[1]))
                xf = ds_glb.node_xform(node)
                t = xf[:3, 3]
                prop_list.append(dict(id=int(m[1]), name=pf.rsplit('/', 1)[1] if pf else None, rendered=pf is not None,
                                      at=((c * 512 + 256 + t[0]) / TILE, (r * 512 + 256 + t[2]) / TILE)))
                if pf is None:
                    missing.append(int(m[1]))
                    continue
                pload = lambda uri, base=pf + '/': Image.open(io.BytesIO(fetch('pokebw2', norm(base + uri))))
                if isinstance(legend, tuple) and int(m[1]) == legend[1]:
                    t = xf[:3, 3]
                    prop_spots.append((int((c * 512 + 256 + t[0]) // TILE), int((r * 512 + 256 + t[2]) // TILE)))
                for b in ds_glb.batches(fetch('pokebw2', pf + '/model.glb'), pload)[0]:
                    b.pos = b.pos @ xf[:3, :3].T + xf[:3, 3]
                    bats.append(b)
                placed.append(int(m[1]))
            cells.append((c, r, bats))
            layers = []
            for li in range(4):
                t = bw2_try(f'{folder}/terrain_{li}.csv')
                if t is None:
                    break
                layers.append(t.decode().splitlines()[1:])
            for li, lines in enumerate(layers):
                for line in lines:
                    f = line.split(',')
                    tx, tz, tt = int(f[0]), int(f[1]), int(f[5])
                    gx, gy = c * 32 + tx, r * 32 + tz
                    if tt == 0xFFFFFFFF:
                        continue
                    flags, cls = (tt >> 16) & 0xFF, tt & 0xFFFF
                    classes[(flags, cls)] = classes.get((flags, cls), 0) + 1
                    if cls == BW2_WATERFALL:
                        water[gy][gx] = 'f'
                    elif cls in BW2_SURF or flags & 2:
                        if water[gy][gx] == '.' and blocked[gy][gx] == '1':
                            water[gy][gx] = 'w'
                    elif not flags & 1 or cls == BW2_STRENGTH_HOLE:
                        blocked[gy][gx] = '0'
                        water[gy][gx] = '.'
    print(f'  {key}: {W}x{H} cells {[(c, r) for c, r, _ in cells]} tile (flags, class): '
          + ', '.join(f'{f:02x}/{k:02x}:{n}' for (f, k), n in sorted(classes.items()))
          + f' props {bundle}: placed {placed} missing {missing}')

    def render(cap=None, above=False):
        cv = Canvas(W * TILE, H * TILE)
        for order, (c, r, bats) in enumerate(cells):
            off = np.array([c * 512 + 256, 0, r * 512 + 256])
            for k, b in enumerate(bats):
                translucent = b.alpha_mode == 'BLEND'
                cv.draw(b.pos + off, b.uv, b.col, b.img, b.wrap, translucent=translucent,
                        cull=None if b.double_sided else CULL_FRONT, cap=cap, above=above,
                        poly_alpha=1.0, order_key=order + k * 1e-3)
        cv.flush()
        return cv

    full = render()
    floor = np.full((H * TILE, W * TILE), np.inf, np.float32)
    for gy in range(H):
        for gx in range(W):
            if blocked[gy][gx] == '0':
                d = full.depth[gy * 16:gy * 16 + 16, gx * 16:gx * 16 + 16]
                d = d[np.isfinite(d)]
                if d.size:
                    floor[gy * 16:gy * 16 + 16, gx * 16:gx * 16 + 16] = np.percentile(d, 25) + HEAD
    ground = render(floor)
    top = render(floor, True)
    # Each prop's footprint: the blocked dry tiles under its origin (the tile it is centred in, or the 2x2 around a
    # tile corner). A prop without a model gets a stand-in on each footprint tile: a breakable rock for a one-tile
    # prop, a boulder per tile for anything bigger.
    gimg = ground.image()
    stand_ins = []
    tiles = {}
    for pr in prop_list:
        fx, fz = pr['at']
        xs = [int(fx - 0.5), int(fx - 0.5) + 1] if abs(fx % 1) < 0.25 or abs(fx % 1) > 0.75 else [int(fx)]
        zs = [int(fz - 0.5), int(fz - 0.5) + 1] if abs(fz % 1) < 0.25 or abs(fz % 1) > 0.75 else [int(fz)]
        pr['tile'] = (int(fx), int(fz))
        pr['footprint'] = [(x, z) for z in zs for x in xs if 0 <= x < W and 0 <= z < H
                           and blocked[z][x] == '1' and water[z][x] == '.']
    # A prop bigger than its origin's 2x2 leaves more blocked tiles that render as floor around it: the invisible-wall
    # tiles touching a model-less prop's footprint (8-neighbours, repeatedly) belong to it.
    foot = {t for pr in prop_list for t in pr['footprint']}
    loose = set(invisible_walls(blocked, water, full.depth, foot))
    grown = True
    while grown:
        grown = False
        for pr in prop_list:
            if pr['rendered'] or not pr['footprint']:
                continue
            near = {(x + dx, z + dz) for x, z in pr['footprint'] for dx in (-1, 0, 1) for dz in (-1, 0, 1)} & loose
            if near:
                pr['footprint'] += sorted(near)
                loose -= near
                grown = True
    for pr in prop_list:
        if not pr['rendered']:
            kind = 'rock' if len(pr['footprint']) == 1 else 'boulder'
            for x, z in pr['footprint']:
                if tiles.get((x, z)) != 'boulder':  # props overlapping on a tile: the boulder wins
                    tiles[(x, z)] = kind
    for (x, z), kind in sorted(tiles.items(), key=lambda t: (t[0][1], t[0][0])):
        paste_tile(gimg, x, z, stand_in(kind))
        stand_ins.append((x, z, kind))
    ox, oz = cx0 * 32, cz0 * 32
    if leg:
        spot_hint = (leg[0]['grid']['x'] - ox, leg[0]['grid']['z'] - oz)
    elif prop_spots:
        spot_hint = prop_spots[0]
    else:
        spot_hint = (W // 2, H // 2)
    warps = [w for w in events.get('warps', [])
             if 0 <= w['grid']['x'] // 16 - ox < W and 0 <= w['grid']['z'] // 16 - oz < H]
    if 'arrive' in opts:
        arrive_hint = opts['arrive']
    elif warps:
        arrive_hint = (warps[0]['grid']['x'] // 16 - ox, warps[0]['grid']['z'] // 16 - oz)
    else:
        arrive_hint = (W // 2, H - 1)
    src = dict(zone=zone, chunks=[cx0, cz0, cols, rows])
    if isinstance(legend, tuple):
        src['legendProp'] = f'prop res_id {legend[1]}' if prop_spots else None
    else:
        src['legendObject'] = legend if leg else None
    return finish(key, 'bw2', name, species, gimg, top.image(), blocked, water, arrive_hint, spot_hint,
                  dict(source=src), depth=full.depth, props=prop_list, stand_ins=stand_ins)


def norm(path):
    parts = []
    for p in path.split('/'):
        if p == '..':
            parts.pop()
        elif p and p != '.':
            parts.append(p)
    return '/'.join(parts)




def prop_model(mid):
    if mid not in _PROPS:
        _PROPS[mid] = dp_member('files/fielddata/build_model/build_model', mid)
    return _PROPS[mid]


# ------------------------------------------------------------------------------------------------------- main
def main():
    only = set(sys.argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    out = json.loads(DATA.read_text(encoding='utf-8')) if DATA.exists() and only else {}
    for src in out.pop('sources', []):  # a partial run keeps the other maps' sources
        sources.setdefault(src['url'], src['sha256'])
    headers = dp_headers()
    sprites = dp_sprites()
    for key, spec in DP_MAPS.items():
        if only and key not in only:
            continue
        out[key] = dp_map(key, spec, headers, sprites)
    for key, spec in BW2_MAPS.items():
        if only and key not in only:
            continue
        out[key] = bw2_map(key, spec)
    out['sources'] = [{'url': u, 'sha256': s} for u, s in sorted(sources.items())]
    DATA.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
