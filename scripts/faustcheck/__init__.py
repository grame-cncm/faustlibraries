"""faustcheck: the code shared by the check scripts of this repository.

The check scripts (`check_precision.py`, `check_extremes.py`,
`check_jumps.py`, `check_reinit.py`, `check_filter_claims.py`,
`check_tuning.py`, `check_osc_claims.py`...) each decide what a test or a
case must satisfy. What they share lives here, one module per concern:

- `baseline`: the accepted-debt files `tests/*-baseline.json` in their common
  format, `{"comment": ..., "accepted": {case: {key: reason}}}`, and the rule
  every script applies: a deviation the baseline does not accept fails, an
  entry no longer needed is listed for removal, `--write-baseline` rewrites
  the file after a run over every case and keeps the reasons already written;
- `runner`: the options, the thread pool, the verdict loop and the exit
  status of the scripts that run every `*_test` of `tests/*.dsp`;
- `specs`: the tests (`*_test` definitions of the tracked `tests/*.dsp`,
  `-k` filter) and the symbols of the split JSON export;
- `build`: the AOT build of a test with `arch/precision_arch.cpp` (faust,
  then the C++ compiler), stamped with its commands and compiler versions,
  and the reading of its renders;
- `tools`: finding the external tools (faustprobe);
- `harness`: a test rendered by the C++ port of faustprobe with the schedule
  of the harnesses (check_extremes.py, check_reinit.py, check_long.py
  --probe), the port found and its libfaust checked;
- `probe`: running faustprobe from a directory without libraries, reading
  its JSON (`schema_version` checked), its `.npy` renders and its
  `--freqresp` table;
- `metrics`: the measurements of a render shared by the claims scripts
  (spectral peak, alias ratio).

The package is pure Python with numpy; the scripts import it from their own
directory (`scripts/`), which Python puts first in `sys.path`. It is meant to
move to a repository of its own once a second project uses it. A change here
is a change in every script that imports it: it must keep their verdicts
(scripts/README.md, section `faustcheck/`).
"""

import os

# The checkout whose libraries are checked: the parent of scripts/.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
