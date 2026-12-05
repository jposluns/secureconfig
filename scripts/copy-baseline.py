#!/usr/bin/env python3
"""Copy the shared site template's runtime files into the site and write the pin.

Usage: python3 -I -B scripts/copy-baseline.py --hashes <hashes.txt> --archive <baseline-VERSION.tar.gz> --from <unpacked baseline version folder> --date <YYYY-MM-DD>

Fetch https://posluns.dev/hashes.txt in the same run, just before running this script, and pass
that file as --hashes; never reuse a copy fetched in an earlier run, since a withdrawal can be
posted at any time. This script reads that file only and opens no connection. It first finds the
register row whose project field is "baseline" and whose version field is VERSION below, and
refuses when there is no such row, more than one, or a row whose digest field is not
"sha256:" plus SUMS_SHA256. It then reads the comment block just above that row, back to the
previous six-field register row or the "# baseline" section header. It reads the "# withdrawn"
and "# restored" lines of that block in file order and refuses when the release reads as
withdrawn: a valid withdrawal line, or a line with either prefix that is not exactly the valid
line for that row (a malformed line), stands until a later valid restore line cancels it, and a
restore line with nothing standing to cancel is itself malformed. A line above the row that may
or may not end the block (stray text, an indented comment, a row not in six-field form, or a
"# baseline" line below a "baseline" row) is read both ways, and the script refuses when the two
readings differ. A row whose status field is "withdrawn" is refused too. Nothing is removed or
copied before this check passes.

The archive is the published baseline-<version>.tar.gz, and the folder is the <version>/ folder
unpacked from it, a copy of https://posluns.ca/baseline/<version>/. The chain of trust runs from
the archive's digest, to the archive's <version>/SHA256SUMS, to each copied file. This script
then refuses an archive whose SHA-256 is not ARCHIVE_SHA256 below, or whose <version>/SHA256SUMS
is missing, is not a regular file or differs byte for byte from the folder's SHA256SUMS. It then
refuses a folder SHA256SUMS whose SHA-256 is not SUMS_SHA256 below, and checks every file it copies
against that SHA256SUMS, refusing on any mismatch. Nothing is removed or copied before those checks
pass. It copies only the runtime and licence files the site publishes (RUNTIME below) byte for byte
into site/assets/baseline/ and the build tools the site runs but never serves (BUILD_TOOLS below)
into .baseline/, and writes .baseline/pin.toml with the version and each copied file's SHA-256.
tools/check_baseline_pin.py then fails if a copied file ever differs from the pin. Never edit a
copied file: a new baseline version is 1 pull request that reruns this script and commits the
result.

Standard library only. No network.
"""
import argparse
import hashlib
import io
import re
import shutil
import sys
import tarfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = Path("site") / "assets" / "baseline"
PIN = Path(".baseline") / "pin.toml"
VERSION = "1.17.0"
UPSTREAM = f"https://posluns.ca/baseline/{VERSION}/"
# The archive's digest in https://posluns.ca/baseline/SHA256SUMS, and the digest of the version's
# SHA256SUMS in https://posluns.dev/hashes.txt (its "baseline 1.17.0" row, verified 2026-12-05).
ARCHIVE_SHA256 = "0610142fbaf0721eb7bdd65f57ff2c5e5a3607de4d733961b068fd15f8b90ea4"
SUMS_SHA256 = "254b59bbc51fa27f93c0e720ad6df255aba6b762460b300c8b0c37adae1fcab1"
# The published archive is about 1.5 MB; verify_archive reads at most this many bytes plus one (the
# extra byte detects an over-size file).
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
# The register the operator fetches in the same run and passes as --hashes, and the project field
# of the baseline rows in it. The fetched file is about 24 KB; check_register reads at most
# MAX_HASHES_BYTES plus one byte and refuses a larger file.
HASHES_URL = "https://posluns.dev/hashes.txt"
HASHES_PROJECT = "baseline"
MAX_HASHES_BYTES = 4 * 1024 * 1024
# A register row's digest field, and the two reserved comment-line prefixes.
DIGEST_FIELD = re.compile(r"sha256:([0-9a-f]{64})")
WITHDRAWN = "# withdrawn"
RESTORED = "# restored"
# Pin keys are paths relative to the site root (site/), as the baseline README shows them.
KEY_PREFIX = "assets/baseline/"
# The runtime and licence files the site publishes. The reference pages, tools/measure.js,
# gen_palettes.py, site-palette.example.css, the documentation and the scripts no page loads
# (select.js, search.js, matrix.js) are not copied. Every page loads scheme.js (baseline 1.6.0).
# From baseline 1.12.2 the logos copied are those the pages load and the one the card builder
# reads (its favicon), so secureconfig-mono.svg and secureconfig-card.svg are not copied, and no
# .ico file is: the site builds its own favicon.ico with the card builder.
RUNTIME = (
    "LICENSE", "NOTICE.md",
    "baseline.css", "palettes.css", "fonts.css", "copy.js", "rail.js", "scheme.js",
    "fonts/dancing-script-LICENSE.txt", "fonts/dancing-script-wght-normal.ttf",
    "fonts/jetbrains-mono-LICENSE.txt", "fonts/jetbrains-mono-latin-wght-italic.woff2",
    "fonts/jetbrains-mono-latin-wght-normal.woff2",
    "fonts/newsreader-LICENSE.txt", "fonts/newsreader-latin-wght-italic.woff2",
    "fonts/newsreader-latin-wght-normal.woff2",
    "fonts/public-sans-LICENSE.txt", "fonts/public-sans-latin-wght-italic.woff2",
    "fonts/public-sans-latin-wght-normal.woff2",
    "logos/secureconfig.svg", "logos/secureconfig-favicon.svg", "logos/secureconfig-touch.png",
    "logos/opfiles.svg", "logos/auditthis.svg", "logos/cleanlanguage.svg", "logos/aiqt.svg",
    "logos/grclibrary.svg", "logos/vendorreplies.png",
    "marks/NOTICE.md", "marks/github-invertocat-black.svg", "marks/github-invertocat-white.svg",
    "marks/linkedin-in-bug.png", "marks/orcid-id.svg",
)
# The build tools the site copies and pins but never serves, package path to repository path; the
# pin keys them by the repository path, as the baseline README shows (SPECIFICATION section 4):
# the palette gate (baseline 1.6.0), the overflow check (baseline 1.8.0), and the card builder
# with the Inter fonts it reads from beside itself (baseline 1.9.0), which from baseline 1.12.2
# builds site/favicon.ico from .baseline/site-card.toml, the site's own data file, not copied or
# pinned. The builder runs locally, never in the deploy build, and no gate runs it.
BUILD_TOOLS = {"tools/check_palette.py": ".baseline/check_palette.py",
               "tools/check_overflow.js": ".baseline/check_overflow.js",
               "tools/build_card.js": ".baseline/build_card.js",
               "tools/card-fonts/Inter-Bold.otf": ".baseline/card-fonts/Inter-Bold.otf",
               "tools/card-fonts/Inter-ExtraBold.otf": ".baseline/card-fonts/Inter-ExtraBold.otf",
               "tools/card-fonts/Inter-Regular.otf": ".baseline/card-fonts/Inter-Regular.otf",
               "tools/card-fonts/inter-LICENSE.txt": ".baseline/card-fonts/inter-LICENSE.txt"}
HEADER = """\
# Shared site template baseline pin, read by tools/check_baseline_pin.py.
#
# The files under site/assets/baseline/, .baseline/check_palette.py, .baseline/check_overflow.js,
# .baseline/build_card.js and the files under .baseline/card-fonts/ are copied byte for byte from
# the baseline package at the upstream URL below by
# scripts/copy-baseline.py, which checked each one against the package's SHA256SUMS. Never edit a
# copied file. A new baseline version is 1 pull request that reruns the copy script and commits
# the copied files and this pin together.
"""


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_sums(folder):
    sums = {}
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, sep, name = line.partition("  ")
        if not sep or len(digest) != 64:
            raise ValueError(f"SHA256SUMS line is not in sha256sum form: {line!r}")
        sums[name] = digest
    return sums


def verify_archive(archive, folder):
    """Return None if the archive is the published one and holds folder's SHA256SUMS, else a reason.

    The archive's SHA-256 must be ARCHIVE_SHA256, it must be a gzip tar holding <VERSION>/SHA256SUMS
    as a regular file, and that member must equal folder/SHA256SUMS byte for byte. Each failure is
    returned as a one-line reason, and the function reads at most MAX_ARCHIVE_BYTES + 1 bytes (one
    more than the bound, to detect an over-size file) and refuses an archive over the bound, so a damaged
    archive fails closed.
    """
    def why(exc):
        return " ".join(f"{type(exc).__name__}: {exc}".split())

    try:
        with archive.open("rb") as fh:
            data = fh.read(MAX_ARCHIVE_BYTES + 1)
    except OSError as exc:
        return f"cannot read the archive {archive}: {why(exc)}"
    if len(data) > MAX_ARCHIVE_BYTES:
        return f"{archive} is larger than {MAX_ARCHIVE_BYTES} bytes, so it is not the published archive"
    digest = hashlib.sha256(data).hexdigest()
    if digest != ARCHIVE_SHA256:
        return (f"{archive} is not the published baseline-{VERSION}.tar.gz: its SHA-256 is {digest}, "
                f"not {ARCHIVE_SHA256}")
    member = f"{VERSION}/SHA256SUMS"
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            info = tar.getmember(member)
            if not info.isreg():
                return f"{archive} holds {member}, but not as a regular file"
            handle = tar.extractfile(info)
            if handle is None:
                return f"{archive} holds {member}, but it cannot be read as a file"
            inner = handle.read()
    except KeyError:
        return f"{archive} has no member {member}"
    except (tarfile.TarError, OSError, EOFError, zlib.error) as exc:
        return f"{archive} is not a readable gzip tar archive: {why(exc)}"
    try:
        outer = (folder / "SHA256SUMS").read_bytes()
    except OSError as exc:
        return f"cannot read {folder / 'SHA256SUMS'}: {why(exc)}"
    if inner != outer:
        return f"{folder / 'SHA256SUMS'} differs from {member} in {archive}"
    return None


def is_row(line):
    """A candidate register row: a line that is neither blank nor a comment."""
    return line.strip() != "" and not line.startswith("#")


def row_fields(line):
    """The row's fields, split on runs of spaces."""
    return [field for field in line.split(" ") if field]


def is_register_row(line):
    """A row that ends a comment block: six fields, the last "sha256:" plus 64 lowercase hex.

    Any other line that is neither blank nor a comment, such as stray text, a comment indented by
    a space or a row not in that form, may or may not end the block; read_withdrawal reads the
    block both ways.
    """
    fields = row_fields(line)
    return is_row(line) and len(fields) == 6 and DIGEST_FIELD.fullmatch(fields[5]) is not None


def read_withdrawal(text, project, version):
    """Return (reason, digest): reason is None if the project and version row stands.

    Otherwise reason is one line. digest is the row's 64-hex digest, or None when no single
    well-formed row was found. text is the register, split into lines at LF only, so a carriage
    return stays part of its line. The row is the one row whose first two fields are project and
    version; it must have the six fields project, version, date, commit, status and digest, and
    its digest field must be "sha256:" plus 64 lowercase hex digits. Its block is every line
    between the previous row, or the "# <project>" section header where there is none, and the
    row itself. A line is_register_row accepts ends the block as the previous row, and so does a
    "# <project>" line with no row of the project above it. A blank line (empty or spaces only)
    is passed over. Any other line that is not a comment line (one starting "#"), and a
    "# <project>" line below a row of the project, may or may not end the block, so the block is
    read ending at each such line and running past it: the release is refused when those
    readings differ, and otherwise read as they agree.
    The block's lines starting "# withdrawn" or "# restored" are read once, in file order: the
    exact valid line withdraws or restores, a restore cancels every withdrawal and malformed line
    standing before it, a restore with none standing is itself malformed, and any other line with
    either prefix is malformed and withdraws. The release is withdrawn when a line stands after
    the last. A status field of "withdrawn" withdraws it too. check_register compares digest with
    SUMS_SHA256.
    """
    lines = text.split("\n")
    found = [n for n, line in enumerate(lines)
             if is_row(line) and row_fields(line)[:2] == [project, version]]
    name = f"{project} {version}"
    if not found:
        return f"has no {name} row", None
    if len(found) > 1:
        numbers = ", ".join(str(n + 1) for n in found)
        return f"has {len(found)} {name} rows (lines {numbers}), not one", None
    at = found[0]
    fields = row_fields(lines[at])
    if len(fields) != 6:
        return (f"line {at + 1}, the {name} row, has {len(fields)} fields, not the 6 fields "
                f"project, version, date, commit, status and digest"), None
    match = DIGEST_FIELD.fullmatch(fields[5])
    if match is None:
        return (f"line {at + 1}, the {name} row, has the digest field {fields[5]!r}, not "
                f"'sha256:' plus 64 lowercase hex digits"), None
    row_digest = match.group(1)
    if fields[4] == "withdrawn":
        return f"line {at + 1}, the {name} row, has the status withdrawn", row_digest
    header = f"# {project}"
    valid_withdrawal = f"{WITHDRAWN} {project} {version} sha256:{row_digest}"
    valid_restore = f"{RESTORED} {project} {version} sha256:{row_digest}"

    def standing_in(block):
        """The lines left standing after reading block (nearest the row first) in file order."""
        standing = []
        for n in reversed(block):
            line = lines[n]
            if line == valid_withdrawal:
                standing.append(f"line {n + 1} (a withdrawal)")
            elif line == valid_restore:
                if standing:
                    standing = []
                else:
                    standing.append(f"line {n + 1} (a restore with nothing to cancel, read as "
                                    f"malformed)")
            elif line.startswith(WITHDRAWN) or line.startswith(RESTORED):
                standing.append(f"line {n + 1} (malformed: {line!r})")
        return standing

    # Walk up from the row. comments holds the comment lines read, nearest the row first; ends
    # holds each line that may or may not end the block, with how many of those comment lines
    # lie below it and the refusal should the block read differently ending there.
    comments, ends = [], []
    for n in range(at - 1, -1, -1):
        line = lines[n]
        if is_register_row(line):
            break
        if line == header:
            # The header starts the block only where no row of the project lies above it.
            above = [m + 1 for m in range(n) if is_row(lines[m])
                     and row_fields(lines[m])[:1] == [project]]
            if not above:
                break
            ends.append((len(comments), f"line {n + 1}, the {header!r} section header, is in the "
                         f"comment block above line {at + 1}, the {name} row, below the "
                         f"{project} row at line {above[-1]}, so the block has no single start"))
            continue
        if not row_fields(line):
            continue
        if not line.startswith("#"):
            ends.append((len(comments), f"line {n + 1}, in the comment block above line "
                         f"{at + 1}, the {name} row, is not a comment line, a six-field register "
                         f"row or the {header!r} section header: {line!r}, so the block has no "
                         f"single start"))
            continue
        comments.append(n)
    standing = standing_in(comments)
    for count, ambiguous in ends:
        if bool(standing_in(comments[:count])) != bool(standing):
            return (f"{ambiguous}, and the release reads as withdrawn if the block ends there "
                    f"or runs past it, not both"), row_digest
    if standing:
        return (f"reads {name} as withdrawn: the comment block above the row, line {at + 1}, "
                f"has {'; '.join(standing)} standing uncancelled"), row_digest
    return None, row_digest


def check_register(path):
    """Return None if the register at path lists VERSION with SUMS_SHA256 and not withdrawn.

    Otherwise return a one-line reason. The file is read at most MAX_HASHES_BYTES + 1 bytes and
    must be UTF-8, so a damaged or wrong file fails closed.
    """
    try:
        with path.open("rb") as fh:
            data = fh.read(MAX_HASHES_BYTES + 1)
    except OSError as exc:
        return f"cannot read --hashes {path}: {' '.join(f'{type(exc).__name__}: {exc}'.split())}"
    if len(data) > MAX_HASHES_BYTES:
        return f"--hashes {path} is larger than {MAX_HASHES_BYTES} bytes, so it is not {HASHES_URL}"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return f"--hashes {path} is not UTF-8: {exc}"
    reason, row_digest = read_withdrawal(text, HASHES_PROJECT, VERSION)
    if row_digest is not None and row_digest != SUMS_SHA256:
        return (f"--hashes {path} lists {HASHES_PROJECT} {VERSION} with the digest {row_digest}, "
                f"not this script's SUMS_SHA256 {SUMS_SHA256}")
    if reason is not None:
        return f"--hashes {path} {reason}"
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hashes", required=True, type=Path,
                    help=f"{HASHES_URL}, fetched in this same run")
    ap.add_argument("--archive", required=True, type=Path,
                    help="the published baseline-<VERSION>.tar.gz the folder was unpacked from")
    ap.add_argument("--from", dest="source", required=True, type=Path)
    ap.add_argument("--date", required=True, help="the copy date, YYYY-MM-DD, recorded in the pin")
    args = ap.parse_args(argv)
    src = args.source
    # A withdrawn release is refused whatever the files hold, so the register is read first;
    # nothing under ROOT is removed or copied before it and the archive checks below hold.
    reason = check_register(args.hashes)
    if reason is not None:
        print(f"  FAIL  {reason}")
        return 1
    # The archive digest anchors the chain.
    reason = verify_archive(args.archive, src)
    if reason is not None:
        print(f"  FAIL  {reason}")
        return 1
    if sha256(src / "SHA256SUMS") != SUMS_SHA256:
        print(f"  FAIL  {src / 'SHA256SUMS'} is not the published {VERSION} SHA256SUMS")
        return 1
    sums = read_sums(src)
    pins = {}
    for name in (*RUNTIME, *BUILD_TOOLS):
        if name not in sums:
            print(f"  FAIL  {name} is not listed in the package's SHA256SUMS")
            return 1
        if sha256(src / name) != sums[name]:
            print(f"  FAIL  {src / name} differs from the package's SHA256SUMS")
            return 1
        pins[name] = sums[name]
    dest = ROOT / DEST
    if dest.exists():
        shutil.rmtree(dest)
    for name in RUNTIME:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / name, target)
    for name, repo_path in BUILD_TOOLS.items():
        target = ROOT / repo_path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / name, target)
    lines = [HEADER, f'version = "{VERSION}"', f'upstream = "{UPSTREAM}"',
             f'archive_sha256 = "{ARCHIVE_SHA256}"', f'sha256sums_sha256 = "{SUMS_SHA256}"',
             f'copied = "{args.date}"', "",
             "# Paths under assets/baseline/ are relative to site/; the build tools' paths are",
             "# relative to the repository root.", "[files]"]
    lines += [f'"{KEY_PREFIX}{name}" = "{pins[name]}"' for name in sorted(RUNTIME)]
    lines += [f'"{BUILD_TOOLS[name]}" = "{pins[name]}"' for name in sorted(BUILD_TOOLS)]
    (ROOT / PIN).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / PIN).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  ok    copied {len(RUNTIME)} files into {DEST} and {len(BUILD_TOOLS)} build tools into "
          f".baseline/, and wrote {PIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
