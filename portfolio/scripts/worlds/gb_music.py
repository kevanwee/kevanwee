"""Red/Blue music for export-music.py: pokered's song scripts played through a reimplementation of its sound engine.

The song (audio/music/*.asm, written with the macros of macros/scripts/audio.asm) is interpreted command by command
the way audio/engine_2.asm (the battle-bank copy of the engine) runs it, once per 59.7275 Hz vblank:
  - Audio2_UpdateMusic / ApplyMusicAffects: the per-channel note delay counter (a note plays when it reaches 1), then
    duty-cycle pattern rotation and vibrato (delay counter reloaded per note; rate counter in the low nibble, reload in
    the high one; alternately adding the upper extent to and subtracting the lower extent from the frequency's low
    byte, clamped to $00-$ff without carrying into the high byte, exactly as the engine writes NRx3);
  - note_length: delay = high byte of (fraction + ((length * speed) & $ff) * tempo), the low byte carried as the
    channel's fraction; `tempo` clears all four music fractions;
  - note_pitch: CalculateFrequency (audio/notes.asm's octave-7 table shifted right octave-1 times), perfect pitch's
    +1 on the low byte (without carry, as the engine's `inc e` does), NRx2 envelope from note_type, duty from
    duty_cycle, NR51 from stereo_panning, the wave instrument reloaded into wave RAM for channel 3; a rest on a pulse
    channel writes NRx2=$08 and retriggers, on channel 3 it gates the channel off in NR51.
Notes never enable the length counter (the high byte is written as d | $80 & $c7), so a note sounds until the next.

The synthesis models the DMG APU at 4x the output rate (then low-pass decimated): pulse channels with the four duty
waveforms at 131072 / (2048 - f) Hz and the 64 Hz volume envelope (initial volume, direction, period), the wave
channel at 65536 / (2048 - f) Hz over 32 4-bit samples from audio/wave_samples.asm with the NR32 output shift and its
position reset on retrigger, DACs mapping 0-15 to +-1, and the output high-pass (the capacitor's 0.999958 per
4.194304 MHz clock). NR50 is the song's `volume`. pokered's battle songs use channels 1-3 only; the noise channel's
drum kit (drum_note / drum_speed) is not implemented and is rejected if a song asks for it.
The MP3's loop is the song's second pass, so it repeats what the game plays from then on (see Song.render).
"""
import re
import numpy as np
from scipy.signal import resample_poly

REV = '1982c0c7c5fee5ce28c6e3406cca1f4dc6b2b9c7'
BASE = f'https://raw.githubusercontent.com/pret/pokered/{REV}/'
FRAME_HZ = 4194304 / 70224          # DMG vblank rate (59.7275 Hz)
OVERSAMPLE = 4
DUTY = np.array([[0, 0, 0, 0, 0, 0, 0, 1], [1, 0, 0, 0, 0, 0, 0, 1],
                 [1, 0, 0, 0, 0, 1, 1, 1], [0, 1, 1, 1, 1, 1, 1, 0]], np.float32)
NOTES = ['C_', 'C#', 'D_', 'D#', 'E_', 'F_', 'F#', 'G_', 'G#', 'A_', 'A#', 'B_']


def parse_song(src, labels):
    """asm text -> flat command list [(cmd, args)] and {label: index}; local labels are scoped to the last global."""
    cmds, at, scope = [], {}, ''
    for line in src.splitlines():
        line = line.split(';')[0].strip()
        if not line:
            continue
        if m := re.match(r'^(\.?\w+):{1,2}$', line):
            name = m.group(1)
            if not name.startswith('.'):
                scope = name
            at[scope + name if name.startswith('.') else name] = len(cmds)
            continue
        op, _, rest = line.partition(' ')
        args = [a.strip() for a in rest.split(',')] if rest.strip() else []
        if op in ('sound_loop', 'sound_call'):
            lbl = args[-1]
            args[-1] = scope + lbl if lbl.startswith('.') else lbl
        cmds.append((op, args, scope))
    labels.update(at)
    return cmds


def pitches(src):
    return [int(v, 16) for v in re.findall(r'dw \$([0-9A-F]{4})', src)]


def waves(src):
    out = {}
    for name, body in re.findall(r'\.(wave\d)\n\s*dn\s+([^\n]+)', src):
        out[int(name[4:])] = np.array([int(x) for x in body.split(',')], np.float32)
    table = re.findall(r'dw \.(wave\d)', src)
    return [out.get(int(n[4:])) for n in table]   # wave5 reads SFX data; no battle song uses it


class Chan:
    def __init__(self, n, start):
        self.n, self.pc, self.ret = n, start, None
        self.loop_count, self.delay, self.frac, self.speed, self.octave = 1, 1, 0, 1, 0
        self.volume_reg, self.duty, self.duty_pattern, self.rotate = 0, 0, 0, False
        self.vib_delay = self.vib_reload = self.vib_extent = self.vib_rate = 0
        self.vib_dir = False
        self.freq_lo, self.perfect = 0, False
        self.on = True
        # hardware
        self.hw_on, self.freq = False, 0
        self.env_vol, self.env_up, self.env_period, self.env_timer = 0, False, 0, 0
        self.phase, self.shift, self.wave = 0.0, 4, None


class Song:
    def __init__(self, get, name):
        src = get(BASE, f'audio/music/{name}.asm').read_text(encoding='utf-8')
        self.pitch = pitches(get(BASE, 'audio/notes.asm').read_text(encoding='utf-8'))
        self.waves = waves(get(BASE, 'audio/wave_samples.asm').read_text(encoding='utf-8'))
        get(BASE, 'audio/engine_2.asm'), get(BASE, 'macros/scripts/audio.asm')   # recorded as the reference sources
        self.labels = {}
        self.cmds = parse_song(src, self.labels)
        title = ''.join(w.capitalize() for w in re.findall(r'[a-z]+|\d+', name))
        heads = sorted((k for k in self.labels if re.fullmatch(rf'Music_\w+_Ch(\d)', k)), key=lambda k: k[-1])
        self.chans = [Chan(int(k[-1]), self.labels[k]) for k in heads]
        self.tempo, self.nr50, self.panning, self.wave_inst = 0, 0x77, 0xFF, 0
        self.main_label = {c.n: next(k for k in self.labels if k.endswith('.mainloop') and k.startswith(f'Music_') and
                                     k.split('.')[0].endswith(f'_Ch{c.n}')) for c in self.chans}
        self.loop_hits = {c.n: [] for c in self.chans}
        self.notes = 0
        self.name = title

    # ---- engine
    def frame(self, f):
        for c in self.chans:
            if not c.on:
                continue
            if c.delay == 1:
                self.play_next(c, f)
                continue
            c.delay = (c.delay - 1) & 0xFF
            if c.rotate:
                c.duty_pattern = ((c.duty_pattern << 2) | (c.duty_pattern >> 6)) & 0xFF
                c.duty = c.duty_pattern >> 6
            if c.vib_delay:
                c.vib_delay -= 1
                continue
            if not c.vib_extent:
                continue
            if c.vib_rate & 0xF:
                c.vib_rate -= 1
                continue
            r = c.vib_rate >> 4
            c.vib_rate = (r << 4) | r
            if c.vib_dir:
                c.vib_dir = False
                lo = max(0, c.freq_lo - (c.vib_extent & 0xF))
            else:
                c.vib_dir = True
                lo = min(0xFF, c.freq_lo + (c.vib_extent >> 4))
            c.freq = (c.freq & 0x700) | lo

    def play_next(self, c, f):
        c.vib_delay = c.vib_reload
        while True:
            if c.pc in (self.labels[self.main_label[c.n]],) and (not self.loop_hits[c.n] or self.loop_hits[c.n][-1] != f):
                self.loop_hits[c.n].append(f)
            op, a, _ = self.cmds[c.pc]
            c.pc += 1
            if op == 'sound_ret':
                if c.ret is None:
                    c.on, c.hw_on = False, False
                    return
                c.pc, c.ret = c.ret, None
            elif op == 'sound_call':
                c.ret, c.pc = c.pc, self.labels[a[0]]
            elif op == 'sound_loop':
                count = int(a[0])
                if count and c.loop_count == count:
                    c.loop_count = 1
                    continue
                if count:
                    c.loop_count += 1
                c.pc = self.labels[a[1]]
            elif op == 'note_type':
                c.speed = int(a[0])
                vol, fade = int(a[1]), int(a[2])
                reg = (vol << 4) | (fade if fade >= 0 else 8 | -fade)
                if c.n == 3:
                    self.wave_inst = reg & 0xF
                    reg = (reg & 0x30) << 1
                c.volume_reg = reg
            elif op == 'toggle_perfect_pitch':
                c.perfect = not c.perfect
            elif op == 'vibrato':
                c.vib_delay = c.vib_reload = int(a[0])
                ext, rate = int(a[1]), int(a[2])
                c.vib_extent = (((ext >> 1) + (ext & 1)) << 4) | (ext >> 1)
                c.vib_rate = (rate << 4) | rate
            elif op == 'duty_cycle':
                c.duty = int(a[0]) & 3
            elif op == 'duty_cycle_pattern':
                p = [int(x) for x in a]
                c.duty_pattern = p[0] << 6 | p[1] << 4 | p[2] << 2 | p[3]
                c.duty, c.rotate = p[0], True
            elif op == 'tempo':
                self.tempo = int(a[0])
                for ch in self.chans:
                    ch.frac = 0
            elif op == 'stereo_panning':
                self.panning = (int(a[0]) << 4) | int(a[1])
            elif op == 'volume':
                self.nr50 = (int(a[0]) << 4) | int(a[1])
            elif op == 'octave':
                c.octave = 8 - int(a[0])
            elif op in ('note', 'rest'):
                length = int(a[-1])
                hl = c.frac + (((length * c.speed) & 0xFF) * self.tempo)
                c.frac, c.delay = hl & 0xFF, (hl >> 8) & 0xFF
                if op == 'rest':
                    if c.n == 3:
                        c.hw_on = False
                    else:
                        self.trigger(c, 0x08)
                    return
                self.notes += 1
                d, e = self.frequency(NOTES.index(a[0]), c.octave)
                if c.perfect:
                    e = (e + 1) & 0xFF
                c.freq_lo = e
                c.freq = ((d & 7) << 8) | e
                self.trigger(c, c.volume_reg)
                return
            else:
                raise SystemExit(f'pokered: unsupported music command {op}')

    def frequency(self, note, octave):
        v = self.pitch[note]
        v = v - 0x10000 if v & 0x8000 else v
        for _ in range(7 - octave):
            v >>= 1
        v &= 0xFFFF
        return ((v >> 8) + 8) & 0xFF, v & 0xFF

    def trigger(self, c, reg):
        c.hw_on = True
        c.env_vol, c.env_up, c.env_period = reg >> 4, bool(reg & 8), reg & 7
        c.env_timer = c.env_period
        if c.n == 3:
            c.wave = self.waves[self.wave_inst]
            c.shift = {0: 4, 1: 0, 2: 1, 3: 2}[(reg >> 5) & 3]
            c.phase = 0.0

    # ---- synthesis
    def render(self, extra_frames):
        rate = 44100 * OVERSAMPLE
        out_l, out_r = [], []
        f, end, offset, snaps, sizes, starts, copy = 0, None, 0.0, {}, [], [0], 0
        while end is None or f < end:
            self.frame(f)
            hits = {c.n: self.loop_hits[c.n] for c in self.chans}
            if any(len(h) > 1 and h[1] == f for h in hits.values()):
                snaps[f] = [(c.phase, c.env_timer, c.vib_dir, c.vib_rate) for c in self.chans]
                self.notes_at_loop = self.notes
            if all(hits.values()):
                h0 = max(hits.values(), key=lambda h: h[0])
                if len(h0) >= 3 and h0[2] == f:
                    # The loop is the second pass (the first can differ: a loop's first notes may rely on state
                    # the intro left, e.g. wildbattle's channel 2 starts its loop before any `octave`). For the third
                    # pass, the free-running state (pulse/wave phase, envelope timers and the 64 Hz envelope clock,
                    # the vibrato's alternation) is put back where it was when the second began, so the third pass
                    # repeats the second exactly and the MP3's loop seam doesn't jump a square wave's phase.
                    for c, (ph, et, vd, vr) in zip(self.chans, snaps[h0[1]]):
                        c.phase, c.env_timer, c.vib_dir, c.vib_rate = ph, et, vd, vr
                    # ...on the same sample grid: frame sizes repeat the second pass's, in whole output samples
                    copy = h0[2] - h0[1]
                    offset = (starts[h0[2]] - starts[h0[1]]) / 44100
                    self.loop_notes = self.notes - self.notes_at_loop
                    end = f + extra_frames
            size = sizes[f - copy] if copy else round((f + 1) * 44100 / FRAME_HZ) - round(f * 44100 / FRAME_HZ)
            sizes.append(size)
            starts.append(starts[-1] + size)
            a, n = starts[f] * OVERSAMPLE, size * OVERSAMPLE
            b = a + n
            l, r = np.zeros(n, np.float32), np.zeros(n, np.float32)
            # 64 Hz envelope ticks inside this frame split it into segments
            ticks = range(int(np.ceil((a / rate - offset) * 64)), int(np.ceil((b / rate - offset) * 64)))
            cuts = [0] + [max(0, min(n, round((k / 64 + offset) * rate) - a)) for k in ticks] + [n]
            for si in range(len(cuts) - 1):
                s0, s1 = cuts[si], cuts[si + 1]
                if si > 0:
                    for c in self.chans:
                        if c.n != 3 and c.hw_on and c.env_period:
                            c.env_timer -= 1
                            if c.env_timer <= 0:
                                c.env_timer = c.env_period
                                if c.env_up and c.env_vol < 15:
                                    c.env_vol += 1
                                elif not c.env_up and c.env_vol > 0:
                                    c.env_vol -= 1
                if s1 <= s0:
                    continue
                m = s1 - s0
                for c in self.chans:
                    if not c.hw_on:
                        continue
                    period = 2048 - (c.freq & 0x7FF)
                    if c.n == 3:
                        hz = 65536 / period
                        ph = c.phase + hz / rate * np.arange(m)
                        idx = (np.floor(ph * 32).astype(np.int64)) % 32
                        dig = np.floor(c.wave[idx] / (1 << c.shift)) if c.shift < 4 else np.zeros(m, np.float32)
                    else:
                        hz = 131072 / period
                        ph = c.phase + hz / rate * np.arange(m)
                        dig = DUTY[c.duty][(np.floor(ph * 8).astype(np.int64)) % 8] * c.env_vol
                    c.phase = (c.phase + hz / rate * m) % 1.0
                    analog = (dig / 7.5 - 1.0).astype(np.float32)
                    bit = 1 << (c.n - 1)
                    if self.panning & (bit << 4):
                        l[s0:s1] += analog
                    if self.panning & bit:
                        r[s0:s1] += analog
            l *= ((self.nr50 >> 4) & 7) + 1
            r *= (self.nr50 & 7) + 1
            out_l.append(l)
            out_r.append(r)
            f += 1
        mix = np.stack([np.concatenate(out_l), np.concatenate(out_r)]).astype(np.float64)
        # DMG output capacitor: charge factor 0.999958 per 4.194304 MHz clock, applied at the oversampled rate
        alpha = 0.999958 ** (4194304 / rate)
        from scipy.signal import lfilter
        mix = lfilter([1, -1], [1, -alpha], mix, axis=1)
        mix = resample_poly(mix, 1, OVERSAMPLE, axis=1)
        self.frame_starts = starts
        return mix / 32.0


def render(get, name, extra_seconds):
    """Returns (stereo mix at 44100 Hz, [pass 1, pass 2, pass 3 start] in samples, stats); pass 2 is the loop."""
    song = Song(get, name)
    mix = song.render(int(np.ceil(extra_seconds * FRAME_HZ)))
    # the channel that enters its main loop last defines the song's loop; every channel's loop must be as long
    starts = {n: h[0] for n, h in song.loop_hits.items()}
    lengths = {n: h[2] - h[1] for n, h in song.loop_hits.items()}
    n0 = max(starts, key=starts.get)
    hits = song.loop_hits[n0][:3]
    stats = dict(channels=len(song.chans), notes=song.loop_notes, loop_frames=tuple(hits[1:]), channel_loops=lengths)
    return mix, [song.frame_starts[h] for h in hits], stats
