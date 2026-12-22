"""This checkout, configured for faustcheck: the scripts import it before faustcheck.

faustcheck, the package the check scripts share (baselines, runner, test
list, AOT build, faustprobe and its C++ port, generic suites), is a
repository of its own since December 2026 (github.com/grame-cncm/faustcheck),
published on PyPI:

    python3 -m pip install faustcheck

(with the Python 3.9 of Xcode: python3 -m pip install --user faustcheck; to
work on faustcheck itself, from a clone of it: python3 -m pip install --user
--no-build-isolation -e faustcheck).

This module tells it what the project is: the libraries at the root and in
dx7/, the tests in the tracked tests/*.dsp, the AOT builds with
arch/precision_arch.cpp in tests/build-precision, and the C++ port of
faustprobe (libfaust: the compiler the libraries are released for) for the
renders by faustprobe.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    import faustcheck
except ImportError:
    sys.exit("faustcheck is not installed: python3 -m pip install faustcheck "
             "(--user with the Python 3.9 of Xcode; scripts/README.md, *faustcheck*)")

# the oldest faustcheck the scripts run with: 0.3 has the sr suite check_sr.py judges with
MINIMUM = (0, 3, 0)
if tuple(int(n) for n in faustcheck.__version__.split(".")[:3]) < MINIMUM:
    sys.exit(f"faustcheck {faustcheck.__version__} is too old for these scripts: "
             f"python3 -m pip install -U faustcheck ({'.'.join(map(str, MINIMUM))} or later)")

faustcheck.configure(
    root=ROOT,
    includes=[ROOT, os.path.join(ROOT, "dx7")],
    sources=["*.lib", "dx7/*.lib"],
    tests="tests/*.dsp",
    arch=os.path.join(ROOT, "arch", "precision_arch.cpp"),
    build_dir=os.path.join(ROOT, "tests", "build-precision"),
    faustprobe="c++",
)
