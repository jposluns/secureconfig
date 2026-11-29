#!/usr/bin/env python3
"""Cases for scripts/copy-baseline.py's --hashes check: the pinned row and its withdrawal lines.

The copy script is loaded as a module and never run as __main__. Each case writes a register
built from REGISTER below, with the case's comment lines put in place, and calls the script's
main() on a fresh temporary tree: a fake repository root, a fake unpacked 9.9.9 folder holding
LICENSE and its SHA256SUMS, and a gzip tar archive built here with tarfile, all of which pass the
archive checks, so only the register decides. The module's ROOT, VERSION, UPSTREAM,
ARCHIVE_SHA256, SUMS_SHA256, RUNTIME and BUILD_TOOLS are patched for each case. A pass must copy
LICENSE and write the pin. A refusal must return 1 with one FAIL line holding its reason, or exit
2 for a missing --hashes, with no exception escaping main(), and must leave a pre-existing
site/assets/baseline/ untouched, with no pin written and nothing copied.

Standard library only. No network. Every file is written under one tempfile.TemporaryDirectory()
per case, and no bytecode is written for the loaded script.
"""
import contextlib
import hashlib
import importlib.util
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SCRIPT = TOOLS.parent / "scripts" / "copy-baseline.py"
VERSION = "9.9.9"
DEST = Path("site") / "assets" / "baseline"
PIN = Path(".baseline") / "pin.toml"
LICENSE = b"Fixture licence text for the copy-baseline withdrawal cases.\n"
MARKER = b"A copy from an earlier run, which a refusal must leave in place.\n"
DATE = "2026-11-29"
# SHA256SUMS for the folder, and so the digest the pinned row and SUMS_SHA256 carry.
SUMS = f"{hashlib.sha256(LICENSE).hexdigest()}  LICENSE\n".encode("utf-8")
PINNED = hashlib.sha256(SUMS).hexdigest()
OLDER = "1" * 64
NEWER = "2" * 64
OTHER_PROJECT = "3" * 64
# A register in the published layout. {before_header} sits after the aiqt row and above the
# baseline section header, {first} between that header and the first baseline row (9.9.8),
# {pinned} between the 9.9.8 row and the pinned 9.9.9 row, {next} between the 9.9.9 row and the
# 9.9.10 row, and {aiqt} between the aiqt section header and its row. {digest} is the pinned
# row's digest and {status} its status.
REGISTER = """\
# posluns.dev - integrity anchors
#
# fields:  project      version   date        commit    status        digest

# aiqt
{aiqt}aiqt                 1.0.5     2026-09-18  c5d77b0  release      sha256:{other_project}
{before_header}
# baseline
{first}baseline             9.9.8     2026-11-25  1111111  release      sha256:{older}
{pinned}baseline             9.9.9     2026-11-26  2222222  {status}      sha256:{digest}
{next}baseline             9.9.10    2026-11-27  3333333  release      sha256:{newer}

# cleanlanguage
cleanlanguage        1.0.0     2026-11-01  4444444  release      sha256:{older}
"""
# The refusal for a line in the pinned row's block (line 12 in these cases) that is not a comment.
NOT_A_COMMENT = "in the comment block above line 12, the baseline 9.9.9 row, is not a comment line"


def withdrawn(project="baseline", version=VERSION, value=PINNED):
    return f"# withdrawn {project} {version} sha256:{value}\n"


def restored(project="baseline", version=VERSION, value=PINNED):
    return f"# restored {project} {version} sha256:{value}\n"


def register(pinned="", first="", next_block="", before_header="", aiqt="", digest=PINNED,
             status="release"):
    return REGISTER.format(pinned=pinned, first=first, next=next_block,
                           before_header=before_header, aiqt=aiqt, digest=digest,
                           status=status, older=OLDER, newer=NEWER,
                           other_project=OTHER_PROJECT)


def load():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("copy_baseline_withdrawal_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_tar():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        directory = tarfile.TarInfo(VERSION)
        directory.type, directory.mode, directory.mtime = tarfile.DIRTYPE, 0o755, 0
        tar.addfile(directory)
        for name, data in (("SHA256SUMS", SUMS), ("LICENSE", LICENSE)):
            info = tarfile.TarInfo(f"{VERSION}/{name}")
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


ARCHIVE = build_tar()
MODULE = load()


def tree(root):
    """Every path under root, mapped to its bytes for a file and to None for a directory."""
    return {str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None)
            for p in sorted(root.rglob("*"))}


class Register(unittest.TestCase):
    def run_main(self, hashes, refused, pass_hashes=True):
        """Run main() on a fresh tree with hashes (text or bytes) as --hashes; return stdout+stderr.

        refused is True when the case must refuse: then a marker file is put in place first and
        the tree must be unchanged afterwards. Otherwise LICENSE and the pin must be written.
        """
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "root"
            root.mkdir()
            folder = base / "unpacked" / VERSION
            folder.mkdir(parents=True)
            (folder / "LICENSE").write_bytes(LICENSE)
            (folder / "SHA256SUMS").write_bytes(SUMS)
            archive = base / f"baseline-{VERSION}.tar.gz"
            archive.write_bytes(ARCHIVE)
            path = base / "hashes.txt"
            path.write_bytes(hashes if isinstance(hashes, bytes) else hashes.encode("utf-8"))
            MODULE.ROOT = root
            MODULE.VERSION = VERSION
            MODULE.UPSTREAM = f"https://example.invalid/baseline/{VERSION}/"
            MODULE.ARCHIVE_SHA256 = hashlib.sha256(ARCHIVE).hexdigest()
            MODULE.SUMS_SHA256 = PINNED
            MODULE.RUNTIME = ("LICENSE",)
            MODULE.BUILD_TOOLS = {}
            if refused:
                (root / DEST).mkdir(parents=True)
                (root / DEST / "marker.txt").write_bytes(MARKER)
            before = tree(root)
            argv = ["--archive", str(archive), "--from", str(folder), "--date", DATE]
            if pass_hashes:
                argv = ["--hashes", str(path)] + argv
            out, err = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = MODULE.main(argv)
            except SystemExit as exc:
                rc = exc.code
            output = out.getvalue() + err.getvalue()
            self.assertNotIn("Traceback (most recent call last):", output)
            if refused:
                self.assertEqual(rc, 2 if not pass_hashes else 1, output)
                if pass_hashes:
                    self.assertEqual(out.getvalue().count("  FAIL  "), 1, output)
                    self.assertIn(str(path), output)
                self.assertEqual(tree(root), before, "a refusal changed the fake root")
                self.assertFalse((root / PIN).exists(), f"{PIN} was written")
                self.assertFalse((root / DEST / "LICENSE").exists(), "LICENSE was copied")
            else:
                self.assertEqual(rc, 0, output)
                self.assertNotIn("  FAIL  ", output)
                self.assertIn("  ok    copied 1 files", output)
                self.assertEqual((root / DEST / "LICENSE").read_bytes(), LICENSE)
                self.assertIn(f'sha256sums_sha256 = "{PINNED}"',
                              (root / PIN).read_text(encoding="utf-8").splitlines())
            return output

    def passes(self, hashes):
        return self.run_main(hashes, refused=False)

    def refuses(self, hashes, *fragments):
        output = self.run_main(hashes, refused=True)
        for fragment in fragments:
            self.assertIn(fragment, output)
        return output

    def test_no_withdrawal_lines_passes(self):
        self.passes(register())

    def test_other_comment_lines_in_the_block_pass(self):
        # Only lines starting "# withdrawn" or "# restored" are read; a note is not one of them.
        self.passes(register(pinned="# H3 waived: a note on the row below\n#\n"))

    def test_valid_withdrawal_refuses(self):
        self.refuses(register(pinned=withdrawn()), "reads baseline 9.9.9 as withdrawn",
                     "line 10 (a withdrawal)")

    def test_withdrawal_then_valid_restore_passes(self):
        self.passes(register(pinned=withdrawn() + restored()))

    def test_one_restore_cancels_every_line_standing_before_it(self):
        self.passes(register(pinned=withdrawn() + "# withdrawn by mistake\n" + withdrawn()
                             + restored()))

    def test_withdrawal_after_a_restore_stands(self):
        self.refuses(register(pinned=withdrawn() + restored() + withdrawn()),
                     "reads baseline 9.9.9 as withdrawn", "line 12 (a withdrawal)")

    def test_unmatched_restore_refuses_as_malformed(self):
        self.refuses(register(pinned=restored()),
                     "line 10 (a restore with nothing to cancel, read as malformed)")

    def test_second_restore_with_nothing_standing_refuses(self):
        self.refuses(register(pinned=withdrawn() + restored() + restored()),
                     "line 12 (a restore with nothing to cancel, read as malformed)")

    def test_unmatched_restore_then_valid_restore_passes(self):
        # The unmatched restore is a malformed line, which a later valid restore cancels.
        self.passes(register(pinned=restored() + restored()))

    def test_malformed_prefixed_lines_refuse(self):
        cases = (
            ("a digest that is not the row's", withdrawn(value=NEWER)),
            ("upper-case hex", withdrawn(value=PINNED.upper())),
            ("a trailing space", withdrawn().replace("\n", " \n")),
            ("a carriage return before the LF", withdrawn().replace("\n", "\r\n")),
            ("two spaces between fields", withdrawn().replace(" 9.9.9", "  9.9.9")),
            ("no digest", "# withdrawn baseline 9.9.9\n"),
            ("the prefix alone", "# withdrawn\n"),
            ("text joined to the prefix", "# withdrawnbaseline 9.9.9\n"),
            ("a reason after the digest", withdrawn().replace("\n", " (bad build)\n")),
            ("another version's line in this row's block", withdrawn(version="9.9.8",
                                                                     value=OLDER)),
            ("another project's line in this row's block", withdrawn(project="aiqt",
                                                                     version="1.0.5",
                                                                     value=OTHER_PROJECT)),
            ("a malformed restore", restored(value=NEWER)),
        )
        for label, line in cases:
            with self.subTest(line=label):
                self.refuses(register(pinned=line), "reads baseline 9.9.9 as withdrawn",
                             "line 10 (malformed: ")

    def test_malformed_line_then_valid_restore_passes(self):
        # 5c: a valid restore cancels a malformed line standing before it, and a cancelled line
        # counts as absent.
        self.passes(register(pinned=withdrawn(value=NEWER) + restored()))

    def test_other_versions_and_projects_withdrawn_in_their_own_blocks_pass(self):
        cases = (
            ("the row before", {"first": withdrawn(version="9.9.8", value=OLDER)}),
            ("the row after", {"next_block": withdrawn(version="9.9.10", value=NEWER)}),
            ("another project", {"aiqt": withdrawn(project="aiqt", version="1.0.5",
                                                   value=OTHER_PROJECT)}),
            ("a malformed line in the row after", {"next_block": "# withdrawn nonsense\n"}),
        )
        for label, blocks in cases:
            with self.subTest(block=label):
                self.passes(register(**blocks))

    def test_a_line_that_is_not_a_row_does_not_end_the_block(self):
        # Only a six-field register row or the section header surely ends the block, so a
        # withdrawal above stray text, an indented comment or a tab line is never skipped: the
        # block reads differently ending at that line or running past it, so it is refused.
        for label, between in (("stray text", "junk\n"), ("an indented comment", " # note\n"),
                               ("a tab line", "\tx\n")):
            with self.subTest(between=label):
                self.refuses(register(pinned=withdrawn() + between), "line 11, " + NOT_A_COMMENT)

    def test_a_blank_line_is_passed_over(self):
        # The block is every comment line between the previous row and the row, so a blank line
        # (empty or spaces only) is neither read nor refused, and the lines above it are read.
        for between in ("\n", "   \n"):
            with self.subTest(between=repr(between)):
                self.passes(register(pinned=between))
                self.passes(register(pinned=withdrawn() + restored() + between))
                self.refuses(register(pinned=withdrawn() + between),
                             "reads baseline 9.9.9 as withdrawn", "line 10 (a withdrawal)")

    def test_a_second_section_header_line(self):
        # A "# baseline" line inside the block must not hide the withdrawal above it; one that
        # changes no reading of the pinned row's block, or lies outside it, passes.
        self.refuses(register(pinned=withdrawn() + "# baseline\n"),
                     "line 11, the '# baseline' section header, is in the comment block above "
                     "line 12, the baseline 9.9.9 row, below the baseline row at line 9",
                     "reads as withdrawn if the block ends there or runs past it, not both")
        self.passes(register(pinned="# baseline\n"))
        self.passes(register(before_header="# baseline\n"))
        self.passes(register(next_block="# baseline\n"))

    def test_a_single_header_line_below_a_baseline_row_refuses(self):
        # With the real header gone, a lone "# baseline" line inside the block, below the 9.9.8
        # row, must not end the block and hide the withdrawal above it.
        text = register(pinned=withdrawn() + "# baseline\n")
        first_row = "\n# baseline\nbaseline             9.9.8"
        self.assertEqual(text.count(first_row), 1)
        self.refuses(text.replace(first_row, "\nbaseline             9.9.8"),
                     "line 10, the '# baseline' section header, is in the comment block above "
                     "line 11, the baseline 9.9.9 row, below the baseline row at line 8")
        # A lone header above every baseline row still starts the first row's block.
        self.passes(register(first="# H3 waived\n"))

    def test_a_line_that_is_not_a_comment_is_read_both_ways(self):
        # A line that is neither a comment nor a six-field row may or may not be the previous
        # row. Where the block reads the same ending there or running past it, that reading
        # stands, whichever it is.
        for label, pinned in (
                ("stray text alone", "junk\n"),
                ("an indented comment alone", " # note\n"),
                ("a tab line alone", "\t\n"),
                ("stray text above a cancelled withdrawal", "junk\n" + withdrawn() + restored()),
                ("stray text below a cancelled withdrawal", withdrawn() + restored() + "junk\n")):
            with self.subTest(pinned=label):
                self.passes(register(pinned=pinned))
        for label, pinned in (
                ("a withdrawal on both sides", withdrawn() + "junk\n" + withdrawn()),
                ("an unmatched restore below", "junk\n" + restored())):
            with self.subTest(pinned=label):
                self.refuses(register(pinned=pinned), "reads baseline 9.9.9 as withdrawn")

    def test_previous_row_not_in_register_form_is_read_both_ways(self):
        # A previous row that is not six fields ending "sha256:" plus 64 lowercase hex may or
        # may not end the block: with nothing above it the release stands either way, and a
        # withdrawal above it is read only if the block runs past it, so that refuses.
        older_row_end = f"sha256:{OLDER}\nbaseline             9.9.9 "
        cases = (
            ("a carriage return", register().replace(older_row_end,
                                                     older_row_end.replace("\n", "\r\n"))),
            ("five fields", register().replace("1111111  release", "release")),
        )
        for label, text in cases:
            with self.subTest(row=label):
                self.passes(text)
                older_row = "\nbaseline             9.9.8"
                above = text.replace(older_row, "\n" + withdrawn().rstrip("\n") + older_row)
                self.refuses(above, "line 10, in the comment block above line 11, the baseline "
                             "9.9.9 row, is not a comment line",
                             "reads as withdrawn if the block ends there or runs past it, not both")

    def test_line_below_the_pinned_row_is_not_in_its_block(self):
        # A line written after the 9.9.9 row precedes 9.9.10, so it is that row's block.
        self.passes(register(next_block=withdrawn()))

    def test_block_starts_at_the_section_header_for_the_first_row(self):
        # 9.9.8 is the first baseline row: its block is between "# baseline" and the row, so a
        # line above the header is outside it, and a line below the header is inside it.
        older = withdrawn(version="9.9.8", value=OLDER)
        self.assertEqual(MODULE.read_withdrawal(register(before_header=older), "baseline",
                                                "9.9.8"), (None, OLDER))
        reason, value = MODULE.read_withdrawal(register(first=older), "baseline", "9.9.8")
        self.assertEqual(value, OLDER)
        self.assertIn("reads baseline 9.9.8 as withdrawn", reason)

    def test_withdrawn_status_refuses(self):
        self.refuses(register(status="withdrawn"), "has the status withdrawn")

    def test_row_digest_differs_from_the_pin_refuses(self):
        self.refuses(register(digest=NEWER),
                     f"lists baseline 9.9.9 with the digest {NEWER}, not this script's "
                     f"SUMS_SHA256 {PINNED}")

    def test_missing_row_refuses(self):
        self.refuses(register().replace(" 9.9.9 ", " 9.9.90"), "has no baseline 9.9.9 row")

    def test_two_rows_refuse(self):
        text = register()
        row = next(line for line in text.splitlines() if f"sha256:{PINNED}" in line)
        self.refuses(text + row + "\n", "has 2 baseline 9.9.9 rows")

    def test_row_not_in_register_form_refuses(self):
        cases = (
            ("five fields", register().replace("2222222  release", "release"), "has 5 fields"),
            ("no sha256: label", register().replace(f"sha256:{PINNED}", PINNED),
             "not 'sha256:' plus 64 lowercase hex digits"),
            ("a short digest", register(digest=PINNED[:63]),
             "not 'sha256:' plus 64 lowercase hex digits"),
        )
        for label, text, fragment in cases:
            with self.subTest(row=label):
                self.refuses(text, fragment)

    def test_unreadable_register_refuses(self):
        self.refuses(b"\xff\xfe not UTF-8\n", "is not UTF-8")

    def test_missing_hashes_argument_exits_2(self):
        output = self.run_main(register(), refused=True, pass_hashes=False)
        self.assertIn("the following arguments are required: --hashes", output)


def main():
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    if not result.wasSuccessful():
        print(stream.getvalue())
        print(f"  FAIL  copy-baseline withdrawal cases: {len(result.failures)} failures, "
              f"{len(result.errors)} errors in {result.testsRun} tests")
        return 1
    print(f"  ok    {result.testsRun} copy-baseline --hashes cases: the pinned row, its digest and "
          f"its withdrawal and restore lines, each refusal leaving the fake root untouched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
