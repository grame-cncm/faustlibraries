"""A test rendered by the C++ port of faustprobe with the schedule of the harnesses.

check_reinit.py, check_extremes.py and check_long.py render a test as
`arch/precision_arch.cpp` and `arch/long_arch.cpp` do: the inputs at zero, every
button and checkbox pressed until FRAMES/2 and released there, the sliders at
their default value or a bound. Since December 2026 check_reinit.py and
check_extremes.py render it with the C++ port of faustprobe (`tools/faustprobe`
of the Faust repository: libfaust and the LLVM JIT) instead of building it with
faust and the C++ compiler, `--aot` keeping the build; check_long.py builds it,
`--probe` rendering with the port: in -single, the LLVM backend does not write
the smoothers by their error as the C++ generator does (Faust 727996a11), so
that the drift check_long.py measures would be that of the backend
(scripts/README.md, *Rendering with the faustprobe port*). That schedule is
written in faustprobe's options:

- `--in zero`, `--block N` (512, 1024 for long_arch.cpp);
- `--set PATH=1 --at FRAMES/2 PATH=0` for every button and checkbox. faustprobe
  cuts the block at FRAMES/2 but keeps its grid of N frames, where
  precision_arch.cpp starts a new grid there: the same samples but for a program
  whose output moves with the block size and that has a button, which no test
  of December 2026 is (`--check block=37,500` under this schedule, 190 tests);
- a setting of the sliders (check_extremes.py): `--points` with one row per
  setting, its columns the paths in the order of the harness's controls, which
  is the order of the user interface.

The controls are read from `faust -json`, in that order (faustprobe lists them
sorted by path, with the same paths): it costs no JIT compilation. Their values
are not: `faust -json` writes them with 6 significant digits (-100000.5 becomes
-100000, 1.1920929e-07 falls below its own minimum); `values` reads them from
faustprobe.

The port, and not faust-rs's faustprobe, is what renders: it is libfaust, the
compiler the libraries are released for. It must be linked with a libfaust that
contains commit 407e4d962 of the Faust repository (isnan and isinf in -single,
December 2026): with an older one, the JIT calls ma.isnan and ma.isinf at
address 0. `find` checks both, once per process.

faustprobe imports from its current directory ahead of -I: it runs here from a
temporary directory, with `-I` the checkout and its dx7 directory.
"""

import functools
import glob
import json
import os
import shutil
import subprocess
import tempfile

from . import ROOT

BUILD = ("make -C tools/faustprobe in the Faust repository (libfaust with the LLVM backend, "
         "commit 407e4d962 or later), then --faustprobe PATH, $FAUSTPROBE_CPP, or "
         "`faustprobe-cpp` on the PATH")
SCHEMA_VERSION = 1

# isnan and isinf of the input in -single: a libfaust before 407e4d962 crashes on it
_SELF_TEST = 'import("stdfaust.lib");\nprocess = _ <: ma.isnan, ma.isinf :> _;\n'


def add_options(p, probe_default=True):
    """--faustprobe, and --aot (the port by default) or --probe (the AOT build by
    default, PROBE_DEFAULT false: check_long.py); both set args.aot."""
    if probe_default:
        p.add_argument("--aot", action="store_true",
                       help="build every test with faust and the C++ compiler, as before December 2026, "
                            "instead of rendering it with the C++ port of faustprobe")
    else:
        p.add_argument("--probe", dest="aot", action="store_false", default=True,
                       help="render with the C++ port of faustprobe instead of building every test: "
                            "its -single is not the C++ -single (scripts/README.md)")
    p.add_argument("--faustprobe", help="the C++ port of faustprobe (default: $FAUSTPROBE_CPP, "
                                        "then faustprobe-cpp, then faustprobe on the PATH if it is the port)")


def _provenance(path):
    r = subprocess.run([path, "-v", "--format", "json"], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout).get("provenance", {})
    except json.JSONDecodeError:
        return {}


@functools.lru_cache(maxsize=None)
def find(given=None):
    """(the C++ port of faustprobe, None), or (None, why it is not usable): GIVEN, then
    $FAUSTPROBE_CPP, then faustprobe-cpp and faustprobe on the PATH, the first whose
    provenance says it is the C++ port; its libfaust must pass the isnan/isinf test."""
    candidates = [given, os.environ.get("FAUSTPROBE_CPP"), shutil.which("faustprobe-cpp"),
                  os.environ.get("FAUSTPROBE"), shutil.which("faustprobe")]
    seen = []
    for cand in candidates:
        if not cand:
            continue
        path = os.path.expanduser(cand)
        if not os.path.isfile(path) or path in seen:
            continue
        seen.append(path)
        prov = _provenance(path)
        if prov.get("implementation") != "c++":
            if cand == given:
                return None, (f"{path} is not the C++ port of faustprobe "
                              f"(implementation {prov.get('implementation')!r})")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            dsp = os.path.join(tmp, "selftest.dsp")
            with open(dsp, "w") as f:
                f.write(_SELF_TEST)
            r = subprocess.run([path, "--single", "-I", ROOT, "-n", "1", "--quiet", dsp],
                               capture_output=True, text=True, timeout=120, cwd=tmp)
        if r.returncode != 0:
            return None, (f"{path} (libfaust {prov.get('libfaust')}) fails on ma.isnan and ma.isinf "
                          f"in -single (exit {r.returncode}): link it with a libfaust that contains "
                          f"commit 407e4d962")
        return path, None
    return None, f"the C++ port of faustprobe is not found: {BUILD}"


def require(args, prog):
    """Set args.probe to the port unless --aot; False after telling why on stderr."""
    args.probe = None
    if args.aot:
        return True
    args.probe, why = find(args.faustprobe)
    if why:
        print(f"{prog}: {why}; or --aot", flush=True)
        return False
    return True


def describe(args):
    """What renders, for the --json header and the summary line."""
    return "faust and the C++ compiler (--aot)" if args.aot else f"faustprobe C++ port ({args.probe})"


def run(probe, spec, options, precision="single", timeout=3600):
    """Run the port on test SPEC (dsp, name) with OPTIONS, from a temporary directory.
    Returns the completed process."""
    dsp, name = spec
    with tempfile.TemporaryDirectory() as tmp:
        return subprocess.run([probe, f"--{precision}", "-I", ROOT, "-I", os.path.join(ROOT, "dx7"),
                               "-pn", name, *options, os.path.abspath(dsp)],
                              capture_output=True, text=True, timeout=timeout, cwd=tmp)


def run_json(probe, spec, options, precision="single", timeout=3600):
    """(the JSON document of a run, the completed process), or (None, the process) when
    it printed none (an error before rendering: its stderr says which)."""
    r = run(probe, spec, [*options, "--format", "json"], precision, timeout)
    try:
        doc = json.loads(r.stdout)
    except json.JSONDecodeError:
        return None, r
    if doc.get("schema_version") != SCHEMA_VERSION:
        raise RuntimeError(f"faustprobe JSON schema_version {doc.get('schema_version')}, "
                           f"faustcheck reads {SCHEMA_VERSION}")
    return doc, r


def error_of(r):
    """The error a failed run printed, on one line."""
    lines = (r.stderr.strip() or r.stdout.strip() or f"exit {r.returncode}").splitlines()
    return " / ".join(line.strip() for line in lines[:2])


def controls(spec, args):
    """The controls of test SPEC in the order of its user interface, the order of
    precision_arch.cpp (its `list`, the I of `min:I`): dicts with path, kind (button,
    checkbox, slider, nentry), init, min and max, read from `faust -json`, which
    costs no JIT compilation (faustprobe sorts them by path, with the same paths).
    Their init, min and max have 6 significant digits: `values` gives them exactly."""
    dsp, name = spec
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([args.faust, "-json", "-pn", name, "-I", ROOT, "-I", os.path.join(ROOT, "dx7"),
                            "-O", tmp, "-o", "x.cpp", os.path.abspath(dsp)],
                           capture_output=True, text=True, timeout=600, cwd=tmp)
        found = glob.glob(os.path.join(tmp, "*.json"))
        if r.returncode != 0 or not found:
            raise RuntimeError("faust -json: " + ((r.stderr.strip().splitlines() or ["?"])[-1]))
        with open(found[0]) as f:
            ui = json.load(f)["ui"]

    kinds = {"button": "button", "checkbox": "checkbox", "hslider": "slider", "vslider": "slider",
             "nentry": "nentry"}

    def walk(items):
        for item in items:
            if "items" in item:
                yield from walk(item["items"])
            elif item.get("type") in kinds:
                kind = kinds[item["type"]]
                ranged = kind in ("slider", "nentry")
                yield {"path": item["address"], "kind": kind,
                       "init": float(item["init"]) if ranged else 0.0,
                       "min": float(item["min"]) if ranged else 0.0,
                       "max": float(item["max"]) if ranged else 1.0}
    return list(walk(ui))


def values(probe, spec, ctrls, precision="single"):
    """CTRLS with the init, min and max that faustprobe reads from the program (the
    values faust -json rounds to 6 digits), at the cost of one compilation."""
    doc, r = run_json(probe, spec, ["--list-params"], precision, timeout=600)
    if doc is None:
        raise RuntimeError(error_of(r))
    exact = {c["path"]: c for c in doc["controls"]}
    return [{**c, **{k: float(exact[c["path"]][k]) for k in ("init", "min", "max")}} for c in ctrls]


def switches(ctrls, frames):
    """The options that press every button and checkbox until FRAMES/2."""
    out = []
    for c in ctrls:
        if c["kind"] in ("button", "checkbox"):
            out += ["--set", f"{c['path']}=1", "--at", str(frames // 2), f"{c['path']}=0"]
    return out
