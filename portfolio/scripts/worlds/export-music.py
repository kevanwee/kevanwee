"""Rustboro background music for the 3DS's Sapphire cartridge (components/console/RustboroGame.tsx).

Renders the songs that pokeemerald's Rustboro City maps play (each map.json's "music") from the decomp's own
sources at a pinned revision: the MIDI files and their mid2agb options (sound/songs/midi/midi.cfg), the voicegroups
(including keysplit instruments and the drumset), the DirectSound .wav samples (base pitch and loop points from
their smpl/agbp/agbl chunks, as wav2agb reads them) and the programmable-wave .pcm samples.

The renderer is an offline reimplementation of the GBA m4a (MP2K) engine as pokeemerald configures it
(src/m4a.c, src/m4a_1.s, src/m4a_tables.c): 59.7275 Hz frames, the 150-per-frame tempo accumulator at 24 ticks per
quarter note, Emerald's 13379 Hz / 5-channel DirectSound mixer (linear interpolation, master volume 12, the song's
reverb from the 7-frame PCM ring), the channel-stealing rules, the per-frame DirectSound ADSR and the CGB (PSG)
software envelope with its 15-frame catch-up step, square/programmable-wave/noise PSG channels with the GBA's
frequency tables and hard L/R/centre panning, track volume/pan/bend/bend-range/tune, the tick-rate LFO
(MOD/LFOS/LFODL/MODT) and pseudo-echo (xIECV/xIECL). mid2agb's conversion is mirrored too: 24 ticks per beat,
velocity LUT, VOL*mvl/127, event ordering, "[" / "]" loop markers.

Each legendary room (rustboro.json interiors "legend-*") plays its legendary's battle theme from the game its room comes
from, chosen the way that game's battle setup chooses it (LEGEND_SONGS): Emerald rooms through this m4a renderer
(pokeemerald BattleSetup_StartLegendaryBattle / StartRegiBattle / BattleSetup_StartLatiBattle -> GetBattleBGM), FireRed
rooms through it too (pokeemerald carries FRLG's songs as mus_rg_*, picked as pokefirered's StartLegendaryBattle does),
Red/Blue rooms through gb_music.py (pokered's PlayBattleMusic: legendaries are wild battles), and Diamond/Pearl and
Black 2/White 2 rooms through ds_music.py (pokediamond's wild-battle BGM table at UNK_020F457E indexed by
sub_02047668's species switch; pokebw2's EventBattleCall_DecideEnvWild). Legendaries from later generations placed in
Emerald maps get the closest-fitting Emerald legendary theme (GEN6_PICKS).

Each song is rendered as intro + one loop + a short tail of the loop's second pass, and encoded to MP3. loopStart
and loopEnd (seconds) are both pushed the same distance into the loop (searched between MIN_SHIFT and MAX_SHIFT for
the spot where pass 1 and pass 2 match best, i.e. where intro/loop-end release and reverb tails have died away): the
audio either side of the seam is then the same music, and because the match is scored over the SEAM_WINDOW before
the seam, a decoder's fixed start delay (MP3 encoder priming, ~13-25 ms) cannot cause a click either.
The Red/Blue and DS songs' first pass can differ from every later one (their loops don't reset all channel state the
intro set: an octave, a program, a volume), so those are rendered through a third pass that their renderers keep on
the second pass's exact timing; the loop is the second pass (see finish), so each repeat is what the game plays.
Byte-identical renders share one file. Outputs are committed (public/rustboro/music, src/data/rustboro-music.json).
Run explicitly: python scripts/worlds/export-music.py [--wav DIR] [--only SONG ...]   (--wav also writes the raw renders)
"""
import argparse, hashlib, json, re, struct, urllib.request
from pathlib import Path
import numpy as np
import mido
import lameenc
import gb_music, ds_music

ROOT = Path(__file__).resolve().parents[3]
PORTFOLIO = ROOT / 'portfolio'
OUT = PORTFOLIO / 'public/rustboro/music'
DATA = PORTFOLIO / 'src/data/rustboro-music.json'
CACHE = Path(__file__).resolve().parent / '.cache'
EMERALD_REV = '5eff78649e7170a877b961ef0b3da13b81a16038'
EMERALD = f'https://raw.githubusercontent.com/pret/pokeemerald/{EMERALD_REV}/'
FIRERED = 'https://raw.githubusercontent.com/pret/pokefirered/ce6406d8c2eaf46d543c8a2606de0c3cb1951982/'
REPO_CACHE = {gb_music.BASE: 'pokered', ds_music.DIAMOND: 'pokediamond', ds_music.BW2: 'pokebw2', FIRERED: 'pokefirered'}
RUSTBORO = PORTFOLIO / 'src/data/rustboro.json'
# Legendary battle themes, keyed by (room era, species). Song keys: mus_* = pokeemerald, rb_* = pokered,
# dp_* = Diamond's SEQ_*, bw2_* = pokebw2's SEQ_BGM_*. Each block cites the code that picks the song in that game.
EMERALD_LEGENDS = {   # src/battle_setup.c: StartLegendaryBattle, StartRegiBattle; StartLatiBattle plays GetBattleBGM's wild theme
    'rayquaza': 'mus_vs_rayquaza', 'kyogre': 'mus_vs_kyogre_groudon', 'groudon': 'mus_vs_kyogre_groudon',
    'latios': 'mus_vs_wild', 'regirock': 'mus_vs_regi', 'regice': 'mus_vs_regi', 'registeel': 'mus_vs_regi',
    'mew': 'mus_vs_mew', 'deoxys': 'mus_rg_vs_deoxys', 'ho_oh': 'mus_rg_vs_legend', 'lugia': 'mus_rg_vs_legend',
}
GEN6_PICKS = {        # not in Emerald: the Emerald legendary theme closest in character (a choice, not the game's)
    'xerneas': 'mus_rg_vs_legend', 'yveltal': 'mus_vs_kyogre_groudon', 'zygarde': 'mus_vs_regi',
    'eternatus': 'mus_rg_vs_mewtwo', 'miraidon': 'mus_rg_vs_deoxys', 'lunala': 'mus_vs_rayquaza',
}
FRLG_LEGENDS = {      # pokefirered src/battle_setup.c StartLegendaryBattle: Mewtwo MUS_VS_MEWTWO, the birds MUS_VS_LEGEND
    'moltres': 'mus_rg_vs_legend', 'articuno': 'mus_rg_vs_legend', 'zapdos': 'mus_rg_vs_legend', 'mewtwo': 'mus_rg_vs_mewtwo',
}
GEN1_LEGENDS = {      # pokered audio/play_battle_music.asm: a wild opponent (legendaries included) plays Music_WildBattle
    'moltres': 'rb_wildbattle', 'articuno': 'rb_wildbattle', 'zapdos': 'rb_wildbattle', 'mewtwo': 'rb_wildbattle',
}
DP_LEGENDS = {        # pokediamond arm9/asm/unk_02047500.s: sub_02047668 (species -> index), UNK_020F457E (index -> SEQ)
    'dialga': 'dp_ba_dpoke2', 'palkia': 'dp_ba_dpoke2', 'uxie': 'dp_ba_dpoke1', 'mesprit': 'dp_ba_dpoke1',
    'azelf': 'dp_ba_dpoke1', 'heatran': 'dp_ba_secret2', 'regigigas': 'dp_ba_secret2', 'giratina': 'dp_ba_secret2',
    'darkrai': 'dp_ba_secret2', 'rotom': 'dp_ba_secret2', 'arceus': 'dp_ba_secret1', 'cresselia': 'dp_ba_poke',
    'shaymin': 'dp_ba_poke', 'phione': 'dp_ba_poke', 'manaphy': 'dp_ba_poke',
}
BW2_LEGENDS = {       # pokebw2 src/field/effect/effect_encounter_effect.c EventBattleCall_DecideEnvWild
    'zoroark': 'bw2_vs_tsuyopoke', 'reshiram': 'bw2_vs_shin', 'zekrom': 'bw2_vs_mu', 'kyurem': 'bw2_vs_rai',  # form 0
    'volcarona': 'bw2_vs_tsuyopoke', 'victini': 'bw2_vs_setpoke', 'cobalion': 'bw2_vs_setpoke',
    'terrakion': 'bw2_vs_setpoke', 'virizion': 'bw2_vs_setpoke', 'keldeo': 'bw2_vs_setpoke',
    'tornadus': 'bw2_vs_movepoke', 'thundurus': 'bw2_vs_movepoke', 'landorus': 'bw2_vs_movepoke',
    'latias': 'bw2_vs_tsuyopoke', 'latios': 'bw2_vs_tsuyopoke', 'cresselia': 'bw2_vs_tsuyopoke',
    'haxorus': 'bw2_vs_tsuyopoke', 'regirock': 'bw2_vs_regi', 'regice': 'bw2_vs_regi', 'registeel': 'bw2_vs_regi',
    'regigigas': 'bw2_vs_regi', 'uxie': 'bw2_vs_uma', 'mesprit': 'bw2_vs_uma', 'azelf': 'bw2_vs_uma',
    'heatran': 'bw2_vs_dplegend',
}
LEGEND_SONGS = {None: EMERALD_LEGENDS | GEN6_PICKS, 'frlg': FRLG_LEGENDS, 'gen1': GEN1_LEGENDS, 'dp': DP_LEGENDS,
                'bw2': BW2_LEGENDS}
LEGEND_REFS = [(EMERALD, 'src/battle_setup.c'), (EMERALD, 'src/pokemon.c'), (FIRERED, 'src/battle_setup.c'),
               (gb_music.BASE, 'audio/play_battle_music.asm'), (ds_music.DIAMOND, 'arm9/asm/unk_02047500.s'),
               (ds_music.BW2, 'src/field/effect/effect_encounter_effect.c')]
# Portfolio area -> the pokeemerald map whose music it plays (same buildings as export-rustboro.py's SECTIONS).
MAPS = {
    'town': 'RustboroCity',
    'projects': 'RustboroCity_DevonCorp_1F',
    'research': 'RustboroCity_PokemonSchool',
    'experience': 'RustboroCity_Gym',
    'contact': 'RustboroCity_PokemonCenter_1F',
    'media': 'RustboroCity_Mart',
    'about': 'LittlerootTown',           # Seofon's House (Rustboro Flat 1): Littleroot's theme on every floor
    'about-2f': 'LittlerootTown',
    'cutters': 'RustboroCity_CuttersHouse',
}
# Portfolio area -> the pokefirered map whose music it plays: the museum behind the ring is FireRed's Pewter Museum of
# Science (seofon_museum.py), so it plays that map's song. Emerald ships FireRed's songs as mus_rg_* (MUS_PEWTER is
# mus_rg_pewter), so they render like Emerald's own.
FR_MAPS = {
    'about-museum': 'PewterCity_Museum_1F',
    'about-museum-2f': 'PewterCity_Museum_2F',
}
RATE = 44100                    # output sample rate
PCM_FREQ = 13379                # Emerald: SOUND_MODE_FREQ_13379 -> (597275 * 224 + 5000) / 10000
PCM_PER_FRAME = 224             # gPcmSamplesPerVBlankTable[3]
FRAME = PCM_PER_FRAME / PCM_FREQ
DIV_FREQ = (16777216 // PCM_FREQ + 1) >> 1
MAX_DS = 5                      # Emerald: 5 DirectSound channels
MASTER_VOL = 12                 # Emerald: SOUND_MODE_MASVOL 12
DMA_PERIOD = 1584 // PCM_PER_FRAME   # reverb ring length in frames (7)
MIN_SHIFT, MAX_SHIFT = 0.05, 1.5  # seconds; see docstring
SEAM_WINDOW = (0.035, 0.005)    # scored seconds before / after the seam
TAIL = 1.0                      # seconds of second pass kept after the shifted loopEnd
PEAK = 0.89                     # normalise to about -1 dBFS
# SoundChannel status flags (include/gba/m4a_internal.h)
SF_START, SF_STOP, SF_LOOP, SF_IEC, SF_ENV = 0x80, 0x40, 0x10, 0x04, 0x03
SF_ON = SF_START | SF_STOP | SF_IEC | SF_ENV
ENV_ATTACK, ENV_DECAY, ENV_SUSTAIN, ENV_RELEASE = 3, 2, 1, 0
sources = []


def get(base, path):
    local = CACHE / REPO_CACHE.get(base, '') / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(urllib.request.urlopen(base + path, timeout=60).read())
    raw = local.read_bytes()
    if not any(s['url'] == base + path for s in sources):
        sources.append(dict(url=base + path, sha256=hashlib.sha256(raw).hexdigest()))
    return local


def text(path):
    return get(EMERALD, path).read_text(encoding='utf-8')


def s8(v):
    v &= 0xFF
    return v - 256 if v > 127 else v


# ---------------------------------------------------------------- engine tables

def c_array(src, name):
    body = re.search(r'\b' + name + r'\[\]\s*=\s*\{(.*?)\};', src, re.S).group(1)
    body = re.sub(r'//[^\n]*', '', body)
    return [int(x, 0) for x in re.findall(r'-?(?:0x[0-9A-Fa-f]+|\d+)u?', body.replace('u,', ','))]


TABLES = text('src/m4a_tables.c')
SCALE, FREQ = c_array(TABLES, 'gScaleTable'), c_array(TABLES, 'gFreqTable')
CGB_SCALE, CGB_FREQ = c_array(TABLES, 'gCgbScaleTable'), c_array(TABLES, 'gCgbFreqTable')
NOISE, CGB3_VOL = c_array(TABLES, 'gNoiseTable'), c_array(TABLES, 'gCgb3Vol')
VELOCITY_LUT = c_array(text('tools/mid2agb/tables.cpp'), 'g_noteVelocityLUT')


def midi_key_to_freq(wav_freq, key, fine):
    """MidiKeyToFreq: the DirectSound playback frequency (Hz) for a key + 1/256 semitone."""
    if key > 178:
        key, fine = 178, 255
    v1 = FREQ[SCALE[key] & 0xF] >> (SCALE[key] >> 4)
    v2 = FREQ[SCALE[key + 1] & 0xF] >> (SCALE[key + 1] >> 4)
    return (wav_freq * (v1 + (((v2 - v1) * (fine << 24)) >> 32))) >> 32


def midi_key_to_cgb_freq(chan, key, fine):
    """MidiKeyToCgbFreq: NRx3/4 frequency for squares and wave, NR43 for noise."""
    if chan == 4:
        key = 0 if key <= 20 else min(key - 21, 59)
        return NOISE[key]
    if key <= 35:
        fine, key = 0, 0
    else:
        key -= 36
        if key > 130:
            key, fine = 130, 255
    v1 = CGB_FREQ[CGB_SCALE[key] & 0xF] >> (CGB_SCALE[key] >> 4)
    v2 = CGB_FREQ[CGB_SCALE[key + 1] & 0xF] >> (CGB_SCALE[key + 1] >> 4)
    return v1 + ((fine * (v2 - v1)) >> 8) + 2048


# ---------------------------------------------------------------- instruments

def read_wav(path):
    """A DirectSound sample as wav2agb converts it: signed 8-bit data, pitch (rate * 1024), loop."""
    raw = path.read_bytes()
    assert raw[:4] == b'RIFF' and raw[8:12] == b'WAVE', path
    pos, info = 12, dict(key=60, tuning=0.0, loop=False, ls=0, le=None, agbp=0, agbl=0)
    while pos + 8 <= len(raw):
        cid, size = raw[pos:pos + 4], struct.unpack_from('<I', raw, pos + 4)[0]
        d = raw[pos + 8:pos + 8 + size]
        if cid == b'fmt ':
            info['ch'], info['rate'], info['bits'] = struct.unpack_from('<H', d, 2)[0], struct.unpack_from('<I', d, 4)[0], struct.unpack_from('<H', d, 14)[0]
        elif cid == b'data':
            data = d
        elif cid == b'smpl':
            info['key'] = min(struct.unpack_from('<I', d, 12)[0], 127)
            info['tuning'] = struct.unpack_from('<I', d, 16)[0] / (4294967296.0 * 100.0)
            if struct.unpack_from('<I', d, 28)[0] == 1:
                info['loop'], info['ls'], info['le'] = True, struct.unpack_from('<I', d, 44)[0], struct.unpack_from('<I', d, 48)[0] + 1
        elif cid == b'agbp':
            info['agbp'] = struct.unpack_from('<I', d, 0)[0]
        elif cid == b'agbl':
            info['agbl'] = struct.unpack_from('<I', d, 0)[0]
        pos += 8 + size + (size & 1)
    if info['bits'] == 8:
        pcm = np.frombuffer(data, np.uint8).astype(np.int16) - 128
    else:
        pcm = np.frombuffer(data, np.int16) >> 8
    pcm = pcm[::info['ch']].astype(np.float32)
    n = len(pcm)
    le = min(info['le'] if info['le'] else n, n)
    if info['agbl']:
        le = info['agbl']
    if info['key'] == 60 and info['tuning'] == 0.0:
        pitch = info['rate']
    else:
        pitch = info['rate'] * 2 ** ((60 - info['key']) / 12 + info['tuning'] / 1200)
    freq = info['agbp'] or int(pitch * 1024)
    size = min(le, n)
    return dict(pcm=pcm[:size], freq=freq, loop=info['loop'], ls=info['ls'] if info['loop'] else 0, size=size)


DS_SYMBOLS = dict(re.findall(r'(DirectSoundWaveData_\w+)::\s*\.incbin\s+"([^"]+)"', text('sound/direct_sound_data.inc')))
PW_SYMBOLS = dict(re.findall(r'(ProgrammableWaveData_\w+)::\s*\.incbin\s+"([^"]+)"', text('sound/programmable_wave_data.inc')))
_samples = {}


def sample(symbol):
    if symbol not in _samples:
        _samples[symbol] = read_wav(get(EMERALD, DS_SYMBOLS[symbol].replace('.bin', '.wav')))
    return _samples[symbol]


def prog_wave(symbol):
    raw = get(EMERALD, PW_SYMBOLS[symbol]).read_bytes()[:16]
    return np.array([n for b in raw for n in (b >> 4, b & 0xF)], np.float32)


def keysplit_tables():
    tables, cur = {}, None
    for line in text('sound/keysplit_tables.inc').splitlines():
        line = line.split('@')[0].strip()
        if m := re.match(r'keysplit\s+(\w+)(?:\s*,\s*(\d+))?', line):
            cur = tables.setdefault('keysplit_' + m.group(1), [None] * 128)
            last = int(m.group(2) or 0)
        elif m := re.match(r'split\s+(\d+)\s*,\s*(\d+)', line):
            for note in range(last, int(m.group(2))):
                cur[note] = int(m.group(1))
            last = int(m.group(2))
    return tables


KEYSPLITS = keysplit_tables()
_groups = {}


def voicegroup(label):
    """voicegroup_<name> -> (starting note, [voice dicts]). Files are found by pokeemerald's naming convention."""
    if label in _groups:
        return _groups[label]
    name = label.replace('voicegroup_', '')
    for path in (f'sound/voicegroups/{name}.inc',
                 f'sound/voicegroups/drumsets/{name.removesuffix("_drumset")}.inc',
                 f'sound/voicegroups/drumsets/{name.replace("_drumset", "")}.inc',   # frlg_fanfare_drumset_1 -> frlg_fanfare_1
                 f'sound/voicegroups/keysplits/{name.removesuffix("_keysplit")}.inc'):
        try:
            src = text(path)
        except Exception:
            continue
        m = re.search(r'voice_group\s+(\w+)(?:\s*,\s*(\d+))?', src)
        if m and m.group(1) == name:
            break
    else:
        raise SystemExit(f'voicegroup not found: {label}')
    voices = []
    for line in src.splitlines()[1:]:
        line = line.split('@')[0].strip()
        if not line.startswith('voice'):
            continue
        macro, _, rest = line.partition(' ')
        a = [x.strip() for x in rest.split(',')]
        num = lambda i: int(a[i], 0)
        v = dict(macro=macro)
        if macro.startswith('voice_directsound'):
            v.update(kind='ds', type={'voice_directsound': 0, 'voice_directsound_no_resample': 8, 'voice_directsound_alt': 16}[macro],
                     key=num(0), pan=num(1), wave=sample(a[2]), adsr=(num(3), num(4), num(5), num(6)))
        elif macro.startswith('voice_square_1'):
            v.update(kind='cgb', type=9 if macro.endswith('alt') else 1, key=num(0), pan=num(1), sweep=num(2),
                     duty=num(3) & 3, adsr=(num(4) & 7, num(5) & 7, num(6) & 15, num(7) & 7))
        elif macro.startswith('voice_square_2'):
            v.update(kind='cgb', type=10 if macro.endswith('alt') else 2, key=num(0), pan=num(1), sweep=0,
                     duty=num(2) & 3, adsr=(num(3) & 7, num(4) & 7, num(5) & 15, num(6) & 7))
        elif macro.startswith('voice_programmable_wave'):
            v.update(kind='cgb', type=11 if macro.endswith('alt') else 3, key=num(0), pan=num(1), sweep=0,
                     wave=prog_wave(a[2]), adsr=(num(3) & 7, num(4) & 7, num(5) & 15, num(6) & 7))
        elif macro.startswith('voice_noise'):
            v.update(kind='cgb', type=12 if macro.endswith('alt') else 4, key=num(0), pan=num(1), sweep=0,
                     period=num(2) & 1, adsr=(num(3) & 7, num(4) & 7, num(5) & 15, num(6) & 7))
        elif macro == 'voice_keysplit':
            v.update(kind='split', group=a[0], table=KEYSPLITS[a[1]])
        elif macro == 'voice_keysplit_all':
            v.update(kind='rhythm', group=a[0])
        else:
            raise SystemExit(f'unsupported voice macro {macro} in {label}')
        if v['kind'] in ('ds', 'cgb'):
            # ToneData.pan_sweep: the pan byte for DirectSound, the sweep byte for square 1 (macro layout).
            if v['kind'] == 'ds':
                v['pan_sweep'] = 0x80 | v['pan'] if v['pan'] else 0
            else:
                v['pan_sweep'] = v['sweep']
        voices.append(v)
    _groups[label] = (int(m.group(2) or 0), voices)
    return _groups[label]


# ---------------------------------------------------------------- sequence (mid2agb's view of the MIDI)

class Track:
    def __init__(self, index, events):
        self.index, self.events = index, events      # events: {tick: [ (kind, a, b), ... ]} in mid2agb order
        self.vol, self.pan, self.bend, self.bend_range, self.tune = 0, 0, 0, 2, 0
        self.mod, self.mod_t, self.lfo_speed, self.lfo_delay, self.lfo_delay_c, self.lfo_speed_c, self.mod_m = 0, 0, 22, 0, 0, 0, 0
        self.voice, self.echo_vol, self.echo_len, self.priority, self.xcmd = None, 0, 0, 0, 0
        self.vol_mr = self.vol_ml = 0
        self.key_m = self.pit_m = 0
        self.update()

    def update(self):
        """TrkVolPitSet"""
        x = (self.vol * 64) >> 5
        if self.mod_t == 1:
            x = (x * (self.mod_m + 128)) >> 7
        y = 2 * self.pan
        if self.mod_t == 2:
            y += self.mod_m
        y = max(-128, min(127, y))
        self.vol_mr, self.vol_ml = ((y + 128) * x) >> 8, ((127 - y) * x) >> 8
        p = (self.tune + self.bend * self.bend_range) * 4
        if self.mod_t == 0:
            p += 16 * self.mod_m
        self.key_m, self.pit_m = p >> 8, p & 0xFF


def read_song(name):
    """MIDI -> per-track tick-indexed events with mid2agb's conversions; returns tracks, tempo map, loop ticks."""
    mid = mido.MidiFile(get(EMERALD, f'sound/songs/midi/{name}.mid'))
    div = mid.ticks_per_beat
    conv = lambda t: (24 * t) // div
    seq, loop = [], [None, None]
    channel_events = {}
    for track in mid.tracks:
        t, pending = 0, {}
        for e in track:
            t += e.time
            if e.is_meta:
                if e.type in ('text', 'marker', 'cue_marker', 'lyrics', 'copyright', 'track_name', 'instrument_name'):
                    if e.text == '[':
                        loop[0] = conv(t)
                    elif e.text == ']':
                        loop[1] = conv(t)
                elif e.type == 'set_tempo':
                    seq.append((conv(t), 0x19, round(60000000.0 / e.tempo), 0))
                continue
            if not hasattr(e, 'channel'):
                continue
            evs = channel_events.setdefault(e.channel, [])
            if e.type == 'note_on' and e.velocity > 0:
                pending.setdefault((e.channel, e.note), []).append(len(evs))
                evs.append([t, 0x40 + e.note, e.note, VELOCITY_LUT[e.velocity], None])
            elif e.type in ('note_off', 'note_on'):
                if pending.get((e.channel, e.note)):
                    on = evs[pending[(e.channel, e.note)].pop(0)]
                    on[4] = t - on[0]
            elif e.type == 'control_change':
                evs.append([t, 0x22, e.control, e.value, None])
            elif e.type == 'program_change':
                evs.append([t, 0x21, e.program, 0, None])
            elif e.type == 'pitchwheel':
                evs.append([t, 0x23, (e.pitch + 8192) >> 7, 0, None])
    tempo = sorted(seq)
    tracks = []
    for ch in sorted(channel_events):
        evs = channel_events[ch]
        if not any(e[1] >= 0x40 for e in evs):
            continue
        conv_evs = []
        for t, typ, a, b, dur in evs:
            if typ >= 0x40:
                dur = max(1, conv(dur or 0))
                conv_evs.append((conv(t), typ, a, b, dur))
            else:
                conv_evs.append((conv(t), typ, a, b, 0))
        # mid2agb: std::stable_sort by (time, type [+ note for notes])
        conv_evs.sort(key=lambda e: (e[0], e[1]))
        by_tick = {}
        for e in conv_evs:
            by_tick.setdefault(e[0], []).append(e[1:])
        # Initial "VOL 127*mvl/mxv" that mid2agb writes at the top of every track
        by_tick.setdefault(0, []).insert(0, (0x22, 7, 127, 0))
        tracks.append(Track(len(tracks), by_tick))
    tempo_by_tick = {t: bpm for t, _, bpm, _ in tempo}
    return tracks, tempo_by_tick, loop, sum(1 for c in channel_events.values() for e in c if e[1] >= 0x40)


# ---------------------------------------------------------------- channels

class DSChan:
    def __init__(self):
        self.flags = 0
        self.track = None


class CGBChan:
    def __init__(self, n):
        self.n, self.flags, self.track, self.phase, self.lfsr_pos = n, 0, None, 0.0, 0.0
        self.pan_mask = 0x11 << (n - 1)


class Engine:
    def __init__(self, name, opts):
        self.name = name
        self.mvl = opts.get('V', 127)
        self.reverb = opts.get('R', 0) & 0x7F
        self.priority = opts.get('P', 0)
        self.group = voicegroup('voicegroup' + opts['G'] if opts['G'].startswith('_') else 'voicegroup_' + opts['G'])
        self.tracks, self.tempo_map, self.loop, self.midi_notes = read_song(name)
        self.ds = [DSChan() for _ in range(MAX_DS)]
        self.cgb = [CGBChan(n) for n in range(1, 5)]
        self.tempo_d = self.tempo_i = 150
        self.tempo_c = 0
        self.c15 = 0
        self.pos = 0
        self.stats = dict(dropped=0, cut=0, notes_pass1=0)
        self.loop_start_frame = self.loop_end_frame = None
        self.saved_tempo_c = None
        self.frame = 0
        self.wraps = 0

    # ---- sequencer
    def voice_for(self, track, note):
        """ply_note's voice resolution: (tone data, key) or None."""
        v = track.voice
        if v is None:
            return None
        key = note
        if v['kind'] in ('split', 'rhythm'):
            start, sub = voicegroup(v['group'])
            idx = v['table'][note] if v['kind'] == 'split' else note - start
            if idx is None or not 0 <= idx < len(sub):
                return None
            t = sub[idx]
            if t['kind'] in ('split', 'rhythm'):
                return None
            rhythm_pan = 0
            if v['kind'] == 'rhythm':
                if t['pan_sweep'] & 0x80:
                    rhythm_pan = (t['pan_sweep'] - 0xC0) * 2
                key = t['key']
            return t, key, rhythm_pan
        return v, key, 0

    def note_on(self, tr, note, velocity, gate):
        res = self.voice_for(tr, note)
        if res is None:
            return
        tone, key, rhythm_pan = res
        prio = min(255, self.priority + tr.priority)
        if self.loop_end_frame is None:
            self.stats['notes_pass1'] += 1
        if tone['kind'] == 'cgb':
            c = self.cgb[(tone['type'] & 7) - 1]
            if c.flags & SF_ON and not c.flags & SF_STOP:
                if c.priority < prio or (c.priority == prio and c.track is not None and c.track.index >= tr.index):
                    pass
                else:
                    self.stats['dropped'] += 1
                    return
        else:
            c, found_stop, best_p, best_t = None, False, prio, tr.index
            for ch in self.ds:
                if not ch.flags & SF_ON:
                    c = ch
                    break
                if ch.flags & SF_STOP:
                    if not found_stop:
                        found_stop, best_p, best_t, c = True, ch.priority, ch.track.index if ch.track else 255, ch
                        continue
                elif found_stop:
                    continue
                ti = ch.track.index if ch.track else 255
                if ch.priority < best_p:
                    best_p, best_t, c = ch.priority, ti, ch
                elif ch.priority == best_p:
                    if ti > best_t:
                        best_t, c = ti, ch
                    elif ti == best_t:
                        c = ch
            if c is None:
                self.stats['dropped'] += 1
                return
            if c.flags & SF_ON and not c.flags & SF_STOP:
                self.stats['cut'] += 1               # stole a channel whose note was still held
        if tr.lfo_delay:
            tr.lfo_delay_c = tr.lfo_delay
            tr.mod_m, tr.lfo_speed_c = 0, 0
        else:
            tr.lfo_delay_c = 0
        tr.update()
        c.track, c.gate, c.priority, c.key, c.rhythm_pan = tr, gate, prio, key, rhythm_pan
        c.velocity, c.tone, c.type = velocity, tone, tone['type']
        c.attack, c.decay, c.sustain, c.release = tone['adsr']
        c.echo_vol, c.echo_len = tr.echo_vol, tr.echo_len
        c.flags = SF_START
        self.vol_set(c)
        if tone['kind'] == 'cgb':
            sweep = tone['pan_sweep']
            c.sweep = 8 if (sweep & 0x80 or not sweep & 0x70) else sweep   # sweep is not synthesised (all 0 here)
            c.phase = c.lfsr_pos = 0.0                # oscillator restarts on trigger
        else:
            c.pos = 0.0

    def vol_set(self, c):
        """ChnVolSetAsm"""
        tr = c.track
        c.right = min(255, (c.velocity * (128 + c.rhythm_pan) * tr.vol_mr) >> 14)
        c.left = min(255, (c.velocity * (127 - c.rhythm_pan) * tr.vol_ml) >> 14)

    def tick(self):
        if self.pos == self.loop[1]:
            if self.loop_end_frame is None:
                self.loop_end_frame = self.frame
            self.pos = self.loop[0]
            self.tempo_c = self.saved_tempo_c          # keep pass 2 on pass 1's tick/frame alignment
            self.wraps += 1
        if self.pos == self.loop[0] and self.loop_start_frame is None:
            self.loop_start_frame = self.frame
            self.saved_tempo_c = self.tempo_c
        for tr in self.tracks:
            for c in self.ds + self.cgb:
                if c.track is tr and c.flags & SF_ON and c.gate:
                    c.gate -= 1
                    if not c.gate:
                        c.flags |= SF_STOP
            if self.pos in self.tempo_map and tr.index == 0:
                self.tempo_d = (self.tempo_map[self.pos] // 2) * 2
                self.tempo_i = self.tempo_d
            for typ, a, b, *rest in tr.events.get(self.pos, ()):
                if typ >= 0x40:
                    gate = rest[0]
                    if gate > 96 and self.pos + gate > self.loop[1] >= self.pos:
                        gate = self.loop[1] - self.pos      # TIE whose EOT falls after the loop's GOTO
                    self.note_on(tr, a, b, gate)
                elif typ == 0x21:
                    tr.voice = self.group[1][a] if a < len(self.group[1]) else None
                elif typ == 0x23:
                    tr.bend = a - 64
                elif typ == 0x22:
                    self.controller(tr, a, b)
            # LFO, once per tick
            if tr.lfo_speed and tr.mod:
                if tr.lfo_delay_c:
                    tr.lfo_delay_c -= 1
                else:
                    tr.lfo_speed_c = (tr.lfo_speed_c + tr.lfo_speed) & 0xFF
                    r = tr.lfo_speed_c
                    m = 128 - r if ((r - 0x40) & 0xFF) < 0x80 else s8(r)
                    tr.mod_m = s8((tr.mod * m) >> 6)
            tr.update()
        self.pos += 1

    def controller(self, tr, cc, v):
        if cc == 0x01:
            tr.mod = v
            if not v:
                tr.mod_m = tr.lfo_speed_c = 0
        elif cc == 0x07:
            tr.vol = v * self.mvl // 127
        elif cc == 0x0A:
            tr.pan = v - 64
        elif cc == 0x14:
            tr.bend_range = v
        elif cc == 0x15:
            tr.lfo_speed = v
            if not v:
                tr.mod_m = tr.lfo_speed_c = 0
        elif cc == 0x16:
            tr.mod_t = v
        elif cc == 0x18:
            tr.tune = v - 64
        elif cc == 0x1A:
            tr.lfo_delay = v
        elif cc == 0x1E:
            tr.xcmd = v
        elif cc in (0x1D, 0x1F):
            if tr.xcmd == 0x08:
                tr.echo_vol = v
            elif tr.xcmd == 0x09:
                tr.echo_len = v
        elif cc in (0x21, 0x27):
            tr.priority = v

    # ---- CGB envelopes (CgbSound)
    def cgb_mod_vol(self, c):
        right, left = c.right & 0xFF, c.left & 0xFF
        hard = (right >= left and right // 2 >= left) or (left > right and left // 2 >= right)
        c.pan = (0x0F if right >= left else 0xF0) if hard else 0xFF
        c.goal = min(15, (left + right) // 16)
        c.sustain_goal = (c.goal * c.sustain + 15) >> 4
        c.pan &= c.pan_mask

    def cgb_frame(self):
        self.c15 = self.c15 - 1 if self.c15 else 14
        for c in self.cgb:
            if not c.flags & SF_ON:
                continue
            if c.track is not None:
                self.vol_set(c)
            prev = self.c15
            label = None
            if c.flags & SF_START:
                if c.flags & SF_STOP:
                    c.flags = 0
                    continue
                c.flags = ENV_ATTACK
                self.cgb_mod_vol(c)
                c.counter = c.attack
                if c.attack:
                    c.vol = 0
                    label = 'step_complete'
                else:
                    label = 'decay_start'
            elif c.flags & SF_IEC:
                c.echo_len = (c.echo_len - 1) & 0xFF
                if s8(c.echo_len) <= 0:
                    c.flags = 0
                    continue
                label = 'done'
            elif c.flags & SF_STOP and c.flags & SF_ENV:
                c.flags &= ~SF_ENV
                c.counter = c.release
                label = 'step_complete' if c.release else 'echo_start'
            else:
                label = 'step_repeat'
            while label != 'done':
                if label == 'step_repeat':
                    if c.counter == 0:
                        self.cgb_mod_vol(c)
                        env = c.flags & SF_ENV
                        if env == ENV_RELEASE:
                            c.vol = (c.vol - 1) & 0xFF
                            if s8(c.vol) <= 0:
                                label = 'echo_start'
                                continue
                            c.counter = c.release
                        elif env == ENV_SUSTAIN:
                            c.vol, c.counter = c.sustain_goal, 7
                        elif env == ENV_DECAY:
                            c.vol = (c.vol - 1) & 0xFF
                            if s8(c.vol) <= s8(c.sustain_goal):
                                label = 'sustain_start'
                                continue
                            c.counter = c.decay
                        else:
                            c.vol = (c.vol + 1) & 0xFF
                            if c.vol >= c.goal:
                                label = 'decay_start'
                                continue
                            c.counter = c.attack
                    label = 'step_complete'
                elif label == 'echo_start':
                    c.vol = (c.goal * c.echo_vol + 0xFF) >> 8
                    if c.vol:
                        c.flags |= SF_IEC
                        label = 'done'
                    else:
                        c.flags = 0
                        label = 'done'
                elif label == 'sustain_start':
                    if c.sustain == 0:
                        c.flags &= ~SF_ENV
                        label = 'echo_start'
                    else:
                        c.flags -= 1
                        c.vol, c.counter = c.sustain_goal, 7
                        label = 'step_complete'
                elif label == 'decay_start':
                    c.flags -= 1
                    c.counter = c.decay
                    if c.counter:
                        c.vol = c.goal
                        label = 'step_complete'
                    else:
                        label = 'sustain_start'
                elif label == 'step_complete':
                    c.counter = (c.counter - 1) & 0xFF
                    if prev == 0:
                        prev -= 1
                        label = 'step_repeat'
                    else:
                        label = 'done'

    # ---- rendering
    def render_cgb(self, out, a, b):
        n = b - a
        t = np.arange(n, dtype=np.float64)
        for c in self.cgb:
            if not c.flags & SF_ON or not getattr(c, 'vol', 0) or c.track is None:
                continue
            tr = c.track
            key = max(0, c.key + tr.key_m)
            f = midi_key_to_cgb_freq(c.n, key, tr.pit_m)
            if c.n < 4 and c.type & 0x08:
                f = (f + 2) & 0x7FC                    # FIX type rounding at the 32768 Hz PWM rate
            vol = c.vol & 0xF
            if c.n == 4:
                s, width, r = f >> 4, (c.tone['period'] & 1), f & 7
                clock = 524288 / (r if r else 0.5) / 2 ** (s + 1)
                seq = LFSR7 if width else LFSR15
                idx = (c.lfsr_pos + t * clock / RATE).astype(np.int64) % len(seq)
                c.lfsr_pos = (c.lfsr_pos + n * clock / RATE) % len(seq)
                wave = seq[idx] * (0.25 * vol / 15)
            else:
                period = 2048 - (f & 0x7FF)
                hz = (131072 if c.n < 3 else 65536) / period
                ph = c.phase + t * hz / RATE
                c.phase = (c.phase + n * hz / RATE) % 1.0
                frac = ph % 1.0
                if c.n < 3:
                    duty = (0.125, 0.25, 0.5, 0.75)[c.tone['duty']]
                    wave = np.where(frac < duty, 1.0, -1.0) * (0.25 * vol / 15)
                else:
                    pct = {0x00: 0.0, 0x60: 0.25, 0x40: 0.5, 0x80: 0.75, 0x20: 1.0}[CGB3_VOL[vol]]
                    smp = c.tone['wave'][(frac * 32).astype(np.int64) % 32]
                    wave = (smp / 7.5 - 1.0) * (0.25 * pct)
            if c.pan & 0xF0:
                out[0, a:b] += wave
            if c.pan & 0x0F:
                out[1, a:b] += wave

    def render_ds(self, ring_l, ring_r, f):
        if self.reverb:
            k7, k6 = (f - DMA_PERIOD) % DMA_PERIOD, (f - DMA_PERIOD + 1) % DMA_PERIOD
            acc = (ring_l[k7] + ring_r[k7] + ring_l[k6] + ring_r[k6]) * self.reverb
            base = np.floor(acc / 512.0)
            base[base < 0] += 1
            buf_l, buf_r = base.copy(), base.copy()
        else:
            buf_l, buf_r = np.zeros(PCM_PER_FRAME), np.zeros(PCM_PER_FRAME)
        for c in self.ds:
            if not c.flags & SF_ON:
                continue
            w = c.tone['wave']
            # envelope (SoundMainRAM)
            if c.flags & SF_START:
                if c.flags & SF_STOP:
                    c.flags = 0
                    continue
                c.flags = ENV_ATTACK | (SF_LOOP if w['loop'] else 0)
                c.env = 0
                c.pos = 0.0
                c.env = min(255, c.env + c.attack)
                if c.env == 255:
                    c.flags -= 1
            else:
                env = c.env
                if c.flags & SF_IEC:
                    if c.echo_len <= 1:
                        c.flags = 0
                        continue
                    c.echo_len -= 1
                elif c.flags & SF_STOP:
                    env = (env * c.release) >> 8
                    if env <= c.echo_vol:
                        env = c.echo_vol
                        if env == 0:
                            c.flags = 0
                            continue
                        c.flags |= SF_IEC
                elif c.flags & SF_ENV == ENV_DECAY:
                    env = (env * c.decay) >> 8
                    if env <= c.sustain:
                        env = c.sustain
                        if env == 0:
                            env = c.echo_vol
                            if env == 0:
                                c.flags = 0
                                continue
                            c.flags |= SF_IEC
                        else:
                            c.flags -= 1
                elif c.flags & SF_ENV == ENV_ATTACK:
                    env += c.attack
                    if env >= 0xFF:
                        env = 0xFF
                        c.flags -= 1
                c.env = env
            if c.track is not None:
                self.vol_set(c)
            e = (c.env * (MASTER_VOL + 1)) >> 4
            er, el = (c.right * e) >> 8, (c.left * e) >> 8
            pcm, size, ls = w['pcm'], w['size'], w['ls']
            if c.type & 0x08:
                step = 1.0
            else:
                key = max(0, c.key + (c.track.key_m if c.track else 0))
                fr = midi_key_to_freq(w['freq'], key, c.track.pit_m if c.track else 0)
                step = fr * DIV_FREQ / 8388608.0
            p = c.pos + step * np.arange(PCM_PER_FRAME)
            alive = np.ones(PCM_PER_FRAME, bool)
            if c.flags & SF_LOOP and size > ls:
                over = p >= size
                p = np.where(over, ls + (p - ls) % (size - ls), p)
                nxt_wrap = True
            else:
                alive = p < size - 1
                nxt_wrap = False
            i = np.minimum(p.astype(np.int64), size - 1)
            frac = p - np.floor(p)
            j = i + 1
            if nxt_wrap:
                j = np.where(j >= size, ls, j)
            else:
                j = np.minimum(j, size - 1)
            s = pcm[i] + (pcm[j] - pcm[i]) * (0.0 if c.type & 0x08 else frac)
            s = np.where(alive, s, 0.0)
            buf_r += np.trunc(s * er / 256.0)
            buf_l += np.trunc(s * el / 256.0)
            c.pos = c.pos + step * PCM_PER_FRAME
            if c.flags & SF_LOOP and size > ls:
                if c.pos >= size:
                    c.pos = ls + (c.pos - ls) % (size - ls)
            elif c.pos >= size - 1:
                c.flags = 0
        np.clip(buf_l, -128, 127, out=buf_l)
        np.clip(buf_r, -128, 127, out=buf_r)
        ring_l[f % DMA_PERIOD], ring_r[f % DMA_PERIOD] = buf_l, buf_r
        return buf_l, buf_r

    def render(self):
        assert self.loop[0] is not None and self.loop[1] is not None, f'{self.name}: no loop markers'
        ring_l, ring_r = np.zeros((DMA_PERIOD, PCM_PER_FRAME)), np.zeros((DMA_PERIOD, PCM_PER_FRAME))
        ds_frames, cgb_chunks = [], []
        end_frame = None
        f = 0
        while end_frame is None or f < end_frame:
            self.frame = f
            # MPlayMain
            self.tempo_c += self.tempo_i
            while self.tempo_c >= 150:
                self.tick()
                self.tempo_c -= 150
            if self.loop_end_frame is not None and end_frame is None:
                end_frame = self.loop_end_frame + int(np.ceil((MAX_SHIFT + TAIL + 0.1) / FRAME))
            # CgbSound, then SoundMainRAM
            self.cgb_frame()
            ds_frames.append(self.render_ds(ring_l, ring_r, f))
            a, b = round(f * FRAME * RATE), round((f + 1) * FRAME * RATE)
            chunk = np.zeros((2, b - a))
            self.render_cgb(chunk, 0, b - a)
            cgb_chunks.append(chunk)
            f += 1
        ds = np.array(ds_frames)                       # (frames, 2, 224)
        ds_l, ds_r = ds[:, 0, :].reshape(-1) / 128.0, ds[:, 1, :].reshape(-1) / 128.0
        cgb = np.concatenate(cgb_chunks, axis=1)
        n = cgb.shape[1]
        # DirectSound reaches the DAC through the FIFO: each 13379 Hz sample is held (zero-order hold).
        idx = np.minimum((np.arange(n) * PCM_FREQ / RATE).astype(np.int64), len(ds_l) - 1)
        mix = cgb + np.stack([ds_l[idx], ds_r[idx]])
        # Output coupling capacitor: gentle DC-blocking high-pass.
        alpha = 1.0 - 2 * np.pi * 20 / RATE
        mix = dc_block(mix, alpha)
        return mix


def dc_block(x, a):
    """One-pole DC blocker y[n] = x[n] - x[n-1] + a*y[n-1]."""
    y = np.empty_like(x)
    for ch in range(x.shape[0]):
        out, prev_x, prev_y = [], 0.0, 0.0
        for v in x[ch].tolist():
            prev_y = v - prev_x + a * prev_y
            prev_x = v
            out.append(prev_y)
        y[ch] = out
    return y


def _lfsr(bits):
    reg, out = (1 << bits) - 1, []
    for _ in range((1 << bits) - 1):
        out.append(1.0 if not reg & 1 else -1.0)
        x = (reg ^ (reg >> 1)) & 1
        reg = (reg >> 1) | (x << (bits - 1))
    return np.array(out)


LFSR15, LFSR7 = _lfsr(15), _lfsr(7)


def best_shift(mix, a, b):
    """Samples to push both loop points into the loop so pass 1 (after loopStart) and pass 2 (after loopEnd) agree
    best over the scored window around the seam."""
    lo, hi = round(MIN_SHIFT * RATE), min(round(MAX_SHIFT * RATE), (b - a) // 2)
    before, after = round(SEAM_WINDOW[0] * RATE), round(SEAM_WINDOW[1] * RATE)
    d = ((mix[:, a:a + hi + after] - mix[:, b:b + hi + after]) ** 2).sum(0)
    c = np.concatenate([[0.0], np.cumsum(d)])
    s = np.arange(lo, hi)
    score = c[s + after] - c[s - before]
    return int(s[np.argmin(score)])


def midi_cfg():
    opts = {}
    for line in text('sound/songs/midi/midi.cfg').splitlines():
        m = re.match(r'(\w+)\.mid:\s*(.*)', line.strip())
        if not m:
            continue
        o = {}
        for tok in m.group(2).split():
            if tok == '-E':
                o['E'] = True
            elif m2 := re.match(r'-([GVRP])(.+)', tok):
                o[m2.group(1)] = m2.group(2) if m2.group(1) == 'G' else int(m2.group(2))
        opts[m.group(1)] = o
    return opts


def encode_mp3(mix, path, kbps):
    pcm = (np.clip(mix, -1, 1) * 32767).round().astype('<i2').T.copy()
    enc = lameenc.Encoder()
    enc.set_bit_rate(kbps)
    enc.set_in_sample_rate(RATE)
    enc.set_channels(2)
    enc.set_quality(2)
    data = enc.encode(pcm.tobytes()) + enc.flush()
    path.write_bytes(bytes(data))
    return len(data)


def write_wav(mix, path):
    import wave
    pcm = (np.clip(mix, -1, 1) * 32767).round().astype('<i2').T.copy()
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


KBPS = (96, 80, 64, 56, 48)      # highest that keeps the MP3 under ~1 MB


def seam_error(mix, ls, le, w=round(0.025 * RATE)):
    """RMS of (what follows loopEnd - what follows loopStart) over 25 ms, relative to the music's RMS there: how far
    the jump back from loopEnd to loopStart is from the music continuing."""
    d = mix[:, le:le + w] - mix[:, ls:ls + w]
    ref = np.sqrt((mix[:, ls:ls + w] ** 2).mean()) or 1.0
    return float(np.sqrt((d ** 2).mean()) / ref)


SPLICE = (round(0.04 * RATE), 512)  # pass 2 audio taken this long before loopStart, crossfaded in over this many samples


def finish(song, mix, marks, desc, args, steady=None):
    """Trims, normalises and encodes a render. marks are pass starts in samples: [loop start, loop end] (Emerald: the
    first pass is the loop) or [pass 1, pass 2, pass 3] for renders whose first pass can differ from the rest:
    steady='keep' keeps the first pass and loops the second (the file holds both); steady='splice' keeps the file at
    intro + one loop by splicing the second pass in place of the first, from just before loopStart (the game's
    first pass is then not heard, but every repeat is what the game plays from then on)."""
    if steady is None:
        a, b = marks
        shift = best_shift(mix, a, b)
        ls, le = a + shift, b + shift
        mix = mix[:, :le + round(TAIL * RATE)]
    elif steady == 'keep':
        _, b, c = marks
        shift = best_shift(mix, b, c)
        ls, le = b + shift, c + shift
        mix = mix[:, :le + round(TAIL * RATE)]
    else:
        a, b, c = marks
        lead, fade = SPLICE
        shift = max(best_shift(mix, a, b), lead + fade)
        head = mix[:, :a + shift - lead].copy()
        r = np.linspace(0.0, 1.0, fade)
        head[:, -fade:] = head[:, -fade:] * (1 - r) + mix[:, b + shift - lead - fade:b + shift - lead] * r
        mix = np.concatenate([head, mix[:, b + shift - lead:c + shift + round(TAIL * RATE)]], axis=1)
        ls, le = a + shift, a + shift + (c - b)
    seam = seam_error(mix, ls, le)
    ls, le = ls / RATE, le / RATE
    peak = float(np.abs(mix).max())
    mix *= PEAK / peak
    dur = mix.shape[1] / RATE
    kbps = next((k for k in KBPS if dur * k * 1000 / 8 < 1_000_000), KBPS[-1])
    size = encode_mp3(mix, OUT / f'{song}.mp3', kbps)
    if args.wav:
        args.wav.mkdir(parents=True, exist_ok=True)
        write_wav(mix, args.wav / f'{song}.wav')
    print(f'{song}: {desc}; {dur:.2f}s, loop {ls:.3f}-{le:.3f}s, seam error {seam:.4f}; raw peak {peak:.3f}; '
          f'{kbps} kbps mp3 {size / 1024:.0f} KiB')
    return dict(src=f'/rustboro/music/{song}.mp3', loopStart=round(ls, 4), loopEnd=round(le, 4))


def render_emerald(song, cfg):
    eng = Engine(song, cfg[song])
    mix = eng.render()
    a, b = round(eng.loop_start_frame * FRAME * RATE), round(eng.loop_end_frame * FRAME * RATE)
    desc = (f'pokeemerald, {len(eng.tracks)} tracks, voicegroup {cfg[song]["G"]}, vol {eng.mvl}, reverb {eng.reverb}; '
            f'loop ticks {eng.loop[0]}-{eng.loop[1]}; notes played (pass 1) {eng.stats["notes_pass1"]}, '
            f'MIDI notes {eng.midi_notes}, dropped {eng.stats["dropped"]}, held notes cut by channel stealing {eng.stats["cut"]}')
    return mix, a, b, desc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wav', type=Path, help='also write uncompressed renders to this directory')
    ap.add_argument('--only', nargs='*', help='render only these songs (debugging; does not write the JSON)')
    args = ap.parse_args()
    maps = {}
    for area, m in MAPS.items():
        music = json.loads(text(f'data/maps/{m}/map.json'))['music']
        maps[area] = music.lower()
    for area, m in FR_MAPS.items():
        music = json.loads(get(FIRERED, f'data/maps/{m}/map.json').read_text())['music']
        maps[area] = 'mus_rg_' + music.lower()[len('mus_'):]
    for key, room in json.loads(RUSTBORO.read_text(encoding='utf-8'))['interiors'].items():
        if key.startswith('legend-'):
            maps[key] = LEGEND_SONGS[room.get('era')][room['legend']]
    for base, path in LEGEND_REFS:
        get(base, path)
    cfg = midi_cfg()
    OUT.mkdir(parents=True, exist_ok=True)
    extra = MAX_SHIFT + TAIL + 0.1
    songs, rendered = {}, {}
    for song in dict.fromkeys(maps.values()):
        if args.only and song not in args.only:
            continue
        if song.startswith('mus_'):
            mix, a, b, desc = render_emerald(song, cfg)
            marks, steady = [a, b], None
        elif song.startswith('rb_'):
            mix, marks, st = gb_music.render(get, song[3:], extra)
            steady = 'keep'
            desc = (f'pokered Music_{song[3:]}, {st["channels"]} channels, notes {st["notes"]}, loop frames '
                    f'{st["loop_frames"]}, per-channel loop frames {st["channel_loops"]}')
        else:
            kind, seq = ('dp', 'SEQ_' + song[3:].upper()) if song.startswith('dp_') else ('bw2', 'SEQ_BGM_' + song[4:].upper())
            mix, marks, st = ds_music.render(get, kind, seq, extra)
            steady = 'splice'
            desc = (f'{"Diamond" if kind == "dp" else "Black 2/White 2"} {seq}, {st["tracks"]} tracks, loop ticks '
                    f'{st["loop_ticks"]} (every track loops in {sorted(set(st["track_loops"].values()))}), notes '
                    f'{st["notes"]}, dropped {st["dropped"]}, channel mask {st["channel_mask"]}')
        songs[song] = finish(song, mix, marks, desc, args, steady)
        # The games ship some songs twice (Emerald's Rayquaza and Kyogre/Groudon MIDIs, BW2's roaming and static
        # legendary sequences are byte-identical): identical renders share one file.
        digest = hashlib.sha256((OUT / f'{song}.mp3').read_bytes()).hexdigest()
        if digest in rendered and rendered[digest] != song:
            (OUT / f'{song}.mp3').unlink()
            songs[song]['src'] = songs[rendered[digest]]['src']
            print(f'  {song} renders identically to {rendered[digest]}; sharing its file')
        rendered.setdefault(digest, song)
    if args.only:
        return
    DATA.write_text(json.dumps(dict(songs=songs, maps=maps, sources=sources), indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
