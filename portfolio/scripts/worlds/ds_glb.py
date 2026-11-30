"""Minimal glTF binary (GLB) reader for the DS map exporter: pokebw2 ships its map models as GLBs whose images are
PNGs beside them. Returns triangle batches in the same shape ds_raster.Canvas.draw takes."""
import io, json, struct
import numpy as np
from PIL import Image

COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
WRAP = {10497: (True, False), 33071: (False, False), 33648: (True, True)}  # repeat, clamp, mirrored repeat


def parse(data):
    assert data[:4] == b'glTF'
    jl = struct.unpack_from('<I', data, 12)[0]
    j = json.loads(data[20:20 + jl])
    p = 20 + jl
    bl = struct.unpack_from('<I', data, p)[0]
    return j, data[p + 8:p + 8 + bl]


def accessor(j, buf, i):
    a = j['accessors'][i]
    bv = j['bufferViews'][a['bufferView']]
    dt = np.dtype(COMP[a['componentType']])
    n = NCOMP[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride', 0)
    if stride and stride != dt.itemsize * n:
        rows = [np.frombuffer(buf, dt, n, off + k * stride) for k in range(a['count'])]
        arr = np.array(rows)
    else:
        arr = np.frombuffer(buf, dt, a['count'] * n, off).reshape(a['count'], n)
    if a.get('normalized'):
        arr = arr.astype(np.float32) / np.iinfo(dt).max
    return arr.astype(np.float32) if arr.dtype != np.float32 and a['componentType'] == 5126 else arr


def quat_matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def node_xform(n):
    m = np.eye(4)
    if 'matrix' in n:
        return np.array(n['matrix']).reshape(4, 4).T
    r = quat_matrix(n.get('rotation', [0, 0, 0, 1]))
    s = np.diag(n.get('scale', [1, 1, 1]))
    m[:3, :3] = r @ s
    m[:3, 3] = n.get('translation', [0, 0, 0])
    return m


class GlbBatch:
    def __init__(self, pos, uv, col, img, wrap, alpha_mode, double_sided, name):
        self.pos, self.uv, self.col, self.img, self.wrap = pos, uv, col, img, wrap
        self.alpha_mode, self.double_sided, self.name = alpha_mode, double_sided, name


def batches(data, load_image, mesh_nodes_only=True):
    """load_image(uri) -> PIL image. Returns ([GlbBatch], json) with mesh positions in the GLB's space (mesh nodes'
    transforms applied when present)."""
    j, buf = parse(data)
    images = {}
    out = []
    for ni, node in enumerate(j.get('nodes', [])):
        if 'mesh' not in node:
            continue
        xf = node_xform(node)
        for prim in j['meshes'][node['mesh']]['primitives']:
            if prim.get('mode', 4) != 4:
                continue
            at = prim['attributes']
            pos = accessor(j, buf, at['POSITION']).astype(np.float64)
            pos = pos @ xf[:3, :3].T + xf[:3, 3]
            idx = accessor(j, buf, prim['indices']).reshape(-1) if 'indices' in prim else np.arange(len(pos))
            tri = idx.reshape(-1, 3)
            uv = accessor(j, buf, at['TEXCOORD_0']).astype(np.float64) if 'TEXCOORD_0' in at else np.zeros((len(pos), 2))
            col = None
            if 'COLOR_0' in at:
                c = accessor(j, buf, at['COLOR_0']).astype(np.float64)
                col = c[:, :3]
            mat = j['materials'][prim['material']] if 'material' in prim else {}
            img = None
            wrap = (True, True, False, False)
            tex = mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')
            factor = mat.get('pbrMetallicRoughness', {}).get('baseColorFactor')
            if tex is not None:
                t = j['textures'][tex['index']]
                uri = j['images'][t['source']]['uri']
                if uri not in images:
                    images[uri] = np.array(load_image(uri).convert('RGBA'))
                img = images[uri]
                smp = j['samplers'][t['sampler']] if 'sampler' in t else {}
                ws = WRAP.get(smp.get('wrapS', 10497), (True, False))
                wt = WRAP.get(smp.get('wrapT', 10497), (True, False))
                wrap = (ws[0], wt[0], ws[1], wt[1])
            if img is not None:
                h, w = img.shape[:2]
                uvt = uv * np.array([w, h])
            else:
                uvt = uv
            if factor is not None and col is None:
                col = np.tile(np.array(factor[:3]), (len(pos), 1))
            out.append(GlbBatch(pos[tri], uvt[tri], col[tri] if col is not None else None, img, wrap,
                                mat.get('alphaMode', 'OPAQUE'), mat.get('doubleSided', False), mat.get('name')))
    return out, j
