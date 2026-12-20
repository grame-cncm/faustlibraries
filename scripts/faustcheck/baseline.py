"""The baselines: accepted debt, in a common format, under a common rule.

Format (tests/extremes-, jumps-, reinit-, filter-claims-, tuning- and
osc-claims-baseline.json):

    {"comment": "what is accepted, and which script reads it",
     "accepted": {CASE: {KEY: "the reason"}},
     ...}

CASE is a test or a library symbol, KEY what deviates (a control setting, a
pair of rates, a claim). A script may store more next to `accepted` (the
aliasing `levels` of check_osc_claims.py), which `write` keeps.

The rule (AGENTS.md, *Checks and references*):

- a deviation that `accepted` does not list fails;
- an entry that no longer deviates is listed, to be removed in the same
  commit as the fix that made it unnecessary;
- `--write-baseline` needs a run over every case, keeps the reasons already
  written and marks the new ones to be explained; it is for maintainers
  recording a deliberate state, never for silencing a failure.
"""

import json
import os

from . import ROOT

TODO = "TODO: why is this accepted? ({})"


def load(path):
    """The whole baseline file, or {} when there is none."""
    if not os.path.isfile(path):
        return {}
    with open(path) as f:
        return json.load(f)


def accepted(path):
    """The accepted entries of a baseline file: {case: {key: reason}}."""
    return load(path).get("accepted", {})


def write(path, comment, entries, **extra):
    """Write a baseline file: COMMENT, the ENTRIES accepted, then EXTRA (`levels`...)."""
    with open(path, "w") as f:
        json.dump({"comment": comment, "accepted": entries, **extra}, f, indent=1)
        f.write("\n")
    print(f"[baseline] written to {os.path.relpath(path, ROOT)}")


def stale(entries, found, only=None):
    """The entries `case: key` whose case and key did not deviate in FOUND
    ({case: {key: ...}}); with ONLY, a partial run, those of its cases only."""
    out = [f"{c}: {k}" for c, keys in entries.items() for k in keys if k not in found.get(c, {})]
    if only:  # a partial run cannot tell what is stale
        out = [line for line in out if line.split(":")[0] in only]
    return out


def print_stale(lines, path):
    """List the entries no longer needed, if any."""
    if lines:
        print(f"\nBaseline entries no longer needed (remove them from "
              f"{os.path.relpath(path, ROOT)}):")
        for line in sorted(lines):
            print("  " + line)


def merge(found, entries, reason=TODO.format):
    """The entries to write after a run: every deviation FOUND ({case: {key: message}}),
    with its reason in ENTRIES when it has one, else REASON(message); cases sorted,
    and keys sorted within a case."""
    return {c: {k: entries.get(c, {}).get(k) or reason(msg) for k, msg in sorted(keys.items())}
            for c, keys in sorted(found.items())}


def judge(case, deviations, entries, found, detail=""):
    """Print the DEVIATIONS of CASE, [(key, message)], as accepted (with the reason
    ENTRIES gives) or failed, and record them in FOUND. DETAIL is appended to a
    failure. Returns the number of failures."""
    failures = 0
    for key, msg in deviations:
        found.setdefault(case, {})[key] = msg
        reason = entries.get(case, {}).get(key)
        if reason:
            print(f"[accepted] {case} {key}: {msg} -- {reason}")
        else:
            failures += 1
            print(f"[fail] {case} {key}: {msg}{detail}")
    return failures
