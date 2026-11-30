"""Diamond/Pearl and Black 2/White 2 music for export-music.py: Nitro sound sequences played the way the DS's ARM7
sound driver plays them.

Data:
  - Diamond/Pearl: pret/pokediamond's files/data/sound/sound_data.sdat (the game's own sound archive): the SEQ, BANK,
    WAVEARC and PLAYER info records, the FAT, and the SSEQ / SBNK / SWAR files they point to.
  - Black 2/White 2: fuddlesworth/pokebw2's res/sound tree, which keeps the same data as text: sequences as SSEQ
    command text (assembled back to bytes here with the mnemonic table of the repo's tools/data/sseq.py), banks as
    JSON (the SBNK instrument records), wave archives as one WAV per SWAV (PCM8/PCM16/IMA-ADPCM, ADPCM in the DS's own
    nibble layout) plus loop starts and timers in data.json.

Player: a port of the NITRO-SDK ARM7 driver as decompiled in pret/pokediamond (arm7/lib/src SND_seq.c,
SND_exChannel.c, SND_bank.c, SND_util.c, SND_channel.c, SND_main.c), with its tables (sLfoSinTable,
SNDi_DecibelSquareTable, sAttackCoeffTable, sChannelAllocationOrder, sSampleDataShiftTable) read from
arm7/asm/wram2.s: the 5.2095 ms interval loop (UpdateExChannel -> SeqMain -> ExChannelMain), the 240-per-tick tempo
counter, every sequence command (notes with note-wait/tie/portamento, rests, jumps/calls/loops, variables and
conditionals, volume/expression/pan/transpose/bend/bend range/priority, envelope overrides, modulation/LFO, sweep),
channel allocation by priority and volume over the player's channel mask, per-channel ADSR in the driver's
attenuation units, LFO and sweep, and the decibel -> (volume, divider) and pitch -> timer conversions.
The BIOS's pitch and volume tables (SVC_GetPitchTable / SVC_GetVolumeTable) are not in the decomp and are generated
from their definitions (2^(i/768) and 10^(dB/20) scaled for each divider), which agree with the BIOS to within one
step. Hardware channels play at 16756991 / timer Hz with no interpolation (as the DS mixer does), PSG duty 0-7 and
the 15-bit noise LFSR, volume * (1 / divider) and 0-127 linear pan.
"""
import json, math, re, struct
import numpy as np

DIAMOND_REV = 'b623abef1b4dfe204ca50aab42447ac00c134290'
DIAMOND = f'https://raw.githubusercontent.com/pret/pokediamond/{DIAMOND_REV}/'
BW2_REV = 'd2cde5a8c886ee729c29145064dfff6f1fe558e6'
BW2 = f'https://raw.githubusercontent.com/fuddlesworth/pokebw2/{BW2_REV}/'
RATE = 44100
CLOCK = 33513982
TIMER_CLOCK = CLOCK // 2                       # 16756991: a channel timer's clock
INTERVAL = 0xAA8 * 64 / CLOCK                  # SND_PROC_INTERVAL: 5.2095 ms
TIMER_RATE = 240
SYNC_START, SYNC_STOP, SYNC_TIMER, SYNC_VOLUME, SYNC_PAN = 1, 2, 4, 8, 16
ENV_ATTACK, ENV_DECAY, ENV_SUSTAIN, ENV_RELEASE = 0, 1, 2, 3
INST_PCM, INST_PSG, INST_NOISE, INST_DIRECTPCM, INST_DUMMY, INST_DRUMS, INST_SPLIT = 1, 2, 3, 4, 5, 16, 17
LFO_PITCH, LFO_VOLUME, LFO_PAN = 0, 1, 2
MAX_CALL = 3
TYPE_PCM, TYPE_PSG, TYPE_NOISE = 0, 1, 2


# ---------------------------------------------------------------- driver tables

def wram_table(src, name):
    body = re.search(name + r':\n(.*?)(?:\n\s*\.global|\Z)', src, re.S).group(1)
    return [int(v, 0) for v in re.findall(r'\.(?:byte|short)\s+(-?\w+)', body)]


class Tables:
    def __init__(self, get):
        src = get(DIAMOND, 'arm7/asm/wram2.s').read_text(encoding='utf-8')
        self.sin = wram_table(src, 'sLfoSinTable')[:33]
        self.db2 = wram_table(src, 'SNDi_DecibelSquareTable')[:128]
        self.shift = wram_table(src, 'sSampleDataShiftTable')[:4]
        self.order = wram_table(src, 'sChannelAllocationOrder')[:16]
        self.attack = wram_table(src, 'sAttackCoeffTable')[:19]
        for f in ('SND_seq.c', 'SND_exChannel.c', 'SND_bank.c', 'SND_util.c', 'SND_channel.c', 'SND_main.c'):
            get(DIAMOND, 'arm7/lib/src/' + f)               # the driver this module ports, recorded as sources
        self.pitch = [int(65536 * (2 ** (i / 768) - 1)) for i in range(768)]
        mult = lambda v: 1 if v >= -60 else 2 if v >= -120 else 4 if v >= -240 else 16
        self.vol = [min(127, round(127 * 10 ** ((i - 723) / 200) * mult(i - 723))) for i in range(724)]

    def calc_timer(self, timer, pitch):
        octave, p = 0, -pitch
        while p < 0:
            octave -= 1
            p += 768
        while p >= 768:
            octave += 1
            p -= 768
        result = (self.pitch[p] + 0x10000) * timer
        shift = octave - 16
        if shift <= 0:
            result >>= -shift
        elif shift < 32:
            if result & (~0 << (32 - shift)) & 0xFFFFFFFFFFFFFFFF:
                return 0xFFFF
            result <<= shift
        else:
            return 0xFFFF
        return max(0x10, min(0xFFFF, result))

    def calc_volume(self, value):
        value = max(-723, min(0, value))
        div = 3 if value < -240 else 2 if value < -120 else 1 if value < -60 else 0
        return self.vol[value + 723] | (div << 8)

    def sin_idx(self, x):
        if x < 0x20:
            return self.sin[x]
        if x < 0x40:
            return self.sin[0x40 - x]
        if x < 0x60:
            return -self.sin[x - 0x40]
        return -self.sin[0x20 - (x - 0x60)]


_rand = [0x12345678]


def calc_random():
    _rand[0] = (_rand[0] * 1664525 + 1013904223) & 0xFFFFFFFF
    return _rand[0] >> 16


# ---------------------------------------------------------------- waves

STEPS = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
         107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
         876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
         5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385,
         24623, 27086, 29794, 32767]
INDEX = [-1, -1, -1, -1, 2, 4, 6, 8]


def decode_adpcm(data):
    """DS IMA-ADPCM: 4-byte header (initial sample, step index), then low-nibble-first codes (hardware clamps)."""
    sample, index = struct.unpack_from('<hB', data, 0)
    body = np.frombuffer(data, np.uint8, offset=4)
    nib = np.empty(len(body) * 2, np.uint8)
    nib[0::2], nib[1::2] = body & 15, body >> 4
    out = np.empty(len(nib), np.float32)
    for i, n in enumerate(nib.tolist()):
        step = STEPS[index]
        diff = step >> 3
        if n & 1:
            diff += step >> 2
        if n & 2:
            diff += step >> 1
        if n & 4:
            diff += step
        sample = max(-0x7FFF, sample - diff) if n & 8 else min(0x7FFF, sample + diff)
        index = max(0, min(88, index + INDEX[n & 7]))
        out[i] = sample
    return out


class Wave:
    def __init__(self, pcm, loop, loop_start, timer):
        self.pcm, self.loop, self.loop_start, self.timer = pcm, loop, loop_start, timer
        self.size = len(pcm)


def swav(raw, ofs, end):
    fmt, loop, rate, timer, start, length = struct.unpack_from('<BBHHHI', raw, ofs)
    data = raw[ofs + 12:ofs + 12 + (start + length) * 4]
    if fmt == 0:
        pcm = np.frombuffer(data, np.int8).astype(np.float32) * 256
        ls = start * 4
    elif fmt == 1:
        pcm = np.frombuffer(data, '<i2').astype(np.float32)
        ls = start * 2
    else:
        pcm = decode_adpcm(data)
        ls = max(0, (start - 1) * 8)
    return Wave(pcm, bool(loop), ls, timer)


class SwarArchive:
    def __init__(self, raw):
        self.raw = raw
        count = struct.unpack_from('<I', raw, 0x38)[0]
        self.offsets = list(struct.unpack_from(f'<{count}I', raw, 0x3C))
        self.cache = {}

    def __len__(self):
        return len(self.offsets)

    def wave(self, i):
        if i not in self.cache:
            self.cache[i] = swav(self.raw, self.offsets[i], None)
        return self.cache[i]


def read_wav(raw, loop_start, timer):
    """A pokebw2 wave: its WAV (8/16-bit PCM or IMA-ADPCM blocks) and data.json's loop_start / timer."""
    assert raw[:4] == b'RIFF' and raw[8:12] == b'WAVE'
    chunks, pos = {}, 12
    while pos + 8 <= len(raw):
        kind, size = raw[pos:pos + 4], struct.unpack_from('<I', raw, pos + 4)[0]
        chunks.setdefault(kind, raw[pos + 8:pos + 8 + size])
        pos += 8 + size + (size & 1)
    tag, ch, rate, _, align, bits = struct.unpack_from('<HHIIHH', chunks[b'fmt '])
    data = chunks[b'data']
    if tag == 1 and bits == 8:
        pcm = (np.frombuffer(data, np.uint8).astype(np.float32) - 128) * 256
    elif tag == 1:
        pcm = np.frombuffer(data[:len(data) // 2 * 2], '<i2').astype(np.float32)
    else:
        joined = bytearray(data[:align])
        for s in range(align, len(data), align):
            joined += data[s + 4:s + align]
        pcm = decode_adpcm(bytes(joined))
    return Wave(pcm, loop_start is not None, loop_start or 0, timer or TIMER_CLOCK // rate)


# ---------------------------------------------------------------- banks: {program: instrument record}

def inst_param(raw, ofs):
    """SNDInstParam: wave[2] (wave, wave archive slot; duty for PSG), root key, ADSR, pan."""
    w0, w1, root, a, d, s, r, pan = struct.unpack_from('<HHBBBBBB', raw, ofs)
    return dict(wave=(w0, w1), root=root, attack=a, decay=d, sustain=s, release=r, pan=pan)


def sbnk(raw):
    count = struct.unpack_from('<I', raw, 0x38)[0]
    progs = {}
    for i in range(count):
        typ, off = raw[0x3C + i * 4], struct.unpack_from('<H', raw, 0x3C + i * 4 + 1)[0]
        if typ in (INST_PCM, INST_PSG, INST_NOISE, INST_DIRECTPCM, INST_DUMMY):
            progs[i] = (typ, inst_param(raw, off))
        elif typ == INST_DRUMS:
            lo, hi = raw[off], raw[off + 1]
            progs[i] = (typ, lo, hi, [(raw[off + 2 + k * 12], inst_param(raw, off + 4 + k * 12)) for k in range(hi - lo + 1)])
        elif typ == INST_SPLIT:
            keys = list(raw[off:off + 8])
            n = sum(1 for k in keys if k)
            progs[i] = (typ, keys, [(raw[off + 8 + k * 12], inst_param(raw, off + 10 + k * 12)) for k in range(n)])
    return progs


def key_num(k):
    if isinstance(k, int):
        return k
    m = re.fullmatch(r'([A-G]s?)(m?)(\d+)', k)
    names = ['C', 'Cs', 'D', 'Ds', 'E', 'F', 'Fs', 'G', 'Gs', 'A', 'As', 'B']
    octave = -int(m.group(3)) if m.group(2) else int(m.group(3))
    return (octave + 1) * 12 + names.index(m.group(1))


def parse_key(s):
    return int(s, 0) if re.fullmatch(r'-?\d+|0x[0-9a-fA-F]+', s) else key_num(s)


def bw2_bank(js, arcs):
    """A pokebw2 bank's JSON as SBNK records; wave archives are named by constant, mapped to the bank's four slots."""
    def one(e):
        typ = {'wave': INST_PCM, 'psg': INST_PSG, 'noise': INST_NOISE}[e['type']]
        if typ == INST_PCM:
            w = (e['wave'], arcs.index(e['wave_archive']))
        elif typ == INST_PSG:
            w = (e['duty'], 0)
        else:
            w = (0, 0)
        return typ, dict(wave=w, root=key_num(e['base_key']), attack=e['attack'], decay=e['decay'],
                         sustain=e['sustain'], release=e['release'], pan=e['pan'])
    progs = {}
    for e in js.get('instruments', []):
        if 'program' not in e:
            continue
        nums = e['program'] if isinstance(e['program'], list) else [e['program']]
        if e['type'] == 'drums':
            first = key_num(e['first_key'])
            rec = (INST_DRUMS, first, first + len(e['keys']) - 1, [one(k) for k in e['keys']])
        elif e['type'] == 'split':
            keys = [key_num(r['up_to']) for r in e['regions']] + [0] * (8 - len(e['regions']))
            rec = (INST_SPLIT, keys, [one(r) for r in e['regions']])
        else:
            rec = one(e)
        for p in nums:
            progs[p] = rec
    return progs


def read_inst(bank, program, key):
    """SND_ReadInstData: (type, param) or None."""
    rec = bank['programs'].get(program)
    if rec is None:
        return None
    if rec[0] == INST_DRUMS:
        _, lo, hi, insts = rec
        if key < lo or key > hi:
            return None
        return insts[key - lo]
    if rec[0] == INST_SPLIT:
        keys, insts = rec[1], rec[2]
        i = 0
        while key > keys[i]:
            i += 1
            if i >= 8:
                return None
        return insts[i] if i < len(insts) else None
    return rec


# ---------------------------------------------------------------- sources

class Sdat:
    def __init__(self, raw):
        self.raw = raw
        symb, _, info, _, fat, _ = struct.unpack_from('<IIIIII', raw, 16)
        self.symb, self.info, self.fat = symb, info, fat

    def names(self, rec):
        off = struct.unpack_from('<I', self.raw, self.symb + 8 + rec * 4)[0]
        n = struct.unpack_from('<I', self.raw, self.symb + off)[0]
        out = []
        for i in range(n):
            o = struct.unpack_from('<I', self.raw, self.symb + off + 4 + i * 4)[0]
            out.append(self.raw[self.symb + o:self.raw.index(b'\0', self.symb + o)].decode() if o else None)
        return out

    def record(self, rec, i):
        off = struct.unpack_from('<I', self.raw, self.info + 8 + rec * 4)[0]
        return self.info + struct.unpack_from('<I', self.raw, self.info + off + 4 + i * 4)[0]

    def file(self, fid):
        o, size = struct.unpack_from('<II', self.raw, self.fat + 12 + fid * 16)
        return self.raw[o:o + size]


def dp_song(get, name):
    """(sequence data, bank, player volume, channel priority, channel mask) for an SEQ_* of Diamond's archive."""
    sd = Sdat(get(DIAMOND, 'files/data/sound/sound_data.sdat').read_bytes())
    i = sd.names(0).index(name)
    fid, _, bank_id, vol, cpr, ppr, ply = struct.unpack_from('<HHHBBBB', sd.raw, sd.record(0, i))
    sseq = sd.file(fid)
    data = sseq[struct.unpack_from('<I', sseq, 0x18)[0]:]
    bfid, _, *wa = struct.unpack_from('<HH4H', sd.raw, sd.record(2, bank_id))
    arcs = []
    for w in wa:
        if w == 0xFFFF:
            arcs.append(None)
        else:
            wfid = struct.unpack_from('<I', sd.raw, sd.record(3, w))[0] & 0xFFFFFF
            arcs.append(SwarArchive(sd.file(wfid)))
    mask = struct.unpack_from('<BBH', sd.raw, sd.record(4, ply))[2]
    return data, dict(programs=sbnk(sd.file(bfid)), arcs=arcs), vol, cpr, mask


# pokebw2's sound tree: res/sound/<kind>/<category>/<name>, named by constants such as BANK_MUS_WB_VS_RAI
def bw2_path(kind, const):
    cat, _, name = const.split('_', 1)[1].partition('_')
    return f'res/sound/{kind}/{cat.lower()}/{name.lower()}'


SSEQ_OPS = {  # tools/data/sseq.py's mnemonics -> (byte, argument kinds)
    'rest': (0x80, ('var',)), 'program': (0x81, ('var',)), 'open_track': (0x93, ('u8', 'label')),
    'jump': (0x94, ('label',)), 'call': (0x95, ('label',)),
    'set_var': (0xB0, ('u8', 's16')), 'add_var': (0xB1, ('u8', 's16')), 'sub_var': (0xB2, ('u8', 's16')),
    'mul_var': (0xB3, ('u8', 's16')), 'div_var': (0xB4, ('u8', 's16')), 'shift_var': (0xB5, ('u8', 's16')),
    'random_var': (0xB6, ('u8', 's16')), 'var_b7': (0xB7, ('u8', 's16')), 'cmp_eq': (0xB8, ('u8', 's16')),
    'cmp_ge': (0xB9, ('u8', 's16')), 'cmp_gt': (0xBA, ('u8', 's16')), 'cmp_le': (0xBB, ('u8', 's16')),
    'cmp_lt': (0xBC, ('u8', 's16')), 'cmp_ne': (0xBD, ('u8', 's16')),
    'pan': (0xC0, ('u8',)), 'volume': (0xC1, ('u8',)), 'master_volume': (0xC2, ('u8',)), 'transpose': (0xC3, ('s8',)),
    'pitch_bend': (0xC4, ('s8',)), 'bend_range': (0xC5, ('u8',)), 'priority': (0xC6, ('u8',)),
    'note_wait': (0xC7, ('u8',)), 'tie': (0xC8, ('u8',)), 'portamento_key': (0xC9, ('key',)),
    'mod_depth': (0xCA, ('u8',)), 'mod_speed': (0xCB, ('u8',)), 'mod_type': (0xCC, ('u8',)),
    'mod_range': (0xCD, ('u8',)), 'portamento': (0xCE, ('u8',)), 'portamento_time': (0xCF, ('u8',)),
    'attack': (0xD0, ('u8',)), 'decay': (0xD1, ('u8',)), 'sustain': (0xD2, ('u8',)), 'release': (0xD3, ('u8',)),
    'loop_start': (0xD4, ('u8',)), 'expression': (0xD5, ('u8',)), 'print_var': (0xD6, ('u8',)),
    'mod_delay': (0xE0, ('s16',)), 'tempo': (0xE1, ('s16',)), 'sweep_pitch': (0xE3, ('s16',)),
    'loop_end': (0xFC, ()), 'return': (0xFD, ()), 'alloc_tracks': (0xFE, ('u16',)), 'end': (0xFF, ()),
}
PREFIX = {'random': 0xA0, 'from_var': 0xA1, 'if': 0xA2}


def var_bytes(v, length=0):
    groups = [v & 0x7F]
    v >>= 7
    while v:
        groups.append(v & 0x7F)
        v >>= 7
    groups += [0] * (length - len(groups))
    groups.reverse()
    return bytes(g | 0x80 for g in groups[:-1]) + bytes(groups[-1:])


def assemble(text):
    """pokebw2 sequence text -> SSEQ data bytes (offsets relative to the data, as the driver's track base)."""
    stmts = []
    for raw in text.splitlines():
        line = raw.split(';', 1)[0].strip()
        if not line:
            continue
        if line.endswith(':'):
            stmts.append(('label', line[:-1], None))
            continue
        words = line.split(None, 1)
        prefix = None
        if words[0] in PREFIX:
            prefix, words = words[0], words[1].split(None, 1)
        args = [a.strip() for a in words[1].split(',')] if len(words) > 1 else []
        stmts.append((prefix, words[0], args))

    def encode(prefix, name, args, labels):
        if name == '.byte':
            return bytes(int(a, 0) for a in args)
        if name == 'note':
            byte, kinds, args = parse_key(args[0]), ('u8', 'var'), args[1:]
        else:
            byte, kinds = SSEQ_OPS[name]
        if prefix in ('random', 'from_var'):
            kinds = kinds[:-1] + (('s16', 's16') if prefix == 'random' else ('u8',))
        out = bytearray([PREFIX[prefix]] if prefix else [])
        out.append(byte)
        for kind, a in zip(kinds, args):
            if kind == 'var':
                v, _, n = a.partition('@')
                out += var_bytes(int(v, 0), int(n or 0))
            elif kind == 'key':
                out.append(parse_key(a))
            elif kind == 'u8':
                out += struct.pack('<B', int(a, 0))
            elif kind == 's8':
                out += struct.pack('<b', int(a, 0))
            elif kind == 's16':
                out += struct.pack('<h', int(a, 0))
            elif kind == 'u16':
                out += struct.pack('<H', int(a, 0))
            else:
                out += (labels or {}).get(a, 0).to_bytes(3, 'little')
        return bytes(out)

    labels, pos = {}, 0
    for p, name, args in stmts:
        if p == 'label':
            labels[name] = pos
        else:
            pos += len(encode(p, name, args, None))
    return b''.join(encode(p, n, a, labels) for p, n, a in stmts if p != 'label'), labels


def bw2_song(get, seq):
    """(sequence data, bank, volume, channel priority, channel mask, labels) for a pokebw2 SEQ_BGM_* sequence."""
    folder = f'res/sound/sequences/bgm/{seq[len("SEQ_BGM_"):].lower()}'
    info = json.loads(get(BW2, folder + '/data.json').read_text(encoding='utf-8'))
    if 'file' in info:
        folder = f'res/sound/sequences/bgm/{info["file"][len("SEQ_BGM_"):].lower()}'
    data, labels = assemble(get(BW2, folder + '/sequence.s').read_text(encoding='utf-8'))
    bank_dir = bw2_path('banks', info['bank'])
    bank = json.loads(get(BW2, bank_dir + '/data.json').read_text(encoding='utf-8'))
    if 'file' in bank:
        bank = json.loads(get(BW2, bw2_path('banks', bank['file']) + '/data.json').read_text(encoding='utf-8')) | {
            'wave_archives': bank['wave_archives']}
    arcs = []
    for const in bank['wave_archives']:
        arcs.append(None if const is None else Bw2Archive(get, const))
    players = json.loads(get(BW2, 'res/sound/players.json').read_text(encoding='utf-8'))
    mask = sum(1 << c for c in players[info['player']]['channels'])
    return data, dict(programs=bw2_bank(bank, bank['wave_archives']), arcs=arcs), info['volume'], \
        info['channel_priority'], mask


class Bw2Archive:
    def __init__(self, get, const):
        folder = bw2_path('wave_archives', const)
        meta = json.loads(get(BW2, folder + '/data.json').read_text(encoding='utf-8'))
        if 'file' in meta:
            folder = bw2_path('wave_archives', meta['file'])
            meta = json.loads(get(BW2, folder + '/data.json').read_text(encoding='utf-8'))
        self.get, self.folder, self.meta, self.cache = get, folder, meta['waves'], {}

    def __len__(self):
        return len(self.meta)

    def wave(self, i):
        if i not in self.cache:
            m = self.meta[i]
            self.cache[i] = read_wav(self.get(BW2, f'{self.folder}/{i:03d}.wav').read_bytes(), m.get('loop_start'), m.get('timer'))
        return self.cache[i]


# ---------------------------------------------------------------- driver

class LfoParam:
    __slots__ = ('target', 'depth', 'range', 'speed', 'delay')

    def __init__(self):
        self.target, self.depth, self.range, self.speed, self.delay = LFO_PITCH, 0, 1, 16, 0

    def copy(self):
        o = LfoParam()
        o.target, o.depth, o.range, o.speed, o.delay = self.target, self.depth, self.range, self.speed, self.delay
        return o


class ExChannel:
    def __init__(self, i):
        self.id, self.active, self.start, self.sync = i, False, False, 0
        self.priority, self.volume, self.timer, self.pan = 0, 0, 0, 0
        self.track = None
        self.type, self.wave, self.duty, self.base_timer = TYPE_PCM, None, 0, 0
        self.lfo, self.lfo_counter, self.lfo_delay_counter = LfoParam(), 0, 0
        self.hw_active, self.hw_pos, self.hw_vol, self.hw_div, self.hw_timer, self.hw_pan = False, 0.0, 0, 0, 0, 64
        self.hw_type, self.hw_wave, self.hw_duty = TYPE_PCM, None, 0
        self.setup(None, 0)
        self.env_attenuation, self.env_status = 0, ENV_RELEASE

    def setup(self, track, priority):
        self.track, self.length, self.priority, self.volume = track, 0, priority, 127
        self.start, self.auto_sweep = False, True
        self.midi_key = self.root_key = 60
        self.velocity, self.init_pan = 127, 0
        self.user_decay = self.user_decay2 = self.user_pitch = self.user_pan = 0
        self.pan_range = 127
        self.sweep_pitch = self.sweep_length = self.sweep_counter = 0
        self.env_attack = self.env_decay = self.env_sustain = self.env_release = 0
        self.lfo = LfoParam()


class Track:
    def __init__(self):
        self.base = None
        self.cur = None
        self.note_wait, self.muted, self.tie, self.note_finish_wait, self.portamento, self.cmp = True, False, False, False, False, True
        self.mask_flag = False
        self.stack, self.loops = [], []
        self.program, self.priority, self.volume, self.expression, self.ext_fader = 0, 64, 127, 127, 0
        self.pan = self.ext_pan = self.pitch_bend = self.ext_pitch = 0
        self.env_attack = self.env_decay = self.env_sustain = self.env_release = 255
        self.pan_range, self.bend_range, self.portamento_key, self.portamento_time = 127, 2, 60, 0
        self.sweep_pitch, self.transpose, self.channel_mask = 0, 0, 0xFFFF
        self.mod = LfoParam()
        self.wait = 0
        self.channels = []


class Player:
    """One SNDPlayer with its tracks and the 16 hardware channels, rendering its output interval by interval."""

    def __init__(self, tables, data, bank, volume, prio, mask):
        self.t, self.data, self.bank = tables, data, bank
        self.channels = [ExChannel(i) for i in range(16)]
        self.mask = mask
        self.tempo, self.tempo_ratio, self.tempo_counter, self.volume, self.prio = 120, 256, TIMER_RATE, 127, prio
        self.ext_fader = tables.db2[volume]          # the sequence info's volume, as NNS applies it to the player
        self.vars = [-1] * 16 + [-1] * 16
        self.tracks = [None] * 16
        self.tick = 0
        self.first_seen = [{} for _ in range(16)]  # per track: data offset -> first tick a command there ran
        self.jumps = [[] for _ in range(16)]       # per track: (tick, target) of unconditional jumps
        self.notes = 0
        self.dropped = 0
        self.alive = True
        t0 = Track()
        t0.base, t0.cur = data, 0
        self.tracks[0] = t0
        if data[0] == 0xFE:
            m = struct.unpack_from('<H', data, 1)[0] >> 1
            t0.cur = 3
            n = 1
            while m:
                if m & 1:
                    self.tracks[n] = Track()
                n, m = n + 1, m >> 1

    # ---- exchannel
    def set_attack(self, c, a):
        c.env_attack = 255 - a if a < 109 else self.t.attack[127 - a]

    @staticmethod
    def decay_coeff(v):
        if v == 127:
            return 0xFFFF
        if v == 126:
            return 0x3C00
        if v < 50:
            return v * 2 + 1
        return 0x1E00 // (126 - v)

    def callback(self, c, status):
        tr = c.track
        if tr is None:
            if status == 1:
                c.priority = 0
            return
        if status == 1:
            c.priority = 0
            c.track = None
        if c in tr.channels:
            tr.channels.remove(c)

    def alloc(self, mask, prio, flags, track):
        prev = None
        for cand in self.t.order:
            if mask & (1 << cand):
                c = self.channels[cand]
                if prev is None:
                    prev = c
                    continue
                if c.priority > prev.priority:
                    continue
                if c.priority != prev.priority or self.vol_cmp(prev, c) < 0:
                    prev = c
        if prev is None or prio < prev.priority:
            return None
        self.callback(prev, 0)
        prev.sync, prev.active = SYNC_STOP, False
        prev.setup(track, prio)
        self.set_attack(prev, 127)
        prev.env_decay = prev.env_release = self.decay_coeff(127)
        prev.env_sustain = 127
        return prev

    def vol_cmp(self, a, b):
        va = ((a.volume & 0xFF) << 4) >> self.t.shift[a.volume >> 8]
        vb = ((b.volume & 0xFF) << 4) >> self.t.shift[b.volume >> 8]
        if va != vb:
            return 1 if va < vb else -1
        return 0

    def note_on(self, c, key, velocity, length, inst):
        typ, p = inst
        release = p['release']
        if release == 0xFF:
            length, release = -1, 0
        if typ in (INST_PCM, INST_DIRECTPCM):
            arc = self.bank['arcs'][p['wave'][1]]
            if arc is None or p['wave'][0] >= len(arc):
                return False
            w = arc.wave(p['wave'][0])
            c.type, c.wave, c.base_timer = TYPE_PCM, w, w.timer
        elif typ == INST_PSG:
            if not 8 <= c.id <= 13:
                return False
            c.type, c.duty, c.base_timer = TYPE_PSG, p['wave'][0], 8006
        elif typ == INST_NOISE:
            if not 14 <= c.id <= 15:
                return False
            c.type, c.base_timer = TYPE_NOISE, 8006
        else:
            return False
        c.env_attenuation, c.env_status, c.length = -92544, ENV_ATTACK, length
        c.lfo_counter = c.lfo_delay_counter = 0
        c.start = c.active = True
        c.midi_key, c.root_key, c.velocity = key, p['root'], velocity
        self.set_attack(c, p['attack'])
        c.env_decay = self.decay_coeff(p['decay'])
        c.env_sustain = p['sustain']
        c.env_release = self.decay_coeff(release)
        c.init_pan = p['pan'] - 0x40
        return True

    def lfo_value(self, c):
        lp = c.lfo
        if lp.depth == 0 or c.lfo_delay_counter < lp.delay:
            return 0
        return self.t.sin_idx(c.lfo_counter >> 8) * lp.depth * lp.range

    def update_lfo(self, c):
        if c.lfo_delay_counter < c.lfo.delay:
            c.lfo_delay_counter += 1
        else:
            tmp = ((c.lfo_counter + (c.lfo.speed << 6)) >> 8)
            while tmp >= 0x80:
                tmp -= 0x80
            c.lfo_counter = ((c.lfo_counter + (c.lfo.speed << 6)) & 0xFF) | (tmp << 8)

    def ex_main(self):
        t = self.t
        for c in self.channels:
            if not c.active:
                continue
            if c.start:
                c.sync |= SYNC_START
                c.start = False
            elif not c.hw_active:
                self.callback(c, 1)
                c.priority = 0
                c.volume, c.active = 0, False
                continue
            vol = t.db2[c.velocity]
            pitch = (c.midi_key - c.root_key) * 0x40
            # envelope (step)
            if c.env_status == ENV_ATTACK:
                c.env_attenuation = -((-c.env_attenuation * c.env_attack) >> 8)
                if c.env_attenuation == 0:
                    c.env_status = ENV_DECAY
            elif c.env_status == ENV_DECAY:
                sustain = t.db2[c.env_sustain] << 7
                c.env_attenuation -= c.env_decay
                if c.env_attenuation <= sustain:
                    c.env_attenuation, c.env_status = sustain, ENV_SUSTAIN
            elif c.env_status == ENV_RELEASE:
                c.env_attenuation -= c.env_release
            vol += c.env_attenuation >> 7
            # sweep
            if c.sweep_pitch and c.sweep_counter < c.sweep_length:
                q = c.sweep_pitch * (c.sweep_length - c.sweep_counter)
                pitch += abs(q) // c.sweep_length * (1 if q >= 0 else -1)   # C division truncates
                if c.auto_sweep:
                    c.sweep_counter += 1
            vol += c.user_decay + c.user_decay2
            pitch += c.user_pitch
            lfo = self.lfo_value(c)
            if lfo:
                lfo *= 60 if c.lfo.target == LFO_VOLUME else 64
                lfo >>= 14
            self.update_lfo(c)
            pan = 0
            if c.lfo.target == LFO_VOLUME:
                if vol > -0x8000:
                    vol += lfo
            elif c.lfo.target == LFO_PAN:
                pan += lfo
            else:
                pitch += lfo
            pan += c.init_pan
            if c.pan_range != 127:
                pan = (pan * c.pan_range + 0x40) >> 7
            pan += c.user_pan
            if c.env_status == ENV_RELEASE and vol <= -723:
                c.sync = SYNC_STOP
                self.callback(c, 1)
                c.priority = 0
                c.volume, c.active = 0, False
                continue
            vol = t.calc_volume(vol)
            timer = t.calc_timer(c.base_timer, pitch)
            if c.type == TYPE_PSG:
                timer &= 0xFFFC
            pan = max(0, min(127, pan + 0x40))
            if vol != c.volume:
                c.volume, c.sync = vol, c.sync | SYNC_VOLUME
            if timer != c.timer:
                c.timer, c.sync = timer, c.sync | SYNC_TIMER
            if pan != c.pan:
                c.pan, c.sync = pan, c.sync | SYNC_PAN

    def update_hw(self):
        """SND_UpdateExChannel: the register writes the previous ExChannelMain asked for."""
        for c in self.channels:
            if not c.sync:
                continue
            if c.sync & SYNC_STOP:
                c.hw_active = False
            if c.sync & SYNC_START:
                c.hw_active, c.hw_pos = True, 0.0
                c.hw_type, c.hw_wave, c.hw_duty = c.type, c.wave, c.duty
                c.hw_vol, c.hw_div, c.hw_timer, c.hw_pan = c.volume & 0xFF, c.volume >> 8, c.timer, c.pan
                c.hw_lfsr = 0
            else:
                if c.sync & SYNC_TIMER:
                    c.hw_timer = c.timer
                if c.sync & SYNC_VOLUME:
                    c.hw_vol, c.hw_div = c.volume & 0xFF, c.volume >> 8
                if c.sync & SYNC_PAN:
                    c.hw_pan = c.pan
            c.sync = 0

    # ---- sequencer
    def track_update_channels(self, tr, release):
        t = self.t
        vol = t.db2[tr.volume] + t.db2[tr.expression] + t.db2[self.volume]
        fader = tr.ext_fader + self.ext_fader
        pitch = (tr.pitch_bend * (tr.bend_range << 6)) >> 7
        pitch += tr.ext_pitch
        pan = tr.pan
        if tr.pan_range != 127:
            pan = (pan * tr.pan_range + 0x40) >> 7
        pan += tr.ext_pan
        vol, fader, pan = max(vol, -0x8000), max(fader, -0x8000), max(-128, min(127, pan))
        for c in list(tr.channels):
            c.user_decay2 = fader
            if c.env_status == ENV_RELEASE:
                continue
            c.user_decay, c.user_pitch, c.user_pan, c.pan_range = vol, pitch, pan, tr.pan_range
            c.lfo = tr.mod.copy()
            if c.length == 0 and release:
                c.priority = 1
                c.env_status = ENV_RELEASE

    def track_release(self, tr, release):
        self.track_update_channels(tr, 0)
        for c in tr.channels:
            if c.active:
                if release >= 0:
                    c.env_release = self.decay_coeff(release & 0xFF)
                c.priority = 1
                c.env_status = ENV_RELEASE

    def track_free(self, tr):
        for c in tr.channels:
            c.track = None
        tr.channels = []

    def play_note(self, tr, key, velocity, length):
        c = None
        if tr.tie and tr.channels:
            c = tr.channels[0]
            c.midi_key, c.velocity = key, velocity
        if c is None:
            inst = read_inst(self.bank, tr.program, key)
            if inst is None:
                return
            allowed = {INST_PCM: 0xFFFF, INST_DIRECTPCM: 0xFFFF, INST_PSG: 0x3F00, INST_NOISE: 0xC000}.get(inst[0])
            if allowed is None:
                return
            allowed &= tr.channel_mask & self.mask
            c = self.alloc(allowed, self.prio + tr.priority, tr.mask_flag, tr)
            if c is None:
                self.dropped += 1
                return
            if not self.note_on(c, key, velocity, -1 if tr.tie else length, inst):
                c.priority, c.track = 0, None
                return
            tr.channels.insert(0, c)
            self.notes += 1
        if tr.env_attack != 0xFF:
            self.set_attack(c, tr.env_attack)
        if tr.env_decay != 0xFF:
            c.env_decay = self.decay_coeff(tr.env_decay)
        if tr.env_sustain != 0xFF:
            c.env_sustain = tr.env_sustain
        if tr.env_release != 0xFF:
            c.env_release = self.decay_coeff(tr.env_release)
        c.sweep_pitch = tr.sweep_pitch
        if tr.portamento:
            c.sweep_pitch += (tr.portamento_key - key) << 6
        if tr.portamento_time == 0:
            c.sweep_length, c.auto_sweep = length, False
        else:
            swp = tr.portamento_time * tr.portamento_time * abs(c.sweep_pitch)
            c.sweep_length = swp >> 11
        c.sweep_counter = 0

    def u8(self, tr):
        v = self.data[tr.cur]
        tr.cur += 1
        return v

    def u16(self, tr):
        return self.u8(tr) | self.u8(tr) << 8

    def u24(self, tr):
        return self.u8(tr) | self.u8(tr) << 8 | self.u8(tr) << 16

    def vlv(self, tr):
        v = 0
        while True:
            b = self.u8(tr)
            v = (v << 7) | (b & 0x7F)
            if not b & 0x80:
                return v

    def value(self, tr, kind):
        if kind == 'u8':
            return self.u8(tr)
        if kind == 'u16':
            return self.u16(tr)
        if kind == 'vlv':
            return self.vlv(tr)
        if kind == 'var':
            return self.vars[self.u8(tr)]
        lo = self.u16(tr)
        lo = lo - 0x10000 if lo & 0x8000 else lo
        hi = self.u16(tr)
        hi = hi - 0x10000 if hi & 0x8000 else hi
        return ((calc_random() * (hi - lo + 1)) >> 16) + lo

    def track_step(self, n, tr, play):
        for c in tr.channels:
            if c.length > 0:
                c.length -= 1
            if not c.auto_sweep and c.sweep_counter < c.sweep_length:
                c.sweep_counter += 1
        if tr.note_finish_wait:
            if tr.channels:
                return 0
            tr.note_finish_wait = False
        if tr.wait > 0:
            tr.wait -= 1
            if tr.wait > 0:
                return 0
        seen = self.first_seen[n]
        while tr.wait == 0 and not tr.note_finish_wait:
            seen.setdefault(tr.cur, self.tick)
            special, run = None, True
            cmd = self.u8(tr)
            if cmd == 0xA2:
                cmd, run = self.u8(tr), tr.cmp
            if cmd == 0xA0:
                cmd, special = self.u8(tr), 'ran'
            if cmd == 0xA1:
                cmd, special = self.u8(tr), 'var'
            if not cmd & 0x80:
                vel = self.u8(tr)
                length = self.value(tr, special or 'vlv')
                key = cmd + tr.transpose
                if not run:
                    continue
                key = max(0, min(127, key))
                if not tr.muted and play:
                    self.play_note(tr, key, vel, length if length > 0 else -1)
                tr.portamento_key = key
                if tr.note_wait:
                    tr.wait = length
                    if length == 0:
                        tr.note_finish_wait = True
                continue
            hi = cmd & 0xF0
            if hi == 0x80:
                par = self.value(tr, special or 'vlv')
                if run:
                    if cmd == 0x80:
                        tr.wait = par
                    elif cmd == 0x81 and par < 0x10000:
                        tr.program = par
            elif hi == 0x90:
                if cmd == 0x93:
                    idx, off = self.u8(tr), self.u24(tr)
                    if run and self.tracks[idx] is not None and self.tracks[idx] is not tr:
                        nt = self.tracks[idx]
                        self.track_release(nt, -1)
                        self.track_free(nt)
                        nt.base, nt.cur = self.data, off
                elif cmd == 0x94:
                    off = self.u24(tr)
                    if run:
                        self.jumps[n].append((self.tick, off))
                        tr.cur = off
                elif cmd == 0x95:
                    off = self.u24(tr)
                    if run and len(tr.stack) < MAX_CALL:
                        tr.stack.append(tr.cur)
                        tr.loops.append(0)
                        tr.cur = off
            elif hi in (0xC0, 0xD0):
                par = self.value(tr, special or 'u8') & 0xFF
                if not run:
                    continue
                s8 = par - 256 if par > 127 else par
                if cmd == 0xC1:
                    tr.volume = par
                elif cmd == 0xD5:
                    tr.expression = par
                elif cmd == 0xC2:
                    self.volume = par
                elif cmd == 0xC5:
                    tr.bend_range = par
                elif cmd == 0xC6:
                    tr.priority = par
                elif cmd == 0xC7:
                    tr.note_wait = bool(par)
                elif cmd == 0xCF:
                    tr.portamento_time = par
                elif cmd == 0xCA:
                    tr.mod.depth = par
                elif cmd == 0xCB:
                    tr.mod.speed = par
                elif cmd == 0xCC:
                    tr.mod.target = par
                elif cmd == 0xCD:
                    tr.mod.range = par
                elif cmd == 0xD0:
                    tr.env_attack = par
                elif cmd == 0xD1:
                    tr.env_decay = par
                elif cmd == 0xD2:
                    tr.env_sustain = par
                elif cmd == 0xD3:
                    tr.env_release = par
                elif cmd == 0xD4:
                    if len(tr.stack) < MAX_CALL:
                        tr.stack.append(tr.cur)
                        tr.loops.append(par)
                elif cmd == 0xC8:
                    tr.tie = bool(par)
                    self.track_release(tr, -1)
                    self.track_free(tr)
                elif cmd == 0xD7:
                    tr.muted = par != 0
                    if par == 2:
                        self.track_release(tr, -1)
                    elif par == 3:
                        self.track_release(tr, 127)
                        self.track_free(tr)
                elif cmd == 0xC9:
                    tr.portamento_key = (par + tr.transpose) & 0xFF
                    tr.portamento = True
                elif cmd == 0xCE:
                    tr.portamento = bool(par)
                elif cmd == 0xC3:
                    tr.transpose = s8
                elif cmd == 0xC4:
                    tr.pitch_bend = s8
                elif cmd == 0xC0:
                    tr.pan = par - 0x40
            elif hi == 0xE0:
                par = self.value(tr, special or 'u16')
                par = par - 0x10000 if par & 0x8000 else par
                if run:
                    if cmd == 0xE3:
                        tr.sweep_pitch = par
                    elif cmd == 0xE1:
                        self.tempo = par & 0xFFFF
                    elif cmd == 0xE0:
                        tr.mod.delay = par & 0xFFFF
            elif hi == 0xB0:
                var = self.u8(tr)
                par = self.value(tr, special or 'u16')
                par = par - 0x10000 if par & 0x8000 else par
                if run:
                    v = self.vars[var]
                    if cmd == 0xB0:
                        v = par
                    elif cmd == 0xB1:
                        v += par
                    elif cmd == 0xB2:
                        v -= par
                    elif cmd == 0xB3:
                        v *= par
                    elif cmd == 0xB4 and par:
                        v = int(v / par)
                    elif cmd == 0xB5:
                        v = v << par if par >= 0 else v >> -par
                    elif cmd == 0xB6:
                        r = (calc_random() * (abs(par) + 1)) >> 16
                        v = -r if par < 0 else r
                    elif cmd == 0xB8:
                        tr.cmp = v == par
                    elif cmd == 0xB9:
                        tr.cmp = v >= par
                    elif cmd == 0xBA:
                        tr.cmp = v > par
                    elif cmd == 0xBB:
                        tr.cmp = v <= par
                    elif cmd == 0xBC:
                        tr.cmp = v < par
                    elif cmd == 0xBD:
                        tr.cmp = v != par
                    v = ((v + 0x8000) & 0xFFFF) - 0x8000
                    self.vars[var] = v
            elif hi == 0xF0:
                if not run:
                    continue
                if cmd == 0xFD:
                    if tr.stack:
                        tr.cur = tr.stack.pop()
                        tr.loops.pop()
                elif cmd == 0xFC:
                    if not tr.stack:
                        continue
                    count = tr.loops[-1]
                    if count:
                        count -= 1
                        if count == 0:
                            tr.stack.pop()
                            tr.loops.pop()
                            continue
                    tr.loops[-1] = count
                    tr.cur = tr.stack[-1]
                elif cmd == 0xFF:
                    return -1
        return 0

    def step_ticks(self, play):
        playing = False
        for n, tr in enumerate(self.tracks):
            if tr is not None and tr.cur is not None:
                if self.track_step(n, tr, play):
                    self.track_release(tr, -1)
                    self.track_free(tr)
                    self.tracks[n] = None
                else:
                    playing = True
        self.tick += 1
        return not playing

    def seq_main(self, play=True):
        """PlayerSeqMain + PlayerUpdateChannel; returns the number of ticks stepped."""
        ticks = 0
        while self.tempo_counter >= TIMER_RATE:
            self.tempo_counter -= TIMER_RATE
            ticks += 1
        for _ in range(ticks):
            if self.step_ticks(play):
                self.alive = False
                break
        self.tempo_counter += (self.tempo * self.tempo_ratio) >> 8
        for tr in self.tracks:
            if tr is not None:
                self.track_update_channels(tr, 1)
        return ticks

    # ---- hardware output
    def render_interval(self, n):
        out = np.zeros((2, n))
        idx = np.arange(n)
        for c in self.channels:
            if not c.hw_active or c.hw_timer == 0:
                continue
            step = TIMER_CLOCK / c.hw_timer / RATE
            p = c.hw_pos + step * idx
            if c.hw_type == TYPE_PCM:
                w = c.hw_wave
                if w.loop and w.size > w.loop_start:
                    over = p >= w.size
                    p = np.where(over, w.loop_start + (p - w.loop_start) % (w.size - w.loop_start), p)
                    s = w.pcm[p.astype(np.int64)]
                    c.hw_pos = c.hw_pos + step * n
                    if c.hw_pos >= w.size:
                        c.hw_pos = w.loop_start + (c.hw_pos - w.loop_start) % (w.size - w.loop_start)
                else:
                    alive = p < w.size
                    s = np.where(alive, w.pcm[np.minimum(p.astype(np.int64), w.size - 1)], 0.0)
                    c.hw_pos += step * n
                    if c.hw_pos >= w.size:
                        c.hw_active = False
            elif c.hw_type == TYPE_PSG:
                k = np.floor(p).astype(np.int64) % 8
                s = np.where(k < c.hw_duty + 1, 32767.0, -32767.0) if c.hw_duty < 7 else np.full(n, -32767.0)
                c.hw_pos = (c.hw_pos + step * n) % 8
            else:
                k = np.floor(p).astype(np.int64) % len(LFSR)
                s = LFSR[k]
                c.hw_pos = (c.hw_pos + step * n) % len(LFSR)
            amp = c.hw_vol / 128 / (1 << self.t.shift[c.hw_div])
            out[0] += s * amp * (128 - c.hw_pan) / 128
            out[1] += s * amp * c.hw_pan / 128
        return out / 32768.0


def _lfsr():
    x, out = 0x7FFF, []
    for _ in range(32767):
        if x & 1:
            x = (x >> 1) ^ 0x6000
            out.append(-32767.0)
        else:
            x >>= 1
            out.append(32767.0)
    return np.array(out)


LFSR = _lfsr()


def find_loop(player_factory, max_ticks=40000):
    """Dry-runs the sequence (no notes) to find each track's loop: the jump that goes back to where it already was."""
    p = player_factory()
    loops = {}
    while p.alive and p.tick < max_ticks:
        p.step_ticks(False)
        for n, js in enumerate(p.jumps):
            if n in loops or not js:
                continue
            tick, target = js[-1]
            if target in p.first_seen[n] and p.first_seen[n][target] <= tick:
                loops[n] = (p.first_seen[n][target], tick)
        active = [n for n, tr in enumerate(p.tracks) if tr is not None and tr.cur is not None]
        if active and all(n in loops for n in active):
            break
    return loops


def render(get, kind, name, extra_seconds):
    """Renders a Diamond (kind 'dp', an SEQ_* name) or Black 2/White 2 (kind 'bw2', an SEQ_BGM_* name) sequence
    through two passes of its loop. Returns (stereo mix at 44100 Hz, [pass 1 start, pass 2 start, pass 3 start] in
    samples, stats). Pass 1 can differ from the rest: these sequences' loops don't reset every track's program,
    volume and pan, so the first time through they play with the intro's (the game does the same). Pass 3 is
    rendered on pass 2's exact interval timing and sample grid, so pass 2 is the loop that repeats seamlessly."""
    tables = Tables(get)
    if kind == 'dp':
        data, bank, vol, cpr, mask = dp_song(get, name)
    else:
        data, bank, vol, cpr, mask = bw2_song(get, name)
    make = lambda: Player(tables, data, bank, vol, cpr, mask)
    loops = find_loop(make)
    lengths = {n: b - a for n, (a, b) in loops.items()}
    length = 1
    for v in lengths.values():
        length = length * v // math.gcd(length, v)
    marks = [max(a for a, _ in loops.values())]
    marks += [marks[0] + length, marks[0] + 2 * length]
    p = make()
    per = INTERVAL * RATE
    chunks, sizes, k, pos = [], [], 0, 0
    at = {}                      # mark tick -> (interval, sample position, tick index in interval, ticks, counter)
    copy_from = None             # once a pass is realigned, its intervals reuse the previous pass's sample counts
    notes_at = {}
    while True:
        p.update_hw()
        t_before = p.tick
        p.seq_main()
        for m in marks:
            if t_before <= m < p.tick and m not in at:
                at[m] = (k, pos, m - t_before, p.tick - t_before, p.tempo_counter)
                notes_at[m] = p.notes
                prev = marks.index(m) - 1
                if prev >= 0:
                    pk, ppos, pi, pn, pc = at[marks[prev]]
                    # the driver's tick/interval phase drifts by < one interval per pass; put it back
                    if (m - t_before, p.tick - t_before) == (pi, pn):
                        p.tempo_counter = pc
                        at[m] = at[m][:4] + (pc,)
                        copy_from = k - pk
        p.ex_main()
        calc_random()
        n = sizes[k - copy_from] if copy_from else round((k + 1) * per) - round(k * per)
        sizes.append(n)
        chunks.append(p.render_interval(n))
        pos += n
        k += 1
        if marks[2] in at and k > at[marks[2]][0] + extra_seconds / INTERVAL + 2:
            break
    mix = np.concatenate(chunks, axis=1)
    stats = dict(tracks=sum(1 for t in make().tracks if t is not None), loop_ticks=tuple(marks[:2]),
                 track_loops=lengths, notes=notes_at[marks[2]] - notes_at[marks[1]], dropped=p.dropped,
                 channel_mask=hex(mask))
    return mix, [at[m][1] for m in marks], stats
