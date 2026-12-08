#!/usr/bin/env python3
"""Check a release candidate offline before it is published, against the private PR ledger.

A release is a GitHub release on a tag `v1.0.<N>` that names the commit one pull request landed
on `main`, with five assets: `llms-full.txt`, the skill zip, the plugin zip, the release notes
and `SHA256SUMS`. CONTRIBUTING.md's "Releasing" section gives the procedure. This is the
ledger-based checker that PR 4 of the changelog migration lands behind the cutover refusal: the
interval's pull requests come from the committed ledger tools/changelog_prs.tsv, and the notes
come from the strict changelog read by tools/check_changelog_format.py's parse_sections().
Its self-test, tools/test_release.py, runs in tools/run_all_checks.sh.

INPUTS: --repo, --main (resolved once to a full OID), --target (a full commit OID), --tag,
--gates-check-run (a numeric run ID, recorded and not verified), --dir and --build, and the
private JSON records --baseline-record, --cutover-record and --cutover-mapping. The records are
read by tools/release_records.py: one strict UTF-8 JSON object without a BOM, with no duplicate,
unknown or missing keys, no null, no nonstandard number, and PR numbers as JSON integer tokens
fully matching [1-9][0-9]*. The legacy --first and --previous options are retired.

GIT READS: every Git call, including the workflow, VERSION and plugin reads, the archive files
and the target worktree, goes through release_records.run_git() with its one hardened
environment; THE GIT WRAPPER in that module's docstring lists it: no inherited GIT_ variable, no
system or user configuration, no replacement objects, no lazy fetch, no protocol, no repository
hooks or file system monitor. Every history, tree and blob read runs in a fresh repository
made for the run (THE FRESH REPOSITORY in that docstring), into which only the pinned commits'
history and the trees and blobs a check reads are copied (ONLY WHAT A CHECK READS IS COPIED in
that docstring), so no grafts file, attributes file, filter, commit-graph or other local state
of the --repo repository applies, and an object no check reads cannot change a result; that
repository is read only for its refs and its shallow state. A failure to create the temporary
repository, such as ENOSPC, exits 2. The zips are built from the target's blobs read by OID,
not with `git archive`, so no attribute file or configuration changes an asset. The target-tree
suite
starts with that same environment, in a worktree of its own fresh repository. A shallow
repository exits 2 in every mode
that reads history, both comparison columns included. A file the checks read at the target that
is confirmably absent, or is not a regular file, is a finding (exit 1); a tree or blob that
cannot be read exits 2. A warning on the tag listing makes the inventory unreadable (exit 2 at
Candidate tag).

INSTALLATION: --build stages the release in a new directory beside --dir and publishes it with
one rename that refuses any existing entry, so --dir is either absent or complete.

ORDERED CHECKS: the checks run in this order, and the first that cannot be evaluated exits 2,
or the first evaluated failure exits 1. Full verification is the invocation without --build.
CLI; Private input locations; Source and target; Candidate tag; Target identity; Last same-day
landing; Workflow and versions; Baseline; Cutover and mapping; Ledger coverage; Squash form
(full verification only); Changelog and notes; Regeneration; Installation (--build only);
Release directory and Target-tree suite (full verification only). Each finding names its check.

THE CUTOVER COMPARISON: --print-git-pr-sets prints column (a), the merged pull requests Git's
first-parent history shows from the boundary (excluded) to the proposed landing (included),
oldest first, one ASCII-escaped JSON string per entry: `#N` or `UNMAPPED <full OID>`, a tab, the
UTC committer date, a tab and the whole subject. It takes --repo, --boundary, --base, --head and
--target. Column (b) is tools/check_changelog_prs.py --print-cutover-pr-sets. The owner compares
the two columns once at cutover; neither column runs a legacy checker.

PUBLISHER CHECKS: --verify-landing --actual <OID> --reviewed <OID> compares the actual cutover
landing with the reviewed one (first parent, tree, recognized PR, UTC date, exact subject bytes,
encoding header, fresh ledger transition and changelog blob), and --compare-baseline-blob
--rewrite <OID> --target <OID> compares the baseline record's blob at the rewrite landing and the
target for the first ledger-based release. Each exits 0, 1 on a finding or 2 when it cannot
read, and the procedure holds publication on 1 or 2.

WHAT IT CANNOT CHECK: anything online. The publisher confirms the last published final tag
against the authoritative inventory, the run ID's successful manual dispatch of the whole suite
on `release-check/<tag>` with the same boundary and target, and the actual cutover landing;
these remain the procedure's steps.

THE DISPATCH TRIGGER: check 1 uses only the standard library, so it reads the workflow with its
own strict line model, written for this check alone. The model is not a YAML parser: it accepts
only the forms listed here and refuses every other form, and check 1 refuses the release for a
file that uses any other form. The model shares no code with tools/check_workflow_pins.py. The
file must be the blob of a regular file at the target (a symlink, a directory, a submodule or a
missing path is refused) and valid UTF-8. CRLF is read as LF; a lone CR, any other C0 or C1
control character but tab and LF, U+2028, U+2029, U+FFFE, U+FFFF and a BOM are refused, and so
are a directive, a `...` marker and every `---` marker but one line that is exactly `---` before
the first structural line; a `---` line with anything else on it, such as a comment, is refused.

Outside a block scalar's content every line is blank, a comment line (any spaces, then `#`), or
a structural line: optional sequence-entry dashes (`- `), then either a key and its value or, after
a dash, a value alone. A key is plain, `[A-Za-z0-9_][A-Za-z0-9_.-]*` followed by `:` and a space
or the end of the line, or that shape in single or double quotes, which spaces may separate from
its `:`; from its first character to its `:` a key is at most 1,024 characters. A value is one of:

- empty, or a comment alone;
- a block scalar header: `|` or `>`, optionally with `+` or `-`, then only spaces or one or more
  spaces and a comment;
- a single-quoted scalar closed on its line, or a double-quoted scalar closed on its line that
  holds no backslash;
- the flow mapping `{}`;
- a flow sequence on one line: `[`, one or more entries separated by a comma and one space, then
  `]`, where each entry is a letter, digit or `_` followed by any number of letters, digits and
  `_ . / -`;
- a plain scalar, which is the text before the first ` #` without its trailing spaces: it does
  not start with one of & * ! ? % @ , ] } or a backquote, nor with `-` or `:` followed by a space
  or the end of the line, and it holds no `: ` and no `#` and does not end in `:`.

After a quoted scalar, `{}` or a flow sequence only spaces may follow, or one or more spaces and a
comment; after a plain scalar a comment starts at ` #`. Every other form is refused, among them a
tab, an anchor (&), an alias (*), a tag (!), an explicit key (?), every other flow collection, a
block scalar header with an indentation indicator, a quoted key of another shape and a line that
is neither a key nor a sequence entry.

Indentation is tracked across the whole file as block structure. Each structural line must
start at the column of a block mapping or block sequence still open, and must be a key in a
mapping or a dash in a sequence. A structural line may start deeper than the open collections
only when the structural line before it opened a block: a key with no value, whose block may also be a
sequence at the key's own column, or a dash with no value. A key after a dash opens a mapping at
its own column. So a dedent to a column no open collection uses, a plain scalar continuing onto
a more indented line, a key among a sequence's entries and a dash among a mapping's keys are
refused. A block scalar's content runs from the first non-blank line after its header, which
must be more indented than the key or dash that opened it, to the next non-blank line less
indented than that; a line between those two indentations is refused, and so is a blank line
before the content that holds more spaces than the content's indentation. Keys repeated in one
mapping are not checked, except as below.

Within those forms check 1 accepts exactly one trigger form: one plain top-level key `on:` at
column 0 with no value on its line (a comment may follow), whose block mapping has the plain key
`workflow_dispatch:` directly under it, either with the value `{}` or with no value on its line,
and then nothing beneath it or a more indented block mapping whose only key is the plain
`inputs:`, which has no value on its line and a more indented block mapping beneath it; what
that mapping holds is read only against the forms above. It refuses everything else:
no file; no top-level `on:`; a second one; `on:` quoted or in another case; `on:` as a plain or
quoted string, a flow sequence or mapping, a block scalar or a block sequence, or with nothing
beneath it; a document whose top level is not a block mapping at column 0; a dash among the keys
directly under `on:`; `workflow_dispatch` quoted, in another case, repeated, or with any other
value, including a block sequence beneath it; a key beneath `workflow_dispatch:` other than one
plain `inputs:`; `inputs:` with a value on its line, with nothing beneath it or holding a block
sequence; and `workflow_dispatch` that appears only as a key nested deeper or outside
`on:`, or only in a comment or a scalar. A refusal names the reason, and the line where there is
one.

Exit 0 is a pass, 1 a finding, and 2 a candidate that could not be checked.
"""
import argparse
import contextlib
import ctypes
import errno
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _archives import (ARCHIVES, LATEST_SUFFIX, SOURCE, VERSION_SHAPE,  # noqa: E402
                       ArchiveError, archive_name, build_all)
from check_changelog_format import ChangelogFormatError, parse_sections  # noqa: E402
from check_changelog_prs import (committed_ledger, ledger_blob_at,  # noqa: E402
                                 local_final_tags, merged_number, transition_findings)
import release_records as rr  # noqa: E402

REPOSITORY = "https://github.com/jposluns/secureconfig"
CHANGELOG = "CHANGELOG.md"
SUITE = "tools/run_all_checks.sh"
SUITE_PASS = "All gates passed."
# The SKIPs a release accepts. .claude/settings.json is untracked, so every checkout, including
# CI's, prints the first, and CLAUDE.md records those hooks as inert here (backlog row 3.6).
ALLOWED_SKIPS = ("  SKIP  .claude/settings.json absent; AIQT hooks are not activated",)
# The second is the suite's advisory Python comparison, in its exact wording: CI's pinned Python
# is covered by the online `gates` check on the target, which the procedure records.
PYTHON_SKIP = re.compile(r"  SKIP  python3 ([0-9]+\.[0-9]+\.[0-9]+) differs from CI's pinned "
                         r"PYTHON_VERSION ([0-9]+\.[0-9]+\.[0-9]+); html\.parser behaviour may "
                         r"differ, so a local green predicts CI less well")
# tools/check_shell_blocks.py's pass line, which names the shellcheck version that ran. A
# passing suite always prints it, since a missing shellcheck prints a SKIP instead.
SHELL_PASS = re.compile(r"  ok    [0-9]+ bash blocks in [0-9]+ guides parse and pass "
                        r"shellcheck (\S+) at \S.*")
# VERSION_SHAPE, imported above, is the zip names' version shape, so check 2 refuses (exit 1) any
# VERSION that names() could not turn into zip names.
TAG_SHAPE = re.compile(r"v1\.0\.([0-9]+)")
FULL_ID = re.compile(r"[0-9a-f]{40}")
RUN_ID = re.compile(r"[0-9]+")
WORKFLOW = ".github/workflows/checks.yml"
DISPATCH = "workflow_dispatch"
INPUTS = "inputs"
REGULAR_MODES = ("100644", "100755")
# The pieces of check 1's strict line model; THE DISPATCH TRIGGER in the docstring lists its
# forms.
PLAIN_KEY = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
# The most characters a key may span, from its first character to its `:`.
KEY_LIMIT = 1024
BLOCK_HEADER = re.compile(r"[|>][+-]?(?: *| +#.*)")
# The one flow sequence form read: on one line, `[`, plain names separated by `, `, then `]`.
FLOW_ENTRY = r"[A-Za-z0-9_][A-Za-z0-9_./-]*"
FLOW_SEQUENCE = re.compile(rf"\[{FLOW_ENTRY}(?:, {FLOW_ENTRY})*\]")
# The one flow mapping read.
FLOW_MAPPING = "{}"
# Characters one YAML version reads as a line break and another does not (NEL, LS, PS), a BOM,
# the C0 and C1 controls other than tab and LF, and the noncharacters U+FFFE and U+FFFF; a CR
# left once CRLF is read as LF is one. Written with escapes and chr() so this source file stays
# plain ASCII.
UNREAD_CHARS = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f" + chr(0x2028) + chr(0x2029)
                          + chr(0xFEFF) + chr(0xFFFE) + chr(0xFFFF) + "]")


class CannotCheck(Exception):
    """A release step could not be completed, so the candidate was not checked."""


class OutsideModel(Exception):
    """A workflow line in a form check 1's line model does not list; the message says why."""


def at_target(root, target, path):
    """The bytes of the regular file at path in the target's tree, read by full blob OID
    through the hardened Git wrapper. rr.Absent (a finding) on confirmed absence, rr.Finding
    for a symlink, directory or submodule, rr.Unavailable when the tree or blob cannot be
    read."""
    mode, kind, oid = rr.blob_entry(root, target, path)
    if kind != "blob" or mode not in REGULAR_MODES:
        raise rr.Finding(f"{path} at the target is a {kind} at mode {mode}, not a regular file")
    return rr.git(root, "cat-file", "blob", oid)


def names(tag):
    """The asset names, in SHA256SUMS order: `llms-full.txt`, each zip ARCHIVES lists, the notes
    and `SHA256SUMS`. archive_name() refuses a latest zip name first; the check below refuses a
    latest name among them again, in case a later name does not come from it."""
    try:
        zips = tuple(archive_name(kind, tag[1:]) for kind in ARCHIVES)
    except ArchiveError as exc:
        raise CannotCheck(f"the release's zip names cannot be formed: {exc}") from exc
    found = ("llms-full.txt", *zips, f"RELEASE-NOTES-{tag}.md", "SHA256SUMS")
    latest = [name for name in found if name.endswith(LATEST_SUFFIX)]
    if latest:
        raise CannotCheck(f"{', '.join(latest)} would be a release asset, but a latest link is a "
                          "302 redirect with no bytes of its own, so SHA256SUMS lists only "
                          "versioned files")
    return found


def tree_stream(root, target):
    """The tar stream of the target's `plugin/` that build_all() reads, made from
    rr.tree_blobs(): each file's exact blob bytes, mode 0644 or 0755 from Git's mode, a
    symbolic link as a link and a submodule as a directory, as `git archive` writes them. Unlike
    `git archive` it reads no attribute (export-ignore, export-subst, eol, filter), so neither
    $GIT_DIR/info/attributes nor any configuration can change an asset."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for path, mode, data in rr.tree_blobs(root, target, SOURCE):
            entry = tarfile.TarInfo(path)
            if mode in REGULAR_MODES:
                entry.mode = 0o755 if mode == "100755" else 0o644
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
                continue
            if mode == "120000":
                entry.type, entry.linkname = tarfile.SYMTYPE, data.decode("utf-8", "replace")
            elif mode == "160000":
                entry.type, entry.mode = tarfile.DIRTYPE, 0o755
            else:
                raise ArchiveError(f"{path} at the target has the Git mode {mode}")
            tar.addfile(entry)
    return stream.getvalue()


def archives(root, target, tag):
    """[(name, bytes)] for each zip ARCHIVES lists, from the target's `plugin/` read blob by
    blob through the hardened Git wrapper. ArchiveError when a zip cannot be built."""
    return build_all(tree_stream(root, target), tag[1:])


def sums(files):
    return "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                   for name, data in files).encode("ascii")


def indent(line):
    return len(line) - len(line.lstrip(" "))


def shape(kind, text):
    """How a non-empty value is written, for a message."""
    if kind == "block":
        return "a block scalar"
    what = {"plain": "a plain string", "quoted": "a quoted string"}.get(kind)
    if what is None:
        what = "a flow sequence" if text.startswith("[") else "a flow mapping"
    return f"{what}, {text!r}"


def outside(n, why):
    """A refusal of line n as a form check 1's line model does not list."""
    return f"line {n} is outside the forms this check reads ({why})"


def quote_end(s, i):
    """Index of the quote closing the scalar that opens at s[i], or None if the line ends first.

    A backslash in a double-quoted scalar is refused, so no escape is ever read.
    """
    q, j = s[i], i + 1
    while j < len(s):
        if q == '"' and s[j] == "\\":
            raise OutsideModel("a backslash in a double-quoted scalar, which this check does not "
                               "read")
        if s[j] == q:
            if q == "'" and j + 1 < len(s) and s[j + 1] == "'":
                j += 2
                continue
            return j
        j += 1
    return None


def after_node(rest, what):
    """Refuse anything but spaces and a comment after a closed quoted scalar or collection."""
    stripped = rest.lstrip(" ")
    if stripped and not (stripped.startswith("#") and len(stripped) < len(rest)):
        raise OutsideModel(f"text follows {what} on the same line")


def node(s):
    """(kind, text) for the value s, leading spaces removed; kind is empty, block, quoted,
    flow or plain."""
    if not s or s.startswith("#"):
        return "empty", ""
    ch = s[0]
    if ch == "&":
        raise OutsideModel("an anchor (&), which lets one node stand in for another elsewhere "
                           "in the file")
    if ch == "*":
        raise OutsideModel("an alias (*), which repeats a node defined elsewhere in the file")
    if ch == "!":
        raise OutsideModel("a tag (!), which changes how a node is read")
    if ch in "?%@`,]}" or (ch in "-:" and s[1:2] in ("", " ")):
        raise OutsideModel(f"a value starting with {ch!r}, which this check does not read as a "
                           "plain scalar")
    if ch in "|>":
        if not BLOCK_HEADER.fullmatch(s):
            raise OutsideModel("a block scalar header with an indentation indicator or other "
                               "text; only |, > and their + or - forms are read")
        return "block", ""
    if ch in "\"'":
        j = quote_end(s, 0)
        if j is None:
            raise OutsideModel("a quoted scalar that runs past the end of its line")
        after_node(s[j + 1:], "a quoted scalar")
        return "quoted", s[: j + 1]
    if ch in "[{":
        flow = FLOW_SEQUENCE.match(s)
        j = flow.end() if flow else len(FLOW_MAPPING) if s.startswith(FLOW_MAPPING) else None
        if j is None:
            raise OutsideModel("a flow collection other than {} or a one-line [a, b] list of "
                               "names made of letters, digits and _ . / -, which this check does "
                               "not read")
        after_node(s[j:], "a flow collection")
        return "flow", s[:j]
    comment = s.find(" #")
    text = (s if comment < 0 else s[:comment]).rstrip(" ")
    if ": " in text or text.endswith(":"):
        raise OutsideModel("a plain scalar holding ': ' or ending in ':', which is a nested "
                           "mapping or an error")
    if "#" in text:
        raise OutsideModel("a '#' in a plain scalar with no space before it, which this check "
                           "does not read")
    return "plain", text


def read_line(line):
    """Split one line outside a block scalar's content: None for a blank or comment line, else
    its sequence-entry dashes' columns, the column after them, its key, and its value."""
    if "\t" in line:
        raise OutsideModel("a tab, which this check reads only inside a block scalar's content")
    body = line.lstrip(" ")
    if not body or body.startswith("#"):
        return None
    col, dashes = len(line) - len(body), []
    while body == "-" or body.startswith("- "):
        dashes.append(col)
        rest = body[1:].lstrip(" ")
        col += len(body) - len(rest)
        body = rest
    key = written = None
    quoted = False
    span = 0
    if body.startswith(("'", '"')):
        j = quote_end(body, 0)
        after = body[j + 1:] if j is not None else ""
        if j is not None and re.match(r" *:(?: |$)", after):
            if not PLAIN_KEY.fullmatch(body[1:j]):
                raise OutsideModel("a quoted key that is not a plain name, which this check "
                                   "cannot compare with the keys it reads")
            key, written, quoted = body[1:j], body[: j + 1], True
            span = j + 1 + after.index(":")
            body = after.lstrip(" ")[1:]
    else:
        match = PLAIN_KEY.match(body)
        if match and re.match(r":(?: |$)", body[match.end():]):
            key = written = match.group()
            span = match.end()
            body = body[match.end() + 1:]
    if span > KEY_LIMIT:
        raise OutsideModel(f"a key spanning {span} characters before its ':', more than the "
                           f"{KEY_LIMIT:,} this check reads")
    if key is None and not dashes:
        raise OutsideModel("a line that is neither a key nor a sequence entry, which is how a "
                           "multi-line plain scalar continues")
    kind, text = node(body.lstrip(" "))
    return {"dashes": dashes, "col": col, "key": key, "written": written, "quoted": quoted,
            "kind": kind, "text": text}


def block_end(lines, i, parent):
    """(the index after a block scalar's content, None), or (None, why it is refused).

    The header is on line i - 1, and parent is the column of the key or dash that opened it.
    """
    j, widest = i, 0
    while j < len(lines) and not lines[j].strip(" "):
        widest = max(widest, len(lines[j]))
        j += 1
    if j == len(lines):
        return j, None
    content = indent(lines[j])
    if content <= parent:
        return j, None
    if widest > content:
        blank = next(k for k in range(i, j) if len(lines[k]) > content)
        return None, outside(blank + 1, "a blank line at the start of a block scalar holding "
                             "more spaces than the block's first line of content")
    while j < len(lines):
        if lines[j].strip(" "):
            column = indent(lines[j])
            if column < content:
                if column > parent:
                    return None, outside(j + 1, "a line less indented than its block scalar's "
                                         "content but more than the key or dash that opened it")
                return j, None
        j += 1
    return j, None


def dispatch_problem(text):
    """None when the workflow text has the trigger in the accepted form, else why it does not.

    See THE DISPATCH TRIGGER in the module docstring for the forms read and the trigger forms
    accepted.
    """
    text = text.replace("\r\n", "\n")
    bad = UNREAD_CHARS.search(text)
    if bad:
        return (f"line {text[:bad.start()].count(chr(10)) + 1} has the character "
                f"U+{ord(bad.group()):04X}, which is outside the forms this check reads")
    lines = text.split("\n")
    # Each open block collection: (column, "map" or "seq", whether it is a sequence at its
    # parent key's own column, role). The role is "top" for the document's mapping, "on" for
    # the mapping under the top-level `on:`, "dispatch" for the one under its
    # `workflow_dispatch:`, "inputs" for the one under that mapping's `inputs:`, and None for
    # any other.
    stack = [(0, "map", False, "top")]
    # The line before, when it ended with no value: (its key's or last dash's column, whether
    # that was a key, the role a block collection beneath it takes).
    pending = None
    i, seen, top_seen = 0, False, False
    on_line = child = found = inputs = elsewhere = None
    while i < len(lines):
        line, n = lines[i], i + 1
        body = line.strip(" ")
        if body.startswith("%") or body in ("---", "...") or body.startswith(("--- ", "... ")):
            if line == "---" and not seen:
                seen = True
                i += 1
                continue
            return (f"line {n}: a YAML directive or document marker; this check reads one "
                    "document with at most a leading ---")
        try:
            parsed = read_line(line)
        except OutsideModel as exc:
            return outside(n, exc)
        if parsed is None:
            i += 1
            continue
        seen = True
        dashes, key, kind = parsed["dashes"], parsed["key"], parsed["kind"]
        col = dashes[0] if dashes else parsed["col"]
        if not top_seen and col > 0:
            return f"line {n}: the document's top level is not a block mapping at column 0"
        held, pending = pending, None
        if held and (col > held[0] or (col == held[0] and dashes and held[1])):
            # This line opens the block collection that is the value of the line before.
            if held[2] == "on":
                if dashes:
                    return (f"line {n}: the top-level `on:` holds a block sequence, not a block "
                            "mapping")
                child = col
            if held[2] == "dispatch" and dashes:
                return f"line {n}: `workflow_dispatch:` holds a block sequence"
            if held[2] == "inputs" and dashes:
                return f"line {n}: `inputs:` under `workflow_dispatch:` holds a block sequence"
            stack.append((col, "seq" if dashes else "map", col == held[0], held[2]))
        else:
            if held and held[2] == "on":
                return f"line {on_line}: the top-level `on:` has nothing beneath it"
            left = []
            while stack[-1][0] > col or (stack[-1][2] and stack[-1][0] == col and not dashes):
                left.append(stack.pop())
            at, collection, _, role = stack[-1]
            if at < col and not left:
                return (f"line {n}: a scalar from an earlier line continues onto this more "
                        "indented line, which is outside the forms this check reads")
            if at < col:
                if any(entry[3] == "on" for entry in left):
                    return (f"line {n} is less indented than the first key under `on:`, at "
                            f"column {child + 1}")
                return outside(n, f"its indentation, column {col + 1}, is not that of any block "
                               "mapping or sequence still open there")
            if collection == "map" and dashes:
                if role == "top":
                    return f"line {n}: the document's top level is not a block mapping"
                if role == "on":
                    return f"line {n}: a sequence entry among the keys of the top-level `on:`"
                return outside(n, "a sequence entry among the keys of a block mapping")
            if collection == "seq" and not dashes:
                return outside(n, "a key among the entries of a block sequence")
            if held and held[2] == "inputs":
                return (f"line {inputs}: `inputs:` under `workflow_dispatch:` has nothing "
                        "beneath it")
        owner = None if dashes else stack[-1][3]
        for column in dashes[1:]:
            stack.append((column, "seq", False, None))
        if dashes and key is not None:
            stack.append((parsed["col"], "map", False, None))
        role = None
        if key is not None and owner == "top":
            top_seen = True
            if key.lower() == DISPATCH and elsewhere is None:
                elsewhere = n
            if key.lower() == "on" and (parsed["quoted"] or key != "on"):
                return (f"line {n}: the top-level key is written {parsed['written']!r}; only the "
                        "plain key `on` is read")
            if key == "on":
                if on_line is not None:
                    return (f"line {n}: a second top-level `on:` key; the first is at line "
                            f"{on_line}")
                on_line = n
                if kind != "empty":
                    return (f"line {n}: the top-level `on:` is {shape(kind, parsed['text'])}, "
                            "not a block mapping")
                role = "on"
        elif key is not None and owner == "on":
            if key.lower() == DISPATCH and (parsed["quoted"] or key != DISPATCH):
                return (f"line {n}: the key under `on:` is written {parsed['written']!r}; only "
                        "the plain key `workflow_dispatch` is read")
            if key == DISPATCH:
                if found is not None:
                    return (f"line {n}: a second `workflow_dispatch:` under `on:`; the first is "
                            f"at line {found}")
                if kind == "flow" and parsed["text"] == "{}":
                    found = n
                elif kind == "empty":
                    found, role = n, "dispatch"
                else:
                    return (f"line {n}: `workflow_dispatch:` under `on:` is "
                            f"{shape(kind, parsed['text'])}; only no value, a block mapping "
                            "beneath it or `{}` is read")
        elif key is not None and owner == "dispatch":
            if parsed["quoted"] or key != INPUTS:
                return (f"line {n}: the key under `workflow_dispatch:` is written "
                        f"{parsed['written']!r}; only the plain key `inputs` is read there")
            if inputs is not None:
                return (f"line {n}: a second `inputs:` under `workflow_dispatch:`; the first is "
                        f"at line {inputs}")
            inputs = n
            if kind != "empty":
                return (f"line {n}: `inputs:` under `workflow_dispatch:` is "
                        f"{shape(kind, parsed['text'])}; only a block mapping beneath it is read")
            role = "inputs"
        elif key is not None and key.lower() == DISPATCH and elsewhere is None:
            elsewhere = n
        if kind == "empty":
            pending = (parsed["col"], True, role) if key is not None else (dashes[-1], False, None)
        elif kind == "block":
            i, problem = block_end(lines, i + 1, parsed["col"] if key is not None else dashes[-1])
            if problem:
                return problem
            continue
        i += 1
    if pending and pending[2] == "inputs":
        return f"line {inputs}: `inputs:` under `workflow_dispatch:` has nothing beneath it"
    if on_line is None:
        return "there is no top-level `on:` key"
    if child is None:
        return f"line {on_line}: the top-level `on:` has nothing beneath it"
    if found is not None:
        return None
    if elsewhere is not None:
        return (f"`workflow_dispatch` is a key only at line {elsewhere}, which is not directly "
                "under the top-level `on:`")
    word = next((k + 1 for k, line in enumerate(lines) if DISPATCH in line.lower()), None)
    if word is not None:
        return (f"`workflow_dispatch` appears only in a comment or a scalar, first at line "
                f"{word}, not as a key directly under the top-level `on:`")
    return "the top-level `on:` has no `workflow_dispatch` key"


def dispatch_findings(root, target):
    """Check 1's finding when the target's workflow lacks the trigger every release dispatches."""
    rr.materialize(root, target, WORKFLOW)
    listed = rr.git(root, "ls-tree", "-z", target, "--", WORKFLOW)
    entry = listed.split(b"\0")[0].decode("utf-8", "replace")
    meta, _, path = entry.partition("\t")
    fields = meta.split()
    if path != WORKFLOW or len(fields) != 3:
        problem = "it does not exist"
    elif fields[1] != "blob" or fields[0] not in REGULAR_MODES:
        problem = f"it is not a regular file (mode {fields[0]}, {fields[1]})"
    else:
        try:
            problem = dispatch_problem(rr.git(root, "cat-file", "blob", fields[2]).decode("utf-8"))
        except UnicodeError:
            problem = "it is not valid UTF-8"
    if problem is None:
        return []
    return [f"{WORKFLOW} at the target: {problem}; a release needs the plain "
            "`workflow_dispatch:` key directly under the file's top-level `on:` block mapping, "
            "as at the merge of #1194 and later"]


class Stop(Exception):
    """The first check that cannot be evaluated (code 2) or fails (code 1)."""

    def __init__(self, code, check, message):
        super().__init__(f"{check}: {message}")
        self.code, self.check = code, check


@contextlib.contextmanager
def at(check):
    """Map the shared errors raised inside one ordered check to its exit."""
    try:
        yield
    except Stop:
        raise
    except (rr.Unavailable, CannotCheck) as exc:
        raise Stop(2, check, str(exc)) from None
    except rr.Finding as exc:
        raise Stop(1, check, str(exc)) from None


EMPTY_NOTES = "No dated changelog lines qualify for this release.\n"


# Column (a) of the cutover comparison.

def git_pr_sets(caller, boundary, base, head, target):
    """Column (a)'s JSON string lines. rr.Unavailable for an unreadable object, a failed Git
    call, invalid pins or a committer date outside years 0001 to 9999; rr.Finding for a
    malformed required subject. Nothing is printed until every row is read. A shallow
    repository is refused, since the comparison needs a full checkout. Every read after that
    is in a fresh repository holding only the pins' objects."""
    rr.require_full_history(caller)
    with rr.FreshRepository() as fresh:
        return git_pr_rows(fresh.fetch(caller, [boundary, base, head, target]), boundary, base,
                           head, target)


def git_pr_rows(root, boundary, base, head, target):
    """Column (a)'s rows from root, the fresh repository."""
    for what, oid in (("--boundary", boundary), ("--base", base), ("--head", head),
                      ("--target", target)):
        rr.require_commit(root, oid, what)
    if rr.tree_of(root, target) != rr.tree_of(root, head):
        raise rr.Unavailable(f"the tree of the proposed landing {target} differs from the tree "
                             f"of the ready head {head}")
    parents, _, _ = rr.commit_fields(root, target)
    if not parents or parents[0] != base:
        raise rr.Unavailable(f"--base {base} is not the first parent of --target {target}")
    if boundary not in rr.first_parent_chain(root, target)[:-1]:
        raise rr.Unavailable(f"--boundary {boundary} is not a strict first-parent predecessor "
                             f"of --target {target}")
    rows = []
    for oid in rr.interval(root, boundary, target):
        parents, seconds, raw = rr.commit_fields(root, oid)
        date = rr.utc_date(seconds)
        if date is None:
            raise rr.Unavailable(f"committer timestamp outside YYYY-MM-DD range: {oid} {seconds}")
        subject = rr.decode_subject(oid, raw)
        pr = rr.recognized_pr(subject)
        if pr is not None:
            first = f"#{pr}"
        elif len(parents) > 1:
            first = f"UNMAPPED {oid}"
        else:
            continue
        rows.append(json.dumps(f"{first}\t{date}\t{subject}", ensure_ascii=True))
    return rows


def print_git_pr_sets(argv):
    parser = argparse.ArgumentParser(prog="check_release.py --print-git-pr-sets")
    parser.add_argument("--print-git-pr-sets", action="store_true", required=True)
    for name in ("--boundary", "--base", "--head", "--target"):
        parser.add_argument(name, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    try:
        rows = git_pr_sets(args.repo.resolve(), args.boundary, args.base, args.head, args.target)
    except rr.Unavailable as exc:
        print(f"  FAIL  column (a) not computed: {exc}", file=sys.stderr)
        return 2
    except rr.Finding as exc:
        print(f"  FAIL  column (a) not computed: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write("".join(row + "\n" for row in rows))
    return 0


# Publisher checks at the checker's boundary: the actual cutover landing against the reviewed
# landing, and the first ledger-based release's baseline record blob.

def encoding_header(root, oid):
    """The commit's raw `encoding` header value, or None when it has none."""
    head = rr.git(root, "cat-file", "commit", oid).split(b"\n\n", 1)[0]
    for line in head.split(b"\n"):
        if line.startswith(b"encoding "):
            return line[len(b"encoding "):]
    return None


def landing_findings(root, actual, reviewed):
    """Findings, in order, where the actual landing differs from the reviewed landing in first
    parent, tree, recognized PR, UTC committer date, exact subject bytes, encoding header, the
    fresh single-PR ledger transition or the strict changelog change."""
    for what, oid in (("--actual", actual), ("--reviewed", reviewed)):
        rr.require_commit(root, oid, what)
    a_parents, a_seconds, a_raw = rr.commit_fields(root, actual)
    r_parents, r_seconds, r_raw = rr.commit_fields(root, reviewed)
    findings = []
    if a_parents[:1] != r_parents[:1]:
        findings.append("the first parent differs from the reviewed landing")
    if rr.tree_of(root, actual) != rr.tree_of(root, reviewed):
        findings.append("the tree differs from the approved tree")
    a_subject = rr.decode_subject(actual, a_raw)
    pr = rr.recognized_pr(a_subject)
    if pr is None or pr != rr.recognized_pr(rr.decode_subject(reviewed, r_raw)):
        findings.append("the recognized pull request differs from the reviewed landing")
    if rr.utc_date(a_seconds) != rr.utc_date(r_seconds):
        findings.append("the UTC committer date differs from the reviewed landing")
    # The exact bytes in each commit object, not Git's %s, which strips trailing spaces,
    # joins a multi-line subject and re-encodes it.
    if rr.raw_subject(root, actual) != rr.raw_subject(root, reviewed):
        findings.append("the subject bytes differ from the reviewed landing")
    if encoding_header(root, actual) != encoding_header(root, reviewed):
        findings.append("the commit encoding header differs from the reviewed landing")
    if a_parents and pr is not None:
        problems = transition_findings(committed_ledger(root, a_parents[0]),
                                       committed_ledger(root, actual), pr)
        if problems:
            findings.append(f"the ledger transition is not fresh for #{pr}: {problems[0]}")
    cache = {}
    if changelog_at(root, actual, cache)[0] != changelog_at(root, reviewed, cache)[0]:
        findings.append("the changelog blob differs from the reviewed landing")
    return findings


def baseline_blob_findings(root, rewrite, target, path):
    """Findings when the baseline record blob at the rewrite landing and at the target is
    missing or differs; rr.Unavailable when either cannot be read."""
    ids = []
    for what, oid in (("the rewrite landing", rewrite), ("the release target", target)):
        rr.require_commit(root, oid, what)
        try:
            mode, kind, blob_id = rr.blob_entry(root, oid, path)
        except rr.Absent:
            return [f"{path} is missing at {what} {oid}"]
        if kind != "blob":
            return [f"{path} at {what} {oid} is a {kind}, not a blob"]
        rr.git(root, "cat-file", "blob", blob_id)
        ids.append(blob_id)
    if ids[0] != ids[1]:
        return [f"{path} is blob {ids[0]} at the rewrite landing and {ids[1]} at the target"]
    return []


def publisher_check(argv):
    """--verify-landing and --compare-baseline-blob: exit 0, 1 with findings, or 2."""
    parser = argparse.ArgumentParser(prog="check_release.py")
    parser.add_argument("--verify-landing", action="store_true")
    parser.add_argument("--compare-baseline-blob", action="store_true")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--actual")
    parser.add_argument("--reviewed")
    parser.add_argument("--rewrite")
    parser.add_argument("--target")
    parser.add_argument("--path", default="tools/release-baseline.json")
    args = parser.parse_args(argv)
    caller = args.repo.resolve()
    try:
        # Both checks read only the pinned commits' objects, copied into a fresh repository.
        with rr.FreshRepository() as fresh:
            if args.verify_landing:
                root = fresh.fetch(caller, [args.actual, args.reviewed])
                findings = landing_findings(root, args.actual, args.reviewed)
                what = "the actual cutover landing matches the reviewed landing"
            else:
                root = fresh.fetch(caller, [args.rewrite, args.target])
                findings = baseline_blob_findings(root, args.rewrite, args.target, args.path)
                what = f"{args.path} is the same blob at the rewrite landing and the target"
    except rr.Unavailable as exc:
        print(f"  FAIL  cannot check: {exc}; hold publication")
        return 2
    except rr.Finding as exc:
        findings = [str(exc)]
    if findings:
        for finding in findings:
            print(f"  FAIL  {finding}; hold publication")
        return 1
    print(f"  ok    {what}")
    return 0


# The release modes.

def subject_of(root, oid):
    """(parents, UTC date or None, decoded subject) of one commit."""
    parents, seconds, raw = rr.commit_fields(root, oid)
    return parents, rr.utc_date(seconds), rr.decode_subject(oid, raw)


def changelog_at(root, commit, cache):
    """(blob oid, sections) of the strict changelog at commit."""
    if commit not in cache:
        oid, data = rr.regular_blob(root, commit, CHANGELOG)
        try:
            cache[commit] = (oid, parse_sections(data))
        except ChangelogFormatError as exc:
            line, message = exc.diagnostics[0]
            raise rr.Finding(f"{CHANGELOG} at {commit}: line {line}: {message}") from None
    return cache[commit]


def keyed(sections):
    return {(s.date, path): bullet for s in sections for path, bullet in s.bullets}


def render_notes(target_sections, selected):
    parts = []
    for s in target_sections:
        bullets = [bullet for path, bullet in s.bullets if (s.date, path) in selected]
        if bullets:
            parts.append(s.heading + b"".join(bullets))
    return b"\n".join(parts) if parts else EMPTY_NOTES.encode("ascii")


def examine(root, o, full):
    """Run the ordered checks through Regeneration in a fresh repository made for this run;
    return the regenerated release."""
    with rr.FreshRepository() as fresh:
        return examine_in(root, fresh, o, full)


def examine_in(root, fresh, o, full):
    """The ordered checks through Regeneration. root, the caller's repository, is read only for
    its shallow state and its refs (--main, the tag inventory, the candidate tag and the
    recorded tag's peel); every other read is in repo, fresh's copy of --main's history and the
    target's."""
    with at("CLI"):
        if not FULL_ID.fullmatch(o.target):
            raise rr.Unavailable(f"--target {o.target!r} is not a full lowercase commit OID")
        if not RUN_ID.fullmatch(o.gates_check_run):
            raise rr.Unavailable(f"--gates-check-run {o.gates_check_run!r} is not numeric")
        if not TAG_SHAPE.fullmatch(o.tag):
            raise rr.Unavailable(f"--tag {o.tag!r} is not a final tag v1.0.<N>")
    with at("Private input locations"):
        problems = rr.location_findings(
            [("--baseline-record", o.baseline_record), ("--cutover-record", o.cutover_record),
             ("--cutover-mapping", o.cutover_mapping)], root, o.dir)
        if problems:
            raise rr.Finding(problems[0])
    with at("Source and target"):
        rr.require_full_history(root)
        main_oid = rr.git(root, "rev-parse", "--verify", f"{o.main}^{{commit}}").decode().strip()
        repo = fresh.fetch(root, [main_oid, o.target])
        rr.require_commit(repo, o.target, "--target")
        chain = rr.first_parent_chain(repo, main_oid)
        if o.target not in chain:
            raise rr.Finding(f"the target {o.target} is not on the first-parent chain of "
                             f"{o.main} ({main_oid})")
        pos = chain.index(o.target)
    with at("Candidate tag"):
        tags = local_final_tags(root)
        if rr.git_ok(root, "rev-parse", "--verify", "--quiet", f"refs/tags/{o.tag}"):
            raise rr.Finding(f"the candidate tag {o.tag} already exists locally")
    with at("Target identity"):
        _, target_date, subject = subject_of(repo, o.target)
        own = rr.recognized_pr(subject)
        if own is None:
            raise rr.Finding(f"the target subject {subject!r} records no pull request")
        if target_date is None:
            raise rr.Unavailable("the target's committer timestamp is outside YYYY-MM-DD range")
    with at("Last same-day landing"):
        # Read every later committer date, then only the subjects of the commits on the
        # target's date, and decode all of those, oldest first, before any is recognized.
        same_day = [later for later in chain[pos + 1:]
                    if rr.utc_date(rr.committer_seconds(repo, later)) == target_date]
        decoded = [(later, subject_of(repo, later)[2]) for later in same_day]
        for later, later_subject in decoded:
            if rr.recognized_pr(later_subject) is not None:
                raise rr.Finding(f"{later} lands a pull request later on {target_date} UTC, so "
                                 "the target is not the last landing of its date")
    with at("Workflow and versions"):
        problems = dispatch_findings(repo, o.target)
        if problems:
            raise rr.Finding(problems[0])
        version = at_target(repo, o.target, "VERSION").decode("utf-8", "replace").rstrip("\n")
        if not VERSION_SHAPE.fullmatch(version) or o.tag != f"v{version}":
            raise rr.Finding(f"the tag {o.tag} is not `v` plus VERSION {version!r} at the target")
        try:
            manifest = json.loads(at_target(repo, o.target, "plugin/plugin.json"))
            plugin_version = manifest.get("version") if isinstance(manifest, dict) else None
        except ValueError:
            plugin_version = None
        if plugin_version != version:
            raise rr.Finding(f"plugin/plugin.json carries {plugin_version!r}, not {version!r}")
    with at("Baseline"):
        if not tags:
            raise rr.Finding("The first release is out of scope.")
        if o.baseline_record is None:
            raise rr.Finding("--baseline-record is required")
        record = rr.load_record(o.baseline_record, "baseline", "--baseline-record")
        last = record["last_release_tag"]
        if last not in tags:
            raise rr.Finding(f"the recorded tag {last} is not a local final tag")
        highest = max(tags, key=tags.get)
        if tags[highest] != tags[last]:
            raise rr.Finding(f"the recorded tag {last} is not the highest local final tag; "
                             f"{highest} is")
        boundary = rr.git(root, "rev-parse", "--verify",
                          f"refs/tags/{last}^{{commit}}").decode().strip()
        if boundary not in chain[:pos]:
            raise rr.Finding(f"{last} peels to {boundary}, which is not a strict first-parent "
                             "predecessor of the target")
        bpos = chain.index(boundary)
        _, _, boundary_subject = subject_of(repo, boundary)
        covered = int(record["covered_ledger_row"])
        if rr.recognized_pr(boundary_subject) != covered:
            raise rr.Finding(f"covered_ledger_row #{covered} is not the PR recognized in the "
                             f"boundary subject {boundary_subject!r}")
        try:
            boundary_ledger = committed_ledger(repo, boundary)
        except rr.Absent:
            boundary_ledger = None
        if boundary_ledger is not None:
            if covered not in boundary_ledger:
                raise rr.Finding(f"covered_ledger_row #{covered} is not in the ledger at {last}")
            if "seed_index" in record:
                raise rr.Finding("a seed_index is forbidden when the boundary has a ledger")
        elif "seed_index" not in record:
            raise rr.Finding("the boundary has no ledger, so a seed_index is required")
        if tags[last] >= int(TAG_SHAPE.fullmatch(o.tag).group(1)):
            raise rr.Finding(f"the candidate {o.tag} is not numbered above {last}")
    with at("Cutover and mapping"):
        if o.cutover_record is None:
            raise rr.Finding("--cutover-record is required")
        cut = rr.load_record(o.cutover_record, "cutover", "--cutover-record")
        rewrite = cut["rewrite_commit"]
        if rewrite not in chain[:pos + 1]:
            raise rr.Finding(f"rewrite_commit {rewrite} is not on the pinned first-parent chain "
                             "at or before the target")
        rpos = chain.index(rewrite)
        pre = bpos < rpos
        mapping = None
        if pre:
            rparents, _, rsubject = subject_of(repo, rewrite)
            if merged_number(rsubject) != int(cut["rewrite_pr"]):
                raise rr.Finding(f"the rewrite commit subject {rsubject!r} does not record "
                                 f"#{cut['rewrite_pr']}")
            if not rparents:
                raise rr.Finding("the rewrite commit has no first parent")
            after, before = committed_ledger(repo, rewrite), committed_ledger(repo, rparents[0])
            problems = transition_findings(before, after, int(cut["rewrite_pr"]))
            if problems:
                raise rr.Finding(f"the rewrite landing's ledger transition: {problems[0]}")
            if o.cutover_mapping is None:
                raise rr.Finding("a pre-cutover boundary requires --cutover-mapping")
            mapping = rr.load_record(o.cutover_mapping, "mapping", "--cutover-mapping")
            if mapping["rewrite_commit"] != rewrite:
                raise rr.Finding("the mapping's rewrite_commit differs from the cutover record")
            through = set(chain[:rpos + 1])
            for entry in mapping["entries"]:
                for oid in entry["landing_oids"]:
                    if oid not in through:
                        raise rr.Finding(f"mapped landing {oid} is not on the first-parent chain "
                                         "through the cutover")
        else:
            if boundary_ledger is None:
                raise rr.Finding("a boundary at or after cutover requires a committed ledger")
            if o.cutover_mapping is not None:
                raise rr.Finding("--cutover-mapping is refused at or after cutover")
    commits = chain[bpos + 1:pos + 1]
    with at("Ledger coverage"):
        target_ledger = committed_ledger(repo, o.target)
        prs, _ = rr.interval_set(
            repo, boundary_ledger=boundary_ledger, endpoint_ledger=target_ledger,
            seed_index=record.get("seed_index"), interval_commits=commits,
            ledger_at=lambda c: committed_ledger(repo, c),
            blob_oid_at=lambda c: ledger_blob_at(repo, c))
        subjects = [(oid, subject_of(repo, oid)[2]) for oid in commits]
        missing = [f"#{pr} ({oid})" for oid, s in subjects
                   for pr in [rr.recognized_pr(s)]
                   if pr is not None and (pr not in prs or pr not in target_ledger)]
        if missing:
            raise rr.Finding("recognized interval PRs missing from the interval set or the "
                             f"target ledger: {', '.join(missing)}")
    if full:
        with at("Squash form"):
            offenders = rr.squash_offenders(subjects)
            if offenders:
                raise rr.Finding(f"interval subjects without the (#N) suffix: "
                                 f"{', '.join(offenders)}")
    cache = {}
    with at("Changelog and notes"):
        _, target_sections = changelog_at(repo, o.target, cache)
        target_keys = keyed(target_sections)
        if pre:
            cut_oid, cut_sections = changelog_at(repo, rewrite, cache)
            if mapping["changelog_blob"] != cut_oid:
                raise rr.Finding(f"the mapping's changelog_blob is not {cut_oid}, the cutover "
                                 "changelog")
            cut_keys = keyed(cut_sections)
            mapped = {(e["date"], e["path"]): e["landing_oids"] for e in mapping["entries"]}
            if set(mapped) != set(cut_keys):
                raise rr.Finding("the mapping's (date, path) keys differ from the cutover "
                                 "changelog's keys")
            landed = set(chain[bpos + 1:rpos + 1])
            selected = {k for k, oids in mapped.items() if landed.intersection(oids)}
            selected |= {k for k, b in target_keys.items() if cut_keys.get(k) != b}
            selected &= set(target_keys)
        else:
            _, base_sections = changelog_at(repo, boundary, cache)
            base_keys = keyed(base_sections)
            selected = {k for k, b in target_keys.items() if base_keys.get(k) != b}
        notes_body = render_notes(target_sections, selected)
    with at("Regeneration"):
        return regenerate(repo, o, own, version, last, boundary, sorted(prs), notes_body,
                          target_date)


def regenerate(root, o, own, version, last, boundary, numbers, notes_body, target_date):
    tag, target = o.tag, o.target
    llms, *zip_names, notes_name, sums_name = names(tag)
    changelog_url = f"{REPOSITORY}/blob/{tag}/{CHANGELOG}"
    pr_list = ", ".join(f"#{n}" for n in numbers) or "none"
    notes = (f"# secureconfig {tag} release notes\n\n"
             f"Target commit `{target}`, the landing of pull request #{own} on {target_date} UTC. "
             f"The boundary is {last} at `{boundary}`. The lines below are the guide additions "
             f"and updates `{CHANGELOG}` records for this interval, copied byte for byte.\n\n"
             ).encode("utf-8") + notes_body
    body = (f"secureconfig {tag} is a checksummed snapshot of `main` at `{target}`, the landing "
            f"of pull request #{own}.\n\n"
            f"- Tag `{tag}`. `VERSION` and the plugin version at the target are both "
            f"`{version}`.\n"
            f"- The interval runs from {last} at `{boundary}`, excluded, to the target, "
            f"included, by first-parent commit position.\n"
            f"- Pull requests in the interval from the private ledger ({len(numbers)}): "
            f"{pr_list}.\n"
            f"- `{CHANGELOG}` is the record of guide additions and updates; the "
            f"`{notes_name}` asset holds its qualifying lines, and the file is at {changelog_url}.\n"
            f"- The publisher confirmed online that run {o.gates_check_run} is a successful "
            f"manual dispatch of the whole suite on `release-check/{tag}` with this boundary and "
            f"target; the offline release check records the ID and does not verify it.\n"
            f"- The `{llms}` asset is the committed `site/llms-full.txt` at the target.\n"
            + "".join(f"- The `{name}` asset is {kind.description}.\n"
                      for name, kind in zip(zip_names, ARCHIVES)) +
            f"- `{sums_name}` covers each of the other assets; check a download with "
            f"`sha256sum -c {sums_name}`.\n")
    try:
        first_build = archives(root, target, tag)
        second_build = archives(root, target, tag)
    except ArchiveError as exc:
        raise rr.Unavailable(f"the release's zips cannot be built from the target: {exc}")
    differ = [name for (name, data), (_, again) in zip(first_build, second_build) if data != again]
    if differ:
        raise rr.Unavailable(f"two builds of {', '.join(differ)} differ")
    files = [(llms, at_target(root, target, "site/llms-full.txt")), *first_build,
             (notes_name, notes)]
    files.append((sums_name, sums(files)))
    return {"body": body.encode("utf-8"), "files": files, "prs": numbers,
            "boundary": boundary, "last": last}


# renameat2()'s and renamex_np()'s flag that refuses an existing destination.
RENAME_NOREPLACE = 1
RENAME_EXCL = 4
AT_FDCWD = -100


def rename_noreplace(source, destination):
    """Rename source to destination in one step, refusing any existing destination, an empty
    directory included (plain rename(2) would replace one). FileExistsError when the destination
    exists; NotImplementedError when this system offers no such rename."""
    # The running process's own symbols, the C library's among them, without a library search.
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(destination)
    if hasattr(libc, "renameat2"):
        result = libc.renameat2(AT_FDCWD, src, AT_FDCWD, dst, ctypes.c_uint(RENAME_NOREPLACE))
    elif hasattr(libc, "renamex_np"):
        result = libc.renamex_np(src, dst, ctypes.c_uint(RENAME_EXCL))
    else:
        raise NotImplementedError("no rename that refuses an existing destination")
    if result != 0:
        code = ctypes.get_errno()
        if code in (errno.ENOSYS, errno.EINVAL, errno.ENOTSUP):
            raise NotImplementedError(os.strerror(code))
        raise OSError(code, os.strerror(code), destination)


def write_file(path, data):
    """Write one staged file; the interruption cases replace this to stop an install midway."""
    path.write_bytes(data)


def install(directory, release):
    """Stage the complete release in a new temporary directory beside the destination, then
    publish it with one rename of that whole directory, which refuses an existing destination
    of any kind, so the destination is either absent or complete. On any failure or
    interruption the staging directory is removed and the destination is left as it was."""
    destination = Path(os.path.abspath(directory))
    if os.path.lexists(destination):
        raise rr.Unavailable(f"{directory} already exists; it is left as it is")
    try:
        staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.staging.",
                                        dir=destination.parent))
    except OSError as exc:
        raise rr.Unavailable(f"{directory} cannot be staged beside it: {exc.strerror}") from None
    try:
        try:
            mask = os.umask(0)
            os.umask(mask)
            os.chmod(staging, 0o777 & ~mask)
            (staging / "assets").mkdir()
            for name, data in release["files"]:
                write_file(staging / "assets" / name, data)
            write_file(staging / "body.md", release["body"])
            rename_noreplace(staging, destination)
        except FileExistsError:
            raise rr.Unavailable(f"{directory} already exists; it is left as it is") from None
        except NotImplementedError as exc:
            raise rr.Unavailable(f"{directory} cannot be installed without replacing an existing "
                                 f"entry: {exc}") from None
        except OSError as exc:
            if exc.errno in (errno.ENOTEMPTY, errno.EEXIST, errno.ENOTDIR, errno.EISDIR):
                raise rr.Unavailable(f"{directory} already exists; it is left as it is") from None
            raise rr.Unavailable(f"the release could not be written to {directory}: "
                                 f"{exc.strerror}") from None
    finally:
        if os.path.lexists(staging):
            shutil.rmtree(staging, ignore_errors=True)


def compare(directory, release):
    """Findings for the release directory against the regenerated release."""
    findings = []
    directory = Path(directory)
    body_path = directory / "body.md"
    if not body_path.is_file() or body_path.is_symlink():
        findings.append(f"{body_path} is missing")
    elif body_path.read_bytes() != release["body"]:
        findings.append(f"{body_path} differs from the body regenerated from the target")
    assets = directory / "assets"
    expected = dict(release["files"])
    present = sorted(p.name for p in assets.iterdir()) if assets.is_dir() else []
    if not assets.is_dir():
        findings.append(f"{assets} is missing")
    for name in present:
        if name not in expected:
            findings.append(f"{assets / name} is not a release asset")
    for name, data in release["files"]:
        path = assets / name
        if not path.is_file() or path.is_symlink():
            findings.append(f"{path} is missing or not a regular file")
        elif path.read_bytes() != data:
            findings.append(f"{path} differs from its rebuild from the target")
    sums_name = release["files"][-1][0]
    sums_path = assets / sums_name
    if sums_path.is_file():
        for line in sums_path.read_bytes().decode("ascii", "replace").splitlines():
            digest, _, name = line.partition("  ")
            path = assets / name
            if name not in expected or name == sums_name or not path.is_file():
                findings.append(f"{sums_name} names {name!r}, which is not a release asset here")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                findings.append(f"{sums_name} does not verify {name}")
    return findings


SUITE_FAILED = "One or more gates failed."


def suite(root, target, boundary, timeout=7200):
    """(code, finding, python match, shellcheck) for the target-tree suite run in a detached
    worktree with the boundary and target OIDs in its environment. The worktree belongs to a
    fresh repository made for this run, which holds every object of the target's history
    copied from root (fetch(..., whole=True), since the suite's gates read history and trees
    the release checks do not enumerate), and no ref, grafts file, attributes file, filter,
    hook or other local
    configuration of root's, so neither the checkout nor any Git process of the suite (its
    `git archive` included) reads root's local state. The suite starts with
    rr.git_environment(), the wrapper's own environment, so no inherited GIT_ variable, system
    or user configuration, replacement object, lazy fetch, transport, repository hook or file
    system monitor reaches its Git processes. The fresh repository and its worktree are removed
    afterwards; root gains no worktree."""
    env = rr.git_environment()
    env.update(RELEASE_BOUNDARY=boundary, RELEASE_TARGET=target)
    with rr.FreshRepository() as fresh:
        repo = fresh.fetch(root, [target], whole=True)
        tree = Path(fresh.directory) / "tree"
        rr.git(repo, "worktree", "add", "--detach", "--quiet", str(tree), target)
        try:
            done = subprocess.run(["bash", SUITE], cwd=tree, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors="replace",
                                  timeout=timeout, env=env)
        except (OSError, subprocess.SubprocessError) as exc:
            return 2, f"{SUITE} did not complete in a worktree of the target: {exc}", None, None
    lines = done.stdout.splitlines()
    last = next((line for line in reversed(lines) if line.strip()), "")
    if done.returncode < 0 or last not in (SUITE_PASS, SUITE_FAILED):
        return 2, (f"{SUITE} ended without its summary line (exit {done.returncode}, last line "
                   f"{last[:80]!r})"), None, None
    if last == SUITE_FAILED:
        return 1, f"{SUITE} completed with {SUITE_FAILED!r}", None, None
    python = next((m for m in (PYTHON_SKIP.fullmatch(x.rstrip()) for x in lines) if m), None)
    bad = [x.strip() for x in lines
           if x.startswith("  FAIL  ")
           or (x.startswith("  SKIP  ") and x.rstrip() not in ALLOWED_SKIPS
               and not PYTHON_SKIP.fullmatch(x.rstrip()))]
    shell = next((m for m in (SHELL_PASS.fullmatch(x.rstrip()) for x in lines) if m), None)
    if done.returncode or bad:
        return 1, (f"{SUITE} exited {done.returncode} with {len(bad)} FAIL or SKIP lines: "
                   f"{'; '.join(bad[:5])}"), None, None
    if not shell:
        return 1, f"{SUITE} printed no shell-block pass line naming a shellcheck version", None, None
    return 0, None, python, shell.group(1)


def parse_cli(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--main", default="main", help="the source branch, resolved once")
    parser.add_argument("--target", required=True, help="the full OID of the landing to release")
    parser.add_argument("--tag", required=True, help="the candidate final tag, v plus VERSION")
    parser.add_argument("--gates-check-run", required=True,
                        help="the numeric ID of the manual suite run; recorded, not verified")
    parser.add_argument("--dir", required=True, type=Path, help="the release directory")
    parser.add_argument("--build", action="store_true",
                        help="write the release directory, which must not exist, then stop")
    parser.add_argument("--baseline-record", help="the private baseline record (required)")
    parser.add_argument("--cutover-record", help="the private cutover record (required)")
    parser.add_argument("--cutover-mapping",
                        help="the private cutover mapping, for a pre-cutover boundary only")
    return parser.parse_args(argv)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--print-git-pr-sets" in argv:
        return print_git_pr_sets(argv)
    if "--verify-landing" in argv or "--compare-baseline-blob" in argv:
        return publisher_check(argv)
    o = parse_cli(argv)
    root = o.repo.resolve()
    full = not o.build
    python = shellcheck = None
    try:
        release = examine(root, o, full)
        if o.build:
            with at("Installation"):
                install(o.dir, release)
            print(f"  ok    built {o.tag} at {o.target[:12]} into {o.dir}: "
                  f"{len(release['prs'])} ledger pull requests; run full verification next, "
                  "without --build")
            return 0
        with at("Release directory"):
            findings = compare(o.dir, release)
            if findings:
                raise rr.Finding("; ".join(findings))
        with at("Target-tree suite"):
            code, finding, python, shellcheck = suite(root, o.target, release["boundary"])
            if code == 2:
                raise rr.Unavailable(finding)
            if code == 1:
                raise rr.Finding(finding)
    except Stop as stop:
        print(f"  FAIL  {stop}")
        return stop.code
    except OSError as exc:
        print(f"  FAIL  cannot check the release candidate: {exc}")
        return 2
    runtime = ""
    if python:
        runtime = (f" Local python3 {python.group(1)} differed from CI's pinned PYTHON_VERSION "
                   f"{python.group(2)}.")
    print(f"  ok    {o.tag} at {o.target[:12]}: {len(release['prs'])} ledger pull requests from "
          f"{release['last']}, every recognized interval landing covered; notes, body and assets "
          f"match a rebuild and {SUITE} passed in its worktree with shellcheck {shellcheck}."
          f"{runtime} Run {o.gates_check_run} is recorded, not verified: confirm it, the "
          "published tag inventory and the cutover landing before publishing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
