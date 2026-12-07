"""Raspberry Jam audio engine: a virtual record deck.

The whole track sits in memory as a numpy array. A playhead moves through it at
`rate` samples per output sample, so we can play at any speed, stop, or go
backwards (scratching). Speed and pitch change together, like real vinyl.

    rate = tempo * platter
      tempo   - from the tempo knob (1.0 = original speed)
      platter - how the record is moving: 1.0 = spinning normally,
                0.0 = held still, negative = pulled backwards.
                The copper ring (or the encoder in JOG mode) sets this.

Effects:
    loop_on(seconds) / loop_off()  - repeat a section starting at the playhead
    trigger(sound)                 - play a one-shot sound (e.g. air horn) over the music
"""
from collections import deque

import numpy as np
import sounddevice as sd
import soundfile as sf

QUIET_BELOW = 0.1  # |rate| below this fades the sound out, so a held record is silent


class Deck:
    def __init__(self, device=None, blocksize=256):
        self.device = device
        self.blocksize = blocksize
        self.track = None
        self.samplerate = None  # the track's sample rate
        self._step = 1.0        # track samples per speaker sample at normal speed
        self.pos = 0.0
        self.playing = False
        self.finished = False   # set when the playhead runs off the end
        self.tempo = 1.0
        self.platter = 1.0
        self.volume = 0.8
        self._rate = 0.0        # rate at the end of the last block (for smooth ramps)
        self._vol = 0.0
        self.loop = None        # (start, length) in track samples while looping
        self._pending = deque() # one-shot sounds waiting to start (main thread -> audio thread)
        self._voices = []       # one-shot sounds playing: [data, position] (audio thread only)
        self.out_rate = self._pick_rate()
        self._stream = sd.OutputStream(
            samplerate=self.out_rate, channels=2, dtype="float32",
            blocksize=self.blocksize, latency="low",
            device=self.device, callback=self._callback,
        )
        self._stream.start()

    def _pick_rate(self):
        """Find a sample rate the speaker accepts (USB speakers often only do 48000)."""
        default = int(sd.query_devices(self.device, "output")["default_samplerate"])
        for rate in (default, 48000, 44100):
            try:
                sd.check_output_settings(device=self.device, samplerate=rate, channels=2, dtype="float32")
                return rate
            except Exception:
                pass
        raise RuntimeError("The audio output doesn't accept 44100 or 48000 Hz stereo.")

    # ---- loading ---------------------------------------------------------
    def load_file(self, path):
        data, sr = sf.read(path, dtype="float32", always_2d=True)
        self.load(data, sr)

    def load(self, data, samplerate):
        data = np.asarray(data, dtype=np.float32)
        if data.ndim == 1:
            data = data[:, None]
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)  # mono -> stereo
        data = data[:, :2]
        self.track = None  # silence the audio thread while swapping
        self.samplerate = samplerate
        self._step = samplerate / self.out_rate
        self.pos = 0.0
        self.finished = False
        self.loop = None
        self._vol = 0.0         # fade the new track in over the first block (no click)
        self.track = data

    def load_sound(self, path, trim_below=0.02):
        """Load a short sound effect, converted to the speaker's sample rate.
        Silence at the start is skipped so the sound plays the instant you press."""
        data, sr = sf.read(path, dtype="float32", always_2d=True)
        loud = np.flatnonzero(np.abs(data).max(axis=1) > trim_below)
        if len(loud):
            data = data[loud[0]:]
        return self.prepare_sound(data, sr)

    def prepare_sound(self, data, samplerate):
        data = np.asarray(data, dtype=np.float32)
        if data.ndim == 1:
            data = data[:, None]
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        data = data[:, :2]
        if samplerate != self.out_rate:  # resample so it plays at the right pitch
            n_out = int(len(data) * self.out_rate / samplerate)
            src = np.linspace(0, len(data) - 1, n_out)
            data = np.stack([np.interp(src, np.arange(len(data)), data[:, c]) for c in range(2)],
                            axis=1).astype(np.float32)
        return data

    def close(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    # ---- controls ----------------------------------------------------------
    def play(self):
        if self.finished:
            self.pos, self.finished = 0.0, False
        self.playing = True

    def stop(self):
        self.playing = False

    def loop_on(self, seconds):
        """Start repeating `seconds` of the track from the playhead."""
        if self.track is None:
            return
        length = int(seconds * self.samplerate)
        start = min(int(self.pos), max(0, len(self.track) - length - 2))
        self.loop = (start, length)

    def loop_off(self):
        self.loop = None

    def trigger(self, sound):
        """Play a one-shot sound (from load_sound / prepare_sound) over the music."""
        self._pending.append(sound)

    def seconds(self):
        return self.pos / self.samplerate if self.samplerate else 0.0

    def length(self):
        return len(self.track) / self.samplerate if self.track is not None else 0.0

    # ---- audio thread ----------------------------------------------------
    def _callback(self, outdata, frames, time_info, status):
        track = self.track
        if track is None:
            outdata.fill(0)
        else:
            self._render_track(track, outdata, frames)
        self._mix_voices(outdata, frames)

    def _render_track(self, track, outdata, frames):
        n = len(track)
        target = self.tempo * self.platter if self.playing else 0.0

        # Ramp the rate across the block so speed changes don't click.
        rates = np.linspace(self._rate, target, frames + 1)[1:]
        self._rate = target
        positions = self.pos + np.cumsum(rates * self._step)

        loop = self.loop
        if loop:  # keep the playhead inside the loop (works when scratching backwards too)
            start, length = loop
            positions = start + np.mod(positions - start, length)
        elif positions[-1] >= n - 1:
            self.finished, self.playing = True, False
        positions = np.clip(positions, 0, n - 1.001)
        self.pos = float(positions[-1])

        # Linear interpolation between neighbouring samples.
        i0 = positions.astype(np.int64)
        frac = (positions - i0).astype(np.float32)[:, None]
        out = track[i0] * (1 - frac) + track[i0 + 1] * frac

        motion = np.minimum(1.0, np.abs(rates) / QUIET_BELOW).astype(np.float32)
        vols = np.linspace(self._vol, self.volume, frames, dtype=np.float32)
        self._vol = self.volume
        outdata[:] = out * (motion * vols)[:, None]

    def _mix_voices(self, outdata, frames):
        while self._pending:
            self._voices.append([self._pending.popleft(), 0])
        still_playing = []
        for voice in self._voices:
            data, pos = voice
            chunk = data[pos:pos + frames]
            outdata[:len(chunk)] += chunk * self.volume
            voice[1] = pos + frames
            if voice[1] < len(data):
                still_playing.append(voice)
        self._voices = still_playing
        np.clip(outdata, -1.0, 1.0, out=outdata)


def air_horn(samplerate=48000):
    """A synthesized DJ air horn: three short blasts and a long one."""
    def blast(seconds):
        t = np.arange(int(seconds * samplerate)) / samplerate
        f = 466 * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))       # Bb with a little wobble
        phase = np.cumsum(f) / samplerate
        tone = sum(((phase * m) % 1.0) * 2 - 1 for m in (1, 1.5, 2.0))  # bright, brassy sawtooth stack
        env = np.minimum(1, t / 0.01) * np.minimum(1, (seconds - t) / 0.03)
        return tone * env
    gap = np.zeros(int(0.05 * samplerate))
    horn = np.concatenate([blast(0.12), gap, blast(0.12), gap, blast(0.12), gap, blast(0.6)])
    return (horn / np.max(np.abs(horn)) * 0.6).astype(np.float32)


def demo_track(samplerate=44100, bpm=120, bars=16):
    """A simple synthetic beat (kick, hi-hat, bassline) for testing without music files."""
    beat = 60 / bpm
    n = int(samplerate * beat * 4 * bars)
    t = np.arange(n) / samplerate
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(0)

    kick_len = int(0.25 * samplerate)
    kt = np.arange(kick_len) / samplerate
    kick = np.sin(2 * np.pi * (50 * kt + 100 * (1 - np.exp(-kt * 30)) / 30)) * np.exp(-kt * 12)
    hat_len = int(0.04 * samplerate)
    hat = rng.uniform(-1, 1, hat_len) * np.exp(-np.arange(hat_len) / samplerate * 120)

    notes = [55.0, 55.0, 65.41, 73.42, 55.0, 82.41, 73.42, 65.41]  # A1 A1 C2 D2 A1 E2 D2 C2
    total_beats = 4 * bars
    for b in range(total_beats):
        start = int(b * beat * samplerate)
        seg = out[start:start + kick_len]
        seg += 0.8 * kick[:len(seg)]
        off = int((b + 0.5) * beat * samplerate)
        seg = out[off:off + hat_len]
        seg += 0.25 * hat[:len(seg)]
        for half in (0, 1):
            s = int((b + half / 2) * beat * samplerate)
            e = min(n, int((b + half / 2 + 0.45) * beat * samplerate))
            f = notes[(2 * b + half) % len(notes)]
            tt = t[s:e] - t[s]
            out[s:e] += 0.3 * np.sign(np.sin(2 * np.pi * f * tt)) * np.exp(-tt * 6)
    out /= np.max(np.abs(out)) * 1.1
    return out, samplerate
