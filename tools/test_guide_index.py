#!/usr/bin/env python3
"""Recorded cases for the guide-wiring and guide-categories sections of tools/run_all_checks.sh.

Each case writes a fixture tree holding two guides, a README.md, a site/llms.txt, a generated
Guides page, a build script naming the guides and copies of the tools the sections import
(tools/check_verify_marking.py, tools/_markdown.py, tools/_reason.py and
tools/_verify_sections.py) beside a parser lock. It then runs one section's own text, with bash in
that tree and python3 bound to this interpreter, and checks the ok or FAIL line it prints. The
guide-wiring text runs from its wired=1 line, so it never runs this self-test, and the
guide-categories text from its cat_diff line, each to the next section.

The cases pin how HTML is read, by blank_comment_blocks() in tools/_verify_sections.py, the rule
the guide-counts gate reads README.md by. A whole HTML comment block is removed, so a row or a
heading inside one is not read. A "<!--" in a code span or a fenced code block is kept as text,
so it hides no README row, no README category and no site/llms.txt category up to a later "-->";
each such case failed, or passed unseen, under the code-blind strip it replaced. Any other raw
HTML is refused in one line, with no "not indexed" line after it. The README cases need the
pinned parser; where it is absent or another version they are skipped and counted in a "skip"
line naming the reason. Two cases run on every host: a lock pinning a markdown-it-py version
other than the installed one must fail each section in one line naming the parser.
"""
import shlex
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from check_verify_marking import ParserUnavailable, gate_parser  # noqa: E402

COPIED = ("check_verify_marking.py", "_markdown.py", "_reason.py", "_verify_sections.py")
LOCK = "requirements-gates.txt"
BLOB = "https://github.com/jposluns/secureconfig/blob/main/"
WIRED = ("  ok    every guide is listed in the build script, linked from llms.txt, indexed in "
         "README.md, and on the generated Guides page\n")
SAME = ("  ok    README guide-index, site/llms.txt and the generated Guides page carry the same "
        "categories\n")
DIFFER = ("  FAIL  README guide-index categories do not match site/llms.txt or the generated Guides "
          "page\n")
ROWS = "| Guide | Covers |\n| --- | --- |\n| [a.md](a.md) | a |\n| [b.md](b.md) | b |\n"
# The guide-wiring loop asks README.md for the build script, llms.txt and Guides page links too.
LLMS = (f"# secureconfig.ai\n\n## Start here\n\n- [README]({BLOB}README.md)\n\n## Web\n\n"
        f"- [a]({BLOB}a.md): a\n- [b]({BLOB}b.md): b\n")
PAGE = (f'<a href="{BLOB}README.md">README</a>\n<h2 id="cat-1">Web</h2>\n'
        f'<a href="{BLOB}a.md">a</a>\n<a href="{BLOB}b.md">b</a>\n')


def readme(before="", rows=ROWS, after=""):
    return ("# secureconfig\n\n## Guide index\n\n" + before + "### Web\n\n" + rows + after)


def parser_problem():
    """Why the pinned parser cannot run here, or None when it can."""
    try:
        gate_parser(required=True)
    except ParserUnavailable as exc:
        return str(exc)
    except Exception as exc:  # noqa: BLE001  any failure to load the parser skips its cases
        return "the pinned parser cannot be loaded: " + " ".join(
            f"{type(exc).__name__}: {exc}".split())
    return None


def section(name, start):
    """The named section's text from its line `start` on, to the next section."""
    suite = (TOOLS / "run_all_checks.sh").read_text(encoding="utf-8")
    head = f"# section: {name}\n"
    assert suite.count(head) == 1, f"no single {name} section"
    text = suite.split(head, 1)[1].split("\n# section: ", 1)[0]
    assert text.count(start) == 1, f"no single {start!r} line in {name}"
    return text[text.index(start):]


def not_a_guide():
    """The suite's not_a_guide() function, which the guide-wiring section calls."""
    suite = (TOOLS / "run_all_checks.sh").read_text(encoding="utf-8")
    return "not_a_guide() {" + suite.split("\nnot_a_guide() {", 1)[1].split("\n}", 1)[0] + "\n}\n"


def run_gate(name, readme_text, llms_text=LLMS, lock_text=None):
    """Run one section on a fixture tree; return (exit status, output)."""
    start = "wired=1\n" if name == "guide-wiring" else "if cat_diff=$(python3 - <<'PY'\n"
    with tempfile.TemporaryDirectory(prefix="guide-index-test-") as directory:
        root = Path(directory)
        for sub in ("tools", "scripts", "site/details"):
            (root / sub).mkdir(parents=True)
        for copied in COPIED:
            shutil.copyfile(TOOLS / copied, root / "tools" / copied)
        if lock_text is None:
            shutil.copyfile(TOOLS / LOCK, root / "tools" / LOCK)
        else:
            (root / "tools" / LOCK).write_text(lock_text, encoding="utf-8")
        for guide in ("a.md", "b.md"):
            (root / guide).write_text("# Guide\n", encoding="utf-8")
        (root / "scripts" / "build-llms-full.sh").write_text('GUIDES=" README.md a.md b.md"\n',
                                                             encoding="utf-8")
        (root / "site" / "llms.txt").write_bytes(llms_text.encode("utf-8"))
        (root / "site" / "details" / "index.html").write_text(PAGE, encoding="utf-8")
        (root / "README.md").write_bytes(readme_text.encode("utf-8"))
        script = ("set -uo pipefail\nfail=0\n"
                  "ok()  { printf '  ok    %s\\n' \"$1\"; }\n"
                  "bad() { printf '  FAIL  %s\\n' \"$1\"; fail=1; }\n"
                  f"python3() {{ {shlex.quote(sys.executable)} \"$@\"; }}\n"
                  + not_a_guide() + section(name, start) + '\nexit "$fail"\n')
        result = subprocess.run(["bash", "-c", script], cwd=root, capture_output=True,
                                text=True, encoding="utf-8", timeout=120)
        return result.returncode, result.stdout + result.stderr


# (label, section, README text, site/llms.txt text, passes, a fragment the output holds)
KEPT = (
    ("guide-wiring: both rows indexed", "guide-wiring", readme(), LLMS, True, WIRED),
    ("guide-wiring: a row inside a comment block is not indexed", "guide-wiring",
     readme(rows=ROWS.replace("| [b.md](b.md) | b |\n", ""),
            after="\n<!--\n| [b.md](b.md) | b |\n-->\n"), LLMS, False,
     "  FAIL  b.md is not indexed in README.md\n"),
    ("guide-categories: the same categories", "guide-categories", readme(), LLMS, True, SAME),
    ("guide-categories: a category inside a README comment block is not read",
     "guide-categories", readme(after="\n<!--\n### Old\n-->\n"), LLMS, True, SAME),
    ("guide-categories: a category inside a site/llms.txt comment block is not read",
     "guide-categories", readme(), LLMS + "\n<!--\n## Old\n-->\n", True, SAME),
)
# Each of these passed before this rule, which now refuses the raw HTML in it.
CHANGED = (
    ("guide-wiring: an HTML block in README.md is refused", "guide-wiring",
     readme(after="\n<details>\n<summary>More</summary>\n</details>\n"), LLMS, False,
     "  FAIL  README.md cannot be read for its guide rows: RawHtml: raw HTML in the block"),
    ("guide-categories: an inline comment in README.md is refused", "guide-categories",
     readme(before="Old <!-- note --> text.\n\n"), LLMS, False, "README.md: raw HTML in the block"),
    ("guide-categories: an inline comment in site/llms.txt is refused", "guide-categories",
     readme(), LLMS.replace("): a\n", "): a <!-- note -->\n"), False,
     "site/llms.txt: raw HTML in the block"),
)
# Each of these failed, or passed unseen, under the code-blind strip this rule replaced, which
# removed text from a "<!--" in code through the next "-->".
FIXED = (
    ("guide-wiring: code-span opener and closer around the rows", "guide-wiring",
     readme(before="Write `<!--` to open a comment.\n\n", after="\nWrite `-->` to close it.\n"),
     LLMS, True, WIRED),
    ("guide-wiring: fenced code opener and closer around the rows", "guide-wiring",
     readme(before="```html\n<!--\n```\n\n", after="\n```html\n-->\n```\n"), LLMS, True, WIRED),
    ("guide-categories: a README category after a code-span opener is read",
     "guide-categories",
     readme(after="\nWrite `<!--` to open one.\n\n### Extra\n\nWrite `-->` to close it.\n"),
     LLMS, False, "README guide-index categories: ['Web', 'Extra']"),
    ("guide-categories: a site/llms.txt category after a code-span opener is read",
     "guide-categories", readme(),
     LLMS + "\nWrite `<!--` to open one.\n\n## Extra\n\nWrite `-->` to close it.\n", False,
     "site/llms.txt categories: ['Web', 'Extra']"),
)


def other_lock():
    """A lock pinning a markdown-it-py version that is not the installed one."""
    try:
        installed = version("markdown-it-py")
    except PackageNotFoundError:
        installed = None
    digest = " --hash=sha256:" + "0" * 64
    wanted = "0.0.2" if installed == "0.0.1" else "0.0.1"
    return f"markdown-it-py=={wanted}{digest}\nmdurl==0.1.2{digest}\n"


def main():
    failures, count, skipped = [], 0, 0
    problem = parser_problem()
    for label, name, text, llms, passes, fragment in KEPT + CHANGED + FIXED:
        if problem is not None:
            skipped += 1
            continue
        count += 1
        status, output = run_gate(name, text, llms)
        if (status == 0) != passes or fragment not in output or "Traceback" in output:
            failures.append(f"{label}: exit {status}: {' | '.join(output.splitlines())}")
        elif not passes and "  FAIL  " not in output:
            failures.append(f"{label}: no FAIL line: {' | '.join(output.splitlines())}")
        elif name == "guide-categories" and not passes and DIFFER not in output:
            failures.append(f"{label}: no category FAIL line: {' | '.join(output.splitlines())}")
        elif "cannot be read for its guide rows" in fragment and "is not indexed" in output:
            failures.append(f"{label}: not one cause line: {' | '.join(output.splitlines())}")
    for name, fragment in (
            ("guide-wiring", "README.md cannot be read for its guide rows: ParserUnavailable: "),
            ("guide-categories", "README.md's and site/llms.txt's sections need the pinned "
                                 "Markdown parser: ")):
        count += 1
        status, output = run_gate(name, readme(), LLMS, other_lock())
        if (status != 1 or fragment not in output or "Traceback" in output
                or "is not indexed" in output):
            failures.append(f"{name}: another pinned version: exit {status}: "
                            f"{' | '.join(output.splitlines())}")
    if failures:
        for failure in failures:
            print(f"  FAIL  guide-index gates self-test: {failure}")
        return 1
    print(f"  ok    {count} recorded cases for the guide-wiring and guide-categories gates")
    if skipped:
        print(f"  skip  {skipped} recorded cases need the pinned parser, which cannot run "
              f"here: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
