#!/usr/bin/env python3
"""Warmer generated music for NOA reels (v2, 10 Dec): Karplus-Strong harp arpeggios,
FM electric-piano chords, soft sub bass, simple melody, convolution reverb.
python3 music2.py out.wav duration bpm seed [accent_times_csv] [key]"""
import sys, wave, numpy as np
SR = 44100
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def ks(freq, dur, bright=0.5, rng=None):
    n = int(SR * dur); p = max(2, int(SR / freq)); rng = rng or np.random.default_rng()
    buf = rng.uniform(-1, 1, p) * 0.5
    buf = np.convolve(buf, np.ones(3) / 3, 'same')
    out = np.zeros(n); dec = 0.996 + 0.003 * bright
    for i in range(n):
        out[i] = buf[i % p]
        j = i % p; buf[j] = dec * 0.5 * (buf[j] + buf[(j + 1) % p])
    env = np.minimum(1, np.arange(n) / (SR * 0.003))
    return out * env
def epiano(freq, dur):
    t = np.arange(int(SR * dur)) / SR
    mod = np.sin(2 * np.pi * freq * 14 * t) * np.exp(-t * 6) * 1.2
    car = np.sin(2 * np.pi * freq * t + mod) + 0.3 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 2)
    env = np.exp(-t * 1.1) * np.minimum(1, t / 0.006)
    return car * env
def reverb(x, secs=2.4, mix=0.32, seed=3):
    rng = np.random.default_rng(seed); n = int(SR * secs); t = np.arange(n) / SR
    ir = rng.normal(0, 1, n) * np.exp(-t * 3.0); ir[:int(SR * 0.012)] = 0; ir /= np.abs(ir).sum() ** 0.5 * 4
    from scipy.signal import fftconvolve
    wet = fftconvolve(x, ir)[:len(x)]
    return (1 - mix) * x + mix * wet / (np.abs(wet).max() + 1e-9) * np.abs(x).max()
def lowpass(x, fc):
    from scipy.signal import butter, lfilter
    b, a = butter(2, fc / (SR / 2)); return lfilter(b, a, x)
def make(path, dur, bpm=84, seed=5, accents=(), key=62):
    rng = np.random.default_rng(seed); n = int(SR * dur); L = np.zeros(n); R = np.zeros(n)
    beat = 60 / bpm; bar = 4 * beat
    # Imaj9  vi9  IVmaj7  V6sus (relative to key)
    prog = [[0, 4, 7, 11, 14], [-3, 0, 4, 7, 11], [-7, -3, 0, 4, 9], [-5, 0, 2, 7, 9]]
    def add(sig, start, pan=0.0, g=1.0):
        a = int(start * SR)
        if a >= n: return
        sig = sig[:n - a] * g; L[a:a + len(sig)] += sig * (1 - pan) ; R[a:a + len(sig)] += sig * (1 + pan)
    nb = int(dur / bar) + 1
    for b in range(nb):
        ch = prog[b % 4]; t0 = b * bar
        for k, iv in enumerate(ch[:4]):                     # e-piano chord, slightly strummed
            add(epiano(mtof(key - 12 + iv), bar + 0.8), t0 + k * 0.025, pan=(k - 1.5) * 0.15, g=0.07)
        add(np.sin(2 * np.pi * mtof(key - 24 + ch[0]) * np.arange(int(SR * bar)) / SR) *
            np.exp(-np.arange(int(SR * bar)) / SR * 0.9) * np.minimum(1, np.arange(int(SR * bar)) / (SR * 0.02)), t0, g=0.16)
        pat = [0, 2, 4, 3, 1, 3, 2, 4]                       # harp 8ths
        for s in range(8):
            iv = ch[pat[s] % len(ch)] + (12 if s in (2, 6) else 0)
            add(ks(mtof(key + iv), 1.6, rng=rng), t0 + s * beat / 2 + rng.uniform(0, 0.012),
                pan=0.35 * np.sin(s), g=0.20 * (1.0 if s % 2 == 0 else 0.75))
        if b % 2 == 1:                                      # tiny melody every 2nd bar
            mel = [ch[3] + 12, ch[2] + 12, ch[1] + 12]
            for m_i, m in enumerate(mel):
                add(epiano(mtof(key + m), 1.4), t0 + beat * (1 + m_i * 1.0), pan=-0.2, g=0.09)
    for a in list(accents)[:2]:                             # soft bell accent
        t = np.arange(int(SR * 2.5)) / SR
        bell = (np.sin(2 * np.pi * mtof(key + 26) * t) + 0.4 * np.sin(2 * np.pi * mtof(key + 33) * t)) * np.exp(-t * 2.2)
        add(bell, a, g=0.05)
    L = reverb(lowpass(L, 7000)); R = reverb(lowpass(R, 7000), seed=4)
    st = np.stack([L, R], 1); fi, fo = int(SR * 0.4), int(SR * 1.5)
    st[:fi] *= np.linspace(0, 1, fi)[:, None]; st[-fo:] *= np.linspace(1, 0, fo)[:, None]
    st /= np.abs(st).max() / 0.85
    with wave.open(path, 'w') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype('<i2').tobytes())
if __name__ == '__main__':
    a = sys.argv; acc = [float(x) for x in a[5].split(',')] if len(a) > 5 and a[5] else []
    make(a[1], float(a[2]), float(a[3]), int(a[4]), acc, int(a[6]) if len(a) > 6 else 62)
