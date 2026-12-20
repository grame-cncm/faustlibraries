"""Finding the external tools the checks run."""

import os
import shutil
import sys
from pathlib import Path

BUILD_FAUSTPROBE = "cargo build --release -p cranelift-ffi --bin faustprobe"


def find_faustprobe(given=None):
    """faustprobe, the offline probe of faust-rs (crates/cranelift-ffi): GIVEN
    (--faustprobe), then $FAUSTPROBE, then PATH. None when none is a file."""
    for cand in (given, os.environ.get("FAUSTPROBE"), shutil.which("faustprobe")):
        if cand and Path(cand).expanduser().is_file():
            return str(Path(cand).expanduser())
    return None


def require_faustprobe(given, prog):
    """find_faustprobe, or None after telling on stderr how to get it (exit status 2)."""
    found = find_faustprobe(given)
    if not found:
        print(f"{prog}: faustprobe not found (--faustprobe, $FAUSTPROBE or PATH); "
              f"build it in faust-rs: {BUILD_FAUSTPROBE}", file=sys.stderr)
    return found
