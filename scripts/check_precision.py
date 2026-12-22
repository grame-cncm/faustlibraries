#!/usr/bin/env python3
"""Check the regression tests in single and double precision, across sample rates.

`make check` compares each test with a stored reference computed in double
precision at 48 kHz. This script asks a different question, which needs no
reference: does the test behave at every rate from 44.1 to 192 kHz, and does
its single-precision build stay close to its double-precision build?

For every `*_test` of `tests/*.dsp`, it compiles a -single and a -double build
with `arch/precision_arch.cpp`, renders SECONDS of audio at each rate, and
measures, over all output channels:

- finite: both builds produce finite samples;
- gap:    max |single - double| / peak of double (the metric of
          doc/docs/contributing.md, section "Precision and sample rate");
- level:  max over channels of |rms single - rms double| / rms double, which
          ignores a slow phase drift (os.osc in float) that `gap` does not; a
          channel more than 120 dB below the loudest one is measured against
          the loudest, so that a rounding residue over a silent channel does
          not read as an infinite gap;
- growth: peak at this rate / peak at the lowest rate (a blow-up at high
          rates shows here).
- onset_bits: for k = 0..15, the first sample where |single - double| reaches
          2^-k (reported, not checked) ;
- rel_max, onset_1e-4, onset_1e-3, growth_exp, error_class : the error
          relative to the LOCAL level of the double render (see error_profile) ;
          reported, not checked.

A test fails when an output is not finite, or when its level gap exceeds the
threshold (1e-3), unless tests/precision-baseline.json accepts it. That file
pins the accepted debt, the way tests/doc-baseline.json does for the
documentation: `nonfinite` lists the rates at which a test may be non-finite
in single precision, `level` the worst level gap it may reach (times
`margin`, since the last bits of a single-precision result depend on the
compiler and its libm), and `expected` the tests whose single and double
outputs differ by definition (ma.EPSILON...), which are not checked. A
baseline entry that is no longer needed is reported so that it can be
removed: a level entry once the gap is below threshold / margin, so that a
gap that is under the threshold on one platform but not on another keeps its
entry. Never add an entry to silence a failure you caused.

`gap` is reported, not checked: a sine input (os.osc) drifts in phase in
single precision, so most tests exceed any useful sample-level threshold
without being wrong.

The builds use `faust -single|-double` and `c++ -O2` by default. A precision
fix can depend on how the code is compiled: the Faust normalizer and a C++
`-ffast-math` both reassociate floating-point expressions. Two ways to check
other compilations:

- --faust-options and --cxx-options set the flags of one run, for instance
  --faust-options=-vec or --cxx-options="-O3 -ffast-math" (with "=", since the
  value starts with a dash);
- --matrix runs several named configurations in turn (see CONFIGS in
  faustcheck.build, --matrix all for every one), each against the same
  baseline, and fails if any of them fails.

Each configuration builds in its own subdirectory of the build directory
(the default one directly in it), and a build is also redone when its
compiler command, or the version of faust or of the C++ compiler, changes.
"""

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import time

from checkout import ROOT
# The build and the test list are shared with the other checks; they stay
# reachable as check_precision.X for the scripts that import this one.
from faustcheck.build import (ARCH, CONFIGS, DEFAULT_CXX_OPTIONS, Config,  # noqa: F401
                              build, compiler_version, config_dir, newest_source, render)
from faustcheck.specs import TEST_RE, default_dsp_files, test_specs  # noqa: F401
from faustcheck import harness, suites
# The measure and the verdict are faustcheck's (faustcheck.suites, `python -m faustcheck
# precision` for the ports), under the names check_backends.py and check_identical.py use.
from faustcheck.suites import error_profile  # noqa: F401
measure = suites.precision_measure
worst = suites.precision_worst
verdict = suites.precision_verdict
stale_baseline = suites.precision_stale
COMMENT = "Accepted single/double precision debt, see scripts/check_precision.py."

DEFAULT_RATES = list(suites.PRECISION_RATES)


def check_test(spec, cfg, args):
    if not args.aot:
        return suites.precision(spec, args)
    dsp, name = spec
    res = {"test": name, "file": os.path.relpath(dsp, ROOT), "config": cfg.name, "rates": {}}
    exes = {}
    for precision in ("single", "double"):
        exe, err = build(dsp, name, precision, cfg, args)
        if err:
            res["error"] = f"{precision} build: {err}"
            return res
        exes[precision] = exe

    def both(sr):
        frames = int(round(sr * args.seconds))
        return (render(exes["single"], sr, frames, exes["single"] + f".{sr}.raw"),
                render(exes["double"], sr, frames, exes["double"] + f".{sr}.raw"))
    return suites.precision_rates(res, both, args.rates)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("dsp", nargs="*", help="test files (default: the tracked tests/*.dsp)")
    p.add_argument("-k", "--filter", help="regex on test names")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count(),
                   help="tests built and rendered in parallel (default: number of CPUs)")
    p.add_argument("--rates", default=",".join(map(str, DEFAULT_RATES)),
                   help="comma-separated sample rates (default: %(default)s)")
    p.add_argument("--seconds", type=float, default=1.0,
                   help="duration rendered at each rate (default: %(default)s)")
    p.add_argument("--threshold", type=float, default=1e-3,
                   help="largest level gap accepted without a baseline entry (default: %(default)g)")
    p.add_argument("--baseline", default=os.path.join(ROOT, "tests", "precision-baseline.json"),
                   help="accepted debt (default: tests/precision-baseline.json)")
    p.add_argument("--write-baseline", action="store_true",
                   help="rewrite the baseline from this run (all tests, maintainers only)")
    p.add_argument("--build-dir", default=os.path.join(ROOT, "tests", "build-precision"),
                   help="where the builds are cached; a build is redone when a .lib, its "
                        "test file or the architecture is newer, or when its compiler "
                        "command or a compiler version changed (default: tests/build-precision)")
    p.add_argument("--json", help="write every measurement to this file")
    p.add_argument("--faust", default=os.environ.get("FAUST", "faust"),
                   help="Faust compiler (default: $FAUST, else faust)")
    p.add_argument("--cxx", default=os.environ.get("CXX", "c++"),
                   help="C++ compiler (default: $CXX, else c++)")
    p.add_argument("--faust-options", default="",
                   help='extra Faust options, e.g. --faust-options=-vec or '
                        '--faust-options="-lang ocpp" (default: none)')
    p.add_argument("--cxx-options", default=DEFAULT_CXX_OPTIONS,
                   help='C++ optimization options, e.g. --cxx-options="-O3 -ffast-math" '
                        '(default: %(default)s)')
    p.add_argument("--matrix", metavar="NAMES",
                   help="run the named configurations in turn, comma-separated, or all: "
                        + "; ".join(f"{n} = faust {f or '(no option)'}, c++ {c}"
                                    for n, (f, c) in CONFIGS.items()))
    harness.add_options(p, probe_default=False)
    args = p.parse_args()
    if not harness.require(args, "check_precision.py"):
        return 2
    args.rates = [int(r) for r in args.rates.split(",")]
    baseline = {}
    if os.path.exists(args.baseline):
        with open(args.baseline) as f:
            baseline = json.load(f)
    if args.write_baseline and (args.dsp or args.filter):
        p.error("--write-baseline needs a run over all tests")

    custom = args.faust_options or args.cxx_options != DEFAULT_CXX_OPTIONS
    if not args.aot and (custom or args.matrix):
        p.error("--probe renders with faustprobe: --matrix, --faust-options and --cxx-options are for builds")
    if args.matrix:
        if custom:
            p.error("--matrix and --faust-options/--cxx-options are exclusive")
        names = list(CONFIGS) if args.matrix == "all" else args.matrix.split(",")
        unknown = [n for n in names if n not in CONFIGS]
        if unknown:
            p.error(f"unknown configuration {', '.join(unknown)} (known: {', '.join(CONFIGS)})")
        configs = [(n, *CONFIGS[n]) for n in names]
    elif custom:
        configs = [("custom", args.faust_options, args.cxx_options)]
    else:
        configs = [("default", *CONFIGS["default"])]
    if args.write_baseline and [c[0] for c in configs] != ["default"]:
        p.error("--write-baseline needs the default compilation")
    configs = [Config(n, f, c, args.build_dir if (f, c) == CONFIGS["default"]
                      else os.path.join(args.build_dir, config_dir(f, c)))
               for n, f, c in configs]
    for cfg in configs:
        os.makedirs(cfg.build_dir, exist_ok=True)

    specs = test_specs([os.path.abspath(f) for f in args.dsp] or default_dsp_files())
    if args.filter:
        specs = [s for s in specs if re.search(args.filter, s[1])]
    t0 = time.time()
    results, failures, stale, summary = [], [], [], []
    several = len(configs) > 1
    for cfg in configs:
        if several or cfg.name != "default":
            print(f"[{cfg.name}] {cfg.describe()}", flush=True)
        tag = f"[{cfg.name}] " if several else ""
        failed = 0
        with cf.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = {pool.submit(check_test, s, cfg, args): s for s in specs}
            for fut in cf.as_completed(futures):
                try:
                    res = fut.result()
                except Exception as e:  # report it, keep going
                    dsp, name = futures[fut]
                    res = {"test": name, "file": os.path.relpath(dsp, ROOT), "config": cfg.name,
                           "error": repr(e), "rates": {}}
                res["verdict"], res["reason"] = verdict(res, args, baseline)
                results.append(res)
                if res["verdict"] not in ("ok", "expected"):
                    failures.append(res)
                    failed += 1
                    print(f"[fail] {tag}{res['test']} ({res['file']}): {res['verdict']}, "
                          f"{res['reason']}", flush=True)
                elif res["verdict"] == "ok" and cfg.name == "default":
                    # The baseline is measured with the default compilation:
                    # only that one tells which entries are no longer needed.
                    for what in stale_baseline(res, baseline):
                        stale.append(f"{res['test']}: {what}")
        summary.append(f"{cfg.name}: {failed} failed")
    results.sort(key=lambda r: (r["test"], r["config"]))
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"rates": args.rates, "seconds": args.seconds,
                       "threshold": args.threshold, "renderer": harness.describe(args),
                       "configs": {c.name: {"faust_options": c.faust_options,
                                            "cxx_options": c.cxx_options} for c in configs},
                       "results": results}, f, indent=1)
    if args.write_baseline:
        with open(args.baseline, "w") as f:
            json.dump(suites.precision_baseline(results, baseline, args, COMMENT), f, indent=1)
            f.write("\n")
        print(f"[baseline] written to {os.path.relpath(args.baseline, ROOT)}")
    if stale:
        print("\nBaseline entries no longer needed (remove them from "
              f"{os.path.relpath(args.baseline, ROOT)}):")
        for line in sorted(stale):
            print("  " + line)
    runs = f" x {len(configs)} configurations ({', '.join(summary)})" if several else ""
    print(f"\n[precision] {len(specs)} tests{runs} at {', '.join(str(r) for r in args.rates)} Hz "
          f"by {harness.describe(args)} in {time.time() - t0:.0f} s: {len(failures)} failed")
    return 1 if failures and not args.write_baseline else 0


if __name__ == "__main__":
    sys.exit(main())
