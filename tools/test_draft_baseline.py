#!/usr/bin/env python3
"""Cases for scripts/copy-draft-baseline.py and tools/check_draft_baseline.py, run on fixtures.

Draft use only, removed at promotion with the two files it tests. Each case builds a fixture
archive laid out like the draft baseline archive (members under 1.17.3/, a SHA256SUMS listing
every member), and a fixture repository holding copies of scripts/copy-baseline.py (for RUNTIME),
scripts/copy-draft-baseline.py with DRAFT_ARCHIVE_SHA256 rewritten to the fixture archive's digest,
and tools/check_draft_baseline.py. The pristine fixture must copy and then pass the check. Each
failing case makes 1 change and asserts the exit code and a message naming the defect, and every
refused copy must leave nothing written. A case whose change no longer applies RAISES, so a renamed
constant cannot turn a case into a run of the pristine fixture. The real archive run waits for the
draft branch integration.
"""
import hashlib
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
COPY_SCRIPT = Path("scripts") / "copy-draft-baseline.py"
CHECK = Path("tools") / "check_draft_baseline.py"
DEST = Path("site") / "draft" / "assets" / "baseline"
PIN_DIR = Path(".baseline-draft")
PIN = PIN_DIR / "pin.toml"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


COPY = load(ROOT / COPY_SCRIPT, "copy_draft_baseline")
VERSION = COPY.DRAFT_VERSION
NAMES = (*COPY.RUNTIME, *COPY.PALETTE_GATE)


def package(change=None):
    """The fixture package, archive path to bytes, after change(files) if given."""
    files = {name: f"fixture {name}\n".encode() for name in NAMES}
    files["README.md"] = b"fixture readme, not copied\n"
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in sorted(files.items()))
    files["SHA256SUMS"] = sums.encode()
    if change is not None:
        change(files)
    return files


def archive_bytes(files, links=()):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(f"{VERSION}/{name}")
            info.size = len(data)
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
        for name, target in links:
            info = tarfile.TarInfo(f"{VERSION}/{name}")
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)
    return buf.getvalue()


def fixture(archive, digest=None):
    """A fixture repository and archive path; digest replaces DRAFT_ARCHIVE_SHA256 unless None."""
    d = Path(tempfile.mkdtemp())
    for rel in (Path("scripts") / "copy-baseline.py", COPY_SCRIPT, CHECK):
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, d / rel)
    text = (d / COPY_SCRIPT).read_text(encoding="utf-8")
    real = f'DRAFT_ARCHIVE_SHA256 = "{COPY.DRAFT_ARCHIVE_SHA256}"'
    if real not in text:
        raise AssertionError("the DRAFT_ARCHIVE_SHA256 line no longer applies")
    if digest is None:
        digest = hashlib.sha256(archive).hexdigest()
    (d / COPY_SCRIPT).write_text(text.replace(real, f'DRAFT_ARCHIVE_SHA256 = "{digest}"'),
                                 encoding="utf-8")
    path = d / "baseline-fixture.tar.gz"
    path.write_bytes(archive)
    return d, path


def run(root, *args):
    proc = subprocess.run([sys.executable, "-I", "-B", *args], cwd=root, capture_output=True,
                          text=True, timeout=60)
    return proc.returncode, proc.stdout + proc.stderr


def copy(root, archive, date="2026-12-09"):
    return run(root, str(COPY_SCRIPT), "--archive", str(archive), "--date", date)


def check(root):
    return run(root, str(CHECK), "--root", str(root))


FAILURES = []


def expect(label, got, code, needle):
    rc, out = got
    if rc != code or needle not in out:
        FAILURES.append(f"{label}: expected exit {code} with {needle!r}, got exit {rc}: {out.strip()}")
    else:
        print(f"  ok    {label}")


def expect_nothing_written(label, root):
    if (root / "site").exists() or (root / PIN_DIR).exists():
        FAILURES.append(f"{label}: a refused copy wrote site/ or {PIN_DIR}/")


def refused_copy(label, archive, needle, digest=None, date="2026-12-09", prepare=None):
    root, path = fixture(archive, digest)
    try:
        if prepare is not None:
            prepare(root)
        expect(label, copy(root, path, date), 1, needle)
        if prepare is None:
            expect_nothing_written(label, root)
    finally:
        shutil.rmtree(root)


def copied_then(label, mutate, code, needle):
    root, path = fixture(archive_bytes(package()))
    try:
        rc, out = copy(root, path)
        if rc != 0:
            raise AssertionError(f"{label}: pristine copy failed: {out}")
        mutate(root)
        expect(label, check(root), code, needle)
    finally:
        shutil.rmtree(root)


def must_exist(path):
    if not path.exists():
        raise AssertionError(f"{path} no longer exists, so the case does not apply")
    return path


def main():
    # Pristine: copy then check.
    root, path = fixture(archive_bytes(package()))
    try:
        expect("pristine copy", copy(root, path), 0, "copied")
        expect("pristine check", check(root), 0, "matches")
        pin = (root / PIN).read_text(encoding="utf-8")
        for needle in (f'version = "{VERSION}"', f'source_commit = "{COPY.SOURCE_COMMIT}"',
                       f'note = "{COPY.NOTE}"', '".baseline-draft/check_palette.py"'):
            if needle not in pin:
                FAILURES.append(f"pristine pin lacks {needle!r}")
        for live in (Path("site") / "assets", Path(".baseline")):
            if (root / live).exists():
                FAILURES.append(f"the draft copy wrote {live}, which it must never touch")
        if (root / DEST / "README.md").exists():
            FAILURES.append("the draft copy copied README.md, which is not in RUNTIME")
    finally:
        shutil.rmtree(root)

    # Copy refusals: nothing may be written.
    pristine = archive_bytes(package())
    refused_copy("wrong archive digest", pristine, "is not the draft", digest="0" * 64)
    refused_copy("real digest on a fixture archive", pristine, "is not the draft",
                 digest=COPY.DRAFT_ARCHIVE_SHA256)

    def tamper(files):
        files["baseline.css"] = must_exist_key(files, "baseline.css") + b"/* tampered */\n"
    refused_copy("tampered member", archive_bytes(package(tamper)), "differs from the archive's")

    def drop(files):
        must_exist_key(files, "copy.js")
        del files["copy.js"]
    refused_copy("missing member", archive_bytes(package(drop)), "has no member")

    def unlist(files):
        lines = files["SHA256SUMS"].decode().splitlines(keepends=True)
        kept = [line for line in lines if not line.endswith("  rail.js\n")]
        if len(kept) == len(lines):
            raise AssertionError("rail.js is not listed, so the case does not apply")
        files["SHA256SUMS"] = "".join(kept).encode()
    refused_copy("member not in SHA256SUMS", archive_bytes(package(unlist)), "is not listed")

    def drop_scheme(files):
        must_exist_key(files, "scheme.js")
        del files["scheme.js"]
    refused_copy("member is a link", archive_bytes(package(drop_scheme), links=(("scheme.js", "copy.js"),)),
                 "not as a regular file")
    refused_copy("not a gzip tar", b"not an archive\n", "not a readable gzip tar")
    refused_copy("bad date", pristine, "is not a YYYY-MM-DD date", date="2026-13-01")
    refused_copy("destination exists", pristine, "already exists",
                 prepare=lambda r: (r / DEST).mkdir(parents=True))
    refused_copy("pin folder exists", pristine, "already exists",
                 prepare=lambda r: (r / PIN_DIR).mkdir())

    # Check findings after a pristine copy.
    copied_then("edited copied file",
                lambda r: must_exist(r / DEST / "palettes.css").write_bytes(b"edited\n"),
                1, "differs from its pin")
    copied_then("extra file", lambda r: (r / DEST / "extra.css").write_bytes(b"x\n"), 1, "is not pinned")
    copied_then("removed file", lambda r: must_exist(r / DEST / "LICENSE").unlink(), 1, "pinned but missing")
    copied_then("link in place of a file",
                lambda r: (must_exist(r / DEST / "rail.js").unlink(), os.symlink("copy.js", r / DEST / "rail.js")),
                1, "not a regular file")
    copied_then("link to a folder", lambda r: os.symlink("fonts", r / DEST / "more"), 1, "is a symbolic link")
    copied_then("edited palette gate",
                lambda r: must_exist(r / PIN_DIR / "check_palette.py").write_bytes(b"edited\n"),
                1, "differs from its pin")
    copied_then("extra file in the pin folder", lambda r: (r / PIN_DIR / "notes.txt").write_text("x\n"),
                1, "is not pin.toml")
    copied_then("staged card data file in the pin folder",
                lambda r: (r / PIN_DIR / "site-card.toml").write_text('site = "x"\n'), 0, "matches")
    copied_then("another card data file in the pin folder",
                lambda r: (r / PIN_DIR / "site-card-old.toml").write_text('site = "x"\n'),
                1, "is not pin.toml")

    def card_data_link(r):
        (r / "elsewhere.toml").write_text('site = "x"\n')
        os.symlink(r / "elsewhere.toml", r / PIN_DIR / "site-card.toml")
    copied_then("card data file is a link", card_data_link, 1, "is not a regular file")

    def edit_pin(old, new):
        def mutate(r):
            text = must_exist(r / PIN).read_text(encoding="utf-8")
            if old not in text:
                raise AssertionError(f"{old!r} is not in the pin, so the case does not apply")
            (r / PIN).write_text(text.replace(old, new, 1), encoding="utf-8")
        return mutate
    copied_then("pin version", edit_pin(f'version = "{VERSION}"', 'version = "1.17.0"'), 1, "version is")
    copied_then("pin archive digest",
                edit_pin(f'archive_sha256 = "', 'archive_sha256 = "0'), 1, "archive_sha256 is")
    copied_then("pin note", edit_pin(f'note = "{COPY.NOTE}"', 'note = "released"'), 1, "note is")
    copied_then("pin drops a file", edit_pin('"assets/baseline/copy.js" =', '# "assets/baseline/copy.js" ='),
                1, "does not pin")

    def pin_folder_link(r):
        shutil.move(must_exist(r / PIN_DIR), r / "elsewhere")
        os.symlink("elsewhere", r / PIN_DIR)
    copied_then("pin folder is a link", pin_folder_link, 2, "symbolic link")

    def dest_link(r):
        shutil.move(must_exist(r / DEST), r / "elsewhere")
        os.symlink(r / "elsewhere", r / DEST)
    copied_then("destination is a link", dest_link, 1, "symbolic link")

    for line in FAILURES:
        print(f"  FAIL  {line}")
    print(f"{'FAIL' if FAILURES else 'ok'}: {len(FAILURES)} failing case(s)")
    return 1 if FAILURES else 0


def must_exist_key(files, key):
    if key not in files:
        raise AssertionError(f"{key} is not in the fixture package, so the case does not apply")
    return files[key]


if __name__ == "__main__":
    sys.exit(main())
