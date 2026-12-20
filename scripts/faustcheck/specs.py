"""What there is to check: the tests of tests/*.dsp, the symbols of the JSON export."""

import glob
import json
import os
import re
import subprocess

from . import ROOT

# A test is a top-level definition named *_test (as for scripts/extract_tests.sh).
TEST_RE = re.compile(r"^\s*([A-Za-z0-9_]+_test)\s*=", re.M)


def test_specs(dsp_files):
    """The (file, test name) of every *_test of DSP_FILES, in file order."""
    specs = []
    for path in dsp_files:
        with open(path) as f:
            for name in TEST_RE.findall(f.read()):
                specs.append((path, name))
    return specs


def default_dsp_files():
    """The tracked tests/*.dsp (all of tests/*.dsp outside a git checkout), sorted."""
    try:
        out = subprocess.run(["git", "ls-files", "tests/*.dsp"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        files = [os.path.join(ROOT, p) for p in out.split() if p.count("/") == 1]
    except (OSError, subprocess.CalledProcessError):
        files = glob.glob(os.path.join(ROOT, "tests", "*.dsp"))
    return sorted(files)


def select(dsp_files, pattern=None):
    """The tests of DSP_FILES (default: the tracked tests/*.dsp) whose name matches
    the regex PATTERN (-k), searched anywhere in the name."""
    specs = test_specs([os.path.abspath(f) for f in dsp_files] or default_dsp_files())
    if pattern:
        specs = [s for s in specs if re.search(pattern, s[1])]
    return specs


def export_symbols(export, module):
    """The symbols of MODULE (`filters`, `oscillators`...) in the split export EXPORT
    (`make doc-index-split`, tests/faust-doc by default)."""
    with open(os.path.join(export, "modules", f"{module}.json")) as f:
        return json.load(f)["symbols"]


def test_values(sym):
    """The values the `#### Test` section of a symbol gives its parameters, the
    assumed ones first (the export's io.assumedValues, then io.parameterValues)."""
    io = sym.get("io") or {}
    return {**(io.get("assumedValues") or {}), **(io.get("parameterValues") or {})}
