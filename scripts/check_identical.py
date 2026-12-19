#!/usr/bin/env python3
"""Compare the code Faust generates for the tests with that of another revision of the libraries.

A change that moves a function to another library, renames an internal helper
or rewrites a definition without meaning to change what it computes has a
criterion stronger than `make check`: the code generated for every test is the
same before and after. Identical code means identical outputs, in every
precision and at every rate, and the same cost, whatever the C++ compiler does
next. Nothing is rendered and no reference is needed.

Every `*_test` of the given test files (tests/*.dsp by default) is compiled
against the libraries of --base REV and against the working tree (or --new
REV), in -single and in -double, with faust and, with --rs, with faust-rs. The
two codes are compared, comments and metadata left out (library versions, file
names, compilation options). A test is found by its name: it may have moved to
another test file between the two sides.

Each pair of codes gets one verdict:

- identical: the same code;
- renumbered: the same code once the generated names (fRec3, fVec729,
  fHslider3) are numbered again in the order the computation meets them. A
  compiler numbers them in the order it meets the definitions, which a move
  may change without changing what is computed. Such a pair is counted apart
  and listed by name; it is not a difference;
- different: the two codes are kept in the build directory, to be read with
  diff;
- failed: one side, or both, did not compile. Two failures are not an
  equality.

A test named by --expect-different is meant to change, the function a commit
fixes for instance: its difference is not counted, and its outputs are to be
compared by `make check`. Found identical or renumbered, it is a failure: the
change did not reach it. A test present on one side only is listed and not compared.

--selftest compares the base with a copy of itself in which two constants are
altered, the upper bound of ma.SR in platform.lib and a digit of ma.PI in
maths.lib, and fails unless a difference is seen with every compiler and in
every precision. It shows that each side compiles its own libraries: run it
once before trusting a line "identical", on test files that use the sample
rate or pi.

The time spent compiling is summed over the tests that compile on both sides,
and a test whose compilation takes --time-ratio times longer or shorter on the
new side (1.5 by default), by half a second at least, is listed with its two
times. The compilations run in parallel, where a time depends on the core
that got the job: such a test is first compiled again on both sides, alone,
and listed if the least of its times still differ that much. This is
information, not a failure: a change that slows the compilation down is a
cost to state.

The tests whose code differs, with one compiler or precision at least, are
the ones a change reaches: the ones to look at with the other checks. Their
names are written to BUILD_DIR/different.txt, one per line, and the regex
that selects them to BUILD_DIR/different.filter, for the -k of
check_precision.py, check_cpu.py, check_weak.py and check_sr.py:
    scripts/check_precision.py -k "$(cat tests/build-identical/different.filter)"
Both files are written again by every comparison, --selftest apart.

With --outputs, a pair of codes that differ is also rendered, and its line
says what separates the two outputs: "the same", or the largest gap between
the samples, also as a fraction of the peak of the base, and the frame where
the outputs part. Each code is built with the harness of check_precision.py
(arch/precision_arch.cpp, the excitation and the control schedule of `make
check`) and rendered 1 s at 48 kHz, by a C++ compilation that pins the
arithmetic (-O2 -ffp-contract=off): the same operations in another order of
statements then give the same samples. This is information and leaves the
verdict as it is: a different code whose output is the same over one render
may differ at another rate or with other controls. It needs numpy and a C++
compiler.

Exit status: 0 when every code compared is identical or renumbered, the tests
expected to differ apart; 1 otherwise, and when no test was compared.

Examples:
    scripts/check_identical.py --base origin/master
    scripts/check_identical.py --base origin/master --rs tests/filters_tests.dsp
    scripts/check_identical.py --base HEAD~1 -k 'lowpass|highpass' --expect-different lowpass6e_test
    scripts/check_identical.py --base origin/master --selftest filters_butterworth_tests.dsp
"""

import argparse
import concurrent.futures as cf
import copy
import difflib
import os
import platform
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_cpu as cc  # noqa: E402

ROOT = cc.ROOT
PRECISIONS = ("double", "single")
# A name the compilers generate: a type letter, a kind, a number (fRec3,
# iVec0, fHslider12, fConst4_1).
GENERATED = re.compile(r"\b([fil][A-Z][A-Za-z]*)(\d+(?:_\d+)?)\b")
# A call that builds the interface: their order is the layout.
INTERFACE = re.compile(r"->(open\w*Box|closeBox|add\w+|declare)\(")
# A compilation time is listed when the two sides differ by this many seconds
# at least, whatever their ratio: below, the ratio of two times is noise.
TIME_FLOOR = 0.5
# How --outputs renders a code: the rate and the length of the render, and the
# options of the C++ compiler. Without -ffp-contract=off the compiler fuses a
# product and a sum where it sees fit: two codes that write the same
# operations in another order of statements could differ by a rounding.
OUTPUT_RATE = 48000
OUTPUT_SECONDS = 1.0
OUTPUT_CXX_OPTIONS = ("-O2", "-ffp-contract=off", "-std=c++17")
# numpy and check_precision.py, loaded by --outputs alone (load_harness).
np = cp = None
# What --selftest alters in a copy of the base: (library, text, replacement).
SELFTEST_EDITS = (
    ("platform.lib", "SR = min(192000.0,", "SR = min(192001.0,"),
    ("maths.lib", "PI = 3.14159265358979323846;", "PI = 3.14159365358979323846;"),
)


def say(text):
    print("[identical] " + text, flush=True)


def version_of(exe, lines):
    """The first lines of a compiler's --version, or "?"."""
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "?"
    found = (out.stdout or out.stderr).strip().splitlines()
    return " | ".join(found[:lines]) or "?"


def working_tree():
    """The working tree as a side. Its identity says whether a library or a
    test differs from HEAD: the comparison is then of uncommitted code."""
    side = cc.Side("new", None, "")
    dirty = cc.git("status", "--porcelain", "--untracked-files=no", "--", "*.lib", "tests/*.dsp")
    side.desc = "working tree (%s%s)" % (
        cc.git("rev-parse", "--short=12", "HEAD"),
        ", %d modified .lib or test files" % len(dirty.splitlines()) if dirty else "")
    return side


def altered_copy(base, build_dir):
    """A copy of the base in which the constants of SELFTEST_EDITS are altered."""
    dest = os.path.join(build_dir, "selftest-src")
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(base.lib_dir, dest)
    done = []
    for lib, old, new in SELFTEST_EDITS:
        path = os.path.join(dest, lib)
        text = open(path).read() if os.path.exists(path) else ""
        if old in text:
            with open(path, "w") as f:
                f.write(text.replace(old, new))
            done.append("%s: `%s` becomes `%s`" % (lib, old, new))
    if not done:
        sys.exit("check_identical --selftest: the base holds none of the texts to alter (%s)"
                 % ", ".join("`%s` in %s" % (old, lib) for lib, old, _ in SELFTEST_EDITS))
    side = copy.copy(base)
    side.label, side.lib_dir, side.tracked = "new", dest, False
    side.desc = "the base, altered: " + "; ".join(done)
    return side


def resolve(arg, side):
    """The test file an argument names, in a side; None when the side lacks it.

    A name alone is looked up in tests/. A file of the repository is taken
    from the side, where a test may have been added, removed or moved. Any
    other file, a program of your own, is the same on both sides.
    """
    for path in (os.path.abspath(arg), os.path.join(ROOT, arg), os.path.join(ROOT, "tests", arg)):
        rel = os.path.relpath(path, ROOT)
        if rel.startswith(".."):
            if os.path.isfile(path):
                return path
            continue
        mapped = os.path.join(side.lib_dir, rel)
        if os.path.isfile(mapped):
            return mapped
    return None


def tests_of(side, args):
    """{test name: test file} of a side, for the files named or for tests/*.dsp."""
    if args.dsp:
        files = [f for f in (resolve(a, side) for a in args.dsp) if f]
    else:
        files = cc.default_dsp_files(side)
    found = {}
    for path, name in cc.test_specs(files):
        if name in found and found[name] != path:
            sys.exit("check_identical: the test %s is defined twice on the %s side (%s, %s)"
                     % (name, side.label, found[name], path))
        found[name] = path
    if args.filter:
        found = {n: p for n, p in found.items() if re.search(args.filter, n)}
    return found


def stripped(code):
    """The code without what names the compiler, the libraries and their versions."""
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    lines = [line.rstrip() for line in code.split("\n") if "->declare(\"" not in line]
    return "\n".join(line for line in lines if line)


def command(compiler, exe, precision, side, name, src):
    """The command that compiles the test `name` of `src` against one side."""
    dx7 = os.path.join(side.lib_dir, "dx7")
    if compiler == "faust-rs":
        return [exe, "-lang", "cpp", "--" + precision, "-I", side.lib_dir, "-I", dx7,
                "--process-name", name, src]
    return [exe, "-" + precision, "-t", "0", "-I", side.lib_dir, "-I", dx7, "-pn", name, src]


def compile_test(job):
    """Compile one test against one side; return (code or None, seconds, error)."""
    compiler, exe, precision, side, name, dsp, timeout = job
    out_dir = os.path.join(side.build_dir, "%s-%s" % (compiler, precision))
    os.makedirs(out_dir, exist_ok=True)
    # As in check_cpu.py, the test file is copied aside: the only libraries in
    # sight are then those of the side, since the compilers look in the
    # directory of the file, in the current one (lib_dir below) and in the -I
    # directories. The copy bears the name of the test, so that the outer box
    # of the interface, labelled by the file, is the same on both sides when
    # a test moved to another file.
    src = os.path.join(out_dir, name + ".dsp")
    cpp = os.path.join(out_dir, name + ".cpp")
    shutil.copyfile(dsp, src)
    if os.path.exists(cpp):
        os.remove(cpp)
    cmd = command(compiler, exe, precision, side, name, src)
    start = time.perf_counter()
    try:
        r = subprocess.run(cmd, cwd=side.lib_dir, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, time.perf_counter() - start, "no code after %d s" % timeout
    spent = time.perf_counter() - start
    if r.returncode != 0 or not r.stdout.strip():
        return None, spent, (r.stderr.strip().splitlines() or ["no output"])[-1][:160]
    code = stripped(r.stdout)
    with open(cpp, "w") as f:
        f.write(code + "\n")
    return code, spent, ""


def renumbered(code):
    """The code with its generated names numbered in the order compute() meets them.

    Returns (compute() and what follows, the other lines sorted, the calls
    that build the interface in their order), or None without a compute().
    The lines before compute() declare and initialize: each name is assigned
    once there, so that their order says nothing. Two codes with the same
    three parts compute the same thing and show the same interface.
    """
    at = code.find("compute(")
    if at < 0:
        return None
    head, body = code[:at], code[at:]
    names, count = {}, {}

    def name(m):
        key = m.group(0)
        if key not in names:
            count[m.group(1)] = count.get(m.group(1), 0) + 1
            names[key] = "%s#%d" % (m.group(1), count[m.group(1)])
        return names[key]

    body = GENERATED.sub(name, body)
    head = GENERATED.sub(name, head).split("\n")
    return body, sorted(head), [line for line in head if INTERFACE.search(line)]


def verdict(base, new):
    if base == new:
        return "identical"
    a = renumbered(base)
    return "renumbered" if a is not None and a == renumbered(new) else "different"


def run(jobs, workers, work=compile_test, what="compilations"):
    """Run the jobs in parallel, with a line of progress every 30 s."""
    done, last = {}, time.time()
    with cf.ThreadPoolExecutor(workers) as pool:
        futures = {pool.submit(work, job): key for key, job in jobs.items()}
        for n, future in enumerate(cf.as_completed(futures), 1):
            done[futures[future]] = future.result()
            if time.time() - last > 30:
                say("%d of %d %s" % (n, len(futures), what))
                last = time.time()
    return done


def load_harness():
    """Load what --outputs alone needs: numpy and check_precision.py, for its
    harness and the reader of its renders."""
    global np, cp
    try:
        import numpy
        import check_precision
    except ImportError as e:
        sys.exit("check_identical: --outputs needs numpy (%s)" % e)
    np, cp = numpy, check_precision


def render_test(job, cxx):
    """Build one test on one side with the harness of check_precision.py and
    render it; return (samples, "") or (None, error).

    The test file is the copy compile_test left and the command is the same,
    plus the harness: the libraries in sight are those of the side. The
    harness is that of the working tree on both sides, an extracted revision
    holding libraries and tests only.
    """
    compiler, exe, precision, side, name, _, timeout = job
    out_dir = os.path.join(side.build_dir, "%s-%s" % (compiler, precision))
    stem = os.path.join(out_dir, name + ".render")
    for old in (stem, stem + ".cpp"):
        if os.path.exists(old):
            os.remove(old)
    cmd = command(compiler, exe, precision, side, name, os.path.join(out_dir, name + ".dsp"))
    try:
        r = subprocess.run(cmd + ["-a", cp.ARCH, "-o", stem + ".cpp"], cwd=side.lib_dir,
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            return None, "%s: %s" % (compiler, (r.stderr.strip().splitlines() or ["?"])[-1][:120])
        r = subprocess.run([cxx, *OUTPUT_CXX_OPTIONS, stem + ".cpp", "-o", stem],
                           capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            return None, "c++: %s" % (r.stderr.strip().splitlines() or ["no message"])[0][:120]
        frames = int(OUTPUT_SECONDS * OUTPUT_RATE)
        return cp.render(stem, OUTPUT_RATE, frames, stem + ".bin"), ""
    except subprocess.TimeoutExpired:
        return None, "no output in the time allowed"
    except (RuntimeError, OSError) as e:
        return None, str(e)[:120]


def output_gap(pair, cxx):
    """Render the two codes of a test, the base then the new one, and say what
    separates their outputs: (text, "same" | "moved" | "not measured")."""
    (b, error_b), (n, error_n) = render_test(pair[0], cxx), render_test(pair[1], cxx)
    if b is None or n is None:
        side = "both sides" if b is None and n is None else "base" if b is None else "new"
        return "not measured (%s: %s)" % (side, error_b or error_n), "not measured"
    if b.shape != n.shape:
        return "%d channels before, %d after" % (b.shape[1], n.shape[1]), "moved"
    if np.array_equal(b, n, equal_nan=True):
        return ("the same" if b.shape[1] else "no channel on either side"), "same"
    finite_b, finite_n = bool(np.isfinite(b).all()), bool(np.isfinite(n).all())
    if not (finite_b and finite_n):
        side = "both sides" if not (finite_b or finite_n) else "the new side" if finite_b else "the base"
        return "not finite on %s, and not the same" % side, "moved"
    # samples near the largest finite number (ma.MAX) overflow in a difference
    with np.errstate(over="ignore", invalid="ignore"):
        gap = np.abs(n - b)
    worst, peak = float(gap.max()), float(np.abs(b).max())
    first = int(np.flatnonzero(gap.max(axis=1))[0])
    of_peak = "%.2g of the peak" % (worst / peak) if peak > 1e-12 else "the base being silent"
    return "max |new - base| %.2g, %s, from frame %d" % (worst, of_peak, first), "moved"


def output_gaps(jobs, keys, base, new, args):
    """The output gap of every (compiler, precision, test) of `keys`, a pair
    of codes that differ: {key: (text, "same" | "moved" | "not measured")}."""
    if not keys:
        return {}
    say("%d pairs of codes differ: rendered %g s at %d Hz on both sides"
        % (len(keys), OUTPUT_SECONDS, OUTPUT_RATE))
    pairs = {(compiler, precision, name): (jobs[(compiler, precision, base.label, name)],
                                           jobs[(compiler, precision, new.label, name)])
             for compiler, precision, name in keys}
    return run(pairs, args.jobs, lambda pair: output_gap(pair, args.cxx), "pairs rendered")


def moved(t_base, t_new, ratio):
    """True when two compilation times differ by the ratio and by TIME_FLOOR."""
    lo, hi = sorted((t_base, t_new))
    return ratio > 0 and hi - lo >= TIME_FLOOR and hi >= ratio * lo


def time_line(name, t_base, t_new):
    """One line for a test whose compilation time moved."""
    lo, hi = sorted((t_base, t_new))
    return "compilation time: %s %.2f s base, %.2f s new, %.3g times %s" % (
        name, t_base, t_new, hi / max(lo, 1e-3), "longer" if t_new > t_base else "shorter")


def times_alone(jobs, done, base, new, ratio):
    """The compilation times that differ between the sides, measured again.

    A test whose two times, taken in the parallel run, differ by the ratio is
    compiled twice more on each side, one compilation at a time and the sides
    in turn; each side keeps its least time. Returns {(compiler, precision,
    test): (base, new)} for the tests whose times still differ.
    """
    suspects = []
    for (compiler, precision, label, name), (code, spent, _) in done.items():
        other = done[(compiler, precision, new.label, name)]
        if label == base.label and code is not None and other[0] is not None \
                and moved(spent, other[1], ratio):
            suspects.append((compiler, precision, name))
    if suspects:
        say("%d compilation times differ between the sides: measured again, one at a time"
            % len(suspects))
    confirmed = {}
    for compiler, precision, name in sorted(suspects):
        least = {}
        for order in ((base, new), (new, base)):
            for side in order:
                code, spent, _ = compile_test(jobs[(compiler, precision, side.label, name)])
                if code is not None:
                    least[side.label] = min(spent, least.get(side.label, spent))
        if len(least) == 2 and moved(least[base.label], least[new.label], ratio):
            confirmed[(compiler, precision, name)] = (least[base.label], least[new.label])
    return confirmed


def filter_of(names):
    """The regex that selects these tests, and no other, with -k.

    The other checks keep a test when re.search finds the regex in its name.
    A name is made of word characters, so \\b at both ends selects whole
    names: lowpass_test does not select resonlp_lowpass_test. The usual ^ and
    $ are avoided: make expands the $ of a variable such as PRECISION_ARGS.
    Without a name, the regex matches no test: an empty one would select all.
    """
    return r"\b(%s)\b" % "|".join(sorted(names)) if names else "(?!)"


def write_different(build_dir, names):
    """Write the names of the tests whose code differs, one per line, and
    their -k filter. Returns the two paths, relative to the current directory."""
    listed = os.path.join(build_dir, "different.txt")
    as_filter = os.path.join(build_dir, "different.filter")
    with open(listed, "w") as f:
        f.write("".join(name + "\n" for name in sorted(names)))
    with open(as_filter, "w") as f:
        f.write(filter_of(names) + "\n")
    return os.path.relpath(listed), os.path.relpath(as_filter)


def compare(base, new, args, compilers, expected=(), names=True):
    """Compile the tests of both sides and print one block per compiler and
    precision, with the tests that differ or fail unless `names` is false.
    Returns (differences and failures, codes compared, the least number of
    true differences over the blocks, the tests whose code differs in one
    block at least)."""
    tb, tn = tests_of(base, args), tests_of(new, args)
    both = sorted(set(tb) & set(tn))
    for label, only in (("base", sorted(set(tb) - set(tn))), ("new", sorted(set(tn) - set(tb)))):
        if only:
            say("on the %s side only, not compared (%d): %s" % (label, len(only), " ".join(only)))
    unknown = sorted(set(expected) - set(both))
    if unknown:
        sys.exit("check_identical: --expect-different names tests that are not compared: "
                 + " ".join(unknown))
    jobs = {}
    for compiler, exe in compilers:
        for precision in PRECISIONS:
            for name in both:
                for side, where in ((base, tb), (new, tn)):
                    jobs[(compiler, precision, side.label, name)] = (
                        compiler, exe, precision, side, name, where[name], args.timeout)
    say("%d tests on both sides, %d compilations, %d at a time" % (len(both), len(jobs), args.jobs))
    done = run(jobs, args.jobs)
    alone = times_alone(jobs, done, base, new, args.time_ratio) if names else {}
    verdicts = {}
    for compiler, precision, label, name in jobs:
        if label != base.label:
            continue
        cb = done[(compiler, precision, base.label, name)][0]
        cn = done[(compiler, precision, new.label, name)][0]
        if cb is not None and cn is not None:
            verdicts[(compiler, precision, name)] = verdict(cb, cn)
    gaps = {}
    if args.outputs and names:
        gaps = output_gaps(jobs, [k for k, v in verdicts.items() if v == "different"], base, new, args)
    bad = compared = 0
    least = None
    reached = set()
    for compiler, _ in compilers:
        for precision in PRECISIONS:
            counts = {"identical": 0, "renumbered": 0, "different": 0, "failed": 0}
            lines, renamed, t_base, t_new, true_differences = [], [], 0.0, 0.0, 0
            outputs = {"moved": 0, "same": 0, "not measured": 0}
            for name in both:
                cb, sb, eb = done[(compiler, precision, base.label, name)]
                cn, sn, en = done[(compiler, precision, new.label, name)]
                if cb is None or cn is None:
                    counts["failed"] += 1
                    side = "both sides" if cb is None and cn is None else "base" if cb is None else "new"
                    lines.append("FAILED: %s (%s: %s)" % (name, side, eb or en))
                    continue
                t_base += sb
                t_new += sn
                v = verdicts[(compiler, precision, name)]
                counts[v] += 1
                if v == "different":
                    true_differences += 1
                    reached.add(name)
                    n = sum(1 for d in difflib.unified_diff(cb.split("\n"), cn.split("\n"), lineterm="", n=0)
                            if d[:1] in "+-" and d[:3] not in ("+++", "---"))
                    where = os.path.join("%s-%s" % (compiler, precision), name + ".cpp")
                    told = ""
                    if (compiler, precision, name) in gaps:
                        text, kind = gaps[(compiler, precision, name)]
                        outputs[kind] += 1
                        told = ", output: " + text
                    if name in expected:
                        lines.append("different, as expected: %s (%d lines)%s" % (name, n, told))
                    else:
                        lines.append("DIFFERENT: %s (%d lines)%s: diff %s %s" % (
                            name, n, told, os.path.relpath(os.path.join(base.build_dir, where)),
                            os.path.relpath(os.path.join(new.build_dir, where))))
                        bad += 1
                elif name in expected:
                    lines.append("NOT REACHED: %s (expected to differ, %s)" % (name, v))
                    bad += 1
                elif v == "renumbered":
                    renamed.append(name)
            bad += counts["failed"]
            n = sum(counts.values()) - counts["failed"]
            compared += n
            least = true_differences if least is None else min(least, true_differences)
            print("   %-8s -%-6s  compared %4d  identical %4d  renumbered %4d  different %4d  failed %4d"
                  "   compilation %.1f s base, %.1f s new" % (
                      compiler, precision, n, counts["identical"], counts["renumbered"],
                      counts["different"], counts["failed"], t_base, t_new))
            if sum(outputs.values()):
                print("      outputs (%d pairs rendered): %d moved, %d the same%s" % (
                    sum(outputs.values()), outputs["moved"], outputs["same"],
                    ", %d NOT MEASURED" % outputs["not measured"] if outputs["not measured"] else ""))
            if renamed and names:
                print("      renumbered: " + " ".join(renamed))
            for line in lines if names else ():
                print("      " + line)
            timed = [(t[1] - t[0], k[2], t) for k, t in alone.items() if k[:2] == (compiler, precision)]
            for _, name, (alone_base, alone_new) in sorted(timed, reverse=True):
                print("      " + time_line(name, alone_base, alone_new))
    return bad, compared, least or 0, reached


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("dsp", nargs="*", help="test files (default: tests/*.dsp of each side)")
    p.add_argument("--base", metavar="REV", required=True,
                   help="the revision of the libraries to compare with (origin/master, HEAD~1...)")
    p.add_argument("--new", metavar="REV", help="compare REV instead of the working tree")
    p.add_argument("-k", "--filter", help="regex on test names")
    p.add_argument("--rs", action="store_true", help="compile with faust-rs as well")
    p.add_argument("--expect-different", metavar="TESTS", action="append", default=[],
                   help="tests whose code is meant to change, comma-separated; may be repeated")
    p.add_argument("--selftest", action="store_true",
                   help="compare the base with an altered copy of itself: the difference must be seen")
    p.add_argument("--time-ratio", type=float, default=1.5, metavar="R",
                   help="list a test whose compilation takes R times longer or shorter on the new "
                        "side, by %g s at least (default: %%(default)s; 0: none)" % TIME_FLOOR)
    p.add_argument("--outputs", action="store_true",
                   help="render the codes that differ and say what separates their outputs "
                        "(%g s at %d Hz; needs numpy and a C++ compiler)" % (OUTPUT_SECONDS, OUTPUT_RATE))
    p.add_argument("--cxx", default=os.environ.get("CXX", "c++"),
                   help="C++ compiler, for --outputs (default: $CXX, else c++)")
    p.add_argument("--faust", default=os.environ.get("FAUST", "faust"),
                   help="Faust compiler (default: $FAUST, else faust)")
    p.add_argument("--faust-rs", default=os.environ.get("FAUST_RS", "faust-rs"),
                   help="faust-rs compiler, for --rs (default: $FAUST_RS, else faust-rs)")
    p.add_argument("-j", "--jobs", type=int, default=os.cpu_count(),
                   help="parallel compilations (default: %(default)s)")
    p.add_argument("--timeout", type=int, default=1800,
                   help="seconds allowed to one compilation (default: %(default)s)")
    p.add_argument("--build-dir", default=os.path.join(ROOT, "tests", "build-identical"),
                   help="generated codes and extracted revisions (default: tests/build-identical)")
    args = p.parse_args()
    if args.selftest and (args.new or args.expect_different or args.outputs):
        p.error("--selftest goes with --base only")
    if args.outputs:
        load_harness()
        if not shutil.which(args.cxx):
            sys.exit("check_identical: %s not found" % args.cxx)
    compilers = [("faust", args.faust)] + ([("faust-rs", args.faust_rs)] if args.rs else [])
    for _, exe in compilers:
        if not shutil.which(exe):
            sys.exit("check_identical: %s not found" % exe)
    build_dir = os.path.abspath(args.build_dir)
    os.makedirs(build_dir, exist_ok=True)

    base = cc.Side("base", args.base, build_dir)
    if args.selftest:
        new = altered_copy(base, build_dir)
        new.build_dir = os.path.join(build_dir, "selftest")
    elif args.new:
        new = cc.Side("new", args.new, build_dir)
    else:
        new = working_tree()
        new.build_dir = os.path.join(build_dir, "work")
        # a pathspec's * crosses the directories: keep the files of tests/ itself
        untracked = [f for f in cc.git("ls-files", "--others", "--exclude-standard", "--",
                                       "tests/*.dsp").split("\n") if f.count("/") == 1]
        if untracked and not args.dsp:
            say("untracked test files, not compared unless named: " + " ".join(untracked))
    for arg in args.dsp:
        if not resolve(arg, base) and not resolve(arg, new):
            sys.exit("check_identical: %s is a test file of neither side" % arg)

    say("base: " + base.desc)
    say("new: " + new.desc)
    say("faust: %s (%s)" % (shutil.which(args.faust), version_of(args.faust, 2)))
    if args.rs:
        say("faust-rs: %s (%s)" % (shutil.which(args.faust_rs), version_of(args.faust_rs, 1)))
    if platform.system() == "Darwin":
        cpu = cc.first_line(["sysctl", "-n", "machdep.cpu.brand_string"])
    else:
        cpu = platform.processor() or platform.machine()
    say("machine: %s, %s %s" % (cpu, platform.system(), platform.release()))
    say("options: faust -single|-double -t 0 -I LIBRARIES -I LIBRARIES/dx7 -pn TEST"
        + ("; faust-rs -lang cpp --single|--double -I LIBRARIES -I LIBRARIES/dx7 --process-name TEST"
           if args.rs else ""))

    if args.outputs:
        say("outputs: %s (%s) %s, %s, %g s at %d Hz" % (
            shutil.which(args.cxx), version_of(args.cxx, 1), " ".join(OUTPUT_CXX_OPTIONS),
            os.path.relpath(cp.ARCH, ROOT), OUTPUT_SECONDS, OUTPUT_RATE))

    expected = set(n for value in args.expect_different for n in value.split(",") if n)
    bad, compared, least, reached = compare(base, new, args, compilers, expected,
                                            names=not args.selftest)
    if not compared:
        sys.exit("check_identical: no code was compared")
    if args.selftest:
        if not least:
            sys.exit("check_identical --selftest: THE ALTERATION IS NOT SEEN by a compiler or in a "
                     "precision: name test files that use the sample rate or pi")
        say("selftest: the alteration is seen with every compiler and in every precision")
        return 0
    listed, as_filter = write_different(build_dir, reached)
    if reached:
        say('%d tests have a different code: %s; for another check: -k "$(cat %s)"'
            % (len(reached), listed, as_filter))
    if bad:
        say("%d DIFFERENCES OR FAILURES over %d codes compared" % (bad, compared))
        return 1
    say("the %d codes compared are identical or renumbered%s" % (
        compared, ", the %d tests expected to differ apart" % len(expected) if expected else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
