"""Nitro (Nintendo DS) 3D resource decoding for the DS map exporter: BMD0/MDL0 models and TEX0 textures.

Only what an overworld map needs: the models' render command lists (to pair materials with shapes and place nodes),
their materials (texture/palette binding, polygon attributes, texture matrix), and the shapes' GX display lists,
decoded into flat triangle batches in model space. Textures decode every TEX0 format, including 4x4-compressed.
Layouts follow the NITRO-System G3D binary format as libnns/the pret decomps use it (NNSG3dResMdl, NNSG3dResMat,
NNSG3dResShp, NNSG3dResTex), which the DS field maps' NSBMD/NSBTX files are.
"""
import math, struct
import numpy as np


def rgb555(c):
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2)


def read_dict(d, ofs):
    """A Nitro info dictionary: returns [(name, entry bytes)]. Entry size is read from the dictionary itself."""
    count = d[ofs + 1]
    p = ofs + 4
    header, _ = struct.unpack_from('<HH', d, p)
    p += header + count * 4
    size, _ = struct.unpack_from('<HH', d, p)
    p += 4
    entries = [bytes(d[p + i * size:p + (i + 1) * size]) for i in range(count)]
    p += count * size
    names = [bytes(d[p + i * 16:p + i * 16 + 16]).rstrip(b'\0').decode('latin1') for i in range(count)]
    return list(zip(names, entries))


# --------------------------------------------------------------------------------------------------------- TEX0
class Tex0:
    """A TEX0 block: texture parameters and palette offsets by name, decoded to RGBA arrays on demand."""

    def __init__(self, d):
        assert d[:4] == b'TEX0', d[:4]
        self.d = d
        self.tex_data = struct.unpack_from('<I', d, 0x14)[0]
        self.c4_data, self.c4_idx = struct.unpack_from('<II', d, 0x24)
        self.pal_data = struct.unpack_from('<I', d, 0x38)[0]
        self.textures = {}
        for name, e in read_dict(d, struct.unpack_from('<H', d, 0x0E)[0]):
            self.textures[name] = struct.unpack_from('<I', e, 0)[0]
        self.palettes = {}
        for name, e in read_dict(d, struct.unpack_from('<I', d, 0x34)[0]):
            self.palettes[name] = struct.unpack_from('<H', e, 0)[0] << 3
        self.cache = {}

    def colours(self, pal_ofs, n):
        pb, base = self.d, self.pal_data + pal_ofs
        out = np.zeros((n, 3), np.uint8)
        for i in range(n):
            if base + i * 2 + 2 <= len(pb):
                out[i] = rgb555(struct.unpack_from('<H', pb, base + i * 2)[0])
        return out

    def decode(self, tex_name, pal_name):
        key = (tex_name, pal_name)
        if key in self.cache:
            return self.cache[key]
        p = self.textures[tex_name]
        ofs, w, h = (p & 0xFFFF) << 3, 8 << ((p >> 20) & 7), 8 << ((p >> 23) & 7)
        fmt, c0_clear = (p >> 26) & 7, (p >> 29) & 1
        d = self.d
        pal_ofs = self.palettes.get(pal_name, 0) if pal_name else 0
        img = np.zeros((h, w, 4), np.uint8)
        n = w * h
        if fmt == 7:  # direct colour
            v = np.frombuffer(d, np.uint16, n, self.tex_data + ofs).astype(np.int32)
            r, g, b = v & 31, (v >> 5) & 31, (v >> 10) & 31
            img[..., 0] = ((r << 3) | (r >> 2)).reshape(h, w)
            img[..., 1] = ((g << 3) | (g >> 2)).reshape(h, w)
            img[..., 2] = ((b << 3) | (b >> 2)).reshape(h, w)
            img[..., 3] = np.where(v >> 15, 255, 0).reshape(h, w)
        elif fmt == 5:  # 4x4 compressed
            src = self.c4_data + ofs
            isrc = self.c4_idx + ofs // 2
            for by in range(h // 4):
                for bx in range(w // 4):
                    blk = by * (w // 4) + bx
                    texels = struct.unpack_from('<I', d, src + blk * 4)[0]
                    idx = struct.unpack_from('<H', d, isrc + blk * 2)[0]
                    mode, pofs = idx >> 14, (idx & 0x3FFF) << 2
                    c = self.colours(pal_ofs + pofs, 4).astype(np.int32)
                    cols = np.zeros((4, 4), np.int32)
                    cols[:, 3] = 255
                    cols[0, :3], cols[1, :3] = c[0], c[1]
                    if mode == 0:
                        cols[2, :3] = c[2]
                        cols[3] = 0
                    elif mode == 1:
                        cols[2, :3] = (c[0] + c[1]) // 2
                        cols[3] = 0
                    elif mode == 2:
                        cols[2, :3], cols[3, :3] = c[2], c[3]
                    else:
                        cols[2, :3] = (c[0] * 5 + c[1] * 3) // 8
                        cols[3, :3] = (c[0] * 3 + c[1] * 5) // 8
                    for ty in range(4):
                        for tx in range(4):
                            img[by * 4 + ty, bx * 4 + tx] = cols[(texels >> ((ty * 4 + tx) * 2)) & 3]
        else:
            ncol = {1: 32, 2: 4, 3: 16, 4: 256, 6: 8}.get(fmt, 0)
            if fmt == 0 or ncol == 0:
                img[:] = (255, 0, 255, 255)
            else:
                bits = {1: 8, 2: 2, 3: 4, 4: 8, 6: 8}[fmt]
                raw = np.frombuffer(d, np.uint8, n * bits // 8, self.tex_data + ofs)
                if bits == 2:
                    v = np.stack([(raw >> s) & 3 for s in (0, 2, 4, 6)], 1).reshape(-1)
                elif bits == 4:
                    v = np.stack([raw & 15, raw >> 4], 1).reshape(-1)
                else:
                    v = raw.astype(np.int32)
                a = np.full(n, 255, np.int32)
                if fmt == 1:  # A3I5
                    a3 = v >> 5
                    v = v & 31
                    a = (a3 * 4 + a3 // 2) * 255 // 31
                elif fmt == 6:  # A5I3
                    a = (v >> 3) * 255 // 31
                    v = v & 7
                elif c0_clear:
                    a = np.where(v == 0, 0, 255)
                pal = self.colours(pal_ofs, ncol)
                img[..., :3] = pal[v].reshape(h, w, 3)
                img[..., 3] = a.reshape(h, w)
        res = (img, fmt)
        self.cache[key] = res
        return res


def find_block(data, magic):
    n = struct.unpack_from('<H', data, 0x0E)[0]
    for i in range(n):
        o = struct.unpack_from('<I', data, 0x10 + i * 4)[0]
        if data[o:o + 4] == magic:
            return o
    return None


def tex0_of(data):
    if len(data) < 0x14:
        return None  # an empty set (areas without props have a 4-byte placeholder)
    o = find_block(data, b'TEX0')
    return Tex0(memoryview(data)[o:].tobytes()) if o is not None else None


# --------------------------------------------------------------------------------------------------------- MDL0
def fx16(v):
    return v / 4096.0


def node_matrix(d, p):
    """NNSG3dResNodeData at p: returns a 4x4 local matrix."""
    flag = struct.unpack_from('<H', d, p)[0]
    m00 = struct.unpack_from('<h', d, p + 2)[0]
    q = p + 4
    t = np.zeros(3)
    if not flag & 1:
        t = np.array(struct.unpack_from('<3i', d, q)) / 4096.0
        q += 12
    r = np.eye(3)
    if not flag & 2:
        if flag & 8:  # pivot-compressed rotation
            a, b = (x / 4096.0 for x in struct.unpack_from('<2h', d, q))
            q += 4
            piv = (flag >> 4) & 15
            pv = -1.0 if flag & 0x100 else 1.0
            c = -b if flag & 0x200 else b
            dd = -a if flag & 0x400 else a
            r = np.zeros((3, 3))
            pr, pc = divmod(piv, 3)
            r[pr, pc] = pv
            rows = [i for i in range(3) if i != pr]
            cols = [i for i in range(3) if i != pc]
            r[rows[0], cols[0]], r[rows[0], cols[1]] = a, b
            r[rows[1], cols[0]], r[rows[1], cols[1]] = c, dd
        else:
            vals = struct.unpack_from('<8h', d, q)
            q += 16
            r = np.array([m00] + list(vals), float).reshape(3, 3) / 4096.0
    s = np.ones(3)
    if not flag & 4:
        s = np.array(struct.unpack_from('<3i', d, q)) / 4096.0
    m = np.eye(4)
    # NNS composes S, then R, then T; row-vector convention in hardware -> use column vectors here: M = T * R^T * S
    m[:3, :3] = r.T @ np.diag(s)
    m[:3, 3] = t
    return m


class Material:
    def __init__(self, d, p, name):
        self.name = name
        (_, _, self.diff_amb, self.spec_emi, self.poly_attr, _, self.tex_param, _, _, self.flag,
         self.orig_w, self.orig_h) = struct.unpack_from('<HHIIIIIIHHHH', d, p)
        q = p + 0x2C
        self.scale = (1.0, 1.0)
        self.trans = (0.0, 0.0)
        if self.flag & 1:
            if not self.flag & 2:
                self.scale = tuple(x / 4096.0 for x in struct.unpack_from('<2i', d, q))
                q += 8
            if not self.flag & 4:
                q += 4
            if not self.flag & 8:
                self.trans = tuple(x / 4096.0 for x in struct.unpack_from('<2i', d, q))
        self.tex = None
        self.pal = None

    @property
    def alpha(self):
        return (self.poly_attr >> 16) & 31

    @property
    def diffuse(self):
        return rgb555(self.diff_amb & 0x7FFF)

    @property
    def ambient(self):
        return rgb555((self.diff_amb >> 16) & 0x7FFF)

    @property
    def lights(self):
        return self.poly_attr & 15


class Batch:
    """Triangles drawn with one material: positions (N,3,3), texcoords (N,3,2) in texels, colours (N,3,3) 0..1,
    normals (N,3,3) or None."""

    def __init__(self, material, pos, uv, col, nrm):
        self.material, self.pos, self.uv, self.col, self.nrm = material, pos, uv, col, nrm


GX_PARAMS = {0x00: 0, 0x10: 1, 0x11: 0, 0x12: 1, 0x13: 1, 0x14: 1, 0x15: 0, 0x16: 16, 0x17: 12, 0x18: 16,
             0x19: 12, 0x1A: 9, 0x1B: 3, 0x1C: 3, 0x20: 1, 0x21: 1, 0x22: 1, 0x23: 2, 0x24: 1, 0x25: 1, 0x26: 1,
             0x27: 1, 0x28: 1, 0x29: 1, 0x2A: 1, 0x2B: 1, 0x30: 1, 0x31: 1, 0x32: 1, 0x33: 1, 0x34: 32,
             0x40: 1, 0x41: 0, 0x50: 1, 0x60: 1, 0x70: 3, 0x71: 2, 0x72: 1}


def s10(v):
    return v - 1024 if v & 512 else v


def run_display_list(d, start, size, mtx, stack, pos_scale):
    """Decodes a GX display list into triangles (model space after mtx). Returns lists of (p,uv,col,nrm) per tri."""
    tris = []
    end = start + size
    p = start
    cur = np.zeros(3)
    uv = (0.0, 0.0)
    col = None
    nrm = None
    prim = None
    verts = []
    m = mtx

    def emit():
        nonlocal verts
        vs = verts
        if prim == 0:
            for i in range(0, len(vs) - 2, 3):
                tris.append(vs[i:i + 3])
        elif prim == 1:
            for i in range(0, len(vs) - 3, 4):
                a, b, c, e = vs[i:i + 4]
                tris.append([a, b, c])
                tris.append([a, c, e])
        elif prim == 2:
            for i in range(len(vs) - 2):
                tris.append([vs[i], vs[i + 1], vs[i + 2]] if i % 2 == 0 else [vs[i + 1], vs[i], vs[i + 2]])
        elif prim == 3:
            for i in range(0, len(vs) - 3, 2):
                a, b, c, e = vs[i:i + 4]
                tris.append([a, b, e])
                tris.append([a, e, c])
        verts = []

    def vtx():
        w = m @ np.array([cur[0] * pos_scale, cur[1] * pos_scale, cur[2] * pos_scale, 1.0])
        n = None
        if nrm is not None:
            n = m[:3, :3] @ np.array(nrm)
            ln = np.linalg.norm(n)
            n = n / ln if ln else n
        verts.append((w[:3], uv, col, n))

    while p + 4 <= end:
        cmds = d[p:p + 4]
        p += 4
        for c in cmds:
            n = GX_PARAMS.get(c)
            if n is None:
                return tris
            args = struct.unpack_from(f'<{n}I', d, p) if n else ()
            p += n * 4
            if c == 0x40:
                if verts:
                    emit()
                prim = args[0] & 3
                verts = []
            elif c == 0x41:
                emit()
            elif c == 0x20:
                v = args[0]
                col = ((v & 31) / 31.0, ((v >> 5) & 31) / 31.0, ((v >> 10) & 31) / 31.0)
            elif c == 0x21:
                v = args[0]
                nrm = (s10(v & 1023) / 512.0, s10((v >> 10) & 1023) / 512.0, s10((v >> 20) & 1023) / 512.0)
            elif c == 0x22:
                v = args[0]
                s, t = struct.unpack('<hh', struct.pack('<I', v))
                uv = (s / 16.0, t / 16.0)
            elif c == 0x23:
                x, y = struct.unpack('<hh', struct.pack('<I', args[0]))
                z = struct.unpack('<h', struct.pack('<I', args[1])[:2])[0]
                cur = np.array([fx16(x), fx16(y), fx16(z)])
                vtx()
            elif c == 0x24:
                v = args[0]
                cur = np.array([s10(v & 1023) / 64.0, s10((v >> 10) & 1023) / 64.0, s10((v >> 20) & 1023) / 64.0])
                vtx()
            elif c in (0x25, 0x26, 0x27):
                a, b = struct.unpack('<hh', struct.pack('<I', args[0]))
                cur = cur.copy()
                if c == 0x25:
                    cur[0], cur[1] = fx16(a), fx16(b)
                elif c == 0x26:
                    cur[0], cur[2] = fx16(a), fx16(b)
                else:
                    cur[1], cur[2] = fx16(a), fx16(b)
                vtx()
            elif c == 0x28:
                v = args[0]
                cur = cur + np.array([s10(v & 1023), s10((v >> 10) & 1023), s10((v >> 20) & 1023)]) / 4096.0
                vtx()
            elif c == 0x14:
                m = stack.get(args[0] & 31, mtx)
    return tris


class Model:
    def __init__(self, d, mo):
        """d: bytes of the MDL0 block; mo: offset of this model within it."""
        self.d = d
        size, sbc, mat, shp, evp = struct.unpack_from('<5I', d, mo)
        self.num_node, self.num_mat, self.num_shp = d[mo + 0x17], d[mo + 0x18], d[mo + 0x19]
        self.pos_scale = struct.unpack_from('<i', d, mo + 0x1C)[0] / 4096.0
        self.box = [x / 4096.0 for x in struct.unpack_from('<6h', d, mo + 0x2C)]
        self.box_scale = struct.unpack_from('<i', d, mo + 0x38)[0] / 4096.0
        ni = mo + 0x40
        self.nodes = [node_matrix(d, ni + struct.unpack_from('<I', e, 0)[0]) for _, e in read_dict(d, ni)]
        ms = mo + mat
        tex_dict, pal_dict = struct.unpack_from('<HH', d, ms)
        self.materials = [Material(d, ms + struct.unpack_from('<I', e, 0)[0], n) for n, e in read_dict(d, ms + 4)]
        for name, e in read_dict(d, ms + tex_dict):
            o, cnt = struct.unpack_from('<HB', e, 0)
            for i in range(cnt):
                self.materials[d[ms + o + i]].tex = name
        for name, e in read_dict(d, ms + pal_dict):
            o, cnt = struct.unpack_from('<HB', e, 0)
            for i in range(cnt):
                self.materials[d[ms + o + i]].pal = name
        ss = mo + shp
        self.shapes = []
        for n, e in read_dict(d, ss):
            so = ss + struct.unpack_from('<I', e, 0)[0]
            _, _, flag, dl, dls = struct.unpack_from('<HHIII', d, so)
            self.shapes.append((so + dl, dls))
        self.sbc = mo + sbc
        self.sbc_end = mo + mat

    def batches(self):
        """Runs the render command list; returns [Batch]."""
        d = self.d
        p = self.sbc
        stack = {}
        node_world = {}
        cur = np.eye(4)
        mat = None
        out = []
        pos_scale = 1.0
        while p < self.sbc_end:
            op = d[p]
            c = op & 0x1F
            if c == 0x00:
                p += 1
            elif c == 0x01:
                break
            elif c == 0x02:
                p += 3
            elif c == 0x03:
                cur = stack.get(d[p + 1], cur)
                p += 2
            elif c == 0x04:
                mat = self.materials[d[p + 1]] if d[p + 1] < len(self.materials) else None
                p += 2
            elif c == 0x05:
                si = d[p + 1]
                p += 2
                if mat is None or si >= len(self.shapes):
                    continue
                if mat.alpha == 0:
                    continue
                dl, dls = self.shapes[si]
                tris = run_display_list(d, dl, dls, cur, stack, self.pos_scale)
                if tris:
                    pos = np.array([[v[0] for v in t] for t in tris])
                    uv = np.array([[v[1] for v in t] for t in tris])
                    has_col = all(v[2] is not None for t in tris for v in t)
                    col = np.array([[v[2] for v in t] for t in tris]) if has_col else None
                    has_n = all(v[3] is not None for t in tris for v in t)
                    nrm = np.array([[v[3] for v in t] for t in tris]) if has_n else None
                    out.append(Batch(mat, pos, uv, col, nrm))
            elif c == 0x06:
                node, parent, flags = d[p + 1], d[p + 2], d[p + 3]
                q = p + 4
                src = dst = None
                if op & 0x20:
                    dst = d[q]
                    q += 1
                if op & 0x40:
                    src = d[q]
                    q += 1
                base = stack.get(src, np.eye(4)) if src is not None else node_world.get(parent, np.eye(4))
                if node == parent:
                    base = np.eye(4) if src is None else base
                w = base @ self.nodes[node] if node < len(self.nodes) else base
                node_world[node] = w
                cur = w
                if dst is not None:
                    stack[dst] = w
                p = q
            elif c in (0x07, 0x08):
                q = p + 2
                if op & 0x20:
                    q += 1
                if op & 0x40:
                    q += 1
                p = q
            elif c == 0x09:
                cnt = d[p + 2]
                p += 3 + cnt * 3
            elif c == 0x0A:
                p += 9
            elif c == 0x0B:
                p += 1
            elif c in (0x0C, 0x0D):
                p += 3
            else:
                break
        return out


def models_of(data):
    """Returns (list of Model, Tex0 or None) for a BMD0 file."""
    assert data[:4] == b'BMD0', data[:4]
    o = find_block(data, b'MDL0')
    d = data[o:]
    models = [Model(d, struct.unpack_from('<I', e, 0)[0]) for _, e in read_dict(d, 8)]
    return models, tex0_of(data)
