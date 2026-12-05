"""The museum behind the Hoopa ring on Seofon's House 2F: the rest of the owner's cards, one sorted page per glass stand.

The building is FireRed's Pewter Museum of Science (PewterCity_Museum_1F and _2F at pokefirered's pinned revision),
drawn from its own tiles the way export-rustboro.py draws FireRed maps (FRLG's 640/7 tileset split, 32-bit metatile
attributes). Its stairs join the two floors; the ring home stands on the front door's mat. The museum's own exhibits
stay (the fossils, the MOON STONE, the SPACE SHUTTLE) and the pages stand in glass cases along each floor's back
wall; on 2F the KYOGRE cards (connecting art) have a long case of their own. May keeps the front desk, with shiny
Treecko, Torchic and Mudkip wandering the lobby.

The pages come from collection/pages.json (collection/sorter.py over collection/collection.json, editable with
collection/admin.py). Each stand shows its page's cards in miniature and opens the binder viewer. The card scans are
public/rustboro/museum/<id>.jpg, with where each came from in collection/images.json; a card without a scan shows in
its type's colour on the stand.
"""
import json, struct
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PORTFOLIO = HERE.parents[1]
COLLECTION = HERE / 'collection'
SCANS = PORTFOLIO / 'public/rustboro/museum'
T = 16

F1, F2 = 'PewterCity_Museum_1F', 'PewterCity_Museum_2F'
RING, ARRIVE = (14, 9), (14, 8)                   # 1F: the ring on the front door's mat, Seofon one step inside
STAIRS_1F, STAIRS_2F = (8, 8), (11, 8)            # the maps' own stair warps; arriving, Seofon steps off them
LAND_1F, LAND_2F = (7, 8), (12, 8)
CURATOR = (16, 5)                                 # May, behind the front desk where the museum's receptionist stands
LOBBY = [17, 2, 26, 8]                            # where the Hoenn starters (shiny) wander, out front of the desk
STARTERS = [('treecko', 20, 4), ('torchic', 23, 6), ('mudkip', 19, 7)]
# glass stands along the back walls, pages in order: 1F's exhibit hall first, then 2F
STANDS_1F = [(1, 2), (3, 2), (5, 2), (7, 2), (9, 2), (11, 2), (13, 2)]
STANDS_2F = [(1, 2), (3, 2), (5, 2), (7, 2), (11, 2), (13, 2), (15, 2)]
FEATURE, FEATURE_AT = 'kyogre-sea', (13, 7)       # the connecting art: a three-tile case on 2F (its left tile)
# the museum's own exhibits (pokefirered data/maps/PewterCity_Museum_*/scripts.inc, abridged)
EXHIBITS_1F = [((x, y), text) for x in range(3, 7) for y, text in ((4, ["AERODACTYL Fossil", "A primitive and rare POKéMON."]),
                                                                   (7, ["KABUTOPS Fossil", "A primitive and rare POKéMON."]))]
EXHIBITS_2F = ([((x, y), ["Meteorite that fell on MT. MOON.", "(MOON STONE)"]) for x in range(2, 6) for y in (5, 6)]
               + [((x, y), "SPACE SHUTTLE") for x in (14, 15, 16) for y in (4, 5)])

TYPE = {'normal': (154, 154, 124), 'fire': (217, 112, 58), 'water': (79, 134, 214), 'grass': (95, 165, 72), 'electric': (216, 181, 44),
        'ice': (124, 198, 198), 'fighting': (176, 68, 60), 'poison': (148, 73, 154), 'ground': (201, 165, 90), 'flying': (143, 132, 216),
        'psychic': (216, 85, 127), 'bug': (147, 165, 42), 'rock': (168, 145, 60), 'ghost': (94, 76, 138), 'dragon': (92, 63, 214),
        'dark': (90, 74, 64), 'steel': (140, 140, 168), 'fairy': (214, 138, 176)}
WOOD = [(56, 36, 28), (98, 64, 40), (148, 100, 60)]
GLASS, FRAME, FELT = (196, 228, 240), (48, 56, 72), (36, 36, 46)


def floor(er, name):
    """A FireRed map's ground and above layers and its collision (as export-rustboro.py's frlg_room draws them)."""
    get, legacy, FR = er.get, er.legacy, er.FIRERED
    events = json.loads(get(FR, f'data/maps/{name}/map.json').read_text())
    layout = next(l for l in json.loads(get(FR, 'data/layouts/layouts.json').read_text())['layouts'] if l and l.get('id') == events['layout'])
    w, h = layout['width'], layout['height']
    raw = get(FR, layout['blockdata_filepath']).read_bytes(); blocks = list(struct.unpack(f'<{w * h}H', raw[:w * h * 2]))
    pri, sec = er.tileset_dir(layout['primary_tileset'], 'primary'), er.tileset_dir(layout['secondary_tileset'], 'secondary')
    metas = [legacy.load_metatiles(get(FR, f'{d}/metatiles.bin')) for d in (pri, sec)]
    attrs = []
    for d in (pri, sec):
        data = get(FR, f'{d}/metatile_attributes.bin').read_bytes(); attrs.append(list(struct.unpack(f'<{len(data) // 4}I', data)))
    tiles = []
    for d in (pri, sec):
        tw, _, _, _, idx = legacy.png_indexed(get(FR, f'{d}/tiles.png').read_bytes()); tiles.append(legacy.extract_tiles(idx, tw))
    pals = [legacy.parse_jasc_pal(get(FR, f"{pri if i < 7 else sec}/palettes/{i:02d}.pal")) for i in range(13)]
    def meta(x, y):
        mid = blocks[y * w + x] & 0x3FF; part = 0 if mid < 640 else 1; mid = mid if mid < 640 else mid - 640
        return (metas[part][mid], attrs[part][mid]) if mid < len(metas[part]) else (None, 0)
    layers = []
    for top in (False, True):
        img = Image.new('RGBA', (w * T, h * T), (0, 0, 0, 0)); px = img.load()
        for y in range(h):
            for x in range(w):
                refs, attr = meta(x, y)
                if refs: er.draw_metatile(px, x * T, y * T, refs, (attr >> 29) & 3, top, tiles[0], tiles[1], pals, {}, 640)
        layers.append(img)
    blocked = [['1' if (blocks[y * w + x] >> 10) & 3 else '0' for x in range(w)] for y in range(h)]
    return layers[0], layers[1], blocked, w, h


def card_tint(card, S):
    sp = (card.get('species') or [None])[0]
    return TYPE.get(S[sp][2].split()[0], (120, 120, 130)) if sp in S else (70, 110, 170)


def thumb(cid, w, h, fallback):
    f = SCANS / f'{cid}.jpg'
    if f.exists(): return Image.open(f).convert('RGBA').resize((w, h), Image.BOX)
    return Image.new('RGBA', (w, h), (*fallback, 255))


def stand(cards, tints):
    """A glass stand (16 x 26, its base on its tile): a wooden pedestal under a glass top holding the page 3 x 3."""
    im = Image.new('RGBA', (16, 26), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((2, 16, 13, 25), fill=WOOD[1]); d.rectangle((2, 16, 13, 17), fill=WOOD[2]); d.line((2, 25, 13, 25), fill=WOOD[0])
    d.rectangle((1, 2, 14, 16), fill=GLASS, outline=FRAME); d.rectangle((2, 3, 13, 15), fill=FELT)
    for i, cid in enumerate(cards[:9]):
        r, c = divmod(i, 3); im.alpha_composite(thumb(cid, 3, 3, tints[cid]), (3 + c * 4, 4 + r * 4))
    d.line((2, 3, 2, 14), fill=(255, 255, 255, 150)); d.point((12, 3), fill=(255, 255, 255, 255))
    return im


def long_case(cards, tints):
    """The connecting art's case (48 x 30, three tiles): the cards side by side."""
    im = Image.new('RGBA', (48, 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((1, 18, 46, 29), fill=WOOD[1]); d.rectangle((1, 18, 46, 19), fill=WOOD[2]); d.line((1, 29, 46, 29), fill=WOOD[0])
    d.rectangle((0, 0, 47, 18), fill=GLASS, outline=FRAME); d.rectangle((2, 2, 45, 16), fill=(30, 40, 70))
    for k, cid in enumerate(cards[:3]): im.alpha_composite(thumb(cid, 11, 13, tints[cid]), (4 + k * 14, 3))
    d.line((2, 2, 2, 15), fill=(255, 255, 255, 150))
    return im


def place(ground, above, sprite, tx, ty):
    """A sprite standing on tile (tx, ty): the part on its own row goes in the ground layer, what rises above in the
    above layer (so Seofon walks behind it from the row above and in front of it from below)."""
    x, y, cut = tx * T, (ty + 1) * T - sprite.height, sprite.height - T
    above.alpha_composite(sprite.crop((0, 0, sprite.width, cut)), (x, y))
    ground.alpha_composite(sprite.crop((0, cut, sprite.width, sprite.height)), (x, y + cut))


def build(er, out_dir, home):
    """Writes both floors' layers to out_dir; returns (rooms, binders, arrival) for seofon.json.
    home: the 2F ring's tile in Seofon's House; coming back, Seofon lands just below it."""
    sorter = load_sorter()
    coll = json.loads((COLLECTION / 'collection.json').read_text(encoding='utf-8'))
    cards = {c['id']: c for c in sorter.load(coll)}
    pages = json.loads((COLLECTION / 'pages.json').read_text(encoding='utf-8'))['pages']
    images = (json.loads((COLLECTION / 'images.json').read_text(encoding='utf-8')).get('cards', {})
              if (COLLECTION / 'images.json').exists() else {})
    stands = [('about-museum', p) for p in STANDS_1F] + [('about-museum-2f', p) for p in STANDS_2F]
    if len(pages) > len(stands): raise SystemExit(f'{len(pages)} pages but {len(stands)} stands: add some to seofon_museum.STANDS_*')
    tints = {i: card_tint(c, sorter.S) for i, c in cards.items()}
    trio = [i for i in sorted(cards) if cards[i].get('art') == FEATURE]

    def info(cid):
        c, im = cards[cid], images.get(cid, {})
        return dict(src=f'/rustboro/museum/{cid}.jpg', name=c['name'], set=im.get('set', ''), code=im.get('code') or c.get('code', ''))
    binders = {f'museum-{n}': dict(title=pg['theme'].upper(), cards=[info(i) for i in pg['cards']]) for n, pg in enumerate(pages, 1)}
    binders['museum-kyogre'] = dict(title='KYOGRE', cards=[info(i) for i in trio])

    rooms = {}
    for key, name, exhibits in (('about-museum', F1, EXHIBITS_1F), ('about-museum-2f', F2, EXHIBITS_2F)):
        ground, above, blocked, w, h = floor(er, name)
        inspect = [dict(x=x, y=y, text=text) for (x, y), text in exhibits]
        for n, ((room, (x, y)), _) in enumerate(zip(stands, pages), 1):
            if room != key: continue
            place(ground, above, stand(pages[n - 1]['cards'], tints), x, y); blocked[y][x] = '1'
            inspect.append(dict(x=x, y=y, kind='binder', page=f'museum-{n}'))
        if key == 'about-museum-2f':
            fx, fy = FEATURE_AT
            place(ground, above, long_case(trio, tints), fx, fy)
            for x in range(fx, fx + 3): blocked[fy][x] = '1'; inspect.append(dict(x=x, y=fy, kind='binder', page='museum-kyogre'))
        stem = 'museum' if key == 'about-museum' else 'museum-2f'
        ground.save(out_dir / f'{stem}.png', optimize=True); above.save(out_dir / f'{stem}-above.png', optimize=True)
        rooms[key] = dict(width=w, height=h, name='MUSEUM' if key == 'about-museum' else 'MUSEUM 2F', popup='wood',
                          ground=f'/rustboro/seofon/{stem}.png', above=f'/rustboro/seofon/{stem}-above.png',
                          blocked=[''.join(r) for r in blocked], folk=[], exits=[], closed=[], inspect=inspect)

    f1, f2 = rooms['about-museum'], rooms['about-museum-2f']
    f1['folk'] = [dict(id='curator', x=CURATOR[0], y=CURATOR[1], src='/rustboro/people/may.png', h=32, facing='left', moves=False, looks=True),
                  *[dict(id=mon, x=x, y=y, src=f'/rustboro/mons/{mon}.png', h=32, facing='down', moves=True, looks=False, mon=True, shiny=True,
                         roam=LOBBY) for mon, x, y in STARTERS]]
    f1['warps'] = [dict(x=STAIRS_1F[0], y=STAIRS_1F[1], to='about-museum-2f', tx=LAND_2F[0], ty=LAND_2F[1], dir='right')]
    f2['warps'] = [dict(x=STAIRS_2F[0], y=STAIRS_2F[1], to='about-museum', tx=LAND_1F[0], ty=LAND_1F[1], dir='left')]
    f1['rings'] = [dict(x=RING[0], y=RING[1], to='about-2f', tx=home[0], ty=home[1] + 1, dir='down',
                        text=["The golden ring hums softly. Through it, the gallery on 2F shimmers.", "Go back through the ring?"])]
    arrive = dict(map='about-museum', tx=ARRIVE[0], ty=ARRIVE[1], dir='up')
    return rooms, binders, arrive


def load_sorter():
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location('collection_sorter', COLLECTION / 'sorter.py')
    mod = importlib.util.module_from_spec(spec); sys.path.insert(0, str(COLLECTION)); spec.loader.exec_module(mod)
    return mod
