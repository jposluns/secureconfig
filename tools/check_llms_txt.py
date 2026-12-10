#!/usr/bin/env python3
"""Check the line form of site/llms.txt and that it lists every indexable live page, offline.

WHY: a combined apply turned the Licence entry of site/llms.txt into the bare text
`site/llms.txt` (#1549 QA HIGH-1), and the suite passed. The guide-wiring section only asks
that each guide's `main/<guide>` appears somewhere in the file, and the guide-categories
section reads only the `- [guide](` rows of each category, so a line that stops being an
entry, or a page entry that disappears, reached main unseen. This gate holds the line-form and
coverage checks in a module of its own; tools/test_guide_index.py runs those two sections on
fixtures.

WHAT IT CHECKS, reading site/llms.txt as a regular file, not a symbolic link, decoded as strict
UTF-8, with each whole HTML comment block blanked line for line by blank_comment_blocks() in
tools/_verify_sections.py, as the guide-counts gate reads README.md, so a `<!--` in a code
span hides nothing, and any other raw HTML is a finding:

  - the file holds no carriage return, no tab and no line with trailing whitespace;
  - its first line is the heading `# secureconfig.ai` (TITLE), and no other line is a
    level-one heading;
  - a `> ` summary line appears only before the first `## ` heading;
  - every other non-blank line is a `## ` section heading or an entry, and every entry sits
    under a `## ` heading. So bare text, a `*`, `+` or numbered item, an indented item and a
    deeper heading are all findings;
  - an entry is exactly `- [Title](URL)` or `- [Title](URL): description`, where the title
    holds no square bracket, the description is not empty and the URL is one of:
      `https://secureconfig.ai/` and a path of folder segments ending with `/`, or such a
      folder path and one file name (a site link);
      `https://raw.githubusercontent.com/jposluns/secureconfig/main/` and a file path, or
      `https://github.com/jposluns/secureconfig/blob/main/` and a file path, or the
      repository URL `https://github.com/jposluns/secureconfig` itself (a repository link).
    A path segment is ASCII letters, digits, `.`, `_` and `-`, and is not `.` or `..`;
  - a site link names a file that exists under site/ as a regular file (a folder path names
    its index.html), and never names a folder page by its own index.html, so a page has one
    URL here, the folder form the sitemap lists;
  - every indexable live page has exactly one entry: each folder `index.html` that
    tools/check_sitemap.py's live_pages() finds, without a robots `noindex` or `none`
    (noindex() of the same gate), which is the page list the sitemap gate holds
    site/sitemap.xml to. The site's home page, `https://secureconfig.ai/`, is the one page
    that needs no entry: site/llms.txt is that site's own index, served at its root, and its
    TITLE heading names it. It may still have one entry, and never two;
  - no URL is listed twice, whether a page, a site file or a repository link. URLs are
    compared as written, as the page entries above are, and a finding names every line.

NO BASE PATH: since promotion neither this gate nor tools/check_sitemap.py reads a base switch or
imports tools/check_draft.py's BASE, so every page under site/ that live_pages() finds, one under
site/draft/ included, is a live page here, and tools/check_draft.py refuses any site/draft/ tree.

WHAT IT DOES NOT CHECK: that a repository link names a file in the repository (the
guide-wiring and guide-categories sections of tools/run_all_checks.sh check guide links), that
a site link is a page that wants indexing, that two different URLs name different files (a
raw link and a `blob/main/` link to one file are two URLs), how a crawler or an assistant
reads the file, or the wording of a title or description. It reads no network and no git
history.

Exit 0 with one ok line, or 1 with one FAIL line per finding.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sitemap import ORIGIN, SITE, live_pages, noindex, regular  # noqa: E402

LLMS = SITE / "llms.txt"
TITLE = "# secureconfig.ai"
SEGMENT = r"(?!\.\.?(?:[/)]|$))[A-Za-z0-9._-]+"
FILE_PATH = rf"{SEGMENT}(?:/{SEGMENT})*"
SITE_LINK = re.compile(rf"{re.escape(ORIGIN)}(/(?:[A-Za-z0-9_-]+/)*(?:{SEGMENT})?)")
REPO_LINK = re.compile(
    rf"https://raw\.githubusercontent\.com/jposluns/secureconfig/main/{FILE_PATH}"
    rf"|https://github\.com/jposluns/secureconfig(?:/blob/main/{FILE_PATH})?")
ENTRY = re.compile(r"- \[([^\[\]]+)\]\(([^()\s]+)\)(?:: (\S.*))?")
from _verify_sections import RawHtml, blank_comment_blocks  # noqa: E402
from check_verify_marking import ParserUnavailable, gate_parser  # noqa: E402


def blank_comments(text):
    """text with each whole HTML comment block blanked, as the pinned parser reads text."""
    return "\n".join(blank_comment_blocks(text, gate_parser(required=True), str(LLMS)))


def entries(text):
    """(entries as (line number, URL), findings) for the text of site/llms.txt."""
    found, findings = [], []
    if "\r" in text:
        findings.append(f"{LLMS} holds a carriage return; write it with LF line ends only")
    try:
        lines = blank_comments(text).split("\n")
    except (RawHtml, ParserUnavailable) as exc:
        return found, findings + [f"{LLMS}: {exc}"]
    if lines[0] != TITLE:
        findings.append(f"{LLMS}:1: the first line must be the heading {TITLE!r}; it is "
                        f"{lines[0][:60]!r}")
    section = None
    for number, line in enumerate(lines, 1):
        where = f"{LLMS}:{number}"
        if "\t" in line or line != line.rstrip():
            findings.append(f"{where}: a tab or trailing whitespace")
            line = line.rstrip()
        if number == 1 or not line:
            continue
        if line.startswith("## ") and line[3:].strip():
            section = line[3:].strip()
            continue
        if line.startswith("> ") and section is None:
            continue
        match = ENTRY.fullmatch(line)
        if not match:
            findings.append(f"{where}: {line[:60]!r} is not a heading or an entry "
                            f"'- [Title](URL)' with an optional ': description'")
            continue
        url = match.group(2)
        if section is None:
            findings.append(f"{where}: an entry before the first '## ' heading")
        site = SITE_LINK.fullmatch(url)
        if not site and not REPO_LINK.fullmatch(url):
            findings.append(f"{where}: {url!r} is neither a {ORIGIN}/ link to a folder or file "
                            f"nor a link into the jposluns/secureconfig repository on main")
            continue
        found.append((number, url, site.group(1) if site else None))
    return found, findings


def check(root):
    """Every finding for site/llms.txt under `root`, as display strings, and the entry count."""
    reason = regular(root, LLMS)
    if reason:
        return [reason], 0
    try:
        text = (root / LLMS).read_bytes().decode("utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"cannot read {LLMS} as UTF-8: {exc}"], 0
    found, findings = entries(text)

    listed = {}
    for number, url, path in found:
        if path is not None and path.rsplit("/", 1)[-1] == "index.html":
            findings.append(f"{LLMS}:{number}: {url!r} names a folder page by its file; link "
                            f"{ORIGIN}{path[:-len('index.html')]} instead")
            continue
        listed.setdefault(url, []).append(number)
        if path is None:
            continue
        page = SITE / path.strip("/") / "index.html" if path.endswith("/") else SITE / path[1:]
        reason = regular(root, page)
        if reason:
            findings.append(f"{LLMS}:{number}: {url!r} names {page}, but {reason}")

    folders, _ = live_pages(root)
    for page in folders:
        try:
            if noindex(root / page):
                continue
        except (OSError, UnicodeError) as exc:
            findings.append(f"cannot read {page} as UTF-8: {exc}")
            continue
        rel = page.parent.relative_to(SITE).as_posix()
        loc = f"{ORIGIN}/" if rel == "." else f"{ORIGIN}/{rel}/"
        if loc not in listed and rel != ".":
            findings.append(f"{page} is an indexable live page, and {LLMS} has no entry for {loc}")
    for url, lines in listed.items():
        if len(lines) > 1:
            findings.append(f"{LLMS} lists {url} {len(lines)} times, at lines "
                            f"{', '.join(map(str, lines))}; list it once")
    return findings, len(found)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    findings, count = check(root)
    if findings:
        for finding in findings:
            print(f"  FAIL  {finding}")
        return 1
    print(f"  ok    {LLMS} holds {count} well-formed entries with no URL listed twice, and every "
          f"indexable live page but the home page has exactly one, the home page at most one")
    return 0


if __name__ == "__main__":
    sys.exit(main())
