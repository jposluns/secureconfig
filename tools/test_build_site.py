#!/usr/bin/env python3
"""Cases for scripts/build-site.py: its refusals, its base path, and its --check mode.

The refusals are SPECIFICATION section 12's: a page carrying a dash character (U+2010 to
U+2015, U+2212), an inline style or style= attribute, an inline script, an on* attribute or "what
this is" framing is never written. Each is planted in a real generated page and must be refused,
while the page as generated passes. An on* attribute is a name in a tag: an onload after a quoted
value holding ">" is refused, and the word "on" inside a closed quoted value (a description reading
"Read on GitHub") is not refused.
The base path must reach every internal link and asset at / (the default since promotion) and at
/draft/ (the staging form the `draft` branch uses). The live site carries no /draft/ page
(baseline SPECIFICATION section 4.1 item 0): the root build writes no page under draft/, writes
the same pages as the staged build, and no root page names /draft/. At the root every page is
indexable except the 404 page, which carries the noindex meta; a staged build is noindex
everywhere. At the root each indexable page carries its title, description, the link-preview tags
(og:site_name after og:type) and its canonical in the template's head order, each tag with its
full value (the page title with " | SecureConfig.ai", the description from site-src/content.json,
the card's alt text); the 404 page and every page of a staged build carry no previews or canonical.
Every page, the 404 included, at both bases, carries the light and dark switch
of baseline 1.6.0 (SPECIFICATION 7.33) exactly as the reference pages write it, once, as the last
child of the top bar after its nav, and loads scheme.js once, right after the touch icon and
before the first stylesheet, with data-cfasync="false" before src and no defer or async.
The landing page carries the About line of baseline 1.7.0 (SPECIFICATION 7.24) exactly once, with
1 ordinary space after each dot span and none before it.
The For AI assistants page carries the Claude Code install commands of README.md's install
section as 5 copy blocks, 1 route in 1 form each (the shared catalogue's marketplace, the only
route README.md gives, in each form), read from that section only (site-src/content.json
carries none) by the build's standard-library reader, install_blocks(). A README whose shell
block is edited and fenced with tildes, or whose in-session, shell or older-version add or
shell blocks are edited (each edit naming the block's marketplace by its GitHub URL), or whose
shared shell block names its marketplace in upper case, puts that block on the page, and the
reader reads the same blocks at the same lines with CRLF or CR line endings. The build refuses a
section of 4 blocks and of 6 blocks, and a block holding 2 slash commands or its commands twice.
It also refuses a section with the in-session block commented out beside a visible
replacement (which it reads as a sixth block), mismatched fence lengths on either block (an
opening fence longer than its closing one, or shorter), the blocks swapped, the shell block
holding the in-session commands, a block adding another known marketplace than the rest of the
route, an empty in-session block, an indented fence, and a README
with no install section or a second one. It refuses an install line that installs from another
marketplace than the 1 its route's add lines register, another plugin, or no
marketplace; a marketplace whose name the build does not know; an extra argument on an add or an
install line; and the route moved to this repository's marketplace, as written, in another case
or by its GitHub URL, since the 5 blocks must add jposluns/plugins (INSTALL_ROUTES).
By Maintainer Prime's direction and ruling of 2026-12-12 README.md and the For AI assistants and
Install pages give only the shared catalogue's route (PUBLISHED_ROUTE): the build has no
SECOND_ROUTE, no content.json second_summary line, and no page at either base, nor site/llms.txt,
site/llms-full.txt or any part of README.md, shows this repository's add line, one-line
--marketplace form or install argument (OWN_ROUTE_TEXTS), as owner/repo or by GitHub URL, a check
that must flag a planted copy of each, by https or http, with or without www.
(GITHUB_URL_FORMS). The README.md check is one function that reads the whole README file it is
given, run on README.md itself (the self-test fails when that call is missing or its result is
not added to the failures, README_CHECKED); it must flag a scratch copy of README.md with each
of them, each URL form or SECOND_SUMMARY planted, separately, each as written, in upper case and
with each space replaced by a run of mixed whitespace (LF, space, tab: README_PLANT_RUN), before
the first "## " heading, inside the install section, after the last "## " section, inside a whole
HTML comment, inside a backtick-fenced code block, inside a tilde-fenced code block and inside an
inline code span; it must report a copy with no install section heading and a copy with no "## "
section after its install section.
By Maintainer Prime's request of 2026-12-10 the route's one-line blocks stay in view and its
older-version blocks (OLDER_STEPS) sit together in 1 more details element, closed by default,
whose summary names the minimum version of the page's own one-line caption and the route ("For
Claude Code older than v2.1.292 (shared catalogue)"), holding no one-line block and no other
route's block, and each summary is also pinned as literal text.
README.md may hold no raw HTML outside a whole HTML comment (the README reader gate), so its
install section holds no <details> or <summary>; it holds each of the 5 blocks once, under its
label, and README.md holds SECOND_SUMMARY or any of OWN_ROUTE_TEXTS in none of the places, letter
cases and whitespace forms the plants above test.
This repository's .claude-plugin/marketplace.json stays as an unpublished backup, so its name must
stay the one INSTALL_MARKETPLACES records for jposluns/secureconfig and it must list
INSTALL_PLUGIN. None of these cases needs a Markdown parser. What the
reader cannot see, such as a block hidden in an HTML comment, is for tools/check_install_blocks.py
to catch, with its cases in tools/test_install_blocks.py.
--check must report a one-byte change, an extra page (.html or .htm in any case) and a missing
page at any base; a stray file outside assets/baseline/ other than assets/site.css is refused at
both bases, except at the root a published file (PUBLISHED, such as llms.txt) beside the pages.
A staged build refuses every file under images/ (the card, its Teams-crop view, another name,
another case, a nested copy); a card file that is a symbolic link is refused like any other file
there, not detected as a link, so that case shows only that a link is no exception. The root
refuses the crop view, which is not a published file. At the root it refuses a staged build written under draft/ beside the pages (SPECIFICATION
section 4.1 item 3: `main` never carries the draft).
older_summary() must raise SourceError, carrying its own message, on each of 5 refusal cases
(OLDER_SUMMARY_CASES): a caption with no minimum version, a caption with 2 minimum versions, a
key in no one-line form, a key in no route, and no captions.
The unlisted advisory is written at advisories/n8n-2026-11-07-jposluns.html only, with its
one-line summary as the first paragraph under the Title heading and Maintainer Prime's reporter
details. Its plain-text copy, advisories/n8n-2026-11-07-jposluns.txt, is the one text file the
build writes: it carries no HTML or Markdown, the page's section labels in order and every
content.json entry of the advisory; a backtick, a dash character, a tag, a character reference, a
Markdown link or "what this is" framing planted in it is refused; and --check reports a change to
it, its absence and a stray advisories/other.txt beside it.
At the root, --check admits the 3 versioned release archive names in downloads/, refuses a latest
name and a folder there, and exits 2 when downloads/ cannot be listed (skipped when run as root,
which can list it); a staged build refuses any file in downloads/. download_problems() itself
accepts secureconfig-<version>.zip, secureconfig-flat-<version>.zip and
secureconfig-plugin-<version>.zip, the version an X.Y.Z such as 1.1.0 or a legacy 1.0.<N> such as
1.0.1604, and a file of exactly the per-file cap, and refuses the 3 latest names, wrong names
and version forms (a non-ASCII digit
first or later among them), a folder (empty, holding a valid archive name, or itself under a valid
name), a symbolic link to a file and to a folder under a valid name, a FIFO under a valid name
(where the platform has os.mkfifo), an oversized file, and a total over the total cap, reported
once. The total counts every regular file with a valid name, an oversized one included, and no
refused entry. downloads/ itself as a symbolic link is refused, a downloads/ that cannot be listed
raises OSError (skipped as root), and the caps are exactly 20 MiB and 200 MiB.
The --check mode prints with ascii(), whole and with the output folder in front, the path that
starts each finding and the path after "cannot read" in a read error, and the folder in its ok
line, so the quote opens at the start of the path. NAME_CASES plants a name carrying a newline and
a forged ok line, an ESC, or a byte that is not UTF-8, at the root (a stray file and an extra
page), in a staged build and in downloads/ (a folder, a latest name and other names), and the
output, read as bytes, must hold the escaped path and no forged line, raw ESC, byte that is not
UTF-8 or traceback. The same holds for an output folder whose name carries all three (OUT_NAME):
on a fresh build, a stray file, a page it cannot read and a downloads/ it cannot list (skipped as
root), --check must print those paths escaped.
At the root, --check also admits the 2 generated hosted files, `_redirects` and
`marketplace.json`, only when each equals, byte for byte, what tools/gen_hosted.py writes from
the release record and the redirect allowlist read beside the output folder. Those cases cover
both files admitted as generated, an edited catalog digest, an appended redirect, a missing
`_redirects` with a record behind it, a `marketplace.json` left behind with no record, and an
unparsable plugin/plugin.json and one nested too deeply to parse, each with a record behind it
(a read error, exit 2, no traceback). A site-src/content.json nested too deeply to parse and one
that is a JSON array each raise the build's read error, SourceError (exit 2), in process.
The schema cases (schema_cases()) remove, one at a time, each key CONTENT_SCHEMA requires, at the
first list item where it occurs, and give each a value of another JSON type; each must raise
SourceError naming the key. Removing each key the file holds, at the first list item where it
occurs, must raise SourceError or build every page and the plain-text copy. An evidence pair
of 3 items, a boolean rule number, a numeric next line and a null rule_edits are read errors
too. A null guides.next.line must build every page and the plain-text copy as with that key
removed, and the script on a tree whose content.json has no "home" exits 2 in 1 FAIL line
naming it.
"""
import contextlib
import hashlib
import html
import io
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
SCRIPT = ROOT / "scripts" / "build-site.py"
sys.path.insert(0, str(TOOLS))
import gen_hosted  # noqa: E402  (writes the byte-exact generated hosted files in fixtures)

spec = importlib.util.spec_from_file_location("build_site", SCRIPT)
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)
ROBOTS_META = '<meta name="robots" content="noindex, nofollow">'
# The switch as baseline 1.6.0's reference pages write it (reference/404.html, line 18), copied
# here by hand so that a drift in the generator's copy is caught.
REFERENCE_SWITCH = (
    '<button class="scheme" type="button" data-scheme-toggle aria-pressed="false" hidden><svg '
    'class="moon" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
    'focusable="false"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/></svg>'
    '<svg class="sun" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
    'focusable="false"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 '
    '12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>'
    '</svg><span class="vh">Dark mode</span></button>')
# The About line as baseline 1.7.0's SPECIFICATION section 7.24 writes it, copied here by hand: 1
# ordinary space after each dot span and none before it, so the line breaks only after a dot.
DOT = '<span class="dot" aria-hidden="true">&middot;</span>'
ABOUT_LINE = (
    f'<p class="about"><a href="/disclosure/">Disclosure</a>{DOT} <a href="/license/">Licence</a>'
    f'{DOT} <a href="https://posluns.ca/privacy/" target="_blank" rel="noopener noreferrer">Privacy'
    f'<span class="vh"> (opens in a new tab)</span></a>{DOT} <a href="https://posluns.ca/security/" '
    'target="_blank" rel="noopener noreferrer">Security<span class="vh"> (opens in a new tab)</span>'
    '</a></p>')
# Each page with link previews at the root: its title and the site-src/content.json key of its
# description.
PREVIEWS = {"index.html": ("Home", "home"), "about/index.html": ("About", "about"),
            "details/index.html": ("Details", "guides"),
            "for-ai/index.html": ("For AI assistants", "for_ai"),
            "use/index.html": ("Use it", "for_humans"),
            "install/index.html": ("Install", "install"),
            "checklist/index.html": ("Checklist", "checklist"),
            "disclosure/index.html": ("Disclosure", "disclosure"),
            "license/index.html": ("Licence", "license")}
# The pages that are noindex at the root and carry no link previews, canonical or description: the
# 404 page and the one unlisted advisory (Maintainer Prime's instruction), both built like the 404.
ADVISORY = "advisories/n8n-2026-11-07-jposluns.html"
# The quality matrix page is noindex by the GQS-ADOPT decision: no canonical, previews, menu entry
# or sitemap row, built like the 404 and the advisory.
NOINDEX_NAMES = {"404.html", ADVISORY, "quality/index.html"}
# The advisory's plain-text copy, which the build writes beside the pages (Builder.texts).
ADVISORY_TEXT = "advisories/n8n-2026-11-07-jposluns.txt"


def refused(text):
    try:
        build_site.refuse("page", text)
    except build_site.Refused as exc:
        return str(exc)
    return None


def template_cases(builder, pages):
    """Site template 1.1 for this draft: the page map, the top bar and its slot marks, the 4 Home
    cards, the Next links, and the D-541 rule that only Details links /quality/."""
    failures = []
    for gone in ("guides/index.html", "for-humans/index.html"):
        if gone in pages:
            failures.append(f"the build still writes {gone}, which moved (D-535)")
    for name in ("about/index.html", "use/index.html", "details/index.html"):
        if name not in pages:
            failures.append(f"the build does not write {name} (D-535)")
    bar = ('<nav class="nav" aria-label="Site"><a href="/about/"{0}>About</a><a href="/install/"{1}>'
           'Install</a><a href="/use/"{2}>Use it</a><a href="/details/"{3}>Details</a>'
           '<a href="/for-ai/"{4}>For AI</a><a href="https://github.com/jposluns/secureconfig" '
           'target="_blank" rel="noopener noreferrer">GitHub')
    marks = {"index.html": None, "about/index.html": 0, "install/index.html": 1,
             "use/index.html": 2, "checklist/index.html": 2, "details/index.html": 3,
             "quality/index.html": 3, "for-ai/index.html": 4, "disclosure/index.html": None,
             "license/index.html": None, "404.html": None}
    for name, slot in marks.items():
        cur = [' aria-current="page"' if i == slot else "" for i in range(5)]
        if pages.get(name, "").count(bar.format(*cur)) != 1:
            failures.append(f"{name} lacks the template 1.1 top bar with slot {slot} marked")
    home = pages["index.html"].partition('<ol class="entries">')[2].partition("</ol>")[0]
    cards = re.findall(r'<li><a href="([^"]+)">', home)
    if cards != ["/about/", "/install/", "/use/", "/details/"]:
        failures.append(f"the Home cards are not About, Install, Use it and Details: {cards!r}")
    nexts = {"install/index.html": ("/use/", "Use it"),
             "use/index.html": ("/checklist/", "The verification checklist"),
             "about/index.html": ("/install/", "Install")}
    for name, (href, text) in nexts.items():
        if f'<a class="start" href="{href}">{text} <span class="arrow"' not in pages[name]:
            failures.append(f"{name} does not end with Next: {text} to {href}")
    for name, text in pages.items():
        has = 'href="/quality/"' in text
        if name == "details/index.html" and not has:
            failures.append("details/index.html does not link /quality/ (D-541)")
        if name in ("index.html", "about/index.html") and has:
            failures.append(f"{name} links /quality/, which only Details links (D-541)")
    if 'href="/checklist/"' not in pages["details/index.html"]:
        failures.append("details/index.html does not link /checklist/ (D-536)")
    sections = builder.c["about"]["sections"]
    for s in sections:
        if f'<h2 id="{s["id"]}">{s["title"]}</h2>' not in pages["about/index.html"]:
            failures.append(f"about/index.html lacks the section {s['id']!r}")
    return failures


def quality_matrix_cases(pages):
    """Every guide name in the quality matrix's GUIDE column stays on 1 line: each guide cell is a
    td.nowrap, which the baseline stylesheet sets to white-space: nowrap (cell and code), and no
    other column's cells carry the class (#1601)."""
    failures = []
    rule = "td.nowrap, td.nowrap code { white-space: nowrap; }"
    css = (ROOT / "site" / "assets" / "baseline" / "baseline.css").read_text(encoding="utf-8")
    if rule not in css:
        failures.append(f"the baseline stylesheet no longer holds the no-wrap rule {rule!r}")
    page = pages.get("quality/index.html", "")
    body = page.partition('<div class="tablewrap" tabindex="0"><table>')[2].partition("</table>")[0]
    head = body.partition("<thead>")[2].partition("</thead>")[0]
    if not head.startswith("<tr><th>Guide</th>"):
        failures.append(f"the quality matrix's first column is not GUIDE: {head[:40]!r}")
    rows = re.findall(r"<tr>(.*?)</tr>", body.partition("<tbody>")[2])
    if not rows:
        failures.append("the quality matrix has no guide rows")
    for row in rows:
        cells = re.findall(r"<td[^>]*>", row)
        if not re.match(r'<td class="nowrap"><code>[^<]+</code></td>', row):
            failures.append(f"a quality matrix guide cell lacks the no-wrap rule: {row[:80]!r}")
        if any("nowrap" in c for c in cells[1:]):
            failures.append(f"a quality matrix cell outside GUIDE carries nowrap: {row[:80]!r}")
    return failures


def staged_tree_cases():
    """The root --check has no draft exception since promotion: the --staged-draft flag is gone
    (an unknown option), and a staged tree built under draft/ is refused, as are Draft/, DRAFT/
    and a file named draft."""
    failures = []
    rc, text = run("--check", "--staged-draft")
    if rc != 2 or "--staged-draft" not in text:
        failures.append(f"--staged-draft was not refused as an unknown option: {text!r}")
    d = Path(tempfile.mkdtemp())
    try:
        out = d / "root"
        rc, text = run("--out", str(out))
        rc2, text2 = run("--base", "/draft/", "--out", str(out / "draft"))
        if rc or rc2:
            failures.append(f"the root and staged builds failed: {text!r} {text2!r}")
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or "draft/index.html" not in text:
            failures.append(f"the root --check admitted the staged tree under draft/: {text!r}")
        shutil.rmtree(out / "draft")
        for stray in ("Draft/x.txt", "DRAFT/index.html"):
            path = out / stray
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x", encoding="utf-8")
            rc, text = run("--check", "--out", str(out))
            if rc != 1 or stray not in text:
                failures.append(f"the root --check admitted {stray}: {text!r}")
            shutil.rmtree(path.parent)
        (out / "draft").write_text("x", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or "/draft'" not in text:
            failures.append(f"the root --check admitted a file named draft: {text!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures


def run(*args):
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args], capture_output=True,
                       text=True, timeout=120)
    return r.returncode, (r.stdout + r.stderr).strip()


def named(out, rel):
    """The path --check prints for rel under the output folder out: the whole path, the folder
    included and named as the script names it, with ascii()."""
    shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    return ascii(f"{shown}/{rel}")


def build_from_readme(text, readme):
    """(Builder, None) for the repository's sources with README.md replaced by text, or
    (None, the refusal); a text equal to README.md is an error in the case itself."""
    if text == readme:
        return None, "the case's edit did not change README.md"
    root = Path(tempfile.mkdtemp())
    try:
        for rel in (build_site.CONTENT, build_site.VERSIONED):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, root / rel)
        (root / "README.md").write_text(text, encoding="utf-8")
        try:
            return build_site.Builder("/", root=root), None
        except build_site.SourceError as exc:
            return None, str(exc)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def content_cases():
    """The failures for a site-src/content.json the build cannot use: valid JSON nested past
    gen_hosted.MAX_JSON_DEPTH and a JSON array each raise SourceError, the build's read error
    (exit 2), never another exception."""
    failures = []
    for desc, text, expected in (
            ("nested too deeply to parse", "[" * 100000 + "]" * 100000 + "\n",
             "nested too deeply to parse as JSON"),
            ("a JSON array", "[]\n", "is not a JSON object")):
        root = Path(tempfile.mkdtemp())
        try:
            for rel in (build_site.VERSIONED, build_site.README):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, root / rel)
            (root / build_site.CONTENT).parent.mkdir(parents=True)
            (root / build_site.CONTENT).write_text(text, encoding="utf-8")
            try:
                build_site.Builder("/", root=root)
                why = None
            except build_site.SourceError as exc:
                why = str(exc)
            except Exception as exc:  # noqa: BLE001  an escaping exception is the failure
                why = f"{type(exc).__name__} escaped"
        finally:
            shutil.rmtree(root, ignore_errors=True)
        if why is None or expected not in why:
            failures.append(f"a site-src/content.json {desc} is not a read error naming "
                            f"{expected!r}: {why!r}")
    return failures


def schema_keys(value, shape, where=(), seen=None):
    """[(where, key, inner shape)] for each key CONTENT_SCHEMA requires, at the first place in
    the repository's site-src/content.json where it occurs (one list item stands for the rest),
    with where the keys and list positions that lead to the object holding it. The key an
    Either branches on is left out, since without it the object takes the other shape."""
    seen = set() if seen is None else seen
    found = []
    branch = None
    if isinstance(shape, build_site.Either):
        branch = shape.key
        shape = shape.present if shape.key in value else shape.absent
    if isinstance(shape, dict):
        for key, inner in shape.items():
            name = key.removesuffix("?")
            if name not in value:
                continue
            general = tuple("[]" if isinstance(k, int) else k for k in where) + (name,)
            if not key.endswith("?") and name != branch and general not in seen:
                seen.add(general)
                found.append((where, name, inner))
            found += schema_keys(value[name], inner, where + (name,), seen)
    elif isinstance(shape, list):
        for i, item in enumerate(value):
            found += schema_keys(item, shape[0], where + (i,), seen)
    return found


def every_key(value, where=(), seen=None):
    """[(where, key)] for every key in value at any depth, at the first place each occurs (one
    list item stands for the rest), whether or not the pages read it."""
    seen = set() if seen is None else seen
    found = []
    if isinstance(value, dict):
        for key, inner in value.items():
            general = tuple("[]" if isinstance(k, int) else k for k in where) + (key,)
            if general not in seen:
                seen.add(general)
                found.append((where, key))
            found += every_key(inner, where + (key,), seen)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found += every_key(item, where + (i,), seen)
    return found


def dotted(where, key=None):
    """The path content_problem() names: keys joined by dots, list positions in brackets."""
    text = ""
    for k in where + (() if key is None else (key,)):
        text += f"[{k}]" if isinstance(k, int) else (f".{k}" if text else k)
    return text


def schema_cases():
    """(failures, count) for site-src/content.json's schema check (CONTENT_SCHEMA): the
    repository's file with 1 key the pages read removed, for every key CONTENT_SCHEMA requires,
    and with each such key's value replaced by one of another JSON type, must each raise
    SourceError naming the key, from the Builder, before any page is built. A sweep then removes
    every key the file holds, the ones the pages do not read included, and each removal must
    either raise SourceError or build every page and the plain-text copy, so a key the pages
    read that CONTENT_SCHEMA leaves out ends in a KeyError here. A few more cases hold an
    evidence pair of 3 items, a boolean rule number, an optional key of the wrong type and a
    null optional list to the check, one holds a null guides.next.line to a build equal to
    one with that key removed, and one runs the script on a tree whose file has no "home",
    for exit 2 and 1 FAIL line naming it, with no traceback."""
    failures, count = [], 0
    original = json.loads((ROOT / build_site.CONTENT).read_text(encoding="utf-8"))
    root = Path(tempfile.mkdtemp())
    try:
        for rel in (build_site.VERSIONED, build_site.README, build_site.QUALITY_TSV):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, root / rel)
        (root / build_site.CONTENT).parent.mkdir(parents=True)

        def attempt(content, pages=False):
            """None when the build reads content (and, with pages, builds every page and the
            plain-text copy), the SourceError's text, or the name of any other exception."""
            (root / build_site.CONTENT).write_text(json.dumps(content), encoding="utf-8")
            try:
                b = build_site.Builder("/", root=root)
                if pages:
                    b.build()
                    b.texts()
                return None
            except build_site.SourceError as exc:
                return f"SourceError: {exc}"
            except Exception as exc:  # noqa: BLE001  an escaping exception is the failure
                return f"{type(exc).__name__} escaped: {exc}"

        def edited(where, change):
            content = json.loads(json.dumps(original))
            parent = content
            for k in where:
                parent = parent[k]
            change(parent)
            return content

        for where, key, inner in schema_keys(original, build_site.CONTENT_SCHEMA):
            path = dotted(where, key)
            wrong, kind = (("x", "a string") if build_site.shape_name(inner) == "an integer"
                           else (0, "an integer"))
            for desc, change, expected in (
                    ("removed", lambda p: p.pop(key), f"{build_site.CONTENT}: {path} is missing; "
                                                      f"the build reads it as "
                                                      f"{build_site.shape_name(inner)}"),
                    (f"made {kind}", lambda p: p.__setitem__(key, wrong),
                     f"{build_site.CONTENT}: {path} is {kind}, where the build reads "
                     f"{build_site.shape_name(inner)}")):
                count += 1
                why = attempt(edited(where, change))
                if why != f"SourceError: {expected}":
                    failures.append(f"site-src/content.json with {path} {desc}: expected the "
                                    f"read error {expected!r}, got {why!r}")
        for where, key in every_key(original):
            count += 1
            why = attempt(edited(where, lambda p: p.pop(key)), pages=True)
            if why is not None and not why.startswith("SourceError: "):
                failures.append(f"site-src/content.json with {dotted(where, key)} removed: "
                                f"{why}")
        for desc, where, change, expected in (
                ("an evidence pair of 3 items", ("disclosure", "entries", 0, "evidence"),
                 lambda p: p[0].append("x"),
                 "disclosure.entries[0].evidence[0] is a list of 3 items, where the build reads "
                 "a list of 2 items"),
                ("a boolean rule number", ("for_ai", "rule_edits", 0),
                 lambda p: p.__setitem__("rule", True),
                 "for_ai.rule_edits[0].rule is a boolean, where the build reads an integer"),
                ("a next line that is a number", ("guides", "next"),
                 lambda p: p.__setitem__("line", 1),
                 "guides.next.line is an integer, where the build reads a string or null"),
                ("a checklist recording paragraph that is a number", ("checklist",),
                 lambda p: p.__setitem__("record", 1),
                 "checklist.record is an integer, where the build reads an object"),
                ("a null rule edits list", ("for_ai",),
                 lambda p: p.__setitem__("rule_edits", None),
                 "for_ai.rule_edits is null, where the build reads a list"),
                ("1 rule name too few", ("for_ai", "rule_names"), lambda p: p.pop(),
                 f"for_ai.rule_names must name each {build_site.README} rule"),
                ("a repeated rule_points rule", ("for_ai", "rule_points"),
                 lambda p: p.append({"rule": 1, "starts": ["Bind services"]}),
                 "invalid or repeated for_ai.rule_points rule 1"),
                ("a rule_points rule past the last rule", ("for_ai", "rule_points"),
                 lambda p: p.append({"rule": 11, "starts": []}),
                 "invalid or repeated for_ai.rule_points rule 11"),
                ("an empty paragraph start", ("for_ai", "rule_points", 0),
                 lambda p: p.__setitem__("starts", [""]),
                 "invalid or out-of-order paragraph start '' in rule 1"),
                ("a paragraph start not in its rule", ("for_ai", "rule_points", 0),
                 lambda p: p.__setitem__("starts", ["No such sentence"]),
                 "invalid or out-of-order paragraph start 'No such sentence' in rule 1"),
                ("paragraph starts out of order", ("for_ai", "rule_points", 1),
                 lambda p: p.__setitem__("starts", ["A tailnet", "A public DNS name"]),
                 "invalid or out-of-order paragraph start 'A public DNS name' in rule 2"),
                # The Install page's primary download takes only the skill zip's name and a
                # 64-character lowercase hex digest (SKILL_ZIP, SHA256_HEX).
                *((f"a download file name {bad!r}", ("install", "download"),
                   lambda p, bad=bad: p.__setitem__("file", bad),
                   f"install.download.file {bad!r} is not a skill zip name, "
                   f"secureconfig-<X.Y.Z>.zip")
                  for bad in ("secureconfig-flat-1.1.2.zip", "secureconfig-plugin-1.1.2.zip",
                              "secureconfig-1.1.2.tar.gz", "secureconfig-1.1.zip",
                              "../secureconfig-1.1.2.zip", "Secureconfig-1.1.2.zip", "")),
                *((f"a download digest {desc}", ("install", "download"),
                   lambda p, bad=bad: p.__setitem__("sha256", bad),
                   "install.download.sha256 is not 64 lowercase hexadecimal characters")
                  for desc, bad in (("in uppercase", "D1C5" + "0" * 60),
                                    ("of 63 characters", "0" * 63),
                                    ("of 65 characters", "0" * 65),
                                    ("with a non-hex character", "g" + "0" * 63),
                                    ("with a trailing newline", "0" * 64 + "\n"),
                                    ("that is empty", "")))):
            count += 1
            why = attempt(edited(where, change))
            if why != f"SourceError: {build_site.CONTENT}: {expected}":
                failures.append(f"site-src/content.json with {desc}: expected the read error "
                                f"{expected!r}, got {why!r}")
        # next_block() renders no line for a null next line, as for a missing one, so the schema
        # admits null there, and every page and the plain-text copy are built as with it removed.
        count += 1
        built = []
        for change in (lambda p: p.__setitem__("line", None), lambda p: p.pop("line")):
            (root / build_site.CONTENT).write_text(
                json.dumps(edited(("guides", "next"), change)), encoding="utf-8")
            try:
                b = build_site.Builder("/", root=root)
                built.append((b.build(), b.texts()))
            except Exception as exc:  # noqa: BLE001  any exception is the failure
                built.append(f"{type(exc).__name__}: {exc}")
        if isinstance(built[0], str) or built[0] != built[1]:
            failures.append(f"site-src/content.json with a null guides.next.line: expected every "
                            f"page built as with the key removed, got "
                            f"{built[0] if isinstance(built[0], str) else 'other pages'!r}")
        # The whole script on a tree whose content.json has no "home": exit 2 and 1 FAIL line.
        count += 1
        for rel in ("scripts/build-site.py", "tools/check_csp_hashes.py", "tools/gen_hosted.py",
                    "tools/_archives.py", "tools/_reason.py"):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, root / rel)
        content = json.loads(json.dumps(original))
        del content["home"]
        (root / build_site.CONTENT).write_text(json.dumps(content), encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(root / "scripts" / "build-site.py"),
                            "--check"], capture_output=True, text=True, timeout=120)
        out = (r.stdout + r.stderr).strip()
        want = f"FAIL  {build_site.CONTENT}: home is missing; the build reads it as an object"
        if r.returncode != 2 or out != want:
            failures.append(f"build-site.py --check on a content.json with no home: expected "
                            f"exit 2 and {want!r} alone, got {r.returncode}: {out!r}")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return failures, count


def sized(path, size):
    """Write a file of size bytes at path, sparse where the file system allows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)


def download_cases():
    """(failures, count) for the release archive rule: download_problems() on fixture downloads/
    folders, and the exact cap values. Each case maps a name under downloads/ to a size, or to None
    for a symbolic link to a valid archive outside it, "folder" for an empty folder, "folder link"
    for a symbolic link to a folder outside it, or "fifo" for a FIFO, and expects the problems,
    each read as its path with ascii() and then its text, to start with each given prefix, in
    order."""
    failures, count = [], 0

    def case(label, files, want, link_folder=False, **caps):
        nonlocal count
        count += 1
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "site"
            out.mkdir()
            if link_folder:
                sized(Path(d) / "elsewhere" / "secureconfig-1.0.1234.zip", 100)
                (out / "downloads").symlink_to(Path(d) / "elsewhere", target_is_directory=True)
            for name, size in files.items():
                entry = out / "downloads" / name
                entry.parent.mkdir(parents=True, exist_ok=True)
                if size is None:
                    sized(Path(d) / "target.zip", 100)
                    entry.symlink_to(Path(d) / "target.zip")
                elif size == "folder":
                    entry.mkdir()
                elif size == "folder link":
                    sized(Path(d) / "target" / "secureconfig-1.0.1234.zip", 100)
                    entry.symlink_to(Path(d) / "target", target_is_directory=True)
                elif size == "fifo":
                    os.mkfifo(entry)
                else:
                    sized(entry, size)
            got = [ascii(rel) + text for rel, text in build_site.download_problems(out, **caps)]
        if len(got) != len(want) or not all(g.startswith(w) for w, g in zip(want, got)):
            failures.append(f"downloads/, {label}: expected problems starting {want!r}, got {got!r}")

    big = build_site.DOWNLOAD_MAX
    case("a valid skill zip name", {"secureconfig-1.0.1234.zip": 100}, [])
    case("a valid plugin zip name", {"secureconfig-plugin-1.0.1234.zip": 100}, [])
    case("both valid names together", {"secureconfig-1.0.1.zip": 100,
                                       "secureconfig-plugin-1.0.1.zip": 100}, [])
    case("the skill latest name", {"secureconfig-latest.zip": 100},
         ["'downloads/secureconfig-latest.zip' is a latest name"])
    case("the plugin latest name, empty", {"secureconfig-plugin-latest.zip": 0},
         ["'downloads/secureconfig-plugin-latest.zip' is a latest name"])
    case("a valid flat skill zip name", {"secureconfig-flat-1.1.0.zip": 100}, [])
    case("all 3 valid names together", {"secureconfig-1.1.0.zip": 100,
                                        "secureconfig-flat-1.1.0.zip": 100,
                                        "secureconfig-plugin-1.1.0.zip": 100}, [])
    case("the flat latest name", {"secureconfig-flat-latest.zip": 100},
         ["'downloads/secureconfig-flat-latest.zip' is a latest name"])
    for name in ("secureconfig-flat-1.01.0.zip", "secureconfig-flat-v1.1.0.zip",
                 "secureconfig-flat-plugin-1.1.0.zip", "secureconfig-plugin-flat-1.1.0.zip"):
        case(f"the wrong flat name or version form {name!r}", {name: 100},
             [f"'downloads/{name}' is not a release archive name"])
    # DOWNLOAD_NAME takes its version from tools/_archives.py VERSION_SHAPE: the first X.Y.Z
    # release, a legacy 1.0.<N> and any other X.Y.Z of either kind pass; a malformed one fails.
    for name in ("secureconfig-1.1.0.zip", "secureconfig-plugin-1.1.0.zip",
                 "secureconfig-1.0.1604.zip", "secureconfig-plugin-1.0.1604.zip",
                 "secureconfig-1.1.1234.zip", "secureconfig-2.0.0.zip", "secureconfig-1.0.0.zip"):
        case(f"the version form of {name!r}", {name: 100}, [])
    for name in ("secureconfig-v1.0.1234.zip", "secureconfig-1.0.01234.zip", "secureconfig-01.1.0.zip",
                 "secureconfig-1.01.0.zip", "secureconfig-1.1.zip", "secureconfig-plugin-1.1.0.0.zip",
                 "secureconfig-v1.1.0.zip", "secureconfig-1.0.zip", "secureconfig-1.0.1234.0.zip",
                 "secureconfig-plugin-1.0.12a.zip", "secureconfig-1.0.１２.zip",
                 "secureconfig-1.0.١٢.zip", "secureconfig-1.0.1١٢.zip",
                 "secureconfig-plugin-1.0.1２.zip", "SECURECONFIG-1.0.1234.zip",
                 "secureconfig-1.0.1234.ZIP", "secureconfig-1.0.1234.zip.gz",
                 "secureconfig-skill-1.0.1234.zip", "other-1.0.1234.zip", "notes.txt"):
        case(f"the wrong name or version form {name!r}", {name: 100},
             [f"{'downloads/' + name!a} is not a release archive name"])
    # Only the top level is read: any folder is refused as a folder, and nothing in it is read.
    case("an empty folder", {"old": "folder"}, ["'downloads/old' is a folder"])
    case("a folder holding a valid archive name", {"old/secureconfig-1.0.1234.zip": 100},
         ["'downloads/old' is a folder"])
    case("a folder under a valid name", {"secureconfig-1.0.1234.zip": "folder"},
         ["'downloads/secureconfig-1.0.1234.zip' is a folder"])
    case("a symbolic link to a folder under a valid name",
         {"secureconfig-1.0.1234.zip": "folder link"},
         ["'downloads/secureconfig-1.0.1234.zip' is not a regular file"])
    if hasattr(os, "mkfifo"):
        case("a FIFO under a valid name", {"secureconfig-plugin-1.0.1234.zip": "fifo"},
             ["'downloads/secureconfig-plugin-1.0.1234.zip' is not a regular file"])
    case("a file of exactly the per-file cap", {"secureconfig-1.0.1234.zip": big}, [])
    case("an oversized file", {"secureconfig-plugin-1.0.1234.zip": big + 1},
         [f"'downloads/secureconfig-plugin-1.0.1234.zip' is {big + 1} bytes, over the {big}-byte "
          f"cap"])
    case("an oversized file, which counts towards the total",
         {"secureconfig-1.0.1.zip": 11, "secureconfig-plugin-1.0.1.zip": 10},
         ["'downloads/secureconfig-1.0.1.zip' is 11 bytes, over the 10-byte cap",
          "'downloads/' holds 21 bytes of release archives, over the 20-byte cap"],
         max_file=10, max_total=20)
    case("files totalling exactly the total cap",
         {"secureconfig-1.0.1.zip": 10, "secureconfig-plugin-1.0.1.zip": 10,
          "secureconfig-1.0.2.zip": 5}, [], max_file=10, max_total=25)
    case("files over the total cap",
         {"secureconfig-1.0.1.zip": 10, "secureconfig-plugin-1.0.1.zip": 10,
          "secureconfig-1.0.2.zip": 6},
         ["'downloads/' holds 26 bytes of release archives, over the 25-byte cap"],
         max_file=10, max_total=25)
    case("a refused name, which does not count towards the total",
         {"secureconfig-1.0.1.zip": 10, "secureconfig-latest.zip": 20},
         ["'downloads/secureconfig-latest.zip' is a latest name"], max_file=10, max_total=25)
    case("a symbolic link under a valid name", {"secureconfig-1.0.1234.zip": None},
         ["'downloads/secureconfig-1.0.1234.zip' is not a regular file"])
    case("downloads/ as a symbolic link", {}, ["'downloads/' is a symbolic link"], link_folder=True)
    count += 1
    with tempfile.TemporaryDirectory() as d:
        if build_site.download_problems(Path(d)) != []:
            failures.append("downloads/: a root with no downloads/ folder has problems")
    if os.geteuid() != 0:  # root lists a folder whatever its mode, so this needs a non-root user
        count += 1
        with tempfile.TemporaryDirectory() as d:
            sized(Path(d) / "downloads" / "secureconfig-1.0.1234.zip", 100)
            (Path(d) / "downloads").chmod(0o300)
            try:
                got = build_site.download_problems(Path(d))
                failures.append(f"downloads/: a folder that cannot be listed gave {got!r}, "
                                f"not OSError")
            except OSError:
                pass
            finally:
                (Path(d) / "downloads").chmod(0o700)
    count += 1
    # Cloudflare Pages' limit on 1 file is 25 MiB (to verify online); the total holds several files.
    if not 0 < big < 25 * 1024 * 1024 or not big < build_site.DOWNLOADS_TOTAL_MAX:
        failures.append(f"downloads/: the caps {big} and {build_site.DOWNLOADS_TOTAL_MAX} are not "
                        f"a per-file cap below 25 MiB and a larger total cap")
    count += 1
    # The CHANGELOG and the pull request state these exact values, so a change to either fails here.
    if (big, build_site.DOWNLOADS_TOTAL_MAX) != (20 * 1024 * 1024, 200 * 1024 * 1024):
        failures.append(f"downloads/: the caps {big} and {build_site.DOWNLOADS_TOTAL_MAX} are not "
                        f"20 MiB and 200 MiB")
    return failures, count


# File names --check prints, each planted in a fresh build: (label, base, path under the output
# folder as bytes, "file" or "folder", the finding's text after the name). A newline followed by an
# ok line would forge that line, and an ESC or a byte that is not UTF-8 would reach the terminal
# raw, so each name must be printed with ascii().
NAME_CASES = (
    ("a stray file at the root whose name forges an ok line", "/", b"x\n  ok    forged", "file",
     "is neither a page this build writes, a copied template file"),
    ("a stray file at the root whose name is not UTF-8", "/", b"x\xff", "file",
     "is neither a page this build writes, a copied template file"),
    ("an extra page whose name carries an ESC", "/", b"x\x1b[31m.html", "file",
     "is not a page this build writes"),
    ("a staged stray file whose name forges an ok line", "/draft/", b"y\n  ok    forged", "file",
     "is neither a page this build writes nor a copied template file"),
    ("a folder in downloads/ whose name forges an ok line", "/",
     b"downloads/dir\n  ok    forged-dir", "folder", "is a folder"),
    ("a file in downloads/ whose latest name forges an ok line", "/",
     b"downloads/z\n  ok    forged-x-latest.zip", "file", "is a latest name"),
    ("a file in downloads/ whose name carries an ESC", "/", b"downloads/x\x1b[2Jy.zip", "file",
     "is not a release archive name"),
    ("a file in downloads/ whose name is not UTF-8", "/", b"downloads/x\xff.zip", "file",
     "is not a release archive name"),
)


def name_cases():
    """The failures for --check printing a planted file name (NAME_CASES): each run must exit 1
    with the ascii() form of the whole path, the output folder included, before its finding,
    print no line starting `  ok    forged`, no ESC, no byte that is not UTF-8 and no traceback.
    The output is read as bytes, so a raw byte is seen as it was written."""
    failures = []
    d = Path(tempfile.mkdtemp())
    try:
        outs = {"/": d / "root", "/draft/": d / "staged"}
        for base, out in outs.items():
            rc, text = run("--base", base, "--out", str(out))
            if rc != 0:
                return [f"a build at {base} for the file name cases failed: {text!r}"]
        for label, base, rel, kind, finding in NAME_CASES:
            out = os.fsencode(str(outs[base]))
            path = out + b"/" + rel
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if kind == "folder":
                os.mkdir(path)
            else:
                with open(path, "wb") as handle:
                    handle.write(b"x\n")
            r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), "--check", "--base", base,
                                "--out", os.fsdecode(out)], capture_output=True, timeout=120)
            data = r.stdout + r.stderr
            want = f"{named(outs[base], os.fsdecode(rel))} {finding}".encode("ascii")
            if (r.returncode != 1 or want not in data or b"Traceback" in data or b"\x1b" in data
                    or any(line.startswith(b"  ok    forged") for line in data.split(b"\n"))):
                failures.append(f"--check on {label}: expected exit 1 with {want!r} and no forged "
                                f"line, raw ESC or traceback, got {r.returncode} {data!r}")
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                failures.append(f"--check on {label} printed a byte that is not UTF-8: {data!r}")
            if kind == "folder":
                os.rmdir(path)
            else:
                os.unlink(path)
            shutil.rmtree(out + b"/downloads", ignore_errors=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures


# This repository's own marketplace route, which neither README.md nor any page gives
# (Maintainer Prime's direction and ruling of 2026-12-12; .claude-plugin/marketplace.json stays as
# an unpublished backup): the summary line README.md used to put before it, and the text that
# marks it.
SECOND_SUMMARY = "If the shared catalogue does not work for you"
# Each form of that route's commands: the two-step add line, the one-line form and the install
# argument. Every published file is checked for them, README.md whole and its generated copy
# site/llms-full.txt included.
OWN_ROUTE_TEXTS = ("marketplace add jposluns/secureconfig", "--marketplace jposluns/secureconfig",
                   "secureconfig@secureconfig")
# The GitHub URL prefix a source may carry instead of the plain owner/repo (as install_marketplace()
# in scripts/build-site.py reads it): https or http, with or without `www.`.
GITHUB_PREFIX = re.compile(r"(?:https?://)?(?:www\.)?github\.com/")
# Each GitHub URL form GITHUB_PREFIX reads, planted before owner/repo so the checks must flag it.
GITHUB_URL_FORMS = ("https://github.com/", "http://github.com/", "https://www.github.com/",
                    "http://www.github.com/")
# The run of mixed whitespace the README self-test plants in place of each space of a form. It
# holds no CR: readme_second_route_failures() reads README.md with universal newlines, which turn
# each CR into LF before the check sees the text, so a planted CR would test only that read mode.
README_PLANT_RUN = "\n \t"
# Each result readme_second_route_failures() has returned (ReadmeFailures), in call order. main()
# fails when no result for README.md itself is among them, or when such a result was never read
# or holds a failure main() did not add, so deleting the main call on ROOT / "README.md", or
# discarding its result, fails this self-test even though the plants, which read scratch copies
# only, still pass.
README_CHECKED = []


class ReadmeFailures:
    """The failures readme_second_route_failures() found in the README file at path, resolved.
    Iterating over it, as `failures += ...` does, sets read, so main() can tell a result added to
    its failures from one thrown away even when it holds no failure."""

    def __init__(self, path, failures):
        self.path = Path(path).resolve()
        self.failures = tuple(failures)
        self.read = False

    def __iter__(self):
        self.read = True
        return iter(self.failures)


def readme_result_failures(checked, readme, failures):
    """The failures for the README_CHECKED-style list checked: none unless it holds a result for
    the README file readme that was read and whose every failure is in failures."""
    mine = [r for r in checked if r.path == Path(readme).resolve()]
    if not mine:
        return ["readme_second_route_failures() was not run on README.md itself, so no check read "
                "the whole README for this repository's route"]
    if not all(r.read and all(f in failures for f in r.failures) for r in mine):
        return ["readme_second_route_failures() ran on README.md itself, but its result was not "
                "added to the failures, so a README showing this repository's route would pass"]
    return []


def shows_own_route(text):
    """Whether text shows any of OWN_ROUTE_TEXTS, in any letter case, with any run of whitespace
    between words, and with the repository given as owner/repo or by its GitHub URL."""
    flat = GITHUB_PREFIX.sub("", re.sub(r"\s+", " ", text.lower()))
    return any(own in flat for own in OWN_ROUTE_TEXTS)


def readme_second_route_failures(path):
    """The failures for the README file at path, which this function reads whole itself, so no
    caller can hand it only a part: the file must have its install section heading
    (build_site.INSTALL) and a "## " section after it, and the whole text, lower-cased with each
    run of whitespace read as one space, may not hold the SECOND_SUMMARY line or any of
    OWN_ROUTE_TEXTS (shows_own_route()). The self-test proves this for the places it plants in
    only: before the first "## " heading, inside the install section, after the last "## "
    section, inside a whole HTML comment, inside a backtick-fenced code block, inside a
    tilde-fenced code block and inside an inline code span. In each place it plants each of
    OWN_ROUTE_TEXTS, each URL form and SECOND_SUMMARY, each as written, in upper case and with
    each space replaced by README_PLANT_RUN, and it reports a copy with no install section heading
    or with no "## " section after it. The failures are returned as a ReadmeFailures, which is
    also recorded in README_CHECKED."""
    readme = Path(path).read_text(encoding="utf-8")
    failures = []
    install_at = readme.find(f"\n{build_site.INSTALL}\n")
    if install_at < 0 or readme.rfind("\n## ") <= install_at:
        failures.append(f"{path} has no install section heading, or no \"## \" section after its "
                        "install section, so the whole-README check was not run outside it")
    if (SECOND_SUMMARY.lower() in re.sub(r"\s+", " ", readme.lower())
            or shows_own_route(readme)):
        failures.append(f"{path} holds the summary line SECOND_SUMMARY or this repository's "
                        "route (OWN_ROUTE_TEXTS)")
    result = ReadmeFailures(path, failures)
    README_CHECKED.append(result)
    return result


def own_route_pages(pages):
    """The names, sorted, of the files in pages (name to text) that show this repository's route
    (shows_own_route())."""
    return sorted(name for name, page in pages.items()
                  if isinstance(page, str) and shows_own_route(page))


# Each SourceError branch of older_summary(): (label, captions, substring its message must carry).
OLDER_SUMMARY_CASES = (
    ("a caption with no minimum version", [("shared_session", "In any version")],
     "does not give 1 minimum Claude Code version"),
    ("a caption with 2 minimum versions",
     [("shared_session", "v2.1.275 or later, or v2.1.292 or later")],
     "does not give 1 minimum Claude Code version"),
    ("a key in no one-line form", [("shared_session_add", "v2.1.275 or later")],
     "'shared_session_add' ends in none of"),
    ("a key in no route", [("other_session", "v2.1.275 or later")],
     "'other_session' ends in none of"),
    ("no captions", [], "older-version install blocks follow no one-line block"),
)


def older_summary_cases():
    """The failures for older_summary() on each OLDER_SUMMARY_CASES entry: each must raise
    SourceError carrying its substring, not return or raise any other exception."""
    failures = []
    for label, captions, want in OLDER_SUMMARY_CASES:
        try:
            got = build_site.older_summary(captions)
        except build_site.SourceError as exc:
            if want not in str(exc):
                failures.append(f"older_summary() on {label}: SourceError {exc} lacks {want!r}")
            continue
        except Exception as exc:  # noqa: BLE001 - any other exception is the finding
            failures.append(f"older_summary() on {label} raised {type(exc).__name__}: {exc}, "
                            f"not SourceError")
            continue
        failures.append(f"older_summary() on {label} returned {got!r}, not SourceError")
    return failures


# An output folder name carrying a newline and a forged ok line, an ESC and a byte that is not
# UTF-8: --check must print each path of its own that holds it whole with ascii(), so no quote
# opens partway through the path and nothing in the folder's name reaches the terminal raw.
OUT_NAME = b"out\n  ok    forged\x1b[31m\xff"


def out_cases():
    """(failures, count) for --check on an output folder named OUT_NAME. A fresh build must exit
    0 and name the folder in its ok line; a stray file x must exit 1 and be named by its whole
    path; a folder in place of 404.html, a page it cannot read, must exit 2 and be named by its
    whole path; and, when not run as root, so must a downloads/ it cannot list. Each path must be
    printed with ascii(), and no run may print a line starting `  ok    forged`, an ESC, a byte
    that is not UTF-8 or a traceback. The pages are built in a plain folder that is then renamed,
    so only --check prints the folder's name."""
    failures, count = [], 0
    d = Path(tempfile.mkdtemp())
    try:
        rc, text = run("--out", str(d / "plain"))
        if rc != 0:
            return [f"a build for the --out folder cases failed: {text!r}"], 1
        raw = os.fsencode(str(d)) + b"/" + OUT_NAME
        os.rename(os.fsencode(str(d / "plain")), raw)
        out = Path(os.fsdecode(raw))
        shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out

        def check(label, status, want):
            nonlocal count
            count += 1
            r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), "--check", "--out",
                                os.fsdecode(raw)], capture_output=True, timeout=120)
            data = r.stdout + r.stderr
            try:
                data.decode("utf-8")
                utf8 = True
            except UnicodeDecodeError:
                utf8 = False
            if (r.returncode != status or want.encode("ascii") not in data or not utf8
                    or b"Traceback" in data or b"\x1b" in data
                    or any(line.startswith(b"  ok    forged") for line in data.split(b"\n"))):
                failures.append(f"--check on an --out folder named {OUT_NAME!r}, {label}: "
                                f"expected exit {status} with {want!r} and no forged line, raw "
                                f"ESC, byte that is not UTF-8 or traceback, got {r.returncode} "
                                f"{data!r}")

        check("a fresh build", 0, f"under {str(shown)!a} match a fresh build")
        (out / "x").write_text("x\n", encoding="utf-8")
        check("a stray file x", 1, f"{named(out, 'x')} is neither a page this build writes")
        (out / "x").unlink()
        (out / "404.html").unlink()
        (out / "404.html").mkdir()
        check("a folder in place of 404.html", 2, f"cannot read {str(out / '404.html')!a}: ")
        (out / "404.html").rmdir()
        if os.geteuid() != 0:  # root lists a folder whatever its mode
            (out / "downloads").mkdir()
            (out / "downloads").chmod(0o300)
            try:
                check("a downloads/ it cannot list", 2,
                      f"cannot read {str(out / 'downloads')!a}: ")
            finally:
                (out / "downloads").chmod(0o700)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures, count


def download_page_cases(builder, pages):
    """The Install page's primary download and hash check (maintainer ruling of 2026-12-13,
    17:20 EST; baseline 1.18.0 SPECIFICATION sections 7.11 and 7.41): 1 `div.download.primary`
    linking the skill zip at /downloads/, then directly the closed `details.hashcheck` with the
    zip's digest, both before the Claude Code plugin route, which stays; and the digest equals the
    line for that zip in releases/SHA256SUMS, the release record."""
    failures = []
    page = pages["install/index.html"]
    download = builder.c["install"]["download"]
    name, digest = download["file"], download["sha256"]
    record = build_site.ROOT / "releases" / "SHA256SUMS"
    try:
        lines = record.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return [f"cannot read {record}: {exc}"]
    listed = [line.split("  ", 1)[0] for line in lines if line.split("  ", 1)[-1] == name]
    if listed != [digest]:
        failures.append(f"install/index.html gives {digest} as the SHA-256 of {name}, but "
                        f"releases/SHA256SUMS lists {listed or 'no line'} for it")
    # The block's file line, its size line naming the zip's version and the fixed zip line of
    # steps 2.0.0 common.zip_line, in that order and nothing else, then the hash check.
    version = build_site.SKILL_ZIP.fullmatch(name)[1]
    block = (f'<div class="download primary">\n<p class="file"><a href="/downloads/{name}">'
             f'{build_site.esc(download["text"])}</a></p>\n'
             f'<p class="lbl size">zip, version {version}</p>\n'
             f'<p>Upload the zip file as you downloaded it. Do not unzip it.</p>\n')
    check = (f'</div>\n<details class="hashcheck"><summary>Optional: check the SHA-256 hash.'
             f'</summary>\n<p class="lbl">SHA-256 of {name}</p>\n<code class="sum">{digest}</code>\n')
    # Where the zip is uploaded, in Claude only, follows the hash check (install.claude).
    claude = ('</details>\n<p class="lbl sec">In Claude</p>\n'
              '<h2 id="claude">Upload the zip in Claude</h2>\n'
              f'<p>{builder.inline(builder.c["install"]["claude"]["text"])}</p>\n')
    route = '<p class="lbl sec">In a session</p>'
    if (page.count(block) != 1 or page.count(check) != 1 or page.count(claude) != 1
            or page.count(route) != 1):
        failures.append("install/index.html does not carry the primary download of the skill zip "
                        "with its size and zip lines, its hash check and its upload in Claude "
                        "exactly once")
    elif not page.index(block) < page.index(check) < page.index(claude) < page.index(route):
        failures.append("install/index.html does not put the hash check directly under the "
                        "primary download and the upload in Claude after it, before the Claude "
                        "Code plugin route")
    for phrase in ("Plugins", "Upload plugin", "upload the zip file as you downloaded it"):
        if phrase not in page.partition(claude[:40])[2].partition(route)[0]:
            failures.append(f"install/index.html's upload in Claude lacks {phrase!r}")
    if page.count('<details class="hashcheck"') != 1 or "<details open" in page:
        failures.append("install/index.html does not carry 1 hash check, closed by default")
    if page.count(digest) != 1 or "code class=\"sum\"" in page.partition("<details")[0]:
        failures.append("install/index.html shows the digest other than once, inside the hash check")
    for command in (f"shasum -a 256 {name}", f"sha256sum {name}",
                    f"Get-FileHash {name} -Algorithm SHA256"):
        if page.count(f"<code>{command}</code>") != 1:
            failures.append(f"install/index.html lacks the hash check command {command!r}")
    if 'class="navmenu"' in page:
        failures.append("install/index.html carries an Install menu on this one-path site")
    # The name and the digest are held once, in content.json, not repeated in the builder.
    source = (build_site.ROOT / "scripts" / "build-site.py").read_text(encoding="utf-8")
    if name in source or digest in source:
        failures.append("scripts/build-site.py repeats the zip name or digest held in "
                        "site-src/content.json")
    return failures


def main():
    failures = []
    try:
        builder = build_site.Builder("/")
    except build_site.SourceError as exc:
        print(f"  FAIL  the site cannot be built from this checkout's sources: {exc}")
        return 1
    pages = builder.build()
    home = pages["index.html"]
    rail_page = pages["disclosure/index.html"]
    plants = [
        ("a static aria-current on a rail link",
         rail_page.replace('<li><a href="#d-1">', '<li><a href="#d-1" aria-current="true">', 1),
         "static aria-current"),
        ("a section rail without rail.js",
         rail_page.replace('<script src="/assets/baseline/rail.js" defer></script>\n', "", 1),
         "without rail.js"),
        ("an en dash", home.replace("Start here", "Start–here", 1), "dash character"),
        ("an em dash", home.replace("Start here", "Start—here", 1), "dash character"),
        ("a hyphen character U+2010", home.replace("Start here", "Start‐here", 1), "dash character"),
        ("a figure dash", home.replace("Start here", "Start‒here", 1), "dash character"),
        ("a horizontal bar", home.replace("Start here", "Start―here", 1), "dash character"),
        ("a minus sign", home.replace("Start here", "Start−here", 1), "dash character"),
        ("a style block", home.replace("</head>", "<style>p{}</style></head>", 1), "inline style"),
        ("a style= attribute", home.replace('<p class="intro">', '<p class="intro" style="x">', 1),
         "inline style"),
        ("an inline script", home.replace("</head>", "<script>x()</script></head>", 1), "inline script"),
        ("a script with a src and a body",
         home.replace("</head>", '<script src="/x.js">x()</script></head>', 1), "inline script"),
        ("an onclick attribute", home.replace('<p class="intro">', '<p class="intro" onclick="x()">', 1),
         "on* attribute"),
        ("a valueless onload attribute", home.replace("<body>", "<body onload>", 1), "on* attribute"),
        # The on* check reads attribute names, so a ">" inside a quoted value does not end the tag,
        # and a word in a closed quoted value hides no name after it.
        ('an onload after a quoted value holding ">"',
         home.replace('<p class="intro">', '<p class="intro" title="a>b" onload>', 1), "on* attribute"),
        ('an onload after a quoted value reading "read on"',
         home.replace('<p class="intro">', '<p class="intro" title="read on" onload>', 1),
         "on* attribute"),
        ("an on after a quote that never closes", home + '<p title="read on>', "on* attribute"),
        ('"what this is" framing', home.replace("Start here", "What this is", 1), "what this is"),
    ]
    for desc, text, expected in plants:
        if text == home:
            failures.append(f"{desc}: the plant did not change the page")
            continue
        why = refused(text)
        if why is None or expected not in why:
            failures.append(f"{desc}: expected a refusal naming {expected!r}, got {why!r}")
    for name, text in pages.items():
        if refused(text) is not None:
            failures.append(f"{name} as generated is refused: {refused(text)}")
    # The unlisted advisory (Maintainer Prime's instruction of 2026-11-07): written at its dated
    # name only, with the one-line summary as the first paragraph under the Title heading, before
    # the detailed title, and the reporter details Maintainer Prime gave.
    a = builder.c["advisory_n8n"]
    if ADVISORY not in pages or "advisories/n8n.html" in pages:
        failures.append(f"the build does not write the advisory at {ADVISORY} only: {sorted(pages)}")
    else:
        adv = pages[ADVISORY]
        title_block = ('<h2 id="title">Title</h2>\n<p><strong>Summary:</strong> '
                       f'{builder.inline(a["report_summary"]["text"])}</p>\n'
                       f'<p>{builder.inline(a["report_title"]["text"])}</p>')
        if adv.count(title_block) != 1:
            failures.append(f"{ADVISORY} does not carry the Summary paragraph first under the "
                            f"Title heading, before the detailed title, exactly once")
        for item in ("Name: Jeff Posluns", "Email: jeff@posluns.ca", "GitHub handle: jposluns"):
            if adv.count(f"<li>{item}</li>") != 1:
                failures.append(f"{ADVISORY} does not carry the reporter item {item!r} once")
        if "left blank" in adv:
            failures.append(f"{ADVISORY} still carries a blank reporter field")
    # Its plain-text copy: the only text the build writes, refused by nothing, with no HTML and no
    # Markdown, the same labels in the page's order, and every content.json entry of the advisory.
    texts = builder.texts()
    if sorted(texts) != [ADVISORY_TEXT]:
        failures.append(f"the build's plain-text copies are {sorted(texts)}, not [{ADVISORY_TEXT!r}]")
    txt = texts.get(ADVISORY_TEXT, "")
    for bad in ("`", "<p>", "<li>", "<strong>", "<code>", "&lt;", "&gt;", "&amp;", "](", "**"):
        if bad in txt:
            failures.append(f"{ADVISORY_TEXT} carries {bad!r}, which a plain-text copy does not")
    labels = ("SUMMARY\n", "TITLE\n", "AFFECTED VERSIONS\n", "DESCRIPTION\n",
              "Vulnerable code locations, observed in source:\n", "Read path, observed in source:\n",
              "Read path, inference:\n", "Steps a reviewer would take:\n", "Proof of concept:\n",
              "Impact:\n", "REPORTER\n", "CVSS 4.0, PROVISIONAL\n", "MITIGATIONS\n")
    at = [txt.find("\n\n" + label) for label in labels]
    if -1 in at or at != sorted(at):
        failures.append(f"{ADVISORY_TEXT} lacks its section labels in the page's order "
                        f"(missing {[lb for lb, i in zip(labels, at) if i == -1]!r})")
    entries = [v for v in a.values() if isinstance(v, dict)] + [
        x for v in a.values() if isinstance(v, list) for x in v]
    for entry in entries:
        if builder.plain(entry["text"]) not in txt:
            failures.append(f"{ADVISORY_TEXT} lacks the advisory entry {entry['text'][:60]!r}")
    for desc, plant, expected in (
            ("a backtick", txt + "`x`\n", "a backtick"),
            ("an en dash", txt + "a–b\n", "dash character"),
            ("a paragraph tag", txt + "<p>x</p>\n", "an HTML tag"),
            ("a character reference", txt + "a &lt; b\n", "a character reference"),
            ("a Markdown link", txt + "[x](https://example.com/)\n", "a Markdown link"),
            ('"what this is" framing', txt + "What this is\n", "what this is")):
        try:
            build_site.refuse_text(ADVISORY_TEXT, plant)
            failures.append(f"{ADVISORY_TEXT} with {desc} was not refused")
        except build_site.Refused as exc:
            if expected not in str(exc):
                failures.append(f"{ADVISORY_TEXT} with {desc} was refused for another reason: {exc}")
    # #1189 drafting: a description may use the word "on" inside its quoted value.
    worded = home.replace('<meta name="description" content="',
                          '<meta name="description" content="Read on GitHub. ', 1)
    if worded == home or refused(worded) is not None:
        failures.append(f'a description reading "Read on GitHub" was refused: {refused(worded)!r}')
    # Baseline 1.7.0 (SPECIFICATION 7.24): the landing page's About line exactly as the
    # specification writes it, with 1 ordinary space after each dot span and none before it.
    if home.count(ABOUT_LINE) != 1:
        failures.append("base /: index.html does not carry the About line of SPECIFICATION 7.24 "
                        "(1 space after each dot span, none before it) exactly once")

    # The Claude Code install commands have 1 source, the README's install section: the For AI
    # assistants page carries each of its 4 fenced blocks once, each in its own copy block and each
    # 1 route, content.json carries no commands, an edited README block is what the page shows, and
    # a section that is not exactly the 4 blocks, 1 route each, is refused.
    for_ai = pages["for-ai/index.html"]
    install = builder.c["for_ai"]["install"]
    keys = [key for key, _, _ in build_site.INSTALL_FENCES]
    pids = {key: build_site.install_id(key) for key in keys}
    copy_names = build_site.INSTALL_LABELS

    def install_block(built, key, text):
        # The route's caption, whose id the Copy button's aria-labelledby names, then its block.
        return (f'<p class="lbl blk" id="{pids[key]}-label">{build_site.esc(copy_names[key])}:'
                f'</p>\n' + built.copyblock(pids[key], text, copy_names[key]))
    order = tuple(f"{r}{s}" for r in ("shared",)
                  for s in ("_session", "_shell", "_session_add", "_session_get", "_shell_steps"))
    if tuple(builder.install) != order:
        failures.append(f"the build reads the install blocks in this order: {list(builder.install)!r}")
    # Fleet decision Q-INSTALL1: each route in each form is 1 route, the one-line form names the
    # bare plugin with --marketplace, only the two-step form names <plugin>@<marketplace>, and no
    # in-session block holds 2 slash commands.
    forms = {"one": " --marketplace ", "add": "marketplace add ", "get": "secureconfig@",
             "steps": "marketplace add "}
    for key in builder.install:
        form = build_site.INSTALL_FORMS.get(key)
        body = builder.install[key]
        if (form not in forms or body.count(forms[form]) != 1
                or ("@" in body) != (form in ("get", "steps"))
                or (key.endswith(("_session", "_add", "_get")) and body.count("/plugin ") != 1)):
            failures.append(f"for-ai/index.html: the copy block {build_site.install_id(key)} is "
                            f"not 1 route in its {form!r} form")
    # Maintainer Prime's direction and ruling of 2026-12-12: README.md and the pages give the
    # shared catalogue only (PUBLISHED_ROUTE, its 5 blocks), and the build reads only those, on 1
    # route that must add jposluns/plugins (INSTALL_ROUTES).
    published = tuple(getattr(build_site, "PUBLISHED_ROUTE", ()))
    if published != order:
        failures.append(f"PUBLISHED_ROUTE is {published!r}, not the shared catalogue's 5 blocks")
    routes_wanted = (((0, 1, 2, 3, 4), "jposluns/plugins"),)
    if tuple(getattr(build_site, "INSTALL_ROUTES", ())) != routes_wanted:
        failures.append(f"INSTALL_ROUTES is {getattr(build_site, 'INSTALL_ROUTES', None)!r}, not "
                        f"{routes_wanted!r}")
    for key, pid in pids.items():
        if "commands" in install[key]:
            failures.append(f"site-src/content.json for_ai.install.{key} carries commands; they "
                            f"come from README.md only")
        if for_ai.count(install_block(builder, key, builder.install[key])) != 1:
            failures.append(f"for-ai/index.html does not carry the {key} install commands once "
                            f"in the copy block {pid}")
    # Each Copy button's accessible name comes from aria-labelledby, so every id it names exists
    # exactly once on its page; the name then follows the Copied text copy.js shows.
    for name in ("for-ai/index.html", "install/index.html", "checklist/index.html"):
        refs = re.findall(r'aria-labelledby="([^"]*)"', pages[name])
        if not refs:
            failures.append(f"{name} carries no aria-labelledby")
        for ref in refs:
            for ident in ref.split():
                found = len(re.findall(rf'\sid="{re.escape(ident)}"', pages[name]))
                if found != 1:
                    failures.append(f"{name}: aria-labelledby names the id {ident!r}, which the "
                                    f"page carries {found} times, not once")
    # The page shows only the 5 published blocks (Maintainer Prime's direction of 2026-12-12).
    copies = for_ai.count('<pre id="install-')
    if copies != 5:
        failures.append(f"for-ai/index.html carries {copies} install copy blocks, not 5")
    if re.findall(r'<pre id="install-([^"]+)"', for_ai) != [k.replace("_", "-") for k in order[:5]]:
        failures.append("for-ai/index.html does not show the 5 published install blocks in order")
    if for_ai.count('<h2 id="install">Install in Claude Code</h2>') != 1:
        failures.append("for-ai/index.html does not carry the install heading once")
    for fragment in ('href="#fetch"', 'href="/install/">Install page</a>',
                     '<strong>Full coverage.</strong>',
                     '<p>For that service, verify its native controls'):
        if fragment not in for_ai:
            failures.append(f"for-ai/index.html lacks {fragment!r}")
    checklist = pages["checklist/index.html"]
    # Each command row's Copy button names its own 2 ids, written out here rather than built
    # with copyblock(), so a builder change that drops a name cannot change the expectation too.
    for i, row in enumerate(builder.c["checklist"]["rows"], 1):
        if "code" in row:
            caption = f'<td id="check-{i}-label">{builder.inline(row["check"])}</td>'
            payload = build_site.esc(row["code"])
            block = (f'<pre id="check-{i}" class="hascopy"><button class="copy" type="button" '
                     f'data-copy="check-{i}" id="check-{i}-button" '
                     f'aria-labelledby="check-{i}-button check-{i}-label" hidden>Copy</button>'
                     f'{payload}</pre>')
            if checklist.count(caption) != 1 or checklist.count(block) != 1:
                failures.append(f"checklist/index.html lacks one labelled copy block for check {i}")
        elif f'<pre id="check-{i}"' in checklist:
            failures.append(f"checklist/index.html carries a copy block for method row {i}")
    record = builder.c["checklist"].get("record")
    lead = builder.inline(builder.c["checklist"]["meta"]["text"])
    if record is None or (f'<p class="meta">{lead}</p>\n<p>{builder.inline(record["text"])}</p>'
                          not in checklist):
        failures.append("checklist/index.html does not place the recording paragraph after the lead")
    licence = pages["license/index.html"].partition('<main id="main-content">')[2]
    licence = licence.partition("</main>")[0]
    # The approved fleet callout of Maintainer Prime's ruling of 17:34 on 2026-12-09, copied here by
    # hand word for word, so a drift in content.json is caught.
    callout = (
        "Jeff Posluns and the project teams prefer to publish openly. Under their policy, a "
        "project focused on tooling, skills, plugins or capabilities licenses its own work under "
        "the Apache License 2.0 by default. A project focused on written content licenses its own "
        "written content under Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0) and its "
        "own tooling under the Apache License 2.0, again by default. For a particular project, "
        "file or release, check its licence files and notices and the project's licence page "
        "where there is one; this policy does not itself grant any permission. The exceptions are "
        "separately stated terms, public-domain dedications, and rights the licences do not "
        "grant, such as names and marks. A later licensing change does not revoke permissions "
        "already granted under the Apache License 2.0 or CC BY-SA 4.0, and those grants keep "
        "their conditions; other terms govern themselves.")
    terms = ("This project's licences and terms are the Apache License 2.0 and the "
             "SIL Open Font License 1.1; what each covers, its exceptions and the third-party "
             "components are set out below.")
    paragraphs = re.findall(r"<p(?:\s[^>]*)?>.*?</p>", licence, re.DOTALL)
    disclaimer = "<p>The licence texts govern. This page is a summary, not legal advice.</p>"
    # Maintainer Prime's ruling of 17:34 on 2026-12-09: the approved callout, word for word, opens
    # the page as its only callout, directly after the title (and the rail beside it); then the
    # site's own licence as before: the licence line as plain text, then the disclaimer.
    opening = (f'<h1>Licences and terms</h1>\n{builder.rail()}\n<div class="callout"><p>{callout}'
               f"</p></div>\n<p>{terms}</p>\n{disclaimer}\n")
    if (paragraphs[:3] != [f"<p>{callout}</p>", f"<p>{terms}</p>", disclaimer]
            or opening not in licence):
        failures.append("license/index.html does not open with the approved callout, then the "
                        "licence line as plain text and the page-wide summary disclaimer")
    if licence.count(callout) != 1 or licence.count('class="callout"') != 1:
        failures.append("license/index.html does not carry the approved callout once, as its "
                        "only callout")
    for fragment in ("guides, configuration samples, code and site are licensed under the "
                     "Apache License, Version 2.0, with the exceptions below",
                     '<li>The shared site template uses the Apache License, Version 2.0, as its '
                     '<a href="/assets/baseline/NOTICE.md">notice</a> now states.',
                     "baseline 1.18.0, copyright 2026 Jeff Posluns) is licensed under "
                     "Apache License 2.0 with 3 exceptions: the fonts, the third-party "
                     "icons, and the project names on the logos and the projects' domain names",
                     "are trademarks of their owners"):
        if fragment not in licence:
            failures.append(f"license/index.html lacks {fragment!r}")
    # The maintainer's ruling of 17:15 EST on 2026-12-13: the template sentence states the
    # licence as the 1.18.0 notice does, with no version cutoff.
    if "1.15.0" in licence:
        failures.append("license/index.html still names a 1.15.0 cutoff for the template licence")
    font_section = licence.partition("<h2>SIL Open Font License 1.1</h2>")[2]
    font_section = font_section.partition('<div class="next">')[0].strip()
    font_paragraphs = (
        r"<p>Read the font licence files linked below for their terms\.</p>\s*"
        r"<p>The served font families [^\n]+ and the card builder's [^\n]+ font "
        r"\(not served\) are each licensed by their authors under the SIL Open Font License 1\.1\.</p>"
    )
    if not re.fullmatch(font_paragraphs, font_section):
        failures.append("license/index.html lacks the font licence pointer or coverage paragraph")
    for font in ("dancing-script", "jetbrains-mono", "newsreader", "public-sans"):
        href = f'href="/assets/baseline/fonts/{font}-LICENSE.txt"'
        if font_section.count(href) != 1:
            failures.append(f"license/index.html does not link once to the {font} licence")
    inter = "https://github.com/jposluns/secureconfig/blob/main/.baseline/card-fonts/inter-LICENSE.txt"
    if font_section.count(f'href="{inter}"') != 1:
        failures.append("license/index.html does not link once to the Inter licence")
    description = 'content="SecureConfig.ai is published under the Apache License 2.0."'
    for attribute in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        if f"<meta {attribute} {description}>" not in pages["license/index.html"]:
            failures.append(f"license/index.html lacks the Apache statement in {attribute}")
    disclosure = pages["disclosure/index.html"]
    for entry in builder.c["disclosure"]["entries"]:
        start = f'<h2 id="{entry["id"]}">'
        section = disclosure.partition(start)[2].split('<h2 ', 1)[0]
        if not section or ('<strong>Limitation:</strong>' in section) != ("limitation" in entry):
            failures.append(f"disclosure/index.html has incorrect limitation markup for {entry['id']}")
    # The Install page carries the same 5 published README blocks (the shared catalogue only;
    # Maintainer Prime's direction of 2026-12-12), 1 copy block each: in a session, then in a shell.
    human = pages["install/index.html"]
    human_keys = tuple(f"shared{s}" for s in ("_session", "_session_add", "_session_get",
                                              "_shell", "_shell_steps"))
    human_blocks = [install_block(builder, key, builder.install[key]) for key in human_keys]
    if (human.count('<pre id="install-') != 5
            or any(human.count(blk) != 1 for blk in human_blocks)):
        failures.append("install/index.html does not carry each README install copy block "
                        "exactly once")
    else:
        positions = [human.index(blk) for blk in human_blocks]
        if positions != sorted(positions):
            failures.append("install/index.html does not show the shared catalogue first, in a "
                            "session and then in a shell")
    # Maintainer Prime's shared install-page sentence (ruling of 2026-12-05) is the first paragraph
    # of the Install page's body: the first <p> after the h1 and its rail, before the intro.
    lifecycle = f'<p>{builder.inline(builder.c["install"]["lifecycle"]["text"])}</p>'
    after_h1 = human.split("</h1>", 1)[-1]
    first_p = after_h1.find("<p")
    if first_p < 0 or not after_h1.startswith(lifecycle, first_p) or human.count(lifecycle) != 1:
        failures.append("install/index.html does not carry the lifecycle sentence once, as the "
                        "first paragraph of its body")
    # Maintainer Prime's request of 2026-12-05: each page notes once, in its install section, that
    # tooling for other AI assistants is coming soon, as a paragraph of its own after the shared
    # catalogue's last block. The For AI assistants page shows it after the shared catalogue's
    # shell block; the Install page, in the session form, after the shared catalogue's session
    # block. The sentence is written out here, so a content.json edit cannot change the
    # expectation too.
    soon = "Tooling for other AI assistants is coming soon."
    for name, note, default_key in (
            ("for-ai/index.html", install.get("soon", {}).get("text"), "shared_shell_steps"),
            ("install/index.html", builder.c["install"].get("soon", {}).get("text"),
             "shared_session_get")):
        page = pages[name]
        para = f"<p>{builder.inline(soon)}</p>"
        default = install_block(builder, default_key, builder.install[default_key])
        at, end = page.find(para), page.find(default) + len(default)
        # The shared catalogue's last block now sits in its collapsed older-version element
        # (Maintainer Prime's request of 2026-12-10), so the note follows that element's end tag.
        closed = page.find("</details>", end)
        if (note != soon or page.count(soon) != 1 or page.count(para) != 1
                or page.count(default) != 1 or closed < 0 or not end <= closed < at):
            failures.append(f"{name} does not carry the coming-soon note once, as a paragraph "
                            f"after the shared catalogue's {default_key} block")
    # The fleet wording of 2026-12-10, item 2: the Install page, published (base /) and draft
    # (base /draft/, written to site/draft/install/index.html), shows it exactly once, verbatim,
    # as a paragraph of its own directly after the shared catalogue's older-version in-session
    # two-step commands (the shared_session_get block), with only whitespace between them, and
    # before the coming-soon note. The sentences are written out here, so a content.json edit
    # cannot change the expectation too.
    steps = ("In a session, run these 2 commands in turn. If the install command does not "
             "install the plugin, update Claude Code and use the commands above.")
    draft_builder = build_site.Builder("/draft/")
    for base, built, page in (("/", builder, pages["install/index.html"]),
                              ("/draft/", draft_builder,
                               draft_builder.build()["install/index.html"])):
        para = f"<p>{built.inline(steps)}</p>"
        default = install_block(built, "shared_session_get", built.install["shared_session_get"])
        end, at = page.find(default) + len(default), page.find(para)
        soon_at = page.find(f"<p>{built.inline(soon)}</p>")
        if (built.c["install"].get("session_steps", {}).get("text") != steps
                or page.count(built.inline(steps)) != 1 or page.count(para) != 1
                or page.count(default) != 1 or at < end or page[end:at].strip()
                or not at < soon_at):
            failures.append(f"base {base}: install/index.html does not carry the older-version "
                            f"session wording once, as a paragraph directly after the shared "
                            f"catalogue's shared_session_get block and before the coming-soon "
                            f"note")
    # No second route (Maintainer Prime's direction and ruling of 2026-12-12): the build has no
    # SECOND_ROUTE, neither page carries the collapsed second-route element of Maintainer Prime's
    # ruling of 2026-12-05 or its summary line, and content.json carries no second_summary line.
    if hasattr(build_site, "SECOND_ROUTE"):
        failures.append("scripts/build-site.py still defines SECOND_ROUTE, a route README.md no "
                        "longer gives")
    for name, content in (("for-ai/index.html", install), ("install/index.html",
                                                           builder.c["install"])):
        if "second_summary" in content:
            failures.append(f"site-src/content.json carries a second_summary line for "
                            f"{name}, which shows no second route")
        if SECOND_SUMMARY in pages[name]:
            failures.append(f"{name} shows the second route's summary line {SECOND_SUMMARY!r}")

    def details_elements(page):
        # Every <details> element on the page as (attributes, summary, content), the content
        # running to its own end tag, so an element nested in another is read whole. None when
        # the tags do not balance.
        found, stack = [], []
        for tag in re.finditer(r"<details\b([^>]*)>|</details>", page):
            if tag[0].startswith("</"):
                if not stack:
                    return None
                attrs, start = stack.pop()
                inner = page[start:tag.start()]
                head = re.match(r"\s*<summary>(.*?)</summary>", inner, re.S)
                found.append((attrs, head[1] if head else None, inner))
            else:
                stack.append((tag[1], tag.end()))
        return None if stack else found

    older_steps = tuple(getattr(build_site, "OLDER_STEPS", ()))
    if older_steps != tuple(key for key in order if key.endswith(("_add", "_get", "_steps"))):
        failures.append(f"OLDER_STEPS is {older_steps!r}, not each route's two-step blocks")
    # Maintainer Prime's request of 2026-12-10: in each route on both pages the one-line command
    # stays in view and the route's older-version blocks (with their captions) sit together in 1
    # details element that is closed by default (no open attribute, nor any other), under a
    # summary naming the minimum version the page's own one-line caption gives and the route ("For
    # Claude Code older than v2.1.292 (shared catalogue)"; on the For AI assistants page, whose
    # element holds both forms, each version with its form). That element holds no one-line block
    # and no other route's block.
    def version(text):
        found = re.findall(r"\bv(\d+(?:\.\d+)+) or later\b", text)
        return found[0] if len(found) == 1 else None

    # The form and route of each key are decided as the builder decides them: a key in neither
    # form or route, or keys in more than 1 route, give no expected summary.
    def expected_summary(content, ones):
        forms = [("in a session" if key.endswith("_session") else
                  "in a shell" if key.endswith("_shell") else None,
                  version(content[key]["text"])) for key in ones]
        routes = {"shared catalogue" if key.startswith("shared_") else None for key in ones}
        if (not forms or any(f is None or v is None for f, v in forms) or len(routes) != 1
                or None in routes):
            return None
        route = f" ({routes.pop()})"
        if len({v for _, v in forms}) == 1:
            return f"For Claude Code older than v{forms[0][1]}{route}"
        return "For Claude Code older than " + " or ".join(f"v{v} {f}" for f, v in forms) + route

    # The literal summary each route's older-version element carries on each page, pinned here so
    # that a change to the captions or to the rule above that changes the page text fails here
    # too, and so that each route's summary names its route (an accessible name of its own).
    literal_summaries = {
        ("for-ai/index.html", ("shared_session", "shared_shell")):
            "For Claude Code older than v2.1.275 in a session or v2.1.292 in a shell "
            "(shared catalogue)",
        ("install/index.html", ("shared_session",)):
            "For Claude Code older than v2.1.275 (shared catalogue)",
        ("install/index.html", ("shared_shell",)):
            "For Claude Code older than v2.1.292 (shared catalogue)"}

    # The published route's one-line blocks stay in view on the pages.
    one_line = [key for key in order if key.endswith(("_session", "_shell")) and key in published]
    for name, content, routes in (
            ("for-ai/index.html", install,
             ((("shared_session", "shared_shell"),
               ("shared_session_add", "shared_session_get", "shared_shell_steps")),)),
            ("install/index.html", builder.c["install"],
             ((("shared_session",), ("shared_session_add", "shared_session_get")),
              (("shared_shell",), ("shared_shell_steps",))))):
        page = pages[name]
        elements = details_elements(page)
        # The Install page's hash check (details.hashcheck, download_page_cases()) is the one
        # other details element; it is not an older-version element.
        if elements is not None:
            elements = [e for e in elements if e[0] != ' class="hashcheck"']
        if elements is None or len(elements) != len(routes):
            failures.append(f"{name} does not carry exactly 1 balanced details element per form "
                            f"for its older-version blocks, and no other")
            continue
        older_elements = elements
        for ones, steps in routes:
            want = expected_summary(content, ones)
            blocks = [install_block(builder, key, builder.install[key]) for key in steps]
            holding = [e for e in older_elements if all(e[2].count(b) == 1 for b in blocks)]
            if want is None or len(holding) != 1:
                failures.append(f"{name}: the older-version blocks {steps!r} are not together in "
                                f"exactly 1 details element of their own")
                continue
            attrs, shown, inner = holding[0]
            if attrs.strip():
                failures.append(f"{name}: the details element holding {steps!r} carries "
                                f"{attrs.strip()!r}; it is closed by default, with no open "
                                f"attribute")
            if shown != builder.inline(want):
                failures.append(f"{name}: the older-version summary for {steps!r} reads {shown!r}, "
                                f"not {want!r}")
            literal = literal_summaries.get((name, ones))
            if literal is None or shown != literal:
                failures.append(f"{name}: the older-version summary for {steps!r} reads {shown!r}, "
                                f"not the pinned {literal!r}")
            for key in one_line:
                if f'<pre id="{pids[key]}"' in inner or f'id="{pids[key]}-label"' in inner:
                    failures.append(f"{name}: the one-line {key} block is inside an older-version "
                                    f"details element; the one-line command stays in view")
            for key in older_steps:
                if key not in steps and f'<pre id="{pids[key]}"' in inner:
                    failures.append(f"{name}: the {key} block shares the details element of "
                                    f"{steps!r}; each route has its own")
        for key in one_line:
            if f'<pre id="{pids[key]}"' not in page or any(
                    f'<pre id="{pids[key]}"' in inner for _, _, inner in older_elements):
                failures.append(f"{name}: the one-line {key} block is missing or collapsed with "
                                f"the older-version blocks")
    # This repository's .claude-plugin/marketplace.json stays as an unpublished backup
    # (Maintainer Prime's ruling of 2026-12-12), so it must stay valid: its name is the one
    # INSTALL_MARKETPLACES records for jposluns/secureconfig, and it lists the plugin
    # INSTALL_PLUGIN.
    catalogue = json.loads((ROOT / ".claude-plugin" / "marketplace.json")
                           .read_text(encoding="utf-8"))
    names = getattr(build_site, "INSTALL_MARKETPLACES", {})
    if (names.get("jposluns/secureconfig") != catalogue["name"]
            or getattr(build_site, "INSTALL_PLUGIN", None)
            not in [p["name"] for p in catalogue["plugins"]]):
        failures.append(f"INSTALL_MARKETPLACES and INSTALL_PLUGIN do not give the marketplace name "
                        f"{catalogue['name']!r} and a plugin of .claude-plugin/marketplace.json")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    info = {key: fence for key, fence, _ in build_site.INSTALL_FENCES}
    text = {key: builder.install.get(key, "") for key in keys}
    block = {key: f"```{info[key]}\n{text[key]}\n```\n" for key in keys}
    # Each block's README label is its page label (INSTALL_LABELS).
    readme_labels = copy_names
    if tuple(copy_names) != published:
        failures.append(f"INSTALL_LABELS names {list(copy_names)!r}, not the published blocks only")
    for key in keys:
        if f"\n{readme_labels.get(key)}:\n\n{block[key]}" not in readme:
            failures.append(f"README.md does not introduce the {key} block with its label")
    # README.md may hold no raw HTML outside a whole HTML comment (the README reader gate), so its
    # install section holds the shared catalogue's blocks and no <details> or <summary> tag. No
    # part of README.md gives a second route (Maintainer Prime's ruling of 2026-12-12): no
    # SECOND_SUMMARY line and none of this repository's route texts (shows_own_route()).
    section = readme.split(f"\n{build_site.INSTALL}\n", 1)[-1].split("\n## ", 1)[0]
    if (re.search(r"(?i)</?(?:details|summary)\b", section)
            or any(section.count(block[key]) != 1 for key in keys)):
        failures.append("README.md's install section does not hold the shared catalogue's 5 "
                        "blocks once each, or it holds a <details> or <summary> tag")
    failures += readme_second_route_failures(ROOT / "README.md")
    # Maintainer Prime's direction of 2026-12-12: no page, at either base, shows this repository's
    # own marketplace route again in any form (OWN_ROUTE_TEXTS), and neither do the hand-maintained
    # site/llms.txt and README.md's generated copy site/llms-full.txt. The check itself must flag a
    # file that does, in each form, as owner/repo and by GitHub URL.
    llms = (ROOT / "site" / "llms.txt").read_text(encoding="utf-8")
    llms_full = (ROOT / "site" / "llms-full.txt").read_text(encoding="utf-8")
    shown = own_route_pages({**pages, "llms.txt": llms, "llms-full.txt": llms_full}) + [
        f"/draft/{name}" for name in own_route_pages(draft_builder.build())]
    if shown:
        failures.append(f"these pages show this repository's route {OWN_ROUTE_TEXTS!r} again: "
                        f"{shown!r}")
    url_forms = tuple(own.replace("jposluns/", f"{prefix}jposluns/")
                      for own in OWN_ROUTE_TEXTS if "jposluns/" in own
                      for prefix in GITHUB_URL_FORMS)
    for own in OWN_ROUTE_TEXTS + url_forms:
        planted = {name: page for name, page in pages.items() if isinstance(page, str)}
        planted["for-ai/index.html"] = pages["for-ai/index.html"].replace(
            "</pre>", f"\n/plugin install secureconfig {own}</pre>", 1)
        planted["install/index.html"] = pages["install/index.html"].replace(
            "</main>", f"<p>claude plugin {own.upper().replace(' ', chr(10))}</p></main>", 1)
        planted["llms.txt"] = llms + f"\n/plugin {own}\n"
        planted["llms-full.txt"] = llms_full + f"\n/plugin {own}\n"
        if own_route_pages(planted) != ["for-ai/index.html", "install/index.html",
                                        "llms-full.txt", "llms.txt"]:
            failures.append(f"own_route_pages() does not flag a page that shows {own!r}")
    # readme_second_route_failures() is the README check above, which reads the README file it
    # is given whole. The plants are the full product of the 7 places below and the forms: each
    # of OWN_ROUTE_TEXTS, each URL form and SECOND_SUMMARY, each as written, in upper case and
    # with each space replaced by README_PLANT_RUN. A scratch copy of README.md with each plant,
    # separately, must be flagged. A copy with no install section heading, or with no "## "
    # section after it, must be reported. The plants need a "## " section before the install
    # section in README.md, a rule of this self-test only (readme_second_route_failures() does
    # not require it); without one the plants are not run and that is reported as a failure.
    install_at = readme.find(f"\n{build_site.INSTALL}\n")
    first_at = readme.find("\n## ")
    if install_at < 0 or not 0 <= first_at < install_at:
        failures.append("README.md has no \"## \" section before its install section, so the "
                        "README second-route plants were not run")
    else:
        after_install = install_at + len(f"\n{build_site.INSTALL}\n")
        places = {
            "before the first \"## \" heading":
                lambda line: f"{readme[:first_at]}\n\n{line}\n{readme[first_at:]}",
            "inside the install section":
                lambda line: f"{readme[:after_install]}\n{line}\n{readme[after_install:]}",
            "after the last \"## \" section":
                lambda line: f"{readme.rstrip(chr(10))}\n\n{line}\n",
            "inside a whole HTML comment":
                lambda line: f"{readme.rstrip(chr(10))}\n\n<!--\n{line}\n-->\n",
            "inside a backtick-fenced code block":
                lambda line: f"{readme[:first_at]}\n\n```text\n{line}\n```\n{readme[first_at:]}",
            "inside a tilde-fenced code block":
                lambda line: f"{readme[:first_at]}\n\n~~~text\n{line}\n~~~\n{readme[first_at:]}",
            "inside an inline code span":
                lambda line: f"{readme[:first_at]}\n\nRun `{line}` once.\n{readme[first_at:]}",
        }
        readme_plants = []
        for form in OWN_ROUTE_TEXTS + url_forms + (SECOND_SUMMARY,):
            line = form if form == SECOND_SUMMARY else f"/plugin {form}"
            readme_plants += [(repr(line), line), (f"{line!r} in upper case", line.upper()),
                              (f"{line!r} with {README_PLANT_RUN!r} for each space",
                               line.replace(" ", README_PLANT_RUN))]
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "README.md"
            for own, line in readme_plants:
                for where, plant in places.items():
                    copy.write_bytes(plant(line).encode("utf-8"))
                    if not any("holds the summary line" in f
                               for f in readme_second_route_failures(copy)):
                        failures.append(f"readme_second_route_failures() does not flag a "
                                        f"README.md copy showing {own} {where}")
            for name, broken in (
                    ("no install section heading",
                     readme.replace(f"\n{build_site.INSTALL}\n", "\n## Install\n", 1)),
                    ("no \"## \" section after its install section",
                     readme[:after_install] + readme[after_install:].split("\n## ", 1)[0])):
                copy.write_text(broken, encoding="utf-8")
                if not any("whole-README check was not run" in f
                           for f in readme_second_route_failures(copy)):
                    failures.append(f"readme_second_route_failures() does not report a README.md "
                                    f"copy with {name}")
    # The plants above read scratch copies only, so they pass without the main call on README.md
    # itself; this fails when that call is deleted or its result is discarded (README_CHECKED).
    # The check must itself flag a missing result, an unread one and one holding a failure the
    # failures lack, and pass a read result whose failures were all added.
    failures += readme_result_failures(README_CHECKED, ROOT / "README.md", failures)
    for name, read, held, added, flagged in (
            ("no result for README.md", None, (), [], True),
            ("an unread result holding no failure", False, (), [], True),
            ("a read result holding a failure not added", True, ("planted",), [], True),
            ("a read result whose failure was added", True, ("planted",), ["planted"], False)):
        checked = []
        if read is not None:
            checked.append(ReadmeFailures(ROOT / "README.md", held))
            checked[0].read = read
        if bool(readme_result_failures(checked, ROOT / "README.md", added)) != flagged:
            failures.append(f"readme_result_failures() does not {'flag' if flagged else 'pass'} "
                            f"{name}")
    s1, s2, sa, sg, ss = (block[f"shared{s}"] for s in ("_session", "_shell", "_session_add",
                                                         "_session_get", "_shell_steps"))
    session, shell = text["shared_session"], text["shared_shell"]
    install_cases = 0
    if any(readme.count(b) != 1 for b in block.values()):
        failures.append("README.md does not hold the 5 install blocks the build read, each once "
                        "as a ```text or a ```bash block, so the install cases were not run")
    else:
        # An edit that keeps the block 1 route: its source names the same marketplace by its
        # GitHub URL. Each line takes exactly its arguments, so an appended one is refused.
        def by_url(commands):
            return (commands.replace("marketplace add ", "marketplace add https://github.com/", 1)
                    .replace("--marketplace ", "--marketplace https://github.com/", 1))

        def swap(src, pairs):
            """src with each (a, b) pair of blocks exchanged."""
            for n, (a, b) in enumerate(pairs):
                src = src.replace(a, f"\0{n}a", 1).replace(b, f"\0{n}b", 1)
            for n, (a, b) in enumerate(pairs):
                src = src.replace(f"\0{n}a", b, 1).replace(f"\0{n}b", a, 1)
            return src

        def own(commands):
            """commands moved to this repository's marketplace, each still consistent with
            itself: its source jposluns/secureconfig and its install line @secureconfig."""
            return (commands.replace("jposluns/plugins", "jposluns/secureconfig")
                    .replace("@jposluns", "@secureconfig"))

        def as_project(src, edit=lambda b: b):
            """src with each shared-catalogue block moved to this repository's marketplace,
            edited."""
            for a in (s1, s2, sa, sg, ss):
                src = src.replace(a, edit(own(a)), 1)
            return src

        edited_shell = by_url(shell)
        wrong = "/plugin install wrong@wrong"
        # (README text, the part of the refusal that names its reason)
        refused_cases = {
            "4 blocks, the shared one-line shell block removed":
                (readme.replace(s2, "", 1), "holds 4 fenced blocks"),
            "6 blocks, a block added":
                (readme.replace(s2, s2 + "\n```bash\nclaude plugin install other@other\n```\n", 1),
                 "holds 6 fenced blocks"),
            # Fleet decision Q-INSTALL1: a block never holds 2 slash commands.
            "2 slash commands in 1 in-session block":
                (readme.replace(sa, f"```text\n{text['shared_session_add']}\n"
                                    f"{text['shared_session_get']}\n```\n", 1),
                 "is not 1 route in 1 form"),
            "the one-line form with an @marketplace name":
                (readme.replace(s1, s1.replace("install secureconfig ",
                                               "install secureconfig@jposluns ", 1), 1),
                 "takes the bare plugin name"),
            "a one-line form naming another plugin":
                (readme.replace(s2, s2.replace("install secureconfig ", "install other ", 1), 1),
                 "takes the bare plugin name"),
            "the one-line form without --marketplace":
                (readme.replace(s1, s1.replace(" --marketplace ", " --source ", 1), 1),
                 "takes exactly the plugin, '--marketplace'"),
            "a space in an in-session source":
                (readme.replace(s1, s1.replace("jposluns/plugins", "'./my plugins'", 1), 1),
                 "with no space in it"),
            "an extra argument after the one-line form":
                (readme.replace(s2, s2.replace("plugins\n", "plugins extra\n", 1), 1),
                 "takes exactly the plugin, '--marketplace'"),
            "the two-step install line with the bare name":
                (readme.replace(sg, sg.replace("secureconfig@jposluns", "secureconfig", 1), 1),
                 "must install 'secureconfig@jposluns'"),
            "the two-step in-session install from the other marketplace":
                (readme.replace(sg, sg.replace("@jposluns", "@secureconfig", 1), 1),
                 "must install 'secureconfig@jposluns'"),
            "the shared two-step shell block holding its commands twice":
                (readme.replace(ss, f"```bash\n{text['shared_shell_steps']}\n"
                                    f"{text['shared_shell_steps']}\n```\n", 1),
                 "is not 1 route in 1 form"),
            "the two-step shell block installing from the other marketplace":
                (readme.replace(ss, ss.replace("@jposluns", "@secureconfig", 1), 1),
                 "its add line registers 'jposluns/plugins', the marketplace named 'jposluns'"),
            "an install line naming another plugin":
                (readme.replace(sg, sg.replace("secureconfig@", "other@", 1), 1),
                 "installs the entry 'other'"),
            "a marketplace whose name the build does not know":
                (readme.replace(s1, s1.replace("jposluns/plugins", "other/plugins", 1), 1),
                 "whose name the build does not know"),
            "the one-line shell block adding another known marketplace":
                (readme.replace(s2, own(s2), 1), "add different marketplaces"),
            "an extra argument after the add line's argument":
                (readme.replace(sa, sa.replace("plugins\n", "plugins extra\n", 1), 1),
                 "has an extra argument"),
            "an extra argument after the install line's argument":
                (readme.replace(sg, sg.replace("@jposluns", "@jposluns extra", 1), 1),
                 "has an extra argument"),
            "the in-session block commented out beside a visible replacement":
                (readme.replace(s1, f"<!--\n{s1}-->\n\n```text\n{wrong}\n```\n", 1),
                 "holds 6 fenced blocks"),
            "mismatched fence lengths on the in-session block":
                (readme.replace(s1, f"````text\n{session}\n```\n", 1), "is not closed"),
            "mismatched fence lengths on the shell block":
                (readme.replace(s2, f"````bash\n{shell}\n```\n", 1), "is not closed"),
            "a closing fence longer than the opening one":
                (readme.replace(s1, f"```text\n{session}\n````\n", 1), "is not closed"),
            "an empty in-session block":
                (readme.replace(s1, "```text\n```\n", 1), "fenced block 1"),
            "the shell block indented in a list item":
                (readme.replace(s2, "- From a shell:\n\n  " + s2.replace(
                    "\n", "\n  ").rstrip(" ") + "\n", 1), "is an indented fence"),
            "the blocks swapped":
                (swap(readme, [(s1, s2)]), "fenced block 1"),
            "the shell block given the in-session commands":
                (readme.replace(s2, f"```bash\n{session}\n```\n", 1), "fenced block 2"),
            "no install section":
                (readme.replace(build_site.INSTALL + "\n", "## Installing\n", 1), "has 0 lines"),
            "a second install section":
                (readme + f"\n{build_site.INSTALL}\n\n{s1}\n{s2}", "has 2 lines"),
            # The route is tied to its positions, so a route adding another marketplace the build
            # knows, still consistent with itself, is refused rather than put under the labels,
            # whether that marketplace is named as written, in another case or by its GitHub URL.
            "the route adding this repository's marketplace":
                (as_project(readme), "must add 'jposluns/plugins'"),
            "the route adding this repository's marketplace in another case":
                (as_project(readme, lambda b: b.replace("jposluns/secureconfig",
                                                        "JPosluns/SecureConfig")),
                 "must add 'jposluns/plugins'"),
            "the route adding this repository's marketplace by its GitHub URL":
                (as_project(readme, by_url), "must add 'jposluns/plugins'"),
        }
        # (README text, key, the commands the page must then carry for that key)
        followed_cases = {
            "the shell block edited and fenced with tildes":
                (readme.replace(s2, f"~~~bash\n{edited_shell}\n~~~\n", 1), "shared_shell",
                 edited_shell),
        }
        for key in ("shared_session", "shared_shell", "shared_session_add",
                    "shared_shell_steps"):
            edited = by_url(text[key])
            followed_cases[f"the {key.replace('_', ' ')} block edited"] = (
                readme.replace(block[key], f"```{info[key]}\n{edited}\n```\n", 1), key, edited)
        # Marketplaces are compared without case, so the forms of a route still agree.
        edited = text["shared_shell_steps"].replace("add jposluns/plugins",
                                                    "add JPOSLUNS/PLUGINS", 1)
        followed_cases["the shared two-step shell block adding its marketplace in upper case"] = (
            readme.replace(ss, f"```bash\n{edited}\n```\n", 1), "shared_shell_steps", edited)
        # The build reads README.md with universal newlines, so the reader itself is given each
        # line ending CommonMark knows: it must read the same blocks, at the same lines.
        for ending in ("\r\n", "\r"):
            install_cases += 1
            try:
                got = build_site.install_blocks(readme.replace("\n", ending))
            except build_site.SourceError as exc:
                got = str(exc)
            if got != build_site.install_blocks(readme):
                failures.append(f"install source, line endings {ending!r}: install_blocks() read "
                                f"{got!r}")
        for desc, (text, reason) in refused_cases.items():
            install_cases += 1
            built, error = build_from_readme(text, readme)
            if error is None:
                failures.append(f"install source, {desc}: the build accepted it")
            elif "Install in Claude Code" not in error or reason not in error:
                failures.append(f"install source, {desc}: refused for another reason than "
                                f"{reason!r}: {error}")
        for desc, (text, key, want) in followed_cases.items():
            install_cases += 1
            built, error = build_from_readme(text, readme)
            if error is not None:
                failures.append(f"install source, {desc}: refused: {error}")
                continue
            for name, page in (("for-ai/index.html", built.for_ai()),
                               ("install/index.html", built.install_page())):
                if (built.install[key] != want
                        or page.count(install_block(built, key, want)) != 1):
                    failures.append(f"install source, {desc}: {name} does not carry the README's "
                                    f"{key} block {want!r} once, in its copy block")
                if install_block(built, key, builder.install[key]) in page:
                    failures.append(f"install source, {desc}: {name} still carries the {key} "
                                    f"commands the README no longer shows")

    # The base path reaches every internal link and asset, at the root and in the staging form.
    staged_pages = build_site.Builder("/draft/").build()
    for base, built in (("/draft/", staged_pages), ("/", pages)):
        for name, text in built.items():
            for needle in (f'href="{base}assets/baseline/baseline.css"', f'href="{base}details/"',
                           f'src="{base}assets/baseline/logos/secureconfig.svg"'):
                if needle not in text:
                    failures.append(f"base {base}: {name} lacks {needle}")

    # Baseline 1.6.0 (SPECIFICATION 7.33): the switch on every page, the 404 included, as the
    # last child of the top bar, and scheme.js between the touch icon and the
    # first stylesheet, without defer or async.
    for base, built in (("/draft/", staged_pages), ("/", pages)):
        script = f'<script data-cfasync="false" src="{base}assets/baseline/scheme.js"></script>'
        head = (f'secureconfig-touch.png">\n{script}\n'
                f'<link rel="stylesheet" href="{base}assets/baseline/fonts.css">\n')
        for name, text in built.items():
            if text.count(REFERENCE_SWITCH) != 1 or f"</nav>{REFERENCE_SWITCH}</header>" not in text:
                failures.append(f"base {base}: {name} does not carry the reference switch exactly "
                                f"once as the last child of header.mast, after nav.nav")
            if text.count("scheme.js") != 1 or text.count(head) != 1:
                failures.append(f"base {base}: {name} does not load scheme.js once, after the touch "
                                f"icon and before the first stylesheet, as {script}")

    # The live site carries no /draft/ page (SPECIFICATION 4.1 item 0): the root build writes no
    # page under draft/ and the same pages as the staged build, and no root page names /draft/.
    # At the root only the 404 page is noindex; a staged build is noindex everywhere.
    for name in pages:
        if name.casefold().startswith("draft/"):
            failures.append(f"base /: the build writes {name}; the live site carries no /draft/ page")
    if sorted(pages) != sorted(staged_pages):
        failures.append(f"the root and staged builds write different pages: {sorted(pages)} and "
                        f"{sorted(staged_pages)}")
    if "draft" in builder.c:
        failures.append("site-src/content.json still carries a draft entry")
    for name, text in pages.items():
        hidden = name in NOINDEX_NAMES
        if (ROBOTS_META in text) is not hidden:
            failures.append(f"base /: {name} {'lost' if hidden else 'still carries'} the noindex meta")
        if "/draft/" in text:
            failures.append(f"base /: {name} names /draft/")
    for name, text in staged_pages.items():
        if ROBOTS_META not in text:
            failures.append(f"base /draft/: {name} lacks the noindex meta")

    # At the root each indexable page carries its title and description, then
    # the link previews (og:site_name after og:type, as auditthis.ai orders it), then the icons and
    # stylesheets, then their canonical URL, each tag with its full value; the 404 page carries no
    # link previews, canonical or description, and no page of a staged build carries link previews
    # or a canonical.
    for name, text in pages.items():
        head = text.split("</head>", 1)[0]
        if name in NOINDEX_NAMES:
            if 'property="og:' in head or 'name="twitter:' in head:
                failures.append(f"base /: {name} carries link-preview tags")
            if 'rel="canonical"' in head or 'name="description"' in head:
                failures.append(f"base /: {name} carries a canonical or a description")
            continue
        url = build_site.ORIGIN + "/" + name[:-len("index.html")]
        # #1189 QA: the full value of each tag, not its prefix.
        title, key = PREVIEWS[name]
        full = html.escape(f"{title} | SecureConfig.ai", quote=True)
        desc = html.escape(builder.n(builder.c[key]["description"]["text"]), quote=True)
        alt = html.escape(build_site.CARD_ALT, quote=True)
        needles = (f"<title>{title} | SecureConfig.ai</title>",
                   f'<meta name="description" content="{desc}">',
                   '<meta property="og:type" content="website">',
                   '<meta property="og:site_name" content="SecureConfig.ai">',
                   f'<meta property="og:url" content="{url}">',
                   f'<meta property="og:title" content="{full}">',
                   f'<meta property="og:description" content="{desc}">',
                   f'<meta property="og:image" content="{build_site.CARD}">',
                   '<meta property="og:image:type" content="image/png">',
                   '<meta property="og:image:width" content="1200">',
                   '<meta property="og:image:height" content="630">',
                   f'<meta property="og:image:alt" content="{alt}">',
                   '<meta name="twitter:card" content="summary_large_image">',
                   f'<meta name="twitter:title" content="{full}">',
                   f'<meta name="twitter:description" content="{desc}">',
                   f'<meta name="twitter:image" content="{build_site.CARD}">',
                   f'<meta name="twitter:image:alt" content="{alt}">', '<link rel="icon" ',
                   '<script data-cfasync="false" src="/assets/baseline/scheme.js"></script>',
                   '<link rel="stylesheet" href="/assets/baseline/baseline.css">',
                   f'<link rel="canonical" href="{url}">')
        at = [head.find(n) for n in needles]
        if -1 in at or at != sorted(at):
            missing = [n for n, i in zip(needles, at) if i == -1]
            failures.append(f"base /: {name} lacks the head's description, link previews and "
                            f"canonical in order (missing {missing!r})")
    for name, text in staged_pages.items():
        if 'rel="canonical"' in text or 'property="og:' in text or 'name="twitter:' in text:
            failures.append(f"base /draft/: {name} carries a canonical or link-preview tags")

    # --check against a build it did not write, at the root base (the default).
    d = Path(tempfile.mkdtemp())
    try:
        out = d / "root"
        rc, text = run("--out", str(out))
        if rc != 0:
            failures.append(f"a build into a scratch folder failed: {text!r}")
        rc, text = run("--check", "--out", str(out))
        if rc != 0 or "match a fresh build" not in text:
            failures.append(f"--check on a fresh build did not pass: {text!r}")
        target = out / "details" / "index.html"
        data = bytearray(target.read_bytes())
        data[100] ^= 1
        target.write_bytes(bytes(data))
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'details/index.html')} differs" not in text:
            failures.append(f"--check missed a one-byte change: {text!r}")
        run("--out", str(out))
        # The advisory's plain-text copy is written and verified like a page.
        copy = out / ADVISORY_TEXT
        if not copy.is_file() or copy.read_bytes() != texts.get(ADVISORY_TEXT, "").encode("utf-8"):
            failures.append(f"the build did not write {ADVISORY_TEXT} as Builder.texts() gives it")
        else:
            copy.write_bytes(copy.read_bytes() + b"x")
            rc, text = run("--check", "--out", str(out))
            if rc != 1 or f"{named(out, ADVISORY_TEXT)} differs from a fresh build" not in text:
                failures.append(f"--check missed a change to the plain-text copy: {text!r}")
            copy.unlink()
            rc, text = run("--check", "--out", str(out))
            if rc != 1 or f"{named(out, ADVISORY_TEXT)} is missing" not in text:
                failures.append(f"--check missed a missing plain-text copy: {text!r}")
            # Only that exact .txt is admitted: another file beside it is a stray.
            (out / "advisories" / "other.txt").write_text("x\n", encoding="utf-8")
            run("--out", str(out))
            rc, text = run("--check", "--out", str(out))
            if (rc != 1 or f"{named(out, 'advisories/other.txt')} is neither a page this build "
                    f"writes" not in text):
                failures.append(f"--check at the root accepted a stray advisories/other.txt: {text!r}")
            (out / "advisories" / "other.txt").unlink()
        run("--out", str(out))
        (out / "extra").mkdir()
        (out / "extra" / "index.html").write_text("<p>x</p>", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'extra/index.html')} is not a page this build" not in text:
            failures.append(f"--check missed an extra page: {text!r}")
        shutil.rmtree(out / "extra")
        # QA round 1 of #1182: a page is .html or .htm in any case.
        (out / "Extra.HTM").write_text("<p>x</p>", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'Extra.HTM')} is not a page this build writes" not in text:
            failures.append(f"--check missed an extra .HTM page: {text!r}")
        (out / "Extra.HTM").unlink()
        # At the root base the published files (PUBLISHED) sit beside the pages and pass --check.
        (out / "llms.txt").write_text("# index\n", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 0:
            failures.append(f"--check at the root refused a published file beside the pages: {text!r}")
        (out / "llms.txt").unlink()
        # #1189 QA: any other file at the root is refused, so a stray script cannot ship.
        for stray in ("assets/other.js", "notes.txt"):
            (out / stray).parent.mkdir(exist_ok=True)
            (out / stray).write_text("x\n", encoding="utf-8")
            rc, text = run("--check", "--out", str(out))
            if rc != 1 or f"{named(out, stray)} is neither a page this build writes" not in text:
                failures.append(f"--check at the root accepted a stray {stray}: {text!r}")
            (out / stray).unlink()
        # At the root the 2 versioned release archive names pass in downloads/, and a latest name
        # there is refused; download_cases() holds the rest of download_problems()'s rule.
        archive = b"PK\x05\x06" + bytes(18)  # an empty zip: its end of central directory only
        (out / "downloads").mkdir()
        for name in ("secureconfig-1.0.1234.zip", "secureconfig-plugin-1.0.1234.zip"):
            (out / "downloads" / name).write_bytes(archive)
        rc, text = run("--check", "--out", str(out))
        if rc != 0:
            failures.append(f"--check at the root refused the 2 versioned release archives: {text!r}")
        (out / "downloads" / "secureconfig-latest.zip").write_bytes(archive)
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'downloads/secureconfig-latest.zip')} is a latest" not in text:
            failures.append(f"--check at the root accepted downloads/secureconfig-latest.zip: {text!r}")
        (out / "downloads" / "secureconfig-latest.zip").unlink()
        (out / "downloads" / "old").mkdir()
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'downloads/old')} is a folder" not in text:
            failures.append(f"--check at the root accepted an empty folder downloads/old: {text!r}")
        (out / "downloads" / "old").rmdir()
        # A downloads/ that cannot be listed is a read error (exit 2), not an empty folder. Root
        # lists a folder whatever its mode, so this case runs only as another user.
        if os.geteuid() != 0:
            (out / "downloads").chmod(0o300)
            try:
                rc, text = run("--check", "--out", str(out))
            finally:
                (out / "downloads").chmod(0o700)
            if rc != 2 or "cannot read" not in text:
                failures.append(f"--check at the root did not exit 2 on a downloads/ it cannot "
                                f"list: {rc} {text!r}")
        shutil.rmtree(out / "downloads")
        # The 2 generated hosted files are admitted at the root only when each equals, byte for
        # byte, what tools/gen_hosted.py writes from the release record and the allowlist read
        # beside the output folder; an edited copy, a missing one and one with nothing behind
        # it are refused, so the records pull request's committed files pass and nothing else.
        digest = hashlib.sha256(b"zip bytes\n").hexdigest()
        (d / "plugin").mkdir()
        (d / "plugin" / "plugin.json").write_text(json.dumps(
            {"name": "secureconfig", "description": "guides",
             "author": {"name": "Jeff Posluns", "url": "https://secureconfig.ai"}}),
            encoding="utf-8")
        (d / "releases").mkdir()
        # The record is a byte copy of the release's SHA256SUMS asset: four lines, llms-full.txt
        # and the notes among them (only the zip lines are staged and checked here).
        record = (f"{hashlib.sha256(b'corpus').hexdigest()}  llms-full.txt\n"
                  f"{digest}  secureconfig-1.0.1234.zip\n"
                  f"{digest}  secureconfig-plugin-1.0.1234.zip\n"
                  f"{hashlib.sha256(b'notes').hexdigest()}  RELEASE-NOTES-v1.0.1234.md\n")
        (d / "releases" / "SHA256SUMS").write_text(record, encoding="utf-8")
        (d / "tools").mkdir()
        (d / "tools" / "redirects_allowlist.txt").write_text(
            "/old / 302\tthe old URL of the landing page\n", encoding="utf-8")
        (out / "downloads").mkdir()
        for name in ("secureconfig-1.0.1234.zip", "secureconfig-plugin-1.0.1234.zip"):
            (out / "downloads" / name).write_bytes(b"zip bytes\n")
        records = gen_hosted.read_records(d)
        (out / "_redirects").write_text(gen_hosted.redirects_text(d, records), encoding="utf-8")
        (out / "marketplace.json").write_text(gen_hosted.marketplace_text(d, records),
                                              encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 0:
            failures.append(f"--check at the root refused the generated hosted files: {text!r}")
        # An unparsable plugin/plugin.json with a record behind it is a read error (exit 2) in 1
        # FAIL line, never a traceback.
        manifest = (d / "plugin" / "plugin.json").read_bytes()
        (d / "plugin" / "plugin.json").write_text("{\n", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 2 or "the plugin manifest" not in text or "Traceback" in text:
            failures.append(f"--check at the root did not exit 2 with 1 FAIL line on an "
                            f"unparsable plugin/plugin.json: {rc} {text!r}")
        # So is valid JSON nested past gen_hosted.MAX_JSON_DEPTH, which the JSON object reader
        # refuses before parsing.
        (d / "plugin" / "plugin.json").write_text("[" * 100000 + "]" * 100000 + "\n",
                                                  encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if rc != 2 or "nested too deeply to parse" not in text or "Traceback" in text:
            failures.append(f"--check at the root did not exit 2 with 1 FAIL line on a "
                            f"plugin/plugin.json nested too deeply to parse: {rc} {text!r}")
        (d / "plugin" / "plugin.json").write_bytes(manifest)
        data = (out / "marketplace.json").read_bytes()
        (out / "marketplace.json").write_bytes(data.replace(b'"sha256": "', b'"sha256": "0'))
        rc, text = run("--check", "--out", str(out))
        if (rc != 1 or f"{named(out, 'marketplace.json')} does not equal what tools/gen_hosted.py "
                f"writes" not in text):
            failures.append(f"--check at the root accepted an edited marketplace.json: {text!r}")
        (out / "marketplace.json").write_bytes(data)
        (out / "_redirects").write_bytes((out / "_redirects").read_bytes() + b"/x / 302\n")
        rc, text = run("--check", "--out", str(out))
        if (rc != 1 or f"{named(out, '_redirects')} does not equal what tools/gen_hosted.py "
                f"writes" not in text):
            failures.append(f"--check at the root accepted an edited _redirects: {text!r}")
        (out / "_redirects").unlink()
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, '_redirects')} is missing" not in text:
            failures.append(f"--check at the root missed a missing _redirects: {text!r}")
        shutil.rmtree(d / "releases")
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, 'marketplace.json')} exists, but" not in text:
            failures.append(f"--check at the root accepted a marketplace.json with no record "
                            f"behind it: {text!r}")
        (out / "marketplace.json").unlink()
        shutil.rmtree(out / "downloads")
        shutil.rmtree(d / "plugin")
        shutil.rmtree(d / "tools")
        # SPECIFICATION 4.1 items 0 and 3: the staged build written under draft/ beside the root
        # pages, as on the `draft` branch, is refused at the root, page and copied file alike.
        rc, text = run("--base", "/draft/", "--out", str(out / "draft"))
        if rc != 0:
            failures.append(f"a staged build under the root's draft/ failed: {text!r}")
        (out / "draft" / "assets" / "baseline").mkdir(parents=True)
        (out / "draft" / "assets" / "baseline" / "baseline.css").write_text("p{}", encoding="utf-8")
        rc, text = run("--check", "--out", str(out))
        if (rc != 1 or f"{named(out, 'draft/index.html')} is not a page this build" not in text
                or f"{named(out, 'draft/assets/baseline/baseline.css')} is neither" not in text):
            failures.append(f"--check at the root accepted a staged tree under draft/: {text!r}")
        shutil.rmtree(out / "draft")
        (out / "404.html").unlink()
        rc, text = run("--check", "--out", str(out))
        if rc != 1 or f"{named(out, '404.html')} is missing" not in text:
            failures.append(f"--check missed a missing page: {text!r}")

        # The staging form refuses a stray file outside assets/baseline/ and allows the optional
        # assets/site.css (baseline README); tools/check_draft.py holds its grammar.
        staged = d / "draft"
        rc, text = run("--base", "/draft/", "--out", str(staged))
        if rc != 0:
            failures.append(f"a staged build into a scratch folder failed: {text!r}")
        # A staged build carries no release archive: downloads/ is a stray there.
        sized(staged / "downloads" / "secureconfig-1.0.1234.zip", 22)
        rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
        if (rc != 1
                or f"{named(staged, 'downloads/secureconfig-1.0.1234.zip')} is neither" not in text):
            failures.append(f"staged --check accepted a release archive in downloads/: {text!r}")
        shutil.rmtree(staged / "downloads")
        (staged / "assets").mkdir()
        (staged / "assets" / "live.css").write_text("p{}", encoding="utf-8")
        rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
        if rc != 1 or f"{named(staged, 'assets/live.css')} is neither a page this" not in text:
            failures.append(f"staged --check missed a stray file outside assets/baseline/: {text!r}")
        (staged / "assets" / "live.css").unlink()
        (staged / "assets" / "baseline").mkdir()
        (staged / "assets" / "baseline" / "baseline.css").write_text("p{}", encoding="utf-8")
        (staged / "assets" / "site.css").write_text(".statement { --sw: 13.9; }\n", encoding="utf-8")
        rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
        if rc != 0:
            failures.append(f"staged --check refused assets/baseline/ or site.css, which are "
                            f"allowed: {text!r}")
        (staged / "assets" / "other.css").write_text("p{}", encoding="utf-8")
        rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
        if rc != 1 or f"{named(staged, 'assets/other.css')} is neither" not in text:
            failures.append(f"staged --check accepted assets/other.css beside site.css: {text!r}")
        (staged / "assets" / "other.css").unlink()
        # A staged --check admits no file under images/: the former staged card exception is
        # gone, so the card, its Teams-crop view, any other image and a card that is a link are
        # each refused at /draft/.
        (staged / "images").mkdir()
        for stray in ("images/secureconfig-card.png", "images/secureconfig-card-teams.png",
                      "images/other.png", "images/secureconfig-card.PNG",
                      "images/secureconfig-card-linkedin.png", "images/sub/secureconfig-card.png"):
            (staged / stray).parent.mkdir(parents=True, exist_ok=True)
            (staged / stray).write_bytes(b"\x89PNG\r\n\x1a\n")
            rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
            if rc != 1 or f"{named(staged, stray)} is neither a page this" not in text:
                failures.append(f"staged --check accepted a stray {stray}: {text!r}")
            (staged / stray).unlink()
        # A card name that is a symbolic link to an existing file (the staged home page) is refused
        # too. --check has no link detection under images/: it refuses any file there at /draft/,
        # so this case shows only that a link is not admitted as an exception to that rule.
        teams = staged / "images" / "secureconfig-card-teams.png"
        os.symlink(os.path.join("..", "index.html"), teams)
        if not teams.is_file():
            failures.append(f"the card link case does not name an existing file: {teams}")
        rc, text = run("--check", "--base", "/draft/", "--out", str(staged))
        if rc != 1 or f"{named(staged, 'images/secureconfig-card-teams.png')} is neither" not in text:
            failures.append(f"staged --check accepted a file under images/ reached through a "
                            f"symbolic link: {text!r}")
        teams.unlink()
        # At the root the crop view is not a published file, so it is refused there.
        root_out = d / "root-card"
        rc, text = run("--out", str(root_out))
        if rc != 0:
            failures.append(f"a root build into a scratch folder failed: {text!r}")
        (root_out / "images").mkdir(exist_ok=True)
        (root_out / "images" / "secureconfig-card-teams.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        rc, text = run("--check", "--out", str(root_out))
        if rc != 1 or f"{named(root_out, 'images/secureconfig-card-teams.png')} is neither" not in text:
            failures.append(f"--check at the root accepted the staged crop view: {text!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)

    rc, text = run("--base", "draft")
    if rc != 2 or "must start and end with /" not in text:
        failures.append(f"a base path without slashes was accepted: {text!r}")
    more, downloads = download_cases()
    failures += more
    failures += content_cases()
    more, schema = schema_cases()
    failures += more
    failures += name_cases()
    failures += older_summary_cases()
    more, out_count = out_cases()
    failures += more
    failures += template_cases(builder, pages)
    failures += download_page_cases(builder, pages)
    failures += quality_matrix_cases(pages)
    failures += staged_tree_cases()

    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {len(plants)} planted refusals and a description using the word on, the base "
          f"path at / and /draft/ with no /draft/ page at the root, the root's indexability, link "
          f"previews at their full values and canonicals, none on a staged build, the light and dark "
          f"switch and scheme.js on every page at both bases, the landing page's About line, the "
          f"install commands read from README.md only, with {install_cases} install-section cases "
          f"(4 and 6 blocks, 2 slash commands in 1 block, an @marketplace name in the one-line "
          f"form, a space in an in-session source, mismatched fence "
          f"lengths, an indented fence, the blocks swapped, the shell block edited, an install "
          f"line naming another marketplace, an extra argument, the route moved to this "
          f"repository's marketplace, CRLF "
          f"and CR line endings "
          f"and more), and "
          f"--check on a changed, an extra "
          f".html and .HTM page, a missing page, a root-base published file and strays, a staged "
          f"tree under the root's draft/, and the staged strays, the 2 former staged card files, "
          f"4 other files under images/ and a card name linked to a page refused like any file "
          f"under images/; the advisory at its dated name "
          f"with its summary and reporter details, and its plain-text copy (no markup, the "
          f"page's labels in order, every entry, 6 planted refusals, and --check on its change, "
          f"its absence and a stray .txt beside it); release archives in downloads/ (--check on "
          f"the 2 versioned names, a latest name and a folder at the root"
          f"{', a downloads/ it cannot list (exit 2)' if os.geteuid() != 0 else ''} and a staged "
          f"stray, and {downloads} release archive rule cases, the download_problems() fixtures "
          f"and the exact caps: the 3 names, the 3 latest names, wrong version forms, folders, "
          f"symbolic links{', a FIFO' if hasattr(os, 'mkfifo') else ''}"
          f"{', an unlistable folder' if os.geteuid() != 0 else ''}, an oversized file counted in "
          f"the total, the total cap and the 20 MiB and 200 MiB values)")
    print("  ok    the 2 generated hosted files at the root: admitted when byte-equal to the "
          "generator's output, refused when edited, missing or with no record behind them, and "
          "an unparsable plugin/plugin.json and one nested too deeply to parse each a read error "
          "(exit 2); a site-src/content.json nested too deeply to parse and one that is a JSON "
          "array each a read error")
    print(f"  ok    {schema} site-src/content.json schema cases: every key the pages read, "
          f"removed or of another JSON type, a read error naming it (exit 2 from the script), "
          f"and every key the file holds removed, a read error or a full build")
    print(f"  ok    {len(NAME_CASES)} planted file names that --check prints escaped with ascii(): "
          f"a newline forging an ok line, an ESC and a byte that is not UTF-8, at the root, in a "
          f"staged build and in downloads/")
    print(f"  ok    {out_count} --check runs on an --out folder whose name carries a newline and a "
          f"forged ok line, an ESC and a byte that is not UTF-8, each printing the paths that "
          f"hold the folder escaped")
    print(f"  ok    {len(OLDER_SUMMARY_CASES)} older_summary() refusals, each a SourceError: no "
          f"minimum version, 2 versions, a key in no one-line form, a key in no route and no "
          f"captions")
    if os.geteuid() == 0:
        print("  note  run as root, so the 3 unlistable downloads/ cases were skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
