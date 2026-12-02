#!/usr/bin/env python3
"""Cases for check_llms_txt.py: the real file passes, and each defect it names fails.

Each case copies the real gate, its imported modules and the parser pin into a throwaway tree.
The tree also holds the real site/llms.txt, every real HTML page under site/, and every other
file named by a site link in site/llms.txt. Each case applies one change and runs the shipped
gate as a subprocess.
A must-fail case names a substring its finding must carry; every case checks the exit status,
the ok line on a pass and a FAIL line on a refusal. The cases run at the base path the shipped
tools/check_draft.py names.

The first refusal is the defect that made this gate: a combined apply turned the Licence entry
into the bare text `site/llms.txt` (#1549 QA HIGH-1).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
SITE = ROOT / "site"
GATES = ("check_llms_txt.py", "check_sitemap.py", "check_draft.py", "check_csp_hashes.py",
         "_reason.py", "_verify_sections.py", "_markdown.py", "check_verify_marking.py",
         "requirements-gates.txt")
LLMS = (SITE / "llms.txt").read_text(encoding="utf-8")
LINKED = sorted({m.group(1) for m in re.finditer(r"\]\(https://secureconfig\.ai/([^)\s]*)\)", LLMS)
                 if m.group(1) and not m.group(1).endswith("/")})
REAL = {p.relative_to(SITE).as_posix(): p.read_bytes()
        for p in sorted(SITE.rglob("*.html")) if p.relative_to(SITE).parts[0] != "draft"}
REAL.update({name: (SITE / name).read_bytes() for name in LINKED + ["llms.txt"]})

LICENCE = next(ln for ln in LLMS.split("\n") if "(https://secureconfig.ai/license/)" in ln)
CHECKLIST = next(ln for ln in LLMS.split("\n") if "(https://secureconfig.ai/checklist/)" in ln)
REPOSITORY = next(ln for ln in LLMS.split("\n")
                  if "(https://github.com/jposluns/secureconfig)" in ln)
README = next(ln for ln in LLMS.split("\n")
              if "(https://raw.githubusercontent.com/jposluns/secureconfig/main/README.md)" in ln)
CHAT = next(ln for ln in LLMS.split("\n")
            if "(https://secureconfig.ai/secureconfig-instructions.md)" in ln)
INDEXABLE = b'<!doctype html>\n<meta charset="utf-8">\n<title>t</title>\n'
HIDDEN = b'<!doctype html>\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n'
PAGES = sorted(name[:-len("index.html")] for name in REAL
               if name.endswith("index.html") and name != "index.html"
               and b'content="noindex' not in REAL[name])
# A minimal valid file: the title, a summary, one repository link and one entry per page.
VALID = ("# secureconfig.ai\n\n> A summary.\n\n## Start here\n\n"
         "- [README](https://raw.githubusercontent.com/jposluns/secureconfig/main/README.md)\n\n"
         "## Optional\n\n- [Repository](https://github.com/jposluns/secureconfig): the source\n"
         + "".join(f"- [{p}](https://secureconfig.ai/{p}): a page\n" for p in PAGES))


def swap(old, new):
    """The real site/llms.txt with the one line `old` replaced by `new`."""
    if LLMS.count(old + "\n") != 1:
        raise ValueError(f"{old!r} is not one whole line of site/llms.txt")
    return {"llms.txt": LLMS.replace(old + "\n", new + "\n" if new is not None else "", 1)}


def twice(text, url):
    """`text` as site/llms.txt, and the finding naming the two lines whose entry links `url`."""
    lines = [n for n, ln in enumerate(text.split("\n"), 1) if f"]({url})" in ln]
    if len(lines) != 2:
        raise ValueError(f"{url!r} is not linked by exactly two lines")
    return {"llms.txt": text}, f"lists {url} 2 times, at lines {lines[0]}, {lines[1]};"


def run(files=None):
    """Run the real gate against the real files with `files` (name: str, bytes or None) applied."""
    d = Path(tempfile.mkdtemp())
    try:
        (d / "tools").mkdir()
        for gate in GATES:
            shutil.copy(TOOLS / gate, d / "tools" / gate)
        merged = dict(REAL)
        merged.update(files or {})
        for name, content in merged.items():
            if content is None:
                continue
            target = d / "site" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        r = subprocess.run([sys.executable, "-I", "-B", "tools/check_llms_txt.py"], cwd=d,
                           capture_output=True, text=True, timeout=20)
        return r.returncode, (r.stdout + r.stderr).strip()
    finally:
        shutil.rmtree(d, ignore_errors=True)


# (description, files, expected substring for a refusal or None for a pass).
CASES = [
    ("the real file", None, None),
    ("a valid file of the title, a summary, a repository link and one entry per page",
     {"llms.txt": VALID}, None),
    ("a comment holding bare text",
     {"llms.txt": LLMS.replace("## Optional\n", "## Optional\n<!-- a note\nsite/llms.txt -->\n", 1)},
     None),
    ("a new live folder page with its entry",
     {"extra/index.html": INDEXABLE,
      "llms.txt": LLMS + "- [Extra](https://secureconfig.ai/extra/): a new page\n"}, None),
    ("a new noindex folder page without an entry", {"extra/index.html": HIDDEN}, None),
    ("the Licence entry turned into the bare text 'site/llms.txt' (#1549 QA HIGH-1)",
     swap(LICENCE, "site/llms.txt"), "'site/llms.txt' is not a heading or an entry"),
    ("the same bare text, reported as the licence page's missing entry",
     swap(LICENCE, "site/llms.txt"), "has no entry for https://secureconfig.ai/license/"),
    ("bare text after a code span holding '<!--', which a code-blind strip hid up to '-->'",
     {"llms.txt": LLMS + "- [Home](https://secureconfig.ai/): the `<!--` opener\nbare text\n"
      "- [Index](https://secureconfig.ai/llms.txt): an arrow -->\n"},
     "'bare text' is not a heading or an entry"),
    ("bare text under Start here",
     {"llms.txt": LLMS.replace("## Start here\n", "## Start here\n\nread the README\n", 1)},
     "is not a heading or an entry"),
    ("a malformed link: the closing parenthesis of the URL dropped",
     swap(LICENCE, LICENCE.replace("/license/)", "/license/", 1)), "is not a heading or an entry"),
    ("a malformed link: a space between the title and the URL",
     swap(LICENCE, LICENCE.replace("](", "] (", 1)),
     "is not a heading or an entry"),
    ("a malformed link: the title not in brackets",
     swap(LICENCE, LICENCE.replace("[Licence]", "Licence", 1)), "is not a heading or an entry"),
    ("a malformed link: an empty title", swap(LICENCE, LICENCE.replace("[Licence]", "[]", 1)),
     "is not a heading or an entry"),
    ("a malformed link: an empty description",
     swap(LICENCE, LICENCE.split("): ", 1)[0] + "):"), "is not a heading or an entry"),
    ("a malformed link: a '*' marker", swap(LICENCE, "*" + LICENCE[1:]),
     "is not a heading or an entry"),
    ("a malformed link: an indented item", swap(LICENCE, "  " + LICENCE),
     "is not a heading or an entry"),
    ("a malformed link: http, not https",
     swap(LICENCE, LICENCE.replace("https://secureconfig.ai/", "http://secureconfig.ai/", 1)),
     "is neither"),
    ("a malformed link: another host",
     swap(LICENCE, LICENCE.replace("https://secureconfig.ai/", "https://example.com/", 1)),
     "is neither"),
    ("a malformed link: a repository path with a '..' segment",
     {"llms.txt": LLMS.replace("/main/README.md)", "/main/../README.md)", 1)}, "is neither"),
    ("a malformed link: another branch",
     {"llms.txt": LLMS.replace("/secureconfig/main/README.md)", "/secureconfig/dev/README.md)",
                               1)}, "is neither"),
    ("a site link to a page that does not exist",
     swap(LICENCE, LICENCE.replace("/license/", "/licence/", 1)),
     "names site/licence/index.html, but site/licence/index.html is missing"),
    ("a missing page entry: the Checklist line removed", swap(CHECKLIST, None),
     "has no entry for https://secureconfig.ai/checklist/"),
    ("a new live folder page without an entry", {"extra/index.html": INDEXABLE},
     "has no entry for https://secureconfig.ai/extra/"),
    ("a page listed twice", {"llms.txt": LLMS + CHECKLIST + "\n"},
     "lists https://secureconfig.ai/checklist/ 2 times"),
    ("a page listed twice under another title and section, naming both lines",
     *twice(LLMS.replace("## Start here\n", "## Start here\n\n- [Checks]"
                         "(https://secureconfig.ai/checklist/): the checks\n", 1),
            "https://secureconfig.ai/checklist/")),
    ("the repository link listed twice",
     *twice(LLMS + REPOSITORY + "\n", "https://github.com/jposluns/secureconfig")),
    ("a raw repository file link listed twice",
     *twice(LLMS + README + "\n",
            "https://raw.githubusercontent.com/jposluns/secureconfig/main/README.md")),
    ("a site file link listed twice",
     *twice(LLMS + CHAT + "\n", "https://secureconfig.ai/secureconfig-instructions.md")),
    ("a repository blob link listed twice",
     *twice(LLMS + "- [R](https://github.com/jposluns/secureconfig/blob/main/README.md)\n" * 2,
            "https://github.com/jposluns/secureconfig/blob/main/README.md")),
    ("a noindex folder page listed twice",
     {"extra/index.html": HIDDEN,
      "llms.txt": LLMS + "- [Extra](https://secureconfig.ai/extra/): hidden\n" * 2},
     "lists https://secureconfig.ai/extra/ 2 times"),
    ("new repository, blob and site file links whose URLs no other entry has",
     {"llms.txt": LLMS + "- [Changelog](https://raw.githubusercontent.com/jposluns/secureconfig"
      "/main/CHANGELOG.md)\n"
      + "- [README](https://github.com/jposluns/secureconfig/blob/main/README.md): rendered\n"
      + "- [Index](https://secureconfig.ai/llms.txt): this file\n"}, None),
    ("the home page listed once", {"llms.txt": LLMS + "- [Home](https://secureconfig.ai/)\n"},
     None),
    ("the home page listed twice",
     {"llms.txt": LLMS + "- [Home](https://secureconfig.ai/)\n" * 2},
     "lists https://secureconfig.ai/ 2 times"),
    ("a folder page linked by its index.html",
     {"llms.txt": LLMS + "- [C](https://secureconfig.ai/checklist/index.html)\n"},
     "names a folder page by its file; link https://secureconfig.ai/checklist/ instead"),
    ("the home page linked by its index.html",
     {"llms.txt": LLMS + "- [Home](https://secureconfig.ai/index.html)\n"},
     "names a folder page by its file; link https://secureconfig.ai/ instead"),
    ("a summary line after the first section heading",
     {"llms.txt": LLMS + "> a late summary\n"}, "is not a heading or an entry"),
    ("a level-three heading", {"llms.txt": LLMS + "### More\n"}, "is not a heading or an entry"),
    ("another first line", {"llms.txt": LLMS.replace("# secureconfig.ai\n", "# secureconfig\n", 1)},
     "the first line must be the heading '# secureconfig.ai'"),
    ("an entry before the first section heading",
     {"llms.txt": LLMS.replace(CHECKLIST + "\n", "", 1)
      .replace("\n## Start here\n", "\n" + CHECKLIST + "\n\n## Start here\n", 1)},
     "an entry before the first '## ' heading"),
    ("trailing whitespace", swap(LICENCE, LICENCE + " "), "a tab or trailing whitespace"),
    ("a carriage return", {"llms.txt": LLMS.replace("\n", "\r\n")}, "holds a carriage return"),
    ("no site/llms.txt", {"llms.txt": None}, "site/llms.txt is missing"),
]


def main() -> int:
    failures = []
    for desc, files, expected in CASES:
        for name, content in (files or {}).items():
            if name in REAL and content is not None and (
                    content if isinstance(content, bytes) else content.encode("utf-8")) == REAL[name]:
                failures.append(f"{desc}: the mutation of {name} did not change the real file")
        rc, out = run(files)
        if rc != (0 if expected is None else 1):
            failures.append(f"{desc}: expected the gate to {'pass' if expected is None else 'fail'}"
                            f", exit {rc}: {out!r}")
        elif expected is not None and expected not in out:
            failures.append(f"{desc}: expected a finding containing {expected!r}: {out!r}")
        elif expected is None and ("  FAIL  " in out or not out.startswith("ok    ")):
            failures.append(f"{desc}: a pass must print one ok line and no FAIL line: {out!r}")
        elif expected is not None and not out.startswith("FAIL  "):
            failures.append(f"{desc}: a refusal must print a FAIL line: {out!r}")
        if "Traceback (most recent call last):" in out:
            failures.append(f"{desc}: the gate crashed: {out!r}")
    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {len(CASES)} recorded cases for the site/llms.txt gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
