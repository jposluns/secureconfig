#!/usr/bin/env python3
"""Check the dated headings in CHANGELOG.md: a blank line after each, newest first, one per date.

WHAT THIS CATCHES: TODO row 3.45 records a `## YYYY-MM-DD` heading without a blank line
after it slipping through on 2026-10-23, and six older headings, for 2026-09-19 to
2026-09-14, lacked the blank line too. Nothing checked the file's dated headings, though
`latest_change()` in tools/version_basis.py reads the newest of them as the calendar bound
for every guide's `checked` field, and the file is read newest first. A date out of order,
or a second heading for one date, splits a day's changes across two places.

WHAT IT CHECKS, reading CHANGELOG.md as LF-separated lines:

- a dated heading is a line that is exactly `## YYYY-MM-DD`, with trailing spaces or tabs
  allowed, the shape `latest_change()` reads, so the two gates agree on which lines are
  dated headings in a changelog with no CR, which the carriage-return check below requires;
- the line after each dated heading is empty; a line holding only spaces or tabs is not,
  and neither is the end of the file;
- each dated heading names a calendar date older than the dated heading above it, so the
  headings are strictly descending;
- no date has two headings;
- a line that opens like a dated heading but is not exactly one fails, so a malformed
  heading cannot drop out of the three checks above. "Opens like" means up to three
  spaces, one or more `#`, optional spaces or tabs, then four digits and a hyphen, which
  covers `### 2026-09-14`, `##2026-09-14`, `## 2026-9-14`, `## 2026-09-14 (late)` and a
  heading ending in CR, so a CRLF-saved changelog fails on every dated heading;
- no line holds a carriage return: `latest_change()` reads with `read_text`, which ends a
  line at CR as well as at LF, so a lone CR before `## 2027-01-01` would start a dated
  heading that it reads and this gate never checks. One finding, at the first line holding
  a CR, gives the file's count;
- a changelog with no dated heading fails rather than passing vacuously.

An out-of-order heading is reported against the dated heading directly above it, so one
misplaced date yields one finding. Two adjacent headings for one date are reported as a
repeat only; a repeat further down is also out of order, and both findings are printed.

WHY A SEPARATE GATE rather than more checks in tools/check_changelog_prs.py: that gate reads
the git history and fails on a shallow clone by design, and its self-test builds throwaway
repositories. This one reads one file, so it answers the same way in any checkout, and a
history error cannot hide a format finding, or the reverse.

WHAT IT DOES NOT CHECK: fenced code blocks are not modelled, so a dated heading line inside
one is checked as a heading; that over-flags rather than under-flags, and CHANGELOG.md had
no fenced block when this gate was added. It does not check the bullets under a heading,
their length (the retired bullet-length gate checked that), or their order, the older `###`
subheadings, whether a date is the UTC date its changes landed
(the changelog's preamble says headings before 2026-09-27 were not held to one timezone),
or whether a date is in the future, which would need a clock this gate does not read.
A heading dated in another shape, such as `## 20260914` or `## 2026/09/14`, does not open
like a dated heading, so it passes unchecked; `latest_change()` does not read it either.

Deterministic and offline: it reads CHANGELOG.md only. A missing or non-UTF-8 file is an
error, not a pass.

THE STRICT VALIDATOR: check_bytes(data) and parse_sections(data) read raw changelog bytes
against the strict public format, one parser for both, with the Unicode 16.0.0 tables embedded
below and generated from the Unicode data files whose SHA-256 each table's comment records.
They do not change this CLI, which stays heading-only until the public format gate switches it.
"""
import bisect
import datetime
import re
import sys
from pathlib import Path
from typing import NamedTuple

CHANGELOG = "CHANGELOG.md"

# The dated-heading shape `latest_change()` in tools/version_basis.py reads.
HEADING = re.compile(r"## ([0-9]{4}-[0-9]{2}-[0-9]{2})[ \t]*")

# A line that opens like a dated heading. One that is not exactly a HEADING is a finding,
# so a malformed date heading cannot escape the blank-line, order and repeat checks.
LOOKS_DATED = re.compile(r" {0,3}#+[ \t]*[0-9]{4}-")


def check(lines):
    """Every finding for the given lines, as (line number, message), and the dated headings."""
    findings = []
    headings = []
    first_line = {}
    previous = None
    # `latest_change()` also ends a line at CR, so a CR could hide a heading it reads from
    # the checks below. One finding, at the first line holding a CR, covers the file.
    first_cr = next((number for number, line in enumerate(lines, 1) if "\r" in line), None)
    for number, line in enumerate(lines, 1):
        if number == first_cr:
            count = sum(text.count("\r") for text in lines)
            findings.append((number, f"this line holds a carriage return, the first of {count} "
                                     "in the file; `latest_change()` ends a line at CR, and "
                                     "this gate splits on LF alone"))
        match = HEADING.fullmatch(line)
        if not match:
            if LOOKS_DATED.match(line):
                findings.append((number, f"{line!r} opens like a dated heading but is not "
                                         "exactly `## YYYY-MM-DD`"))
            continue
        date = match.group(1)
        if number == len(lines):
            findings.append((number, f"`## {date}` is the last line; a blank line must follow it"))
        elif lines[number] != "":
            findings.append((number, f"`## {date}` is not followed by a blank line "
                                     f"(line {number + 1} is {lines[number][:60]!r})"))
        try:
            datetime.date.fromisoformat(date)
        except ValueError:
            findings.append((number, f"`## {date}` is not a calendar date"))
            continue
        headings.append(date)
        if date in first_line:
            findings.append((number, f"`## {date}` repeats the date of line {first_line[date]}; "
                                     "each date has one heading"))
        else:
            first_line[date] = number
        if previous is not None and date > previous[1]:
            findings.append((number, f"`## {date}` is newer than `## {previous[1]}` at line "
                                     f"{previous[0]}; dated headings must be strictly descending"))
        previous = (number, date)
    return findings, headings



# White_Space, from PropList.txt of Unicode 16.0.0,
# SHA-256 53d614508e2a0b2305a8aa21cd60d993de9326cdf65993660dfcce4503548583.
# Inclusive code point ranges, generated from that file and verified against it.
WHITE_SPACE = (
    (0x0009, 0x000D), (0x0020, 0x0020), (0x0085, 0x0085), (0x00A0, 0x00A0), (0x1680, 0x1680),
    (0x2000, 0x200A), (0x2028, 0x2029), (0x202F, 0x202F), (0x205F, 0x205F), (0x3000, 0x3000),
)

# Default_Ignorable_Code_Point, from DerivedCoreProperties.txt of Unicode 16.0.0,
# SHA-256 39d35161f2954497f69e08bdb9e701493f476a3d30222de20028feda36c1dabd.
# Inclusive code point ranges, generated from that file and verified against it.
DEFAULT_IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5),
    (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
    (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)

# General category classes, from UnicodeData.txt of Unicode 16.0.0,
# SHA-256 ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f.
# Each token is START:CLASS, a hexadecimal code point where a run of one class begins, through
# the code point before the next token. Class 0 is every C category (Cc, Cf, Cn, Co, Cs), with
# unlisted code points as Cn; class 1 is L, N, P or S; class 2 is M or Z. Generated from that
# file, including its First and Last range pairs, and verified against it.
CATEGORY_RUNS = (
    "0:0 20:2 21:1 7F:0 A0:2 A1:1 AD:0 AE:1 300:2 370:1 378:0 37A:1 380:0 384:1 38B:0 38C:1 "
    "38D:0 38E:1 3A2:0 3A3:1 483:2 48A:1 530:0 531:1 557:0 559:1 58B:0 58D:1 590:0 591:2 "
    "5BE:1 5BF:2 5C0:1 5C1:2 5C3:1 5C4:2 5C6:1 5C7:2 5C8:0 5D0:1 5EB:0 5EF:1 5F5:0 606:1 "
    "610:2 61B:1 61C:0 61D:1 64B:2 660:1 670:2 671:1 6D6:2 6DD:0 6DE:1 6DF:2 6E5:1 6E7:2 "
    "6E9:1 6EA:2 6EE:1 70E:0 710:1 711:2 712:1 730:2 74B:0 74D:1 7A6:2 7B1:1 7B2:0 7C0:1 "
    "7EB:2 7F4:1 7FB:0 7FD:2 7FE:1 816:2 81A:1 81B:2 824:1 825:2 828:1 829:2 82E:0 830:1 "
    "83F:0 840:1 859:2 85C:0 85E:1 85F:0 860:1 86B:0 870:1 88F:0 897:2 8A0:1 8CA:2 8E2:0 "
    "8E3:2 904:1 93A:2 93D:1 93E:2 950:1 951:2 958:1 962:2 964:1 981:2 984:0 985:1 98D:0 "
    "98F:1 991:0 993:1 9A9:0 9AA:1 9B1:0 9B2:1 9B3:0 9B6:1 9BA:0 9BC:2 9BD:1 9BE:2 9C5:0 "
    "9C7:2 9C9:0 9CB:2 9CE:1 9CF:0 9D7:2 9D8:0 9DC:1 9DE:0 9DF:1 9E2:2 9E4:0 9E6:1 9FE:2 "
    "9FF:0 A01:2 A04:0 A05:1 A0B:0 A0F:1 A11:0 A13:1 A29:0 A2A:1 A31:0 A32:1 A34:0 A35:1 "
    "A37:0 A38:1 A3A:0 A3C:2 A3D:0 A3E:2 A43:0 A47:2 A49:0 A4B:2 A4E:0 A51:2 A52:0 A59:1 "
    "A5D:0 A5E:1 A5F:0 A66:1 A70:2 A72:1 A75:2 A76:1 A77:0 A81:2 A84:0 A85:1 A8E:0 A8F:1 "
    "A92:0 A93:1 AA9:0 AAA:1 AB1:0 AB2:1 AB4:0 AB5:1 ABA:0 ABC:2 ABD:1 ABE:2 AC6:0 AC7:2 "
    "ACA:0 ACB:2 ACE:0 AD0:1 AD1:0 AE0:1 AE2:2 AE4:0 AE6:1 AF2:0 AF9:1 AFA:2 B00:0 B01:2 "
    "B04:0 B05:1 B0D:0 B0F:1 B11:0 B13:1 B29:0 B2A:1 B31:0 B32:1 B34:0 B35:1 B3A:0 B3C:2 "
    "B3D:1 B3E:2 B45:0 B47:2 B49:0 B4B:2 B4E:0 B55:2 B58:0 B5C:1 B5E:0 B5F:1 B62:2 B64:0 "
    "B66:1 B78:0 B82:2 B83:1 B84:0 B85:1 B8B:0 B8E:1 B91:0 B92:1 B96:0 B99:1 B9B:0 B9C:1 "
    "B9D:0 B9E:1 BA0:0 BA3:1 BA5:0 BA8:1 BAB:0 BAE:1 BBA:0 BBE:2 BC3:0 BC6:2 BC9:0 BCA:2 "
    "BCE:0 BD0:1 BD1:0 BD7:2 BD8:0 BE6:1 BFB:0 C00:2 C05:1 C0D:0 C0E:1 C11:0 C12:1 C29:0 "
    "C2A:1 C3A:0 C3C:2 C3D:1 C3E:2 C45:0 C46:2 C49:0 C4A:2 C4E:0 C55:2 C57:0 C58:1 C5B:0 "
    "C5D:1 C5E:0 C60:1 C62:2 C64:0 C66:1 C70:0 C77:1 C81:2 C84:1 C8D:0 C8E:1 C91:0 C92:1 "
    "CA9:0 CAA:1 CB4:0 CB5:1 CBA:0 CBC:2 CBD:1 CBE:2 CC5:0 CC6:2 CC9:0 CCA:2 CCE:0 CD5:2 "
    "CD7:0 CDD:1 CDF:0 CE0:1 CE2:2 CE4:0 CE6:1 CF0:0 CF1:1 CF3:2 CF4:0 D00:2 D04:1 D0D:0 "
    "D0E:1 D11:0 D12:1 D3B:2 D3D:1 D3E:2 D45:0 D46:2 D49:0 D4A:2 D4E:1 D50:0 D54:1 D57:2 "
    "D58:1 D62:2 D64:0 D66:1 D80:0 D81:2 D84:0 D85:1 D97:0 D9A:1 DB2:0 DB3:1 DBC:0 DBD:1 "
    "DBE:0 DC0:1 DC7:0 DCA:2 DCB:0 DCF:2 DD5:0 DD6:2 DD7:0 DD8:2 DE0:0 DE6:1 DF0:0 DF2:2 "
    "DF4:1 DF5:0 E01:1 E31:2 E32:1 E34:2 E3B:0 E3F:1 E47:2 E4F:1 E5C:0 E81:1 E83:0 E84:1 "
    "E85:0 E86:1 E8B:0 E8C:1 EA4:0 EA5:1 EA6:0 EA7:1 EB1:2 EB2:1 EB4:2 EBD:1 EBE:0 EC0:1 "
    "EC5:0 EC6:1 EC7:0 EC8:2 ECF:0 ED0:1 EDA:0 EDC:1 EE0:0 F00:1 F18:2 F1A:1 F35:2 F36:1 "
    "F37:2 F38:1 F39:2 F3A:1 F3E:2 F40:1 F48:0 F49:1 F6D:0 F71:2 F85:1 F86:2 F88:1 F8D:2 "
    "F98:0 F99:2 FBD:0 FBE:1 FC6:2 FC7:1 FCD:0 FCE:1 FDB:0 1000:1 102B:2 103F:1 1056:2 "
    "105A:1 105E:2 1061:1 1062:2 1065:1 1067:2 106E:1 1071:2 1075:1 1082:2 108E:1 108F:2 "
    "1090:1 109A:2 109E:1 10C6:0 10C7:1 10C8:0 10CD:1 10CE:0 10D0:1 1249:0 124A:1 124E:0 "
    "1250:1 1257:0 1258:1 1259:0 125A:1 125E:0 1260:1 1289:0 128A:1 128E:0 1290:1 12B1:0 "
    "12B2:1 12B6:0 12B8:1 12BF:0 12C0:1 12C1:0 12C2:1 12C6:0 12C8:1 12D7:0 12D8:1 1311:0 "
    "1312:1 1316:0 1318:1 135B:0 135D:2 1360:1 137D:0 1380:1 139A:0 13A0:1 13F6:0 13F8:1 "
    "13FE:0 1400:1 1680:2 1681:1 169D:0 16A0:1 16F9:0 1700:1 1712:2 1716:0 171F:1 1732:2 "
    "1735:1 1737:0 1740:1 1752:2 1754:0 1760:1 176D:0 176E:1 1771:0 1772:2 1774:0 1780:1 "
    "17B4:2 17D4:1 17DD:2 17DE:0 17E0:1 17EA:0 17F0:1 17FA:0 1800:1 180B:2 180E:0 180F:2 "
    "1810:1 181A:0 1820:1 1879:0 1880:1 1885:2 1887:1 18A9:2 18AA:1 18AB:0 18B0:1 18F6:0 "
    "1900:1 191F:0 1920:2 192C:0 1930:2 193C:0 1940:1 1941:0 1944:1 196E:0 1970:1 1975:0 "
    "1980:1 19AC:0 19B0:1 19CA:0 19D0:1 19DB:0 19DE:1 1A17:2 1A1C:0 1A1E:1 1A55:2 1A5F:0 "
    "1A60:2 1A7D:0 1A7F:2 1A80:1 1A8A:0 1A90:1 1A9A:0 1AA0:1 1AAE:0 1AB0:2 1ACF:0 1B00:2 "
    "1B05:1 1B34:2 1B45:1 1B4D:0 1B4E:1 1B6B:2 1B74:1 1B80:2 1B83:1 1BA1:2 1BAE:1 1BE6:2 "
    "1BF4:0 1BFC:1 1C24:2 1C38:0 1C3B:1 1C4A:0 1C4D:1 1C8B:0 1C90:1 1CBB:0 1CBD:1 1CC8:0 "
    "1CD0:2 1CD3:1 1CD4:2 1CE9:1 1CED:2 1CEE:1 1CF4:2 1CF5:1 1CF7:2 1CFA:1 1CFB:0 1D00:1 "
    "1DC0:2 1E00:1 1F16:0 1F18:1 1F1E:0 1F20:1 1F46:0 1F48:1 1F4E:0 1F50:1 1F58:0 1F59:1 "
    "1F5A:0 1F5B:1 1F5C:0 1F5D:1 1F5E:0 1F5F:1 1F7E:0 1F80:1 1FB5:0 1FB6:1 1FC5:0 1FC6:1 "
    "1FD4:0 1FD6:1 1FDC:0 1FDD:1 1FF0:0 1FF2:1 1FF5:0 1FF6:1 1FFF:0 2000:2 200B:0 2010:1 "
    "2028:2 202A:0 202F:2 2030:1 205F:2 2060:0 2070:1 2072:0 2074:1 208F:0 2090:1 209D:0 "
    "20A0:1 20C1:0 20D0:2 20F1:0 2100:1 218C:0 2190:1 242A:0 2440:1 244B:0 2460:1 2B74:0 "
    "2B76:1 2B96:0 2B97:1 2CEF:2 2CF2:1 2CF4:0 2CF9:1 2D26:0 2D27:1 2D28:0 2D2D:1 2D2E:0 "
    "2D30:1 2D68:0 2D6F:1 2D71:0 2D7F:2 2D80:1 2D97:0 2DA0:1 2DA7:0 2DA8:1 2DAF:0 2DB0:1 "
    "2DB7:0 2DB8:1 2DBF:0 2DC0:1 2DC7:0 2DC8:1 2DCF:0 2DD0:1 2DD7:0 2DD8:1 2DDF:0 2DE0:2 "
    "2E00:1 2E5E:0 2E80:1 2E9A:0 2E9B:1 2EF4:0 2F00:1 2FD6:0 2FF0:1 3000:2 3001:1 302A:2 "
    "3030:1 3040:0 3041:1 3097:0 3099:2 309B:1 3100:0 3105:1 3130:0 3131:1 318F:0 3190:1 "
    "31E6:0 31EF:1 321F:0 3220:1 A48D:0 A490:1 A4C7:0 A4D0:1 A62C:0 A640:1 A66F:2 A673:1 "
    "A674:2 A67E:1 A69E:2 A6A0:1 A6F0:2 A6F2:1 A6F8:0 A700:1 A7CE:0 A7D0:1 A7D2:0 A7D3:1 "
    "A7D4:0 A7D5:1 A7DD:0 A7F2:1 A802:2 A803:1 A806:2 A807:1 A80B:2 A80C:1 A823:2 A828:1 "
    "A82C:2 A82D:0 A830:1 A83A:0 A840:1 A878:0 A880:2 A882:1 A8B4:2 A8C6:0 A8CE:1 A8DA:0 "
    "A8E0:2 A8F2:1 A8FF:2 A900:1 A926:2 A92E:1 A947:2 A954:0 A95F:1 A97D:0 A980:2 A984:1 "
    "A9B3:2 A9C1:1 A9CE:0 A9CF:1 A9DA:0 A9DE:1 A9E5:2 A9E6:1 A9FF:0 AA00:1 AA29:2 AA37:0 "
    "AA40:1 AA43:2 AA44:1 AA4C:2 AA4E:0 AA50:1 AA5A:0 AA5C:1 AA7B:2 AA7E:1 AAB0:2 AAB1:1 "
    "AAB2:2 AAB5:1 AAB7:2 AAB9:1 AABE:2 AAC0:1 AAC1:2 AAC2:1 AAC3:0 AADB:1 AAEB:2 AAF0:1 "
    "AAF5:2 AAF7:0 AB01:1 AB07:0 AB09:1 AB0F:0 AB11:1 AB17:0 AB20:1 AB27:0 AB28:1 AB2F:0 "
    "AB30:1 AB6C:0 AB70:1 ABE3:2 ABEB:1 ABEC:2 ABEE:0 ABF0:1 ABFA:0 AC00:1 D7A4:0 D7B0:1 "
    "D7C7:0 D7CB:1 D7FC:0 F900:1 FA6E:0 FA70:1 FADA:0 FB00:1 FB07:0 FB13:1 FB18:0 FB1D:1 "
    "FB1E:2 FB1F:1 FB37:0 FB38:1 FB3D:0 FB3E:1 FB3F:0 FB40:1 FB42:0 FB43:1 FB45:0 FB46:1 "
    "FBC3:0 FBD3:1 FD90:0 FD92:1 FDC8:0 FDCF:1 FDD0:0 FDF0:1 FE00:2 FE10:1 FE1A:0 FE20:2 "
    "FE30:1 FE53:0 FE54:1 FE67:0 FE68:1 FE6C:0 FE70:1 FE75:0 FE76:1 FEFD:0 FF01:1 FFBF:0 "
    "FFC2:1 FFC8:0 FFCA:1 FFD0:0 FFD2:1 FFD8:0 FFDA:1 FFDD:0 FFE0:1 FFE7:0 FFE8:1 FFEF:0 "
    "FFFC:1 FFFE:0 10000:1 1000C:0 1000D:1 10027:0 10028:1 1003B:0 1003C:1 1003E:0 1003F:1 "
    "1004E:0 10050:1 1005E:0 10080:1 100FB:0 10100:1 10103:0 10107:1 10134:0 10137:1 1018F:0 "
    "10190:1 1019D:0 101A0:1 101A1:0 101D0:1 101FD:2 101FE:0 10280:1 1029D:0 102A0:1 102D1:0 "
    "102E0:2 102E1:1 102FC:0 10300:1 10324:0 1032D:1 1034B:0 10350:1 10376:2 1037B:0 10380:1 "
    "1039E:0 1039F:1 103C4:0 103C8:1 103D6:0 10400:1 1049E:0 104A0:1 104AA:0 104B0:1 104D4:0 "
    "104D8:1 104FC:0 10500:1 10528:0 10530:1 10564:0 1056F:1 1057B:0 1057C:1 1058B:0 1058C:1 "
    "10593:0 10594:1 10596:0 10597:1 105A2:0 105A3:1 105B2:0 105B3:1 105BA:0 105BB:1 105BD:0 "
    "105C0:1 105F4:0 10600:1 10737:0 10740:1 10756:0 10760:1 10768:0 10780:1 10786:0 10787:1 "
    "107B1:0 107B2:1 107BB:0 10800:1 10806:0 10808:1 10809:0 1080A:1 10836:0 10837:1 10839:0 "
    "1083C:1 1083D:0 1083F:1 10856:0 10857:1 1089F:0 108A7:1 108B0:0 108E0:1 108F3:0 108F4:1 "
    "108F6:0 108FB:1 1091C:0 1091F:1 1093A:0 1093F:1 10940:0 10980:1 109B8:0 109BC:1 109D0:0 "
    "109D2:1 10A01:2 10A04:0 10A05:2 10A07:0 10A0C:2 10A10:1 10A14:0 10A15:1 10A18:0 10A19:1 "
    "10A36:0 10A38:2 10A3B:0 10A3F:2 10A40:1 10A49:0 10A50:1 10A59:0 10A60:1 10AA0:0 10AC0:1 "
    "10AE5:2 10AE7:0 10AEB:1 10AF7:0 10B00:1 10B36:0 10B39:1 10B56:0 10B58:1 10B73:0 10B78:1 "
    "10B92:0 10B99:1 10B9D:0 10BA9:1 10BB0:0 10C00:1 10C49:0 10C80:1 10CB3:0 10CC0:1 10CF3:0 "
    "10CFA:1 10D24:2 10D28:0 10D30:1 10D3A:0 10D40:1 10D66:0 10D69:2 10D6E:1 10D86:0 10D8E:1 "
    "10D90:0 10E60:1 10E7F:0 10E80:1 10EAA:0 10EAB:2 10EAD:1 10EAE:0 10EB0:1 10EB2:0 10EC2:1 "
    "10EC5:0 10EFC:2 10F00:1 10F28:0 10F30:1 10F46:2 10F51:1 10F5A:0 10F70:1 10F82:2 10F86:1 "
    "10F8A:0 10FB0:1 10FCC:0 10FE0:1 10FF7:0 11000:2 11003:1 11038:2 11047:1 1104E:0 11052:1 "
    "11070:2 11071:1 11073:2 11075:1 11076:0 1107F:2 11083:1 110B0:2 110BB:1 110BD:0 110BE:1 "
    "110C2:2 110C3:0 110D0:1 110E9:0 110F0:1 110FA:0 11100:2 11103:1 11127:2 11135:0 11136:1 "
    "11145:2 11147:1 11148:0 11150:1 11173:2 11174:1 11177:0 11180:2 11183:1 111B3:2 111C1:1 "
    "111C9:2 111CD:1 111CE:2 111D0:1 111E0:0 111E1:1 111F5:0 11200:1 11212:0 11213:1 1122C:2 "
    "11238:1 1123E:2 1123F:1 11241:2 11242:0 11280:1 11287:0 11288:1 11289:0 1128A:1 1128E:0 "
    "1128F:1 1129E:0 1129F:1 112AA:0 112B0:1 112DF:2 112EB:0 112F0:1 112FA:0 11300:2 11304:0 "
    "11305:1 1130D:0 1130F:1 11311:0 11313:1 11329:0 1132A:1 11331:0 11332:1 11334:0 11335:1 "
    "1133A:0 1133B:2 1133D:1 1133E:2 11345:0 11347:2 11349:0 1134B:2 1134E:0 11350:1 11351:0 "
    "11357:2 11358:0 1135D:1 11362:2 11364:0 11366:2 1136D:0 11370:2 11375:0 11380:1 1138A:0 "
    "1138B:1 1138C:0 1138E:1 1138F:0 11390:1 113B6:0 113B7:1 113B8:2 113C1:0 113C2:2 113C3:0 "
    "113C5:2 113C6:0 113C7:2 113CB:0 113CC:2 113D1:1 113D2:2 113D3:1 113D6:0 113D7:1 113D9:0 "
    "113E1:2 113E3:0 11400:1 11435:2 11447:1 1145C:0 1145D:1 1145E:2 1145F:1 11462:0 11480:1 "
    "114B0:2 114C4:1 114C8:0 114D0:1 114DA:0 11580:1 115AF:2 115B6:0 115B8:2 115C1:1 115DC:2 "
    "115DE:0 11600:1 11630:2 11641:1 11645:0 11650:1 1165A:0 11660:1 1166D:0 11680:1 116AB:2 "
    "116B8:1 116BA:0 116C0:1 116CA:0 116D0:1 116E4:0 11700:1 1171B:0 1171D:2 1172C:0 11730:1 "
    "11747:0 11800:1 1182C:2 1183B:1 1183C:0 118A0:1 118F3:0 118FF:1 11907:0 11909:1 1190A:0 "
    "1190C:1 11914:0 11915:1 11917:0 11918:1 11930:2 11936:0 11937:2 11939:0 1193B:2 1193F:1 "
    "11940:2 11941:1 11942:2 11944:1 11947:0 11950:1 1195A:0 119A0:1 119A8:0 119AA:1 119D1:2 "
    "119D8:0 119DA:2 119E1:1 119E4:2 119E5:0 11A00:1 11A01:2 11A0B:1 11A33:2 11A3A:1 11A3B:2 "
    "11A3F:1 11A47:2 11A48:0 11A50:1 11A51:2 11A5C:1 11A8A:2 11A9A:1 11AA3:0 11AB0:1 11AF9:0 "
    "11B00:1 11B0A:0 11BC0:1 11BE2:0 11BF0:1 11BFA:0 11C00:1 11C09:0 11C0A:1 11C2F:2 11C37:0 "
    "11C38:2 11C40:1 11C46:0 11C50:1 11C6D:0 11C70:1 11C90:0 11C92:2 11CA8:0 11CA9:2 11CB7:0 "
    "11D00:1 11D07:0 11D08:1 11D0A:0 11D0B:1 11D31:2 11D37:0 11D3A:2 11D3B:0 11D3C:2 11D3E:0 "
    "11D3F:2 11D46:1 11D47:2 11D48:0 11D50:1 11D5A:0 11D60:1 11D66:0 11D67:1 11D69:0 11D6A:1 "
    "11D8A:2 11D8F:0 11D90:2 11D92:0 11D93:2 11D98:1 11D99:0 11DA0:1 11DAA:0 11EE0:1 11EF3:2 "
    "11EF7:1 11EF9:0 11F00:2 11F02:1 11F03:2 11F04:1 11F11:0 11F12:1 11F34:2 11F3B:0 11F3E:2 "
    "11F43:1 11F5A:2 11F5B:0 11FB0:1 11FB1:0 11FC0:1 11FF2:0 11FFF:1 1239A:0 12400:1 1246F:0 "
    "12470:1 12475:0 12480:1 12544:0 12F90:1 12FF3:0 13000:1 13430:0 13440:2 13441:1 13447:2 "
    "13456:0 13460:1 143FB:0 14400:1 14647:0 16100:1 1611E:2 16130:1 1613A:0 16800:1 16A39:0 "
    "16A40:1 16A5F:0 16A60:1 16A6A:0 16A6E:1 16ABF:0 16AC0:1 16ACA:0 16AD0:1 16AEE:0 16AF0:2 "
    "16AF5:1 16AF6:0 16B00:1 16B30:2 16B37:1 16B46:0 16B50:1 16B5A:0 16B5B:1 16B62:0 16B63:1 "
    "16B78:0 16B7D:1 16B90:0 16D40:1 16D7A:0 16E40:1 16E9B:0 16F00:1 16F4B:0 16F4F:2 16F50:1 "
    "16F51:2 16F88:0 16F8F:2 16F93:1 16FA0:0 16FE0:1 16FE4:2 16FE5:0 16FF0:2 16FF2:0 17000:1 "
    "187F8:0 18800:1 18CD6:0 18CFF:1 18D09:0 1AFF0:1 1AFF4:0 1AFF5:1 1AFFC:0 1AFFD:1 1AFFF:0 "
    "1B000:1 1B123:0 1B132:1 1B133:0 1B150:1 1B153:0 1B155:1 1B156:0 1B164:1 1B168:0 1B170:1 "
    "1B2FC:0 1BC00:1 1BC6B:0 1BC70:1 1BC7D:0 1BC80:1 1BC89:0 1BC90:1 1BC9A:0 1BC9C:1 1BC9D:2 "
    "1BC9F:1 1BCA0:0 1CC00:1 1CCFA:0 1CD00:1 1CEB4:0 1CF00:2 1CF2E:0 1CF30:2 1CF47:0 1CF50:1 "
    "1CFC4:0 1D000:1 1D0F6:0 1D100:1 1D127:0 1D129:1 1D165:2 1D16A:1 1D16D:2 1D173:0 1D17B:2 "
    "1D183:1 1D185:2 1D18C:1 1D1AA:2 1D1AE:1 1D1EB:0 1D200:1 1D242:2 1D245:1 1D246:0 1D2C0:1 "
    "1D2D4:0 1D2E0:1 1D2F4:0 1D300:1 1D357:0 1D360:1 1D379:0 1D400:1 1D455:0 1D456:1 1D49D:0 "
    "1D49E:1 1D4A0:0 1D4A2:1 1D4A3:0 1D4A5:1 1D4A7:0 1D4A9:1 1D4AD:0 1D4AE:1 1D4BA:0 1D4BB:1 "
    "1D4BC:0 1D4BD:1 1D4C4:0 1D4C5:1 1D506:0 1D507:1 1D50B:0 1D50D:1 1D515:0 1D516:1 1D51D:0 "
    "1D51E:1 1D53A:0 1D53B:1 1D53F:0 1D540:1 1D545:0 1D546:1 1D547:0 1D54A:1 1D551:0 1D552:1 "
    "1D6A6:0 1D6A8:1 1D7CC:0 1D7CE:1 1DA00:2 1DA37:1 1DA3B:2 1DA6D:1 1DA75:2 1DA76:1 1DA84:2 "
    "1DA85:1 1DA8C:0 1DA9B:2 1DAA0:0 1DAA1:2 1DAB0:0 1DF00:1 1DF1F:0 1DF25:1 1DF2B:0 1E000:2 "
    "1E007:0 1E008:2 1E019:0 1E01B:2 1E022:0 1E023:2 1E025:0 1E026:2 1E02B:0 1E030:1 1E06E:0 "
    "1E08F:2 1E090:0 1E100:1 1E12D:0 1E130:2 1E137:1 1E13E:0 1E140:1 1E14A:0 1E14E:1 1E150:0 "
    "1E290:1 1E2AE:2 1E2AF:0 1E2C0:1 1E2EC:2 1E2F0:1 1E2FA:0 1E2FF:1 1E300:0 1E4D0:1 1E4EC:2 "
    "1E4F0:1 1E4FA:0 1E5D0:1 1E5EE:2 1E5F0:1 1E5FB:0 1E5FF:1 1E600:0 1E7E0:1 1E7E7:0 1E7E8:1 "
    "1E7EC:0 1E7ED:1 1E7EF:0 1E7F0:1 1E7FF:0 1E800:1 1E8C5:0 1E8C7:1 1E8D0:2 1E8D7:0 1E900:1 "
    "1E944:2 1E94B:1 1E94C:0 1E950:1 1E95A:0 1E95E:1 1E960:0 1EC71:1 1ECB5:0 1ED01:1 1ED3E:0 "
    "1EE00:1 1EE04:0 1EE05:1 1EE20:0 1EE21:1 1EE23:0 1EE24:1 1EE25:0 1EE27:1 1EE28:0 1EE29:1 "
    "1EE33:0 1EE34:1 1EE38:0 1EE39:1 1EE3A:0 1EE3B:1 1EE3C:0 1EE42:1 1EE43:0 1EE47:1 1EE48:0 "
    "1EE49:1 1EE4A:0 1EE4B:1 1EE4C:0 1EE4D:1 1EE50:0 1EE51:1 1EE53:0 1EE54:1 1EE55:0 1EE57:1 "
    "1EE58:0 1EE59:1 1EE5A:0 1EE5B:1 1EE5C:0 1EE5D:1 1EE5E:0 1EE5F:1 1EE60:0 1EE61:1 1EE63:0 "
    "1EE64:1 1EE65:0 1EE67:1 1EE6B:0 1EE6C:1 1EE73:0 1EE74:1 1EE78:0 1EE79:1 1EE7D:0 1EE7E:1 "
    "1EE7F:0 1EE80:1 1EE8A:0 1EE8B:1 1EE9C:0 1EEA1:1 1EEA4:0 1EEA5:1 1EEAA:0 1EEAB:1 1EEBC:0 "
    "1EEF0:1 1EEF2:0 1F000:1 1F02C:0 1F030:1 1F094:0 1F0A0:1 1F0AF:0 1F0B1:1 1F0C0:0 1F0C1:1 "
    "1F0D0:0 1F0D1:1 1F0F6:0 1F100:1 1F1AE:0 1F1E6:1 1F203:0 1F210:1 1F23C:0 1F240:1 1F249:0 "
    "1F250:1 1F252:0 1F260:1 1F266:0 1F300:1 1F6D8:0 1F6DC:1 1F6ED:0 1F6F0:1 1F6FD:0 1F700:1 "
    "1F777:0 1F77B:1 1F7DA:0 1F7E0:1 1F7EC:0 1F7F0:1 1F7F1:0 1F800:1 1F80C:0 1F810:1 1F848:0 "
    "1F850:1 1F85A:0 1F860:1 1F888:0 1F890:1 1F8AE:0 1F8B0:1 1F8BC:0 1F8C0:1 1F8C2:0 1F900:1 "
    "1FA54:0 1FA60:1 1FA6E:0 1FA70:1 1FA7D:0 1FA80:1 1FA8A:0 1FA8F:1 1FAC7:0 1FACE:1 1FADD:0 "
    "1FADF:1 1FAEA:0 1FAF0:1 1FAF9:0 1FB00:1 1FB93:0 1FB94:1 1FBFA:0 20000:1 2A6E0:0 2A700:1 "
    "2B73A:0 2B740:1 2B81E:0 2B820:1 2CEA2:0 2CEB0:1 2EBE1:0 2EBF0:1 2EE5E:0 2F800:1 2FA1E:0 "
    "30000:1 3134B:0 31350:1 323B0:0 E0100:2 E01F0:0 "
)


# THE STRICT FORMAT. check_bytes() and parse_sections() share one parser, _parse(), for the
# strict public format of plan-core's SHARED DEFINITIONS: strict UTF-8 without a BOM, LF line
# ends only, `# Changelog`, one empty line, then date sections of a `## YYYY-MM-DD` heading, one
# empty line and one or more bullets, one empty line between sections, and the last bullet's LF
# ending the file. A bullet is ``- Added `path`.`` or ``- Updated `path`.``, either optionally
# with ` for ` and product/version pairs. The ASCII heading helper above, HEADING and check(),
# stays independent of these rules and of the Unicode tables below.

class ChangelogFormatError(ValueError):
    """Changelog bytes break the strict format; diagnostics holds (line, message) in order."""

    def __init__(self, diagnostics):
        self.diagnostics = tuple(diagnostics)
        first = self.diagnostics[0] if self.diagnostics else (None, "invalid changelog")
        super().__init__(f"{CHANGELOG}:{first[0]}: {first[1]}")


class Section(NamedTuple):
    """One date section: its date, the exact heading line and the empty line after it as
    bytes, and its bullets as (path, bullet bytes with the final LF) in file order."""
    date: str
    heading: bytes
    bullets: tuple


TITLE = "# Changelog"
STRICT_HEADING = re.compile(r"## ([0-9]{4})-([0-9]{2})-([0-9]{2})", re.ASCII)
PATH = re.compile(r"[A-Za-z0-9._+@-]+\.md", re.ASCII)
BULLET_START = re.compile(r"- (Added|Updated) `([^`]*)`", re.ASCII)
BANNED = re.compile(r"#[0-9]+|D-[0-9]+", re.ASCII)
# CR, VT, FF, U+001C to U+001E, NEL, LS and PS; LF alone ends a line.
SEPARATORS = re.compile("[\r\x0b\x0c\x1c-\x1e" + chr(0x85) + chr(0x2028) + chr(0x2029) + "]")
BRAILLE_BLANK = 0x2800


def _in_ranges(table, cp):
    i = bisect.bisect_right(table, (cp, 0x10FFFF)) - 1
    return i >= 0 and table[i][0] <= cp <= table[i][1]


def white_space(cp):
    """Whether code point cp has the Unicode 16.0.0 White_Space property."""
    return _in_ranges(WHITE_SPACE, cp)


def default_ignorable(cp):
    """Whether code point cp has the Unicode 16.0.0 Default_Ignorable_Code_Point property."""
    return _in_ranges(DEFAULT_IGNORABLE, cp)


def _runs():
    starts, classes = [], []
    for token in CATEGORY_RUNS.split():
        start, _, kind = token.partition(":")
        starts.append(int(start, 16))
        classes.append(int(kind))
    return tuple(starts), tuple(classes)


_RUN_STARTS, _RUN_CLASSES = _runs()


def category_class(cp):
    """0 for a Unicode 16.0.0 C category, 1 for L, N, P or S, 2 for M or Z."""
    return _RUN_CLASSES[bisect.bisect_right(_RUN_STARTS, cp) - 1]


def field_problem(text, product):
    """Why a product (product=True) or version field breaks the shared rules, or None."""
    what = "product" if product else "version"
    if not text:
        return f"the {what} is empty"
    if "`" in text:
        return f"the {what} {text!r} holds a backtick"
    if product and "," in text:
        return f"the product {text!r} holds an ASCII comma"
    if white_space(ord(text[0])) or white_space(ord(text[-1])):
        return f"the {what} {text!r} has leading or trailing White_Space"
    for ch in text:
        if category_class(ord(ch)) == 0:
            return f"the {what} {text!r} holds U+{ord(ch):04X}, in category Cc, Cf, Cn, Co or Cs"
    if not any(category_class(ord(ch)) == 1 and not default_ignorable(ord(ch))
               and ord(ch) != BRAILLE_BLANK for ch in text):
        return (f"the {what} {text!r} has no letter, number, punctuation or symbol outside "
                "Default_Ignorable_Code_Point and U+2800")
    return None


def _bullet(line):
    """(path, problem) for one bullet line without its LF; problem is None when it is valid."""
    m = BULLET_START.match(line)
    if not m:
        return None, f"{line[:60]!r} is not ``- Added `path`...`` or ``- Updated `path`...``"
    path = m.group(2)
    if not PATH.fullmatch(path):
        return path, f"the path {path!r} does not match [A-Za-z0-9._+@-]+\\.md"
    rest = line[m.end():]
    if rest == ".":
        return path, None
    if not rest.startswith(" for ") or not rest.endswith("."):
        return path, "after the path a bullet has `.` or ` for ` pairs and a final `.`"
    body, pairs = rest[len(" for "):-1], []
    while True:
        tick = body.find("`")
        if tick < 1 or body[tick - 1] != " ":
            return path, "each product is followed by one space and a backtick-quoted version"
        product = body[:tick - 1]
        close = body.find("`", tick + 1)
        if close < 0:
            return path, "a version's backtick is not closed"
        version = body[tick + 1:close]
        for text, is_product in ((product, True), (version, False)):
            problem = field_problem(text, is_product)
            if problem:
                return path, problem
        pairs.append((product.encode("utf-8"), version.encode("utf-8")))
        body = body[close + 1:]
        if not body:
            break
        if not body.startswith(", "):
            return path, "pairs are separated by `, ` and the last one is followed by `.`"
        body = body[2:]
    for a, b in zip(pairs, pairs[1:]):
        if a == b:
            return path, "a product/version pair repeats"
        if a > b:
            return path, "pairs are not in ascending product bytes, then version bytes"
    return path, None


def _parse(data):
    """(diagnostics, sections) for raw changelog bytes; sections is valid only without them."""
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("changelog data must be bytes")
    data = bytes(data)
    diags = []
    if data.startswith(b"\xef\xbb\xbf"):
        return [(1, "the file starts with a byte order mark")], ()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [(data.count(b"\n", 0, exc.start) + 1, "the bytes are not strict UTF-8")], ()
    if not text:
        return [(1, "the file is empty")], ()
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    else:
        diags.append((len(lines), "the last line does not end in LF"))
    for number, line in enumerate(lines, 1):
        bad = SEPARATORS.search(line)
        if bad:
            diags.append((number, f"U+{ord(bad.group()):04X} is a forbidden line separator; "
                                  "only LF ends a line"))
        ref = BANNED.search(line)
        if ref:
            diags.append((number, f"{ref.group()!r} is a pull request or decision reference"))
    sections = []
    structural = _structure(lines, sections, diags)
    if structural:
        diags.append(structural)
    diags.sort(key=lambda item: item[0])
    return diags, tuple(sections)


def _structure(lines, sections, diags):
    """Walk the sections; append bullet findings to diags and return the first structural
    finding, or None."""
    if not lines or lines[0] != TITLE:
        return (1, f"line 1 must be exactly {TITLE!r}")
    if len(lines) < 2 or lines[1] != "":
        return (2, "line 2 must be empty")
    if len(lines) == 2:
        return (2, "at least one date section must follow")
    i, previous = 2, None
    while True:
        number = i + 1
        m = STRICT_HEADING.fullmatch(lines[i])
        if not m:
            return (number, f"{lines[i][:60]!r} is not a `## YYYY-MM-DD` date heading")
        try:
            date = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return (number, f"`{lines[i]}` is not a valid date in years 0001 to 9999")
        if previous is not None and date >= previous:
            return (number, f"`{lines[i]}` does not strictly descend from the date above")
        previous = date
        if i + 1 >= len(lines) or lines[i + 1] != "":
            return (number + 1, "exactly one empty line follows a date heading")
        j, bullets, last_path = i + 2, [], None
        while j < len(lines) and lines[j].startswith("- "):
            path, problem = _bullet(lines[j])
            if problem:
                diags.append((j + 1, problem))
            elif last_path is not None and path.encode() <= last_path.encode():
                diags.append((j + 1, f"the path {path!r} repeats or is out of ascending byte "
                                     "order within its date"))
            if path is not None and not problem:
                last_path = path
            bullets.append((path, (lines[j] + "\n").encode("utf-8")))
            j += 1
        if not bullets:
            return (j + 1, f"the section `{lines[i]}` has no bullet")
        sections.append(Section(date.isoformat(), (lines[i] + "\n\n").encode("utf-8"),
                                tuple(bullets)))
        if j == len(lines):
            return None
        if lines[j] != "":
            return (j + 1, f"{lines[j][:60]!r} is not a bullet, and only an empty line and a "
                           "date heading follow a section")
        if j + 1 == len(lines):
            return (j + 1, "a trailing empty line follows the last bullet")
        if lines[j + 1] == "":
            return (j + 2, "exactly one empty line separates sections")
        i = j + 1


def check_bytes(data: bytes) -> "list[tuple[int, str]]":
    """Strict-format findings for raw changelog bytes as (line number, message); empty when the
    bytes are valid."""
    return list(_parse(data)[0])


def parse_sections(data):
    """Validate raw changelog bytes in full and return their sections in file order as an
    immutable tuple of Section, or raise ChangelogFormatError with check_bytes' diagnostics."""
    diags, sections = _parse(data)
    if diags:
        raise ChangelogFormatError(diags)
    return sections


def main(argv):
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parent.parent
    try:
        text = (root / CHANGELOG).read_bytes().decode("utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"  FAIL  cannot check {CHANGELOG}: {exc}")
        return 2
    # Split on LF alone, and drop the empty string after a final LF, which is not a line.
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    findings, headings = check(lines)
    if not headings and not findings:
        findings.append((None, "no dated `## YYYY-MM-DD` heading was found"))
    if findings:
        for number, message in findings:
            location = f"{CHANGELOG}:{number}" if number else CHANGELOG
            print(f"  FAIL  {location}: {message}")
        return 1
    plural = "" if len(headings) == 1 else "s"
    print(f"  ok    {CHANGELOG}: {len(headings)} dated heading{plural} from {headings[0]} to "
          f"{headings[-1]}, each followed by a blank line, strictly descending, no date repeated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
