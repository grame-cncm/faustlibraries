"""Measurements of a render shared by the claims scripts.

What a measure means for a library (which keys, which tolerances) stays in
the script; here are the computations two scripts would otherwise each write,
with one floor and one convention.
"""

import math

import numpy as np

FLOOR = 1e-300  # added to a magnitude or an energy before its logarithm


def rms(y):
    return np.sqrt(np.mean(y ** 2))


def cents(f, ref):
    """The interval from REF to F, in cents."""
    return 1200 * math.log2(f / ref)


def band_peak(mag, hz, lo, hi):
    """The largest bin of MAG strictly between LO and HI Hz (HZ: the frequency of each
    bin), and its offset in bins from a parabola through the log magnitudes of it and
    its neighbours: (bin, offset), or None when the largest bin is an edge of the band
    (no peak inside it)."""
    band = np.flatnonzero((hz > lo) & (hz < hi))
    k = band[np.argmax(mag[band])]
    if k in (band[0], band[-1]):
        return None
    a, b, c = np.log(mag[k - 1:k + 2] + FLOOR)
    return k, 0.5 * (a - c) / (a - 2 * b + c)


def blackman_harris(n):
    """4-term Blackman-Harris window: sidelobes at -92 dB, main lobe 4 bins wide each side."""
    t = 2 * np.pi * np.arange(n) / (n - 1)
    return 0.35875 - 0.48829 * np.cos(t) + 0.14128 * np.cos(2 * t) - 0.01168 * np.cos(3 * t)


def alias_db(y, sr, f0):
    """Energy outside the harmonics of f0 against the energy in them (dB), above 20 Hz.

    A Hann window would leak -55 dB of a pure sine past the mask, more than the
    best antialiased functions alias: Blackman-Harris, masked 8 bins each side."""
    x = y - y.mean()
    n = len(x)
    p = np.abs(np.fft.rfft(x * blackman_harris(n))) ** 2
    hz = np.fft.rfftfreq(n, 1 / sr)
    harm = np.zeros(len(p), bool)
    for k in range(1, int(sr / 2 / f0) + 1):
        harm |= np.abs(hz - k * f0) < 8 * sr / n
    above = hz > 20
    inside = p[above & harm].sum()
    return 10 * math.log10(max(p[above & ~harm].sum(), FLOOR) / max(inside, FLOOR))
