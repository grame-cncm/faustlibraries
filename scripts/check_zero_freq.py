#!/usr/bin/env python3
"""Bring every frequency control of the tests to 0 Hz and back: does the output survive?

A host can send 0 Hz: a modulation that reaches it, an automation lane that
starts there, a slider whose range a program chose wider than the library's
author did. A function that divides by the frequency, or takes its logarithm,
is then not finite; when the NaN enters a recursion it never leaves, and the
program stays silent until it is restarted. check_extremes.py and
check_jumps.py stop at the bounds written in the sliders of the tests, which
seldom reach 0: they did not see that an.resonator did this (pull request 345).

For every test of `tests/*.dsp` that writes a slider or a number entry named
as a frequency (FREQUENCY below: `freq`, `fc`, `f0`, `cutoff`...), this script
renders a copy of the test where the minimum of these sliders is 0, with the
C++ port of faustprobe, buttons and inputs as in check_jumps.py. For each
frequency control, the others at their default, two renders:

- one second, the control at its default, at 0 in the second quarter, then at
  its default again for the second half;
- a quarter of a second with the control at 0 from the start.

It does the same with the functions of FUNCTIONS, common ones that no test
gives a frequency slider.

There are two verdicts per control and precision:

- `zero:CONTROL:PRECISION` fails when the output is not finite while the
  frequency is 0, in either render;
- `after:CONTROL:PRECISION` fails when it is still not finite in the last
  quarter of the first render: the function does not recover.

The level is not judged: a jump of a frequency can raise it, which
check_jumps.py measures. A test not finite with its default controls is not
judged either: check_precision.py reports it. `tests/zero-freq-baseline.json`
lists the accepted cases with the reason: the functions whose documentation
excludes 0, and the known defects. An entry that no longer fails is reported,
to be removed.

    scripts/check_zero_freq.py [-k REGEX] [--rates 48000] [--precision both] [FILE.dsp ...]
    make check-zero-freq [ZERO_FREQ_ARGS="tests/filters_resonator_tests.dsp"]

What it does not see: a frequency control under another name, a test with
constant frequencies only, a slider written in a library (the demos).
Exit status: 0, or 1 on a failure, 2 without faustprobe.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time

from checkout import ROOT
from faustcheck import harness, runner, specs

BASELINE = os.path.join(ROOT, "tests", "zero-freq-baseline.json")

# The labels that name a frequency, without their group and metadata. Not `w`, a
# window in samples in ef.transpose, nor `fb`, a feedback as often as a frequency.
FREQUENCY = re.compile(r"f|fc|f\d|cf\d?|fl|fu|wf|df|\w*freq\w*|frqmin|frqmax|\w*cutoff"
                       r"|pitch|rate|speed|resonance", re.I)

# Common functions that no test gives a frequency slider (for the three banks, only their
# `*_tpt_df` variants have one): `f` is the control.
FUNCTIONS = {
    "fi.filterbank": "no.noise : fi.filterbank(3, (f, 4000))",
    "fi.filterbanki": "no.noise : fi.filterbanki(3, (f, 4000))",
    "an.analyzer": "no.noise : an.analyzer(3, (f, 4000))",
    "fi.dcblockerat": "no.noise : fi.dcblockerat(f)",
    "pm.modeFilter": "no.noise : pm.modeFilter(f, 1, 0.1)",
    "os.sawtooth": "os.sawtooth(f)",
    "os.square": "os.square(f)",
    "os.triangle": "os.triangle(f)",
    "os.polyblep_triangle": "os.polyblep_triangle(f)",
    "os.oscrs": "os.oscrs(f)",
}

# a slider with a number for minimum: (up to the label)(label)(the default)(the minimum)
SLIDER = re.compile(r'((?:hslider|vslider|nentry)\s*\(\s*")([^"]*)("\s*,[^,]+,\s*)(-?[\d.]+(?:[eE][-+]?\d+)?)(?=\s*,)')


def label(text):
    """A label or a control path without its groups and metadata."""
    return re.sub(r"\[[^]]*\]", "", text).split("/")[-1].split(":")[-1].strip()


def is_frequency(text):
    return FREQUENCY.fullmatch(label(text)) is not None


def to_zero(source):
    """SOURCE with the minimum of its frequency sliders at 0 when it is above."""
    return SLIDER.sub(lambda m: m[1] + m[2] + m[3] + ("0" if is_frequency(m[2]) and float(m[4]) > 0 else m[4]),
                      source)


def with_frequency(source):
    """The tests of SOURCE that may have a frequency slider: those that write one, or all
    of them when one is written outside the tests."""
    parts = re.split(r"^(?=[A-Za-z_]\w*\s*(?:\([^)\n]*\))?\s*=)", source, flags=re.M)
    names, everywhere = set(), False
    for part in parts:
        if any(is_frequency(m[2]) for m in SLIDER.finditer(part)):
            test = specs.TEST_RE.match(part)
            if test:
                names.add(test[1])
            else:
                everywhere = True
    return set(specs.TEST_RE.findall(source)) if everywhere else names


def select(tests, args, tmp):
    """The programs to render, written in TMP: [((dsp, name), the file reported)]."""
    out, files = [], {}
    for dsp, name in tests:
        if dsp not in files:
            with open(dsp) as f:
                source = f.read()
            copy = os.path.join(tmp, os.path.basename(dsp))
            with open(copy, "w") as f:
                f.write(to_zero(source))
            files[dsp] = copy, with_frequency(source)
        copy, names = files[dsp]
        if name in names:
            out.append(((copy, name), os.path.relpath(dsp, ROOT)))
    if not args.dsp:
        path = os.path.join(tmp, "functions.dsp")
        with open(path, "w") as f:
            f.write('import("stdfaust.lib");\nf = hslider("f", 1000, 0, 20000, 1);\n')
            for function, call in FUNCTIONS.items():
                f.write(f"{function.replace('.', '_')} = {call};\n")
        out += [((path, function.replace(".", "_")), "scripts/check_zero_freq.py") for function in FUNCTIONS
                if not args.filter or re.search(args.filter, function)]
    return out


def render(spec, args, precision, sr, frames, options):
    """The non-finite frames of each quarter of a second of a render."""
    doc, r = harness.run_json(args.probe, spec, [
        "--in", "zero", "--block", "512", "-n", str(frames), "--sr", str(sr), "--quiet",
        "--non-finite", "report", "--segment", "0.25", *options], precision)
    if doc is None:
        raise RuntimeError(harness.error_of(r))
    return [s["non_finite_frames"] for s in doc["runs"][0]["segments"]]


def check_test(item, args):
    spec, shown = item
    res = {"test": spec[1], "file": shown, "runs": {}}
    try:
        listed = harness.controls(spec, args)
        tested = [c for c in listed if c["kind"] in ("slider", "nentry") and c["min"] <= 0 <= c["max"]
                  and is_frequency(c["path"])]
        res["controls"] = len(tested)
        labels = [label(c["path"]) for c in tested]
        for precision in args.precisions:
            for sr in args.rates:
                quarter = sr // 4
                for c in tested:
                    path, init = c["path"], c["init"]
                    # quarters: default, 0, default, default
                    moved = render(spec, args, precision, sr, 4 * quarter, [
                        *harness.switches(listed, 4 * quarter), "--at", str(quarter), f"{path}=0",
                        "--at", str(2 * quarter), f"{path}={init!r}"])
                    if moved[0]:
                        continue  # not finite with the default controls
                    held = render(spec, args, precision, sr, quarter, [
                        *harness.switches(listed, quarter), "--set", f"{path}=0"])
                    # two controls of the same label are told apart by their path
                    name = label(path) if labels.count(label(path)) == 1 else path
                    zero = {"what": f"{name} = 0 in -{precision}"}
                    after = {"what": f"{name} back from 0 to {init:g} in -{precision}"}
                    if moved[1] or held[0]:
                        zero["fail"] = "not finite at 0 Hz"
                    if moved[3]:
                        after["fail"] = "never finite again"
                    res["runs"][f"zero:{name}:{precision}@{sr}"] = zero
                    res["runs"][f"after:{name}:{precision}@{sr}"] = after
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        res["error"] = str(e)
    return res


def setting(key):
    """What the baseline accepts: the verdict of a control in a precision, at any rate."""
    return key.split("@")[0]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    runner.add_selection(p)
    p.add_argument("--rates", default="48000", help="comma-separated sample rates (default: %(default)s)")
    p.add_argument("--precision", choices=("single", "double", "both"), default="both",
                   help="the precisions rendered (default: %(default)s)")
    runner.add_output(p, BASELINE)
    p.add_argument("--faustprobe", help=f"the C++ port of faustprobe ({harness.HOW_TO_GET['c++']})")
    args = p.parse_args()
    args.rates = [int(r) for r in args.rates.split(",")]
    args.precisions = ("single", "double") if args.precision == "both" else (args.precision,)
    if args.write_baseline and args.precision != "both":
        p.error("--write-baseline needs both precisions")
    args.aot = False
    args.probe, why = harness.find(args.faustprobe)
    if why:
        print(f"check_zero_freq.py: {why}", flush=True)
        return 2
    tests, accepted = runner.prepare(p, args)
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        items = select(tests, args, tmp)
        results, failures, stale = runner.run(items, check_test, args, accepted, setting,
                                              lambda key, run: f"{run['what']} at {key.split('@')[1]} Hz")
    # the entries of a precision not rendered are not stale
    unknown = [line for line in stale if line.rsplit(":", 1)[1] not in args.precisions]
    runner.finish(args, results, failures, stale, accepted,
                  {"rates": args.rates, "precisions": args.precisions, "renderer": harness.describe(args)},
                  "Accepted results of frequency controls at 0 Hz, see scripts/check_zero_freq.py; "
                  "each entry gives the reason.",
                  setting, lambda run, why: f"{run['what']}: {why}", unknown)
    controls = sum(r.get("controls", 0) for r in results)
    print(f"\n[zero-freq] {len(items)} programs, {controls} frequency controls, in "
          f"{' and '.join('-' + q for q in args.precisions)} at {', '.join(map(str, args.rates))} Hz by "
          f"{harness.describe(args)} in {time.time() - t0:.0f} s: {len(set(failures))} failed")
    none = [r["test"] for r in results if r.get("controls") == 0]
    if none:
        print(f"[zero-freq] {len(none)} without a frequency control that reaches 0: {', '.join(none)}")
    return runner.exit_status(failures, args)


if __name__ == "__main__":
    sys.exit(main())
