"""Orthographic top-down software rasteriser for the DS map exporter.

Looks straight down the world's -Y axis: world x maps to image x and world z to image y, one world unit per pixel
(a DS field tile is 16 units, so 16 pixels per tile). Triangles are filled at pixel centres with nearest-neighbour
texture sampling and a height buffer: the highest surface at a pixel wins, and later geometry at equal height draws
over earlier (decals). Translucent geometry is blended after all opaque geometry. An optional per-pixel height cap
splits the scene: `cap` keeps only surfaces at or below it (the ground layer), `above` only those over it.
"""
import numpy as np

EPS = 0.05


class Canvas:
    def __init__(self, width, height, origin=(0.0, 0.0)):
        self.w, self.h = width, height
        self.ox, self.oz = origin
        self.rgb = np.zeros((height, width, 3), np.float32)
        self.alpha = np.zeros((height, width), np.float32)
        self.depth = np.full((height, width), -np.inf, np.float32)
        self.translucent = []

    def draw(self, pos, uv, vcol, tex, wrap, translucent=False, cull=None, cap=None, above=False, poly_alpha=1.0,
             order_key=0.0):
        """pos (N,3,3) world, uv (N,3,2) texels, vcol (N,3,3) 0..1 or None, tex RGBA (H,W,4) or None.
        wrap = (repeat_s, repeat_t, flip_s, flip_t). cull: None, or +1/-1 = keep triangles with that winding sign."""
        if translucent:
            self.translucent.append((order_key, pos, uv, vcol, tex, wrap, cull, cap, above, poly_alpha))
            return
        self._raster(pos, uv, vcol, tex, wrap, False, cull, cap, above, poly_alpha)

    def flush(self):
        for item in sorted(self.translucent, key=lambda t: t[0]):
            _, pos, uv, vcol, tex, wrap, cull, cap, above, pa = item
            self._raster(pos, uv, vcol, tex, wrap, True, cull, cap, above, pa)
        self.translucent = []

    def _raster(self, pos, uv, vcol, tex, wrap, blend, cull, cap, above, poly_alpha):
        W, H = self.w, self.h
        if tex is not None:
            th, tw = tex.shape[:2]
        for i in range(len(pos)):
            p = pos[i]
            x = p[:, 0] - self.ox
            z = p[:, 2] - self.oz
            y = p[:, 1]
            area = (x[1] - x[0]) * (z[2] - z[0]) - (x[2] - x[0]) * (z[1] - z[0])
            if abs(area) < 1e-6:
                continue
            if cull is not None and np.sign(area) != cull:
                continue
            x0 = max(int(np.floor(x.min() - 0.5)), 0)
            x1 = min(int(np.ceil(x.max() + 0.5)), W)
            z0 = max(int(np.floor(z.min() - 0.5)), 0)
            z1 = min(int(np.ceil(z.max() + 0.5)), H)
            if x0 >= x1 or z0 >= z1:
                continue
            px, pz = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(z0, z1) + 0.5)
            w0 = ((x[1] - px) * (z[2] - pz) - (x[2] - px) * (z[1] - pz)) / area
            w1 = ((x[2] - px) * (z[0] - pz) - (x[0] - px) * (z[2] - pz)) / area
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
            if not inside.any():
                continue
            hy = w0 * y[0] + w1 * y[1] + w2 * y[2]
            sl = (slice(z0, z1), slice(x0, x1))
            ok = inside & (hy >= self.depth[sl] - EPS)
            if cap is not None:
                c = cap[sl]
                ok &= (hy > c + EPS) if above else (hy <= c + EPS)
            if not ok.any():
                continue
            if tex is not None:
                u = w0 * uv[i, 0, 0] + w1 * uv[i, 1, 0] + w2 * uv[i, 2, 0]
                v = w0 * uv[i, 0, 1] + w1 * uv[i, 1, 1] + w2 * uv[i, 2, 1]
                tx = wrap_coord(np.floor(u).astype(np.int64), tw, wrap[0], wrap[2])
                ty = wrap_coord(np.floor(v).astype(np.int64), th, wrap[1], wrap[3])
                texel = tex[ty, tx].astype(np.float32)
                rgb = texel[..., :3] / 255.0
                a = texel[..., 3] / 255.0
            else:
                rgb = np.ones(px.shape + (3,), np.float32)
                a = np.ones(px.shape, np.float32)
            if vcol is not None:
                c = vcol[i]
                rgb = rgb * (w0[..., None] * c[0] + w1[..., None] * c[1] + w2[..., None] * c[2])
            a = a * poly_alpha
            if blend:
                ok &= a > 0.02
                if not ok.any():
                    continue
                aa = a[ok][:, None]
                dst = self.rgb[sl]
                dst[ok] = dst[ok] * (1 - aa) + rgb[ok] * aa
                self.rgb[sl] = dst
                al = self.alpha[sl]
                al[ok] = np.maximum(al[ok], a[ok])
                self.alpha[sl] = al
            else:
                ok &= a >= 0.5
                if not ok.any():
                    continue
                dst = self.rgb[sl]
                dst[ok] = rgb[ok]
                self.rgb[sl] = dst
                dep = self.depth[sl]
                dep[ok] = hy[ok]
                self.depth[sl] = dep
                al = self.alpha[sl]
                al[ok] = 1.0
                self.alpha[sl] = al

    def image(self):
        out = np.zeros((self.h, self.w, 4), np.uint8)
        out[..., :3] = np.clip(self.rgb * 255 + 0.5, 0, 255).astype(np.uint8)
        out[..., 3] = np.clip(self.alpha * 255 + 0.5, 0, 255).astype(np.uint8)
        return out


def wrap_coord(t, size, repeat, flip):
    if not repeat:
        return np.clip(t, 0, size - 1)
    if flip:
        m = np.mod(t, 2 * size)
        return np.where(m >= size, 2 * size - 1 - m, m)
    return np.mod(t, size)
