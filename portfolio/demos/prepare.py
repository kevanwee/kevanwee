"""Prepare local assets; does not install tools or modify public preview videos."""
from pathlib import Path
import argparse, shutil
parser = argparse.ArgumentParser()
parser.add_argument('--brag-skill', type=Path, required=True)
parser.add_argument('--gsap', type=Path, required=True, help='Path to gsap.min.js')
args = parser.parse_args()
root = Path(__file__).resolve().parent
repo = root.parents[1]
# Supply the already-published local font files used by this authoring package.
for slug in ['lq-plugins', 'bart', 'sal-citation', 'scrum-skill']:
    assets = root / slug / 'assets'
    (assets / 'music').mkdir(parents=True, exist_ok=True)
    (assets / 'fonts').mkdir(exist_ok=True)
    shutil.copyfile(args.gsap, assets / 'gsap.min.js')
    for font in ['inter', 'playfair']:
        shutil.copyfile(root / 'fonts' / (font + '.woff2'), assets / 'fonts' / (font + '.woff2'))
    track = 'happy-beats-business-moves-vol-12-by-ende-dot-app.mp3'
    shutil.copyfile(args.brag_skill / 'assets/music' / track, assets / 'music' / track)
    shutil.copyfile(args.brag_skill / 'assets/sfx/ui/click1.ogg', assets / 'click.ogg')
    if slug == 'bart':
        for filename, original in [('bart-scan.png', 'image5.png'), ('bart-results.png', 'image3.png')]:
            shutil.copyfile(repo / 'portfolio/public/projects/bart' / original, assets / filename)
    if slug == 'sal-citation':
        shutil.copyfile(root / 'fixtures/sal-flow.mp4', assets / 'flow.mp4')
        shutil.copyfile(root / 'fixtures/sal-final.png', assets / 'sal-final.png')
    if slug == 'scrum-skill':
        for filename in ['checked-first.png', 'checked-again.png', 'records-page-burndown.png']:
            shutil.copyfile(root / slug / 'evidence' / filename, assets / filename)
# The Word and Excel demos are silent and use pictures of the tools' own files.
for slug in ['word-redline', 'tabular-review']:
    assets = root / slug / 'assets'
    (assets / 'fonts').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.gsap, assets / 'gsap.min.js')
    for font in ['inter', 'playfair']:
        shutil.copyfile(root / 'fonts' / (font + '.woff2'), assets / 'fonts' / (font + '.woff2'))
    for picture in (root / slug / 'evidence').glob('*.png'):
        shutil.copyfile(picture, assets / picture.name)
print('Prepared six compositions. Install/run Hyperframes 0.8.186 (0.10.81 for word-redline and tabular-review) with FFmpeg and FFprobe on PATH.')
