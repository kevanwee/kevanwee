"""Sinnoh legendaries' Diamond/Pearl field (overworld) sprites, for the 3DS console's mini-games.

Decodes the field-object textures from pret/pokediamond at a pinned revision. Which mmodel.narc member belongs to
which legendary comes from the decomp's own tables: include/constants/sprites.h names the map-object sprite ids
(the legendaries are SPRITE_SPPOKE1..11 and SPRITE_SSPOKE12, "special Pokémon"), and overlay 5's table at
ov05_021FA0AC (arm9/overlays/05/asm/ov05_021F0514.s) maps each sprite id to its file in data/mmodel/mmodel.narc.
The texture names inside are only sppoke1..12, so the species for each was identified by decoding them (see SPPOKE).

Each member is an NSBTX (Nitro BTX0/TEX0) whose textures are the frames, named <name>.1, <name>.2, ... All of
these are 16-colour palettised (colour 0 transparent); the decoder also handles the other palettised formats.
Writes public/rustboro/dp/<species>.png (one horizontal strip, frames left to right) and src/data/dp-legends.json.
Outputs are committed, so nothing is fetched at runtime. Run explicitly: python scripts/worlds/export-dp-legends.py
"""
import hashlib, json, re, struct, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
OUT = PORTFOLIO / 'public/rustboro/dp'
DATA = PORTFOLIO / 'src/data/dp-legends.json'
CACHE = Path(__file__).resolve().parent / '.cache/pokediamond'
REV = 'b623abef1b4dfe204ca50aab42447ac00c134290'
BASE = f'https://raw.githubusercontent.com/pret/pokediamond/{REV}/'
# Sprite constant -> species (identified by decoding each texture; the decomp only calls them sppokeN).
SPPOKE = {
    'SPRITE_SPPOKE1': 'uxie',
    'SPRITE_SPPOKE2': 'mesprit',
    'SPRITE_SPPOKE3': 'azelf',
    'SPRITE_SPPOKE4': 'dialga',
    'SPRITE_SPPOKE5': 'palkia',
    'SPRITE_SPPOKE6': 'arceus',
    'SPRITE_SPPOKE7': 'darkrai',
    'SPRITE_SPPOKE8': 'shaymin',
    'SPRITE_SPPOKE9': 'cresselia',
    'SPRITE_SPPOKE10': 'giratina',
    'SPRITE_SPPOKE11': 'heatran',
    'SPRITE_SSPOKE12': 'regigigas',
}
# Frame order by texture count. DP's walking field objects have 16 textures: four per direction (up, down, left,
# right), each stand / walk / stand / walk. The legendaries that never walk have a two-frame front-facing idle loop.
ORDER = {
    1: 'down (single static frame)',
    2: 'down idle 1, down idle 2 (two-frame idle loop, front-facing only)',
    16: 'up stand, up walk 1, up stand, up walk 2, down stand, down walk 1, down stand, down walk 2, '
        'left stand, left walk 1, left stand, left walk 2, right stand, right walk 1, right stand, right walk 2',
}
sources = {}


def fetch(path):
    url = BASE + path
    dest = CACHE / path
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={'User-Agent': 'portfolio-export'})
        with urllib.request.urlopen(req, timeout=60) as r:
            dest.write_bytes(r.read())
    data = dest.read_bytes()
    sources[url] = hashlib.sha256(data).hexdigest()
    return data


def sprite_constants():
    text = fetch('include/constants/sprites.h').decode()
    return {m[1]: int(m[2]) for m in re.finditer(r'#define\s+(SPRITE_\w+)\s+(\d+)', text)}


def mmodel_table():
    """ov05_021FA0AC: {u32 sprite id, u32 mmodel.narc member}, terminated by sprite id 0xFFFF."""
    lines = fetch('arm9/overlays/05/asm/ov05_021F0514.s').decode().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith('ov05_021FA0AC:'))
    raw = bytearray()
    for line in lines[start + 1:]:
        line = line.strip()
        if not line.startswith('.byte'):
            break
        raw += bytes(int(x, 16) for x in line[5:].split(','))
    table = {}
    for ofs in range(0, len(raw), 8):
        sprite, member = struct.unpack_from('<II', raw, ofs)
        if sprite == 0xFFFF:
            break
        table[sprite] = member
    return table


def rgb555(c):
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2)


def read_dict(d, ofs, entry_size):
    """Nitro info dictionary: header, per-entry (u16, u16) pairs, entry data, then 16-byte names."""
    count = d[ofs + 1]
    p = ofs + 4
    header, _ = struct.unpack_from('<HH', d, p)
    p += header + count * 4
    size, _ = struct.unpack_from('<HH', d, p)
    assert size == entry_size, (size, entry_size)
    p += 4
    entries = [d[p + i * size:p + (i + 1) * size] for i in range(count)]
    p += count * size
    names = [d[p + i * 16:p + i * 16 + 16].rstrip(b'\0').decode('latin1') for i in range(count)]
    return list(zip(names, entries))


def decode_btx(data):
    """Returns {texture name: RGBA image} for a BTX0 file."""
    assert data[:4] == b'BTX0', data[:4]
    d = data[struct.unpack_from('<I', data, 0x10)[0]:]
    assert d[:4] == b'TEX0', d[:4]
    tex_info, tex_data = struct.unpack_from('<H', d, 0x0E)[0], struct.unpack_from('<I', d, 0x14)[0]
    pal_info, pal_data = struct.unpack_from('<II', d, 0x34)
    pals = {name: struct.unpack_from('<H', e, 0)[0] << 3 for name, e in read_dict(d, pal_info, 4)}
    images = {}
    for name, e in read_dict(d, tex_info, 8):
        p = struct.unpack_from('<I', e, 0)[0]
        ofs, w, h = (p & 0xFFFF) << 3, 8 << ((p >> 20) & 7), 8 << ((p >> 23) & 7)
        fmt, c0_clear = (p >> 26) & 7, (p >> 29) & 1
        base = name.split('.')[0]
        pal_ofs = pals.get(base + '_pl', pals.get(base, next(iter(pals.values()))))
        ncol = {1: 32, 2: 4, 3: 16, 4: 256, 6: 8}[fmt]  # 5 (4x4 compressed) and 7 (direct) don't occur here
        pb = d[pal_data + pal_ofs:]
        cols = [rgb555(struct.unpack_from('<H', pb, i * 2)[0]) if i * 2 + 2 <= len(pb) else (0, 0, 0)
                for i in range(ncol)]
        src = d[tex_data + ofs:]
        img = Image.new('RGBA', (w, h))
        px = img.load()
        for y in range(h):
            for x in range(w):
                i = y * w + x
                a = 255
                if fmt == 3:
                    v = (src[i >> 1] >> ((i & 1) * 4)) & 15
                elif fmt == 2:
                    v = (src[i >> 2] >> ((i & 3) * 2)) & 3
                elif fmt == 4:
                    v = src[i]
                elif fmt == 1:  # A3I5
                    v, a3 = src[i] & 31, src[i] >> 5
                    a = (a3 * 4 + a3 // 2) * 255 // 31
                else:  # A5I3
                    v, a = src[i] & 7, (src[i] >> 3) * 255 // 31
                if v == 0 and c0_clear and fmt in (2, 3, 4):
                    a = 0
                px[x, y] = cols[v] + (a,)
        images[name] = img
    return images


def frame_key(name):
    return int(name.rsplit('.', 1)[1]) if '.' in name else 0


def main():
    consts = sprite_constants()
    table = mmodel_table()
    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    for const, species in SPPOKE.items():
        member = table[consts[const]]
        images = decode_btx(fetch(f'files/data/mmodel/mmodel/narc_{member:04d}.bin'))
        frames = [images[n] for n in sorted(images, key=frame_key)]
        w, h = frames[0].size
        assert all(f.size == (w, h) for f in frames)
        strip = Image.new('RGBA', (w * len(frames), h))
        for i, f in enumerate(frames):
            strip.paste(f, (i * w, 0))
        strip.save(OUT / f'{species}.png', optimize=True)
        out[species] = {'src': f'/rustboro/dp/{species}.png', 'frame': [w, h], 'frames': len(frames),
                        'order': ORDER[len(frames)], 'mmodel': member}
        print(f'{species:10s} {const:16s} mmodel {member:3d}  {len(frames):2d} x {w}x{h}')
    out['sources'] = [{'url': u, 'sha256': s} for u, s in sources.items()]
    DATA.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
