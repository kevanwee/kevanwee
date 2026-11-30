"""Gen 3 tileset animation, read from a decomp's own src/tileset_anims.c (pokeemerald or pokefirered).

Each tileset's header names an init callback (src/data/tilesets/headers.h) that installs a TilesetAnim_* function.
That function queues animations on `timer % P == k` and each QueueAnimTiles_* copies one frame of an animation
array (its .4bpp frames are the PNGs beside them) to a tile offset in VRAM; a few (Rustboro's windy water,
Mauville's flowers) stagger the same frames across several destinations with a timer_mod. This module parses those
pieces and answers: at game frame t, which tiles are replaced by which frame. Used by export-rustboro.py.
"""
import math, re

TILE = 8


def _eval(expr, num_primary):
    expr = expr.replace('NUM_TILES_IN_PRIMARY', str(num_primary))
    if not re.fullmatch(r'[\d\s+\-*()x]+', expr):
        raise ValueError(expr)
    return int(eval(expr))  # arithmetic only (checked above)


def _body(src, header):
    i = src.find(header)
    if i < 0: return None
    j = src.index('{', i); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == '{'; depth -= src[k] == '}'
        if depth == 0: return src[j + 1:k]


def parse(get, base, num_primary):
    """{tileset symbol: [entry]} where entry = dict(dest, count, frames=[png path or None], P, k, D, mod)."""
    src = get(base, 'src/tileset_anims.c').read_text()
    headers = get(base, 'src/data/tilesets/headers.h').read_text()
    # Frames: INCBIN_U16("x.4bpp") (pokefirered) or INCGFX_U16("x.png", ".4bpp") (pokeemerald); the PNG sits beside it.
    frame_png = {m.group(1): m.group(2) + '.png' for m in re.finditer(r'(?:static )?const u16 (\w+)\[\] = INC(?:BIN|GFX)_U16\("([^"]+?)\.(?:4bpp|png)"', src)}
    arrays = {}
    for m in re.finditer(r'(?:static )?const u16 \*const (\w+)\[\] =\s*\{([^}]*)\}', src):
        arrays[m.group(1)] = [None if n.strip() == 'NULL' else frame_png.get(n.strip()) for n in m.group(2).split(',') if n.strip()]
    vdests = {}
    for m in re.finditer(r'u16 \*const (\w+_VDests)\[\] =\s*\{([^}]*)\}', src):
        vdests[m.group(1)] = [_eval(e, num_primary) for e in re.findall(r'TILE_OFFSET_4BPP\(([^)]*)\)', m.group(2))]
    queues = {}
    for m in re.finditer(r'static void (QueueAnimTiles_\w+)\(([^)]*)\)', src):
        body = _body(src, m.group(0) + '\n{') or _body(src, m.group(0) + '\r\n{')
        if not body: continue
        shifted = 'timer_mod' in body and '-= timer_mod' in body
        calls = []
        for c in re.finditer(r'AppendTilesetAnimToBuffer\((\w+)\[[^\]]*\],\s*(.+?),\s*\(?(\d+)\s*\*\s*TILE_SIZE_4BPP\)?\)', body):
            name, dest, count = c.group(1), c.group(2), int(c.group(3))
            if name not in arrays: continue
            vd = re.match(r'(\w+_VDests)\[timer_mod\]', dest.strip())
            if vd: calls.append(dict(frames=arrays[name], count=count, vdests=vdests.get(vd.group(1)), shifted=shifted))
            else:
                off = re.search(r'TILE_OFFSET_4BPP\((.*)\)\)?\s*$', dest)
                if off: calls.append(dict(frames=arrays[name], count=count, dest=_eval(off.group(1).rstrip(')'), num_primary), shifted=shifted))
        queues[m.group(1)] = calls
    callbacks = {}
    for m in re.finditer(r'void (InitTilesetAnim_\w+)\(void\)', src):
        body = _body(src, m.group(0)) or ''
        cb = re.search(r'Tileset(?:Anim)?Callback = (TilesetAnim_\w+)', body)
        if cb: callbacks[m.group(1)] = cb.group(1)
    result = {}
    for m in re.finditer(r'const struct Tileset (gTileset_\w+) =\s*\{(.*?)\};', headers, re.S):
        cb = re.search(r'\.callback = (\w+)', m.group(2))
        fn = callbacks.get(cb.group(1)) if cb else None
        body = _body(src, f'static void {fn}(u16 timer)') if fn else None
        entries = []
        for cond in re.finditer(r'if \(timer % (\d+) == (\d+)\)\s*(\{[^}]*\}|[^;]*;)', body or ''):
            P, k = int(cond.group(1)), int(cond.group(2))
            for q in re.finditer(r'(QueueAnimTiles_\w+)\(timer / (\d+)(?:,\s*(\d+))?\)', cond.group(3)):
                for call in queues.get(q.group(1), []):
                    mod = int(q.group(3)) if q.group(3) else 0
                    dest = call['vdests'][mod] if call.get('vdests') else call.get('dest')
                    if dest is None: continue
                    entries.append(dict(dest=dest, count=call['count'], frames=call['frames'], P=P, k=k, D=int(q.group(2)),
                                        mod=mod if call['shifted'] else 0))
        result[m.group(1)] = entries
    return result


def cycle(entries):
    """Game frames until every animation in `entries` repeats."""
    t = 1
    for e in entries: t = math.lcm(t, e['D'] * len(e['frames']), e['P'])
    return t


def overrides_at(entries, t, tiles_of):
    """{tile number: 8x8 tile} as VRAM holds it at game frame t (in the steady state). tiles_of(png) -> tiles."""
    out = {}
    for e in entries:
        n = len(e['frames'])
        for back in range(n):  # the latest firing that wrote a frame (NULL frames leave the tiles as they were)
            fire = t - ((t - e['k']) % e['P']) - back * e['P']
            frame = e['frames'][((fire // e['D']) - e['mod']) % n]
            if frame:
                for i, td in enumerate(tiles_of(frame)[:e['count']]): out[e['dest'] + i] = td
                break
    return out
