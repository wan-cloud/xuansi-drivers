#!/usr/bin/env python3
"""verify_vocab.py — public-repo vocabulary guard.

This repository is public, so governance vocabulary must stay out of
the tracked text entirely: neither banned token — nor the plural of
the first — may appear as a whole word (any case) anywhere in the
tree. The two tokens are assembled by
string concatenation below, so this guard never contains them
literally and cannot trip on its own source.

Every regular file is scanned as UTF-8 text (errors="replace"),
case-insensitively, at whole-word granularity; binary files (any NUL
byte), files over 2 MiB and anything that is not a regular file are
skipped, as are the .git and .worktrees trees and this guard itself.

Exit codes: 0 = clean, 1 = hits found, 2 = tool error.
"""
import os
import re
import sys

MAX_BYTES = 2 * 1024 * 1024

# Concatenated so the banned spellings never appear verbatim here.
TOKENS = ("ru" + "ling", "ru" + "led")
PATTERN = re.compile(
    r"\b(" + TOKENS[0] + r"s?|" + TOKENS[1] + r")\b", re.IGNORECASE
)


def scan(root: str, guard: str) -> int:
    def walk_error(err: OSError) -> None:
        raise err

    hits = 0
    for dirpath, dirnames, filenames in os.walk(root, onerror=walk_error):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", ".worktrees"))
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if os.path.abspath(path) == guard:
                continue
            if not os.path.isfile(path):
                continue  # FIFOs, sockets, dangling links: not tracked text
            if os.path.getsize(path) > MAX_BYTES:
                continue
            with open(path, "rb") as f:
                data = f.read()
            if b"\0" in data:
                continue
            text = data.decode("utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), 1):
                if PATTERN.search(line):
                    rel = os.path.relpath(path, root)
                    print(f"VOCAB {rel}:{lineno}: {line.strip()}")
                    hits += 1
    return hits


def main() -> int:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    guard = os.path.abspath(__file__)
    try:
        hits = scan(root, guard)
    except OSError as e:
        print(f"verify_vocab: tool error: {e}", file=sys.stderr)
        return 2
    if hits:
        print(f"verify_vocab: FAIL ({hits} hit(s))")
        return 1
    print("verify_vocab: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
