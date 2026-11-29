"""Sprite manifest for the Pokemon that live on the "More projects" cards (src/data/card-residents.json).

Each visit, a random third of the cards get a random resident from this pool, who stays on that card
(pickCardResidents in src/lib/pokemon-overworld.ts). The pool is Mystery Dungeon's own cast: the
player and partner choices across the series, plus PMD partner favourites, minus species already
roaming the page. Sheets are the attributed SpriteCollab packs already in public/friend-areas/sprites
(see public/friend-areas/catalog.json for revisions and credits); card residents never hop, so Idle,
Walk and Sleep are all they need. Sizing follows scripts/export-overworld.py: scale to a target
rendered height (tasks/lessons.md, lesson 1). Run: python scripts/export-card-residents.py
"""
import json, xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'public'
SPRITES = PUBLIC / 'friend-areas/sprites'
OUT = ROOT / 'src/data/card-residents.json'

# (species key, national dex, target rendered height px).
POOL = [
    ('pikachu', 25, 24), ('bulbasaur', 1, 25), ('charmander', 4, 26), ('chikorita', 152, 26), ('cyndaquil', 155, 23),
    ('totodile', 158, 26), ('treecko', 252, 27), ('torchic', 255, 23), ('mudkip', 258, 23), ('turtwig', 387, 23),
    ('chimchar', 390, 26), ('piplup', 393, 23), ('snivy', 495, 26), ('tepig', 498, 23), ('oshawott', 501, 25),
    ('chespin', 650, 25), ('fennekin', 653, 25), ('froakie', 656, 25), ('litten', 725, 23), ('popplio', 728, 23),
    ('grookey', 810, 25), ('scorbunny', 813, 27), ('sobble', 816, 24), ('sprigatito', 906, 24), ('fuecoco', 909, 25),
    ('quaxly', 912, 25), ('meowth', 52, 26), ('psyduck', 54, 27), ('togepi', 175, 20), ('marill', 183, 23),
    ('riolu', 447, 27), ('shinx', 403, 23), ('pachirisu', 417, 21), ('buneary', 427, 26), ('mimikyu', 778, 25),
    ('dedenne', 702, 21), ('jigglypuff', 39, 22), ('cubone', 104, 25), ('litwick', 607, 23), ('emolga', 587, 23),
]


def animation(folder, requested):
    anims = {a.findtext('Name'): a for a in ET.parse(folder / 'AnimData.xml').findall('.//Anim')}
    name, seen = requested, set()
    while anims[name].findtext('CopyOf'):
        assert name not in seen, (folder, name); seen.add(name)
        name = anims[name].findtext('CopyOf')
    anim = anims[name]
    w, h = int(anim.findtext('FrameWidth')), int(anim.findtext('FrameHeight'))
    durations = [int(d.text) for d in anim.findall('./Durations/Duration')]
    path = folder / f'{name}-Anim.png'
    with Image.open(path) as im:
        assert im.width == w * len(durations) and im.height % h == 0, path
        rows = im.height // h
        bounds = []
        for row in range(rows):
            boxes = [b for b in (im.crop((f * w, row * h, (f + 1) * w, (row + 1) * h)).getbbox() for f in range(len(durations))) if b]
            bounds.append([min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)])
    return {'src': '/' + path.relative_to(PUBLIC).as_posix(), 'w': w, 'h': h, 'rows': rows, 'durations': durations, 'bounds': bounds}


def main():
    sprites, pool = {}, []
    for key, dex, height in POOL:
        folder = SPRITES / str(dex)
        configs = {name: animation(folder, name) for name in ('Walk', 'Idle', 'Sleep')}
        base = configs['Walk']
        apparent = max(base['bounds'][r][3] - base['bounds'][r][1] for r in [2, 6])
        sprites[key] = {'flying': False, 'flightTempo': 1, 'scale': round(height / apparent, 4),
                        'feet': [b[3] - base['h'] / 2 for b in base['bounds']], 'animations': configs}
        pool.append(key)
    OUT.write_text(json.dumps({'source': 'public/friend-areas/sprites (PMD SpriteCollab; credits in each folder)',
                               'pool': pool, 'sprites': sprites}, indent=1) + '\n')
    print(f'{len(pool)} card residents')


if __name__ == '__main__':
    main()
