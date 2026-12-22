#!/usr/bin/env python3
"""Documentation quality gate.

Aggregates the repository's documentation checks and fails on any
regression, without requiring the historical debt to be paid first:

  1. undocumented symbols and Usage-less blocks (scripts/audit2.py) are
     compared against the committed baseline tests/doc-baseline.json:
     a symbol missing documentation is an error unless it was already
     missing when the baseline was recorded;
  2. blocks containing only a #### Test section must not exist at all
     (that class of defect was fully repaired);
  3. doc/docs/standardFunctions.md must match the source markers
     (scripts/build_standard_functions.py --check);
  4. license declarations must be canonical SPDX identifiers
     (scripts/normalize_licenses.py --check);
  5. the LLM-facing JSON export (scripts/build_faust_doc_index.py) must
     still parse every documented symbol: its symbol count may only grow
     against the recorded baseline (a drop means the doc-block format
     drifted away from what the exporter understands);
  6. the #### Usage sections of the libraries changed since HEAD must
     compile, with the arity of the call and the parameters of their
     Where: section (scripts/check_usage.py --changed, against
     tests/usage-baseline.json); skipped when faust is not installed;
  7. when a library or a test file differs from HEAD, every test still
     compiles for WebAssembly, beyond the debt of
     tests/backend-baseline.json (scripts/check_backends.py --changed
     --lang wasm, about 15 s); skipped when faust is not installed;
  8. when a library, a test file or tests/weak-baseline.json differs from
     HEAD, no reference of tests/reference/ is weak (silent, below the
     tolerance of make check, constant, settled before the second half,
     inputs unused) beyond tests/weak-baseline.json (scripts/check_weak.py
     --changed --skip-missing, 3 s, 15 s after a library change); a test
     without reference is not checked (make reference); skipped when faust,
     numpy or faustcheck (python3 -m pip install faustcheck) is not
     installed, or there is no reference;
  9. when a library, tests/lean/, formalisation/ or the generator differs
     from HEAD, the verdicts of the Lean certification still are those of
     tests/lean/certified.lean (scripts/check_certify.py --changed, about
     10 s); skipped when lean 4.31 or faust-rs is not installed;
 10. the sections of doc/docs/contributing.md that other documents name
     exist: every *Section* in italics in AGENTS.md, every
     "contributing.md`, section *Section*" in scripts/README.md, and every
     [link](#anchor) inside contributing.md itself. A renamed section
     otherwise leaves the references to it pointing nowhere;
 11. `import("all.lib"); process = _;` compiles. all.lib imports the
     libraries into one namespace, where a name that two of them define
     differently is refused, used or not: every program that imports
     all.lib then fails; skipped when faust is not installed;
 12. a test name is defined once in tests/*.dsp, letter case ignored. The
     Makefile finds a test's file by its name and takes the first one: the
     other definition is never compiled, and its reference is the first
     one's. Two names that differ by case share one .ref file on a
     case-insensitive filesystem.

Checks 7 and 8 read the test files that git tracks: the working tree holds
scratch files next to the tests. A new tests/xx_tests.dsp is therefore not
examined before `git add`. The untracked tests/*.dsp are named in a note, on
success as on failure, so that a file left out is not taken for a file that
passed; a scratch file kept there is silenced by .git/info/exclude. Check 12
reads every file of tests/, as the Makefile does.

Usage:
    scripts/check_doc.py                    # verify, exit 1 on regression
    scripts/check_doc.py --update-baseline  # record the current debt as accepted

Run it before committing library changes; `make check-doc` is an alias.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BASELINE = "tests/doc-baseline.json"
PYTHON = sys.executable or "python3"


def run_audit():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        path = tmp.name
    try:
        subprocess.check_output([PYTHON, "scripts/audit2.py", path],
                                stderr=subprocess.STDOUT)
        with open(path) as f:
            return json.load(f)
    finally:
        os.unlink(path)


def doc_index_symbol_count():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        path = tmp.name
    try:
        out = subprocess.check_output(
            [PYTHON, "scripts/build_faust_doc_index.py",
             "--repo-root", ".", "--output", path],
            stderr=subprocess.DEVNULL, text=True)
        return int(json.loads(out.splitlines()[-1])["symbolsCount"])
    finally:
        os.unlink(path)


def current_debt(audit):
    return {
        lib: {
            "undocumented": sorted(entry.get("undocumented", [])),
            "no_usage": sorted(entry.get("no_usage", [])),
        }
        for lib, entry in sorted(audit.items())
        if entry.get("undocumented") or entry.get("no_usage")
    }


CONTRIBUTING = "doc/docs/contributing.md"


def _slug(title):
    """The anchor mkdocs gives a heading (toc's default slugify)."""
    s = re.sub(r"[^\w\s-]", "", title).strip().lower()
    return re.sub(r"[-\s]+", "-", s)


def section_reference_errors():
    """Check 10: the sections of contributing.md named elsewhere exist."""
    try:
        text = open(CONTRIBUTING).read()
    except OSError:
        return ["%s is missing" % CONTRIBUTING]
    titles = [m.group(1).strip() for m in
              re.finditer(r"^#{1,6}\s+(.+?)\s*#*$", text, re.M)]

    def known(name):
        # A section may be named without the parenthesis of its title:
        # *Formal certification* for "Formal certification (experimental, ...)".
        return any(t == name or t.startswith(name + " (") for t in titles)

    def italics(chunk):
        # Code is no prose: `tests/*.dsp` holds two asterisks, not italics.
        chunk = re.sub(r"```.*?```", "", chunk, flags=re.S)
        chunk = re.sub(r"`[^`]*`", "", chunk)
        return [" ".join(m.group(1).split())
                for m in re.finditer(r"(?<![*\w])\*([^*\s][^*]*?)\*(?![*\w])", chunk)]

    errors = []
    refs = []
    if os.path.exists("AGENTS.md"):
        refs += [("AGENTS.md", n) for n in italics(open("AGENTS.md").read())]
    readme = "scripts/README.md"
    if os.path.exists(readme):
        for m in re.finditer(r"contributing\.md`?,\s+sections?\s+((?:\*[^*]+\*"
                             r"(?:,\s*|\s+and\s+)?)+)", open(readme).read()):
            refs += [(readme, n) for n in italics(m.group(1))]
    for where, name in refs:
        if not known(name):
            errors.append("%s names the section *%s*, which %s does not have"
                          % (where, name, CONTRIBUTING))
    slugs = {_slug(t) for t in titles}
    for m in re.finditer(r"\]\(#([^)\s]+)\)", text):
        if m.group(1) not in slugs:
            line = text.count("\n", 0, m.start()) + 1
            errors.append("%s:%d links to #%s, which is no heading of the page"
                          % (CONTRIBUTING, line, m.group(1)))
    return errors


def all_lib_errors():
    """What faust says of a program that imports all.lib and uses nothing.

    The program is written outside the checkout and the libraries are looked
    up from its root (the current directory, and -I): those read are the ones
    of the working tree, not the ones installed with faust.
    """
    with tempfile.TemporaryDirectory() as tmp:
        dsp = os.path.join(tmp, "all_lib.dsp")
        with open(dsp, "w") as f:
            f.write('import("all.lib");\nprocess = _;\n')
        r = subprocess.run(["faust", "-I", ROOT, "-I", os.path.join(ROOT, "dx7"),
                            dsp, "-o", os.devnull], capture_output=True, text=True)
    if r.returncode == 0:
        return []
    said = r.stderr.strip().splitlines() or ["faust gave no message"]
    return ['import("all.lib") fails: %s' % said[-1]]


def test_name_errors():
    """The test names that tests/*.dsp define more than once, case ignored.

    The tests are listed as the Makefile lists them: scripts/extract_tests.sh
    on every .dsp file of tests/, tracked or not, since `make reference` and
    `make check` build their list of tests from all of them.
    """
    files = sorted(glob.glob("tests/*.dsp"))
    r = subprocess.run(["scripts/extract_tests.sh"] + files, capture_output=True, text=True)
    if r.returncode != 0:
        return ["scripts/extract_tests.sh fails: %s"
                % (r.stderr.strip().splitlines() or ["no message"])[-1]]
    defined = {}
    for line in r.stdout.splitlines():
        path, name = line.rsplit(":", 1)
        defined.setdefault(name.lower(), []).append((name, path))
    errors = []
    for key in sorted(defined):
        if len(defined[key]) > 1:
            errors.append("test name defined %d times: %s" % (
                len(defined[key]), ", ".join("%s in %s" % d for d in defined[key])))
    return errors


def untracked_tests():
    """The files of tests/ that git neither tracks nor ignores."""
    out = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--",
                          "tests/*.dsp"], capture_output=True, text=True).stdout
    # a pathspec's * crosses the directories: keep the files of tests/ itself
    return [f for f in out.splitlines() if f.count("/") == 1]


def weak_missing(stderr):
    """What check_weak.py lacked to start, from its error output, or None.

    The first two are the messages of scripts/checkout.py. Any other error
    is one of the check, to report.
    """
    m = re.match(r"faustcheck is not installed|faustcheck \S+ is too old", stderr)
    if m:
        return m.group(0)
    if stderr.rstrip().endswith("No module named 'numpy'"):
        return "numpy is not installed"
    return None


def main():
    update = "--update-baseline" in sys.argv
    audit = run_audit()
    debt = current_debt(audit)
    n_index = doc_index_symbol_count()
    debt["_doc_index"] = {"symbols": n_index}

    if update:
        with open(BASELINE, "w") as f:
            json.dump(debt, f, indent=1, sort_keys=True)
            f.write("\n")
        n_undoc = sum(len(v["undocumented"]) for k, v in debt.items()
                      if not k.startswith("_"))
        n_nousage = sum(len(v["no_usage"]) for k, v in debt.items()
                        if not k.startswith("_"))
        print("Wrote %s (%d undocumented symbols, %d Usage-less blocks,"
              " %d exported symbols)." % (BASELINE, n_undoc, n_nousage, n_index))
        return

    errors = []

    # 1. no new undocumented symbols or Usage-less blocks
    if os.path.exists(BASELINE):
        with open(BASELINE) as f:
            baseline = json.load(f)
    else:
        errors.append("%s is missing; run scripts/check_doc.py --update-baseline"
                      % BASELINE)
        baseline = {}
    floor = baseline.get("_doc_index", {}).get("symbols")
    if floor is not None and n_index < floor:
        errors.append("JSON doc export dropped from %d to %d symbols; the"
                      " exporter no longer parses part of the documentation"
                      % (floor, n_index))

    for lib, entry in debt.items():
        if lib.startswith("_"):
            continue
        for kind, label in (("undocumented", "undocumented symbol"),
                            ("no_usage", "block without #### Usage")):
            accepted = set(baseline.get(lib, {}).get(kind, []))
            for name in entry[kind]:
                if name not in accepted:
                    errors.append("%s: new %s '%s'" % (lib, label, name))

    # 2. test-only blocks: fully repaired, none may come back
    for lib, entry in sorted(audit.items()):
        for name in entry.get("test_only", []):
            errors.append("%s: block for '%s' contains only a #### Test section"
                          % (lib, name))

    # 3. standardFunctions.md in sync with the source markers
    r = subprocess.run([PYTHON, "scripts/build_standard_functions.py", "--check"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        errors.append((r.stderr.strip() or r.stdout.strip()
                       or "standardFunctions.md is out of date"))

    # 4. canonical license declarations
    r = subprocess.run([PYTHON, "scripts/normalize_licenses.py", "--check"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        for line in (r.stdout.strip() or r.stderr.strip()).splitlines():
            errors.append(line)

    # 6. the Usage sections of the changed libraries compile
    usage_note, usage_errors = "", []
    if shutil.which("faust"):
        r = subprocess.run([PYTHON, "scripts/check_usage.py", "--changed"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            usage_errors = [line for line in r.stdout.strip().splitlines()
                            if line.startswith("check_usage: ")
                            and not line.startswith("check_usage: FAILED")]
            if r.stderr.strip():
                usage_errors.append(r.stderr.strip())
    else:
        usage_note = " Usage sections not compiled: faust not found."

    # 7. the tests still compile for WebAssembly
    if shutil.which("faust"):
        r = subprocess.run([PYTHON, "scripts/check_backends.py", "--changed", "--lang", "wasm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            usage_errors += [line for line in r.stdout.strip().splitlines()
                             if line.startswith("check_backends: ")
                             and not line.startswith("check_backends: FAILED")]
            if r.stderr.strip():
                usage_errors.append(r.stderr.strip())

    # 8. the references are not weak
    if shutil.which("faust"):
        r = subprocess.run([PYTHON, "scripts/check_weak.py", "--changed", "--skip-missing"],
                           capture_output=True, text=True)
        missing = weak_missing(r.stderr) if r.returncode != 0 else None
        if missing:
            usage_note += (" References not read: %s (python3 -m pip install -U faustcheck)."
                           % missing)
        elif r.returncode != 0:
            usage_errors += [line for line in r.stdout.strip().splitlines()
                             if line.startswith("[weak] ") and not line.startswith(
                                 ("[weak] FAILED", "[weak] note", "[weak] skipped"))
                             and "tests, tolerance" not in line]
            if r.stderr.strip():
                usage_errors.append(r.stderr.strip())

    # 9. the certified verdicts have not moved
    r = subprocess.run([PYTHON, "scripts/check_certify.py", "--changed"],
                       capture_output=True, text=True)
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0:
        usage_errors += [line for line in lines if line.startswith("[certify] ")
                         and not line.startswith("[certify] FAILED")]
        if r.stderr.strip():
            usage_errors.append(r.stderr.strip())
    elif any(line.startswith("[certify] not run") for line in lines):
        usage_note += " Verdicts not certified: lean 4.31 or faust-rs not found."
    elif any(line.startswith("[certify] note") for line in lines):
        usage_note += " Certified terms changed, not their verdicts: make certify-reference."

    # 10. the sections of contributing.md that other documents name exist
    ref_errors = section_reference_errors()

    # 11. the libraries still import into one namespace
    import_errors = all_lib_errors() if shutil.which("faust") else []

    # 12. one definition per test name
    name_errors = test_name_errors()

    # what checks 7 and 8 did not read (check 12 reads every file)
    left_out = untracked_tests()
    if left_out:
        print("check_doc: note: untracked test files, read for their test names only: %s"
              " (git add them first; a scratch file goes in .git/info/exclude)."
              % " ".join(left_out))

    if errors or usage_errors or ref_errors or import_errors or name_errors:
        problems = errors + usage_errors + ref_errors + import_errors + name_errors
        for e in problems:
            print("check_doc: %s" % e)
        print("check_doc: FAILED (%d problem(s))." % len(problems))
        if ref_errors:
            print("A section of %s was renamed or removed: update the references"
                  " to it (AGENTS.md, scripts/README.md, the page's own links), or"
                  " give the section back its name." % CONTRIBUTING)
        if import_errors:
            print("all.lib imports the libraries into one namespace: give the new"
                  " symbol a name that no library imported there defines, or keep its"
                  " library out of all.lib (%s, Library Import)." % CONTRIBUTING)
        if name_errors:
            print("A test is compiled from the first file that defines its name, and"
                  " checked against tests/reference/<name>.ref: rename the newer test,"
                  " with the short name of its library in front when the natural name"
                  " is taken (%s, New Functions)." % CONTRIBUTING)
        if errors:
            print("If a reported symbol is deliberate accepted debt, rerun with"
                  " --update-baseline and commit %s." % BASELINE)
        if usage_errors:
            print("A failing Usage is fixed in the Usage (or in the Test section that"
                  " gives its parameters values); scripts/check_usage.py --symbol"
                  " xx.name prints the program it compiles. A test that no longer"
                  " compiles for WebAssembly calls a foreign function the web rejects:"
                  " see doc/docs/contributing.md, Backends and foreign functions. A weak test"
                  " ([weak]) is made to check something (doc/docs/contributing.md,"
                  " Testing the library), or accepted with its reason in"
                  " tests/weak-baseline.json. A moved verdict ([certify]) is a property"
                  " the graph no longer shows: teach the prelude the new form if a"
                  " correctness argument holds, or accept the refusal, then"
                  " make certify-reference (doc/docs/contributing.md, Formal"
                  " certification).")
        sys.exit(1)
    n_undoc = sum(len(v["undocumented"]) for k, v in debt.items()
                  if not k.startswith("_"))
    print("check_doc: OK (accepted debt: %d undocumented symbols, no new gaps,"
          " %d exported symbols).%s" % (n_undoc, n_index, usage_note))


if __name__ == "__main__":
    main()
