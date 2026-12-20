"""The skeleton of the scripts that check every test of tests/*.dsp.

check_extremes.py, check_jumps.py and check_reinit.py differ only in what
they render and judge for one test (their `check_test`); the rest is here:

- the options (`add_selection`, `add_output`), read by `prepare`, which
  also loads the baseline and lists the tests;
- `run`, which checks the tests on a thread pool and prints each failure as
  its test completes, in the order of the tests;
- `finish`, which writes the --json report and the baseline, lists the
  baseline entries no longer needed, and gives the exit status.

A result is {"test", "file", "runs": {KEY: run}}, or with "error" when the
test could not be built or run. A run fails when it has "fail" or "error";
the baseline accepts it by test and SETTING, a function of KEY (the setting
of a run at a given rate, `min@44100` -> `min`).
"""

import concurrent.futures as cf
import json
import os

from . import ROOT, baseline, build, specs


def add_selection(p):
    """The positional test files, -k and -j."""
    p.add_argument("dsp", nargs="*", help="test files (default: the tracked tests/*.dsp)")
    p.add_argument("-k", "--filter", help="regex on test names")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count())


def add_output(p, default_baseline):
    """--baseline, --write-baseline, --build-dir, --json, --faust and --cxx."""
    p.add_argument("--baseline", default=default_baseline)
    p.add_argument("--write-baseline", action="store_true",
                   help="record the current failures as accepted (all tests, maintainers only)")
    p.add_argument("--build-dir", default=os.path.join(ROOT, "tests", "build-precision"))
    p.add_argument("--json", help="write every run to this file")
    p.add_argument("--faust", default=os.environ.get("FAUST", "faust"))
    p.add_argument("--cxx", default=os.environ.get("CXX", "c++"))


def prepare(p, args):
    """Check the options, set args.cfg (the default build in --build-dir); return the
    tests to check and the accepted entries of the baseline."""
    if args.write_baseline and (args.dsp or args.filter):
        p.error("--write-baseline needs a run over all tests")
    args.cfg = build.default_config(args.build_dir)
    os.makedirs(args.build_dir, exist_ok=True)
    return specs.select(args.dsp, args.filter), baseline.accepted(args.baseline)


def failed(run):
    """Why a run failed, or None."""
    return run.get("fail") or run.get("error")


def run(tests, check, args, entries, setting=lambda key: key, where=lambda key, run: key):
    """Check every test with CHECK(spec, args) on args.jobs threads. Print each failure
    the baseline ENTRIES does not accept, WHERE(key, run) naming the run. Returns
    (results, the names of the failed tests, one per failure, the stale entries)."""
    results, failures, stale = [], [], []
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for res in pool.map(lambda s: check(s, args), tests):
            results.append(res)
            name = res["test"]
            if "error" in res:
                failures.append(name)
                print(f"[fail] {name} ({res['file']}): {res['error']}", flush=True)
                continue
            ok_here = entries.get(name, {})
            for key, r in sorted(res["runs"].items()):
                why = failed(r)
                if why and setting(key) not in ok_here:
                    failures.append(name)
                    print(f"[fail] {name} ({res['file']}) {where(key, r)}: {why}", flush=True)
            failed_settings = {setting(k) for k, r in res["runs"].items() if failed(r)}
            stale += [f"{name}: {s}" for s in ok_here if s not in failed_settings]
    return results, failures, stale


def finish(args, results, failures, stale, entries, header, comment,
           setting=lambda key: key, reason=lambda run, why: why):
    """Write the --json report (HEADER, then the results) and, with --write-baseline,
    the baseline: every failed setting, with its reason in ENTRIES when it has one,
    else REASON(run, why). List the stale entries."""
    if args.json:
        with open(args.json, "w") as f:
            json.dump({**header, "results": results}, f, indent=1)
    if args.write_baseline:
        new = {}
        for res in results:
            for key, r in res.get("runs", {}).items():
                why = failed(r)
                if why:
                    s = setting(key)
                    old = entries.get(res["test"], {}).get(s)
                    new.setdefault(res["test"], {})[s] = old or reason(r, why)
        baseline.write(args.baseline, comment, dict(sorted(new.items())))
    baseline.print_stale(stale, args.baseline)


def exit_status(failures, args):
    """0, or 1 on a failure (0 when writing the baseline)."""
    return 1 if failures and not args.write_baseline else 0
