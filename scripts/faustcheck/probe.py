"""Running faustprobe on the libraries of this checkout.

faustprobe imports from its current directory ahead of -I: it is always run
from a directory without libraries (the script's temporary directory), with
`-I ROOT`, so that the libraries measured are those of the checkout, whatever
the directory the script was started from.
"""

import json
import subprocess
import uuid

import numpy as np

from . import ROOT

# The JSON outputs this module reads (--list-params --format json).
SCHEMA_VERSION = 1


def run(faustprobe, args, cwd, precision="double", timeout=600):
    """Run faustprobe in PRECISION (`double`, `single`) with ARGS from CWD."""
    return subprocess.run([faustprobe, f"--{precision}", "-I", str(ROOT), *args],
                          capture_output=True, text=True, timeout=timeout, cwd=cwd)


def read_json(r):
    """The JSON output of a faustprobe run, its schema version checked."""
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("faustprobe did not answer in JSON: older than December 2026? "
                           "(--list-params --format json)") from None
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise RuntimeError(f"faustprobe JSON schema_version {version}, this script reads "
                           f"{SCHEMA_VERSION}: update faustprobe or faustcheck/probe.py")
    return data


def list_params(faustprobe, dsp, precision="double"):
    """The controls of DSP, as --list-params --format json gives them: dicts with
    path, kind (slider, button...), init, min, max and step."""
    r = run(faustprobe, ["--list-params", "--format", "json", str(dsp)], dsp.parent, precision)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return read_json(r)["controls"]


def render(faustprobe, args, dsp, tmp, precision="double"):
    """Render DSP with ARGS into a .npy in TMP (run from there). Returns (the frames
    x outputs array, or None when faustprobe wrote nothing; the completed run)."""
    out = tmp / f"{uuid.uuid4().hex}.npy"
    r = run(faustprobe, [*args, "--out", str(out), str(dsp)], tmp, precision)
    if not out.is_file():
        return None, r
    y = np.load(out)
    out.unlink()
    return y, r


def freqresp(faustprobe, dsp, sr, grid, frames):
    """--freqresp GRID of DSP at SR over FRAMES, in double precision, run from the
    directory of DSP: {"rows": [(hz, [mag_db per output])], "ringing": bool}, or
    {"error": the first two lines of the error}."""
    res = run(faustprobe, [str(dsp), "--sr", str(sr), "-n", str(frames), "--freqresp", grid],
              dsp.parent, timeout=None)
    if res.returncode != 0:
        first = (res.stderr.strip() or res.stdout.strip()).split("\n")
        why = " / ".join(line.strip() for line in first[:2])
        return {"error": why}
    rows, ringing = [], "still ringing" in res.stdout
    for line in res.stdout.split("\n"):
        if not line or line.startswith("#") or line.startswith("hz"):
            continue
        cols = [float(c) for c in line.split(",")]
        rows.append((cols[0], cols[1::2]))  # hz, mag_db_out0, phase_out0, mag_db_out1...
    return {"rows": rows, "ringing": ringing}
