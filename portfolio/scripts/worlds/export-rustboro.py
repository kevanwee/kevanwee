"""Rustboro City for the 3DS's Ruby cartridge (components/console/RustboroGame.tsx).

Decodes pokeemerald's Rustboro City at a pinned revision with the portfolio's legacy renderer
(genpokemon/gen_pokemon_roam_mauville.py): the ground layer, the layer drawn above the player (roofs,
treetops), metatile collision, and the map's own door warps and signs. Rosa's walking sheet is BW2 field actor
247 from fuddlesworth/pokebw2 at a pinned revision. Outputs are committed (public/rustboro, src/data/rustboro.json),
so nothing is fetched at runtime. Run explicitly: python scripts/worlds/export-rustboro.py
"""
import hashlib, importlib.util, json, urllib.request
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
# Which building is which portfolio section, by the door warp's destination map.
SECTIONS = {
    'MAP_RUSTBORO_CITY_DEVON_CORP_1F': ('Devon Corporation', 'projects'),
    'MAP_RUSTBORO_CITY_POKEMON_SCHOOL': ("Trainers' School", 'research'),
    'MAP_RUSTBORO_CITY_GYM': ('Rustboro Gym', 'experience'),
    'MAP_RUSTBORO_CITY_POKEMON_CENTER_1F': ('Pokémon Center', 'contact'),
    'MAP_RUSTBORO_CITY_MART': ('Poké Mart', 'media'),
    'MAP_RUSTBORO_CITY_CUTTERS_HOUSE': ("Cutter's House", 'about'),
}
START = (17, 40)  # outside the Pokémon Center

spec = importlib.util.spec_from_file_location('legacy', ROOT / 'genpokemon/gen_pokemon_roam_mauville.py')
legacy = importlib.util.module_from_spec(spec); spec.loader.exec_module(legacy)
sources = []


def get(base, path):
    local = CACHE / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(urllib.request.urlopen(base + path, timeout=60).read())
    raw = local.read_bytes()
    sources.append(dict(url=base + path, sha256=hashlib.sha256(raw).hexdigest()))
    return local


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    layouts = json.loads(get(EMERALD, 'data/layouts/layouts.json').read_text())['layouts']
    layout = next(l for l in layouts if l and l.get('id') == 'LAYOUT_RUSTBORO_CITY')
    w, h = layout['width'], layout['height']
    blocks = legacy.load_map_data(get(EMERALD, layout['blockdata_filepath']), w, h)
    sec = layout['secondary_tileset'].replace('gTileset_', '').lower()
    mp = legacy.load_metatiles(get(EMERALD, 'data/tilesets/primary/general/metatiles.bin'))
    ms = legacy.load_metatiles(get(EMERALD, f'data/tilesets/secondary/{sec}/metatiles.bin'))
    ap = legacy.load_attributes(get(EMERALD, 'data/tilesets/primary/general/metatile_attributes.bin'))
    sa = legacy.load_attributes(get(EMERALD, f'data/tilesets/secondary/{sec}/metatile_attributes.bin'))
    def tiles(folder):
        tw, _, _, _, idx = legacy.png_indexed(get(EMERALD, f'data/tilesets/{folder}/tiles.png').read_bytes())
        return legacy.extract_tiles(idx, tw)
    pals = [legacy.parse_jasc_pal(get(EMERALD, f"data/tilesets/{'primary/general' if i < 6 else 'secondary/' + sec}/palettes/{i:02d}.pal")) for i in range(13)]
    tp, ts = tiles('primary/general'), tiles(f'secondary/{sec}')
    for name, top in (('ground', False), ('above', True)):
        _, _, rows = legacy.render_map(blocks, w, h, mp, ms, ap, sa, tp, ts, pals, only_top_split=top)
        Image.frombytes('RGBA', (w * 16, h * 16), b''.join(bytes(r) for r in rows)).save(OUT / f'{name}.png', optimize=True)
    blocked = legacy.build_collision_grid(blocks, w, h)

    events = json.loads(get(EMERALD, 'data/maps/RustboroCity/map.json').read_text())
    doors = []
    for warp in events['warp_events']:
        name, section = SECTIONS.get(warp['dest_map'], (None, None))
        doors.append(dict(x=warp['x'], y=warp['y'], name=name, section=section))
    signs = [dict(x=s['x'], y=s['y'], script=s['script']) for s in events.get('bg_events', []) if s.get('type', 'sign') == 'sign']

    rosa = Image.open(get(BW2, 'res/field/actors/247/sprite.png')).convert('RGBA')
    rosa.save(OUT / 'rosa.png', optimize=True)
    DATA.write_text(json.dumps(dict(
        width=w, height=h, tile=16, start=list(START),
        blocked=[''.join('1' if b else '0' for b in row) for row in blocked],
        doors=doors, signs=signs,
        # Rosa: 32x32 frames; four per direction in the order up, down, left, right.
        rosa=dict(src='/rustboro/rosa.png', frame=32, order=['up', 'down', 'left', 'right'], steps=4),
        sources=sources), indent=1) + '\n')
    print('Rustboro', w, h, len(doors), 'doors', len(signs), 'signs')


if __name__ == '__main__':
    main()
