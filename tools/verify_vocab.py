#!/usr/bin/env python3
"""verify_vocab.py — public-repo vocabulary guard.

This repository is public, so governance vocabulary must stay out of
the published text entirely: neither banned token — nor the plural of
the first — may appear as a whole word (any case) in a published
file's path or in its contents. The two tokens are assembled by string
concatenation below, so this guard never contains them literally and
cannot trip on its own source.

The files checked are the ones git would publish: every tracked file
plus the untracked ones git does not ignore (a new file is caught
before it is ever committed; build output that .gitignore excludes is
not prose). Outside a git checkout the whole tree is walked instead,
skipping the .git and .worktrees trees. Each published file is checked
both by its path relative to the scan root and by its contents, read
as UTF-8 text (errors="replace"), case-insensitively, at whole-word
granularity. This guard itself and tracked-but-deleted-from-disk paths
are skipped completely; symlinks, FIFOs and other non-regular files,
binary files (any NUL byte) and files over 2 MiB still get their path
checked but skip the content scan.

Failures of git itself (e.g. ls-files on a corrupt index) and
unreadable parent directories or files are tool errors, not silently
skipped. Exit codes: 0 = clean, 1 = hits found (hit details and the
FAIL summary on stderr), 2 = tool error. PASS is reported on stdout.
"""
import os
import re
import stat
import subprocess
import sys

MAX_BYTES = 2 * 1024 * 1024

# Concatenated so the banned spellings never appear verbatim here.
TOKENS = ("ru" + "ling", "ru" + "led")
PATTERN = re.compile(
    r"\b(" + TOKENS[0] + r"s?|" + TOKENS[1] + r")\b",
    re.IGNORECASE | re.ASCII,
)


def git_files(root):
    """The files git would publish, as (repo root, relative paths);
    (None, None) outside a git checkout or without git. A failing
    ls-files raises so the caller reports a tool error instead of
    silently falling back to a tree walk."""
    try:
        top = subprocess.run(
            ["git", "-C", root, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, errors="surrogateescape",
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None, None
    if not top:
        return None, None
    names = subprocess.run(
        ["git", "-C", top, "ls-files", "-z", "--cached", "--others",
         "--exclude-standard"],
        capture_output=True, text=True, errors="surrogateescape",
        check=True,
    ).stdout
    return top, [n for n in names.split("\0") if n]


def walk_files(root):
    """Every file below root, skipping the .git and .worktrees trees."""

    def raise_error(err):
        raise err

    for dirpath, dirnames, filenames in os.walk(root, onerror=raise_error):
        dirnames[:] = sorted(
            d for d in dirnames if d not in (".git", ".worktrees")
        )
        for name in sorted(filenames):
            yield os.path.join(dirpath, name)


def scan(root: str) -> int:
    top, names = git_files(root)
    if names is None:
        base = root
        paths = walk_files(root)
    else:
        base = top
        paths = (os.path.join(top, n) for n in names)
    guard = os.path.abspath(__file__)
    hits = 0
    for path in paths:
        if os.path.abspath(path) == guard:
            continue
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            continue  # tracked-but-deleted-from-disk path
        rel = os.path.relpath(path, base)
        if PATTERN.search(rel):
            print(f"VOCAB {rel}: path matches banned vocabulary",
                  file=sys.stderr)
            hits += 1
        if not stat.S_ISREG(st.st_mode):
            continue  # symlinks, FIFOs, sockets, dirs: not text
        if st.st_size > MAX_BYTES:
            continue
        with open(path, "rb") as f:
            data = f.read()
        if b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            if PATTERN.search(line):
                print(f"VOCAB {rel}:{lineno}: {line.strip()}",
                      file=sys.stderr)
                hits += 1
    return hits


def main() -> int:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        hits = scan(root)
    except (OSError, subprocess.CalledProcessError) as e:
        msg = f"verify_vocab: tool error: {e}"
        if isinstance(e, subprocess.CalledProcessError) and e.stderr:
            msg += f": {e.stderr.strip()}"
        print(msg, file=sys.stderr)
        return 2
    if hits:
        print(f"verify_vocab: FAIL ({hits} hit(s))", file=sys.stderr)
        return 1
    print("verify_vocab: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
