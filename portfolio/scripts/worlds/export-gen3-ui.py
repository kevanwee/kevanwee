"""Gen 3 interface art for the Sapphire cartridge's Start menu, POKéMON and BAG screens and its text boxes
(components/console/gen3-ui.ts), decoded from pokeemerald at a pinned revision.

Composed the way the game composes them:
- the normal and small Latin fonts (graphics/fonts) with their glyph widths (src/fonts.c) and the charmap;
- the field dialogue frame (graphics/text_window/message_box.png, laid out as menu.c's
  WindowFunc_DrawDialogueFrame does around the standard text box window) and the standard window frame 1;
- the party menu: bg.png drawn through bg.bin, then the slot tilemaps (slot_main / slot_wide .bin) blitted into
  the six windows of sSinglePartyMenuWindowTemplate with LoadPartyBoxPalette's colour swaps (normal and selected);
  the Cancel button (in bg.bin; selected = palette 2, as AnimatePartySlot does), the party Poké Ball
  sprite and the party's menu icons (pokeemerald-expansion, for species after Gen 3);
- the bag: menu.png through menu.bin with May's palette, the female bag sprite (one 64x64 frame per pocket)
  and item icons with their palettes (src/data/item_icon_table.h -> src/data/graphics/items.h).
Following POKéMON sheets come from pokeemerald-expansion too.
Outputs are committed (public/rustboro/ui, src/data/gen3-ui.json). Run: python scripts/worlds/export-gen3-ui.py
"""
import hashlib, json, re, struct, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
OUT = PORTFOLIO / 'public/rustboro/ui'
DATA = PORTFOLIO / 'src/data/gen3-ui.json'
CACHE = Path(__file__).resolve().parent / '.cache'
REV = '5eff78649e7170a877b961ef0b3da13b81a16038'
BASE = f'https://raw.githubusercontent.com/pret/pokeemerald/{REV}/'
# The party is the Adventure Record's lead six. Most are newer than Gen 3, so their menu icons come from
# pokeemerald-expansion (the pret fork that adds later species in Gen 3 style), pinned like the rest.
PARTY = ['diancie', 'yveltal', 'ceruledge', 'greninja', 'dragonite', 'fuecoco']
SHINY = {'yveltal', 'ceruledge', 'greninja', 'dragonite', 'fuecoco'}
TYPES = ['rock', 'fairy', 'dark', 'flying', 'fire', 'ghost', 'water', 'dragon']
# Diancie's ribbons. Gen 3 has no art for these (its PokéNav only knows Gen 3 ribbons), so the icons are Serebii's,
# reduced to the PokéNav's 32x32 big-icon size with 15 colours and hard-edged transparency.
SEREBII = 'https://www.serebii.net/swordshield/ribbons/'
RIBBONS = ['kaloschampionribbon', 'hoennchampionribbon', 'alolachampionribbon', 'effortribbon', 'bestfriendsribbon']
EXPANSION = 'https://raw.githubusercontent.com/rh-hideout/pokeemerald-expansion/f878591dfb6ae73b1da1eee27115a0461a5c8ffa/'
ITEMS = ['NUGGET', 'STAR_PIECE', 'AMULET_COIN', 'RARE_CANDY', 'EXP_SHARE', 'SOOTHE_BELL', 'LUCKY_EGG',
         'MASTER_BALL', 'ULTRA_BALL', 'GREAT_BALL', 'POKE_BALL', 'PREMIER_BALL', 'LUXURY_BALL', 'TIMER_BALL', 'DIVE_BALL', 'NEST_BALL', 'REPEAT_BALL', 'NET_BALL', 'SAFARI_BALL',
         'TM01', 'TM06', 'TM24', 'TM29',
         'ORAN_BERRY', 'SITRUS_BERRY', 'PECHA_BERRY', 'CHERI_BERRY', 'CHESTO_BERRY', 'RAWST_BERRY', 'LUM_BERRY', 'LEPPA_BERRY', 'PERSIM_BERRY', 'WEPEAR_BERRY',
         'DEVON_GOODS', 'DEVON_SCOPE', 'MACH_BIKE', 'ACRO_BIKE', 'TOWN_MAP', 'SCANNER', 'CARD_KEY', 'POKEBLOCK_CASE', 'LETTER', 'SS_TICKET', 'CONTEST_PASS', 'GO_GOGGLES']
sources = []


def get(path, base=BASE):
    local = CACHE / ({BASE: '', SEREBII: 'serebii'}.get(base, 'expansion')) / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(base + path, headers={'User-Agent': 'Mozilla/5.0'})
        local.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    raw = local.read_bytes()
    sources.append(dict(url=base + path, sha256=hashlib.sha256(raw).hexdigest()))
    return local


def pal_file(path):
    return pal_file_from(path, BASE)


def pal_file_from(path, base):
    lines = get(path, base).read_text().split()
    n = int(lines[2])
    return [tuple(int(v) for v in lines[3 + i * 3:6 + i * 3]) for i in range(n)]


def tiles_of(img):
    """8x8 tiles of an indexed image, row-major, as lists of 64 colour indices."""
    px, w, h = img.load(), img.width, img.height
    return [[px[tx * 8 + x, ty * 8 + y] for y in range(8) for x in range(8)] for ty in range(h // 8) for tx in range(w // 8)]


def put(canvas, tile, x, y, pal, hflip=False, vflip=False, opaque0=False):
    px = canvas.load()
    for i, c in enumerate(tile):
        c &= 15  # indexed PNGs may store a tile's colours in their 16-colour bank
        if c == 0 and not opaque0: continue
        tx, ty = i % 8, i // 8
        if hflip: tx = 7 - tx
        if vflip: ty = 7 - ty
        px[x + tx, y + ty] = (*pal[c], 255)


def font(name, widths_symbol):
    img = Image.open(get(f'graphics/fonts/{name}.png'))
    out = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    src, dst = img.load(), out.load()
    for y in range(256):
        for x in range(256):
            c = src[x, y]
            if c == 1: dst[x, y] = (0, 0, 0, 255)         # glyph
            elif c == 2: dst[x, y] = (128, 128, 128, 255)  # its shadow
    out.save(OUT / f'{name}.png', optimize=True)
    text = get('src/fonts.c').read_text()
    body = text[text.index(widths_symbol):]; body = body[body.index('{') + 1:body.index('}')]
    return [int(v) for v in re.findall(r'\d+', body)][:256]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    charmap = {}
    for line in get('charmap.txt').read_text(encoding='utf-8').splitlines():
        m = re.match(r"^'(.|\\')'\s*=\s*([0-9A-F]{2})\s*$", line)
        if m: charmap.setdefault(m.group(1).replace("\\'", "'"), int(m.group(2), 16))
    normal = font('latin_normal', 'gFontNormalLatinGlyphWidths')
    small = font('latin_small', 'gFontSmallLatinGlyphWidths')
    narrow = font('latin_narrow', 'gFontNarrowLatinGlyphWidths')

    # Map name pop-ups (map_name_popup.c): the theme's 80x24 background in the 10x3-tile window at tile (1,1), framed
    # by its outline tiles as DrawMapNamePopUpFrame lays them out: 12 along the top, three down each side, 12 along
    # the bottom. Coloured with the theme's palette (wood's own, the others' outline palette). The name prints in
    # the narrow font, centred in 80px at y 3, in the window palette's dark grey with light grey shadow (2 and 3).
    popups = {}
    for theme in ('wood', 'marble', 'stone', 'brick', 'underwater', 'stone2'):
        bgimg = Image.open(get(f'graphics/map_popup/{theme}.png')); outline = Image.open(get(f'graphics/map_popup/{theme}_outline.png'))
        palsrc = bgimg if theme == 'wood' else outline
        pal = [tuple(palsrc.getpalette()[i:i + 3]) for i in range(0, 48, 3)]
        ot = tiles_of(outline); img = Image.new('RGBA', (96, 40), (0, 0, 0, 0))
        for i in range(12): put(img, ot[i], i * 8, 0, pal)
        for r, (lt, rt) in enumerate(((12, 13), (14, 15), (16, 17))):
            put(img, ot[lt], 0, 8 + r * 8, pal); put(img, ot[rt], 88, 8 + r * 8, pal)
        for i in range(12): put(img, ot[18 + i], i * 8, 32, pal)
        bt_ = tiles_of(bgimg)
        for i, t in enumerate(bt_[:30]): put(img, t, 8 + (i % 10) * 8, 8 + (i // 10) * 8, pal, opaque0=True)
        img.save(OUT / f'popup-{theme}.png', optimize=True)
        popups[theme] = dict(src=f'/rustboro/ui/popup-{theme}.png', fg=pal[2], shadow=pal[3])

    # Dialogue box: standard text box window (2,15) 27x4 inside menu.c's dialogue frame; window fill colour 1.
    mb = Image.open(get('graphics/text_window/message_box.png')); mt = tiles_of(mb); mp = [tuple(mb.getpalette()[i:i + 3]) for i in range(0, 48, 3)]
    dlg = Image.new('RGBA', (240, 48), (0, 0, 0, 0)); L, T, W, H = 2, 15, 27, 4
    def fill(t, x, y, w, h, vflip=False):
        for yy in range(y, y + h):
            for xx in range(x, x + w): put(dlg, mt[t], xx * 8, (yy - 14) * 8, mp, vflip=vflip, opaque0=False)
    fill(1, L - 2, T - 1, 1, 1); fill(3, L - 1, T - 1, 1, 1); fill(4, L, T - 1, W - 1, 1); fill(5, L + W - 1, T - 1, 1, 1); fill(6, L + W, T - 1, 1, 1)
    fill(7, L - 2, T, 1, 5); fill(9, L - 1, T, W + 1, 5); fill(10, L + W, T, 1, 5)
    for t, x, w in ((1, L - 2, 1), (3, L - 1, 1), (4, L, W - 1), (5, L + W - 1, 1), (6, L + W, 1)): fill(t, x, T + H, w, 1, vflip=True)
    d = dlg.load()
    for y in range(8, 40):
        for x in range(16, 232): d[x, y] = (*mp[1], 255)
    dlg.save(OUT / 'dialog.png', optimize=True)
    frame = Image.open(get('graphics/text_window/1.png')).convert('RGBA')
    fp = frame.load()
    for y in range(frame.height):
        for x in range(frame.width):
            if Image.open(get('graphics/text_window/1.png')).getpixel((x, y)) == 0: fp[x, y] = (0, 0, 0, 0)
    frame.save(OUT / 'frame.png', optimize=True)
    std = pal_file('graphics/interface/std_menu.pal')

    # Party menu.
    bg = Image.open(get('graphics/party_menu/bg.png')); bt = tiles_of(bg); flat = [tuple(bg.getpalette()[i:i + 3]) for i in range(0, len(bg.getpalette()), 3)]
    pals = [flat[i * 16:i * 16 + 16] for i in range(len(flat) // 16)]
    def tilemap(path):
        raw = get(path).read_bytes(); return list(struct.unpack(f'<{len(raw) // 2}H', raw))
    party = Image.new('RGBA', (240, 160), (0, 0, 0, 255))
    for i, e in enumerate(tilemap('graphics/party_menu/bg.bin')[:32 * 20]):
        x, y = i % 32, i // 32
        if x < 30: put(party, bt[e & 0x3FF], x * 8, y * 8, pals[e >> 12], bool(e & 0x400), bool(e & 0x800), opaque0=True)
    def slot_pal(win_pal, ids1, ids2):
        p = list(pals[win_pal]) + [(0, 0, 0)] * 16
        for off, pid in zip((4, 5, 6), ids1): p[off] = flat[pid]
        for off, pid in zip((1, 7, 8), ids2): p[off] = flat[pid]
        return p
    def slot(path, w, h, pal):
        tm = list(get(path).read_bytes()); img = Image.new('RGBA', (w * 8, h * 8), (0, 0, 0, 0))
        for i in range(w * h): put(img, bt[tm[i]], (i % w) * 8, (i // w) * 8, pal)
        return img
    normal_ids, selected_ids = ((52, 53, 54), (49, 55, 56)), ((116, 117, 118), (97, 103, 104))
    wins = [(1, 3, 3)] + [(12, top, 4 + n) for n, top in enumerate((1, 4, 7, 10, 13))]
    for n, (x, y, wp) in enumerate(wins):
        img = slot('graphics/party_menu/slot_main.bin', 10, 7, slot_pal(wp, *normal_ids)) if n == 0 else slot('graphics/party_menu/slot_wide.bin', 18, 3, slot_pal(wp, *normal_ids))
        party.alpha_composite(img, (x * 8, y * 8))
    slot('graphics/party_menu/slot_main.bin', 10, 7, slot_pal(3, *selected_ids)).save(OUT / 'party-main-sel.png', optimize=True)
    slot('graphics/party_menu/slot_wide.bin', 18, 3, slot_pal(4, *selected_ids)).save(OUT / 'party-wide-sel.png', optimize=True)
    # The slot picked for SWITCH (PARTY_PAL_SWITCHING: sPartyBoxSelectedForActionPalIds1/2).
    switch_ids = ((100, 101, 102), (161, 167, 168))
    slot('graphics/party_menu/slot_main.bin', 10, 7, slot_pal(3, *switch_ids)).save(OUT / 'party-main-switch.png', optimize=True)
    slot('graphics/party_menu/slot_wide.bin', 18, 3, slot_pal(4, *switch_ids)).save(OUT / 'party-wide-switch.png', optimize=True)
    # Cancel is part of bg.bin at (23,17) 7x2; AnimatePartySlot swaps its palette 1 -> 2 when selected.
    bgmap = tilemap('graphics/party_menu/bg.bin')
    cancel = Image.new('RGBA', (56, 16), (0, 0, 0, 0))
    for ty in range(2):
        for tx in range(7):
            e = bgmap[(17 + ty) * 32 + 23 + tx]
            put(cancel, bt[e & 0x3FF], tx * 8, ty * 8, pals[2], bool(e & 0x400), bool(e & 0x800), opaque0=True)
    party.save(OUT / 'party.png', optimize=True)
    cancel.save(OUT / 'cancel-sel.png', optimize=True)
    pb = Image.open(get('graphics/party_menu/pokeball.png')); pbr = pb.convert('RGBA'); px = pbr.load(); pi = pb.load()
    for y in range(pb.height):
        for x in range(pb.width):
            if pi[x, y] == 0: px[x, y] = (0, 0, 0, 0)
    pbr.save(OUT / 'pokeball.png', optimize=True)
    for mon in PARTY:
        ic = Image.open(get(f'graphics/pokemon/{mon}/icon.png', EXPANSION)); r = ic.convert('RGBA'); px = r.load(); ii = ic.load()
        for y in range(ic.height):
            for x in range(ic.width):
                if ii[x, y] == 0: px[x, y] = (0, 0, 0, 0)
        r.save(OUT / f'icon-{mon}.png', optimize=True)

    # Bag.
    menu = Image.open(get('graphics/bag/menu.png')); mtiles = tiles_of(menu)
    bpal = pal_file('graphics/bag/menu_female.pal'); bpals = [bpal[i * 16:i * 16 + 16] for i in range(len(bpal) // 16)]
    bag = Image.new('RGBA', (240, 160), (0, 0, 0, 255))
    for i, e in enumerate(tilemap('graphics/bag/menu.bin')[:32 * 20]):
        x, y = i % 32, i // 32
        if x < 30 and (e & 0x3FF) < len(mtiles): put(bag, mtiles[e & 0x3FF], x * 8, y * 8, bpals[(e >> 12) % len(bpals)], bool(e & 0x400), bool(e & 0x800), opaque0=True)
    bag.save(OUT / 'bag.png', optimize=True)
    bs = Image.open(get('graphics/bag/bag_female.png')); bsp = pal_file('graphics/bag/bag.pal')
    sprite = Image.new('RGBA', bs.size, (0, 0, 0, 0)); sp = sprite.load(); si = bs.load()
    for y in range(bs.height):
        for x in range(bs.width):
            if si[x, y]: sp[x, y] = (*bsp[si[x, y]], 255)
    sprite.save(OUT / 'bag-sprite.png', optimize=True)  # frames: closed, items, key items, poke balls, TMs/HMs, berries
    table = get('src/data/item_icon_table.h').read_text(); gfx = get('src/data/graphics/items.h').read_text()
    path_of = dict(re.findall(r'const u32 (\w+)\[\] = INCGFX_U32\("([^"]+)\.png"', gfx))
    pal_of = dict(re.findall(r'const u32 (\w+)\[\] = INCGFX_U32\("([^"]+\.pal)"', gfx))
    icons = Image.new('RGBA', (24 * len(ITEMS), 24), (0, 0, 0, 0))
    for n, item in enumerate(ITEMS):
        icon, pal = re.search(rf'\[ITEM_{item}\w*\] = \{{(\w+), (\w+)\}}', table).groups()
        img = Image.open(get(path_of[icon] + '.png')); p = pal_file(pal_of[pal]); ii = img.load()
        for y in range(24):
            for x in range(24):
                if ii[x, y]: icons.putpixel((n * 24 + x, y), (*p[ii[x, y]], 255))
    icons.save(OUT / 'items.png', optimize=True)

    # Summary screen: the INFO and SKILLS pages (page_*.bin through tiles.png's palettes), each party member's
    # front sprite (shiny where the Adventure Record's one is) and type icons (expansion, which has Fairy).
    st = Image.open(get('graphics/summary_screen/tiles.png')); stt = tiles_of(st)
    sflat = [tuple(st.getpalette()[i:i + 3]) for i in range(0, len(st.getpalette()), 3)]
    spals = [sflat[i * 16:i * 16 + 16] for i in range(len(sflat) // 16)]
    # INFO is the bottom layer (bg3); SKILLS (bg2) is drawn over it with colour 0 transparent.
    pages = {}
    for page, base in (('info', True), ('skills', False)):
        img = Image.new('RGBA', (240, 160), (0, 0, 0, 255 if base else 0))
        for i, e in enumerate(tilemap(f'graphics/summary_screen/page_{page}.bin')[:32 * 20]):
            x, y = i % 32, i // 32
            if x < 30 and (e & 0x3FF) < len(stt): put(img, stt[e & 0x3FF], x * 8, y * 8, spals[(e >> 12) % len(spals)], bool(e & 0x400), bool(e & 0x800), opaque0=base)
        pages[page] = img
    pages['info'].save(OUT / 'summary-info.png', optimize=True)
    Image.alpha_composite(pages['info'], pages['skills']).save(OUT / 'summary-skills.png', optimize=True)
    for mon in PARTY:
        tree = 'front.png' if mon in ('ceruledge', 'fuecoco') else 'anim_front.png'
        fr = Image.open(get(f'graphics/pokemon/{mon}/{tree}', EXPANSION)); p = pal_file_from(f'graphics/pokemon/{mon}/{"shiny" if mon in SHINY else "normal"}.pal', EXPANSION)
        out = Image.new('RGBA', (64, 64), (0, 0, 0, 0)); fi = fr.load()
        for y in range(64):
            for x in range(64):
                if fi[x, y]: out.putpixel((x, y), (*p[fi[x, y]], 255))
        out.save(OUT / f'front-{mon}.png', optimize=True)
    for t in TYPES:
        ti = Image.open(get(f'graphics/types/{t}.png', EXPANSION)); r = ti.convert('RGBA'); px = r.load(); ii = ti.load()
        for y in range(ti.height):
            for x in range(ti.width):
                if ii[x, y] == 0: px[x, y] = (0, 0, 0, 0)
        r.save(OUT / f'type-{t}.png', optimize=True)

    # Following POKéMON: the expansion's overworld sheets (object_event_pic_tables_followers.h). Frames 0-1 face down,
    # 2-3 up, 4-5 left; right mirrors left unless the sheet has its own 6-7 (sAnimTable_Following_Asym).
    followers = {}
    for mon in PARTY:
        ow = Image.open(get(f'graphics/pokemon/{mon}/overworld.png', EXPANSION))
        pal = pal_file_from(f'graphics/pokemon/{mon}/overworld_{"shiny" if mon in SHINY else "normal"}.pal', EXPANSION)
        out = Image.new('RGBA', ow.size, (0, 0, 0, 0)); oi = ow.load()
        for y in range(ow.height):
            for x in range(ow.width):
                if oi[x, y]: out.putpixel((x, y), (*pal[oi[x, y]], 255))
        out.save(OUT / f'follow-{mon}.png', optimize=True)
        size = ow.height
        followers[mon] = dict(size=size, asym=ow.width // size >= 8)

    strip = Image.new('RGBA', (32 * len(RIBBONS), 32), (0, 0, 0, 0))
    for i, name in enumerate(RIBBONS):
        src = Image.open(get(f'{name}.png', SEREBII)).convert('RGBA')
        shrunk = src.resize((32, 32), Image.LANCZOS)
        alpha = shrunk.getchannel('A').point(lambda a: 255 if a >= 128 else 0)
        rgb = shrunk.convert('RGB').quantize(colors=15, method=Image.Quantize.MEDIANCUT).convert('RGB')
        icon = rgb.convert('RGBA'); icon.putalpha(alpha)
        strip.alpha_composite(icon, (i * 32, 0))
    strip.save(OUT / 'ribbons.png', optimize=True)

    DATA.write_text(json.dumps(dict(
        charmap=charmap, widths=dict(normal=normal, small=small, narrow=narrow), popups=popups, items=ITEMS, party=PARTY, types=TYPES, followers=followers, ribbons=RIBBONS,
        stdText=[std[2], std[3]], sources=sources), indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('ui ok', len(charmap), 'chars', len(ITEMS), 'items')


if __name__ == '__main__':
    main()
