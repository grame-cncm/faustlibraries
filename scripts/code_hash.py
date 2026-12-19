#!/usr/bin/env python3
"""Print a hash of the C++ code Faust generated, comments and metadata left out.

This is the second stage of `make check` and `make check-sanitize`. A test
output is stale, by its .d file, as soon as one of the files the test loads
changed: a comment, a doc block or a `declare ... license` line of basics.lib
then makes nearly every test stale. Before building and running such a test,
the recipe compiles it with faust only, which costs little, and hashes the
code with this script. The hash is kept beside the output
(`tests/output/<name>.hash`, `tests/output-sanitize/<name>.hash`), written
when the output was produced and compared with the reference; when the code
of a stale test hashes the same, the output is the one the new code would
give, and the recipe touches it instead of building, running and comparing.

The code is normalized as scripts/check_identical.py compares it
(`stripped`): comments are dropped, and so are the lines of metadata,
`m->declare("...", "...")`, which name the compiler, the libraries and their
versions, the file and the compilation options. The line that gives the
compilation options is hashed all the same: arch/print_arch.cpp reads it to
know the precision of the soundfiles. A string literal is kept whole, so that
a `//` or a `/*` inside a label or a soundfile path is not taken for a
comment.

Usage:
    scripts/code_hash.py FILE.cpp [FILE.cpp ...]

Several files (one per precision, for check-sanitize) give one hash, of their
normalized codes in the order given. Exit status: 0, the hash printed on
stdout; 1 when a file cannot be read.
"""
import hashlib
import re
import sys

# A string or a character literal, kept, or a comment, dropped. The literals
# are matched first, from the left, so that a comment marker inside one is
# part of it.
_TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|/\*.*?\*/|//[^\n]*', re.S)


def _drop_comment(match):
    token = match.group(0)
    return "" if token.startswith("/") else token


def stripped(code):
    """The code without what names the compiler, the libraries and their versions."""
    code = _TOKEN.sub(_drop_comment, code)
    lines = [line.rstrip() for line in code.split("\n") if "->declare(\"" not in line]
    return "\n".join(line for line in lines if line)


def code_hash(paths):
    """The hash of the normalized codes of paths, with their compilation options."""
    h = hashlib.sha256()
    for path in paths:
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            code = f.read()
        options = [line.strip() for line in code.split("\n") if "->declare(\"compile_options\"" in line]
        for part in (stripped(code), *options):
            h.update(part.encode("utf-8", "surrogateescape"))
            h.update(b"\0")
    return h.hexdigest()


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 1
    try:
        print(code_hash(argv))
    except OSError as e:
        print("code_hash.py: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
