#!/usr/bin/env python3
"""Cases for tools/check_install_blocks.py, the CI gate that holds scripts/build-site.py's simple
reading of README.md's install section to the pinned CommonMark parser's.

Each case edits this checkout's README.md and runs the gate's compare() on it with the pinned
parser:

  - AGREE: README.md as it is, the shell block edited, the shell block fenced with tildes, and
    README.md with CRLF line endings pass, and compare() returns the 5 blocks install_blocks()
    read;
  - PLAIN: README.md may hold no raw HTML outside a whole HTML comment (the README reader gate),
    so the collapsed section of Maintainer Prime's ruling of 2026-12-05 is on the site pages only:
    to the pinned parser the install section holds no HTML block and no inline HTML; README.md
    with the older-version blocks wrapped in a <details> block fails that check. README.md gives
    1 route, the shared catalogue's (Maintainer Prime's ruling of 2026-12-12, which
    tools/test_build_site.py checks);
  - MISREAD: layouts install_blocks() accepts but reads differently from CommonMark fail, and
    install_blocks() is first shown to accept each, so the gate is what catches it, and each fails
    for its own reason: the in-session block commented out, the in-session block inside an HTML
    block, an indented code block in the section, a fence in a block quote, a setext level-2
    heading before the shell block, a second install heading in setext form, the in-session
    block commented out beside an added indented code block (5 blocks to each reader, not the same
    5), and the in-session block inside an HTML block beside an added fence in a block quote (5
    blocks to each reader with the same info strings in the same order, which a gate comparing
    only the number of blocks and their info strings would pass), all 5 blocks commented out above
    an HTML block holding a level-2 heading line, with copies of all 5 after it (each pair differs
    only in its line);
  - FIELD: README.md as it is, read by a parser that changes one field of the first block's token
    from the pinned parser's reading, fails for each of the 5 fields compare() checks (type, depth,
    line, info string and content), so dropping any one field from compare() fails a case;
  - REFUSED: a layout install_blocks() refuses (4 blocks, a sixth block, the 2 merged blocks that
    each hold 2 forms of the route, 5 blocks of which the first holds 2 slash commands, the
    in-session block commented out beside a visible replacement, and a NUL character after a space
    in the shell block, which the build reads as an extra argument) fails, naming the build's
    refusal;
  - COUNT: a site build changed to accept another count, read with this gate, still fails, because
    the gate requires 5 blocks itself: a build that accepts 4 blocks, one that accepts 6 and one
    that reads the 2 merged blocks, each on a README.md holding that many blocks, so that the
    pinned parser agrees with the build and only the gate's own count can catch it.

Then the gate itself runs: on this checkout it exits 0 with its ok line, and on a copy whose lock
pins another markdown-it-py, or cannot be parsed, it exits 2 with 1 FAIL line and no traceback.
These cases need the pinned parser; without it the test fails at start-up, naming the cause.
Exit 0 ok, 1 on a finding.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import check_install_blocks as gate  # noqa: E402

build_site = gate.build_site
# The files a copy of the gate needs: the gate, the parser loader and its imports, the site build
# and its imports, and README.md.
COPIED = ("tools/check_install_blocks.py", "tools/check_verify_marking.py", "tools/_markdown.py",
          "tools/_reason.py", "tools/_verify_sections.py", "tools/check_csp_hashes.py",
          "tools/gen_hosted.py", "tools/_archives.py", "scripts/build-site.py", "README.md")
HASH = "--hash=sha256:" + "0" * 64


class FieldChanged:
    """The pinned parser, with one attribute of the first fence token of each reading changed."""

    def __init__(self, parser, attr, value):
        self.parser, self.attr, self.value = parser, attr, value

    def parse(self, text):
        tokens = self.parser.parse(text)
        setattr(next(t for t in tokens if t.type == "fence"), self.attr, self.value)
        return tokens


def run_copy(lock):
    """(exit, output) of the gate run on a copy of this checkout's files with lock as its
    tools/requirements-gates.txt."""
    d = Path(tempfile.mkdtemp())
    try:
        for rel in COPIED:
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, d / rel)
        (d / "tools" / "requirements-gates.txt").write_text(lock, encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(d / "tools" / "check_install_blocks.py")],
                           capture_output=True, text=True, timeout=120)
        return r.returncode, (r.stdout + r.stderr).rstrip("\n")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def plain_layout(text, parser):
    """The PLAIN check's findings on README text, as strings: to the pinned parser the install
    section holds no HTML block and no inline HTML."""
    try:
        build_site.install_blocks(text)
    except build_site.SourceError as exc:
        return [f"scripts/build-site.py refuses README.md: {exc}"]
    tokens = parser.parse(text)
    heads = [(t.map[0] + 1, tokens[i + 1].content) for i, t in enumerate(tokens)
             if t.type == "heading_open" and t.tag == "h2"]
    start = next((at for at, title in heads if title == build_site.INSTALL[3:]), None)
    if start is None:
        return ["the pinned parser finds no install heading"]
    end = next((at for at, _ in heads if at > start), len(text.split("\n")) + 1)
    found = []
    raw = [t.map[0] + 1 for t in tokens if t.map and start < t.map[0] + 1 < end
           and (t.type == "html_block" or any(c.type == "html_inline" for c in t.children or ()))]
    if raw:
        found.append(f"the install section holds raw HTML at line(s) {raw}, which README.md may "
                     f"not carry outside a whole HTML comment")
    return found


def main():
    try:
        parser = gate.gate_parser(required=True)
    except Exception as exc:  # noqa: BLE001  any failure to load the parser stops every case
        cause = " ".join(f"{type(exc).__name__}: {exc}".split())
        print(f"  FAIL  the pinned parser cannot be loaded, so no case ran: {cause}")
        return 1
    failures = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    blocks = build_site.install_blocks(readme)
    info = {key: fence for key, fence, _ in build_site.INSTALL_FENCES}
    fenced = [f"```{info[key]}\n{body}\n```\n" for key, _, body in blocks]
    if len(blocks) != 5 or any(readme.count(b) != 1 for b in fenced):
        print("  FAIL  README.md does not hold the 5 install blocks the build read, each once as "
              "a ```text or a ```bash block, so no case ran")
        return 1
    bodies = {key: body for key, _, body in blocks}
    by_key = dict(zip(bodies, fenced))
    # The route's blocks by role: its one-line blocks, its two-step blocks' bodies, and the last
    # block of the section (its two-step shell block).
    session, shell = bodies["shared_session"], bodies["shared_shell"]
    add_body, steps_body = bodies["shared_session_add"], bodies["shared_shell_steps"]
    session_block, shell_block = by_key["shared_session"], by_key["shared_shell"]
    steps_block = fenced[-1]
    merged_session = f"```text\n{session}\n{add_body}\n```\n"
    merged_shell = f"```bash\n{shell}\n{steps_body}\n```\n"
    # The merged layout, as in the first draft of #1388: 2 forms in each of 2 blocks, so that 1
    # Copy copies 2 slash commands or 3 shell lines; the section then holds only those 2 blocks.
    merged = readme
    for key, b in by_key.items():
        merged = merged.replace(b, {"shared_session": merged_session,
                                    "shared_shell": merged_shell}.get(key, ""), 1)
    # The edit keeps the block 1 route, its marketplace named by its GitHub URL: each line takes
    # exactly its arguments, so the build refuses an appended option.
    edited = shell.replace("--marketplace ", "--marketplace https://github.com/", 1)
    agree = {
        "README.md as it is": readme,
        "the shell block edited": readme.replace(shell_block, f"```bash\n{edited}\n```\n", 1),
        "the shell block fenced with tildes": readme.replace(shell_block, f"~~~bash\n{shell}\n~~~\n", 1),
        "CRLF line endings": readme.replace("\n", "\r\n"),
    }
    indented = "\n    /plugin install other@other\n"
    commented_all = readme
    for b in fenced[:-1]:
        commented_all = commented_all.replace(b, f"<!--\n{b}-->\n", 1)
    commented_all = commented_all.replace(
        fenced[-1], f"<!--\n{fenced[-1]}-->\n\n<div>\n## Elsewhere\n</div>\n\n" + "\n".join(fenced),
        1)
    # (README text, the part of the gate's finding that names the difference)
    misread = {
        "the in-session block commented out":
            (readme.replace(session_block, f"<!--\n{session_block}-->\n", 1),
             "finds 4 code blocks (first lines"),
        "the in-session block inside an HTML block":
            (readme.replace(session_block, f"<div>\n{session_block}</div>\n", 1),
             "finds 4 code blocks (first lines"),
        "an indented code block in the section":
            (readme.replace(shell_block, shell_block + indented, 1), "finds 6 code blocks"),
        "a fence in a block quote":
            (readme.replace(shell_block, shell_block + "\n> ```text\n> /plugin install "
                            "other@other\n> ```\n", 1), "finds 6 code blocks"),
        "a setext level-2 heading before the shell block":
            (readme.replace(shell_block, "Elsewhere\n---------\n\n" + shell_block, 1),
             "finds 1 code block (first line"),
        "a second install heading in setext form":
            (readme + f"\n{build_site.INSTALL[3:]}\n{'-' * len(build_site.INSTALL[3:])}\n",
             "finds 2 level-2 headings"),
        # As many blocks to both readers, but not the same ones.
        "the in-session block commented out and an indented code block added":
            (readme.replace(session_block, f"<!--\n{session_block}-->\n", 1)
             .replace(shell_block, shell_block + indented, 1), "code block 1 is, to the pinned "
             "parser, a fence"),
        # As many blocks to both readers, with the same info strings in the same order, so only
        # the line, depth and content tell them apart: the parser's first block is the quoted one.
        "the in-session block inside an HTML block and a quoted fence added after it":
            (readme.replace(session_block, f"<div>\n{session_block}</div>\n\n> ```text\n> /plugin "
                            f"install other@other\n> ```\n", 1),
             "code block 1 is, to the pinned parser, a fence at depth 1"),
        # The build's reader ends the section at the heading line inside the HTML block and reads
        # the 5 commented-out blocks; the parser reads the copies after it. Only the lines differ.
        "all 5 blocks commented out above an HTML block with a heading line, and copies after it":
            (commented_all, "code block 1 is, to the pinned parser, a fence at depth 0"),
    }
    # (field, the change to the first block's token): compare() must report each on its own.
    first = next(t for t in parser.parse(readme) if t.type == "fence")
    field = {
        "type": ("type", "code_block"),
        "depth": ("level", first.level + 1),
        "line": ("map", [first.map[0] + 1, first.map[1] + 1]),
        "info string": ("info", first.info + "x"),
        "content": ("content", first.content + "x\n"),
    }
    # A sixth block that is 1 whole route: it adds the shared catalogue by its GitHub URL, a
    # marketplace the build knows (INSTALL_MARKETPLACES), and installs the plugin from it, so that
    # the build refuses it for the count alone and a build changed to accept 6 blocks accepts it.
    sixth = ("\n```bash\nclaude plugin marketplace add https://github.com/jposluns/plugins\n"
             "claude plugin install secureconfig@jposluns\n```\n")
    refused = {
        "4 blocks": readme.replace(steps_block, "", 1),
        "a sixth block": readme.replace(steps_block, steps_block + sixth, 1),
        "the 2 merged blocks that each hold 2 forms of the route": merged,
        "5 blocks, the first holding 2 slash commands":
            readme.replace(session_block, merged_session, 1),
        "the in-session block commented out beside a visible replacement":
            readme.replace(session_block, f"<!--\n{session_block}-->\n\n```text\n/plugin install "
                           f"wrong@wrong\n```\n", 1),
        # A NUL after a space is a second argument on the install line, which the build refuses
        # since #1388's QA round 1, so this is no longer a layout only the gate catches.
        "a NUL character in the shell block":
            readme.replace(shell_block, f"```bash\n{shell} \x00\n```\n", 1),
    }
    cases = 0
    for desc, text in agree.items():
        cases += 1
        found, got = gate.compare(text, parser)
        if found or len(got) != 5:
            failures.append(f"{desc}: the gate should pass with 5 blocks: {found!r}, {got!r}")
    # PLAIN: README.md may hold no raw HTML outside a whole HTML comment (the README reader gate),
    # so the collapsed section of Maintainer Prime's ruling of 2026-12-05 is on the site pages
    # only. The AGREE case above shows that the 5 fences are still the top-level fences
    # install_blocks() reads; the edited layout shows the check is not vacuous.
    add_block = by_key["shared_session_add"]
    wrapped = (readme.replace(add_block, "<details>\n<summary>For Claude Code older than "
                              "v2.1.292</summary>\n\n" + add_block, 1)
               .replace(steps_block, steps_block + "\n</details>\n", 1))
    plain = {
        "README.md as it is": (readme, None),
        "the older-version blocks wrapped in a <details> block": (wrapped, "holds raw HTML"),
    }
    for desc, (text, reason) in plain.items():
        cases += 1
        if reason is not None and text == readme:
            failures.append(f"{desc}: the case's edit did not change README.md")
            continue
        found = plain_layout(text, parser)
        if reason is None and found:
            failures.append(f"{desc}: the install section should hold no raw HTML: {found!r}")
        elif reason is not None and not any(reason in f for f in found):
            failures.append(f"{desc}: the check should report {reason!r}: {found!r}")
    for desc, (text, reason) in misread.items():
        cases += 1
        if text == readme:
            failures.append(f"{desc}: the case's edit did not change README.md")
            continue
        try:
            build_site.install_blocks(text)
        except build_site.SourceError as exc:
            failures.append(f"{desc}: install_blocks() refused it, so the case does not show the "
                            f"gate catching a misreading: {exc}")
            continue
        found, _ = gate.compare(text, parser)
        if not found or not any(reason in f for f in found):
            failures.append(f"{desc}: the gate should report the parser's different reading "
                            f"({reason!r}): {found!r}")
    for desc, change in field.items():
        cases += 1
        found, _ = gate.compare(readme, FieldChanged(parser, *change))
        if len(found) != 1 or "code block 1 is, to the pinned parser" not in found[0]:
            failures.append(f"a block whose {desc} alone differs: the gate should report code "
                            f"block 1 once: {found!r}")
    for desc, text in refused.items():
        cases += 1
        found, got = gate.compare(text, parser)
        if got or len(found) != 1 or "scripts/build-site.py refuses README.md" not in found[0]:
            failures.append(f"{desc}: the gate should report the build's refusal: {found!r}")

    # COUNT: a site build changed to accept another count, on a README.md holding that many
    # blocks. The pinned parser then agrees with the build, so only the gate's own count of 5
    # catches it; the same compare() with that count set to the build's passes, which shows it.
    fences, routes, reader = (build_site.INSTALL_FENCES, build_site.INSTALL_ROUTES,
                              build_site.install_blocks)
    forms = build_site.INSTALL_FORMS
    (positions, market), = routes  # the 1 route: its 5 positions and its marketplace

    def merged_reader(text):
        """The 2 merged blocks of `merged`, at their lines, as a build that reads them would."""
        lines = text.split("\n")
        head = lines.index(build_site.INSTALL)
        return [("shared_session", lines.index("```text", head) + 1, merged_session[8:-5]),
                ("shared_shell", lines.index("```bash", head) + 1, merged_shell[8:-5])]

    count = {
        "a build that accepts 4 blocks":
            (fences[:4], ((positions[:4], market),), reader, readme.replace(steps_block, "", 1)),
        "a build that accepts 6 blocks":
            (fences + (("extra_shell_steps", "bash", "claude plugin "),), routes, reader,
             readme.replace(steps_block, steps_block + sixth, 1)),
        "a build that reads the 2 merged blocks": (fences, routes, merged_reader, merged),
    }
    for desc, (lenient, pairs, read, text) in count.items():
        cases += 1
        build_site.INSTALL_FENCES, build_site.INSTALL_ROUTES = lenient, pairs
        build_site.INSTALL_FORMS = {**forms, "extra_shell_steps": "steps"}
        build_site.install_blocks = read
        try:
            accepted = len(read(text))
            found, _ = gate.compare(text, parser)
            gate.BLOCKS = accepted
            unchecked, _ = gate.compare(text, parser)
        except build_site.SourceError as exc:
            failures.append(f"{desc}: the changed build refused the case's README.md: {exc}")
            continue
        finally:
            build_site.INSTALL_FENCES, build_site.INSTALL_ROUTES = fences, routes
            build_site.INSTALL_FORMS = forms
            build_site.install_blocks, gate.BLOCKS = reader, 5
        if accepted == 5 or unchecked:
            failures.append(f"{desc}: the case does not give a build and a parser that agree on "
                            f"{accepted} blocks: {unchecked!r}")
        if len(found) != 1 or "must hold exactly 5" not in found[0]:
            failures.append(f"{desc}: the gate should require 5 blocks itself: {found!r}")

    rc, out = run_copy((ROOT / "tools" / "requirements-gates.txt").read_text(encoding="utf-8"))
    cases += 1
    if rc != 0 or not out.startswith("  ok    ") or "FAIL" in out:
        failures.append(f"the gate on this checkout's files should pass: exit {rc}, {out!r}")
    for desc, lock in (("pins another markdown-it-py",
                        f"markdown-it-py==0.0.1 {HASH}\nmdurl==0.0.1 {HASH}\n"),
                       ("cannot be parsed", "markdown-it-py\n")):
        rc, out = run_copy(lock)
        cases += 1
        lines = out.splitlines()
        if (rc != 2 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
                or "pinned parser" not in lines[0] or "Traceback" in out):
            failures.append(f"the gate with a lock that {desc} should exit 2 in 1 FAIL line: "
                            f"exit {rc}, {out!r}")

    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {cases} cases for the install-section gate: {len(agree)} layouts both readers "
          f"agree on, {len(plain)} layouts of the raw-HTML check (README.md as it is passes; "
          f"the older-version blocks in a <details> block fail), "
          f"{len(misread)} the site build's reader misreads and the gate catches, "
          f"{len(field)} fields of a block each caught on its own, {len(refused)} the build "
          f"refuses, {len(count)} builds accepting another count that the gate's own count of 5 "
          f"catches, and the gate run on this checkout, on a lock pinning another version and on "
          f"a lock it cannot parse")
    return 0


if __name__ == "__main__":
    sys.exit(main())
