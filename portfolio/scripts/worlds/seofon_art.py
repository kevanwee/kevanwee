"""Pixel art for Seofon's House (Rustboro Flat 1), drawn in the Gen 3 interior style: dark outline, three or four tones per material,
light from the top left, seen from the usual 3/4 top-down angle. Each sprite is built from labelled shapes, then
shaded and outlined in code, so it can be redrawn and tweaked without hand-placing every pixel."""
from PIL import Image

def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)

class Sprite:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]      # colour (r,g,b,a) or None
        self.region = [[None] * w for _ in range(h)]  # region label for outlining between parts
    def put(self, x, y, c, region=None):
        if 0 <= x < self.w and 0 <= y < self.h and c is not None:
            self.px[y][x] = rgb(c) if isinstance(c, str) else c
            self.region[y][x] = region
    def rect(self, x0, y0, x1, y1, c, region=None):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.put(x, y, c, region)
    def ellipse(self, cx, cy, rx, ry, shade, region=None, light=(-0.6, -0.7)):
        """Filled ellipse shaded by `shade` = [dark, mid, light, highlight] using a fake sphere normal."""
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                nx, ny = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                d = nx * nx + ny * ny
                if d > 1: continue
                lit = -(nx * light[0] + ny * light[1]) * 0.9 + (1 - d) * 0.5
                k = 0 if lit < -0.25 else 1 if lit < 0.35 else 2 if lit < 0.75 else 3
                self.put(x, y, shade[min(k, len(shade) - 1)], region)
    def outline(self, colour, inner=True):
        """1px outline around the silhouette (outside pixels next to filled ones), and between regions."""
        c = rgb(colour); add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x] is None:
                    if any(0 <= x + dx < self.w and 0 <= y + dy < self.h and self.px[y + dy][x + dx] is not None and self.region[y + dy][x + dx] != 'noline'
                           for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))): add.append((x, y))
        for x, y in add: self.px[y][x] = c; self.region[y][x] = 'line'
        if inner:
            add = []
            for y in range(self.h):
                for x in range(self.w):
                    r = self.region[y][x]
                    if r in (None, 'line', 'noline') or (isinstance(r, str) and r.startswith('_')): continue
                    for dx, dy in ((1, 0), (0, 1)):
                        if x + dx < self.w and y + dy < self.h:
                            r2 = self.region[y + dy][x + dx]
                            if r2 not in (None, 'line', 'noline', r) and not str(r2).startswith('_') and not str(r).startswith('_'):
                                add.append((x + dx, y + dy) if r2 > r else (x, y))
            for x, y in add: self.px[y][x] = c
        return self
    def image(self):
        im = Image.new('RGBA', (self.w, self.h), (0, 0, 0, 0)); p = im.load()
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x]: p[x, y] = self.px[y][x]
        return im

OUT = '#39313a'
# --- palettes ---
WOOD = ['#4a2921', '#6b3a2e', '#8c5240', '#ad6f55']          # walnut desk
BLACK = ['#18181f', '#2b2b38', '#454556', '#6a6a7c']
TOTORO = ['#3f4b5c', '#5a6c7e', '#76899a', '#97a9b6']
BELLY = ['#a9a77a', '#c8c693', '#dedcae', '#eeecc8']
WHITE = ['#a6a6b6', '#cfcfda', '#ececf2', '#ffffff']

def chair():
    """The T1 gaming chair from behind, as it would stand at the desk (16 x 26)."""
    s = Sprite(16, 26)
    s.rect(2, 1, 13, 15, BLACK[1], 'back')
    s.rect(3, 0, 12, 0, BLACK[1], 'back')
    s.rect(2, 1, 3, 15, BLACK[2], 'back'); s.rect(3, 1, 12, 2, BLACK[2], 'back')     # lit edges
    s.rect(0, 13, 15, 16, BLACK[0], 'seat')                        # seat and arms
    s.rect(7, 17, 8, 21, BLACK[2], 'post')                         # gas lift
    s.rect(2, 22, 13, 22, BLACK[1], 'base'); s.rect(1, 23, 2, 23, BLACK[1], 'base'); s.rect(13, 23, 14, 23, BLACK[1], 'base')
    s.outline('#0c0c12')
    # the red T1 mark: bold "T1" with a small swept wing
    red, lit = '#c41a2a', '#ee4a4a'
    s.rect(4, 5, 8, 6, red); s.rect(5, 7, 7, 11, red)                 # T (2px bar, 3px stem)
    s.rect(10, 5, 11, 11, red); s.put(9, 6, red); s.put(9, 5, red)     # 1
    s.put(3, 7, red); s.put(2, 6, red)                                  # wing tip
    s.rect(4, 5, 8, 5, lit); s.put(10, 5, lit)
    # wheels
    for x in (1, 7, 14): s.put(x, 24, '#0c0c12'); s.put(x, 25, BLACK[2])
    return s

def desk():
    """Kevan's walnut desk against the wall (48 x 40): YOASOBI on the monitor, the laptop, the Keychron with its
    maroon and gold keycaps and pink coiled cable, and the iPad."""
    s = Sprite(48, 40)
    s.rect(1, 20, 46, 31, WOOD[2], 'top')                # desktop surface (seen from above)
    s.rect(1, 20, 46, 20, WOOD[3], 'top')
    s.rect(1, 32, 46, 36, WOOD[1], 'front')              # front edge
    s.rect(1, 36, 46, 36, WOOD[0], 'front')
    s.rect(3, 37, 4, 39, BLACK[1], 'leg'); s.rect(43, 37, 44, 39, BLACK[1], 'leg')
    # grain
    for x in range(4, 46, 7): s.put(x, 25, WOOD[1], 'top'); s.put(x + 3, 28, WOOD[1], 'top')
    # monitor (wide), on a stand
    s.rect(18, 2, 43, 17, '#c6c6ce', 'mon'); s.rect(18, 17, 43, 17, '#94949c', 'mon')
    s.rect(29, 18, 32, 21, '#94949c', 'stand'); s.rect(26, 21, 35, 22, '#c6c6ce', 'stand')
    # laptop on the left
    s.rect(4, 11, 15, 19, '#9c9ca8', 'lid'); s.rect(3, 20, 16, 23, '#b8b8c2', 'lbase')
    # keyboard
    s.rect(7, 25, 26, 29, BLACK[0], 'kb')
    # ipad
    s.rect(36, 25, 43, 29, '#2b2b38', 'ipad')
    s.outline(OUT)
    # screen: YOASOBI dusk (navy -> violet -> pink -> peach), a city skyline and a small figure
    bands = ['#26306b', '#3a3c86', '#5a4a9e', '#7e58aa', '#a866a8', '#d77ea6', '#f0a6a6', '#fbc9a8']
    for i, y in enumerate(range(4, 16)): s.rect(20, y, 41, y, bands[min(len(bands) - 1, i * len(bands) // 12)])
    for x, hgt in ((20, 3), (22, 5), (24, 2), (26, 4), (28, 6), (31, 3), (33, 5), (36, 2), (38, 4), (40, 3)):
        s.rect(x, 16 - hgt, x + 1, 15, '#1e2450')
    for x, y in ((22, 13), (28, 12), (33, 13), (38, 14), (25, 14)): s.put(x, y, '#fbe39a')
    s.put(30, 7, '#fff6d8'); s.put(35, 6, '#fff6d8'); s.put(24, 8, '#fff6d8')   # stars
    s.rect(31, 10, 31, 12, '#1e2450'); s.put(31, 9, '#1e2450')                 # the figure on the rooftop
    # laptop screen (code)
    s.rect(5, 12, 14, 18, '#2b2b38')
    for y, (a, b, c) in zip(range(13, 18), ((6, 10, '#7fd3a8'), (7, 12, '#8cb5f7'), (6, 9, '#f0a6a6'), (7, 13, '#7fd3a8'), (6, 11, '#fbe39a'))): s.rect(a, y, b, y, c)
    # keycaps: maroon with a gold spacebar, enter and escape
    for y in (25, 26, 27, 28):
        for x in range(8, 26): s.put(x, y, '#9a1f3d' if (x + y) % 2 else '#7b1831')
    s.rect(12, 29, 20, 29, '#d8b45a'); s.put(8, 25, '#d8b45a'); s.rect(24, 27, 25, 27, '#d8b45a')
    # RGB underglow and the pink coiled cable
    for x in range(7, 27, 3): s.put(x, 30, ['#ff4a4a', '#ffd84a', '#4aff8c', '#4ac4ff', '#c44aff', '#ff4ab4', '#ff9c4a'][(x // 3) % 7])
    for i, (x, y) in enumerate(((16, 24), (17, 23), (18, 23), (19, 22), (20, 22), (21, 21))): s.put(x, y, '#f794a4' if i % 2 else '#e7738c')
    # ipad screen
    s.rect(37, 26, 42, 28, '#4a6aa8'); s.put(38, 26, '#8cb5f7')
    return s

def bookcase():
    """A standing walnut bookcase (32 x 40): law books, the scales, the holo card; hackathon trophies on top."""
    s = Sprite(32, 40)
    s.rect(1, 8, 30, 38, WOOD[1], 'case'); s.rect(1, 8, 30, 9, WOOD[2], 'case')
    s.rect(3, 11, 28, 22, WOOD[0], '_in1'); s.rect(3, 25, 28, 36, WOOD[0], '_in2'); s.rect(3, 23, 28, 24, WOOD[2], 'case')
    s.outline(OUT, inner=False)
    for i, c in enumerate(['#5c6577', '#7a8396', '#8a3a3a', '#5c6577', '#3f5a4a', '#7a8396']):
        s.rect(4 + i * 2, 13 + (i % 2), 5 + i * 2, 22, c); s.put(4 + i * 2, 16, '#d8b45a')
    brass, lit = '#b8933f', '#ecc76e'
    s.rect(20, 14, 20, 22, brass); s.rect(18, 22, 22, 22, brass); s.rect(16, 14, 24, 14, lit)
    s.rect(15, 17, 17, 17, lit); s.rect(23, 17, 25, 17, lit)
    for x in (16, 24): s.put(x, 15, brass); s.put(x, 16, brass)
    s.rect(5, 27, 10, 36, '#e6bd62')
    for y in range(28, 36):
        for x in range(6, 10): s.put(x, y, ['#94cdef', '#de94e6', '#fbe38c', '#9ce6c4'][(x + y) % 4])
    for i, c in enumerate(['#8a3a3a', '#5c6577', '#7a8396', '#3f5a4a']): s.rect(14 + i * 3, 28 + (i % 2), 16 + i * 3, 36, c)
    g = ['#a8842a', '#e6bd39', '#ffe77b']
    for ox in (4, 13, 22):
        s.rect(ox, 1, ox + 5, 4, g[1]); s.rect(ox, 1, ox + 1, 2, g[2]); s.rect(ox + 2, 5, ox + 3, 6, g[0]); s.rect(ox + 1, 7, ox + 4, 7, WOOD[0])
        s.put(ox - 1, 2, g[0]); s.put(ox + 6, 2, g[0])
    return s

def coffee_table():
    """A low walnut coffee table (34 x 22) with the 1971 Singapore map spread across it."""
    s = Sprite(34, 22)
    s.rect(1, 2, 32, 14, WOOD[2], 'top'); s.rect(1, 2, 32, 2, WOOD[3], 'top'); s.rect(1, 15, 32, 17, WOOD[1], 'front')
    s.rect(3, 18, 4, 20, WOOD[0], 'leg'); s.rect(29, 18, 30, 20, WOOD[0], 'leg')
    s.outline(OUT)
    s.rect(5, 4, 28, 13, '#e6dcb4'); s.rect(6, 5, 27, 12, '#94c4e6'); s.rect(6, 5, 27, 5, '#8ab868')
    for y, half in zip(range(7, 12), (5, 8, 9, 7, 3)):
        for x in range(16 - half, 17 + half): s.put(x, y, '#a9cf87' if (x + y) % 4 else '#8ab868')
    for x in range(11, 22): s.put(x, 9, '#a87b52')
    s.put(16, 8, '#5a9ad8'); s.rect(24, 6, 25, 6, '#8ab868')
    return s

import random

FRAME = '#26262e'
SKIES = {
    'day':    dict(sky=['#9cc8e0', '#b8dcee', '#d4ecf6'], bld=['#8aa7b9', '#9db6c4', '#7f9cae'], win='#c9dde8', lit=None,
                   trees=['#6f9e7a', '#86b58d', '#9ccaa0'], shine='#eef8fc', stars=False, sun=None),
    'sunset': dict(sky=['#5a4a8c', '#c8648c', '#f6a070', '#fcd08a'], bld=['#5a3e6a', '#6a4878', '#4e3660'], win='#7a5a86', lit='#ffd27a',
                   trees=['#3e3456', '#4e4066', '#5c4c72'], shine='#ffe0c0', stars=False, sun=('#fff0b0', '#ffc070')),
    'night':  dict(sky=['#141a3a', '#1e2650', '#2a3462'], bld=['#232a48', '#2a3254', '#1c2240'], win='#2e3658', lit='#ffd86e',
                   trees=['#151b30', '#1b2238', '#222a42'], shine='#4a5888', stars=True, sun=('#f4f0d0', '#d8d4b0')),
}

def glass_wall(time='day', w=176, h=32):
    t = SKIES[time]; s = Sprite(w, h); sky = t['sky']
    for y in range(h):
        band = sky[min(len(sky) - 1, y * len(sky) // (h - 6))]
        for x in range(w): s.put(x, y, band)
    rnd = random.Random(3)
    if t['stars']:
        for _ in range(26): s.put(rnd.randrange(w), rnd.randrange(2, 16), rnd.choice(['#ffffff', '#c8d4ff', '#fff2c0']))
    if t['sun']:   # setting sun low on the horizon, or the moon up high at night
        cx, cy, r = (120, 22, 5) if time == 'sunset' else (40, 6, 3)
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r: s.put(x, y, t['sun'][0] if (x - cx) ** 2 + (y - cy) ** 2 < (r - 1) ** 2 else t['sun'][1])
        if time == 'night': s.put(41, 5, '#c8c4a0'); s.put(39, 7, '#c8c4a0')
    rnd = random.Random(7); x = 0
    while x < w:
        bw, bh = rnd.randint(8, 16), rnd.randint(6, 14); col = rnd.choice(t['bld'])
        s.rect(x, h - 4 - bh, x + bw - 1, h - 5, col)
        for wy in range(h - 2 - bh, h - 6, 3):
            for wx in range(x + 2, x + bw - 2, 3):
                s.put(wx, wy, t['lit'] if t['lit'] and rnd.random() < (0.55 if time == 'night' else 0.3) else t['win'])
        x += bw + rnd.randint(0, 3)
    for x in range(0, w, 6): s.ellipse(x + 3, h - 6, 4, 3, t['trees'])
    for x in range(w):
        for k in range(h):
            if (x + k) % 37 in (0, 1, 5) and s.px[k][x] is not None and k < h - 4:
                r, g, b, a = s.px[k][x]; sr, sg, sb = (int(t['shine'][i:i + 2], 16) for i in (1, 3, 5))
                s.px[k][x] = ((r + sr) // 2, (g + sg) // 2, (b + sb) // 2, 255)
    s.rect(0, 0, w - 1, 1, FRAME); s.rect(0, h - 4, w - 1, h - 1, '#3a3a44'); s.rect(0, h - 4, w - 1, h - 4, FRAME)
    s.rect(0, h - 1, w - 1, h - 1, '#1a1a20')
    for x in range(0, w, 32): s.rect(x, 0, x + 1, h - 4, FRAME)
    s.rect(w - 2, 0, w - 1, h - 4, FRAME); s.rect(0, 13, w - 1, 13, FRAME)
    return s

BEIGE = ['#9c8a6e', '#bba88a', '#d4c3a4', '#e6d8bc']
