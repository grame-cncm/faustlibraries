#!/usr/bin/env python3
"""Render every test with its sliders and number entries at their extremes.

Every other check renders the controls at their default value. Rule 9 of
AGENTS.md asks to "also try the controls at their extremes", by hand: a
division by zero, an instability at a bound of the documented range (Q = 0,
a cutoff at 0 Hz or at Nyquist, a feedback gain of 1, a zero-length delay)
passes the whole suite as long as the default value is inside the range.

For every test of `tests/*.dsp` that has sliders or number entries, this
script renders, with the C++ port of faustprobe (faustcheck.harness: one
`--points` run per rate, a row per setting), or with `--aot` with
`arch/precision_arch.cpp` as before December 2026:

- all of them at their minimum, then all at their maximum;
- each one alone at its minimum and at its maximum, the others at their
  default (skipped when the test has a single control: same as all);
- with `--random N`, N settings more where every control is at one of its
  bounds, drawn at random, the same ones at each run: what two or three
  controls do together, which neither all nor each alone show. A test with
  few controls has fewer: all the combinations, once each. By faustprobe
  only, with faustcheck 0.7 or later.

Buttons and checkboxes keep their schedule (pressed, then released). A run
fails when its output is not finite, or when its peak exceeds GROWTH times
the larger of 1 and the peak of the default render (a gain at its maximum
may raise the level; an instability raises it by orders of magnitude). No
reference is stored. `tests/extremes-baseline.json` lists the accepted
cases, per test and setting, with the reason; an entry that no longer fails
is reported, to be removed, unless it is a random setting that this run did
not render.

    scripts/check_extremes.py [-k REGEX] [--rates 44100,192000] [--random N] [--aot] [FILE.dsp ...]
    make check-extremes [EXTREMES_ARGS="tests/filters_resonator_tests.dsp"]

The I of `min:I` is the index of the control in the user interface, as
precision_arch.cpp lists them: with the port, the order comes from `faust
-json`. A random setting is `bounds:` and a sign per control in that order,
`+` its maximum and `-` its minimum. The port renders in blocks of 512
frames; the builds of --aot are those of check_precision.py (`-single` by default, in tests/build-precision).
Exit status: 0, or 1 on a failure.
"""

import argparse
import os
import subprocess
import sys
import time

import numpy as np

from checkout import ROOT
from faustcheck import baseline, build, harness, runner, suites

BASELINE = os.path.join(ROOT, "tests", "extremes-baseline.json")
COMMENT = ("Accepted results of controls at their extremes, see "
           "scripts/check_extremes.py; each entry gives the reason.")


def check_test(spec, args):
    if not args.aot:
        return suites.extremes(spec, args)
    dsp, name = spec
    res = {"test": name, "file": os.path.relpath(dsp, ROOT), "runs": {}}
    exe, err = build.build(dsp, name, args.precision, args.cfg, args)
    if err:
        res["error"] = err
        return res
    try:
        ctrls = build.controls(exe)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        res["error"] = str(e)
        return res
    res["controls"] = len(ctrls)
    if not ctrls:
        return res
    for sr in args.rates:
        frames = int(round(sr * args.seconds))
        path = exe + f".{sr}.ext.raw"
        try:
            ref = build.render(exe, sr, frames, path)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            res["error"] = str(e)
            return res
        if not np.isfinite(ref).all() or ref.shape[1] == 0:
            continue  # check_precision.py judges the default render
        limit = args.growth * max(float(np.abs(ref).max()), 1.0)
        for key, what in suites.extremes_settings(ctrls):
            try:
                out = build.render(exe, sr, frames, path, key)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                res["runs"][f"{key}@{sr}"] = {"what": what, "error": str(e)}
                continue
            run = {"what": what}
            if not np.isfinite(out).all():
                run["fail"] = "not finite"
            else:
                peak = float(np.abs(out).max())
                run["peak"] = peak
                if peak > limit:
                    run["fail"] = f"peak {peak:.3g} > {args.growth:g} x max(1, default {limit / args.growth:.3g})"
            res["runs"][f"{key}@{sr}"] = run
    return res


def setting(key):
    """The setting of a run (`min:3@44100` -> `min:3`), what the baseline accepts."""
    return key.split("@")[0]


def where(key, run):
    return f"{run['what']} at {key.split('@')[1]} Hz"


def not_rendered(res, entries):
    """The random settings of ENTRIES that the run RES of their test did not render (no
    --random, or a smaller one): neither failed nor stale. One written for another number
    of controls is stale."""
    rendered = {setting(key) for key in res["runs"]}
    return [s for s in entries if s.startswith("bounds:") and s not in rendered
            and len(s) == len("bounds:") + res.get("controls", 0)]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    runner.add_selection(p)
    p.add_argument("--rates", default="44100,192000",
                   help="comma-separated sample rates (default: %(default)s)")
    p.add_argument("--seconds", type=float, default=1.0,
                   help="duration rendered for each setting (default: %(default)s)")
    p.add_argument("--precision", choices=("single", "double"), default="single",
                   help="the build rendered (default: %(default)s)")
    p.add_argument("--growth", type=float, default=100.0,
                   help="largest peak accepted, as a multiple of max(1, default peak) "
                        "(default: %(default)g)")
    p.add_argument("--random", type=int, default=0, metavar="N",
                   help="N more settings, every control at one of its bounds, drawn at random, the "
                        "same ones at each run (default: %(default)s)")
    runner.add_output(p, BASELINE)
    harness.add_options(p)
    args = p.parse_args()
    args.rates = [int(r) for r in args.rates.split(",")]
    if args.random < 0:
        p.error("--random needs a number of settings")
    if args.random and args.aot:
        p.error("--random renders with faustprobe only: not with --aot")
    if args.random and not hasattr(suites, "extremes_random"):
        p.error("--random needs faustcheck 0.7 or later: python3 -m pip install -U faustcheck")
    if not harness.require(args, "check_extremes.py"):
        return 2
    tests, accepted = runner.prepare(p, args)
    t0 = time.time()
    results, failures, stale = runner.run(tests, check_test, args, accepted, setting, where)
    kept = {r["test"]: not_rendered(r, accepted.get(r["test"], {})) for r in results}
    unknown = {f"{test}: {s}" for test, keys in kept.items() for s in keys}
    stale = [line for line in stale if line not in unknown]
    runner.finish(args, results, failures, stale, accepted,
                  {"rates": args.rates, "seconds": args.seconds, "growth": args.growth,
                   "precision": args.precision, "random": args.random,
                   "renderer": harness.describe(args)},
                  COMMENT, setting, lambda run, why: f"{run['what']}: {why}")
    if args.write_baseline and unknown:
        # finish() writes what failed in this run: the settings it did not render stay
        entries = baseline.accepted(args.baseline)
        for test, keys in kept.items():
            for s in keys:
                entries.setdefault(test, {})[s] = accepted[test][s]
        baseline.write(args.baseline, COMMENT, dict(sorted(entries.items())))
    tested = sum(1 for r in results if r.get("controls"))
    runs = sum(len(r.get("runs", {})) for r in results)
    print(f"\n[extremes] {len(tests)} tests, {tested} with controls, {runs} runs at "
          f"{', '.join(map(str, args.rates))} Hz by {harness.describe(args)} in {time.time() - t0:.0f} s: "
          f"{len(set(failures))} failed")
    return runner.exit_status(failures, args)


if __name__ == "__main__":
    sys.exit(main())
