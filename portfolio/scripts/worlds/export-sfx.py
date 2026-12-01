"""Pokémon Emerald sound effects and Pokémon cries for the 3DS's Sapphire cartridge.

Sound effects: at the pinned pokeemerald revision the SEs are no longer hand-written .s files; like the music they
are MIDI files in sound/songs/midi/ (se_*.mid) converted by mid2agb with options from midi.cfg (voicegroup
_rs_sfx_1/_rs_sfx_2/_frlg_sfx, mvl, priority, reverb 50). So they go through export-music.py's m4a engine unchanged
(imported, not copied); only the render loop differs: SEs have no loop markers, so a song is rendered until every
track is past its last event, every channel has stopped and the reverb ring has drained.

All SEs share ONE gain (the loudest SE peaks at about -1 dBFS), so their loudness relative to each other is the
game's. Leading/trailing silence (below -60 dBFS) is trimmed, with a 10 ms fade at the cut.

Cries: one per species folder name in src/data/rustboro.json "mons", resolved the way pokeemerald-expansion does:
species_info's .cryId (CRY_*, following base-name aliases like SPECIES_AEGISLASH = SPECIES_AEGISLASH_SHIELD and
species-info macros) -> sound/cry_tables.inc entry (cry Cry_*) -> direct_sound_data.inc (.incbin cries/<file>.bin).
The sample is pokeemerald's own cries/<file>.wav where Emerald has that cry (the 388 Gen 1-3 cries: decoded from the
ROM, so they re-encode to it almost exactly; the expansion's copies of these are a different, noisier source), else
the expansion's. Each sample goes through what the build and PlayCry do to it:
  - wav2agb -b -c -l 1 --no-pad (audio_rules.mk): lossy 4-bit DPCM, 64-sample blocks, lookahead 1;
  - PlayCryInternal(CRY_MODE_NORMAL) with CRY_VOLUME 120: pitch 15360 -> TIE Cn3 with TUNE C_V (the sample's own
    rate), velocity 127, VOL 120, pan centre, release 0, length 210 -> xWAIT 210 ticks at the default tempo
    (150 -> one tick per frame), i.e. a hard cut after 210 frames (~3.52 s);
  - the m4a mixer (13379 Hz, 5 DS channels, master volume 12) with reverb 50, the global reverb every Emerald song
    sets (midi.cfg -R50), so cries are heard with it in game.
Cries are encoded mono and share the SEs' gain unless that would clip (then one common, lower cry gain is used).

Run explicitly: python scripts/worlds/export-sfx.py [--wav DIR]
"""
import argparse, hashlib, importlib.util, json, re, sys, urllib.request
from pathlib import Path
import numpy as np
import lameenc
from scipy.signal import lfilter, resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                 # export-music.py imports its helpers (gb_music, ds_music) from here
_spec = importlib.util.spec_from_file_location('export_music', HERE / 'export-music.py')
m4a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m4a)                 # module-level only: fetches the engine tables, does not render music

PORTFOLIO = m4a.PORTFOLIO
SFX_OUT = PORTFOLIO / 'public/rustboro/sfx'
CRY_OUT = PORTFOLIO / 'public/rustboro/cries'
DATA = PORTFOLIO / 'src/data/sfx.json'
MONS = PORTFOLIO / 'src/data/rustboro.json'
CACHE = m4a.CACHE
EXPANSION_REV = 'f878591dfb6ae73b1da1eee27115a0461a5c8ffa'
EXPANSION = f'https://raw.githubusercontent.com/rh-hideout/pokeemerald-expansion/{EXPANSION_REV}/'
RATE = m4a.RATE
PEAK = 0.89
SILENCE = 10 ** (-60 / 20)
FADE = 0.010
CRY_RATE, CRY_KBPS = 24000, 40
CRY_LENGTH, CRY_VOLUME, CRY_VELOCITY, CRY_REVERB = 210, 120, 127, 50
REVERB_TAIL_LIMIT = 10.0                      # seconds; safety cap on a render

# game name -> (song, [(emerald path, function, text that must appear in that function)])
# The checks run against the pinned sources on every export, so this table cannot silently drift.
SE = {
    'select': ('se_select', [('src/menu.c', 'Menu_ProcessInput', 'PlaySE(SE_SELECT)'),
                             ('src/start_menu.c', 'HandleStartMenuInput', 'PlaySE(SE_SELECT)'),
                             ('src/text.c', 'TextPrinterWaitWithDownArrow', 'PlaySE(SE_SELECT)')]),
    'win_open': ('se_win_open', [('src/field_control_avatar.c', 'ProcessPlayerFieldInput', 'PlaySE(SE_WIN_OPEN)')]),
    'door': ('se_door', [('src/field_door.c', 'GetDoorSoundEffect', 'return SE_DOOR'),
                         ('src/field_screen_effect.c', 'Task_DoDoorWarp', 'PlaySE(GetDoorSoundEffect'),
                         ('src/scrcmd.c', 'ScrCmd_opendoor', 'PlaySE(GetDoorSoundEffect')]),
    'exit': ('se_exit', [('src/field_screen_effect.c', 'DoWarp', 'PlaySE(SE_EXIT)')]),
    'wall_hit': ('se_wall_hit', [('src/field_player_avatar.c', 'PlayCollisionSoundIfNotFacingWarp', 'PlaySE(SE_WALL_HIT)')]),
    'warp_in': ('se_warp_in', [('src/field_screen_effect.c', 'DoTeleportTileWarp', 'PlaySE(SE_WARP_IN)'),
                               ('src/field_effect.c', 'TeleportWarpOutFieldEffect_SpinGround', 'PlaySE(SE_WARP_IN)'),
                               ('src/field_effect.c', 'TeleportWarpInFieldEffect_Init', 'PlaySE(SE_WARP_IN)')]),
    'warp_out': ('se_warp_out', [('src/field_screen_effect.c', 'FieldCB_SpinEnterWarp', 'PlaySE(SE_WARP_OUT)')]),
    'surf': ('se_m_surf', [('data/battle_anim_scripts.s', 'Move_SURF', 'SE_M_SURF')]),
    'ball_open': ('se_ball_open', [('src/battle_anim_throw.c', 'AnimateBallOpenParticles', 'PlaySE(SE_BALL_OPEN)'),
                                   ('src/pokeball.c', 'SpriteCB_ReleaseMonFromBall', 'AnimateBallOpenParticles(')]),
    'pin': ('se_pin', [('data/maps/RustboroCity/scripts.inc', None, 'playse SE_PIN\n\tapplywaitmovement LOCALID_RUSTBORO_SCIENTIST, Common_Movement_ExclamationMark'),
                       ('src/pokedex.c', 'Task_HandlePokedexInput', 'PlaySE(SE_PIN)')]),
    'save': ('se_save', [('src/start_menu.c', 'SaveSuccessCallback', 'PlaySE(SE_SAVE)')]),
    'success': ('se_success', [('src/pokedex.c', 'Task_WaitAndCompleteSearch', 'PlaySE(SE_SUCCESS)'),
                               ('src/contest.c', 'DoJudgeSpeechBubble', 'PlaySE(SE_SUCCESS)')]),
    'ding_dong': ('se_ding_dong', [('src/field_specials.c', 'Task_MoveElevator', 'PlaySE(SE_DING_DONG)')]),
    'boo': ('se_boo', [('src/start_menu.c', 'SaveErrorCallback', 'PlaySE(SE_BOO)')]),
    'ledge': ('se_ledge', [('src/field_player_avatar.c', 'PlayerJumpLedge', 'PlaySE(SE_LEDGE)')]),
    # Emerald's bag plays SE_SELECT when the pocket changes; SE_RG_BAG_POCKET is FRLG's (in Emerald's song table
    # but never played by Emerald code). Both are exported: bag_pocket = what Emerald does.
    'bag_pocket': ('se_select', [('src/item_menu.c', 'GetSwitchBagPocketDirection', 'PlaySE(SE_SELECT)')]),
    'rg_bag_pocket': ('se_rg_bag_pocket', []),
    # Catching a wild Pokémon (battle_anim_throw.c)
    'ball_throw': ('se_ball_throw', [('src/battle_anim_throw.c', 'AnimTask_ThrowBall_StandingTrainer_Step', 'PlaySE12WithPanning(SE_BALL_THROW')]),
    'ball_trade': ('se_ball_trade', [('src/battle_anim_throw.c', 'SpriteCB_Ball_MonShrink_Step', 'PlaySE(SE_BALL_TRADE)')]),
    'ball_bounce_1': ('se_ball_bounce_1', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Bounce_Step', 'PlaySE(SE_BALL_BOUNCE_1)')]),
    'ball_bounce_2': ('se_ball_bounce_2', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Bounce_Step', 'PlaySE(SE_BALL_BOUNCE_2)')]),
    'ball_bounce_3': ('se_ball_bounce_3', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Bounce_Step', 'PlaySE(SE_BALL_BOUNCE_3)')]),
    'ball_bounce_4': ('se_ball_bounce_4', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Bounce_Step', 'PlaySE(SE_BALL_BOUNCE_4)')]),
    'ball_wobble': ('se_ball', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Wobble_Step', 'PlaySE(SE_BALL)')]),
    'ball_click': ('se_rg_ball_click', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Capture_Step', 'PlaySE(SE_RG_BALL_CLICK)')]),
    'caught': ('mus_rg_caught_intro', [('src/battle_anim_throw.c', 'SpriteCB_Ball_Capture_Step', 'PlaySE(MUS_RG_CAUGHT_INTRO)')]),
    'effective': ('se_effective', [('src/battle_script_commands.c', 'Cmd_effectivenesssound', 'SE_EFFECTIVE')]),
    'shiny': ('se_shiny', [('src/battle_anim_throw.c', 'Task_ShinyStars', 'PlaySE12WithPanning(SE_SHINY')]),
}
OWN_GAIN = {'mus_rg_caught_intro', 'se_effective'}
NOTES = {
    'select': 'menu cursor move / confirm, Start menu cursor, advancing dialog (A on the down arrow)',
    'win_open': 'Start button opens the Start menu',
    'door': 'entering through a door (normal doors; sliding doors use SE_SLIDING_DOOR)',
    'exit': 'warping out of a building via an exit mat/stairs (DoWarp)',
    'wall_hit': 'bumping into a wall/obstacle',
    'warp_in': 'Teleport / stepping onto a warp tile',
    'warp_out': 'arriving from a warp tile',
    'surf': 'battle move Surf; field Surf plays the mon\'s cry and MUS_SURF (src/field_effect.c:FldEff_UseSurf)',
    'ball_open': 'a Pokémon coming out of its ball (send-out)',
    'pin': '"!" notice before an exclamation emote in event scripts; Pokédex',
    'save': 'game saved',
    'success': 'Pokédex search done, contest judge',
    'ding_dong': 'elevator arrives',
    'boo': 'save failed / error',
    'ledge': 'jumping a ledge',
    'bag_pocket': 'bag pocket switch (Emerald uses SE_SELECT)',
    'rg_bag_pocket': 'FRLG bag pocket switch; unused by Emerald code',
    'ball_throw': 'throwing a Poke Ball',
    'ball_trade': 'the Pokemon being drawn into the ball',
    'ball_bounce_1': 'first bounce of the ball on landing',
    'ball_bounce_2': 'second bounce',
    'ball_bounce_3': 'third bounce',
    'ball_bounce_4': 'fourth bounce',
    'ball_wobble': 'each shake of the ball',
    'ball_click': 'the ball clicking shut on a capture',
    'caught': 'the capture jingle (played as a sound effect after the click)',
    'effective': 'a move hitting for normal damage',
    'shiny': 'the sparkle when a shiny Pokemon appears in battle',
}
exp_sources = {}                              # expansion files: path -> sha256


def get_exp(path):
    local = CACHE / 'expansion' / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(urllib.request.urlopen(EXPANSION + path, timeout=60).read())
    raw = local.read_bytes()
    exp_sources.setdefault(path, hashlib.sha256(raw).hexdigest())
    return local


def exp_text(path):
    return get_exp(path).read_text(encoding='utf-8')


# ---------------------------------------------------------------- rendering

def run(eng, reverb, last_tick):
    """export-music's Engine.render loop without loop handling: until the sequence is over, every channel has stopped
    and the reverb ring is silent. Returns DirectSound (frames*224 at 13379 Hz, L/R) and CGB (L/R at RATE)."""
    ring_l, ring_r = np.zeros((m4a.DMA_PERIOD, m4a.PCM_PER_FRAME)), np.zeros((m4a.DMA_PERIOD, m4a.PCM_PER_FRAME))
    ds, cgb = [], []
    f = 0
    while True:
        eng.frame = f
        eng.tempo_c += eng.tempo_i
        while eng.tempo_c >= 150:
            eng.tick()
            eng.tempo_c -= 150
        eng.cgb_frame()
        ds.append(eng.render_ds(ring_l, ring_r, f))
        a, b = round(f * m4a.FRAME * RATE), round((f + 1) * m4a.FRAME * RATE)
        chunk = np.zeros((2, b - a))
        eng.render_cgb(chunk, 0, b - a)
        cgb.append(chunk)
        f += 1
        done = eng.pos > last_tick and not any(c.flags for c in eng.ds + eng.cgb)
        if done and (not reverb or not (ring_l.any() or ring_r.any())):
            break
        if f * m4a.FRAME > REVERB_TAIL_LIMIT:
            break
    ds = np.array(ds)
    return np.stack([ds[:, 0, :].reshape(-1), ds[:, 1, :].reshape(-1)]) / 128.0, np.concatenate(cgb, axis=1)


def dc_block(x, rate):
    a = 1.0 - 2 * np.pi * 20 / rate                # export-music's output coupling high-pass
    return lfilter([1.0, -1.0], [1.0, -a], x, axis=-1)


def zoh(ds, n_out, rate):
    idx = np.minimum((np.arange(n_out) * m4a.PCM_FREQ / rate).astype(np.int64), ds.shape[-1] - 1)
    return ds[..., idx]


def render_se(song, cfg):
    eng = m4a.Engine(song, cfg[song])
    eng.loop = [-1, -1]                            # SEs have no "[" "]" markers
    last = max(t for tr in eng.tracks for t in tr.events)
    ds, cgb = run(eng, eng.reverb, last)
    n = max(cgb.shape[1], round(ds.shape[1] * RATE / m4a.PCM_FREQ))
    cgb = np.pad(cgb, ((0, 0), (0, n - cgb.shape[1])))
    return dc_block(cgb + zoh(ds, n, RATE), RATE), eng


def trim(x, rate):
    """Cut leading and trailing silence; short fade at the tail."""
    loud = np.flatnonzero(np.abs(x).max(0) > SILENCE)
    if not len(loud):
        return x[:, :0]
    a = max(0, loud[0] - round(0.002 * rate))
    b = min(x.shape[1], loud[-1] + 1 + round(FADE * rate))
    x = x[:, a:b].copy()
    k = min(round(FADE * rate), x.shape[1])
    x[:, x.shape[1] - k:] *= np.linspace(1, 0, k)
    return x


def encode(x, rate, kbps, path):
    """x: (channels, n) floats; mono when the channels agree."""
    if x.shape[0] == 2 and np.abs(x[0] - x[1]).max() < 1e-6:
        x = x[:1]
    pcm = (np.clip(x, -1, 1) * 32767).round().astype('<i2').T.copy()
    enc = lameenc.Encoder()
    enc.set_bit_rate(kbps)
    enc.set_in_sample_rate(rate)
    enc.set_channels(x.shape[0])
    enc.set_quality(2)
    data = bytes(enc.encode(pcm.tobytes()) + enc.flush())
    path.write_bytes(data)
    return len(data), x.shape[0]


def function_body(src, name):
    """The text of C function `name` (definition at column 0 up to the closing brace at column 0), or an asm label's
    block (up to the next label)."""
    m = re.search(r'^(?:[\w \*]+?\b)?' + re.escape(name) + r'\s*\([^;{]*\)\s*\n\{', src, re.M)
    if m:
        end = re.search(r'^\}', src[m.end():], re.M)
        return src[m.start():m.end() + end.end()]
    m = re.search(r'^' + re.escape(name) + r':', src, re.M)
    if m:
        nxt = re.search(r'^\w+:', src[m.end():], re.M)
        return src[m.start():m.end() + (nxt.start() if nxt else len(src) - m.end())]
    return None


def verify_usage():
    usage = {}
    for name, (song, refs) in SE.items():
        where = []
        for path, fn, needle in refs:
            src = m4a.text(path)
            body = src if fn is None else function_body(src, fn)
            if body is None or needle not in body:
                raise SystemExit(f'usage check failed: {name}: {needle!r} not in {path}:{fn}')
            where.append(f'{path}:{fn}' if fn else path)
        usage[name] = f'{song.upper()}: {NOTES[name]}' + (f' ({"; ".join(where)})' if where else '')
    return usage


# ---------------------------------------------------------------- cries

DPCM = np.array([0, 1, 4, 9, 16, 25, 36, 49, -64, -49, -36, -25, -16, -9, -4, -1])


def _dpcm_table():
    """best[prev + 128, target + 128] = decoded level wav2agb picks with lookahead 1: the in-range level of least
    squared error, lowest table index on ties."""
    prev = np.arange(-128, 128)[:, None, None]
    target = np.arange(-128, 128)[None, :, None]
    lvl = prev + DPCM[None, None, :]
    err = np.where((lvl >= -128) & (lvl <= 127), (target - lvl) ** 2, 1 << 30)
    best = np.argmin(err, axis=2)                  # argmin returns the first minimum -> lowest index
    return (np.arange(-128, 128)[:, None] + DPCM[best]).astype(np.int16)


DPCM_BEST_ROWS = _dpcm_table().tolist()


def dpcm(pcm):
    """wav2agb -c -l 1 --no-pad, encoded then decoded: what the GBA plays."""
    src = (pcm.astype(np.int64) + 128).tolist()
    out = [0] * len(src)
    best = DPCM_BEST_ROWS
    for i in range(0, len(src), 64):
        s = src[i] - 128
        out[i] = s
        for j in range(i + 1, min(i + 64, len(src))):
            s = best[s + 128][src[j]]
            out[j] = s
    return np.array(out, np.float32)


def cry_files(species_names):
    """species folder name -> (cry wav basename, CRY_ id), resolved through the expansion's tables."""
    gen = '\n'.join(exp_text(f'src/data/pokemon/species_info/gen_{g}_families.h') for g in range(1, 10))
    blocks = {m.group(1): m.start() for m in re.finditer(r'^\s*\[SPECIES_(\w+)\]\s*=', gen, re.M)}
    starts = sorted(blocks.values())
    sym_file = dict(re.findall(r'(Cry_\w+)::\s*(?:\.if[^\n]*\n\s*)?\.incbin\s+"sound/direct_sound_samples/cries/([^"]+)\.bin"',
                               exp_text('sound/direct_sound_data.inc')))
    table = re.findall(r'^\s*cry(?:_reverse|_uncomp|_reverse_uncomp)?\s+(Cry_\w+)', exp_text('sound/cry_tables.inc'), re.M)
    norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
    by_norm = {norm(s.removeprefix('Cry_')): s for s in table}
    assert len(by_norm) == len(set(table)), 'ambiguous cry symbols'
    # SPECIES_AEGISLASH = SPECIES_AEGISLASH_SHIELD, ...: a base name that is an alias of its default form
    alias = dict(re.findall(r'^\s*SPECIES_(\w+)\s*=\s*SPECIES_(\w+)\s*,', exp_text('include/constants/species.h'), re.M))
    macros = {m.group(1): m.group(0) for m in re.finditer(r'^#define\s+(\w+).*?(?<!\\)\n', gen, re.M | re.S)}
    out, missing = {}, []
    for name in species_names:
        key = name.upper()
        while key in alias:
            key = alias[key]
        if key not in blocks:
            missing.append((name, 'no SPECIES_' + key))
            continue
        a = blocks[key]
        b = next((s for s in starts if s > a), len(gen))
        body = gen[a:b]
        seen = set()
        while '.cryId' not in body:
            # [SPECIES_UNOWN] = UNOWN_MISC_INFO(A, ...): the field is in a #define (possibly one that uses another)
            used = [w for w in re.findall(r'\b[A-Z][A-Z0-9_]+\b', body) if w in macros and w not in seen]
            if not used:
                break
            seen.update(used)
            body = ''.join(macros[w] for w in used)
        m = re.search(r'\.cryId\s*=\s*(CRY_\w+)', body)
        if not m:
            missing.append((name, 'no .cryId'))
            continue
        sym = by_norm.get(norm(m.group(1).removeprefix('CRY_')))
        if sym is None or sym not in sym_file:
            missing.append((name, f'{m.group(1)}: no cry table entry'))
            continue
        out[name] = (sym_file[sym], m.group(1))
    return out, missing


class _CryEngine(m4a.Engine):
    """gPokemonCrySong as PlayCryInternal(CRY_MODE_NORMAL) sets it up, on export-music's engine."""
    def __init__(self, wave):
        self.name, self.mvl, self.reverb, self.priority = 'cry', 127, CRY_REVERB, 0
        tone = dict(kind='ds', type=0, key=60, pan=0, pan_sweep=0, wave=wave, adsr=(255, 0, 255, 0))
        self.group = (0, [tone])
        # VOICE 0, VOL 120, PAN C_V (default), TIE Cn3 v127, xWAIT 210, EOT -> a note gated after 210 ticks
        self.tracks = [m4a.Track(0, {0: [(0x22, 7, CRY_VOLUME, 0), (0x21, 0, 0, 0), (0x40 + 60, 60, CRY_VELOCITY, CRY_LENGTH)]})]
        self.tempo_map, self.loop, self.midi_notes = {}, [-1, -1], 1
        self.ds = [m4a.DSChan() for _ in range(m4a.MAX_DS)]
        self.cgb = [m4a.CGBChan(n) for n in range(1, 5)]
        self.tempo_d = self.tempo_i = 150             # MPlayStart default: one tick per frame
        self.tempo_c = self.c15 = self.pos = self.frame = self.wraps = 0
        self.stats = dict(dropped=0, cut=0, notes_pass1=0)
        self.loop_start_frame = self.loop_end_frame = self.saved_tempo_c = None


def render_cry(path):
    w = m4a.read_wav(path)
    pcm = dpcm(w['pcm'])
    wave = dict(pcm=pcm, freq=w['freq'], loop=False, ls=0, size=len(pcm))
    ds, _ = run(_CryEngine(wave), CRY_REVERB, CRY_LENGTH)
    mono = ds[0]                                   # centre pan: L == R
    up = zoh(mono, round(len(mono) * 48000 / m4a.PCM_FREQ), 48000)   # DAC hold, then band-limit to 24 kHz
    out = resample_poly(up, CRY_RATE, 48000)
    return dc_block(out, CRY_RATE)[None, :].astype(np.float64), len(w['pcm']) / (w['freq'] / 1024)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wav', type=Path, help='also write the (gain-applied) SE renders here')
    args = ap.parse_args()
    usage = verify_usage()
    cfg = m4a.midi_cfg()

    # SEs
    SFX_OUT.mkdir(parents=True, exist_ok=True)
    renders = {}
    for song in dict.fromkeys(s for s, _ in SE.values()):
        x, eng = render_se(song, cfg)
        renders[song] = (x, eng)
    # Sounds added for battles after the field set was published: the capture fanfare (music played through the SE
    # player) and SE_EFFECTIVE peak above every field SE, so letting them set the shared gain would re-encode every
    # SE and cry. They get their own clip-safe gain instead (same as the shared one unless that would clip).
    raw_peak = max(float(np.abs(x).max()) for song, (x, _) in renders.items() if song not in OWN_GAIN)
    gain = PEAK / raw_peak
    files, total = {}, 0
    for song, (x, eng) in renders.items():
        y = trim(x * (min(gain, PEAK / float(np.abs(x).max())) if song in OWN_GAIN else gain), RATE)
        kbps = 64 if np.abs(y[0] - y[1]).max() < 1e-6 else 96
        size, ch = encode(y, RATE, kbps, SFX_OUT / f'{song}.mp3')
        total += size
        if args.wav:
            args.wav.mkdir(parents=True, exist_ok=True)
            m4a.write_wav(y if y.shape[0] == 2 else np.repeat(y, 2, 0), args.wav / f'{song}.wav')
        files[song] = f'/rustboro/sfx/{song}.mp3'
        o = cfg[song]
        print(f'{song}: G{o["G"]} V{o.get("V", 127)} P{o.get("P", 0)} R{o.get("R", 0)}; {len(eng.tracks)} tracks, '
              f'{y.shape[1] / RATE:.3f}s, peak {np.abs(y).max():.3f} ({20 * np.log10(np.abs(y).max()):.1f} dBFS), '
              f'{"stereo" if ch == 2 else "mono"} {kbps} kbps, {size / 1024:.1f} KiB')
    print(f'SE gain {gain:.3f} (raw peak {raw_peak:.3f}); {len(files)} files, {total / 1024:.0f} KiB')

    # cries
    mons = list(json.loads(MONS.read_text(encoding='utf-8'))['mons'])
    resolved, missing = cry_files(mons)
    # The expansion's .wav for the 388 Emerald cries are not Emerald's: pokeemerald's own (decoded from the ROM; they
    # re-encode to it almost exactly) correlate ~0.97 with them but differ. Use pokeemerald's where it has the cry.
    emerald_cries = set(re.findall(r'\.incbin\s+"sound/direct_sound_samples/cries/(\w+)\.bin"', m4a.text('sound/direct_sound_data.inc')))
    CRY_OUT.mkdir(parents=True, exist_ok=True)
    cry_renders, native = {}, {}
    for i, wav in enumerate(sorted({w for w, _ in resolved.values()})):
        path = f'sound/direct_sound_samples/cries/{wav}.wav'
        src = m4a.get(m4a.EMERALD, path) if wav in emerald_cries else get_exp(path)
        cry_renders[wav], native[wav] = render_cry(src)
        if i % 100 == 0:
            print(f'  cries rendered: {i}')
    cry_peak = max(float(np.abs(x).max()) for x in cry_renders.values())
    cry_gain = min(gain, PEAK / cry_peak)
    sizes, durs, cut = {}, {}, []
    for wav, x in cry_renders.items():
        y = trim(x * cry_gain, CRY_RATE)
        sizes[wav], _ = encode(y, CRY_RATE, CRY_KBPS, CRY_OUT / f'{wav}.mp3')
        durs[wav] = y.shape[1] / CRY_RATE
        if native[wav] > CRY_LENGTH * m4a.FRAME:
            cut.append(wav)
    for stale in CRY_OUT.glob('*.mp3'):
        if stale.stem not in cry_renders:
            stale.unlink()
    cries = {name: f'/rustboro/cries/{wav}.mp3' for name, (wav, _) in sorted(resolved.items())}
    shared = {n: w for n, (w, _) in resolved.items() if w != n}
    big = max(sizes.values())
    print(f'cries: {len(cries)}/{len(mons)} species, {len(cry_renders)} files '
          f'({len(emerald_cries & set(cry_renders))} pokeemerald samples, {len(set(cry_renders) - emerald_cries)} expansion), {sum(sizes.values()) / 1048576:.2f} MiB, '
          f'largest {big / 1024:.1f} KiB ({max(sizes, key=sizes.get)}), durations {min(durs.values()):.2f}-{max(durs.values()):.2f}s, '
          f'cry gain {cry_gain:.3f} (raw peak {cry_peak:.3f}); cut at {CRY_LENGTH} frames: {cut}')
    if shared:
        print('species using another file:', shared)
    if missing:
        print('MISSING:', missing)

    # url + sha256 of every input, grouped by repository revision: [{base, files: {path: sha256}}]
    groups = {m4a.EMERALD: {}}
    for s in m4a.sources:
        base = next((b for b in groups if s['url'].startswith(b)), None) or s['url'].rsplit('/', 1)[0] + '/'
        groups.setdefault(base, {})[s['url'][len(base):]] = s['sha256']
    groups[EXPANSION] = exp_sources
    sources = [dict(base=b, files=dict(sorted(f.items()))) for b, f in groups.items() if f]
    se = {name: files[song] for name, (song, _) in SE.items()}
    # The game imports sfx.json, so it holds only what it reads; the ~1,100 source records sit beside the audio.
    DATA.write_text(json.dumps(dict(se=se, seUsage=usage, cries=cries, sources='/rustboro/sfx/sources.json'), indent=1) + '\n', encoding='utf-8')
    (PORTFOLIO / 'public/rustboro/sfx/sources.json').write_text(json.dumps(sources, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
