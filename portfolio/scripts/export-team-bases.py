"""Red Rescue Team's 16 finished team bases (the Pokemon-shaped houses), decoded from pret/pmd-red map data
at the same pinned revision as the Friend Areas (scripts/rescue_scenery.py), with their native animation.

Run explicitly: python scripts/export-team-bases.py. It writes PNGs to public/team-bases/ and the manifest to
src/data/team-bases.json; both are committed, so the site never fetches third-party assets at runtime.
File sets come from pret/pmd-red src/map_files_table.c (MAP_FILE_ID_TEAM_BASE_<SPECIES>_FINAL).
Artwork remains owned by its original rights holders.
"""
import hashlib, json, sys, urllib.request
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rescue_scenery import BASE, REV, bpa_frames, decode, palettes  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('card_residents', Path(__file__).resolve().parent / 'export-card-residents.py')
card_residents = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(card_residents)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public/team-bases'
MANIFEST = ROOT / 'src/data/team-bases.json'
CACHE = Path(__file__).resolve().parent / '.cache/team-bases'
# species: (bpl, bpc, bma, bpa) — map_files_table.c, *_FINAL exteriors.
BASES = {
    'pikachu': ('B01P01C', 'B01P01Cc', 'B01P01Cm', 'B01P01C1'), 'meowth': ('B02P01C', 'B02P01Cc', 'B02P01Cm', 'B02P01C1'),
    'eevee': ('B03P01C', 'B03P01Cc', 'B03P01Cm', 'B03P01C1'), 'skitty': ('B04P01C', 'B04P01Cc', 'B04P01Cm', 'B04P01C1'),
    'squirtle': ('B05P01C', 'B05P01Cc', 'B05P01Cm', 'B05P01C1'), 'totodile': ('B06P01C', 'B06P01Cc', 'B06P01Cm', 'B06P01C1'),
    'mudkip': ('B07P01C', 'B07P01Cc', 'B07P01Cm', 'B07P01C1'), 'psyduck': ('B08P01C', 'B08P01Cc', 'B08P01Cm', 'B08P01C1'),
    'charmander': ('B09P01C', 'B09P01Cc', 'B09P01Cm', 'B09P01C1'), 'torchic': ('B10P01C', 'B10P01Cc', 'B10P01Cm', 'B10P01C1'),
    'cyndaquil': ('B11P01C', 'B11P01Cc', 'B11P01Cm', 'B11P01C1'), 'cubone': ('B12P01C', 'B12P01Cc', 'B12P01Cm', 'B12P01C1'),
    'machop': ('B13P01C', 'B13P01Cc', 'B13P01Cm', 'B13P01C1'), 'bulbasaur': ('B14P01C', 'B14P01Cc', 'B14P01Cm', 'B14P01C1'),
    'chikorita': ('B15P01C', 'B15P01Cc', 'B15P01Cm', 'B15P01C1'), 'treecko': ('B16P01C', 'B16P01Cc', 'B16P01Cm', 'B16P01C1'),
}


# National dex of each base's Pokemon, for its overworld sprite (SpriteCollab packs in public/friend-areas/sprites).
DEX = {'pikachu': 25, 'meowth': 52, 'eevee': 133, 'skitty': 300, 'squirtle': 7, 'totodile': 158, 'mudkip': 258, 'psyduck': 54,
       'charmander': 4, 'torchic': 255, 'cyndaquil': 155, 'cubone': 104, 'machop': 66, 'bulbasaur': 1, 'chikorita': 152, 'treecko': 252}
# The yard shown on the page, in map pixels (x, y, width, height), and the mailbox every layout shares.
CROP = (140, 56, 280, 276)
MAILBOX = (241, 246, 24, 40)


def fetch(name, sources):
    path = CACHE / name
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(BASE + name, timeout=60).read())
    raw = path.read_bytes()
    sources.append(dict(url=BASE + name, sha256=hashlib.sha256(raw).hexdigest()))
    return raw


def export(species, files):
    sources = []
    bpl, bpc, bma, bpa = (fetch(n + ext, sources) for n, ext in zip(files, ('.bpl', '.bpc', '.bma', '.bpa')))
    durations, frames = bpa_frames(bpa)
    base, cycles = palettes(bpl)
    for bank, _, pal_frames in cycles:
        base[bank] = pal_frames[0]  # the native player loads the first palette frame on its first update

    def render(indices, pals):
        flat = [c for bank in pals for c in bank]
        return Image.frombytes('RGBA', indices.size, bytes(v for i in indices.tobytes() for v in flat[i]))

    first = decode(bpc, bma, frames[0])
    render(first, base).save(OUT / f'{species}.png', optimize=True)
    layers = []
    # Animated tiles: every BPA frame, cropped to the pixels those tiles draw.
    mask = decode(bpc, bma, frames[0], extra_only=True).point(lambda v: 255 if v else 0).convert('L')
    box = mask.getbbox()
    if box and len(frames) > 1:
        x, y, right, bottom = box
        w, h = right - x, bottom - y
        strip = Image.new('RGBA', (w * len(frames), h))
        for f, tiles in enumerate(frames):
            im = render(decode(bpc, bma, tiles), base).crop(box)
            im.putalpha(mask.crop(box))
            strip.paste(im, (f * w, 0))
        src = f'{species}-tiles.png'
        strip.save(OUT / src, optimize=True)
        layers.append(dict(src=f'/team-bases/{src}', x=x, y=y, w=w, h=h, frames=len(frames), durations=durations))
    # Palette cycles (water, lights), as the Friend Areas play them.
    for bank, ticks, pal_frames in cycles:
        pmask = Image.frombytes('L', first.size, bytes(255 if i // 16 == bank and i % 16 else 0 for i in first.tobytes()))
        pbox = pmask.getbbox()
        if not pbox or len(pal_frames) < 2:
            continue
        x, y, right, bottom = pbox
        w, h = right - x, bottom - y
        strip = Image.new('RGBA', (w * len(pal_frames), h))
        for f, pal in enumerate(pal_frames):
            pals = base.copy(); pals[bank] = pal
            im = render(first, pals).crop(pbox); im.putalpha(pmask.crop(pbox)); strip.paste(im, (f * w, 0))
        src = f'{species}-palette-{bank}.png'
        strip.save(OUT / src, optimize=True)
        layers.append(dict(src=f'/team-bases/{src}', x=x, y=y, w=w, h=h, frames=len(pal_frames), durations=[ticks] * len(pal_frames)))
    return dict(background=f'/team-bases/{species}.png', size=list(first.size), layers=layers, sources=sources)


def main():
    OUT.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    bases = {}
    for species, files in BASES.items():
        bases[species] = export(species, files)
        print(species, bases[species]['size'], [(l['frames'], l['w'], l['h']) for l in bases[species]['layers']], flush=True)
    sprites = {}
    for species, dex in DEX.items():
        folder = card_residents.SPRITES / str(dex)
        if not (folder / 'AnimData.xml').exists():  # Eevee: the Transform Forest pack (public/overworld)
            folder = ROOT / 'public/overworld' / species
        sprites[species] = {name: card_residents.animation(folder, name) for name in ('Idle', 'Walk', 'Sleep')}
    MANIFEST.write_text(json.dumps(dict(sourceRevision=REV, animation='BPA tile frames and BPL palette cycles at native durations (60 ticks/s).',
                                        crop=CROP, mailbox=MAILBOX, bases=bases, sprites=sprites), indent=1) + '\n')


if __name__ == '__main__':
    main()
