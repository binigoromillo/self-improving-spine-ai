"""A generated music bed that follows the film's scenes (so the film has sound without a licensed track).

It is simple synthesis: pads, bass, a plucked pattern, light drums. Sections change with the scenes and accents
land on the cuts. For a release, pass a licensed track to build.py with --music instead.
"""
import wave

import numpy as np
from scipy import signal

SR = 44100
A_MIN, F_MAJ, C_MAJ, G_MAJ, D_MIN, E_MIN = [57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67], [50, 57, 62, 65], [52, 55, 59, 64]

# what each scene sounds like: (energy 0..3, chords)
MOOD = {
    "open": (1, [A_MIN, F_MAJ, C_MAJ, G_MAJ]), "tissue": (2, [D_MIN, F_MAJ, A_MIN, G_MAJ]), "robots": (2, [C_MAJ, G_MAJ, A_MIN, F_MAJ]),
    "zero": (1, [F_MAJ, G_MAJ, A_MIN]), "how": (2, [A_MIN, F_MAJ, C_MAJ, G_MAJ, D_MIN, F_MAJ, A_MIN, G_MAJ]), "spine": (1, [F_MAJ, C_MAJ, G_MAJ, A_MIN]),
    "rollouts": (3, [A_MIN, F_MAJ, C_MAJ, G_MAJ]), "conditions": (2, [D_MIN, A_MIN, E_MIN, G_MAJ]), "here": (3, [F_MAJ, G_MAJ, C_MAJ]), "end": (0, [C_MAJ]),
}


def write(path, scenes, bpm=120):
    rng = np.random.default_rng(11)
    total = sum(d for _, d in scenes)
    n = int((total + 0.5) * SR)
    L, R = np.zeros(n), np.zeros(n)

    def note(m):
        return 440 * 2 ** ((m - 69) / 12)

    def tt(d):
        return np.arange(int(d * SR)) / SR

    def add(sig, t0, gain=1.0, pan=0.5):
        i = int(t0 * SR)
        if 0 <= i < n:
            sig = sig[:n - i]
            L[i:i + len(sig)] += sig * gain * np.cos(pan * np.pi / 2)
            R[i:i + len(sig)] += sig * gain * np.sin(pan * np.pi / 2)

    def lp(x, fc):
        return signal.lfilter(*signal.butter(2, fc / (SR / 2)), x)

    def hp(x, fc):
        return signal.lfilter(*signal.butter(2, fc / (SR / 2), "high"), x)

    def kick():
        t = tt(0.32)
        return np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 38)) / SR) * np.exp(-t * 11) * np.clip(t / 0.002, 0, 1)

    def hat(d=0.05):
        t = tt(d)
        return hp(rng.standard_normal(len(t)), 7000) * np.exp(-t * 90)

    def clap():
        t = tt(0.18)
        return signal.lfilter(*signal.butter(2, [1200 / (SR / 2), 4500 / (SR / 2)], "band"), rng.standard_normal(len(t))) * np.exp(-t * 28)

    def pluck(m, d=0.7, bright=1.0):
        t = tt(d)
        f = note(m)
        return (np.sin(2 * np.pi * f * t) + 0.4 * bright * np.sin(4 * np.pi * f * t) + 0.15 * bright * np.sin(6 * np.pi * f * t)) * np.exp(-t * 6) * np.clip(t / 0.004, 0, 1)

    def bell(m, d=2.4):
        t = tt(d)
        f = note(m)
        return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.01 * f * t) * np.exp(-t * 3)) * np.exp(-t * 2.2) * np.clip(t / 0.003, 0, 1)

    def bass(m, d):
        t = tt(d)
        f = note(m)
        return lp(np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.2 * np.sin(6 * np.pi * f * t), 500) * np.clip(t / 0.01, 0, 1) * np.clip((d - t) / 0.04, 0, 1)

    def pad(chord, t0, d, g=0.045, att=0.25, rel=0.5):
        t = tt(d + rel)
        env = np.clip(t / att, 0, 1) * np.clip((d + rel - t) / rel, 0, 1)
        for m in chord:
            for det, pn in ((-0.08, 0.25), (0.07, 0.75)):
                f = note(m) * 2 ** (det / 12)
                w = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t + 1) + 0.1 * np.sin(6 * np.pi * f * t)) * (1 + 0.12 * np.sin(2 * np.pi * 0.25 * t + m))
                add(w * env, t0, g, pn)

    def riser(d):
        t = tt(d)
        x = rng.standard_normal(len(t))
        out = np.zeros(len(t))
        k = 8
        seg = len(t) // k
        for j in range(k):
            s = slice(j * seg, len(t) if j == k - 1 else (j + 1) * seg)
            out[s] = hp(x, 400 + 900 * j)[s]
        return out * (t / d) ** 2.2

    def impact():
        t = tt(2.5)
        return np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-t * 9)) / SR) * np.exp(-t * 2.2) + 0.5 * lp(rng.standard_normal(len(t)), 2500) * np.exp(-t * 7)

    beat = 60 / bpm
    t0 = 0.0
    prev = 0
    for name, dur in scenes:
        energy, chords = MOOD.get(name, (1, [A_MIN, F_MAJ]))
        nb = max(1, round(dur / beat))
        bt = dur / nb
        per = max(1, nb // len(chords))                       # beats per chord
        add(bell(chords[0][2] + 12), t0, 0.09, 0.5)           # a note on every cut
        if energy > prev:
            add(impact(), t0, 0.22 + 0.1 * energy)
        for i in range(nb):
            x = t0 + i * bt
            ch = chords[min(i // per, len(chords) - 1)]
            if i % per == 0:
                pad(ch, x, bt * per, g=0.04 + 0.006 * energy)
            if energy == 0:
                if i % 2 == 0:
                    add(pluck(ch[(i // 2) % 4] + 12, 1.2), x, 0.05, 0.4 + 0.2 * (i % 4 == 0))
                continue
            add(bass(ch[0] - 12, bt * 0.45), x, 0.17)
            add(pluck(ch[i % 4] + 12), x, 0.06, 0.3)
            add(pluck(ch[(i + 2) % 4] + 12), x + bt / 2, 0.05, 0.7)
            if energy >= 2:
                add(kick(), x, 0.42 if energy == 2 else 0.5)
                add(hat(), x + bt / 2, 0.11, 0.62)
                add(bass(ch[0] - 12, bt * 0.45), x + bt / 2, 0.13)
            if energy >= 3:
                if i % 2 == 1:
                    add(clap(), x, 0.15)
                add(hat(0.03), x + bt / 4, 0.06, 0.4)
                add(hat(0.03), x + 3 * bt / 4, 0.06, 0.58)
                add(pluck(ch[(i + 1) % 4] + 24, 0.5, 1.3), x + bt / 4, 0.04, 0.6)
                add(pluck(ch[(i + 3) % 4] + 24, 0.5, 1.3), x + 3 * bt / 4, 0.04, 0.4)
        if name == "results":                                 # the 91 % lands 5.4 s into this scene
            add(riser(1.6), t0 + 3.8, 0.12)
            add(impact(), t0 + 5.4, 0.6)
            for m, dt in ((72, 0.0), (76, 0.2), (79, 0.4), (84, 0.6)):
                add(bell(m, 3.0), t0 + 5.4 + dt, 0.1, 0.5)
        if name == "end":
            pad([48, 55, 60, 64, 67, 72], t0, dur, g=0.05, att=0.05, rel=0.3)
            for m, dt in ((72, 0.0), (76, 0.5), (79, 1.0), (84, 1.5), (88, 2.5)):
                add(bell(m, 3.0), t0 + dt, 0.1, 0.5)
        prev = energy
        t0 += dur
        nxt = scenes[[s for s, _ in scenes].index(name) + 1][0] if name != scenes[-1][0] else None
        if nxt and MOOD.get(nxt, (1,))[0] > energy:           # build into a louder scene
            add(riser(1.2), t0 - 1.2, 0.09)
    for ch in (L, R):
        d = int(0.25 * SR)
        ch[d:] += 0.2 * ch[:-d].copy()
    x = np.arange(n) / SR
    st = np.stack([L, R], 1) * (np.clip(x / 0.3, 0, 1) * np.clip((total - x) / 3.0, 0, 1))[:, None]
    st = np.tanh(st * 1.6) / 1.6
    st /= np.abs(st).max() * 1.1
    with wave.open(str(path), "wb") as wv:
        wv.setnchannels(2)
        wv.setsampwidth(2)
        wv.setframerate(SR)
        wv.writeframes((st * 32767).astype(np.int16).tobytes())
    return path
