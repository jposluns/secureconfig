#!/usr/bin/env python3
"""Copy the unreleased baseline 1.17.3 runtime files into the staged draft and write the draft pin.

Usage: python3 -I -B scripts/copy-draft-baseline.py --archive <baseline-1.17.3.tar.gz> --date <YYYY-MM-DD>

Draft use only: this script exists on the draft branch and is removed at promotion. Baseline
1.17.3 is unreleased, so it has no row in https://posluns.dev/hashes.txt and no withdrawal check
is possible; the archive digest below, recorded with the source commit when the archive was
handed over, replaces the register row as the root of the chain of trust.

The chain runs from the archive's SHA-256 (DRAFT_ARCHIVE_SHA256), to the archive member
1.17.3/SHA256SUMS, to each copied archive member. The script refuses an archive larger than
MAX_ARCHIVE_BYTES or whose SHA-256 is not DRAFT_ARCHIVE_SHA256, then reads 1.17.3/SHA256SUMS and
every file it copies straight from the archive members, refusing a member that is missing, is not
a regular file, is not listed in SHA256SUMS or differs from its SHA256SUMS digest. It refuses
when the destination or the draft pin folder already exists. Nothing is written before every
check passes.

It copies the runtime and licence files the live site publishes (RUNTIME, imported from
scripts/copy-baseline.py so the two lists never drift) into site/draft/assets/baseline/, copies
the release's own palette gate to .baseline-draft/check_palette.py, and writes
.baseline-draft/pin.toml. It never touches site/assets/baseline/, .baseline/ or
.baseline/pin.toml. tools/check_draft_baseline.py then holds the copied files to that pin.

Standard library only. No network.
"""
import argparse
import datetime
import hashlib
import importlib.util
import io
import sys
import tarfile
import zlib
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEST = Path("site") / "draft" / "assets" / "baseline"
PIN_DIR = Path(".baseline-draft")
PIN = PIN_DIR / "pin.toml"
DRAFT_VERSION = "1.17.3"
# From baseline-SOURCE.txt, handed over with the archive: the archive's SHA-256 and the unreleased
# source commit it was built from.
DRAFT_ARCHIVE_SHA256 = "66e5d7e92c2d27c1ba8ba9c415976277734a277f0b96873320c9197bd8f01594"
SOURCE_COMMIT = "5ce786cbd10c3019bee183e71e2e4463885120a6"
NOTE = "unreleased, draft use only"
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
# Pin keys for the runtime files are relative to the draft site root (site/draft/).
KEY_PREFIX = "assets/baseline/"
# The release's palette gate, archive path to repository path.
PALETTE_GATE = {"tools/check_palette.py": ".baseline-draft/check_palette.py"}
HEADER = """\
# Draft baseline pin, read by tools/check_draft_baseline.py. Draft use only.
#
# The files under site/draft/assets/baseline/ and .baseline-draft/check_palette.py are copied byte
# for byte from the unreleased baseline archive whose SHA-256 is archive_sha256 below by
# scripts/copy-draft-baseline.py, which checked each one against the archive's SHA256SUMS. Never
# edit a copied file. This folder, the copied files and the copy script are removed at promotion.
"""


def load_live_copy_script(root):
    """scripts/copy-baseline.py, imported for its RUNTIME tuple."""
    path = root / "scripts" / "copy-baseline.py"
    spec = importlib.util.spec_from_file_location("copy_baseline", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNTIME = tuple(load_live_copy_script(ROOT).RUNTIME)


def why(exc):
    return " ".join(f"{type(exc).__name__}: {exc}".split())


def parse_sums(data):
    """Map each name in a sha256sum-form SHA256SUMS to its digest, or raise ValueError."""
    sums = {}
    for line in data.decode("utf-8").splitlines():
        digest, sep, name = line.partition("  ")
        if not sep or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"SHA256SUMS line is not in sha256sum form: {line!r}")
        if name in sums:
            raise ValueError(f"SHA256SUMS lists {name!r} more than once")
        sums[name] = digest
    return sums


def safe_name(name):
    """True if name is a plain relative POSIX path with no '..', no backslash and no empty part."""
    if "\\" in name or name.startswith("/"):
        return False
    parts = PurePosixPath(name).parts
    return bool(parts) and all(part not in ("", ".", "..") for part in parts)


def read_archive(archive):
    """Return (reason, files): files maps each archive path copied to its bytes, all verified.

    reason is None when every check passes, else a one-line refusal and files is None.
    """
    try:
        with archive.open("rb") as fh:
            data = fh.read(MAX_ARCHIVE_BYTES + 1)
    except OSError as exc:
        return f"cannot read the archive {archive}: {why(exc)}", None
    if len(data) > MAX_ARCHIVE_BYTES:
        return f"{archive} is larger than {MAX_ARCHIVE_BYTES} bytes, so it is not the draft archive", None
    digest = hashlib.sha256(data).hexdigest()
    if digest != DRAFT_ARCHIVE_SHA256:
        return (f"{archive} is not the draft baseline-{DRAFT_VERSION}.tar.gz: its SHA-256 is "
                f"{digest}, not {DRAFT_ARCHIVE_SHA256}"), None
    wanted = (*RUNTIME, *PALETTE_GATE)
    for name in wanted:
        if not safe_name(name):
            return f"{name!r} is not a plain relative path", None
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            def member(name):
                path = f"{DRAFT_VERSION}/{name}"
                try:
                    info = tar.getmember(path)
                except KeyError:
                    return f"{archive} has no member {path}", None
                if not info.isreg():
                    return f"{archive} holds {path}, but not as a regular file", None
                handle = tar.extractfile(info)
                if handle is None:
                    return f"{archive} holds {path}, but it cannot be read as a file", None
                return None, handle.read()

            reason, sums_bytes = member("SHA256SUMS")
            if reason is not None:
                return reason, None
            try:
                sums = parse_sums(sums_bytes)
            except (ValueError, UnicodeDecodeError) as exc:
                return f"{archive} {DRAFT_VERSION}/SHA256SUMS: {why(exc)}", None
            files = {"SHA256SUMS": sums_bytes}
            for name in wanted:
                if name not in sums:
                    return f"{name} is not listed in the archive's {DRAFT_VERSION}/SHA256SUMS", None
                reason, content = member(name)
                if reason is not None:
                    return reason, None
                if hashlib.sha256(content).hexdigest() != sums[name]:
                    return (f"{archive} member {DRAFT_VERSION}/{name} differs from the archive's "
                            f"{DRAFT_VERSION}/SHA256SUMS"), None
                files[name] = content
    except (tarfile.TarError, OSError, EOFError, zlib.error) as exc:
        return f"{archive} is not a readable gzip tar archive: {why(exc)}", None
    return None, files


def pin_text(files, date):
    sums_sha256 = hashlib.sha256(files["SHA256SUMS"]).hexdigest()
    lines = [HEADER, f'version = "{DRAFT_VERSION}"', f'archive_sha256 = "{DRAFT_ARCHIVE_SHA256}"',
             f'sha256sums_sha256 = "{sums_sha256}"', f'source_commit = "{SOURCE_COMMIT}"',
             f'note = "{NOTE}"', f'copied = "{date}"', "",
             "# Paths under assets/baseline/ are relative to site/draft/; the palette gate's path is",
             "# relative to the repository root.", "[files]"]
    lines += [f'"{KEY_PREFIX}{name}" = "{hashlib.sha256(files[name]).hexdigest()}"'
              for name in sorted(RUNTIME)]
    lines += [f'"{PALETTE_GATE[name]}" = "{hashlib.sha256(files[name]).hexdigest()}"'
              for name in sorted(PALETTE_GATE)]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--archive", required=True, type=Path,
                    help=f"the draft baseline-{DRAFT_VERSION}.tar.gz")
    ap.add_argument("--date", required=True, help="the copy date, YYYY-MM-DD, recorded in the pin")
    args = ap.parse_args(argv)
    try:
        if datetime.date.fromisoformat(args.date).isoformat() != args.date:
            raise ValueError(args.date)
    except ValueError:
        print(f"  FAIL  --date {args.date!r} is not a YYYY-MM-DD date")
        return 1
    reason, files = read_archive(args.archive)
    if reason is not None:
        print(f"  FAIL  {reason}")
        return 1
    dest = ROOT / DEST
    for path in (dest, ROOT / PIN_DIR):
        if path.exists() or path.is_symlink():
            print(f"  FAIL  {path.relative_to(ROOT)} already exists; remove it before a fresh copy")
            return 1
    for name in RUNTIME:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[name])
    (ROOT / PIN_DIR).mkdir(parents=True)
    for name, repo_path in PALETTE_GATE.items():
        (ROOT / repo_path).write_bytes(files[name])
    (ROOT / PIN).write_text(pin_text(files, args.date), encoding="utf-8")
    print(f"  ok    copied {len(RUNTIME)} files into {DEST} and the palette gate into {PIN_DIR}/, "
          f"and wrote {PIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
