#!/usr/bin/env python3
"""Self-tests for the strict changelog validator in tools/check_changelog_format.py.

They exercise check_bytes(), parse_sections() and ChangelogFormatError against the validator
acceptance cases of the shared definitions, the embedded Unicode 16.0.0 tables at property
boundaries, and, when this runtime's unicodedata is version 16.0.0, every code point's general
category class. The tables are embedded, so the strict findings do not depend on the runtime's
Unicode version; the ASCII heading helper's fixtures stay in tools/test_changelog_format.py.
Deterministic and offline.
"""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_changelog_format as ccf  # noqa: E402

TITLE = b"# Changelog\n\n"
VALID = (TITLE
         + b"## 2026-12-02\n\n"
         + b"- Added `alpha.md`.\n"
         + "- Updated `beta.md` for Other Product `v2.0`, Product `1.0`, Product `1.1`.\n"
           .encode()
         + b"\n## 2026-11-30\n\n"
         + "- Updated `gamma.md` for \u1c89 Tool `\u1c89 9`.\n".encode())


def section(date, *bullets):
    return f"## {date}\n\n".encode() + b"".join(b.encode() + b"\n" for b in bullets)


def log(*sections):
    return TITLE + b"\n".join(sections)


class Valid(unittest.TestCase):
    def test_both_apis_accept_and_preserve_bytes(self):
        self.assertEqual(ccf.check_bytes(VALID), [])
        sections = ccf.parse_sections(VALID)
        self.assertIsInstance(sections, tuple)
        self.assertEqual([s.date for s in sections], ["2026-12-02", "2026-11-30"])
        self.assertEqual(sections[0].heading, b"## 2026-12-02\n\n")
        self.assertEqual(sections[0].bullets[0], ("alpha.md", b"- Added `alpha.md`.\n"))
        self.assertTrue(sections[0].bullets[1][1].endswith(b"`1.1`.\n"))
        self.assertEqual(sections[1].bullets[0][0], "gamma.md")
        rebuilt = TITLE + b"\n".join(s.heading + b"".join(b for _, b in s.bullets)
                                     for s in sections)
        self.assertEqual(rebuilt, VALID)
        with self.assertRaises(AttributeError):
            sections[0].date = "x"

    def test_distinct_versions_of_one_product(self):
        self.assertEqual(ccf.check_bytes(log(section(
            "2026-01-02", "- Added `a.md` for P `1`, P `2`."))), [])

    def test_heading_helper_unchanged(self):
        findings, headings = ccf.check(["## 2026-09-14", "", "- x"])
        self.assertEqual((findings, headings), ([], ["2026-09-14"]))
        self.assertTrue(ccf.HEADING.fullmatch("## 2026-09-14 \t"))


class Mutations(unittest.TestCase):
    def fails(self, data):
        found = ccf.check_bytes(data)
        self.assertTrue(found, data)
        with self.assertRaises(ccf.ChangelogFormatError) as raised:
            ccf.parse_sections(data)
        self.assertIsInstance(raised.exception, ValueError)
        self.assertEqual(list(raised.exception.diagnostics), found)
        for number, message in found:
            self.assertIsInstance(number, int)
            self.assertGreaterEqual(number, 1)
            self.assertIsInstance(message, str)
        return found

    def test_structure(self):
        good = section("2026-01-02", "- Added `a.md`.")
        for data in (
            b"# changelog\n\n" + good,                         # wrong title
            b"# Changelog\nIntro\n" + good,                    # introduction
            TITLE + b"Intro.\n\n" + good,                      # introduction prose
            TITLE + good + b"### Added\n",                     # nested heading
            TITLE + good + b"Prose.\n",                        # misplaced prose
            TITLE + b"## 2026-01-02\n- Added `a.md`.\n",       # no blank after heading
            TITLE + b"## 2026-01-02\n\n\n- Added `a.md`.\n",   # two blanks after heading
            log(good, b"\n" + section("2026-01-01", "- Added `a.md`.")),  # two separators
            TITLE + b"## 2026-01-02\n\n",                      # empty section
            TITLE,                                             # absent section
            b"# Changelog\n",                                  # absent section, no line 2
            log(section("2026-02-30", "- Added `a.md`.")),     # impossible date
            log(section("0000-01-01", "- Added `a.md`.")),     # year 0000
            log(section("2026-01-01", "- Added `a.md`."), good),  # ascending dates
            log(good, good),                                   # repeated date
            TITLE + good + b"\n",                              # trailing blank line
            log(section("2026-1-02", "- Added `a.md`.")),      # short date
            log(section("\uff12026-01-02", "- Added `a.md`.")),  # non-ASCII digit
        ):
            self.fails(data)

    def test_encoding_and_separators(self):
        good = log(section("2026-01-02", "- Added `a.md`."))
        self.fails(b"\xef\xbb\xbf" + good)
        self.fails(good[:-1] + b"\xff\n")
        self.fails(good[:-1])
        self.fails(b"")
        for sep in ("\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\u0085", "\u2028", "\u2029"):
            self.fails(log(section("2026-01-02", f"- Added `a.md`.{sep}")))

    def test_bullets(self):
        for bullet in (
            "- Removed `a.md`.", "- Added a.md.", "- Added `a.txt`.", "- Added `a b.md`.",
            "- Added `a.md`", "- Added  `a.md`.", "- Added `a.md` .", "- Added `a.md`.x",
            "- Added `a.md` for P `1`", "- Added `a.md` for P`1`.", "- Added `a.md` for P  `1`.",
            "- Added `a.md` for P `1`,Q `2`.", "- Added `a.md` for P `1` , Q `2`.",
            "- Added `a.md` for P `1`, P `1`.", "- Added `a.md` for Q `1`, P `1`.",
            "- Added `a.md` for P `2`, P `1`.", "- Added `a.md` for P, Q `1`.",
            "- Added `a.md` for  P `1`.", "- Added `a.md` for P `1 `.",
            "- Added `a.md` for P `` .", "- Added `a.md` for P `\x07`.",
            "- Added `a.md` for P `\ue000`.", "- Added `a.md` for P `\u0378`.",
            "- Added `a.md` for P `\u200b`.", "- Added `a.md` for \u00a0P `1`.",
        ):
            self.fails(log(section("2026-01-02", bullet)))

    def test_path_order(self):
        self.fails(log(section("2026-01-02", "- Added `b.md`.", "- Added `a.md`.")))
        self.fails(log(section("2026-01-02", "- Added `a.md`.", "- Updated `a.md`.")))
        self.assertEqual(ccf.check_bytes(log(section(
            "2026-01-02", "- Added `B.md`.", "- Added `a.md`."))), [])

    def test_whole_field_characters(self):
        for cp in (0x0301, 0x034F, 0x3164, 0xFFA0, 0x115F, 0xFE0F, 0x2800):
            ch = chr(cp)
            self.fails(log(section("2026-01-02", f"- Added `a.md` for {ch} `1`.")))
            self.fails(log(section("2026-01-02", f"- Added `a.md` for P `{ch}`.")))

    def test_banned_references(self):
        for bad in ("#12", "D-34"):
            self.fails(log(section("2026-01-02", f"- Added `a{bad}.md`.")))
            self.fails(log(section("2026-01-02", f"- Added `a.md` for P{bad} `1`.")))
            self.fails(log(section("2026-01-02", f"- Added `a.md` for P `{bad}`.")))
        self.assertEqual(ccf.check_bytes(log(section(
            "2026-01-02", "- Added `a.md` for d-1 Tool `#x`."))), [])

    def test_malformed_final_bullet(self):
        data = log(section("2026-01-03", "- Added `a.md`."),
                   section("2026-01-02", "- Added `a.md`.", "- Added `b.md` for P `1`,"))
        found = self.fails(data)
        self.assertEqual(found[-1][0], 10)


class Tables(unittest.TestCase):
    def test_white_space_boundaries(self):
        for cp in (0x09, 0x0D, 0x20, 0x85, 0xA0, 0x1680, 0x2000, 0x200A, 0x2028, 0x2029,
                   0x202F, 0x205F, 0x3000):
            self.assertTrue(ccf.white_space(cp), hex(cp))
        for cp in (0x08, 0x0E, 0x1F, 0x21, 0x84, 0x86, 0x167F, 0x1FFF, 0x200B, 0x180E, 0x2060,
                   0x3001, 0xFEFF, 0x10FFFF):
            self.assertFalse(ccf.white_space(cp), hex(cp))

    def test_default_ignorable_boundaries(self):
        for cp in (0xAD, 0x34F, 0x61C, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180F, 0x200B,
                   0x200F, 0x202A, 0x202E, 0x2060, 0x206F, 0x3164, 0xFE00, 0xFE0F, 0xFEFF,
                   0xFFA0, 0xFFF0, 0xFFF8, 0x1BCA0, 0x1BCA3, 0x1D173, 0x1D17A, 0xE0000, 0xE0FFF):
            self.assertTrue(ccf.default_ignorable(cp), hex(cp))
        for cp in (0xAC, 0xAE, 0x34E, 0x350, 0x115E, 0x1161, 0x17B3, 0x17B6, 0x180A, 0x1810,
                   0x200A, 0x2010, 0x205F, 0x2070, 0x3163, 0x3165, 0xFDFF, 0xFE10, 0xFFF9,
                   0x1BC9F, 0x1BCA4, 0x1D172, 0x1D17B, 0xDFFFF, 0xE1000, 0x2800):
            self.assertFalse(ccf.default_ignorable(cp), hex(cp))

    def test_category_boundaries(self):
        expect = {0x00: 0, 0x1F: 0, 0x20: 2, 0x21: 1, 0x7E: 1, 0x7F: 0, 0x9F: 0, 0xA0: 2,
                  0xAD: 0, 0x300: 2, 0x377: 1, 0x378: 0, 0x1C89: 1, 0x1C8A: 1, 0x1C8B: 0,
                  0x2800: 1, 0xD800: 0, 0xDFFF: 0, 0xE000: 0, 0xF8FF: 0, 0xFFFE: 0, 0x10FFFF: 0,
                  0x20000: 1, 0x2A6DF: 1, 0x2A6E0: 0}
        for cp, kind in expect.items():
            self.assertEqual(ccf.category_class(cp), kind, hex(cp))

    def test_against_runtime_unicodedata(self):
        if unicodedata.unidata_version != "16.0.0":
            self.skipTest(f"unicodedata is {unicodedata.unidata_version}, not 16.0.0")
        for cp in range(0x110000):
            major = unicodedata.category(chr(cp))[0]
            want = 0 if major == "C" else 1 if major in "LNPS" else 2
            self.assertEqual(ccf.category_class(cp), want, hex(cp))


def main():
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if not result.wasSuccessful():
        print(f"  FAIL  strict changelog validator self-test: {len(result.failures)} failures, "
              f"{len(result.errors)} errors")
        return 1
    skipped = f", {len(result.skipped)} skipped" if result.skipped else ""
    print(f"  ok    {result.testsRun} strict changelog validator cases{skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
