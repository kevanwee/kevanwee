"""Decode Explorers of Sky's system menu sounds into note data the site can play.

Source: pret/pmd-sky (files/SOUND/SYSTEM/se_sys.sed + se_sys.swd) at a pinned commit. The system
sounds are PSG (programmable square-wave) instruments, so no audio is copied: this script reads the
DSE sequence (notes, timing, velocity) and the instrument (duty cycle, envelope) and writes them as
JSON. src/lib/pmd-sfx.ts plays that JSON with matching pulse waves.

SE numbering (SkyTemple wiki, List of Sound Effects): bank 0x3F, index 1 cursor move, 2 select,
3 cancel/exit, 4 menu open/page. Run explicitly: python scripts/decode-pmd-sfx.py
"""
import json, struct, urllib.request
from pathlib import Path

REV = '9fa563873cec324993a614ea8ce03433add10e46'
BASE = f'https://raw.githubusercontent.com/pret/pmd-sky/{REV}/files/SOUND/SYSTEM/'
OUT = Path(__file__).resolve().parents[1] / 'src/data/pmd-sfx.json'
WANT = {1: 'move', 2: 'confirm', 3: 'cancel', 4: 'open'}
TICKS_PER_BEAT = 48
# DSE fixed waits, events 0x80-0x8F.
WAITS = [96, 72, 64, 48, 36, 32, 24, 18, 16, 12, 9, 8, 6, 4, 3, 2]
# Parameter byte counts for DSE track events 0x90-0xFF (ppmdu / SkyTemple documentation).
PARAMS = {0x90: 0, 0x91: 1, 0x92: 1, 0x93: 2, 0x94: 3, 0x95: 1, 0x98: 0, 0x99: 0, 0x9C: 1, 0x9D: 0, 0x9E: 0,
          0xA0: 1, 0xA1: 1, 0xA4: 1, 0xA5: 1, 0xA8: 2, 0xA9: 1, 0xAA: 1, 0xAB: 1, 0xAC: 1, 0xAF: 3,
          0xB0: 0, 0xB1: 1, 0xB2: 1, 0xB3: 1, 0xB4: 2, 0xB5: 1, 0xB6: 1, 0xBC: 1, 0xBE: 1, 0xBF: 1,
          0xC0: 0, 0xC3: 1, 0xD0: 1, 0xD1: 1, 0xD2: 1, 0xD3: 2, 0xD4: 3, 0xD5: 2, 0xD6: 2, 0xD7: 2, 0xD8: 2,
          0xDB: 1, 0xDC: 5, 0xDD: 4, 0xDF: 1, 0xE0: 1, 0xE1: 1, 0xE2: 3, 0xE3: 1, 0xE4: 5, 0xE5: 4, 0xE7: 1,
          0xE8: 1, 0xE9: 1, 0xEA: 3, 0xEC: 5, 0xED: 4, 0xEF: 1, 0xF0: 5, 0xF1: 4, 0xF2: 2, 0xF3: 3, 0xF6: 1, 0xF8: 2}
# DSE envelope duration table (16-bit, milliseconds at envelope multiplier 1), first 74 entries.
DURATION = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27,
            28, 29, 30, 31, 32, 35, 40, 45, 51, 57, 64, 72, 80, 88, 98, 109, 120, 131, 144, 158, 172, 188, 204,
            222, 240, 260, 281, 303, 327, 352, 378, 406, 435, 466, 498, 532, 568, 606, 645, 686, 729, 775, 822, 871, 923, 977]


def get(name):
    with urllib.request.urlopen(BASE + name, timeout=60) as r:
        return r.read()


def instruments(swd):
    """Program id -> PSG duty (eighths), sustain, release ms, fine tune; from the prgi and wavi chunks."""
    o, chunks = 0x50, {}
    while o < len(swd):
        label, length = swd[o:o + 4], struct.unpack_from('<I', swd, o + 12)[0]
        chunks[label] = o + 0x10
        if label == b'eod ':
            break
        o = (o + 0x10 + length + 15) & ~15
    wavi, prgi = chunks[b'wavi'], chunks[b'prgi']
    duty = {}
    for p in struct.unpack_from('<8H', swd, wavi):
        sample_id, fmt = struct.unpack_from('<H', swd, wavi + p + 2)[0], struct.unpack_from('<H', swd, wavi + p + 0x12)[0]
        duty[sample_id] = sample_id + 1 if fmt == 0x0300 else None  # PSG duty n -> (n+1)/8; 0x0400 is noise
    programs = {}
    for p in struct.unpack_from('<84H', swd, prgi):
        if not p:
            continue
        head = prgi + p
        pid, nlfo = struct.unpack_from('<H', swd, head)[0], swd[head + 0xB]
        split = head + 0x10 + nlfo * 0x10 + 0x10
        sample = struct.unpack_from('<H', swd, split + 0x12)[0]
        fine, coarse, root = struct.unpack_from('<bbB', swd, split + 0x14)
        env = swd[split + 0x20:split + 0x30]  # envon, mult, ?, ?, ?, ?, ?, ?, atkvol, attack, decay, sustain, hold, decay2, release
        for value in (env[13], env[14]):
            if value != 0x7F and value >= len(DURATION):
                raise ValueError(f'Program {pid}: envelope value {value} is past the {len(DURATION)}-entry duration table; extend DURATION')
        programs[pid] = dict(duty=duty[sample], sustain=env[11], decay2=DURATION[env[13]] if env[13] < 0x7F else None,
                             release=DURATION[env[14]] * max(1, env[1]), fine=fine, root=root)
    return programs


def sequence(sed, offset):
    """Notes of one sound: [midi, start tick, length ticks, velocity], plus tempo, expression and program."""
    trk = sed.index(b'trk ', offset)
    o, end = trk + 0x10 + 4, trk + 0x10 + struct.unpack_from('<I', sed, trk + 12)[0]
    octave, tick, last_len, last_wait = 4, 0, 0, 0
    tempo, expression, program, notes = 120, 127, None, []
    while o < end:
        ev = sed[o]; o += 1
        if ev < 0x80:
            param = sed[o]; o += 1
            extra, mod, key = param >> 6, (param >> 4) & 3, param & 0xF
            octave += mod - 2
            if extra:
                last_len = int.from_bytes(sed[o:o + extra], 'big'); o += extra
            notes.append([octave * 12 + key, tick, last_len, ev])
        elif ev < 0x90:
            last_wait = WAITS[ev - 0x80]; tick += last_wait
        elif ev == 0x90:
            tick += last_wait
        elif ev in (0x91, 0x92, 0x93, 0x94):
            n = PARAMS[ev]; value = int.from_bytes(sed[o:o + n], 'little'); o += n
            last_wait = last_wait + value if ev == 0x91 else value; tick += last_wait
        elif ev == 0x98:
            break
        else:
            n = PARAMS.get(ev)
            if n is None:
                raise ValueError(f'Unknown DSE event {ev:#x} at {o - 1:#x}')
            if ev == 0xA0: octave = sed[o]
            if ev == 0xA4: tempo = sed[o]
            if ev == 0xE3: expression = sed[o]
            if ev == 0xAC: program = sed[o]
            o += n
    return dict(tempo=tempo, expression=expression, program=program, notes=notes)


def main():
    sed, swd = get('se_sys.sed'), get('se_sys.swd')
    programs = instruments(swd)
    seq = sed.index(b'seq ') + 0x10
    table = struct.unpack_from('<12H', sed, seq)
    sounds = {}
    for index, name in WANT.items():
        s = sequence(sed, seq + table[index])
        inst = programs[s.pop('program')]
        tick_ms = 60000 / (s['tempo'] * TICKS_PER_BEAT)
        sounds[name] = dict(duty=inst['duty'], sustain=inst['sustain'], decay2=inst['decay2'], release=inst['release'],
                            expression=s['expression'], fine=inst['fine'],
                            notes=[dict(midi=m, start=round(t * tick_ms, 2), length=round(l * tick_ms, 2), velocity=v)
                                   for m, t, l, v in s['notes']])
    OUT.write_text(json.dumps(dict(source=f'pret/pmd-sky@{REV} files/SOUND/SYSTEM/se_sys.sed, se_sys.swd',
                                   sounds=sounds), indent=2) + '\n')
    print(json.dumps(sounds, indent=1))


if __name__ == '__main__':
    main()
