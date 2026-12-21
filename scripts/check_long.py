#!/usr/bin/env python3
"""Render every test for minutes, in single and double precision, without references.

`make check` renders one second, `check-precision` one second at each rate:
what only shows after minutes is never rendered. A time or a phase held in a
float loses its integer precision after 2^24 frames (87 s at 192 kHz, 349 s
at 48 kHz), a slow instability takes its time to grow, a decaying recursion
ends in denormals. This check renders each test in -single and in -double
for SECONDS at RATE (default: 120 s at 192 kHz, 23 million frames), analysed
per second, with the control schedule of the other harnesses (buttons pressed
for the first half): through arch/long_arch.cpp, built with faust and the C++
compiler, or with `--probe` by the C++ port of faustprobe (`--segment 1`,
faustcheck.harness). The port is not the default: in -single the LLVM
backend does not write the smoothers by their error as the C++ generator does
(Faust 727996a11), and its single renders drift where the C++ ones do not
(sawtooth_demo_test, virtual_analog_oscillator_demo_test). A test fails on:

- nonfinite: a non-finite sample (the frame of the first one);
- growth: a peak beyond GROWTH (100) times the peak of the first WARMUP
  seconds (2), the threshold of check_extremes.py. A decay is not a failure:
  released gates, envelopes, impulses and sweeps decay legitimately;
- subnormal: subnormal output samples after the first WARMUP seconds,
  counted, not timed (a timing is noisy, and Apple Silicon computes
  subnormals at little or no cost);
- drift: the RMS of a second differing from the -double render's by more
  than DRIFT (1e-2, relative) and by more than 10 times the gap of the
  EARLY (8) seconds after the warm-up, the seconds below FLOOR (1e-5, about
  -100 dB) left out. A float time or phase losing its precision, a sum
  accumulating its rounding, give finite samples that neither grow nor go
  subnormal: only the comparison with a double render sees them; a gap
  that does not grow is a float/double difference, check_precision's.

The wrap of an int32 counter (ba.time), 12.4 h away at 48 kHz, is out of
reach. The accepted debt is in tests/long-baseline.json, {test: {"kinds":
[...], "reason": "..."}}, under the rule of the other baselines: a new kind
fails, an entry that no longer happens is reported stale and is removed in
the same commit, --write-baseline records the current failures (each needs
its reason).

    scripts/check_long.py                     # every tracked test
    scripts/check_long.py tests/filters_tests.dsp -k lowpass
    scripts/check_long.py --rate 48000 --seconds 600

With --probe, the port gives the statistics of each second per output; they are combined
as long_arch.cpp gives them: the largest peak, the RMS of all the outputs,
the subnormal samples summed, the first non-finite frame. In a second with a
non-finite sample the RMS differs (the port divides by the frames, long_arch
by the finite samples): drift is not judged then.
"""
import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys

from checkout import ROOT
from faustcheck import baseline, build, harness, specs, suites

LONG_ARCH = os.path.join(ROOT, "arch", "long_arch.cpp")


# No contraction of a multiplication and an addition into a fused one, which
# clang does at -O2 on arm64 (-ffp-contract=on): the fused single render moves
# away from the double one in the first seconds when a decision follows a
# rounding (a sample and hold), which raises the gap the later seconds are
# compared with and hides their drift (no.lfnoise0, December 2026). Unfused,
# the -single render is the program's own float arithmetic on every target.
CXX_OPTIONS = build.DEFAULT_CXX_OPTIONS + " -ffp-contract=off"


def render(spec, precision, cfg, args):
    """(rows, None) of a render in `precision`, or (None, {kind: error})."""
    if not args.aot:
        return suites.long_rows(spec, precision, args)
    dsp, name = spec
    exe, err = build.build(dsp, name, precision, cfg, args)
    if err:
        return None, {"build": err}
    r = subprocess.run([exe, str(args.seconds), str(args.rate), precision],
                       capture_output=True, text=True, timeout=args.timeout)
    if r.returncode != 0:
        return None, {"run": f"exit {r.returncode}: " + (r.stderr.strip().splitlines() or [""])[-1]}
    rows = []
    for line in r.stdout.split("\n"):
        f = line.split()
        if len(f) == 6:
            rows.append((int(f[0]), float(f[1]), float(f[2]), int(f[3]), int(f[4]), int(f[5])))
    if not rows:  # not long_arch.cpp's output: nothing would be judged
        return None, {"run": "no per-second line in the output (built with another architecture?)"}
    return rows, None


def check_test(spec, cfg, args):
    return suites.long(spec, args, render=lambda s, precision, a: render(s, precision, cfg, a))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("dsp", nargs="*", help="test files (default: the tracked tests/*.dsp)")
    p.add_argument("-k", "--filter", help="regex on test names")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count())
    p.add_argument("--rate", type=int, default=192000)
    p.add_argument("--seconds", type=int, default=120)
    p.add_argument("--warmup", type=int, default=2, help="seconds of the reference peak")
    p.add_argument("--growth", type=float, default=100.0)
    p.add_argument("--drift", type=float, default=1e-2,
                   help="relative RMS gap per second between -single and -double")
    p.add_argument("--early", type=int, default=8,
                   help="seconds after the warm-up whose gap the later ones are compared with")
    p.add_argument("--floor", type=float, default=1e-5,
                   help="RMS below which a second is silence, not compared")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per render")
    p.add_argument("--baseline", default=os.path.join(ROOT, "tests", "long-baseline.json"))
    p.add_argument("--write-baseline", action="store_true",
                   help="record the current failures (give each a reason)")
    p.add_argument("--build-dir", default=os.path.join(ROOT, "tests", "build-long"))
    p.add_argument("--faust", default=os.environ.get("FAUST", "faust"))
    p.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    p.add_argument("--cxx-options", default=CXX_OPTIONS,
                   help="C++ compiler options of the builds (default: %(default)s)")
    p.add_argument("--json", help="write every result to this file")
    harness.add_options(p, probe_default=False)
    args = p.parse_args()
    if not harness.require(args, "check_long.py"):
        return 2

    os.makedirs(args.build_dir, exist_ok=True)
    cfg = build.Config("long", "", args.cxx_options, args.build_dir, LONG_ARCH)
    tests = specs.select(args.dsp, args.filter)
    print(f"[long] {len(tests)} tests, -single and -double, {args.seconds} s at {args.rate} Hz, "
          f"by {harness.describe(args)}", flush=True)

    results = {}
    with cf.ThreadPoolExecutor(args.jobs) as pool:
        for name, found in pool.map(lambda s: check_test(s, cfg, args), tests):
            results[name] = found
    if args.json:
        with open(args.json, "w") as f:
            json.dump(results, f, indent=1, sort_keys=True)

    old = baseline.load(args.baseline)
    if args.write_baseline:
        new = baseline.write_kinds(args.baseline, results, old)
        print(f"[long] baseline written: {len(new)} entries ({args.baseline})")
        return 0

    problems, stale = baseline.judge_kinds(results, old, args.baseline)
    for line in problems + stale:
        print(f"[long] {line}")
    failed = sum(1 for f in results.values() if f)
    if problems or stale:
        print(f"[long] FAILED ({len(problems)} new, {len(stale)} stale; {len(tests)} tests,"
              f" {failed} with a failure, accepted {baseline.count_kinds(old)})")
        return 1
    print(f"[long] OK ({len(tests)} tests, {failed} accepted failures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
