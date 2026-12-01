"""Shiny colours for the 3DS's Sapphire cartridge.

Every Pokémon sprite the cartridge draws is a 16-colour indexed PNG saved with its species' normal palette, so its
shiny form is the same pixels with the shiny palette. Instead of a second set of ~2,000 PNGs, this writes one map per
sprite set from each normal colour to its shiny colour (index by index; colour 0 is transparent), and the game
recolours a sprite when a shiny turns up:

- ow:   overworld follower sprites (public/rustboro/mons/), pokeemerald-expansion overworld_normal.pal -> overworld_shiny.pal
- gen3: Pokédex / battle fronts (public/rustboro/dex/gen3/), expansion normal.pal -> shiny.pal
- frlg: FireRed fronts, pokefirered normal.pal -> shiny.pal
- dp:   Diamond fronts, pokediamond pokegra narc 6n+4 (normal) -> 6n+5 (shiny)
- bw2:  Black 2 fronts, pokebw2 res/pokemon/<species>/normal.pal -> shiny.pal
Red/Blue had no shiny Pokémon, so its sprites have none.

Output: public/rustboro/shiny.json, fetched by the game on start ({set: {species: "rrggbb>rrggbb,..."}}); only the
colours that change are listed. Where a normal palette repeats a colour that turns into two different shiny colours,
a colour map can't tell them apart, so that species gets a real shiny PNG instead (the local indexed sprite with the
shiny palette put in; public/rustboro/shiny/<set>/<species>.png) and its entry is "@<path>".
Uses export-dex-card.py's cached, pinned fetches.

Run explicitly: python scripts/worlds/export-shiny.py
"""
import importlib.util, json, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('dexcard', HERE / 'export-dex-card.py')
dc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dc)

OUT = dc.PORTFOLIO / 'public/rustboro/shiny.json'
SHINY_DIR = dc.PORTFOLIO / 'public/rustboro/shiny'
SPRITES = json.loads(dc.DATA.read_text(encoding='utf-8'))['dex']


def pairs(normal, shiny):
    """'rrggbb>rrggbb,...' for the colours (after transparent index 0) that change; the first index wins a clash."""
    out, seen, clashes = [], set(), 0
    for n, s in zip(normal[1:16], shiny[1:16]):
        key = '%02x%02x%02x' % n
        if key in seen:
            clashes += n != s
            continue
        seen.add(key)
        if n != s:
            out.append(f'{key}>' + '%02x%02x%02x' % s)
    return ','.join(out), clashes


def build(key, names, paths, local):
    """{species: pairs or "@png"} for each species whose (normal, shiny) palette paths exist."""
    def one(name):
        try:
            base, normal, shiny = paths(name)
            n, sh = dc.jasc(base, normal), dc.jasc(base, shiny)
        except Exception as e:  # no shiny palette for this one
            return name, (None, repr(e)[:80])
        p, clashes = pairs(n, sh)
        if not clashes:
            return name, (p, 0)
        img = Image.open(local(name))
        have = img.getpalette()[:len(n[:16]) * 3]
        if have != [v for c in n[:16] for v in c][:len(have)]:
            raise SystemExit(f'{key}/{name}: saved sprite palette is not the normal palette')
        dest = SHINY_DIR / key / f'{name}.png'
        dest.parent.mkdir(parents=True, exist_ok=True)
        flat = [v for c in sh[:16] for v in c]
        img.putpalette(flat + [0] * (768 - len(flat)))
        img.save(dest, optimize=True, transparency=0, bits=4)
        return name, (f'@/rustboro/shiny/{key}/{name}.png', clashes)
    result, clashes, missing = {}, 0, []
    with ThreadPoolExecutor(16) as pool:
        for name, (p, c) in pool.map(one, sorted(names)):
            if p is None:
                missing.append(name)
            else:
                result[name] = p; clashes += c
    return result, clashes, missing


def main():
    mons = sorted(p.stem for p in (dc.PORTFOLIO / 'public/rustboro/mons').glob('*.png') if not p.stem.endswith('-shiny'))  # the house's own shiny sheets
    gen3 = sorted(p.stem for p in (dc.DEX / 'gen3').glob('*.png'))
    natdex = {k: v['num'] for k, v in SPRITES['species'].items()}
    E, F, D, B = dc.EXPANSION, dc.FIRERED, dc.DIAMOND, dc.BW2
    sets = {
        'ow': (mons, lambda n: (E, f'graphics/pokemon/{n}/overworld_normal.pal', f'graphics/pokemon/{n}/overworld_shiny.pal')),
        'gen3': (gen3, lambda n: (E, f'graphics/pokemon/{n}/normal.pal', f'graphics/pokemon/{n}/shiny.pal')),
        'frlg': (list(SPRITES['sprites']['frlg']), lambda n: (F, f'graphics/pokemon/{n}/normal.pal', f'graphics/pokemon/{n}/shiny.pal')),
        'dp': (list(SPRITES['sprites']['dp']), lambda n: (D, f'files/poketool/pokegra/pokegra/narc_{6 * natdex[n] + 4:04d}.pal',
                                                          f'files/poketool/pokegra/pokegra/narc_{6 * natdex[n] + 5:04d}.pal')),
        'bw2': (list(SPRITES['sprites']['bw2']), lambda n: (B, f'res/pokemon/{n}/normal.pal', f'res/pokemon/{n}/shiny.pal')),
    }
    local = lambda key: (lambda n: dc.PORTFOLIO / 'public/rustboro/mons' / f'{n}.png') if key == 'ow' else (lambda n: dc.DEX / key / f'{n}.png')
    shutil.rmtree(SHINY_DIR, ignore_errors=True)
    out = {}
    for key, (names, paths) in sets.items():
        out[key], clashes, missing = build(key, names, paths, local(key))
        files = sum(v.startswith('@') for v in out[key].values())
        print(f'{key}: {len(out[key])}/{len(names)} species ({files} as shiny PNGs for {clashes} clashing colours), missing {missing}')
    OUT.write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'{OUT.name}: {OUT.stat().st_size / 1024:.0f} KiB')


if __name__ == '__main__':
    main()
