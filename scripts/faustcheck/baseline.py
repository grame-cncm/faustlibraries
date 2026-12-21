"""The baselines: accepted debt, in two formats, under a common rule.

Format of tests/extremes-, jumps-, reinit-, sr-, filter-claims-, tuning- and
osc-claims-baseline.json:

    {"comment": "what is accepted, and which script reads it",
     "accepted": {CASE: {KEY: "the reason"}},
     ...}

CASE is a test or a library symbol, KEY what deviates (a control setting, a
pair of rates, a claim). A script may store more next to `accepted` (the
aliasing `levels` of check_osc_claims.py), which `write` keeps.

Format of tests/long- and weak-baseline.json (`*_kinds` below), one reason
per test for all the kinds it may show:

    {TEST: {"kinds": [KIND, ...], "reason": "the reason"}}

The rule (AGENTS.md, *Checks and references*):

- a deviation that `accepted` does not list fails;
- an entry that no longer deviates is listed, to be removed in the same
  commit as the fix that made it unnecessary;
- `--write-baseline` needs a run over every case (in the second format, it
  keeps the entries of the tests the run did not scan instead), keeps the
  reasons already written and marks the new ones to be explained; it is for
  maintainers recording a deliberate state, never for silencing a failure.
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


def dump(path, data):
    """Write DATA as a baseline file, as `write` does, for a script whose file has another
    layout (check_sr.py: `symbols` before `accepted`)."""
    with open(path, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    print(f"[baseline] written to {os.path.relpath(path, ROOT)}")


def write_kinds(path, results, old):
    """Write a {test: {kinds, reason}} baseline: the tests of RESULTS ({test: {kind: ...}})
    with a finding, their reason kept from OLD (else TODO), and the entries of OLD for the
    tests the run did not scan. Returns the entries written."""
    new = {t: e for t, e in old.items() if t not in results}
    for t, found in results.items():
        if found:
            new[t] = {"kinds": sorted(found), "reason": old.get(t, {}).get("reason", "TODO")}
    new = dict(sorted(new.items()))
    with open(path, "w") as f:
        json.dump(new, f, indent=1)
        f.write("\n")
    return new


def judge_kinds(results, old, path):
    """The findings of RESULTS ({test: {kind: description}}) that the {test: {kinds, reason}}
    baseline OLD does not accept, and its kinds no longer found, as lines to print."""
    problems, stale = [], []
    for t, found in sorted(results.items()):
        accepted = set(old.get(t, {}).get("kinds", []))
        for kind, text in sorted(found.items()):
            if kind not in accepted:
                problems.append(f"{t}: {kind}: {text}")
        for kind in sorted(accepted - set(found)):
            stale.append(f"{t}: {kind} no longer happens: remove it from {os.path.basename(path)}")
    return problems, stale


def count_kinds(old):
    """The number of accepted kinds of a {test: {kinds, reason}} baseline."""
    return sum(len(e["kinds"]) for e in old.values())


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
