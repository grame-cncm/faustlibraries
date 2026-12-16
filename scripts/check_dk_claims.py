#!/usr/bin/env python3
"""Measure the circuits of dkmodels.lib against independent references.

The doc blocks of dkmodels.lib state how accurate its circuits are, from 44.1
to 192 kHz: in double precision, below 1e-12 V for the diode clippers and at
the tolerance of the reference for the others; in single precision, at the
level of the rounding of the voltages of the circuit, amplified by its gain;
and the diode clippers built with wdmodels.lib give the same output.
`make check` cannot see it: its references are made by the code they test.
Here the references are computed in double precision by programs that share
nothing with the library's solver:

- the RC clippers (`dk.diodeClipper`, `dk.diodeClipperSingle`, and the RC
  clipper with `dk.diodeAntiparallel(Is, Vt, 2, 1)` through `dk.modelv`, and
  through `dk.model` with a diode pair): a bisection of the nodal equation
  `g v + f(v) = gr u + h` at each sample, the history current of the
  capacitor `h` updated by the trapezoidal rule, `h' = 2 gc v - h`;
- `dk.diodeClipper2`: the voltage of the first node eliminated, Brent's
  method on the scalar equation of the second one (scipy.optimize.brentq);
- `dk.tubeScreamerClip`, `dk.triodeStage`, `dk.fuzzFace` and `dk.wahPedal`,
  with the parameters of their `_ui` variants: ACME.jl, which builds the same schematic
  from its components and discretizes it by the same method
  (scripts/dk_acme_reference.jl), its solver's residual below 1e-16 A (1e-14 A
  for the Fuzz Face: ACME warns that it does not reach 1e-16 on the
  transistors). Skipped, and said so, when julia or its ACME package is
  missing.

Each circuit is rendered by faustprobe in double and in single precision at
the six rates of `make check-precision`, with six inputs of 0.1 s: sines of
0.2, 2, 10 and 50 V at 1 kHz, a square of 10 V at 1 kHz and a uniform noise of
10 V, times 0.1 for the Tube Screamer and the triode, 0.01 for the Fuzz
Face (it saturates from 0.01 V, and a noise of 1 V at 192 kHz drives about an
ampere through its input capacitor, where ACME's absolute tolerance is out of
reach) and 0.02 for the wah pedal (up to 1 V, the levels of a guitar, where
its count of iterations was measured). The inputs are rounded to single precision first, so that both builds
and the reference see the same input. The error of a render is the largest
difference with the reference. Keys:

- `double`: an error above DOUBLE_TOL (1e-12 V) in double precision, or
  above the tolerance of the case in TOLS for the circuits measured against
  ACME, whose own error is of the order of 1e-11 V (1e-9 V for the Fuzz Face,
  at 1e-14 A);
- `single`: an error above SINGLE_TOL (4e-6) in single precision, divided by
  the larger of 1 V and the peak of the reference: in volts for an output
  below 1 V, relative above (the output of the single diode reaches 43 V,
  where floats are 3.8e-6 V apart). The largest errors measured in December
  2026 are 2.7e-6 V for `dk.diodeClipper2` at 176.4 kHz, whose first node
  reaches 31 V under the 50 V sine (floats 1.9e-6 V apart), and 2.0e-6 of
  the peak for `dk.diodeClipperSingle`; the other circuits stay below 9e-7.
  Not checked for `dk.model`, whose form of the state equation loses digits
  in single precision: the doc of `dk.modelv` gives the ratio, printed here.
  The circuits measured against ACME have their own tolerance (TOLS): 2e-5
  for the Tube Screamer, whose gain of 118 amplifies the rounding of its
  input (8.7e-6 measured); 1e-4 for the triode stage, whose plate sits near
  150 V, where floats are 1.5e-5 V apart (5.8e-5 V measured on its smallest
  output, 2.5e-6 of the peak at 135 V); 5e-4 for the Fuzz Face, whose gain
  makes it sensitive to the rounding of its states (2.5e-4 V measured on an
  output of 0.4 V; in double precision, a perturbation of the states of the
  size of a float rounding moves its output by as much); 2e-5 for the wah
  pedal, whose resonance has a gain of 21 dB (9.3e-6 V measured on an output of
  1.25 V);
- `wdf`: the same circuit built with wdmodels.lib, rendered in double
  precision, differs from the DK output by more than WDF_TOL (1e-7, relative
  above 1 V, as above), sample for sample: since wdmodels.lib 2.0.4, a
  source in a leaf acts on the current sample. `wd.series` gives its
  parent the opposite of the sum of its children's voltages (Port
  Orientation, in wdmodels.lib), so the tree of `dk.diodeClipper2` negates
  its source;
- `nonfinite`: a render is not finite.

tests/dk-claims-baseline.json accepts deviations by case and key, each with
its reason. Exit status: 0, 1 on a deviation the baseline does not accept,
2 when faustprobe is missing. Entries the run no longer needs are listed for
removal.

Usage:
  scripts/check_dk_claims.py [--faustprobe PATH] [--jobs N] [--only dk.diodeClipper ...]
                             [--json OUT] [--write-baseline]
  make check-dk-claims [DK_CLAIMS_ARGS="--only dk.diodeClipper2"]

It needs numpy, scipy and faustprobe, the offline probe of faust-rs
(crates/cranelift-ffi): --faustprobe, $FAUSTPROBE, or `faustprobe` in PATH.
About 25 s on ten cores, mostly the Python references and ACME. The script
only measures: it never edits a library.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
BASELINE = REPO / "tests" / "dk-claims-baseline.json"
SRS = (44100, 48000, 88200, 96000, 176400, 192000)
SECONDS = 0.1
DOUBLE_TOL = 1e-12
SINGLE_TOL = 4e-6
WDF_TOL = 1e-7
IS, VT = 1e-12, 0.026
SIGNALS = (("sine 0.2V", "sine", 0.2), ("sine 2V", "sine", 2.0), ("sine 10V", "sine", 10.0),
           ("sine 50V", "sine", 50.0), ("square 10V", "square", 10.0), ("noise 10V", "noise", 10.0))

IMPORTS = 'dk = library("dkmodels.lib");\nwd = library("wdmodels.lib");\nma = library("maths.lib");\n'
CLIPPER_WD = """circuit(u) = wd.buildtree(d : p : (cap, vs))
with {{
    d(i) = {law};
    p(i) = wd.parallel(i);
    cap(i) = wd.capacitor_Vout(i, 10e-9);
    vs(i) = wd.resVoltage(i, 10000, u);
}};
"""
CLIPPER2_WD = """circuit(u) = wd.buildtree(d : p2 : (cap2, (s : (res2, (p1 : (cap1, vs))))))
with {
    d(i) = wd.u_diodePair(i, 1e-12, 0.026);
    p2(i) = wd.parallel(i);
    cap2(i) = wd.capacitor_Vout(i, 10e-9);
    s(i) = wd.series(i);
    res2(i) = wd.resistor(i, 10000);
    p1(i) = wd.parallel(i);
    cap1(i) = wd.capacitor(i, 22e-9);
    // wd.series inverts the polarity seen from its parent: the source is negated
    vs(i) = wd.resVoltage(i, 4700, 0 - u);
};
"""
# The RC clipper through dk.modelv or dk.model: u -R- v, C and the law from v to the ground.
CLIPPER_V = ("dk.modelv(1, 1, 1, 1, -1, 0, 2*gc, 0, 0, 1, 1/g, gr/g, 0 - 1/g, {law}, 6)"
             " with {{ gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; }}")
CLIPPER_I = ("dk.model(1, 1, 1, 1, 2*gc/g - 1, 2*gc*gr/g, 0 - 2*gc/g, 1/g, gr/g, 0 - 1/g, 1/g, gr/g, 0 - 1/g, {law}, 6)"
             " with {{ gr = 1/10000; gc = 2*10e-9*ma.SR; g = gr + gc; }}")

# The circuits with an amplifier, transistors or a triode: ACME.jl simulates the same schematic
# (scripts/dk_acme_reference.jl). circuit, its parameters, the tolerance of ACME's solver.
PNP = "dk.pnp({}, 0.026, {}, 2)"
NPN = "dk.npn(20.3e-15, 0.026, 1430, 4)"
ACME = {
    "dk.tubeScreamerClip": ("ts", (551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453), 1e-16),
    "dk.triodeStage": ("triode", (250, 100e3, 1.5e3, 22e-6), 1e-16),
    # 1e-16 A is below what ACME reaches on the transistors' currents: it warns that it does
    # not converge
    "dk.fuzzFace": ("fuzz", (1.0, 2e-7, 0.026, 70, 2, 2e-7, 0.026, 120, 2), 1e-14),
    "dk.wahPedal": ("wah", (0.5, 20.3e-15, 0.026, 1430, 4), 1e-14),
}
# case -> the DK expression, the WDF program (None: no WDF counterpart), the reference
CASES = {
    "dk.diodeClipper": ("dk.diodeClipper(10000, 10e-9, 1e-12, 0.026)",
                        CLIPPER_WD.format(law="wd.u_diodePair(i, 1e-12, 0.026)"), ("clipper", "pair")),
    "dk.diodeClipperSingle": ("dk.diodeClipperSingle(10000, 10e-9, 1e-12, 0.026)",
                              CLIPPER_WD.format(law="wd.u_diodeSingle(i, 1e-12, 0.026)"), ("clipper", "single")),
    "dk.diodeClipper2": ("dk.diodeClipper2(4700, 10000, 22e-9, 10e-9, 1e-12, 0.026)", CLIPPER2_WD, ("clipper2", "pair")),
    "dk.diodeAntiparallel": (CLIPPER_V.format(law="dk.diodeAntiparallel(1e-12, 0.026, 2, 1)"),
                             CLIPPER_WD.format(law="wd.u_diodeAntiparallel(i, 1e-12, 0.026, 2, 1)"),
                             ("clipper", "anti21")),
    "dk.model": (CLIPPER_I.format(law="dk.diodePair(1e-12, 0.026)"), None, ("clipper", "pair")),
    "dk.tubeScreamerClip": ("dk.tubeScreamerClip(551e3, 51e-12, 4.7e3, 47e-9, 2.52e-9, 0.0453)", None, ("acme", None)),
    "dk.triodeStage": ("dk.triodeStage(dk.triode12AX7, 250, 100e3, 1.5e3, 22e-6)", None, ("acme", None)),
    "dk.fuzzFace": (f"dk.fuzzFace({PNP.format('2e-7', 70)}, {PNP.format('2e-7', 120)}, 1)", None, ("acme", None)),
    "dk.wahPedal": (f"dk.wahPedal({NPN}, {NPN}, 0.5)", None, ("acme", None)),
}
NO_SINGLE = {"dk.model"}
# The amplitude of the signals for a case (the diode clippers take SIGNALS as they are).
SCALE = {c: 0.1 for c in ACME}
# The Fuzz Face saturates from 0.01 V; a noise of 1 V at 192 kHz drives about an ampere through
# its input capacitor, where ACME's absolute tolerance is out of reach
SCALE["dk.fuzzFace"] = 0.01
# The wah: sines of 4 mV to 1 V, a guitar's levels, within the 5 V where its iterations were measured
SCALE["dk.wahPedal"] = 0.02
# Tolerances other than DOUBLE_TOL and SINGLE_TOL, with their reason in the docstring.
TOLS = {
    "dk.tubeScreamerClip": {"double": 5e-11, "single": 2e-5},
    "dk.triodeStage": {"double": 2e-10, "single": 1e-4},
    "dk.fuzzFace": {"double": 2e-9, "single": 5e-4},
    "dk.wahPedal": {"double": 1e-10, "single": 2e-5},
}


def law(name: str):
    def ex(x):
        return math.exp(max(-700.0, min(700.0, x)))
    if name == "pair":
        return lambda v: IS * (ex(v / VT) - ex(-v / VT))
    if name == "single":
        return lambda v: IS * (ex(v / VT) - 1.0)
    if name == "anti21":
        return lambda v: IS * (ex(v / (2 * VT)) - ex(-v / VT))
    raise ValueError(name)


def signals(sr: int, scale: float = 1.0) -> np.ndarray:
    """The inputs, frames x signals, times scale, rounded to single precision."""
    n = int(round(SECONDS * sr))
    t = np.arange(n) / sr
    rng = np.random.default_rng(1)
    cols = []
    for _, kind, amp in SIGNALS:
        if kind == "sine":
            cols.append(scale * amp * np.sin(2 * np.pi * 1000 * t))
        elif kind == "square":
            cols.append(scale * amp * np.sign(np.sin(2 * np.pi * 1000 * t + 1e-9)))
        else:
            cols.append(scale * amp * rng.uniform(-1, 1, n))
    return np.stack(cols, axis=1).astype(np.float32).astype(np.float64)


def ref_clipper(u: np.ndarray, sr: int, lawname: str, r=1e4, c=10e-9) -> np.ndarray:
    """u -R- v, C and the law from v to the ground: bisection at each sample."""
    f = law(lawname)
    gr, gc = 1 / r, 2 * c * sr
    g = gr + gc
    h, y = 0.0, np.zeros(len(u))
    for k, un in enumerate(u.tolist()):
        p = gr * un + h
        lo, hi = -60.0, 60.0
        for _ in range(200):
            m = 0.5 * (lo + hi)
            if m == lo or m == hi:
                break
            if g * m + f(m) - p > 0:
                hi = m
            else:
                lo = m
        v = 0.5 * (lo + hi)
        y[k] = v
        h = 2 * gc * v - h
    return y


def ref_clipper2(u: np.ndarray, sr: int, lawname: str, r1=4700.0, r2=1e4, c1=22e-9, c2=10e-9) -> np.ndarray:
    """u -R1- v1 -R2- v2, C1 at v1, C2 and the law at v2: v1 eliminated, Brent on v2."""
    from scipy.optimize import brentq
    f = law(lawname)
    g1, g2, gc1, gc2 = 1 / r1, 1 / r2, 2 * c1 * sr, 2 * c2 * sr
    y00 = g1 + g2 + gc1
    a = g2 + gc2 - g2 * g2 / y00
    h1 = h2 = 0.0
    y = np.zeros(len(u))
    for k, un in enumerate(u.tolist()):
        b = g1 * un + h1
        rhs = g2 * b / y00 + h2
        v2 = brentq(lambda v: a * v + f(v) - rhs, -60, 60, xtol=1e-16, rtol=1e-15, maxiter=500)
        v1 = (b + g2 * v2) / y00
        y[k] = v2
        h1, h2 = 2 * gc1 * v1 - h1, 2 * gc2 * v2 - h2
    return y


def reference(job):
    case, sr, col = job
    kind, lawname = CASES[case][2]
    u = signals(sr)[:, col]
    return job, (ref_clipper if kind == "clipper" else ref_clipper2)(u, sr, lawname)


def acme_available() -> str | None:
    """Why ACME.jl cannot run, or None."""
    if not shutil.which("julia"):
        return "julia not found"
    r = subprocess.run(["julia", "--startup-file=no", "-e", "using ACME"], capture_output=True, text=True)
    return None if r.returncode == 0 else "the Julia package ACME is not installed (julia -e 'using Pkg; Pkg.add(\"ACME\")')"


def ref_acme(case: str, sr: int, tmp: Path) -> dict:
    """All the signals of a case at a rate, simulated by ACME.jl."""
    circuit, params, tol = ACME[case]
    u = signals(sr, SCALE[case])
    tag = f"{case.replace('.', '_')}-{sr}"
    inp, out = tmp / f"{tag}-acme-in.f64", tmp / f"{tag}-acme-out.f64"
    u.astype("<f8").tofile(inp)
    r = subprocess.run(["julia", "--startup-file=no", str(REPO / "scripts" / "dk_acme_reference.jl"), circuit, str(sr),
                        str(u.shape[1]), repr(tol), str(inp), str(out)] + [repr(float(x)) for x in params],
                       capture_output=True, text=True, timeout=1800)
    if r.returncode or "Failed to converge" in r.stderr:
        raise RuntimeError(f"ACME failed on {tag}:\n{r.stderr[-2000:]}")
    y = np.fromfile(out).reshape(-1, u.shape[1])
    return {(case, sr, k): y[:, k] for k in range(u.shape[1])}


def write_wav(path: Path, data: np.ndarray, sr: int) -> None:
    """A WAV file of 64-bit floats, one channel per signal (faustprobe's `--in file:`)."""
    data = np.ascontiguousarray(data, dtype="<f8")
    n, ch = data.shape
    size = n * ch * 8
    path.write_bytes(b"RIFF" + struct.pack("<I", 36 + size) + b"WAVE"
                     + b"fmt " + struct.pack("<IHHIIHH", 16, 3, ch, sr, sr * ch * 8, ch * 8, 64)
                     + b"data" + struct.pack("<I", size) + data.tobytes())


def wav_name(sr: int, scale: float = 1.0) -> str:
    return f"in-{sr}.wav" if scale == 1.0 else f"in-{sr}-{scale:g}.wav"


def render(faustprobe: str, program: str, sr: int, precision: str, tmp: Path, tag: str, scale: float = 1.0) -> np.ndarray:
    dsp, out, wav = tmp / f"{tag}.dsp", tmp / f"{tag}.npy", tmp / wav_name(sr, scale)
    dsp.write_text(program)
    r = subprocess.run([faustprobe, f"--{precision}", "-I", str(REPO), "--sr", str(sr),
                        "-n", str(int(round(SECONDS * sr))), "--in", f"file:{wav}", "--quiet",
                        "--out", str(out), str(dsp)], capture_output=True, text=True, timeout=600, cwd=REPO)
    if r.returncode:
        raise RuntimeError(f"faustprobe failed on {tag}:\n{r.stderr}")
    return np.load(out)


def measure(case: str, sr: int, refs: dict, faustprobe: str, tmp: Path) -> dict:
    dk, wdf, _ = CASES[case]
    n = len(SIGNALS)
    tag = f"{case.replace('.', '_')}-{sr}"
    res = {"case": case, "sr": sr, "peak": [], "double": [], "single": [], "wdf": [], "nonfinite": []}
    prog = IMPORTS + f"process = par(k, {n}, {dk});\n"
    out = {p: render(faustprobe, prog, sr, p, tmp, f"{tag}-{p}", SCALE.get(case, 1.0)) for p in ("double", "single")}
    for k in range(n):
        yr = refs[(case, sr, k)]
        scale = max(1.0, float(np.abs(yr).max()))
        res["peak"].append(float(np.abs(yr).max()))
        for p in ("double", "single"):
            y = out[p][:, k]
            if not np.isfinite(y).all():
                res["nonfinite"].append(f"{p} {SIGNALS[k][0]}")
                res[p].append(math.inf)
            else:
                res[p].append(float(np.abs(y - yr).max()) / (scale if p == "single" else 1.0))
    if wdf:
        w = render(faustprobe, IMPORTS + wdf + f"process = par(k, {n}, circuit);\n", sr, "double", tmp, f"{tag}-wdf")
        for k in range(n):
            yd = out["double"][:, k]
            res["wdf"].append(float(np.abs(w[:, k] - yd).max()) / max(1.0, float(np.abs(yd).max())))
    return res


def deviations(r: dict) -> list[tuple[str, str]]:
    out = []
    worst = lambda key: max(range(len(SIGNALS)), key=lambda k: r[key][k])
    if r["nonfinite"]:
        out.append(("nonfinite", f"{r['sr']} Hz: " + ", ".join(r["nonfinite"])))
    tols = {"double": DOUBLE_TOL, "single": SINGLE_TOL, "wdf": WDF_TOL} | TOLS.get(r["case"], {})
    for key, tol in tols.items():
        if not r[key] or (key == "single" and r["case"] in NO_SINGLE):
            continue
        k = worst(key)
        if r[key][k] > tol:
            out.append((key, f"{r['sr']} Hz, {SIGNALS[k][0]}: error {r[key][k]:.2e} > {tol:g}"))
    return out


def find_faustprobe(given: str | None) -> str | None:
    for cand in (given, os.environ.get("FAUSTPROBE"), shutil.which("faustprobe")):
        if cand and Path(cand).expanduser().is_file():
            return str(Path(cand).expanduser())
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--faustprobe", help="faustprobe binary (default: $FAUSTPROBE, then PATH)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--json", type=Path, help="write every measurement to this file")
    ap.add_argument("--only", nargs="*", help="measure these cases only (dk.diodeClipper ...)")
    ap.add_argument("--baseline", type=Path, default=BASELINE)
    ap.add_argument("--write-baseline", action="store_true",
                    help="record the current deviations as accepted (all cases, maintainers only)")
    args = ap.parse_args()
    if args.write_baseline and args.only:
        ap.error("--write-baseline needs a run over all cases")
    args.faustprobe = find_faustprobe(args.faustprobe)
    if not args.faustprobe:
        print("check_dk_claims: faustprobe not found (--faustprobe, $FAUSTPROBE or PATH); "
              "build it in faust-rs: cargo build --release -p cranelift-ffi --bin faustprobe", file=sys.stderr)
        return 2
    accepted = json.loads(args.baseline.read_text()).get("accepted", {}) if args.baseline.is_file() else {}
    cases = list(CASES)
    if args.only:
        unknown = set(args.only) - set(cases)
        if unknown:
            ap.error(f"unknown case(s): {' '.join(sorted(unknown))}; known: {' '.join(cases)}")
        cases = [c for c in cases if c in args.only]

    skipped = []
    if any(c in ACME for c in cases):
        why = acme_available()
        if why:
            skipped = [c for c in cases if c in ACME]
            cases = [c for c in cases if c not in ACME]
            print(f"[skipped] {' '.join(skipped)}: {why}")
            if args.write_baseline:
                print("check_dk_claims: --write-baseline needs ACME.jl for every case", file=sys.stderr)
                return 2
    jobs = [(c, sr, k) for c in cases if c not in ACME for sr in SRS for k in range(len(SIGNALS))]
    with ProcessPoolExecutor(args.jobs) as pool:
        refs = dict(pool.map(reference, jobs, chunksize=1))
    with tempfile.TemporaryDirectory(prefix="dk-claims-") as tmpdir, ThreadPoolExecutor(args.jobs) as pool:
        tmp = Path(tmpdir)
        for sr in SRS:
            for scale in {1.0} | {SCALE[c] for c in cases if c in SCALE}:
                write_wav(tmp / wav_name(sr, scale), signals(sr, scale), sr)
        for part in pool.map(lambda cs: ref_acme(cs[0], cs[1], tmp), [(c, sr) for c in cases if c in ACME for sr in SRS]):
            refs.update(part)
        results = list(pool.map(lambda cs: measure(cs[0], cs[1], refs, args.faustprobe, tmp),
                                [(c, sr) for c in cases for sr in SRS]))

    print("largest error over the signals, in V (single, wdf: relative above 1 V)")
    print(f"{'case':<22} {'rate':>6} {'peak':>7} {'double':>9} {'single':>9} {'wdf':>9}")
    for r in results:
        wdf = f"{max(r['wdf']):9.1e}" if r["wdf"] else ""
        print(f"{r['case']:<22} {r['sr']:>6} {max(r['peak']):7.2f} {max(r['double']):9.1e} {max(r['single']):9.1e} {wdf}")
    byrate = {(r["case"], r["sr"]): max(r["single"]) for r in results}
    for r in results:
        if r["case"] == "dk.model" and ("dk.diodeClipper", r["sr"]) in byrate:
            print(f"dk.model / dk.diodeClipper in single precision at {r['sr']} Hz: "
                  f"{max(r['single']) / byrate[('dk.diodeClipper', r['sr'])]:.0f}x")

    failures, found = 0, {}
    for r in results:
        for key, msg in deviations(r):
            found.setdefault(r["case"], {}).setdefault(key, msg)
            reason = accepted.get(r["case"], {}).get(key)
            if reason:
                print(f"[accepted] {r['case']} {key}: {msg} -- {reason}")
            else:
                failures += 1
                print(f"[fail] {r['case']} {key}: {msg}")
    stale = [f"{c}: {k}" for c, keys in accepted.items() for k in keys if k not in found.get(c, {})]
    if args.only or skipped:  # a partial run cannot tell what is stale
        stale = [line for line in stale if line.split(":")[0] in cases]
    if args.json:
        args.json.write_text(json.dumps({"signals": [s[0] for s in SIGNALS], "results": results}, indent=1))
    if args.write_baseline:
        new = {c: {k: accepted.get(c, {}).get(k) or f"TODO: why is this accepted? ({msg})"
                   for k, msg in sorted(keys.items())} for c, keys in sorted(found.items())}
        args.baseline.write_text(json.dumps(
            {"comment": "Accepted deviations of the dkmodels.lib circuits from their documentation, see "
                        "scripts/check_dk_claims.py; each entry gives the reason.",
             "accepted": new}, indent=1) + "\n")
        print(f"[baseline] written to {os.path.relpath(args.baseline, REPO)}")
    elif stale:
        print(f"\nBaseline entries no longer needed (remove them from {os.path.relpath(args.baseline, REPO)}):")
        for line in sorted(stale):
            print("  " + line)
    print(f"\ncheck_dk_claims: {len(cases)} cases at {len(SRS)} rates, {len(SIGNALS)} signals each; "
          + ("OK." if not failures or args.write_baseline else f"FAILED ({failures} deviation(s) not in the baseline)."))
    return 1 if failures and not args.write_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
