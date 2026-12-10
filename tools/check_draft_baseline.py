#!/usr/bin/env python3
"""Check that the staged draft's baseline files match the draft pin in .baseline-draft/pin.toml.

Draft use only: this gate exists on the draft branch, where scripts/pages-build.sh runs it, and is
removed at promotion with scripts/copy-draft-baseline.py.

WHAT IT CHECKS, offline, with the standard library only:

  - .baseline-draft/ is a real directory, never a symbolic link, and holds pin.toml and
    check_palette.py and, optionally, site-card.toml (CARD_DATA: the card data file that built the
    staged card under site/draft/images/, for the owner's review), each a regular file, and nothing
    else;
  - the pin parses as TOML, and its version, archive_sha256, source_commit and note equal the copy
    script's DRAFT_VERSION, DRAFT_ARCHIVE_SHA256, SOURCE_COMMIT and NOTE, and its sha256sums_sha256
    is 64 lowercase hex digits;
  - the [files] table is exactly the copy script's RUNTIME list (keyed under assets/baseline/,
    relative to site/draft/) plus .baseline-draft/check_palette.py, each pinned to 64 lowercase
    hex digits;
  - site/draft, site/draft/assets and site/draft/assets/baseline are real directories, never links;
  - every entry under site/draft/assets/baseline/ is a regular file or a real directory (no link,
    which the walk never follows), every file there is pinned, and every pinned file is present
    and hashes to its pin.

WHAT IT DOES NOT PROVE: that the files are the archive's. The copy script checks the archive at
copy time; this gate checks that nothing has changed since.

Exit 0 when every file matches, 1 on a finding, 2 when the pin or a folder cannot be read.
Usage: python3 -I -B tools/check_draft_baseline.py [--root <repository root>]
"""
import argparse
import hashlib
import importlib.util
import os
import re
import stat
import sys
import tomllib
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
PIN_DIR = Path(".baseline-draft")
PIN = PIN_DIR / "pin.toml"
# The staged card's data file (build_card.js, baseline 1.17.3), the one optional file in PIN_DIR
# besides the pin and the pinned palette gate. It is not a template file, so it is not pinned.
CARD_DATA = "site-card.toml"
DEST = Path("site") / "draft" / "assets" / "baseline"
KEY_PREFIX = "assets/baseline/"
HEX64 = re.compile(r"[0-9a-f]{64}")


def copy_script(root):
    """scripts/copy-draft-baseline.py, imported for the constants the pin must carry."""
    path = root / "scripts" / "copy-draft-baseline.py"
    spec = importlib.util.spec_from_file_location("copy_draft_baseline", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def is_dir_not_link(path):
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def is_file_not_link(path):
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def check(root):
    """Return (code, findings): code 0 clean, 1 findings, 2 unreadable."""
    try:
        copy = copy_script(root)
    except (OSError, SyntaxError, AttributeError) as exc:
        return 2, [f"cannot import scripts/copy-draft-baseline.py: {type(exc).__name__}: {exc}"]
    pin_dir = root / PIN_DIR
    if not is_dir_not_link(pin_dir):
        return 2, [f"{PIN_DIR} is missing, is not a directory or is a symbolic link"]
    allowed = {"pin.toml", CARD_DATA, *(Path(p).name for p in copy.PALETTE_GATE.values())}
    findings = []
    for entry in sorted(os.listdir(pin_dir)):
        path = pin_dir / entry
        if entry not in allowed:
            findings.append(f"{PIN_DIR / entry} is not pin.toml, the pinned palette gate or "
                            f"the staged card's {CARD_DATA}")
        elif not is_file_not_link(path):
            findings.append(f"{PIN_DIR / entry} is not a regular file")
    if not is_file_not_link(root / PIN):
        return 2, findings + [f"{PIN} is missing or is not a regular file"]
    try:
        pin = tomllib.loads((root / PIN).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        return 2, findings + [f"cannot read {PIN}: {type(exc).__name__}: {exc}"]
    expect = {"version": copy.DRAFT_VERSION, "archive_sha256": copy.DRAFT_ARCHIVE_SHA256,
              "source_commit": copy.SOURCE_COMMIT, "note": copy.NOTE}
    for key, value in expect.items():
        if pin.get(key) != value:
            findings.append(f"{PIN} {key} is {pin.get(key)!r}, not the copy script's {value!r}")
    sums = pin.get("sha256sums_sha256")
    if not isinstance(sums, str) or not HEX64.fullmatch(sums):
        findings.append(f"{PIN} sha256sums_sha256 is not 64 lowercase hex digits")
    files = pin.get("files")
    if not isinstance(files, dict):
        return 1, findings + [f"{PIN} has no [files] table"]
    want = {f"{KEY_PREFIX}{name}" for name in copy.RUNTIME} | set(copy.PALETTE_GATE.values())
    for key in sorted(set(files) - want):
        findings.append(f"{PIN} pins {key}, which the copy script does not copy")
    for key in sorted(want - set(files)):
        findings.append(f"{PIN} does not pin {key}, which the copy script copies")
    for key, value in sorted(files.items()):
        if not isinstance(value, str) or not HEX64.fullmatch(value):
            findings.append(f"{PIN} pins {key} to {value!r}, not 64 lowercase hex digits")
    for folder in (Path("site") / "draft", Path("site") / "draft" / "assets", DEST):
        if not is_dir_not_link(root / folder):
            return 1, findings + [f"{folder} is missing, is not a directory or is a symbolic link"]
    present = set()
    for dirpath, dirnames, filenames in os.walk(root / DEST, followlinks=False):
        here = Path(dirpath)
        for name in sorted(dirnames):
            if not is_dir_not_link(here / name):
                findings.append(f"{(here / name).relative_to(root)} is a symbolic link")
        dirnames[:] = sorted(n for n in dirnames if is_dir_not_link(here / n))
        for name in sorted(filenames):
            path = here / name
            rel = path.relative_to(root / DEST).as_posix()
            if not is_file_not_link(path):
                findings.append(f"{path.relative_to(root)} is not a regular file")
                continue
            present.add(f"{KEY_PREFIX}{rel}")
    for key in sorted(present - set(files)):
        findings.append(f"site/draft/{key} is not pinned")
    for key in sorted(want & set(files)):
        path = root / key if key.startswith(f"{PIN_DIR.as_posix()}/") else root / "site" / "draft" / key
        shown = path.relative_to(root)
        if key.startswith(KEY_PREFIX) and key not in present:
            findings.append(f"{shown} is pinned but missing or not a regular file")
            continue
        if not is_file_not_link(path):
            findings.append(f"{shown} is pinned but missing or not a regular file")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != files[key]:
            findings.append(f"{shown} differs from its pin in {PIN}")
    return (1 if findings else 0), findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args(argv)
    code, findings = check(args.root.resolve())
    for line in findings:
        print(f"  FAIL  {line}")
    if code == 0:
        print(f"  ok    {DEST} matches {PIN}")
    return code


if __name__ == "__main__":
    sys.exit(main())
