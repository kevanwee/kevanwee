"""Pixel-art inside of the owner's 3DS XL, drawn to their photo (run: python scripts/ds/draw-inside.py public/ds/inside.png): an all-black console with grey circle pad,
D-pad, X/Y/A/B, power button and the SELECT / HOME / START bar. The screens are transparent holes sized so
the top screen is 120x80 (240x160, the GBA's own resolution, at 2x) and the touch screen 96x72 (4:3)."""
import sys
from PIL import Image, ImageDraw

out = sys.argv[1]
W, LID, HINGE, BASE = 176, 106, 12, 108
H = LID + HINGE + BASE
BODY, BODY_HI, BODY_LO = (30, 30, 35), (52, 52, 60), (14, 14, 17)
PANEL, PANEL_HI = (16, 16, 19), (40, 40, 46)
GREY, GREY_HI, GREY_LO, MARK = (96, 98, 106), (138, 140, 150), (58, 60, 66), (150, 152, 160)
TOP_HOLE = (28, 13, 148, 93)          # 120 x 80
BOT_HOLE = (40, LID + HINGE + 8, 136, LID + HINGE + 80)   # 96 x 72

im = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(im)

def body(box, r):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, r, fill=BODY_LO)
    d.rounded_rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), r - 1, fill=BODY)
    d.line((x0 + r, y0 + 1, x1 - r, y0 + 1), fill=BODY_HI)
    d.line((x0 + 1, y0 + r, x0 + 1, y1 - r), fill=BODY_HI)

# --- top lid ---
body((0, 0, W - 1, LID + 2), 10)
d.rounded_rectangle((20, 7, W - 21, LID - 6), 3, fill=PANEL)           # glossy screen panel
d.line((21, 8, W - 22, 8), fill=PANEL_HI)
d.ellipse((W // 2 - 2, 2, W // 2 + 1, 5), fill=BODY_LO); d.point((W // 2 - 1, 3), fill=GREY_LO)   # inner camera
for cx in (11, W - 12):                                                # round speaker grilles
    for dx, dy in ((0, -4), (3, -2), (3, 2), (0, 4), (-3, 2), (-3, -2), (0, 0)):
        d.point((cx + dx, 42 + dy), fill=BODY_LO)
d.rectangle((9, 88, 12, 91), outline=BODY_HI)                          # LED window
d.line((W - 13, 56, W - 13, 82), fill=BODY_LO); d.rectangle((W - 15, 76, W - 11, 79), fill=GREY_LO)   # 3D slider
# --- hinge ---
y0 = LID
d.rectangle((14, y0, W - 15, y0 + HINGE), fill=(26, 26, 30))
d.line((14, y0 + 2, W - 15, y0 + 2), fill=(58, 58, 66)); d.line((14, y0 + HINGE - 1, W - 15, y0 + HINGE - 1), fill=BODY_LO)
for x in (34, W - 34): d.line((x, y0 + 1, x, y0 + HINGE - 1), fill=BODY_LO)
d.rounded_rectangle((2, y0 + 1, 18, y0 + HINGE), 3, fill=BODY); d.rounded_rectangle((W - 19, y0 + 1, W - 3, y0 + HINGE), 3, fill=BODY)
# --- base ---
by = LID + HINGE
body((0, by, W - 1, H - 1), 12)
d.rounded_rectangle((BOT_HOLE[0] - 4, BOT_HOLE[1] - 4, BOT_HOLE[2] + 4, BOT_HOLE[3] + 4), 2, fill=PANEL)   # screen frame
cx, cy = 19, by + 22                                                   # circle pad
d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=BODY_LO); d.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=(22, 22, 26))
d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=GREY_LO); d.ellipse((cx - 6, cy - 7, cx + 6, cy + 5), fill=GREY)
d.ellipse((cx - 4, cy - 6, cx + 1, cy - 3), fill=GREY_HI)
dx, dy = 17, by + 62                                                   # D-pad with its line markings
d.rectangle((dx - 3, dy - 10, dx + 3, dy + 10), fill=BODY_LO); d.rectangle((dx - 10, dy - 3, dx + 10, dy + 3), fill=BODY_LO)
d.rectangle((dx - 2, dy - 9, dx + 2, dy + 9), fill=(24, 24, 28)); d.rectangle((dx - 9, dy - 2, dx + 9, dy + 2), fill=(24, 24, 28))
for (x0_, y0_, x1_, y1_) in ((dx, dy - 7, dx, dy - 5), (dx, dy + 5, dx, dy + 7), (dx - 7, dy, dx - 5, dy), (dx + 5, dy, dx + 7, dy)):
    d.line((x0_, y0_, x1_, y1_), fill=GREY)
LETTERS = {'X': ((0, 0), (2, 2), (2, 0), (0, 2), (1, 1)), 'Y': ((0, 0), (2, 0), (1, 1), (1, 2)),
           'A': ((1, 0), (0, 1), (2, 1), (0, 2), (2, 2), (1, 1)), 'B': ((0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2), (2, 2), (2, 0))}
ax, ay = W - 19, by + 22                                               # X / Y / A / B
for name, (ox, oy) in (('X', (0, -8)), ('Y', (-8, 0)), ('A', (8, 0)), ('B', (0, 8))):
    x, y = ax + ox, ay + oy
    d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=BODY_LO); d.ellipse((x - 3, y - 4, x + 3, y + 2), fill=(26, 26, 31))
    for lx, ly in LETTERS[name]: d.point((x - 1 + lx, y - 2 + ly), fill=MARK)
px_, py_ = W - 19, by + 84                                             # power button
d.ellipse((px_ - 5, py_ - 5, px_ + 5, py_ + 5), fill=BODY_LO); d.ellipse((px_ - 4, py_ - 4, px_ + 4, py_ + 4), fill=(24, 24, 28))
d.arc((px_ - 2, py_ - 2, px_ + 2, py_ + 2), 300, 240, fill=MARK); d.line((px_, py_ - 3, px_, py_ - 1), fill=MARK)
bar = by + BASE - 20                                                   # SELECT / HOME / START bar
d.rounded_rectangle((BOT_HOLE[0] - 2, bar, BOT_HOLE[2] + 2, bar + 8), 2, fill=BODY_LO)
for x0_, x1_ in ((BOT_HOLE[0] - 1, 64), (66, 110), (112, BOT_HOLE[2] + 1)):
    d.rectangle((x0_, bar + 1, x1_, bar + 7), fill=(24, 24, 28)); d.line(((x0_ + x1_) // 2 - 6, bar + 4, (x0_ + x1_) // 2 + 6, bar + 4), fill=BODY_HI)
# --- screens: cut out last so live content shows through ---
for hole in (TOP_HOLE, BOT_HOLE):
    d.rectangle((hole[0] - 1, hole[1] - 1, hole[2], hole[3]), fill=(6, 6, 8))
    d.rectangle((hole[0], hole[1], hole[2] - 1, hole[3] - 1), fill=(0, 0, 0, 0))
im.save(out)
print('inside', im.size, 'top hole', TOP_HOLE, 'bottom hole', BOT_HOLE)
