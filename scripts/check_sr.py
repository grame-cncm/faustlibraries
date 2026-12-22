#!/usr/bin/env python3
"""Check that every test sounds the same at 44.1, 96 and 192 kHz.

A parameter in Hz or in seconds must not move with the sample rate. Nothing
general checks it: `make check` runs at 48 kHz only, against references made
by the same code; `make check-precision` renders every rate but compares float
with double at each one; check_filter_claims.py and check_tuning.py measure
the rate independence of the filters and of the pitched instruments only, and
check_osc_claims.py that of the oscillators. In 2026, seven models of
physmodels.lib played up to 196 cents sharp at 192 kHz (issue #323), and
os.polyblep_triangle leaked through a pole fixed at 0.999: both were right at
48 kHz.

Digital white noise is another sequence at each rate: the spectrum of a
noise burst through a resonator, measured on two seconds, moves by 2 to 3 dB
from one rate to another by chance alone. So the tests are built against a
copy of the libraries (tests/build-sr/lib) where `no.noise`, `no.multinoise`
and `no.noises` (and their `r` variants) are sums of NOISE_TONES sines at fixed
frequencies, a semitone apart from 20 Hz to 19.3 kHz, under Nyquist at every
rate of the check, so that none folds at 44.1 kHz, with the amplitudes of a
white density and the RMS level of `no.noise`, each channel with its own
phases: the same signal at every rate. The other generators of noises.lib
are built on these.

For every test of `tests/*.dsp`, this script renders that build in double
precision (`arch/precision_arch.cpp`, inputs at zero, buttons pressed then
released at the middle), or with `--probe` the C++ port of faustprobe given
that copy as its last -I (faustcheck.suites.sr), SR_SECONDS seconds at each
rate of SR_RATES, and compares (faustcheck.suites.sr_compare, whose constants
are those below, prefixed SR_), for each output loud enough (within 40 dB of the loudest, its
bands within 20 dB of its power at every rate: `os.tosc(12000)` lies above
them), what does not depend on the rate in a correct program:

- `spectrum`: the shape of the spectrum, the power in the octave bands of
  BANDS (125 Hz to 4 kHz) against their sum, over the bands within
  SHAPE_FLOOR_DB of their sum: a band moves by more than SHAPE_DB;
- `level`: the power of those bands follows none of three laws within
  LEVEL_DB: unchanged (a signal defined in time), lower by
  10 log10(SR / 44100) (white noise of fixed variance per sample, whose power
  spreads over 0 to SR/2: `ba.sAndH` of a counter, a hash), or lower by
  20 log10(SR / 44100) (impulses of one sample, and what a filter makes of
  them: an impulse train, `1 - 1'` into a filter);
- `onset`, `decay`: the envelope (RMS in FRAME seconds) first reaches
  -20 dB of its maximum, or stays for good below -20 and -40 dB of it, at
  times that differ by more than max(2 FRAME, 10 %) (a stationary output
  never stays below: it is not judged).

A test whose output is silent, not finite or does not build at one rate is
skipped (check_precision.py and check_weak.py report those). A `_jump_test`
is measured but not judged: the transient a jump leaves in the state of a
recursive filter depends on the rate, in a TPT form too (fi.highpass(4) and
fi.SVFTPT at 20 Hz and at 5 kHz, and a switch between their two outputs,
do not move; a jump of their cutoff between the two does). A function whose
parameter is a number of samples or a coefficient depends on the rate by
definition (`ba.pulse(p)`, `ba.slidingSum(n)`, `fi.pole(p)`): such symbols
are listed in `tests/sr-baseline.json` (`symbols`), each with the parameter
that binds it, and their tests (the export's `testCode`) are measured but not
judged (--list-bound lists them). Any other test built to depend on the rate
(a reset every 32 samples, a ratio of the rate) is accepted there by test and
key (`accepted`), with the reason. An entry that no longer fails, or a symbol
none of whose tests moves, is reported, to be removed. --write-baseline
proposes, for a test that moves, the symbol whose Usage parameter matches
IN_SAMPLES: proposals to check against the doc, not reasons.

    scripts/check_sr.py [-k REGEX] [--seconds 2] [--export DIR] [--list-bound] [--probe] [FILE.dsp ...]
    make check-sr [SR_ARGS="tests/oscillators_tests.dsp"]

The export is the split export of the documentation (`make doc-index-split`,
which the make target runs first; default tests/faust-doc).

The builds (`-double`, against the copied libraries) are kept in
tests/build-sr and redone when a library or the test changes. `--probe`
compiles each test once per rate instead, with the copy of the libraries as
its last -I: the same verdicts (December 2026: 2661 tests, the same 3
failures, the same test skipped; the bands judged 0.03 dB apart at most;
BS_test, not judged, reads the block size), in 368 s, against 1125 s for the
builds made anew and 145 s once they are made. Exit status: 0, or 1 on a
failure.
"""

import argparse
import concurrent.futures as cf
import glob
import json
import os
import re
import sys
import time

from checkout import ROOT
from faustcheck import baseline, harness, specs, suites
from faustcheck import build as aot

BASELINE = os.path.join(ROOT, "tests", "sr-baseline.json")
BUILD_DIR = os.path.join(ROOT, "tests", "build-sr")
EXPORT = os.path.join(ROOT, "tests", "faust-doc")
# A parameter that ties a function to the rate: a number of samples or values, a coefficient,
# a location in the z-plane, an integer delay. A maximum size does not (MAXIMUM).
IN_SAMPLES = re.compile(r"\bin samples\b|\bnumber of (samples|values)\b|\bper sample\b|comb-filter delay|"
                        r"\b(feedback|feedforward|allpass|reflection|numerator|denominator)\s+coefficients?\b|"
                        r"\bcoefficients? of (the |`?z)|\bpole location|location of zero|z-plane", re.I)
MAXIMUM = re.compile(r"^\s*(the\s+)?max(imum)?\b", re.I)


def noise_libs(lib_dir):
    """Copy the libraries into lib_dir, noises.lib's noise and multinoise replaced by the
    multisines of faustcheck.suites.noise_lib."""
    os.makedirs(lib_dir, exist_ok=True)
    for path in glob.glob(os.path.join(ROOT, "*.lib")):
        with open(path) as f:
            text = f.read()
        if os.path.basename(path) == "noises.lib":
            try:
                text = suites.noise_lib(text)
            except ValueError as e:
                sys.exit(f"check_sr: {e}")
        out = os.path.join(lib_dir, os.path.basename(path))
        if not os.path.exists(out) or open(out).read() != text:
            with open(out, "w") as f:
                f.write(text)


def build(dsp, name, args):
    """The -double build of a test against the libraries of args.lib_dir (faustcheck's build,
    compiled from that directory: faust looks there before the -I ones)."""
    # noise_libs rewrites the copy of noises.lib only when the multisine changes
    newest = max(aot.newest_source(dsp), os.path.getmtime(os.path.join(args.lib_dir, "noises.lib")))
    return aot.build(dsp, name, "double", args.cfg, args, newest)


def symbols_of(export):
    """{test name: [qualified names of the symbols whose Test section defines it]}."""
    out = {}
    for path in sorted(glob.glob(os.path.join(export, "modules", "*.json"))):
        with open(path) as f:
            for sym in json.load(f)["symbols"]:
                for t in re.findall(r"^\s*([A-Za-z0-9_]+_test)\s*=", sym.get("testCode") or "", re.M):
                    out.setdefault(t, []).append(sym["qualifiedName"])
    return out


def rate_bound(export):
    """{qualified name: the Usage parameter that seems to tie it to the rate}: proposals."""
    out = {}
    for path in sorted(glob.glob(os.path.join(export, "modules", "*.json"))):
        with open(path) as f:
            symbols = json.load(f)["symbols"]
        for sym in symbols:
            m = re.search(r"(?<![.\w])" + re.escape(sym["name"]) + r"\(([^()]*)\)", sym.get("usage") or "")
            args = {a.strip() for a in m.group(1).split(",")} if m else set()
            why = [f"{sym['qualifiedName']} `{p['name']}`: {p.get('description', '')}"
                   for p in sym.get("params", [])
                   if p["name"] in args and IN_SAMPLES.search(p.get("description", ""))
                   and not MAXIMUM.search(p.get("description", "")) and not p["name"].lower().startswith("max")]
            if why:
                out[sym["qualifiedName"]] = why[0]
    return out


def check_test(spec, args):
    if not args.aot:
        res = suites.sr(spec, args)
        if "error" in res:  # not listed or not rendered: skipped, as a build that fails
            res["skip"] = res.pop("error")
        return res
    dsp, name = spec
    res = {"test": name, "file": os.path.relpath(dsp, ROOT)}
    exe, err = build(dsp, name, args)
    if err:
        res["skip"] = err
        return res
    return suites.sr_judge(
        res, lambda sr: aot.render(exe, sr, int(round(sr * args.seconds)), exe + f".{sr}.sr.raw"), args.rates)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("dsp", nargs="*", help="test files (default: the tracked tests/*.dsp)")
    p.add_argument("-k", "--filter", help="regex on test names")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count())
    p.add_argument("--rates", default=",".join(map(str, suites.SR_RATES)),
                   help="comma-separated sample rates, the first one the reference (default: %(default)s)")
    p.add_argument("--seconds", type=float, default=suites.SR_SECONDS,
                   help="duration rendered at each rate (default: %(default)s)")
    p.add_argument("--baseline", default=BASELINE)
    p.add_argument("--export", default=EXPORT, help="split export of the documentation (make doc-index-split)")
    p.add_argument("--list-bound", action="store_true",
                   help="list the tests not judged, tied to the rate by a parameter in samples")
    p.add_argument("--write-baseline", action="store_true",
                   help="record the current failures as accepted (all tests, maintainers only)")
    p.add_argument("--build-dir", default=BUILD_DIR)
    p.add_argument("--json", help="write every measurement to this file")
    p.add_argument("--faust", default=os.environ.get("FAUST", "faust"))
    p.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    harness.add_options(p, probe_default=False)
    args = p.parse_args()
    if not harness.require(args, "check_sr.py"):
        return 2
    args.rates = [int(r) for r in args.rates.split(",")]
    if args.write_baseline and (args.dsp or args.filter):
        p.error("--write-baseline needs a run over all tests")
    base = baseline.load(args.baseline)
    accepted = base.get("accepted", {})
    if not os.path.isdir(os.path.join(args.export, "modules")):
        print(f"check_sr: no export in {args.export} (make doc-index-split)", file=sys.stderr)
        return 2
    owners = symbols_of(args.export)
    bound_symbols = base.get("symbols", {})
    args.lib_dir = os.path.join(args.build_dir, "lib")
    noise_libs(args.lib_dir)
    if not args.aot:
        # every library of the copy, given as the last -I: the probe reads it before ROOT
        args.noise_dir = args.lib_dir
        why = suites.noise_check(args.probe, args.noise_dir)
        if why:
            print(f"check_sr: {why}", file=sys.stderr)
            return 2
    args.cfg = aot.Config("sr", "", aot.DEFAULT_CXX_OPTIONS, args.build_dir, lib_dir=args.lib_dir)

    tests = specs.select(args.dsp, args.filter)
    t0 = time.time()
    results, failures, stale = [], [], []
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for res in pool.map(lambda s: check_test(s, args), tests):
            results.append(res)
            name = res["test"]
            ok_here = accepted.get(name, {})
            found = res.get("found", {})
            res["symbols"] = owners.get(name, [])
            if name.endswith("_jump_test"):
                res["jump"] = True
                continue
            mine = [q for q in res["symbols"] if q in bound_symbols]
            if mine:
                res["bound"] = mine[0]
                if args.list_bound:
                    print(f"[bound] {name}: {mine[0]}, {bound_symbols[mine[0]]}"
                          + (f" ({', '.join(sorted(found))} moves)" if found else ""))
                continue
            for key, why in sorted(found.items()):
                if key not in ok_here:
                    failures.append(name)
                    print(f"[fail] {name} ({res['file']}) {key}: {why}", flush=True)
            if "skip" not in res:
                stale += [f"{name}: {k}" for k in ok_here if k not in found]

    if args.json:
        with open(args.json, "w") as f:
            json.dump({"rates": args.rates, "seconds": args.seconds, "renderer": harness.describe(args),
                       "results": results}, f, indent=1)
    moving_symbols = {res["bound"] for res in results if res.get("bound") and res.get("found")}
    if args.write_baseline:
        proposals = rate_bound(args.export)
        new, syms = {}, {q: bound_symbols[q] for q in moving_symbols}
        for res in results:
            if "bound" in res or "jump" in res or not res.get("found"):
                continue
            proposed = [q for q in res.get("symbols", []) if q in proposals]
            if proposed:
                syms.setdefault(proposed[0], f"TODO: check against the doc ({proposals[proposed[0]]})")
                continue
            for key, why in res["found"].items():
                old = accepted.get(res["test"], {}).get(key)
                new.setdefault(res["test"], {})[key] = old or f"TODO: why is this accepted? ({why})"
        baseline.dump(args.baseline,
                      {"comment": "Rate dependence of the tests at 44.1, 96 and 192 kHz, see "
                                  "scripts/check_sr.py. `symbols`: functions tied to the rate by a parameter "
                                  "in samples or a coefficient, their tests not judged; `accepted`: other "
                                  "tests, by key. Each entry gives the reason.",
                       "symbols": dict(sorted(syms.items())),
                       "accepted": dict(sorted(new.items()))})
    else:
        # a partial run cannot tell that a symbol has no test that moves
        stale += [f"{q}: none of its tests moves" for q in bound_symbols
                  if q not in moving_symbols and not (args.dsp or args.filter)]
    if stale and not args.write_baseline:
        print(f"\nBaseline entries no longer needed (remove them from "
              f"{os.path.relpath(args.baseline, ROOT)}):")
        for line in sorted(stale):
            print("  " + line)
    skipped = sum(1 for r in results if "skip" in r)
    nbound = sum(1 for r in results if "bound" in r)
    njump = sum(1 for r in results if "jump" in r)
    print(f"\n[sr] {len(tests)} tests at {', '.join(map(str, args.rates))} Hz ({skipped} skipped: no build, "
          f"silent or not finite; not judged: {nbound} with a parameter in samples, --list-bound, "
          f"{njump} _jump tests) by {harness.describe(args)} in "
          f"{time.time() - t0:.0f} s: {len(set(failures))} failed")
    return 1 if failures and not args.write_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
