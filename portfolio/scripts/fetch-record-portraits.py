"""Adventure Record portraits. Run explicitly; builds never fetch third-party assets.

Portraits come from PMD SpriteCollab at a pinned revision, every shiny from its own official
shiny portrait. A roster entry can still be marked to recolour the normal portrait instead (each
colour moves by the shift between the official normal and shiny Pokemon HOME renders, PokeAPI/sprites
at a pinned revision), for a shiny SpriteCollab doesn't have yet; none needs it now. Every output is
recorded in sources.json.
"""
import hashlib, io, json, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public/pmd/record'
COLLAB_REV = 'e5d07e1b0f79ab9b850ae8bd10eba28350dd9289'
POKEAPI_REV = 'c0542f7c51215d9672439012838c99f520596cbd'
COLLAB = f'https://raw.githubusercontent.com/PMDCollab/SpriteCollab/{COLLAB_REV}/portrait/'
HOME = f'https://raw.githubusercontent.com/PokeAPI/sprites/{POKEAPI_REV}/sprites/pokemon/other/home/'

# (file id, label, dex, SpriteCollab path under portrait/<dex>/, recolour-from-HOME?)
ROSTER = [
    ('mega-diancie', 'Mega Diancie', 719, '0001', False),
    ('shiny-ceruledge', 'Shiny Ceruledge', 937, None, False),  # already on the site: /pmd/ceruledge-shiny.png
    ('shiny-armarouge', 'Shiny Armarouge', 936, '0000/0001', False),
    ('shiny-mega-greninja', 'Shiny Mega Greninja', 658, '0002/0001', False),
    ('shiny-mega-dragonite', 'Shiny Mega Dragonite', 149, '0001/0001', False),
    ('appletun', 'Appletun', 842, '', False),
    ('shiny-fuecoco', 'Shiny Fuecoco', 909, '0000/0001', False),
    ('shiny-yveltal', 'Shiny Yveltal', 717, '0000/0001', False),
    ('kyogre', 'Kyogre', 382, '', False),
    ('zapdos', 'Zapdos', 145, '', False),
    ('shiny-latios', 'Shiny Latios', 381, '0000/0001', False),
    ('shiny-mega-blastoise', 'Shiny Mega Blastoise', 9, '0001/0001', False),
    ('shiny-mega-sceptile', 'Shiny Mega Sceptile', 254, '0001/0001', False),
    ('shiny-hisuian-zorua', 'Shiny Hisuian Zorua', 570, '0001/0001', False),
    ('shiny-entei', 'Shiny Entei', 244, '0000/0001', False),
    ('shiny-teddiursa', 'Shiny Teddiursa', 216, '0000/0001', False),
    ('shiny-silvally', 'Shiny Silvally', 773, '0000/0001', False),
]


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def lab(c):
    """sRGB 0-255 -> CIE Lab, so colour shifts are applied perceptually."""
    def lin(v):
        v /= 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in c)
    x, y, z = (r * .4124 + g * .3576 + b * .1805) / .95047, r * .2126 + g * .7152 + b * .0722, (r * .0193 + g * .1192 + b * .9505) / 1.08883
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def rgb(l):
    L, a, b = l
    fy = (L + 16) / 116; fx = fy + a / 500; fz = fy - b / 200
    inv = lambda t: t ** 3 if t ** 3 > .008856 else (t - 16 / 116) / 7.787
    x, y, z = inv(fx) * .95047, inv(fy), inv(fz) * 1.08883
    r, g, bl = x * 3.2406 - y * 1.5372 - z * .4986, -x * .9689 + y * 1.8758 + z * .0415, x * .0557 - y * .2040 + z * 1.0570
    gam = lambda v: 12.92 * v if v <= .0031308 else 1.055 * max(v, 0) ** (1 / 2.4) - .055
    return tuple(max(0, min(255, round(gam(v) * 255))) for v in (r, g, bl))


def shift_table(dex):
    """Matched (normal Lab, shiny Lab) colour clusters from the official HOME render pair."""
    normal = Image.open(io.BytesIO(get(f'{HOME}{dex}.png'))).convert('RGBA')
    shiny = Image.open(io.BytesIO(get(f'{HOME}shiny/{dex}.png'))).convert('RGBA')
    assert normal.size == shiny.size, f'{dex}: HOME renders differ in size'
    buckets = {}
    for (r, g, b, a), (r2, g2, b2, a2) in zip(normal.get_flattened_data(), shiny.get_flattened_data()):
        if a < 220 or a2 < 220:
            continue
        key = (r // 24, g // 24, b // 24)  # coarse buckets of the normal colour
        s = buckets.setdefault(key, [0, 0, 0, 0, 0, 0, 0])
        s[0] += r; s[1] += g; s[2] += b; s[3] += r2; s[4] += g2; s[5] += b2; s[6] += 1
    table = []
    for s in buckets.values():
        if s[6] < 12:
            continue
        n = s[6]
        table.append((lab((s[0] / n, s[1] / n, s[2] / n)), lab((s[3] / n, s[4] / n, s[5] / n)), n))
    return table


def backdrop(img):
    """Portraits sit on a painted sky/ground backdrop. Flood from the border through light pixels;
    the Pokemon's dark outline stops the fill, so only the backdrop is marked."""
    w, h = img.size
    px = img.load()
    light = lambda x, y: px[x, y][3] and lab(px[x, y][:3])[0] > 62
    seen, stack = set(), [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h) or not light(x, y):
            continue
        seen.add((x, y))
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return seen


def recolour(img, table):
    """Move each distinct Pokemon colour by the shift of its nearest HOME colours (inverse-distance weighted).
    The backdrop and near-black outlines keep their original colours."""
    img = img.convert('RGBA')
    skip = backdrop(img)
    mapping = {}
    px = img.load()
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b, a = px[x, y]
            if not a or (x, y) in skip:
                continue
            if (r, g, b) not in mapping:
                p = lab((r, g, b))
                if p[0] < 18:
                    mapping[(r, g, b)] = (r, g, b)
                else:
                    near = sorted(table, key=lambda t: sum((p[i] - t[0][i]) ** 2 for i in range(3)))[:4]
                    w = [1 / (1 + sum((p[i] - t[0][i]) ** 2 for i in range(3))) for t in near]
                    d = [sum(wi * (t[1][i] - t[0][i]) for wi, t in zip(w, near)) / sum(w) for i in range(3)]
                    mapping[(r, g, b)] = rgb((p[0] + d[0], p[1] + d[1], p[2] + d[2]))
            px[x, y] = (*mapping[(r, g, b)], a)
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    receipts = []
    for fid, label, dex, path, derive in ROSTER:
        if path is None:
            receipts.append(dict(id=fid, label=label, src='/pmd/ceruledge-shiny.png', note='Existing site portrait'))
            continue
        url = f'{COLLAB}{dex:04d}/' + (f'{path}/' if path else '') + 'Normal.png'
        img = Image.open(io.BytesIO(get(url))).convert('RGBA')
        assert img.size == (40, 40), f'{label}: unexpected portrait size {img.size}'
        entry = dict(id=fid, label=label, src=f'/pmd/record/{fid}.png', portrait=url)
        if derive:
            img = recolour(img, shift_table(dex))
            entry.update(derived='Shiny recolour of the normal SpriteCollab portrait (no shiny portrait at the pinned revision)',
                         palette=[f'{HOME}{dex}.png', f'{HOME}shiny/{dex}.png'])
        buf = io.BytesIO(); img.save(buf, 'PNG', optimize=True)
        (OUT / f'{fid}.png').write_bytes(buf.getvalue())
        entry['sha256'] = hashlib.sha256(buf.getvalue()).hexdigest()
        receipts.append(entry)
        print(('derived ' if derive else 'fetched ') + label)
    (OUT / 'sources.json').write_text(json.dumps(dict(
        attribution='PMD SpriteCollab portraits (site Credits); Pokemon HOME renders via PokeAPI/sprites for shiny palettes; Pokemon / Nintendo',
        spritecollab=COLLAB_REV, pokeapi=POKEAPI_REV, portraits=receipts), indent=2) + '\n')


if __name__ == '__main__':
    main()
