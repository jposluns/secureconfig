"""The two pull request namespaces and the pinned commit that separates them.

Pull request numbers restart at 1 after the boundary commit F, so a bare number no longer names
one pull request. The frozen commit F, pinned below as BOUNDARY, separates the two namespaces by
position on the first-parent chain of `main`, never by date. Both tools/check_changelog_prs.py
and tools/check_release.py import this module, so they agree.

LEGACY MERGES are F and its first-parent ancestors on `main`. Their subjects are read as before:
a merge commit's subject begins `Merge pull request #N from `, and a squash commit's ends in
`(#N)`.

DEVELOPMENT MERGES are the first-parent commits of `main` after F. Each is numbered by a
`(PR N)` suffix, or else, with a warning, by a `(#N)` suffix or a `Merge pull request #N from `
prefix.

REFERENCES are read by the section's date and the reference's form. A section dated before
BOUNDARY_DATE holds only legacy references, in any form (`#N`, `PR N` or `legacy PR N`). In a
section dated on or after BOUNDARY_DATE, a legacy pull request is written `legacy PR N`, the label
the release notes use, and reads as legacy; a plain `PR N` there is a development reference. A
`#N` there still reads as legacy, but it is the R3 warning case. So a development merge on the
boundary day is referenced by `PR N` under that day's section.

The forms are strict. In `PR N` and `legacy PR N` ("legacy" in any letter case), N is ASCII with
no leading zero and is followed by no word character, `-`, or `.` plus a digit, so `PR 07` and
`PR 7.5` reference nothing, while `PR 7.` ending a sentence reads as PR 7. A plain `PR N` right
after "legacy" and a space, in any letter case, is never plain, so `pre-legacy PR 8` and
`NONLEGACY PR 7` reference nothing. `#N` stays broad, but reads ASCII digits only, so `#٧`
references nothing. A section whose dated heading is not a calendar date references nothing and
gives no R3 token.

FENCE LINES are refused, not modelled. The rule, chosen to be simple rather than CommonMark: a
line is refused when, after optional spaces or tabs and an optional `-`, `*` or `+` bullet marker
followed by one or more spaces or tabs, it starts with three backticks or three tildes. So an
opening and a closing fence line are each refused, at any indent, and so is a line that only
starts with a triple-backtick inline code span. heading_problems() names every refused line.
The rule knows no other container: a fence after an ordered-list marker, such as `1. ````, or
after a blockquote marker, such as `> ````, is not refused, and the references inside such a
block count. tools/check_changelog_bullets.py has its own FENCE, which takes only a `-` bullet
marker, so the two gates can read a line such as `* ```` differently.

No merge date is refused: by Maintainer Prime's ruling of 2026-12-11 at 17:34 UTC, a development
merge on any UTC day, the boundary day included, needs no waiting. A rewrite of an older bullet
stays in its own section. Before BOUNDARY_DATE its `PR N` stays a legacy reference; in a section
dated on or after it, such as the boundary day's, the rewrite writes `legacy PR N`.

A constant cannot move, so no later commit subject or changelog edit can reclassify history.
F missing from the history read is a failure of structure, never a reason to skip a check.
"""

import datetime
import re
import time
from dataclasses import dataclass

# The frozen commit F and its UTC committer date (2026-12-11T03:02:42Z). BOUNDARY_DATE only
# decides how a changelog section reads its references; it refuses no merge date.
BOUNDARY = "db2e35d297ec3299dfd5213406dc409464bd80b6"
BOUNDARY_DATE = "2026-12-11"

LEGACY = "legacy"
DEVELOPMENT = "development"
NAMESPACES = (LEGACY, DEVELOPMENT)

# A legacy squash merge's suffix, and GitHub's merge-commit prefix, as the gates always read them.
MERGE_SUFFIX = re.compile(r"\(#(\d+)\)$")
MERGE_COMMIT = re.compile(r"^Merge pull request #(\d+) from ")
# A development squash merge's suffix, written by the subject template.
PR_SUFFIX = re.compile(r"\(PR (\d+)\)$")

# Any `#N` in a dated section is a legacy reference, as before; its digits are ASCII only.
HASH_REFERENCE = re.compile(r"#([0-9]+)")
# A `legacy PR N`, with "legacy" in any letter case, is a legacy reference in every section; the
# notes use it. N is ASCII with no leading zero, and no word character, `-` or `.` plus a digit
# follows it, so `legacy PR 07` and `legacy PR 7.5` reference nothing.
LEGACY_PR_REFERENCE = re.compile(
    r"(?<![\w-])[Ll][Ee][Gg][Aa][Cc][Yy] PR ([1-9][0-9]*)(?![\w-]|\.[0-9])")
# A plain `PR N`, not right after "legacy" and a space in any letter case, read as strictly:
# legacy in a section dated before BOUNDARY_DATE, development on or after it. So
# `NONLEGACY PR 7` and `pre-legacy PR 7` are no plain `PR 7`, and reference nothing. Before
# PR 17 the lookbehind matched only a lowercase "egacy", so `pre-legacy PR 7` referenced nothing
# then too, but `NONLEGACY PR 7` read as a plain `PR 7`; the any-case lookbehind ends that.
# Each lookbehind is fixed-width.
PR_REFERENCE = re.compile(
    r"(?<![\w-])(?<![Ll][Ee][Gg][Aa][Cc][Yy] )PR ([1-9][0-9]*)(?![\w-]|\.[0-9])")
# A refused fence line (FENCE LINES above): optional spaces or tabs, an optional `-`, `*` or `+`
# bullet marker with one or more spaces or tabs after it, then three backticks or three tildes.
FENCE = re.compile(r"[ \t]*(?:[-*+][ \t]+)?(?:```|~~~)")
# The R3 pattern (plan section 3c): a `#N` that reads as a pull request reference. In a section
# dated on or after BOUNDARY_DATE it is a legacy reference, and the changelog gate warns on each
# one, since a legacy reference there writes `legacy PR N` and a development one `PR N`.
# tools/check_release.py rewords it in release notes.
R3_REFERENCE = re.compile(r"(?<![\w&/#.{-])#([0-9]+)(?![\w-])")

# A dated changelog heading, as tools/check_changelog_format.py writes it.
DATED_HEADING = re.compile(r"## ([0-9]{4}-[0-9]{2}-[0-9]{2})[ \t]*")


@dataclass(frozen=True, order=True)
class PullRequest:
    """One merged pull request: a namespace rank (legacy first) and its number.

    The same number in both namespaces is two pull requests. str() gives the bare number, so
    text that formats a number keeps working; the namespace says which list it belongs to.
    """

    rank: int
    number: int

    @property
    def namespace(self):
        return NAMESPACES[self.rank]

    def label(self):
        """`#N` for a legacy pull request, `PR N` for a development one."""
        return f"#{self.number}" if self.rank == 0 else f"PR {self.number}"

    def __str__(self):
        return str(self.number)


def legacy(number):
    return PullRequest(0, number)


def development(number):
    return PullRequest(1, number)


def legacy_number(subject):
    """The number a legacy subject records as merged, or None, read exactly as before."""
    m = MERGE_COMMIT.match(subject) or MERGE_SUFFIX.search(subject)
    return int(m.group(1)) if m else None


def development_number(subject):
    """(number or None, warning or None) for a subject after F.

    `(PR N)` is the expected form. A `(#N)` suffix or GitHub's merge-commit prefix still
    numbers the merge, with a warning; a subject with no number is only a warning.
    """
    m = PR_SUFFIX.search(subject)
    if m:
        return int(m.group(1)), None
    number = legacy_number(subject)
    if number is not None:
        return number, (f"its subject numbers it as #{number}, not with a (PR {number}) suffix; "
                        "it counts as a development merge")
    return None, "its subject ends in no (PR N) suffix, so it records no pull request"


def classify(chain, boundary=None):
    """Split a newest-first first-parent chain at the boundary.

    `chain` holds tuples whose first item is a commit id. Returns (development, legacy), the
    entries after F and the entries from F on, or None when F is not in the chain.
    """
    boundary = BOUNDARY if boundary is None else boundary
    for index, entry in enumerate(chain):
        if entry[0] == boundary:
            return chain[:index], chain[index:]
    return None


def utc_date(seconds):
    """The UTC `YYYY-MM-DD` date of a Unix time, as git's `%ct` prints it."""
    return time.strftime("%Y-%m-%d", time.gmtime(int(seconds)))


def merge_of(subject, namespace):
    """(PullRequest or None, warning or None) for a first-parent subject in a namespace."""
    if namespace == LEGACY:
        number = legacy_number(subject)
        return (legacy(number) if number is not None else None), None
    number, warning = development_number(subject)
    return (development(number) if number is not None else None), warning


def sections(lines):
    """[(date, lines)] for each dated heading, from the heading to the next one."""
    starts = [(i, m.group(1)) for i, m in ((i, DATED_HEADING.fullmatch(line))
                                           for i, line in enumerate(lines)) if m]
    return [(date, lines[i:starts[k + 1][0] if k + 1 < len(starts) else len(lines)])
            for k, (i, date) in enumerate(starts)]


def is_calendar_date(date):
    """True when `date`, a `YYYY-MM-DD` string, names a real calendar date."""
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        return False
    return True


def heading_problems(lines):
    """[(line, message)], with one-based line numbers, for each dated heading that is not a
    calendar date and for each line FENCE matches (FENCE LINES above), opening and closing
    lines alike. The gate refuses these lines rather than model fences."""
    problems = []
    for i, line in enumerate(lines, 1):
        m = DATED_HEADING.fullmatch(line)
        if m and not is_calendar_date(m.group(1)):
            problems.append((i, f"`## {m.group(1)}` is not a calendar date, so its section "
                                "references nothing"))
        elif FENCE.match(line):
            problems.append((i, "this line starts with a code fence marker (``` or ~~~), which "
                                "the gate refuses"))
    return problems


def is_development_section(date, boundary_date=None):
    """True when a section dated `date` reads `PR N` as a development reference."""
    boundary_date = BOUNDARY_DATE if boundary_date is None else boundary_date
    return date >= boundary_date


def section_references(date, text, boundary_date=None):
    """The set of PullRequest one section's text references.

    `#N` and `legacy PR N` are legacy in every section. A plain `PR N` is legacy before
    BOUNDARY_DATE and development on or after it. A section whose date is not a calendar date
    references nothing.
    """
    if not is_calendar_date(date):
        return set()
    found = {legacy(int(n)) for n in HASH_REFERENCE.findall(text)}
    found |= {legacy(int(n)) for n in LEGACY_PR_REFERENCE.findall(text)}
    numbers = {int(n) for n in PR_REFERENCE.findall(text)}
    if is_development_section(date, boundary_date):
        return found | {development(n) for n in numbers}
    return found | {legacy(n) for n in numbers}


def references(lines, boundary_date=None):
    """The set of PullRequest referenced over every dated section of the changelog lines.

    Text before the first dated heading is no section, so it references nothing.
    """
    found = set()
    for date, body in sections(lines):
        found |= section_references(date, "\n".join(body), boundary_date)
    return found


def r3_tokens(lines, boundary_date=None):
    """[(date, number)] for each R3 `#N` in a section dated on or after BOUNDARY_DATE. A section
    whose date is not a calendar date references nothing, so it gives no token."""
    return [(date, int(n)) for date, body in sections(lines)
            if is_calendar_date(date) and is_development_section(date, boundary_date)
            for n in R3_REFERENCE.findall("\n".join(body))]
