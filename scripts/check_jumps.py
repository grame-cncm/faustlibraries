#!/usr/bin/env python3
"""Render every test with its sliders and number entries jumping between their bounds.

check_extremes.py renders the controls held at their bounds for the whole
run, and only the tests named `_jump_test` move a parameter while the
program runs, for the functions someone thought of. A recursive filter, an
interpolated delay or a smoother can be stable at every fixed setting and
blow up when the setting moves: the state left by one setting is a wrong
starting point for the other.

For every test of `tests/*.dsp` that has sliders or number entries, this
script renders with the C++ port of faustprobe (faustcheck.suites.jumps:
`--at` at the eighths of the run, one run per setting, and one `--points` run
for the held bounds), or with `--aot` with `arch/precision_arch.cpp`
(`jump`), as before 27 December 2026, in blocks of 512 frames, one second at
each rate, the controls moving at the eighths of the run: default, max, min,
max, min, max, min, default:

- all of them together (`jump`);
- each one alone, the others at their default (`jump:I`; skipped when the
  test has a single control: same as all).

Buttons and checkboxes keep their schedule (pressed, then released at the
middle). A run fails when its output is not finite, or when its peak exceeds
GROWTH times the largest of 1 and the peaks of the default render and of the
renders held at the same bounds (`min`, `max`, or `min:I`, `max:I`): a jump
to a gain at its maximum raises the level as much as the held maximum does,
an instability by orders of magnitude. A run whose held bounds are already
not finite is not judged: check_extremes.py reports it. No reference is
stored. `tests/jumps-baseline.json` lists the accepted cases, per test and
setting, with the reason; an entry that no longer fails is reported, to be
removed.

    scripts/check_jumps.py [-k REGEX] [--rates 44100,192000] [--aot] [FILE.dsp ...]
    make check-jumps [JUMPS_ARGS="tests/filters_resonator_tests.dsp"]

The I of `jump:I` is the index of the control in the user interface, as
precision_arch.cpp lists them: with the port, the order comes from `faust
-json`. The builds of --aot are those of check_precision.py (`-single` by
default, in tests/build-precision), so a run after check-precision rebuilds
nothing. Both give the same verdicts (27 December 2026: 13088 runs, 0 failed,
the same 18 not judged; 25 peaks more than 1 % apart, noises and chaotic
models in -single). The port takes 188 s, against 280 s for the builds once
they are made and 1082 s for those made anew, with a faustprobe that has
`--cache` (Faust 2.98.5) and faustcheck 0.8, which compile each test once: it
is compiled again for each run otherwise (1949 s).
Exit status: 0, or 1 on a failure.
"""

import argparse
import os
import subprocess
import sys
import time

import numpy as np

from checkout import ROOT
from faustcheck import build, harness, runner, suites

BASELINE = os.path.join(ROOT, "tests", "jumps-baseline.json")


def check_test(spec, args):
    if not args.aot:
        return suites.jumps(spec, args)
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
        path = exe + f".{sr}.jump.raw"
        peaks = {}

        def peak(setting):
            """Peak of a held render (None when it is not finite), cached."""
            if setting not in peaks:
                out = build.render(exe, sr, frames, path, setting)
                peaks[setting] = float(np.abs(out).max()) if np.isfinite(out).all() and out.size else None
            return peaks[setting]

        try:
            default = peak("")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            res["error"] = str(e)
            return res
        if default is None:
            continue  # check_precision.py judges the default render
        for key, held, what in suites.jumps_settings(ctrls):
            run = {"what": what}
            try:
                bounds = [peak(h) for h in held]
                out = build.render(exe, sr, frames, path, f"{key},block={args.block}")
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                res["runs"][f"{key}@{sr}"] = {"what": what, "error": str(e)}
                continue
            if any(b is None for b in bounds):
                run["skip"] = "a held bound is not finite (check_extremes.py)"
            elif not np.isfinite(out).all():
                bad = np.argwhere(~np.isfinite(out))[0]
                run["fail"] = f"not finite from frame {int(bad[0])} (segment {int(bad[0]) * 8 // frames})"
            else:
                top = float(np.abs(out).max())
                ref = max([1.0, default] + bounds)
                run["peak"] = top
                if top > args.growth * ref:
                    at = int(np.abs(out).max(axis=1).argmax())
                    run["fail"] = (f"peak {top:.3g} (segment {at * 8 // frames}) > {args.growth:g} x "
                                   f"max(1, default {default:.3g}, held bounds "
                                   f"{', '.join(f'{b:.3g}' for b in bounds)})")
            res["runs"][f"{key}@{sr}"] = run
    return res


def setting(key):
    """The setting of a run (`jump:3@44100` -> `jump:3`), what the baseline accepts."""
    return key.split("@")[0]


def where(key, run):
    return f"{run['what']} at {key.split('@')[1]} Hz"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    runner.add_selection(p)
    p.add_argument("--rates", default="44100,192000",
                   help="comma-separated sample rates (default: %(default)s)")
    p.add_argument("--seconds", type=float, default=1.0,
                   help="duration rendered for each setting (default: %(default)s)")
    p.add_argument("--block", type=int, default=512,
                   help="frames per compute() (default: %(default)s)")
    p.add_argument("--precision", choices=("single", "double"), default="single",
                   help="the build rendered (default: %(default)s)")
    p.add_argument("--growth", type=float, default=100.0,
                   help="largest peak accepted, as a multiple of max(1, default peak, held "
                        "bounds' peaks) (default: %(default)g)")
    runner.add_output(p, BASELINE)
    harness.add_options(p)
    args = p.parse_args()
    args.rates = [int(r) for r in args.rates.split(",")]
    if not harness.require(args, "check_jumps.py"):
        return 2
    tests, accepted = runner.prepare(p, args)
    t0 = time.time()
    results, failures, stale = runner.run(tests, check_test, args, accepted, setting, where)
    runner.finish(args, results, failures, stale, accepted,
                  {"rates": args.rates, "seconds": args.seconds, "growth": args.growth,
                   "block": args.block, "precision": args.precision, "renderer": harness.describe(args)},
                  "Accepted results of controls jumping between their bounds, "
                  "see scripts/check_jumps.py; each entry gives the reason.",
                  setting, lambda run, why: f"{run['what']}: {why}")
    tested = sum(1 for r in results if r.get("controls"))
    runs = sum(len(r.get("runs", {})) for r in results)
    skipped = sum(1 for r in results for run in r.get("runs", {}).values() if "skip" in run)
    print(f"\n[jumps] {len(tests)} tests, {tested} with controls, {runs} runs at "
          f"{', '.join(map(str, args.rates))} Hz by {harness.describe(args)} "
          f"({skipped} not judged: a held bound not finite) "
          f"in {time.time() - t0:.0f} s: {len(set(failures))} failed")
    return runner.exit_status(failures, args)


if __name__ == "__main__":
    sys.exit(main())
