"""Original background music, synthesised here (our own composition: no third-party licence, no credit needed).

    build(sections, total, out_wav)   sections = [(t_start, t_end, mood)]  mood in playful | curious | warm

Each mood is a short looped pattern (chords + marimba-like plucks + bass + soft kick/hat), crossfaded at section edges.
"""
from __future__ import annotations

import numpy as np
import soundfile as sf

SR = 44100
MIDI = lambda n: 440.0 * 2 ** ((n - 69) / 12)
MOODS = {
    #            bpm, chord roots (midi), scale offsets for melody, drums, pluck level
    "playful": dict(bpm=104, roots=[60, 65, 67, 64], scale=[0, 2, 4, 7, 9, 12], kind="maj", drums=1, lead=1.0),
    "curious": dict(bpm=92, roots=[57, 53, 55, 52], scale=[0, 3, 5, 7, 10, 12], kind="min", drums=1, lead=0.8),
    "warm": dict(bpm=78, roots=[60, 69, 65, 67], scale=[0, 2, 4, 7, 9, 12], kind="maj", drums=0, lead=0.7),
}


def pluck(f, d, amp=1.0):
    t = np.arange(int(SR * d)) / SR
    env = np.exp(-t * 7.0) * (1 - np.exp(-t * 400))
    y = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 14) + 0.15 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 30))
    return amp * env * y


def pad(f, d, amp=1.0):
    t = np.arange(int(SR * d)) / SR
    env = np.minimum(1, t * 3) * np.minimum(1, (d - t) * 3)
    return amp * env * (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.004 * t) + 0.25 * np.sin(2 * np.pi * f * 2 * t))


def drum(kind, n=SR // 4):
    t = np.arange(n) / SR
    if kind == "kick":
        return np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 28)) * t) * np.exp(-t * 11)
    rng = np.random.default_rng(3)
    return rng.standard_normal(n) * np.exp(-t * 60) * 0.25


def add(buf, at, y):
    i = int(at * SR)
    if i >= len(buf):
        return
    y = y[: len(buf) - i]
    buf[i:i + len(y)] += y


def loop(mood, bars, seed):
    m = MOODS[mood]
    rng = np.random.default_rng(seed)
    beat = 60.0 / m["bpm"]; bar = 4 * beat
    buf = np.zeros(int(SR * bar * bars) + SR)
    third = 4 if m["kind"] == "maj" else 3
    for b in range(bars):
        r = m["roots"][b % 4]; t0 = b * bar
        for k, iv in enumerate([0, third, 7]):
            add(buf, t0, pad(MIDI(r + iv), bar + 0.1, 0.07))
        add(buf, t0, pluck(MIDI(r - 12), beat * 1.9, 0.30))
        add(buf, t0 + 2 * beat, pluck(MIDI(r - 12 + 7), beat * 1.5, 0.20))
        for s in range(8):
            if rng.random() < 0.72:
                n = r + 12 + int(rng.choice(m["scale"]))
                add(buf, t0 + s * beat / 2, pluck(MIDI(n), beat, 0.17 * m["lead"]))
        if m["drums"]:
            for q in range(4):
                if q in (0, 2):
                    add(buf, t0 + q * beat, drum("kick") * 0.35)
                add(buf, t0 + q * beat + beat / 2, drum("hat") * 0.4)
    return buf[: int(SR * bar * bars)], bar * bars


def build(sections, total, out_wav, seed=5):
    out = np.zeros(int(SR * total) + SR)
    cache = {}
    for (a, b, mood) in sections:
        if mood not in cache:
            cache[mood] = loop(mood, 8, seed)
        lp, L = cache[mood]
        n = int((b - a) * SR)
        seg = np.resize(lp, n).copy()
        fade = min(int(1.5 * SR), n // 2)
        seg[:fade] *= np.linspace(0, 1, fade); seg[-fade:] *= np.linspace(1, 0, fade)
        i = int(a * SR)
        out[i:i + n] += seg[: len(out) - i]
    out = out[: int(SR * total)]
    out /= max(1e-6, np.abs(out).max())
    sf.write(out_wav, (out * 0.9).astype(np.float32), SR)
    return out_wav
