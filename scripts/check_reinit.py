#!/usr/bin/env python3
"""Check that every test renders the same after a second init() as when fresh.

Every other check renders an instance initialized once. A host initializes
it again when the sample rate changes, or to reset it (init() calls
classInit(), instanceConstants(), instanceResetUserInterface() and
instanceClear()). A state that instanceClear() does not reset, a table filled
at the first rate and not at the second, a constant computed from the first
rate, gives another output after the second init() than in a fresh instance,
and nothing else sees it.

For every test of `tests/*.dsp`, this script renders, in blocks of 512
frames, one second at each rate R of the pairs below:

- a fresh instance, initialized at R;
- an instance initialized at R0, run one second with the same schedule, then
  initialized again at R.

The C++ port of faustprobe renders both and compares them (`--check
reinit=R0`, faustcheck/harness.py); with `--aot`, the test is built with
`arch/precision_arch.cpp` (`block=512` and `block=512,reinit=R0`), as
before December 2026, and the script compares the renders.

The pairs are 48000 after 48000 (a reset at the same rate), 192000 after
44100 and 44100 after 192000 (a rate change, both ways). The two renders
come from the same binary and compute the same operations: they must be
identical, sample for sample (non-finite samples included, at the same
places). A test fails on the first difference, reported with its frame and
size. `tests/reinit-baseline.json` lists the accepted cases, per test and
pair, with the reason; an entry that no longer fails is reported, to be
removed.

    scripts/check_reinit.py [-k REGEX] [--aot] [FILE.dsp ...]
    make check-reinit [REINIT_ARGS="tests/delays_tests.dsp"]

The faustprobe port does not compare a render that is not finite: a test
whose fresh render is not finite at a rate is not judged there, and is
counted (check_precision.py judges it). The builds of --aot are those of
check_precision.py (`-single` by default, in tests/build-precision).
Exit status: 0, or 1 on a failure.
"""

import argparse
import os
import subprocess
import sys
import time

import numpy as np

from faustcheck import ROOT, build, harness, runner

BASELINE = os.path.join(ROOT, "tests", "reinit-baseline.json")
PAIRS = [(48000, 48000), (44100, 192000), (192000, 44100)]


def pair_key(first, then):
    return f"{then}after{first}"


def difference(fresh, again):
    """None when the renders are identical, else a description of the first difference."""
    if fresh.shape != again.shape:
        return f"shape {again.shape} instead of {fresh.shape}"
    if np.array_equal(fresh, again, equal_nan=True):
        return None
    diff = ~((fresh == again) | (np.isnan(fresh) & np.isnan(again)))
    frame, channel = (int(v) for v in np.argwhere(diff)[0])
    with np.errstate(invalid="ignore"):
        gap = np.abs(np.where(diff, fresh - again, 0.0))
    peak = float(np.nanmax(np.abs(np.where(np.isfinite(fresh), fresh, 0.0)))) if fresh.size else 0.0
    size = float(np.nanmax(gap)) if np.isfinite(gap).any() else float("nan")
    rel = f", {size / peak:.1e} of the fresh peak" if peak > 0 and np.isfinite(size) else ""
    return (f"differs from frame {frame} (channel {channel}): {fresh[frame, channel]:.9g} fresh, "
            f"{again[frame, channel]:.9g} after init again; largest difference {size:.3g}{rel}, "
            f"{int(diff.any(axis=1).sum())} frames differ")


def check_test_probe(spec, args):
    """The pairs of SPEC rendered by the faustprobe port, which compares them."""
    dsp, name = spec
    res = {"test": name, "file": os.path.relpath(dsp, ROOT), "runs": {}}
    try:
        ctrls = harness.controls(spec, args)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        res["error"] = str(e)
        return res
    for first, then in PAIRS:
        key = pair_key(first, then)
        frames = int(round(then * args.seconds))
        try:
            doc, r = harness.run_json(args.probe, spec, [
                "--in", "zero", "--block", str(args.block), "-n", str(frames), "--sr", str(then),
                "--check", f"reinit={first}", *harness.switches(ctrls, frames)], args.precision)
        except subprocess.TimeoutExpired as e:
            res["runs"][key] = {"error": str(e)}
            continue
        if doc is None:
            why = harness.error_of(r)
            if "non-finite" in why:
                # a render that is not finite is not compared: check_precision.py judges it
                res["runs"][key] = {"skip": why}
            else:
                res["runs"][key] = {"error": why}
            continue
        check = doc["runs"][0]["checks"][0]
        if check["agrees"]:
            res["runs"][key] = {}
            continue
        d = next(c for c in check["channels"] if c["first_beyond"])
        fb = d["first_beyond"]
        num = lambda v, f: "nan" if v is None else format(v, f)  # JSON null: not finite
        res["runs"][key] = {"fail": (
            f"differs from frame {fb['frame']} (channel {d['output']}): {num(fb['value'], '.9g')} fresh, "
            f"{num(fb['reference'], '.9g')} after init again; largest difference "
            f"{num(d['max_abs'], '.3g')}, {num(d['max_rel'], '.1e')} of the peak after init again")}
    return res


def check_test(spec, args):
    if not args.aot:
        return check_test_probe(spec, args)
    dsp, name = spec
    res = {"test": name, "file": os.path.relpath(dsp, ROOT), "runs": {}}
    exe, err = build.build(dsp, name, args.precision, args.cfg, args)
    if err:
        res["error"] = err
        return res
    fresh = {}
    for first, then in PAIRS:
        key = pair_key(first, then)
        frames = int(round(then * args.seconds))
        path = exe + f".{key}.reinit.raw"
        try:
            if then not in fresh:
                fresh[then] = build.render(exe, then, frames, path, f"block={args.block}")
            again = build.render(exe, then, frames, path, f"block={args.block},reinit={first}")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            res["runs"][key] = {"error": str(e)}
            continue
        why = difference(fresh[then], again)
        res["runs"][key] = {"fail": why} if why else {}
    return res


def where(key, run):
    first, then = key.split("after")[1], key.split("after")[0]
    return f"at {then} Hz after {first} Hz"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    runner.add_selection(p)
    p.add_argument("--seconds", type=float, default=1.0,
                   help="duration of each run (default: %(default)s)")
    p.add_argument("--block", type=int, default=512,
                   help="frames per compute() (default: %(default)s)")
    p.add_argument("--precision", choices=("single", "double"), default="single",
                   help="the build rendered (default: %(default)s)")
    runner.add_output(p, BASELINE)
    harness.add_options(p)
    args = p.parse_args()
    if not harness.require(args, "check_reinit.py"):
        return 2
    tests, accepted = runner.prepare(p, args)
    t0 = time.time()
    results, failures, stale = runner.run(tests, check_test, args, accepted, where=where)
    runner.finish(args, results, failures, stale, accepted,
                  {"pairs": PAIRS, "seconds": args.seconds, "block": args.block,
                   "precision": args.precision, "renderer": harness.describe(args)},
                  "Accepted differences between a fresh instance and one "
                  "initialized again (KEY: rate after first rate), see "
                  "scripts/check_reinit.py; each entry gives the reason.")
    runs = sum(len(r.get("runs", {})) for r in results)
    skipped = sum(1 for r in results for run in r.get("runs", {}).values() if "skip" in run)
    print(f"\n[reinit] {len(tests)} tests, {runs} runs ("
          f"{', '.join(f'{b} Hz after {a} Hz' for a, b in PAIRS)}) by {harness.describe(args)} "
          f"in {time.time() - t0:.0f} s: {len(set(failures))} failed"
          + (f", {skipped} not judged (a render not finite)" if skipped else ""))
    return runner.exit_status(failures, args)


if __name__ == "__main__":
    sys.exit(main())
