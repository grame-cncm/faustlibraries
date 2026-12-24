#!/usr/bin/env python3
"""Generate documentation plots for the library families beyond aanl.lib.

Companion to `plot_lib.py` (the aanl.lib prototype, whose probe runner is
reused here). Each figure shows a property that prose cannot: a frequency
response, an envelope shape, a noise slope, a compression characteristic, a
noise-shaping transfer function. And each figure type embeds *property
assertions* — the lowpass must be -3 dB at its cutoff, the compressor slope
must match its ratio — so the script fails instead of publishing a figure
that contradicts the function's name.

Figures land in doc/docs/img/<prefix>_<name>.svg, where
doc/scripts/inject_plots.py picks them up by naming convention.

    scripts/plot_families.py [--out doc/docs/img] [--only STEM,STEM]

A STEM is a figure's file name without `.svg`, i.e. the library prefix and
the function name (`fi_lowpass`, `co_compressor_mono`, ...): `--only`
regenerates just those figures, the default regenerates all of them.

The probes are compiled and rendered by plot_lib.run_probe (faust -double,
g++, 48 kHz), so the script needs faust, g++, numpy and matplotlib. It ends
with "all figures generated, all property assertions hold" and exit status
0, or with the number of failed assertions (a probe that does not compile
counts as one) and exit status 1. A figure whose assertion fails is still
written, so that it can be inspected.
`make plots` runs it with plot_lib.py (through check_plots.py, which keeps
only the figures whose rendering changed) and rebuilds the documentation.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_lib import ROOT, SR, run_probe  # noqa: E402

COLORS = ["#1f6feb", "#cf222e", "#116329", "#8250df", "#9a6700", "#57606a"]

LIBS = """\
an = library("analyzers.lib");
ba = library("basics.lib");
co = library("compressors.lib");
ef = library("misceffects.lib");
en = library("envelopes.lib");
fi = library("filters.lib");
ma = library("maths.lib");
no = library("noises.lib");
os = library("oscillators.lib");
de = library("delays.lib");
pf = library("phaflangers.lib");
ts = library("tonestacks.lib");
tu = library("tubes.lib");
ve = library("vaeffects.lib");
wa = library("webaudio.lib");
qu = library("quantizers.lib");
re = library("reverbs.lib");
sp = library("spats.lib");
"""

# ve.* filters map normFreq logarithmically: cf = 2*10^(3*nf+1), so 1 kHz is
VA_NF = "0.56632"

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)
        print(f"  ASSERTION FAILED: {msg}")


def spectrum_db(x: np.ndarray, nfft: int) -> tuple[np.ndarray, np.ndarray]:
    """Welch-averaged power spectrum in dB (max-normalized), hop nfft/2."""
    w = np.hanning(nfft)
    acc, count = np.zeros(nfft // 2 + 1), 0
    for start in range(0, len(x) - nfft + 1, nfft // 2):
        seg = x[start:start + nfft] * w
        acc += np.abs(np.fft.rfft(seg)) ** 2
        count += 1
    psd = acc / max(count, 1)
    db = 10 * np.log10(psd / max(psd.max(), 1e-30) + 1e-14)
    return np.fft.rfftfreq(nfft, 1 / SR), db


def db_at(freq: np.ndarray, db: np.ndarray, f: float) -> float:
    return float(np.interp(f, freq, db))


def new_axes(title: str):
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.25)
    return fig, ax


def save(fig, out: Path) -> None:
    fig.tight_layout()
    fig.savefig(out, format="svg")
    plt.close(fig)
    print(f"  {out.name}  ({out.stat().st_size // 1024} kB)")


def matches_design(designs, tol_db: float, floor_db: float = -40.0):
    """A freq_response `custom` check: curve k must follow the exact
    second-order transfer function B(z)/A(z) given by designs[k] = (b, a),
    within `tol_db` wherever the exact response is above `floor_db` (near a
    zero both are ~ -inf dB). The exact impulse response is truncated like the
    probe's, so that a slowly decaying pole (one near z = -1 at 0.499*SR)
    is not counted as an error."""
    def run(stem, freq, curves):
        nfft = 2 * (len(freq) - 1)
        for k, (b, a) in enumerate(designs):
            h = np.zeros(nfft)
            y1 = y2 = 0.0
            for n in range(nfft):  # direct form II impulse response, double
                w = (1.0 if n == 0 else 0.0) - a[1] * y1 - a[2] * y2
                h[n] = b[0] * w + b[1] * y1 + b[2] * y2
                y1, y2 = w, y1
            exact = 20 * np.log10(np.abs(np.fft.rfft(h)) + 1e-12)
            use = exact > floor_db
            err = float(np.max(np.abs(curves[k][use] - exact[use])))
            check(err <= tol_db,
                  f"{stem}: variant {k} is {err:.2g} dB from the exact design, "
                  f"expected <= {tol_db}")
    return run


# ---------------------------------------------------------------------------
# figure types
# ---------------------------------------------------------------------------

def freq_response(out: Path, stem: str, title: str, variants, checks=(),
                  nfft: int = 16384, ylim=(-80, 20), amp: float = 1.0,
                  custom=None, xscale: str = "log") -> None:
    """Impulse response -> FFT magnitude, one curve per (label, expr).

    `amp` scales the probe impulse; a small value keeps a saturating filter
    (tanh ladder, diode) in its linear region, and the magnitude is
    normalized back. `custom(stem, freq, curves)` may run extra cross-curve
    assertions through check(). `xscale="linear"` plots 0 Hz to Nyquist in
    kHz, for a parameter swept uniformly up to Nyquist; more variants than
    COLORS are then drawn in a color gradient, with the legend outside.
    """
    body = ",\n          ".join(f"(imp : {expr})" for _, expr in variants)
    src = LIBS + f"imp = {amp} - {amp}';\nprocess = {body};\n"
    data = run_probe(src, nfft)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    freq = np.fft.rfftfreq(nfft, 1 / SR)
    fig, ax = new_axes(title)
    linear = xscale == "linear"
    xs = 1e-3 if linear else 1.0  # plotted frequency unit: kHz or Hz
    gradient = len(variants) > len(COLORS)
    curves = []
    for i, (label, _) in enumerate(variants):
        mag = np.abs(np.fft.rfft(data[:nfft, i])) / amp
        db = 20 * np.log10(mag + 1e-12)
        curves.append(db)
        color = (plt.cm.viridis(0.9 * i / (len(variants) - 1)) if gradient
                 else COLORS[i % len(COLORS)])
        if linear:
            ax.plot(freq * xs, db, lw=1.3, label=label, color=color)
        else:
            ax.semilogx(freq[1:], db[1:], lw=1.3, label=label, color=color)
    for i, f, expected, tol in checks:
        got = db_at(freq, curves[i], f)
        if tol is None:  # one-sided: expected is an upper bound (attenuation)
            check(got <= expected,
                  f"{stem}: variant {i} at {f:.0f} Hz is {got:+.2f} dB, "
                  f"expected <= {expected:+.1f} dB")
        else:
            check(abs(got - expected) <= tol,
                  f"{stem}: variant {i} at {f:.0f} Hz is {got:+.2f} dB, "
                  f"expected {expected:+.1f} +/- {tol} dB")
            ax.plot([f * xs], [expected], "o", ms=4, mfc="none", color="#333",
                    zorder=5)
    if custom is not None:
        custom(stem, freq, curves)
    if linear:
        ax.set_xlim(0, SR / 2 * xs)
    else:
        ax.set_xlim(20, SR / 2)
    # never clip a resonance peak: extend the top when a curve exceeds it
    top = max(ylim[1], max(c[1:].max() for c in curves) + 4.0)
    ax.set_ylim(ylim[0], top)
    ax.set_xlabel("kHz" if linear else "Hz")
    ax.set_ylabel("dB")
    if gradient:
        ax.legend(fontsize=7, loc="center left", bbox_to_anchor=(1.01, 0.5))
    elif len(variants) > 1:
        ax.legend(fontsize=8, loc="lower left")
    save(fig, out)


def time_curve(out: Path, stem: str, title: str, expr: str, seconds: float,
               gate_expr: str | None = None, checks=()) -> None:
    """Output against time; optional dashed gate overlay."""
    n = int(seconds * SR)
    chans = f"({expr})" + (f", ({gate_expr})" if gate_expr else "")
    src = LIBS + f"process = {chans};\n"
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    t = np.arange(len(data)) / SR
    fig, ax = new_axes(title)
    dec = max(1, len(t) // 4000)
    ax.plot(t[::dec], data[::dec, 0], lw=1.4, color=COLORS[0])
    if gate_expr:
        ax.plot(t[::dec], data[::dec, 1], lw=0.9, ls="--", color="#999",
                label="gate")
        ax.legend(fontsize=8)
    for fn, msg in checks:
        check(bool(fn(data[:, 0])), f"{stem}: {msg}")
    ax.set_xlabel("s")
    ax.set_ylabel("value")
    save(fig, out)


def window_fig(out: Path, stem: str, name: str, expr: str,
               sidelobe_max_db: float | None) -> None:
    """Window shape over [0,1] plus its normalized spectrum (sidelobes)."""
    W = 2048
    src = LIBS + f"x = float(ba.time)/{W}.0;\nprocess = {expr};\n"
    data = run_probe(src, W + 1)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    w = data[:W, 0]
    peak = w[W // 2]
    check(abs(peak - 1.0) < 2e-3 or stem == "an_window_flattop",
          f"{stem}: peak at x=1/2 is {peak:.4f}, expected 1")
    pad = 64 * W
    mag = np.abs(np.fft.rfft(w, pad))
    db = 20 * np.log10(mag / max(mag.max(), 1e-30) + 1e-12)
    bins = np.arange(len(db)) * W / pad  # in DFT-bin units of the window

    fig, (ax_t, ax_f) = plt.subplots(1, 2, figsize=(9.0, 3.2))
    ax_t.plot(np.arange(W) / W, w, lw=1.5, color=COLORS[0])
    ax_t.set_title(f"an.{name} — shape", fontsize=10)
    ax_t.set_xlabel("x")
    ax_t.grid(alpha=0.25)
    ax_f.plot(bins[: len(bins) // 8], db[: len(db) // 8], lw=1.0,
              color=COLORS[1])
    ax_f.set_ylim(-140, 3)
    ax_f.set_xlim(0, 40)
    ax_f.set_title("spectrum (DFT bins)", fontsize=10)
    ax_f.set_xlabel("bins")
    ax_f.set_ylabel("dB")
    ax_f.grid(alpha=0.25)
    if sidelobe_max_db is not None:
        # highest peak outside the main lobe (first local minimum onwards)
        mins = np.where((db[1:-1] < db[:-2]) & (db[1:-1] < db[2:]))[0]
        if len(mins):
            sidelobe = db[mins[0] + 1:].max()
            check(sidelobe <= sidelobe_max_db,
                  f"{stem}: peak sidelobe {sidelobe:.1f} dB, "
                  f"expected <= {sidelobe_max_db} dB")
            ax_f.axhline(sidelobe_max_db, lw=0.7, ls=":", color="#333")
    save(fig, out)


def noise_psd(out: Path, stem: str, title: str, variants,
              slope_checks=()) -> None:
    """Welch PSD of each generator; optional dB/decade slope assertions."""
    n = 1 << 17
    body = ",\n          ".join(f"({expr})" for _, expr in variants)
    src = LIBS + f"process = {body};\n"
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    fig, ax = new_axes(title)
    slopes = []
    for i, (label, _) in enumerate(variants):
        freq, db = spectrum_db(data[:, i], 8192)
        sel = (freq >= 100) & (freq <= 10000)
        fit = np.polyfit(np.log10(freq[sel]), db[sel], 1)
        slopes.append(fit[0])
        dec = 4
        ax.semilogx(freq[1::dec], db[1::dec], lw=0.9,
                    label=f"{label} ({fit[0]:+.1f} dB/dec)",
                    color=COLORS[i % len(COLORS)])
    for i, expected, tol in slope_checks:
        check(abs(slopes[i] - expected) <= tol,
              f"{stem}: variant {i} slope {slopes[i]:+.1f} dB/dec, "
              f"expected {expected:+.1f} +/- {tol}")
    ax.set_xlim(20, SR / 2)
    ax.set_ylim(-70, 5)
    ax.set_xlabel("Hz")
    ax.set_ylabel("dB")
    ax.legend(fontsize=8, loc="lower left")
    save(fig, out)


def static_io(out: Path, stem: str, title: str, variants,
              slope_checks=()) -> None:
    """In/out static characteristic in dB, from a stepped-amplitude sine."""
    step, levels = 12000, 61  # 0.25 s per step, -60..0 dBFS
    src = LIBS + f"""\
n = min({levels - 1}, ba.time / {step}) : int;
amp = pow(10.0, (float(n) - 60.0)/20.0);
src = amp * os.osc(1000);
process = src <: _, {", ".join(f"({expr})" for _, expr in variants)};
"""
    data = run_probe(src, step * levels)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    xdb, ydb = [], [[] for _ in variants]
    for lv in range(levels):
        seg = slice(lv * step + step // 2, (lv + 1) * step)
        xdb.append(20 * np.log10(np.sqrt(np.mean(data[seg, 0] ** 2)) + 1e-12))
        for i in range(len(variants)):
            rms = np.sqrt(np.mean(data[seg, 1 + i] ** 2))
            ydb[i].append(20 * np.log10(rms + 1e-12))
    xdb = np.array(xdb)
    fig, ax = new_axes(title)
    ax.plot(xdb, xdb, lw=0.8, ls=":", color="#999", label="unity")
    for i, (label, _) in enumerate(variants):
        ax.plot(xdb, ydb[i], lw=1.4, label=label,
                color=COLORS[i % len(COLORS)])
    for i, above_db, expected_slope, tol in slope_checks:
        y = np.array(ydb[i])
        sel = xdb >= above_db
        if sel.sum() < 3:
            check(False, f"{stem}: fewer than 3 points above {above_db} dB "
                         f"(input axis is RMS dB, peaks at -3 dBFS)")
            continue
        fit = np.polyfit(xdb[sel], y[sel], 1)
        check(abs(fit[0] - expected_slope) <= tol,
              f"{stem}: variant {i} slope above {above_db} dB is "
              f"{fit[0]:.2f}, expected {expected_slope:.2f} +/- {tol}")
    ax.set_xlabel("input dBFS")
    ax.set_ylabel("output dBFS")
    ax.legend(fontsize=8, loc="upper left")
    save(fig, out)


def error_spectrum(out: Path, stem: str, title: str, variants,
                   tilt_checks=()) -> None:
    """PSD of (processed - input): dither/noise-shaping error spectra."""
    n = 1 << 17
    body = ",\n          ".join(f"(src : {expr}) - src" for _, expr in variants)
    src = LIBS + f"src = os.osc(997)*0.25;\nprocess = {body};\n"
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    fig, ax = new_axes(title)
    tilts = []
    for i, (label, _) in enumerate(variants):
        freq, db = spectrum_db(data[:, i], 8192)
        lo = np.mean(db[(freq >= 500) & (freq <= 3000)])
        hi = np.mean(db[(freq >= 16000) & (freq <= 22000)])
        tilts.append(hi - lo)
        dec = 4
        ax.semilogx(freq[1::dec], db[1::dec], lw=0.9,
                    label=f"{label} (HF-LF {hi - lo:+.0f} dB)",
                    color=COLORS[i % len(COLORS)])
    for i, min_tilt, max_tilt in tilt_checks:
        check(min_tilt <= tilts[i] <= max_tilt,
              f"{stem}: variant {i} HF-LF tilt {tilts[i]:+.1f} dB, "
              f"expected in [{min_tilt}, {max_tilt}]")
    ax.set_xlim(100, SR / 2)
    ax.set_ylim(-60, 5)
    ax.set_xlabel("Hz")
    ax.set_ylabel("dB (error PSD)")
    ax.legend(fontsize=8, loc="lower right")
    save(fig, out)


def osc_fig(out: Path, stem: str, title: str, expr: str, f0: float,
            alias_max: float | None = None, alias_min: float | None = None,
            fund_within: float = 6.0) -> None:
    """Waveform (3 periods) + spectrum with the true-harmonic grid.

    The *alias floor* is the loudest bin at least 150 Hz away from every
    true (unreflected) harmonic of f0 — everything there is aliasing or
    noise by definition. An upper bound asserts band-limitation, a lower
    bound asserts that a deliberately naive oscillator does alias.
    """
    n, settle = 32768, 2048
    src = LIBS + f"process = {expr};\n"
    data = run_probe(src, n + settle)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    y = data[settle:settle + n, 0]
    freq = np.fft.rfftfreq(n, 1 / SR)
    db = 20 * np.log10(np.abs(np.fft.rfft(y * np.hanning(n))) + 1e-12)
    db -= db.max()
    marks = np.arange(1, int((SR / 2) / f0) + 1) * f0
    dist = np.min(np.abs(freq[:, None] - marks[None, :]), axis=1)
    sel = (freq > 300) & (dist > 150)
    floor = float(db[sel].max())
    k0 = int(round(f0 * n / SR))
    fund = float(db[k0 - 3:k0 + 4].max())
    check(fund >= -fund_within,
          f"{stem}: fundamental {fund:+.1f} dB below the spectral peak")
    if alias_max is not None:
        check(floor <= alias_max,
              f"{stem}: alias floor {floor:+.1f} dB, expected <= {alias_max}")
    if alias_min is not None:
        check(floor >= alias_min,
              f"{stem}: alias floor {floor:+.1f} dB, expected >= {alias_min}"
              " (this oscillator is supposed to alias)")

    fig, (ax_t, ax_f) = plt.subplots(1, 2, figsize=(9.0, 3.2))
    per = int(3 * SR / f0) + 1
    ax_t.plot(np.arange(per) / SR * 1000, y[:per], lw=1.2, color=COLORS[0])
    ax_t.set_title(f"{title} — waveform", fontsize=10)
    ax_t.set_xlabel("ms")
    ax_t.grid(alpha=0.25)
    group = 4
    keep = (len(db) // group) * group
    dbd = db[:keep].reshape(-1, group).max(axis=1)
    fqd = freq[:keep].reshape(-1, group).mean(axis=1)
    for m in marks[:40]:
        ax_f.axvline(m, color="#d0d7de", lw=0.7, zorder=0)
    ax_f.plot(fqd, dbd, lw=0.8, color=COLORS[1])
    ax_f.axhline(floor, lw=0.7, ls=":", color="#333")
    ax_f.set_xlim(0, SR / 2)
    ax_f.set_ylim(-120, 5)
    ax_f.set_title(f"spectrum, {f0:.0f} Hz (dotted = alias floor "
                   f"{floor:.0f} dB)", fontsize=10)
    ax_f.set_xlabel("Hz")
    ax_f.set_ylabel("dB")
    ax_f.grid(alpha=0.25)
    save(fig, out)


def tube_fig(out: Path, stem: str, title: str, expr: str,
             f0: float = 220.0, drive: float = 0.5) -> None:
    """Driven tube stage: waveform asymmetry + harmonic spectrum.

    Asserts the triode signature: a second harmonic well above the floor.
    """
    n, settle = 32768, SR  # a full second lets the cathode highpass settle
    src = LIBS + f"process = {drive} * os.osc({f0}) : {expr};\n"
    data = run_probe(src, n + settle)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    y = data[settle:settle + n, 0]
    freq = np.fft.rfftfreq(n, 1 / SR)
    db = 20 * np.log10(np.abs(np.fft.rfft(y * np.hanning(n))) + 1e-12)
    db -= db.max()

    def harm(k):
        i = int(round(k * f0 * n / SR))
        return float(db[i - 3:i + 4].max())

    check(harm(1) > -1.0, f"{stem}: fundamental is not the spectral peak")
    check(harm(2) > -70.0,
          f"{stem}: second harmonic {harm(2):+.1f} dB, expected > -70"
          " (triode asymmetry)")

    fig, (ax_t, ax_f) = plt.subplots(1, 2, figsize=(9.0, 3.2))
    per = int(3 * SR / f0) + 1
    ax_t.plot(np.arange(per) / SR * 1000, y[:per], lw=1.2, color=COLORS[0])
    ax_t.set_title(f"{title} — output, {drive} * osc({f0:.0f})", fontsize=10)
    ax_t.set_xlabel("ms")
    ax_t.grid(alpha=0.25)
    kmax = 12
    ax_f.stem([k * f0 for k in range(1, kmax + 1)],
              [max(harm(k), -100) for k in range(1, kmax + 1)], basefmt=" ")
    ax_f.set_ylim(-100, 5)
    ax_f.set_title("harmonics (dB rel. fundamental)", fontsize=10)
    ax_f.set_xlabel("Hz")
    ax_f.set_ylabel("dB")
    ax_f.grid(alpha=0.25)
    save(fig, out)


def edc_fig(out: Path, stem: str, title: str, expr: str, seconds: float,
            mono_in: bool = False, rt_request: float | None = None) -> None:
    """Schroeder energy decay curve of a reverb's impulse response.

    The RT60 is fitted on the -5..-25 dB stretch of the EDC; when the
    reverb was asked for a specific decay time, the fit must land within
    a factor of two of it, and every EDC must reach -30 dB by the end.
    """
    n = int(seconds * SR)
    pipe = "imp :" if mono_in else "imp <:"
    src = LIBS + f"imp = 1-1';\nprocess = {pipe} {expr};\n"
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    t = np.arange(n) / SR
    fig, ax = new_axes(title)
    rt_txt = ""
    for ch in range(data.shape[1]):
        x = data[:n, ch]
        edc = np.cumsum(x[::-1] ** 2)[::-1]
        db = 10 * np.log10(edc / max(edc[0], 1e-30) + 1e-14)
        dec = max(1, n // 4000)
        ax.plot(t[::dec], db[::dec], lw=1.2,
                label=f"ch {ch}", color=COLORS[ch % len(COLORS)])
        check(db[-2] <= -30.0,
              f"{stem}: ch {ch} EDC only reaches {db[-2]:.1f} dB "
              f"in {seconds} s, expected <= -30")
        sel = (db <= -5.0) & (db >= -25.0)
        if ch == 0 and sel.sum() > 10:
            slope = np.polyfit(t[sel], db[sel], 1)[0]
            rt = -60.0 / slope
            rt_txt = f", fitted RT60 = {rt:.2f} s"
            if rt_request is not None:
                check(rt_request / 2 <= rt <= rt_request * 2,
                      f"{stem}: fitted RT60 {rt:.2f} s vs requested "
                      f"{rt_request} s (factor > 2)")
    ax.set_title(title + rt_txt, fontsize=10)
    ax.set_xlabel("s")
    ax.set_ylabel("EDC dB")
    ax.set_ylim(-80, 3)
    ax.legend(fontsize=8, loc="upper right")
    save(fig, out)


def binaural_fig(out: Path, stem: str, title: str) -> None:
    """ITD and broadband ILD of sp.binauralModel across azimuth."""
    azs = list(range(-90, 91, 15))
    n = 65536
    body = ",\n ".join(f"(nz : sp.binauralModel({az}.0))" for az in azs)
    src = LIBS + f"nz = no.noise;\nprocess = {body};\n"
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    itd_ms, ild_db = [], []
    for i in range(len(azs)):
        L, R = data[:n, 2 * i], data[:n, 2 * i + 1]
        corr = np.correlate(L[512:-512], R[:n], mode="valid")
        lag = np.argmax(np.abs(corr)) - 512  # >0: right leads (left delayed)
        itd_ms.append(1000.0 * lag / SR)
        ild_db.append(20 * np.log10(np.sqrt(np.mean(R ** 2))
                                    / np.sqrt(np.mean(L ** 2))))
    itd_ms, ild_db = np.array(itd_ms), np.array(ild_db)
    z = azs.index(0)
    check(abs(itd_ms[z]) <= 0.05, f"{stem}: ITD at 0 deg is {itd_ms[z]:.2f} ms")
    check(0.4 <= abs(itd_ms[-1]) <= 0.9,
          f"{stem}: |ITD| at +90 deg is {abs(itd_ms[-1]):.2f} ms, "
          "expected in 0.4..0.9 (Woodworth, 8.75 cm head)")
    check(ild_db[-1] >= 2.0,
          f"{stem}: ILD at +90 deg is {ild_db[-1]:+.1f} dB, expected >= +2")
    check(ild_db[0] <= -2.0,
          f"{stem}: ILD at -90 deg is {ild_db[0]:+.1f} dB, expected <= -2")

    fig, (ax_t, ax_l) = plt.subplots(1, 2, figsize=(9.0, 3.2))
    ax_t.plot(azs, itd_ms, "o-", lw=1.3, ms=3, color=COLORS[0])
    ax_t.set_title(f"{title} — ITD", fontsize=10)
    ax_t.set_xlabel("azimuth (deg)")
    ax_t.set_ylabel("ms (positive: left ear delayed)")
    ax_t.grid(alpha=0.25)
    ax_l.plot(azs, ild_db, "o-", lw=1.3, ms=3, color=COLORS[1])
    ax_l.set_title("broadband ILD (right - left)", fontsize=10)
    ax_l.set_xlabel("azimuth (deg)")
    ax_l.set_ylabel("dB")
    ax_l.grid(alpha=0.25)
    save(fig, out)


def quantize_fig(out: Path, stem: str, title: str, expr: str,
                 staircase: bool) -> None:
    """Continuous sweep in, quantized frequency out, against the identity."""
    n = 48000
    src = LIBS + (f"x = 220.0 * pow(2.0, float(ba.time)/{n}.0*2.0);\n"
                  f"process = x, ({expr});\n")
    data = run_probe(src, n)
    if data is None:
        failures.append(f"{stem}: probe did not compile")
        print(f"  PROBE FAILED: {stem}")
        return
    x, y = data[:n, 0], data[:n, 1]
    if staircase:
        vals = np.unique(np.round(y, 3))
        check(8 <= len(vals) <= 24,
              f"{stem}: {len(vals)} distinct output values over 2 octaves,"
              " expected 8..24 (a 7-degree scale)")
        check(float(np.min(np.diff(y))) >= -1e-6,
              f"{stem}: quantized output is not monotone over a rising sweep")
    fig, ax = new_axes(title)
    ax.plot(x, x, lw=0.8, ls=":", color="#999", label="identity")
    ax.plot(x[::20], y[::20], lw=1.4, color=COLORS[0], label="output")
    ax.set_xlabel("input Hz")
    ax.set_ylabel("output Hz")
    ax.legend(fontsize=8, loc="upper left")
    save(fig, out)


# ---------------------------------------------------------------------------
# phase A registry
# ---------------------------------------------------------------------------

def build_all(out_dir: Path, wanted: set[str]) -> None:
    def go(stem):
        return not wanted or stem in wanted

    # ---- filters.lib: frequency responses -------------------------------
    if go("fi_lowpass"):
        freq_response(out_dir / "fi_lowpass.svg", "fi_lowpass",
                      "fi.lowpass(N, 1000) — Butterworth orders",
                      [(f"N={n}", f"fi.lowpass({n}, 1000.0)") for n in (1, 2, 4, 8)],
                      checks=[(i, 1000.0, -3.01, 0.5) for i in range(4)])
    if go("fi_highpass"):
        freq_response(out_dir / "fi_highpass.svg", "fi_highpass",
                      "fi.highpass(N, 1000) — Butterworth orders",
                      [(f"N={n}", f"fi.highpass({n}, 1000.0)") for n in (1, 2, 4, 8)],
                      checks=[(i, 1000.0, -3.01, 0.5) for i in range(4)])
    if go("fi_lowpass3e"):
        freq_response(out_dir / "fi_lowpass3e.svg", "fi_lowpass3e",
                      "fi.lowpass3e(1000) — 3rd-order elliptic",
                      [("lowpass3e", "fi.lowpass3e(1000.0)")],
                      checks=[(0, 100.0, 0.0, 1.0), (0, 4000.0, -38.0, 8.0)])
    if go("fi_lowpass6e"):
        freq_response(out_dir / "fi_lowpass6e.svg", "fi_lowpass6e",
                      "fi.lowpass6e(1000) — 6th-order elliptic",
                      [("lowpass6e", "fi.lowpass6e(1000.0)")],
                      checks=[(0, 100.0, 0.0, 1.0), (0, 4000.0, -60.0, 25.0)],
                      ylim=(-100, 20))
    if go("fi_highpass3e"):
        freq_response(out_dir / "fi_highpass3e.svg", "fi_highpass3e",
                      "fi.highpass3e(1000) — 3rd-order elliptic",
                      [("highpass3e", "fi.highpass3e(1000.0)")],
                      checks=[(0, 10000.0, 0.0, 1.0), (0, 250.0, -38.0, 8.0)])
    if go("fi_highpass6e"):
        freq_response(out_dir / "fi_highpass6e.svg", "fi_highpass6e",
                      "fi.highpass6e(1000) — 6th-order elliptic",
                      [("highpass6e", "fi.highpass6e(1000.0)")],
                      checks=[(0, 10000.0, 0.0, 1.0), (0, 250.0, -80.0, 30.0)],
                      ylim=(-110, 20))
    if go("fi_bandpass"):
        freq_response(out_dir / "fi_bandpass.svg", "fi_bandpass",
                      "fi.bandpass(Nh, 500, 2000)",
                      [(f"Nh={n}", f"fi.bandpass({n}, 500.0, 2000.0)") for n in (1, 2, 4)],
                      checks=[(2, 1000.0, 0.0, 1.0), (2, 100.0, -60.0, 20.0)])
    if go("fi_bandstop"):
        freq_response(out_dir / "fi_bandstop.svg", "fi_bandstop",
                      "fi.bandstop(Nh, 500, 2000)",
                      [(f"Nh={n}", f"fi.bandstop({n}, 500.0, 2000.0)") for n in (1, 2, 4)],
                      # Nh zeros at the prewarped geometric center (1001.6 Hz at
                      # 48 kHz): -53 dB at 1 kHz for Nh=1, -213 dB for Nh=4.
                      checks=[(2, 50.0, 0.0, 1.0), (0, 1000.0, -40.0, None),
                              (2, 1000.0, -100.0, None)],
                      ylim=(-90, 20))
    if go("fi_resonlp"):
        freq_response(out_dir / "fi_resonlp.svg", "fi_resonlp",
                      "fi.resonlp(1000, Q, 1)",
                      [(f"Q={q}", f"fi.resonlp(1000.0, {q}.0, 1.0)") for q in (1, 4, 16)],
                      checks=[(2, 1000.0, 24.0, 3.0), (0, 100.0, 0.0, 1.0)],
                      ylim=(-60, 32))
    if go("fi_resonhp"):
        freq_response(out_dir / "fi_resonhp.svg", "fi_resonhp",
                      "fi.resonhp(1000, Q, 1)",
                      [(f"Q={q}", f"fi.resonhp(1000.0, {q}.0, 1.0)") for q in (1, 4, 16)],
                      checks=[(0, 10000.0, 0.0, 1.0)], ylim=(-60, 32))
    if go("fi_resonbp"):
        freq_response(out_dir / "fi_resonbp.svg", "fi_resonbp",
                      "fi.resonbp(1000, Q, 1)",
                      [(f"Q={q}", f"fi.resonbp(1000.0, {q}.0, 1.0)") for q in (1, 4, 16)],
                      ylim=(-60, 10))
    if go("fi_peak_eq"):
        freq_response(out_dir / "fi_peak_eq.svg", "fi_peak_eq",
                      "fi.peak_eq(L, 1000, 500)",
                      [("+12 dB", "fi.peak_eq(12.0, 1000.0, 500.0)"),
                       ("-12 dB", "fi.peak_eq(-12.0, 1000.0, 500.0)")],
                      checks=[(0, 1000.0, 12.0, 1.0), (1, 1000.0, -12.0, 1.0),
                              (0, 50.0, 0.0, 0.8)],
                      ylim=(-20, 20))
    if go("fi_low_shelf"):
        freq_response(out_dir / "fi_low_shelf.svg", "fi_low_shelf",
                      "fi.low_shelf(L, 500)",
                      [("+12 dB", "fi.low_shelf(12.0, 500.0)"),
                       ("-12 dB", "fi.low_shelf(-12.0, 500.0)")],
                      checks=[(0, 30.0, 12.0, 1.0), (1, 30.0, -12.0, 1.0),
                              (0, 20000.0, 0.0, 1.0)],
                      ylim=(-20, 20))
    if go("fi_high_shelf"):
        freq_response(out_dir / "fi_high_shelf.svg", "fi_high_shelf",
                      "fi.high_shelf(L, 2000)",
                      [("+12 dB", "fi.high_shelf(12.0, 2000.0)"),
                       ("-12 dB", "fi.high_shelf(-12.0, 2000.0)")],
                      checks=[(0, 20000.0, 12.0, 1.5), (1, 20000.0, -12.0, 1.5),
                              (0, 30.0, 0.0, 1.0)],
                      ylim=(-20, 20))
    # notchw and peak_eq_rm: frequency swept from 0 to the Nyquist limit
    # (where the section becomes first order, as at 0), each curve checked
    # against the exact design: notchw is (1 + A(z))/2 and peak_eq_rm
    # (1 + A(z))/2 + K*(1 - A(z))/2, A the second-order allpass
    # (a2 + a1/z + 1/z^2)/(1 + a1/z + a2/z^2).
    sweep = [k * SR / 20 for k in range(11)]
    swept = sweep

    def allpass_parts(a1, a2):
        a = np.array([1.0, a1, a2])
        return a, a[::-1]  # denominator, allpass numerator

    if go("fi_notchw"):
        wn = np.pi * 500.0 / SR  # dcblockerat(width/2)
        p = (1 - wn) / (1 + wn)
        designs = []
        for f in swept:
            a, an = allpass_parts(-(1 + p * p) * np.cos(2 * np.pi * f / SR), p * p)
            designs.append(((a + an) / 2, a))
        freq_response(out_dir / "fi_notchw.svg", "fi_notchw",
                      "fi.notchw(1000, f), f = 0 to SR/2",
                      [(f"{f / 1000:.1f} kHz", f"fi.notchw(1000.0, {f})")
                       for f in sweep],
                      checks=[(k, f, -30.0, None) for k, f in enumerate(swept)],
                      ylim=(-80, 5), xscale="linear",
                      custom=matches_design(designs, 0.01))
    if go("fi_peak_eq_rm"):
        t = np.tan(np.pi * 1000.0 / SR)
        k2 = (1 - t) / (1 + t)
        gain = 10 ** (12 / 20)
        designs = []
        for f in swept:
            a, an = allpass_parts(-np.cos(2 * np.pi * f / SR) * (1 + k2), k2)
            designs.append(((a + an) / 2 + gain * (a - an) / 2, a))
        freq_response(out_dir / "fi_peak_eq_rm.svg", "fi_peak_eq_rm",
                      "fi.peak_eq_rm(12, f, tan(PI*1000/SR)), f = 0 to SR/2",
                      [(f"{f / 1000:.1f} kHz",
                        f"fi.peak_eq_rm(12.0, {f}, tan(ma.PI*1000.0/ma.SR))")
                       for f in sweep],
                      checks=[(k, f, 12.0, 0.1) for k, f in enumerate(swept)],
                      ylim=(-3, 15), xscale="linear",
                      custom=matches_design(designs, 0.01))
    if go("fi_dcblocker"):
        freq_response(out_dir / "fi_dcblocker.svg", "fi_dcblocker",
                      "fi.dcblocker — -3 dB near 35 Hz at 44.1/48 kHz",
                      [("dcblocker", "fi.dcblocker")],
                      checks=[(0, 1000.0, 0.0, 0.5), (0, 35.0, -2.5, 2.0)],
                      ylim=(-40, 10))
    if go("fi_itu_r_bs_1770_4_kfilter"):
        freq_response(out_dir / "fi_itu_r_bs_1770_4_kfilter.svg",
                      "fi_itu_r_bs_1770_4_kfilter",
                      "fi.itu_r_bs_1770_4_kfilter — K-weighting, 0 dB at 997 Hz",
                      [("K-filter", "fi.itu_r_bs_1770_4_kfilter")],
                      checks=[(0, 997.0, 0.0, 0.1), (0, 60.0, -3.2, 1.5),
                              (0, 10000.0, 4.0, 1.0)],
                      ylim=(-30, 10))
    if go("fi_highpass_plus_lowpass"):
        freq_response(out_dir / "fi_highpass_plus_lowpass.svg",
                      "fi_highpass_plus_lowpass",
                      "fi.highpass_plus_lowpass(N, 1000) — allpass magnitude",
                      [(f"N={n}", f"fi.highpass_plus_lowpass({n}, 1000.0)")
                       for n in (3, 5)],
                      checks=[(0, 100.0, 0.0, 0.5), (0, 1000.0, 0.0, 0.5),
                              (0, 10000.0, 0.0, 0.5),
                              (1, 1000.0, 0.0, 0.5)],
                      ylim=(-12, 12))

    # ---- an.window_*: shape + sidelobes ---------------------------------
    windows = [
        ("rect", "an.window_rect(x)", -13.0),
        ("hann", "an.window_hann(x)", -31.0),
        ("hamming", "an.window_hamming(x)", -40.0),
        ("blackman", "an.window_blackman(x)", -57.0),
        ("blackman_harris", "an.window_blackman_harris(x)", -91.0),
        ("nuttall", "an.window_nuttall(x)", -92.0),
        ("flattop", "an.window_flattop(x)", -68.0),
        ("bartlett", "an.window_bartlett(x)", -26.0),
        ("tukey", "an.window_tukey(0.5, x)", None),
        ("kaiser", "an.window_kaiser(8.6, x)", -62.0),
    ]
    for name, expr, side in windows:
        stem = f"an_window_{name}"
        if go(stem):
            window_fig(out_dir / f"{stem}.svg", stem, f"window_{name}", expr,
                       side)

    # ---- envelopes.lib: time curves -------------------------------------
    envs = [
        ("en_ar", "en.ar(0.05, 0.2, g)",
         [(lambda y: y.max() > 0.9, "attack must reach ~1"),
          (lambda y: abs(y[-1]) < 0.05, "release must return to 0")]),
        ("en_asr", "en.asr(0.05, 0.7, 0.2, g)",
         [(lambda y: abs(y[int(0.35 * SR)] - 0.7) < 0.05,
           "sustain must sit at 0.7"),
          (lambda y: abs(y[-1]) < 0.05, "release must return to 0")]),
        ("en_adsr", "en.adsr(0.05, 0.1, 0.7, 0.2, g)",
         [(lambda y: y.max() > 0.9, "attack must reach ~1"),
          (lambda y: abs(y[int(0.35 * SR)] - 0.7) < 0.05,
           "sustain must sit at 0.7"),
          (lambda y: abs(y[-1]) < 0.05, "release must return to 0")]),
        ("en_are", "en.are(0.05, 0.2, g)",
         [(lambda y: y.max() > 0.9, "attack must reach ~1"),
          (lambda y: abs(y[-1]) < 0.02, "release must return to 0")]),
        ("en_asre", "en.asre(0.05, 0.7, 0.2, g)",
         [(lambda y: abs(y[int(0.35 * SR)] - 0.7) < 0.05,
           "sustain must sit at 0.7")]),
        ("en_adsre", "en.adsre(0.05, 0.1, 0.7, 0.2, g)",
         [(lambda y: abs(y[int(0.35 * SR)] - 0.7) < 0.07,
           "sustain must sit near 0.7")]),
    ]
    for stem, expr, chk in envs:
        if go(stem):
            name = stem.split("_", 1)[1]
            time_curve(out_dir / f"{stem}.svg", stem,
                       f"en.{name} — gate 0.4 s on", expr, seconds=0.8,
                       gate_expr="g", checks=chk)

    # ---- noises.lib: spectra --------------------------------------------
    if go("no_noise"):
        noise_psd(out_dir / "no_noise.svg", "no_noise",
                  "no.noise — white",
                  [("noise", "no.noise")], slope_checks=[(0, 0.0, 1.5)])
    if go("no_pink_noise"):
        noise_psd(out_dir / "no_pink_noise.svg", "no_pink_noise",
                  "no.pink_noise — -10 dB/decade",
                  [("pink_noise", "no.pink_noise")],
                  slope_checks=[(0, -10.0, 2.0)])
    if go("no_colored_noise"):
        noise_psd(out_dir / "no_colored_noise.svg", "no_colored_noise",
                  "no.colored_noise(4, alpha)",
                  [("alpha=-0.5", "no.colored_noise(4, -0.5)"),
                   ("alpha=+0.5", "no.colored_noise(4, 0.5)")],
                  slope_checks=[(0, -10.0, 5.0), (1, 10.0, 5.0)])

    # ---- compressors.lib: static characteristics ------------------------
    if go("co_compressor_mono"):
        static_io(out_dir / "co_compressor_mono.svg", "co_compressor_mono",
                  "co.compressor_mono(ratio, -20 dB, 5 ms, 100 ms)",
                  [(f"ratio {r}:1",
                    f"co.compressor_mono({r}.0, -20.0, 0.005, 0.1)")
                   for r in (2, 4, 8)],
                  slope_checks=[(0, -10, 1 / 2, 0.15), (1, -10, 1 / 4, 0.15),
                                (2, -10, 1 / 8, 0.15)])
    if go("co_limiter_1176_R4_mono"):
        static_io(out_dir / "co_limiter_1176_R4_mono.svg",
                  "co_limiter_1176_R4_mono",
                  "co.limiter_1176_R4_mono — 4:1 above -6 dB",
                  [("limiter_1176_R4", "co.limiter_1176_R4_mono")],
                  slope_checks=[(0, -8, 1 / 4, 0.2)])

    # ---- dither: error spectra ------------------------------------------
    if go("ef_dither"):
        error_spectrum(out_dir / "ef_dither.svg", "ef_dither",
                       "ef.dither(16) — requantization error (flat)",
                       [("dither(16)", "ef.dither(16)")],
                       tilt_checks=[(0, -4.0, 4.0)])
    if go("ef_dither_shaped"):
        error_spectrum(out_dir / "ef_dither_shaped.svg", "ef_dither_shaped",
                       "ef.dither_shaped(K, 16) — noise-shaped error",
                       [("K=1", "ef.dither_shaped(1, 16)"),
                        ("K=2", "ef.dither_shaped(2, 16)")],
                       tilt_checks=[(0, 8.0, 30.0), (1, 18.0, 45.0)])

    # ================= phase B =================

    # ---- oscillators.lib: waveform + alias floor ------------------------
    F0B = 2789.0  # not a divisor of SR: folded harmonics land off-harmonic
    oscs = [
        ("os_osc", "os.osc", f"os.osc({F0B})", dict(alias_max=-80.0)),
        ("os_lf_saw", "os.lf_saw (naive)", f"os.lf_saw({F0B})",
         dict(alias_min=-25.0)),
        ("os_lf_squarewave", "os.lf_squarewave (naive)",
         f"os.lf_squarewave({F0B})", dict(alias_min=-25.0)),
        ("os_lf_triangle", "os.lf_triangle (naive)",
         f"os.lf_triangle({F0B})", dict()),
        ("os_lf_imptrain", "os.lf_imptrain (naive)",
         f"os.lf_imptrain({F0B})", dict(alias_min=-12.0, fund_within=12.0)),
        ("os_sawN", "os.sawN(4)", f"os.sawN(4, {F0B})",
         dict(alias_max=-30.0)),
        ("os_squareN", "os.squareN(4)", f"os.squareN(4, {F0B})",
         dict(alias_max=-35.0)),
        ("os_triangleN", "os.triangleN(4)", f"os.triangleN(4, {F0B})",
         dict(alias_max=-48.0)),
        ("os_polyblep_saw", "os.polyblep_saw", f"os.polyblep_saw({F0B})",
         dict(alias_max=-25.0)),
        ("os_polyblep_square", "os.polyblep_square",
         f"os.polyblep_square({F0B})", dict(alias_max=-25.0)),
        ("os_polyblep_triangle", "os.polyblep_triangle",
         f"os.polyblep_triangle({F0B})", dict(alias_max=-40.0)),
        ("os_CZsaw", "os.CZsaw(index 0.8)",
         f"os.CZsaw(os.lf_sawpos({F0B}), 0.8)", dict()),
        ("os_CZsquare", "os.CZsquare(index 0.8)",
         f"os.CZsquare(os.lf_sawpos({F0B}), 0.8)", dict()),
        ("os_CZresSaw", "os.CZresSaw(res 2.5)",
         f"os.CZresSaw(os.lf_sawpos({F0B}), 2.5)", dict(fund_within=25.0)),
    ]
    for stem, title, expr, kw in oscs:
        if go(stem):
            osc_fig(out_dir / f"{stem}.svg", stem, title, expr, F0B, **kw)

    # ---- vaeffects.lib: responses at growing resonance ------------------
    def resonance_grows(stem, freq, curves, ref_hz=100.0):
        # peak-to-passband contrast, immune to the Moog passband droop and
        # to the diode ladder's intrinsic gain
        lo = curves[0][1:].max() - db_at(freq, curves[0], ref_hz)
        hi = curves[2][1:].max() - db_at(freq, curves[2], ref_hz)
        check(hi >= lo + 6.0,
              f"{stem}: peak/passband contrast grows only "
              f"{hi - lo:+.1f} dB from the lowest to the highest Q")

    def resonance_grows_hpf(stem, freq, curves):
        resonance_grows(stem, freq, curves, ref_hz=10000.0)

    # the ladders map Q over 0.707..25 (self-oscillation at 25); the
    # korg35/oberheim/sallenKey family uses 0.707..10
    for stem, fn in [("ve_moogLadder", "ve.moogLadder"),
                     ("ve_moogHalfLadder", "ve.moogHalfLadder")]:
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem,
                          f"{fn}(normFreq 1 kHz, Q) — small-signal response",
                          [(f"Q={q}", f"{fn}({VA_NF}, {q})")
                           for q in (1.0, 10.0, 20.0)],
                          checks=[(0, 100.0, 0.0, 3.0),
                                  (0, 10000.0, -20.0, None)],
                          amp=0.001, custom=resonance_grows, ylim=(-80, 25))
    if go("ve_diodeLadder"):
        # Tarr's diode ladder has a large intrinsic passband gain, so its
        # properties are asserted relative to its own passband
        def diode_checks(stem, freq, curves):
            resonance_grows(stem, freq, curves)
            check(db_at(freq, curves[0], 10000.0)
                  <= db_at(freq, curves[0], 100.0) - 30.0,
                  f"{stem}: less than 30 dB of rolloff a decade above cutoff")
        freq_response(out_dir / "ve_diodeLadder.svg", "ve_diodeLadder",
                      "ve.diodeLadder(normFreq 1 kHz, Q) — small-signal response",
                      [(f"Q={q}", f"ve.diodeLadder({VA_NF}, {q})")
                       for q in (1.0, 10.0, 20.0)],
                      amp=0.001, custom=diode_checks, ylim=(-40, 65))
    for stem, fn in [("ve_korg35LPF", "ve.korg35LPF"),
                     ("ve_oberheimLPF", "ve.oberheimLPF"),
                     ("ve_sallenKey2ndOrderLPF", "ve.sallenKey2ndOrderLPF")]:
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem,
                          f"{fn}(normFreq 1 kHz, Q) — small-signal response",
                          [(f"Q={q}", f"{fn}({VA_NF}, {q})")
                           for q in (0.707, 2.0, 8.0)],
                          checks=[(0, 100.0, 0.0, 3.0),
                                  (0, 10000.0, -20.0, None)],
                          amp=0.001, custom=resonance_grows, ylim=(-80, 25))
    va_hpf = [("ve_korg35HPF", "ve.korg35HPF"),
              ("ve_oberheimHPF", "ve.oberheimHPF"),
              ("ve_sallenKey2ndOrderHPF", "ve.sallenKey2ndOrderHPF")]
    for stem, fn in va_hpf:
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem,
                          f"{fn}(normFreq 1 kHz, Q) — small-signal response",
                          [(f"Q={q}", f"{fn}({VA_NF}, {q})")
                           for q in (0.707, 2.0, 8.0)],
                          checks=[(0, 10000.0, 0.0, 3.0),
                                  (0, 100.0, -20.0, None)],
                          amp=0.001, custom=resonance_grows_hpf,
                          ylim=(-80, 25))
    for stem, fn, chk in [
            ("ve_oberheimBPF", "ve.oberheimBPF",
             [(0, 100.0, -12.0, None), (0, 10000.0, -12.0, None)]),
            ("ve_oberheimBSF", "ve.oberheimBSF",
             [(0, 1000.0, -12.0, None), (0, 100.0, 0.0, 2.0),
              (0, 10000.0, 0.0, 2.0)]),
            ("ve_sallenKey2ndOrderBPF", "ve.sallenKey2ndOrderBPF",
             [(0, 100.0, -12.0, None), (0, 10000.0, -12.0, None)])]:
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem,
                          f"{fn}(normFreq 1 kHz, Q) — small-signal response",
                          [(f"Q={q}", f"{fn}({VA_NF}, {q})")
                           for q in (0.707, 2.0, 8.0)],
                          checks=chk, amp=0.001, ylim=(-80, 25))
    if go("ve_moog_vcf"):
        freq_response(out_dir / "ve_moog_vcf.svg", "ve_moog_vcf",
                      "ve.moog_vcf(res, 1000)",
                      [(f"res={r}", f"ve.moog_vcf({r}, 1000.0)")
                       for r in (0.0, 0.4, 0.9)],
                      checks=[(0, 10000.0, -30.0, None)],
                      amp=0.001, ylim=(-80, 25))

    # Ivantsov's decramped filters at 10 kHz, against the analog magnitudes
    def follows_analog(analog, tol_db):
        """Curve i within tol_db of analog[i](z), z = j*f/10 kHz, from 20 Hz
        to 20 kHz where the latter is above -80 dB, and within 0.02 dB of it
        at 10 kHz."""
        def custom(stem, freq, curves):
            band = (freq >= 20.0) & (freq <= 20000.0)
            z = 1j * np.maximum(freq, 1.0) / 10000.0
            for i, h in analog.items():
                ref = 20 * np.log10(np.abs(h(z)) + 1e-12)
                gap = np.abs(curves[i] - ref)
                worst = gap[band & (ref > -80.0)].max()
                check(worst <= tol_db, f"{stem}: variant {i} is {worst:.2f} dB "
                      f"off the analog magnitude, expected <= {tol_db} dB")
                at_fc = db_at(freq, gap, 10000.0)
                check(at_fc <= 0.02, f"{stem}: variant {i} is {at_fc:.3f} dB "
                      "off the analog magnitude at its cutoff")
        return custom

    if go("ve_onePoleDecramped"):
        a = 10 ** (12 / 40)  # square root of the 12 dB gain
        freq_response(out_dir / "ve_onePoleDecramped.svg", "ve_onePoleDecramped",
                      "ve.onePoleDecramped — lp, hp, ls and hs at 10 kHz",
                      [("lp", "ve.onePoleDecramped.lp(10000)"),
                       ("hp", "ve.onePoleDecramped.hp(10000)"),
                       ("ls, 12 dB", "ve.onePoleDecramped.ls(10000, 12)"),
                       ("hs, 12 dB", "ve.onePoleDecramped.hs(10000, 12)")],
                      custom=follows_analog({
                          0: lambda z: 1 / (1 + z),
                          1: lambda z: z / (1 + z),
                          2: lambda z: a * (a + z) / (1 + a * z),
                          3: lambda z: a * (1 + a * z) / (a + z)}, 0.5),
                      ylim=(-30, 15))
    if go("ve_svfDecramped"):
        a = 10 ** (12 / 40)
        freq_response(out_dir / "ve_svfDecramped.svg", "ve_svfDecramped",
                      "ve.svfDecramped and fi.svf at 10 kHz (bilinear cramping)",
                      [("ve.svfDecramped.lp, Q=0.707", "ve.svfDecramped.lp(10000, 0.707)"),
                       ("fi.svf.lp, Q=0.707", "fi.svf.lp(10000, 0.707)"),
                       ("ve.svfDecramped.bell, Q=1, 12 dB", "ve.svfDecramped.bell(10000, 1, 12)"),
                       ("fi.svf.bell, Q=1, 12 dB", "fi.svf.bell(10000, 1, 12)")],
                      custom=follows_analog({
                          0: lambda z: 1 / (z * z + z / 0.707 + 1),
                          2: lambda z: (z * z + a * z + 1) / (z * z + z / a + 1)}, 1.0),
                      ylim=(-40, 15))

    if go("ve_butterworthDecramped"):
        fn = "ve.butterworthDecramped"

        def order(n, y):  # magnitude of the Butterworth denominator of order n
            return np.sqrt(1 + np.abs(y) ** (2 * n))

        def bell(n, z):  # 12 dB, Q = 1
            y, a = np.abs(z + 1 / z), 10 ** (12 / 20 / n)
            return (a / (1 / a)) ** (n / 2) * order(n // 2, y / a) / order(n // 2, y * a)

        freq_response(out_dir / "ve_butterworthDecramped.svg",
                      "ve_butterworthDecramped",
                      f"{fn} at 10 kHz, against fi.lowpass",
                      [("lp, N=4", f"{fn}.lp(4, 10000, sqrt(0.5))"),
                       ("fi.lowpass, N=4", "fi.lowpass(4, 10000)"),
                       ("bp, N=4, Q=1", f"{fn}.bp(4, 10000, 1)"),
                       ("bell, N=2, Q=1, 12 dB", f"{fn}.bell(2, 10000, 1, 12)"),
                       ("bell, N=8, Q=1, 12 dB", f"{fn}.bell(8, 10000, 1, 12)")],
                      custom=follows_analog({
                          0: lambda z: 1 / order(4, z),
                          2: lambda z: 1 / order(2, z + 1 / z),
                          3: lambda z: bell(2, z),
                          4: lambda z: bell(8, z)}, 2.5),
                      ylim=(-60, 15))

    # ---- webaudio.lib: the eight biquads --------------------------------
    wa_figs = [
        ("wa_lowpass2", "wa.lowpass2(1000, Q, 0)",
         [(f"Q={q}", f"wa.lowpass2(1000.0, {q}.0, 0.0)") for q in (0, 10, 20)],
         [(0, 40.0, 0.0, 1.0), (0, 10000.0, -35.0, None)]),
        ("wa_highpass2", "wa.highpass2(1000, Q, 0)",
         [(f"Q={q}", f"wa.highpass2(1000.0, {q}.0, 0.0)") for q in (0, 10, 20)],
         [(0, 20000.0, 0.0, 1.0), (0, 100.0, -35.0, None)]),
        ("wa_bandpass2", "wa.bandpass2(1000, Q, 0)",
         [(f"Q={q}", f"wa.bandpass2(1000.0, {q}.0, 0.0)") for q in (1, 5, 20)],
         [(0, 1000.0, 0.0, 1.0), (0, 100.0, -12.0, None)]),
        ("wa_notch2", "wa.notch2(1000, Q, 0)",
         [(f"Q={q}", f"wa.notch2(1000.0, {q}.0, 0.0)") for q in (1, 5, 20)],
         [(0, 1000.0, -20.0, None), (0, 50.0, 0.0, 1.0)]),
        ("wa_allpass2", "wa.allpass2(1000, Q, 0) — flat magnitude",
         [("Q=1", "wa.allpass2(1000.0, 1.0, 0.0)")],
         [(0, 100.0, 0.0, 0.5), (0, 1000.0, 0.0, 0.5),
          (0, 10000.0, 0.0, 0.5)]),
        ("wa_peaking2", "wa.peaking2(1000, gain, 2, 0)",
         [("+12 dB", "wa.peaking2(1000.0, 12.0, 2.0, 0.0)"),
          ("-12 dB", "wa.peaking2(1000.0, -12.0, 2.0, 0.0)")],
         [(0, 1000.0, 12.0, 1.5), (1, 1000.0, -12.0, 1.5),
          (0, 50.0, 0.0, 1.0)]),
        ("wa_lowshelf2", "wa.lowshelf2(1000, gain, 0)",
         [("+12 dB", "wa.lowshelf2(1000.0, 12.0, 0.0)"),
          ("-12 dB", "wa.lowshelf2(1000.0, -12.0, 0.0)")],
         [(0, 50.0, 12.0, 1.5), (1, 50.0, -12.0, 1.5),
          (0, 15000.0, 0.0, 1.5)]),
        ("wa_highshelf2", "wa.highshelf2(1000, gain, 0)",
         [("+12 dB", "wa.highshelf2(1000.0, 12.0, 0.0)"),
          ("-12 dB", "wa.highshelf2(1000.0, -12.0, 0.0)")],
         [(0, 15000.0, 12.0, 1.5), (1, 15000.0, -12.0, 1.5),
          (0, 50.0, 0.0, 1.5)]),
    ]
    for stem, title, variants, chk in wa_figs:
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem, title, variants,
                          checks=chk, ylim=(-60, 20))

    # ---- tonestacks.lib: one EQ figure per amp model --------------------
    def knobs_work(stem, freq, curves):
        # the pots also shift the overall insertion loss, so the invariant
        # is each setting's own bass/treble tilt, not absolute levels
        def tilt(c):
            return db_at(freq, c, 100.0) - db_at(freq, c, 5000.0)
        t, b = curves[1], curves[2]  # treble-full vs bass-full settings
        check(db_at(freq, t, 10000.0) >= db_at(freq, b, 10000.0) + 6.0,
              f"{stem}: treble knob moves < 6 dB at 10 kHz")
        check(tilt(b) >= tilt(t) + 10.0,
              f"{stem}: bass-full vs treble-full tilt contrast "
              f"{tilt(b) - tilt(t):+.1f} dB, expected >= 10")

    TS_MODELS = ["bassman", "mesa", "twin", "princeton", "jcm800", "jcm2000",
                 "jtm45", "mlead", "m2199", "ac30", "ac15", "soldano",
                 "sovtek", "peavey", "ibanez", "roland", "ampeg",
                 "ampeg_rev", "bogner", "groove", "crunch", "fender_blues",
                 "fender_default", "fender_deville", "gibsen"]
    for model in TS_MODELS:
        stem = f"ts_{model}"
        if go(stem):
            freq_response(out_dir / f"{stem}.svg", stem,
                          f"ts.{model}(t, m, l)",
                          [("t=m=l=0.5", f"ts.{model}(0.5, 0.5, 0.5)"),
                           ("treble full", f"ts.{model}(1.0, 0.0, 0.0)"),
                           ("bass full", f"ts.{model}(0.0, 0.0, 1.0)")],
                          custom=knobs_work, ylim=(-45, 10))

    # ---- tubes.lib: driven stages ---------------------------------------
    for tube in ["12AX7", "12AT7", "12AU7", "6V6", "6DJ8", "6C16"]:
        stem = f"tu_T1_{tube}"
        if go(stem):
            tube_fig(out_dir / f"{stem}.svg", stem, f"tu.T1_{tube}",
                     f"tu.T1_{tube}")
    if go("tu_tubestage"):
        tube_fig(out_dir / "tu_tubestage.svg", "tu_tubestage",
                 "tu.tubestage(12AX7 table, 86, 2.7k, 1.58)",
                 "tu.tubestage(tu.tubetable_12AX7_0, 86.0, 2700.0, 1.581656)")

    # ---- phaflangers.lib: frozen-LFO responses --------------------------
    if go("pf_flanger_mono"):
        freq_response(out_dir / "pf_flanger_mono.svg", "pf_flanger_mono",
                      "pf.flanger_mono(512, 48, 1, 0, invert) — 1 ms comb",
                      [("invert=0", "pf.flanger_mono(512, 48.0, 1.0, 0.0, 0.0)"),
                       ("invert=1", "pf.flanger_mono(512, 48.0, 1.0, 0.0, 1.0)")],
                      # invert=0 is (x + x(n-48))/2: notches at 500, 1500 Hz;
                      # invert=1 is (x - x(n-48))/2: notches at 0, 1, 2 kHz.
                      checks=[(0, 500.0, -30.0, None),
                              (0, 1500.0, -30.0, None),
                              (0, 1000.0, 0.0, 1.5),
                              (1, 1000.0, -30.0, None),
                              (1, 2000.0, -30.0, None),
                              (1, 500.0, 0.0, 1.5)],
                      ylim=(-60, 12))
    if go("pf_phaser2_mono"):
        def has_notches(stem, freq, curves):
            sel = (freq >= 100) & (freq <= 5000)
            check(curves[0][sel].min() <= -10.0,
                  f"{stem}: no notch deeper than -10 dB in 100 Hz..5 kHz")
        freq_response(out_dir / "pf_phaser2_mono.svg", "pf_phaser2_mono",
                      "pf.phaser2_mono, 4 notches, LFO frozen (speed 0)",
                      [("speed=0",
                        "pf.phaser2_mono(4, 0.0, 1000.0, 100.0, 1.5,"
                        " 800.0, 0.0, 1.0, 0.0, 0.0)")],
                      custom=has_notches, ylim=(-40, 12))

    # ---- delays.lib: fractional-delay interpolation error ---------------
    if go("de_fdelay"):
        freq_response(out_dir / "de_fdelay.svg", "de_fdelay",
                      "de.fdelay(128, 64+frac) — linear interpolation loss",
                      [("frac=0", "de.fdelay(128, 64.0)"),
                       ("frac=0.3", "de.fdelay(128, 64.3)"),
                       ("frac=0.5", "de.fdelay(128, 64.5)")],
                      checks=[(0, 10000.0, 0.0, 0.2),
                              (2, 10000.0, -2.0, 0.7)],
                      ylim=(-24, 6))
    if go("de_fdelaylti"):
        freq_response(out_dir / "de_fdelaylti.svg", "de_fdelaylti",
                      "de.fdelaylti(N, 128, 64.5) vs linear interpolation",
                      [("linear", "de.fdelay(128, 64.5)"),
                       ("N=2", "de.fdelaylti(2, 128, 64.5)"),
                       ("N=4", "de.fdelaylti(4, 128, 64.5)")],
                      checks=[(2, 10000.0, 0.0, 1.0)],
                      ylim=(-24, 6))

    # ================= phase C =================

    # ---- reverbs.lib: energy decay curves -------------------------------
    if go("re_mono_freeverb"):
        edc_fig(out_dir / "re_mono_freeverb.svg", "re_mono_freeverb",
                "re.mono_freeverb(0.85, 0.5, 0.2, 23)",
                "re.mono_freeverb(0.85, 0.5, 0.2, 23)", 3.0, mono_in=True)
    if go("re_stereo_freeverb"):
        edc_fig(out_dir / "re_stereo_freeverb.svg", "re_stereo_freeverb",
                "re.stereo_freeverb(0.85, 0.5, 0.2, 23)",
                "re.stereo_freeverb(0.85, 0.5, 0.2, 23)", 3.0)
    if go("re_zita_rev1_stereo"):
        edc_fig(out_dir / "re_zita_rev1_stereo.svg", "re_zita_rev1_stereo",
                "re.zita_rev1_stereo, t60 = 2 s requested",
                "re.zita_rev1_stereo(60.0, 200.0, 6000.0, 2.0, 2.0, 48000.0)",
                4.0, rt_request=2.0)
    if go("re_dattorro_rev"):
        edc_fig(out_dir / "re_dattorro_rev.svg", "re_dattorro_rev",
                "re.dattorro_rev, decay 0.5",
                "re.dattorro_rev(0.0, 0.9995, 0.75, 0.625, 0.5,"
                " 0.7, 0.5, 0.0005)", 3.0)

    # ---- spats.lib: binaural model cues ---------------------------------
    if go("sp_binauralModel"):
        binaural_fig(out_dir / "sp_binauralModel.svg", "sp_binauralModel",
                     "sp.binauralModel(az)")

    # ---- quantizers.lib: mapping staircases -----------------------------
    if go("qu_quantize"):
        quantize_fig(out_dir / "qu_quantize.svg", "qu_quantize",
                     "qu.quantize(220, qu.ionian) — 2-octave sweep",
                     "qu.quantize(220.0, qu.ionian, x)", staircase=True)
    if go("qu_quantizeSmoothed"):
        quantize_fig(out_dir / "qu_quantizeSmoothed.svg",
                     "qu_quantizeSmoothed",
                     "qu.quantizeSmoothed(220, qu.ionian) — 2-octave sweep",
                     "qu.quantizeSmoothed(220.0, qu.ionian, x)",
                     staircase=False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "doc" / "docs" / "img"),
                    help="output directory for the SVG files (default: doc/docs/img)")
    ap.add_argument("--only", default="",
                    help="comma-separated figure stems to regenerate, e.g. fi_lowpass (default: all)")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    wanted = set(filter(None, args.only.split(",")))

    # the envelope probes share the gate definition through LIBS
    global LIBS
    LIBS = LIBS + "g = ba.time < 19200;\n"

    build_all(out_dir, wanted)

    if failures:
        print(f"\n{len(failures)} property assertion(s) FAILED")
        return 1
    print("\nall figures generated, all property assertions hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
