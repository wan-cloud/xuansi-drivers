#!/usr/bin/env python3
"""verify_index.py — compare freshly built module hashes against the
committed index.json (deliverable files[]) and per-version meta.json.

Usage: verify_index.py <built-root> <committed-root> <index.json>

<built-root> mirrors modules/<name>/<ver>/<file> from a scratch build;
<committed-root> is the repository's modules/ directory. Every file the
index lists must exist with an exact sha256/bytes match — rebuilt from
current sources when the scratch build produces that version, else (a
historical entry, pinned beside a newer current version) verified in
place against the committed artifact. The .aot is a
first-class deliverable (dual artifact: .wasm architecture-neutral +
.aot per-target in the aot namespace), so the files[] check covers it
HARD — and each meta.json's aot.<target> pin is cross-checked against
the matching files[] entry (two pins, one artifact, zero drift).
Each entry's v2 doc pin (doc_url / doc_sha256 / doc_bytes) is verified
against the committed modules/<name>/<ver>/doc.md, and a meta_url pin
requires the committed modules/<name>/<ver>/<name>.meta.json to exist.
Historical auxiliary entries (pre-v3 metas) are compared the same way
(a mismatch is reported but only fails the run when --strict is
given, because those stock-wamrc outputs were only reproducible across
identical wamrc builds).
"""
import hashlib
import json
import sys
from pathlib import Path


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--strict"]
    strict = "--strict" in sys.argv[1:]
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    built, committed, index_path = (Path(a) for a in args)
    index = json.loads(index_path.read_text())
    fails = 0

    if index.get("index_ver") != 2:
        print(f"index_ver != 2: {index.get('index_ver')!r}", file=sys.stderr)
        return 1


    def fpath(mod: dict, f: dict) -> str:
        """v2 entries pin absolute release urls; the tree path is
        modules/<n>/<v>/<url basename> (v1 path keys, if any linger,
        still win)."""
        if f.get("path"):
            return f["path"]
        base = f["url"].rsplit("/", 1)[-1]
        return f"modules/{mod['name']}/{mod['version']}/{base}"

    for mod in index.get("modules", []):
        for f in mod.get("files", []):
            rel = fpath(mod, f)
            # index paths are repo-relative like modules/<n>/<v>/<file>
            got = built / Path(rel).relative_to("modules")
            if not got.is_file():
                # Historical entry: a newer version's sources are
                # current (e.g. ledwatch@1.0.0 pinned next to 2.0.0),
                # so the scratch rebuild cannot produce it. The
                # committed artifact IS that version's deliverable —
                # verify it in place against the index pin.
                pinned = committed / Path(rel).relative_to("modules")
                if not pinned.is_file():
                    print(f"MISSING build output and committed file for {rel}",
                          file=sys.stderr)
                    fails += 1
                    continue
                h = sha256(pinned)
                ok = h == f["sha256"] and pinned.stat().st_size == f["bytes"]
                print(f"{'OK  ' if ok else 'FAIL'} index {rel}: {h} "
                      f"({pinned.stat().st_size}B, historical, committed)")
                if not ok:
                    print(f"     index says sha256={f['sha256']} "
                          f"bytes={f['bytes']}", file=sys.stderr)
                    fails += 1
                continue
            h = sha256(got)
            ok = h == f["sha256"] and got.stat().st_size == f["bytes"]
            print(f"{'OK  ' if ok else 'FAIL'} index {rel}: {h} ({got.stat().st_size}B)")
            if not ok:
                print(f"     index says sha256={f['sha256']} bytes={f['bytes']}",
                      file=sys.stderr)
                fails += 1

        # v2 doc pin: doc_url/doc_sha256/doc_bytes pin the release
        # doc.md; the committed modules/<n>/<v>/doc.md must carry the
        # pinned bytes exactly (the release serves that same file).
        ver = mod["version"]
        if any(k in mod for k in ("doc_url", "doc_sha256", "doc_bytes")):
            doc_rel = f"modules/{mod['name']}/{ver}/doc.md"
            doc_path = committed / mod["name"] / ver / "doc.md"
            if not doc_path.is_file():
                print(f"FAIL doc  {doc_rel}: pinned in the index, "
                      f"missing from the committed tree", file=sys.stderr)
                fails += 1
            elif not all(k in mod for k in ("doc_url", "doc_sha256",
                                            "doc_bytes")):
                # a partial pin cannot be compared: regen-index.py always
                # writes all three, so this is a broken index, not a drift
                print(f"FAIL doc  {doc_rel}: the index doc pin is incomplete "
                      f"(doc_url, doc_sha256 and doc_bytes go together)",
                      file=sys.stderr)
                fails += 1
            else:
                h = sha256(doc_path)
                ok = (h == mod["doc_sha256"]
                      and doc_path.stat().st_size == mod["doc_bytes"])
                if ok:
                    print(f"OK   doc  {doc_rel}: {h} "
                          f"({doc_path.stat().st_size}B)")
                else:
                    print(f"FAIL doc  {doc_rel}: committed doc.md differs "
                          f"from the index pin (sha256 {h}, "
                          f"{doc_path.stat().st_size}B)", file=sys.stderr)
                    print(f"     index says doc_sha256="
                          f"{mod.get('doc_sha256')} doc_bytes="
                          f"{mod.get('doc_bytes')}", file=sys.stderr)
                    fails += 1

        # v2 meta pin: meta_url points at the release meta.json; the
        # committed per-version meta.json must exist (the auxiliary
        # cross-checks below read it).
        meta_path = committed / mod["name"] / ver / f"{mod['name']}.meta.json"
        if "meta_url" in mod:
            if not meta_path.is_file():
                print(f"FAIL meta modules/{mod['name']}/{ver}/"
                      f"{mod['name']}.meta.json: pinned in the index, "
                      f"missing from the committed tree", file=sys.stderr)
                fails += 1
            else:
                print(f"OK   meta modules/{mod['name']}/{ver}/"
                      f"{mod['name']}.meta.json")
        if not meta_path.is_file():
            continue
        # auxiliary artifacts recorded in the module's meta.json
        meta = json.loads(meta_path.read_text())

        # the aot namespace (dual artifacts): each target pin
        # must agree with the index's own files[] entry for that path
        # — two pins over one artifact, mechanically cross-checked so
        # a drifted edit on either side fails here, hard.
        aot_ns = meta.get("aot") or {}
        for target, ent in aot_ns.items():
            rel = ent["path"]
            match = [x for x in mod.get("files", []) if fpath(mod, x) == rel]
            if not match:
                print(f"FAIL aot[{target}] {rel}: meta pins it, index "
                      f"files[] does not list it", file=sys.stderr)
                fails += 1
                continue
            f = match[0]
            ok = (ent["sha256"] == f["sha256"] and ent["bytes"] == f["bytes"])
            print(f"{'OK  ' if ok else 'FAIL'} aot[{target}] {rel}: "
                  f"meta==index pins {'agree' if ok else 'DRIFT'}")
            if not ok:
                print(f"     meta says sha256={ent['sha256']} "
                      f"bytes={ent['bytes']}; index says sha256={f['sha256']} "
                      f"bytes={f['bytes']}", file=sys.stderr)
                fails += 1

        for aux in meta.get("auxiliary", []):
            rel = aux["path"]
            got = built / Path(rel).relative_to("modules")
            if not got.is_file():
                print(f"WARN  no build output for auxiliary {rel}", file=sys.stderr)
                continue
            h = sha256(got)
            ok = h == aux["sha256"]
            print(f"{'OK  ' if ok else 'DIFF'} aux  {rel}: {h}")
            if not ok and strict:
                fails += 1

    print("verify:", "PASS" if fails == 0 else f"{fails} mismatch(es)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
