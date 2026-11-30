"""Pixel-art cover of the owner's red Pokemon X/Y 3DS XL, traced from their own photo (kept out of the repo).

Run: python scripts/ds/trace-cover.py <photo.png> public/ds/cover.png 224   (and cover-icon.png at 72)
 Each photo pixel is
classified at full resolution (red lid / white line art / black line art / background); each class is then
shrunk on its own, so thin lines survive: a pixel becomes line art when enough of its area is line art."""
import sys
from PIL import Image, ImageChops

photo, out, W = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 256
# The lid's corners in the photo (taken at a slight angle): upper-left, lower-left, lower-right, upper-right.
QUAD = (392, 515, 168, 1478, 2472, 1478, 2228, 515)
LID_SIZE = (2300, 1250)        # a 3DS XL lid seen from above is ~1.85:1 (156mm x ~85mm below the hinge)
RED, RED_SHADE, RED_DARK, RED_LIGHT = (206, 32, 42), (176, 22, 32), (104, 10, 18), (238, 86, 88)
WHITE, BLACK = (246, 240, 232), (24, 22, 26)

src = Image.open(photo).convert('RGB').transform(LID_SIZE, Image.QUAD, QUAD, Image.BICUBIC)  # straighten the lid
r, g, b = src.split()
H = round(W * src.height / src.width)
F = W / 224                                     # hinge, corners and lenses scale with the drawing
HG = max(3, round(7 * F))                       # hinge height
def mask(fn):
    m = Image.merge('RGB', (r, g, b)).point(lambda v: v)  # copy
    data = [255 if fn(c) else 0 for c in src.getdata()]
    m = Image.new('L', src.size); m.putdata(data)
    return m.resize((W, H), Image.BOX)              # fraction of each output pixel covered by the class
red = mask(lambda c: c[0] > 110 and c[0] > c[1] * 1.55 and c[0] > c[2] * 1.45)
white = mask(lambda c: c[0] > 165 and c[1] > 145 and c[2] > 135 and max(c) - min(c) < 85)
black = mask(lambda c: max(c) < 85)

art = Image.new('RGBA', (W, H + HG)); px = art.load()
R, Wt, Bk = red.load(), white.load(), black.load()
cls = [[0] * W for _ in range(H)]
for y in range(H):
    for x in range(W):
        lid = R[x, y] + Wt[x, y] + Bk[x, y]
        if lid < 110:
            continue                                # mostly bedsheet: transparent
        cls[y][x] = 2 if Wt[x, y] > 70 else 3 if Bk[x, y] > 80 else 1
# The lid's outline: a 3DS XL lid seen straight on, gently rounded at the top and deeply at the bottom.
from PIL import ImageDraw
shape = Image.new('L', (W * 4, H * 4)); sd = ImageDraw.Draw(shape)
sd.rounded_rectangle((0, 0, W * 4 - 1, H * 4 - 1), round(18 * F * 4), fill=255)
sd.rectangle((round(6 * F * 4), 0, W * 4 - round(6 * F * 4), round(20 * F * 4)), fill=255)          # flatter top corners
shape = shape.resize((W, H), Image.BOX).load()
for y in range(H):
    for x in range(W):
        if shape[x, y] < 128: cls[y][x] = 0
        elif cls[y][x] == 0: cls[y][x] = 1
# Lone stray pixels in the line art become lid red.
for y in range(1, H - 1):
    for x in range(1, W - 1):
        k = cls[y][x]
        if k in (2, 3) and not any(cls[y + b][x + a] == k for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))):
            cls[y][x] = 1
inside = lambda x, y: 0 <= x < W and 0 <= y < H and cls[y][x] != 0
for y in range(H):
    for x in range(W):
        k = cls[y][x]
        if not k:
            continue
        col = {1: RED, 2: WHITE, 3: BLACK}[k]
        if k == 1 and y > H * .78:
            col = RED_SHADE                         # the lid curves away at the bottom
        if not all(inside(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            col = RED_DARK                          # outline
        elif k == 1 and not inside(x, y - 2):
            col = RED_LIGHT                         # gloss along the top edge
        px[x, y + HG] = col + (255,)
# The black hinge: nearly the lid's full width, rounded at both ends, sitting flush on the lid.
from PIL import ImageDraw as _D
hd = _D.Draw(art)
hd.rounded_rectangle((1, 0, W - 2, HG), max(1, HG // 2), fill=(14, 14, 16))
hd.rounded_rectangle((2, 1, W - 3, HG - 1), max(1, HG // 2), fill=(26, 26, 30))
hd.line((3, 1 + (HG > 4), W - 4, 1 + (HG > 4)), fill=(52, 52, 60))
for x in (round(W * .1), round(W * .9)): hd.line((x, 1, x, HG - 1), fill=(14, 14, 16))   # the hinge's end segments
# The two camera lenses, measured from the photo (straightened, in cover pixels).
for lx in (round(W * .382), round(W * .613)):
    ly = HG + round(H * .895); rr = max(1, round(3 * F))
    for dx in range(-rr, rr + 1):
        for dy in range(-rr, rr + 1):
            d2 = dx * dx + dy * dy
            if d2 <= rr * rr + 1: px[lx + dx, ly + dy] = ((30, 30, 34) if d2 > (rr - 1) ** 2 else (12, 12, 14)) + (255,)
    if rr > 1: px[lx - 1, ly - 1] = (150, 150, 160, 255)
art.save(out)
print('cover', art.size)
