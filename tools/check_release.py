#!/usr/bin/env python3
"""Check a release candidate offline before it is published.

A release is a GitHub release on a tag `v<X.Y.Z>` that names the squash commit of one pull request
in the project's development environment (a legacy tag may name a merge commit), with six
assets: `llms-full.txt`, the skill zip, the flat skill zip, the plugin zip, the full release
notes and `SHA256SUMS` (five before tools/_archives.py's FLAT_SINCE, with no flat skill zip).
CONTRIBUTING.md's "Releasing" section says what a release holds and DECISIONS.md gives the
rulings of 2026-11-01. This tool is run by Maintainer Prime's release process, not on every pull
request; its self-test,
tools/test_release.py, runs in tools/run_all_checks.sh so the shipped rule is tested there.

WHAT THIS CATCHES: a release whose tag, notes or assets do not match the commit it names. A
tag one number off, a week whose only merges are out of order and so share a `VERSION`, an
entry dated outside the release's window that would put a change in the wrong release's notes, a
target whose own entry is missing, or an asset rebuilt from a working tree rather than the
commit would each be published unnoticed, and a published tag is never moved.

WHAT IT CHECKS, reading only local git objects, for a target commit, a tag, the previous
release's tag (or --first) and a release directory holding `body.md` and `assets/`:

1. The target is a full commit id on the first-parent chain of `main` (--main), and its
   subject records a pull request by the rule of tools/_pr_namespaces.py, which
   tools/check_changelog_prs.py also uses: a merge commit's subject begins
   `Merge pull request #N from `, a squash commit's ends in `(#N)`, and a squash commit after
   the pinned boundary commit may end in `(PR N)` instead. The body and notes name it
   `legacy PR N` when it is a legacy merge and `PR N` otherwise, and the chain may hold all
   three shapes, as it does when a repository moves from merge commits to squash merges. Here
   and below, a merge is a first-parent commit whose subject that rule reads as a pull request;
   the body lists the range's legacy merges and its development merges in two groups, labelled
   as numbered before and after pull request numbers started again from a low number. The
   target is the last first-parent merge of its UTC date on that chain so far. That date may be
   today's: a release covers the merges on the target's date only up to the target, and a merge
   that lands on that date afterwards is covered by the next release, as check 6 requires.
   `.github/workflows/checks.yml` exists at the target as a regular file and its top-level
   `on:` block mapping has a `workflow_dispatch` key, read as THE DISPATCH TRIGGER below says.
   A merge after the boundary commit is a development merge on any UTC date, the boundary day
   included, and no merge date is refused. tools/_pr_namespaces.py reads a section dated before
   BOUNDARY_DATE as legacy only; on or after it, a plain `PR N` is development, and
   `legacy PR N` and `#N` are legacy.
2. The tag is `v` plus `VERSION` at the target, `VERSION` is major.minor.patch once trailing
   newlines are dropped (as scripts/build-plugin.sh reads it), three runs of ASCII digits joined
   by `.`, each 0 or with no leading zero, as the zip names need, and `plugin/plugin.json` at
   the target carries the same version.
3. The tag does not exist locally. With --first, no `v<major>.<minor>.<patch>` tag exists
   locally. With --previous, that tag exists locally, is the highest such tag, and sorts
   strictly below the new tag. Tags are compared as (major, minor, patch) tuples of integers,
   so `v1.1.0` is above `v1.0.1604`.
4. The previous tag's commit is an ancestor of the target on its first-parent chain, and is not
   the target itself, and the target's UTC date is not before that commit's. The two may share
   one UTC date, by the owner's ruling of 2026-12-29 that no release waits for a day; the range
   after the previous target must then, as always, hold a merged pull request of its own.
5. `CHANGELOG.md` at the target passes the rules of tools/check_changelog_format.py, and every
   pull request merged on the first-parent range from the previous tag (the whole chain for a
   first release) to the target is referenced, with no newest-PR exemption, so a target whose
   own entry is missing is refused.
6. With --previous, each pull request merged in the range has its own entry, a bullet whose
   trailing reference such as `(PR N)` names it, under at least one dated section from the
   previous release's UTC date through the target's, and its merge's UTC committer date is in
   that window too. A passing mention in another bullet is not its entry. A plain `PR N` in a
   section dated before BOUNDARY_DATE is legacy and is never matched to a development merge,
   so a development merge whose only entry is filed under such a date is refused, even inside
   the window.
   A previous release dated after the target gets only the date-order finding. The notes take
   the sections dated after the previous release's date up to the target's whole. The section
   of the previous release's own date, which is also the target's when both share one date, is
   split by THE SHARED SECTION below, so the notes hold an own entry of every range pull
   request and none that the previous release published. A first release extracts no sections,
   so this is not applied to it.
7. The notes asset and `body.md` equal, byte for byte, the ones regenerated from the target;
   the body holds the range's merged pull requests, so its list cannot drift from the range.
8. `llms-full.txt` equals `site/llms-full.txt` at the target, each zip tools/_archives.py lists
   for the release's version (the skill zip, the flat skill zip and the plugin zip) equals a
   rebuild from `git archive` of the target's `plugin/` (built twice, and the two must agree),
   `SHA256SUMS` equals its rebuild and verifies every asset, and `assets/` holds nothing else.
   No asset name ends in `-latest.zip`: a latest link is a 302 redirect with no bytes of its
   own, so `SHA256SUMS` lists only versioned files.
   For 7 and 8, `body.md`, `assets/` and every file under it must be the entry itself, not a
   symbolic link, even one whose target holds the right bytes: each is checked with lstat()
   and each file is opened without following a final symbolic link (O_NOFOLLOW where the
   platform has it), then refused unless fstat() gives the lstat()'s st_dev and st_ino. A
   symbolic link, a missing file, a file that is not a regular file and an `assets/` or --dir
   that is missing or not a directory are each one finding naming it (exit 1), and nothing under
   such an `assets/` or --dir is compared. `SHA256SUMS` verifies no file through a link. Any
   other OSError examining, opening, reading or listing them, such as EACCES, means the check
   could not run (exit 2). --dir itself may be a symbolic link, as a path the publisher gives.
   A regular file replaced after its lstat() is one finding saying it changed while being read.
   Hard links are not detected, and a swap of `assets/` between its lstat() and the listing of
   it or the opens under it is not prevented: both the listing and the opens are exposed to it.
9. Only when 1 to 8 pass: tools/run_all_checks.sh, run in a `git worktree` of the target,
   exits 0, ends with "All gates passed.", prints the shell-block gate's pass line, and prints
   no line beginning `  FAIL  ` and no line beginning `  SKIP  ` but three, each matched in its
   exact wording. A line is read as a FAIL or a SKIP only by that prefix. A SKIP means a lint or
   comparison did not run as CI runs it, such as a missing shellcheck, so it is refused here.
   The first accepted is tools/gen_aiqt_settings.py's line for an absent .claude/settings.json,
   which is untracked, so every checkout prints it. The second is tools/test_release.py's line
   for a temporary directory whose file system refuses the one-step rename (THE RELEASE
   DIRECTORY), which skips that one case only. The third is the suite's advisory line saying the
   local python3 differs from CI's pinned PYTHON_VERSION: CI's pinned Python is then covered by
   the online `gates` check on the target, which the procedure records, and the pass line says
   so. Every other SKIP, including a Python comparison that could not run and a platform or C
   library without the one-step rename, is refused. The pass line names the shellcheck version
   the shell-block gate reported, which this check does not compare with CI's pinned
   SHELLCHECK_VERSION, so CI's pinned shellcheck, like its Python, is covered by the online
   `gates` check on the target. This whole-corpus run is the release's explicit need and is not
   repeated per review round.

WHAT IT CANNOT CHECK: anything about the online `gates` run, since it does not reach the network.
Every release dispatches: no run starts on a push to `main`, and workflow_dispatch runs on a
branch or tag, not on a bare commit, so the publisher pushes the branch
`release-check/v<VERSION>` at the target and keeps it, never deleting it afterwards. The
publisher starts the workflow on that branch and confirms that the run's event is
workflow_dispatch, that its branch is `release-check/v<VERSION>` and that its `gates` check run
succeeded on exactly the target commit. So a
release targets a commit at or after the merge of #1194, the first merge on `main` whose
`.github/workflows/checks.yml` has the workflow_dispatch trigger; check 1 reads that file at the
target from local git objects and refuses a target without the trigger, and the body states that
requirement. Check 1 shows only that the file uses only the forms its strict line model lists,
block indentation included, and that the file's top-level `on:` mapping holds
`workflow_dispatch` in an accepted form. That model is not a YAML parser, and check 1 runs
neither GitHub's workflow parser nor its schema, so whether GitHub loads the file and offers the
trigger rests on the publisher's online confirmation of a successful workflow_dispatch run on
the target. Nor does check 1 show that the target descends from #1194, that a run was
dispatched, or that the branch `release-check/v<VERSION>` was pushed or is kept. Those are
online steps of the procedure; --gates-check-run takes the id of that
`gates` check run only to print it in the body, which states these as the
publisher's confirmations that it does not verify, and in the pass line, which says the result
is recorded, not verified. It also cannot see a merge, tag or release that
exists only on GitHub, so the procedure fetches `main` and the `v*` tags first, and it does not
check what a bullet says: check 5 counts any mention of a pull request, and check 6 takes a
bullet as a pull request's own entry by its trailing reference alone.

THE RELEASE DIRECTORY: --build writes it into a new directory: `body.md`, the release body, and
`assets/` with `llms-full.txt`, `secureconfig-<X.Y.Z>.zip`, `secureconfig-flat-<X.Y.Z>.zip`,
`secureconfig-plugin-<X.Y.Z>.zip`, `RELEASE-NOTES-v<X.Y.Z>.md` and `SHA256SUMS`, which lists
the other five in that order (a release before tools/_archives.py's FLAT_SINCE has no flat zip
and lists four). It refuses when any of checks 1 to 6 fails or a zip cannot be built, and it
does not run the suite.
The write is all or nothing. An existing --dir of any kind, an empty directory included, is
refused with exit 2 and left exactly as it was. The files are written into a new staging
directory beside --dir, in the same parent, named `.<name>.staging-` and 16 hex digits. That
directory is then renamed to --dir in one step by a rename that refuses any existing destination:
renameat2() with RENAME_NOREPLACE on Linux, renamex_np() with RENAME_EXCL on macOS. If a write or
the rename fails, the staging directory is removed, so neither it nor --dir is left; if that
removal fails too, the one line names the staging directory to remove by hand. Before the staging
directory is made, --build finds that rename in the C library and opens and fsyncs the parent as
a directory; where any of these fails, as on Windows and every platform but Linux and macOS, it
stops with exit 2 and one line saying so, having written nothing. A file system that refuses the
rename (EINVAL, ENOTSUP or EOPNOTSUPP, as NFS or FUSE can) is found only at the rename, which
stops the same way, with a line naming that file system and suggesting a local one, and leaves
neither directory.
os.rename() is not used, since it would replace an empty directory. Each file and the staging
directory are fsynced before the rename and the parent after it, so on Linux a crash or power loss
after --build reports success cannot leave empty or truncated files. On macOS fsync() does not
flush the drive's own write cache (no F_FULLFSYNC is issued), so that is not assured there. If
the parent cannot be fsynced after the rename, --dir is in place and complete but not confirmed
durable: --build says so in one line and exits 2, and a rerun refuses the existing --dir. An
interrupt (SIGINT) after that probe and before the rename removes the staging directory and
prints one FAIL line, with no traceback, that names the staging directory only if it is still
left (a second interrupt stops that removal), and exits 130. An entry that already held the
staging directory's random name is not --build's, and an interrupt never removes it. SIGINT is
blocked from just before each staging mkdir() until that mkdir() has returned or failed and,
when it made the directory, --build has recorded it as its own; the old signal mask is then
restored, so on a stalled file system an interrupt takes effect only after that. An interrupt
after the rename, during the parent's fsync
included, prints one FAIL line saying --dir is in place but not confirmed durable, and exits
130. An interrupt never names an entry that --build did not rename into place, such as one that
appeared at --dir and made the rename fail. A SIGKILL, a
SIGTERM, a crash or a power loss during the write can leave the staging directory, never a
partial --dir, and no later run looks for it.
The notes are a heading and one paragraph, then each dated section in the range, newest first,
from its heading to its last non-empty line, separated by one empty line; of the section dated the
previous release's date they hold only the entries THE SHARED SECTION gives this release. Every legacy pull
request reference reads `legacy PR N` in every section: each `#N` that PR_REFERENCE matches, and
`PR #N`, `pull request #N` or `legacy #N`, never `PR PR N`. A plain `PR N` reads `legacy PR N` in
a section dated before BOUNDARY_DATE, and stays `PR N`, a development pull request, in a section
dated on or after it, so the two numberings never share a label. Anchors such as `md#4-bound`
and character references such as `&#124;` are copied unchanged. A `#N` left in the notes after
that is printed as a `warn` line, which changes no exit status, as is an entry left out as THE
SHARED SECTION says; --build prints those lines only
when the write, the rename and the parent's fsync have all succeeded, just before its built line.
So when the write or publication fails, NotDurable included, --build prints its one FAIL line
alone, even though after NotDurable the directory is in place; the run without --build prints
the warn lines. Before references are reworded, a bullet line whose SHA-256 PUBLIC_REWORDS lists
is replaced by its rewording, so the notes do not name where the site is deployed from, and the
notes paragraph then says how many bullets were reworded, and that each rewording keeps what
changed and its pull request reference but not every detail. A notes or body line that still
holds the name, as site_name_lines() finds it by SITE_NAME_SHA256 after normalizing case,
look-alike letters, escapes, encodings and separators, is a finding naming the line, not the
name, and no release is built. The zips are built by tools/_archives.py from
`git archive --format=tar` of `plugin` with tar.umask 0002; that module's docstring gives their
layout, the chat skill upload's limits on both skill zips, and the fixed dates, modes and order
that make their bytes repeat for one git, Python and zlib. `git archive` applies export-ignore
and export-subst attributes; .gitattributes sets neither today.

THE SHARED SECTION: the section of `CHANGELOG.md` at the target dated the previous release's UTC
date can hold entries of both releases, so it is compared with the section of that date in
`CHANGELOG.md` at the previous release's commit, both read from git objects. An entry is a bullet
with its following lines, or any other run of lines up to a blank line. An entry whose text, with
its lines joined, the previous section holds is the previous release's and is left out, once for
each time that section holds it. Each other entry is read by its trailing reference or, when it has
none, by every reference in it. It belongs to this release when that names a pull request merged in
the range. When its trailing reference names only others, it is an earlier release's entry,
reworded or filed late: it is left out, and a `warn` line names its line. When neither holds, the
check cannot tell whose it is, and that is a finding naming its line. A range pull request
whose only own entry in the window is one that the previous section already holds is a finding too,
since the notes would either repeat it or lack it. The notes and the body say that this section is
taken in part; when no entry of it belongs to this release, the notes leave it out.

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
only when the structural line before it opened a block: a key with no value, whose block may
also be a sequence at the key's own column, or a dash with no value. A key after a dash opens a
mapping at its own column. So a dedent to a column no open collection uses, a plain scalar
continuing onto a more indented line, a key among a sequence's entries and a dash among a
mapping's keys are refused. A block scalar's content runs from the first non-blank line after
its header, which must be more indented than the key or dash that opened it, to the next
non-blank line less indented than that; a line between those two indentations is refused, and
so is a blank line before the content that holds more spaces than the content's indentation.
Keys repeated in one mapping are not checked, except as below.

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

THE GIT ENVIRONMENT: every git this check starts, through git() and succeeds(), and the suite of
check 9 get git_environment(): the caller's environment without any inherited GIT_ variable, so
GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES,
GIT_CONFIG_PARAMETERS and the like cannot redirect or reconfigure a read. It then sets
GIT_CONFIG_NOSYSTEM=1 and GIT_CONFIG_GLOBAL to the empty file os.devnull, so no system or user
configuration (a tar.umask, a core.hooksPath, a log.showSignature) is read. It also sets
GIT_ATTR_NOSYSTEM=1, so the system attributes file is not read, and GIT_NO_REPLACE_OBJECTS=1, so
a refs/replace/ ref cannot stand in for an object the target names; it also turns off lazy
fetching and terminal prompts. git() and succeeds() add GIT_OPTIONS: --no-replace-objects,
core.hooksPath set to os.devnull and core.fsmonitor set to false, so `git worktree add` runs no
hook. They also set core.attributesFile and core.excludesFile to the empty file os.devnull, so
the user's attributes file (such as ~/.config/git/attributes) changes neither `git archive` nor
`git worktree add`, and the global excludes file (such as ~/.config/git/ignore) hides no file
from `git status`. These are command scope, which outranks the repository's own configuration.
They also run git in the C locale, so its messages are not translated and a refusal can be read.
The suite gets suite_environment(): GIT_CONFIG_COUNT adds the same attributes and excludes
settings, and it otherwise keeps the repository's configuration, as CI's run does. The
repository's .gitattributes, .git/info/attributes and other repository-local configuration still
apply; reading the target in a fresh repository is a separate design this check does not have.

THE OWNER: no git this check starts gets a safe.directory, and none of the caller's is read, so
git's protection against a repository owned by another user stays on. Such a repository's
.git/config and .git/info/attributes are not fixed by the target commit, and a filter or other
command they name would run as the caller, so git refuses the repository. git() and succeeds()
then stop the check with exit 2 and one line that names the repository and its owner and says to
run the check as that user; a --repo that is a subdirectory of the repository stops the same way.

THE ASSET NAMES: `check_release.py --asset-names v<X.Y.Z>`, with exactly those two arguments, a
tag TAG_SHAPE fully matches, names() succeeding and a stdout that takes the write, prints the
release's asset names as names() gives them, in SHA256SUMS order, one per LF-ended line, with
nothing else on stdout, and exits 0. main() handles it before its parser, since the parser
requires other options. Any other argument list holding `--asset-names` or an argument starting
`--asset-names=`, a tag that TAG_SHAPE does not fully match, a CannotCheck from names(),
including a version part too long for int(), and a stdout that is closed or that refuses the
write each print one line on stderr and nothing on stdout, and exit 2. Its code reads no git
object, no environment variable and no repository file outside `tools/`, starts no process,
uses no network and writes only to stdout or stderr, and after a failed stdout write points
stdout's descriptor at os.devnull so the exit flush cannot fail again.

Exit 0 is a pass, 1 a finding, and 2 a candidate that could not be checked, or a --build that
stopped with an error, including one whose --dir is in place but not confirmed durable. In THE
ASSET NAMES mode, exit 0 is the names printed and 2 each refusal or failure that paragraph
names; that mode has no findings, so it has no exit 1 of its own.
"""
import argparse
import bisect
import collections
import datetime
import errno
import hashlib
import html
import json
import os
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _archives import (LATEST_SUFFIX, SOURCE, VERSION_SHAPE,  # noqa: E402
                       ArchiveError, archive_name, build_all, kinds)
from check_changelog_format import HEADING, check as format_findings  # noqa: E402
import _pr_namespaces as ns  # noqa: E402

REPOSITORY = "https://github.com/jposluns/secureconfig"
CHANGELOG = "CHANGELOG.md"
SUITE = "tools/run_all_checks.sh"
SUITE_PASS = "All gates passed."
# The SKIPs a release accepts. .claude/settings.json is untracked, so every checkout, including
# CI's, prints the first, and CLAUDE.md records those hooks as inert here (backlog row 3.6).
# tools/test_release.py prints the second, in this exact wording, only when the file system of
# its temporary directory cannot do the one-step rename (a NoFileSystemRename; THE RELEASE
# DIRECTORY): that host cannot run that one case, and every other case still runs. A platform or
# C library without that rename prints a different SKIP, which is refused. PYTHON_SKIP below is
# the third line a release accepts.
ALLOWED_SKIPS = ("  SKIP  .claude/settings.json absent; AIQT hooks are not activated",
                 "  SKIP  the one-step rename against an existing empty directory: the file "
                 "system of this host's temporary directory has no rename that refuses an "
                 "existing destination")
# The suite's advisory Python comparison is also accepted, in its exact wording: CI's pinned Python
# is covered by the online `gates` check on the target, which the procedure records.
PYTHON_SKIP = re.compile(r"  SKIP  python3 ([0-9]+\.[0-9]+\.[0-9]+) differs from CI's pinned "
                         r"PYTHON_VERSION ([0-9]+\.[0-9]+\.[0-9]+); html\.parser behaviour may "
                         r"differ, so a local green predicts CI less well")
# tools/check_shell_blocks.py's pass line, which names the shellcheck version that ran. A
# passing suite always prints it, since a missing shellcheck prints a SKIP instead.
SHELL_PASS = re.compile(r"  ok    [0-9]+ bash blocks in [0-9]+ guides parse and pass "
                        r"shellcheck (\S+) at \S.*")
# VERSION_SHAPE, imported above, is the zip names' version shape, so check 2 reports any VERSION
# that names() could not turn into zip names. A release tag is `v` plus that shape, and group 1 is
# the version, so a tag of `v` plus such a VERSION stops the check (exit 2) with that finding.
TAG_SHAPE = re.compile(rf"v({VERSION_SHAPE.pattern})")
# The option of THE ASSET NAMES mode, which main() handles before its parser.
ASSET_NAMES = "--asset-names"
# A pull request reference `#N` in a notes section, in the shape the notes reword to `PR N`:
# the 3c pattern, imported from tools/_pr_namespaces.py so both gates read one pattern.
# It skips `PKCS#8`, `&#124;`, `md#4-bound`, `(#4-bound)`, `x/#12` and `${#5}`.
PR_REFERENCE = ns.R3_REFERENCE
# `PR #N` or `pull request #N`, reworded as a whole so the notes never read `PR PR N`.
PR_WORDED = re.compile(r"\b(?:PR|[Pp]ull request) #([0-9]+)(?![\w-])")
# `legacy #N`, `legacy PR #N` or `legacy pull request #N`, reworded as a whole to `legacy PR N`,
# so the notes never read `legacy legacy PR N`; group 1 keeps the first letter's case.
LEGACY_WORDED = re.compile(r"\b([Ll])egacy (?:(?:PR|[Pp]ull request) )?#([0-9]+)(?![\w-])")
# A `#N` the rewording left, other than an anchor after a word character, a character reference
# such as `&#124;` and a shell form such as `${#5}`; the notes keep it, and it is a warning.
PR_LEFTOVER = re.compile(r"(?<![\w&{])#[0-9]+")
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
# THE GIT ENVIRONMENT in the module docstring. Every inherited variable whose name starts with
# GIT_ENV_DROPPED_PREFIX is removed before GIT_ENV is set.
GIT_ENV_DROPPED_PREFIX = "GIT_"
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_ATTR_NOSYSTEM": "1", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_TERMINAL_PROMPT": "0"}
# The command-scope settings that keep the user's attributes and global excludes file out (the
# system attributes file is kept out by GIT_ATTR_NOSYSTEM): each file is pointed at the empty
# file os.devnull, which also outranks a setting in the repository's own configuration.
GIT_FILE_SETTINGS = (f"core.attributesFile={os.devnull}", f"core.excludesFile={os.devnull}")
# Options git() and succeeds() put before every git subcommand. A -c setting is command scope,
# which outranks repository-local configuration. No safe.directory is among them (THE OWNER).
GIT_OPTIONS = ("--no-replace-objects", "-c", f"core.hooksPath={os.devnull}",
               "-c", "core.fsmonitor=false",
               *(part for setting in GIT_FILE_SETTINGS for part in ("-c", setting)))
# The locale git() and succeeds() run git in, so the refusal below is never translated.
GIT_LOCALE = {"LC_ALL": "C"}
# How git, in the C locale, starts its refusal of a repository owned by another user; the
# repository's top-level path follows, up to the next quote.
DUBIOUS_OWNER = "detected dubious ownership in repository at '"
# THE RELEASE DIRECTORY: the flags of the one-step rename that refuses an existing destination,
# renameat2()'s on Linux and renamex_np()'s on macOS, from their C headers.
AT_FDCWD = -100
RENAME_NOREPLACE = 1
RENAME_EXCL = 0x00000004


def suite_environment(tree):
    """git_environment() for the suite of check 9, run in the worktree tree: GIT_CONFIG_COUNT
    adds GIT_FILE_SETTINGS at command scope, so the suite's own git reads no user or system
    attributes and no global excludes file. It sets no safe.directory (THE OWNER)."""
    env = git_environment()
    env["GIT_CONFIG_COUNT"] = str(len(GIT_FILE_SETTINGS))
    for number, setting in enumerate(GIT_FILE_SETTINGS):
        key, _, value = setting.partition("=")
        env[f"GIT_CONFIG_KEY_{number}"] = key
        env[f"GIT_CONFIG_VALUE_{number}"] = value
    return env


class CannotCheck(Exception):
    """A git step failed, so the candidate was not checked."""


class NoFileSystemRename(CannotCheck):
    """The platform has the one-step rename, but the file system holding the destination refuses
    it (EINVAL, ENOTSUP or EOPNOTSUPP); no_file_system_rename() builds it."""


class NotDurable(Exception):
    """--build renamed the release directory into place, complete, but could not fsync its parent,
    so the directory is not confirmed durable; main() prints the message alone and exits 2."""


def owner_refusal(root, stderr):
    """THE OWNER: the one-line reason to stop when git's stderr bytes refuse root's repository as
    owned by another user, else None. The owner is read from the path git names."""
    said = stderr.decode("utf-8", "replace")
    start = said.find(DUBIOUS_OWNER)
    if start < 0:
        return None
    start += len(DUBIOUS_OWNER)
    end = said.find("'", start)
    where = said[start:end] if end > start else str(root)
    try:
        uid = os.stat(where).st_uid
    except OSError:
        owner = "the user that owns it"
    else:
        try:
            import pwd
            owner = pwd.getpwuid(uid).pw_name
        except (ImportError, KeyError):
            owner = f"uid {uid}"
    run_as = (f"`sudo -u {owner}`" if not owner.startswith(("uid ", "the "))
              else "a command such as `sudo -u <owner>`")
    return (f"the repository at {where} is owned by another user, {owner}, so git refuses to read "
            "it as the current user, and this check adds no safe.directory to trust it; run the "
            f"check as {owner} with the same arguments, for example by putting {run_as} before "
            "the command")


def run_git(root, args):
    """git with GIT_OPTIONS and args in root, with git_environment() in the C locale; the
    finished process. CannotCheck when git cannot start or refuses root's owner (THE OWNER)."""
    try:
        done = subprocess.run(["git", *GIT_OPTIONS, *args], cwd=root, capture_output=True,
                              env={**git_environment(), **GIT_LOCALE}, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CannotCheck(f"git {args[0]} could not run: {exc}") from exc
    if done.returncode:
        refusal = owner_refusal(root, done.stderr)
        if refusal:
            raise CannotCheck(refusal)
    return done


class OutsideModel(Exception):
    """A workflow line in a form check 1's line model does not list; the message says why."""


def git_environment():
    """THE GIT ENVIRONMENT in the module docstring: the caller's environment without any
    inherited GIT_ variable, with GIT_ENV set."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(GIT_ENV_DROPPED_PREFIX)}
    env.update(GIT_ENV)
    return env


def stderr_line(stderr):
    """The one line of git's stderr (bytes or str) that says why it failed: the first line that
    starts with `fatal:` or `error:`, else the first that starts with neither `warning:` nor
    `hint:`, else the first line; "" when stderr holds no non-blank line."""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", "replace")
    said = [line.strip() for line in stderr.strip().splitlines() if line.strip()]
    for line in said:
        if line.startswith(("fatal:", "error:")):
            return line
    for line in said:
        if not line.startswith(("warning:", "hint:")):
            return line
    return said[0] if said else ""


def git(root, *args, binary=False):
    """Run git in root as run_git() does, and return its standard output. A failure raises
    CannotCheck naming only the one line of git's stderr that stderr_line() picks, so a refused
    --build prints one line even when git adds more, such as warning: or hint: lines."""
    done = run_git(root, args)
    if done.returncode:
        detail = stderr_line(done.stderr) or f"exit {done.returncode}"
        raise CannotCheck(f"git {' '.join(args[:2])} failed: {detail}")
    return done.stdout if binary else done.stdout.decode("utf-8")


def succeeds(root, *args):
    """Whether a git command, run as git() runs it, exits 0; a refusal of root's owner raises
    CannotCheck rather than reading as a failed command."""
    return run_git(root, args).returncode == 0


def utc_date(seconds):
    return datetime.datetime.fromtimestamp(int(seconds), datetime.timezone.utc).date().isoformat()


def first_parent(root, rev, stop=None):
    """(id, UTC committer date, subject) for each first-parent commit, newest first."""
    span = f"{stop}..{rev}" if stop else rev
    out = git(root, "log", "--first-parent", "--format=%H%x00%ct%x00%s", span, "--")
    chain = []
    for line in out.splitlines():
        commit, seconds, subject = line.split("\0", 2)
        chain.append((commit, utc_date(seconds), subject))
    return chain


def at_target(root, target, path):
    return git(root, "show", f"{target}:{path}", binary=True)


def version_key(version):
    """The (major, minor, patch) tuple of integers for a major.minor.patch version, so that
    versions compare part by part and `1.1.0` sorts above `1.0.1604`."""
    major, minor, patch = (int(part) for part in version.split("."))
    return major, minor, patch


def release_tags(root):
    """Every local tag shaped `v<major>.<minor>.<patch>`, mapped to its (major, minor, patch)
    tuple."""
    out = git(root, "for-each-ref", "--format=%(refname:strip=2)", "refs/tags/")
    found = {}
    for name in out.splitlines():
        match = TAG_SHAPE.fullmatch(name)
        if match:
            found[name] = version_key(match.group(1))
    return found


def reword_references(text, date=None):
    """text with each pull request reference reworded, as the release notes copy it.

    Every legacy reference reads `legacy PR N`, in every section: `#N`, `PR #N`, `pull request
    #N` and `legacy #N` do, and so does a plain `PR N` in a section dated before BOUNDARY_DATE,
    or with no date given. A `legacy PR N` is kept. A plain `PR N` in a section dated on or
    after BOUNDARY_DATE is a development pull request and is kept, so the numberings never share
    a label.
    """
    text = LEGACY_WORDED.sub(r"\1egacy PR \2", text)
    text = PR_REFERENCE.sub(r"legacy PR \1", PR_WORDED.sub(r"legacy PR \1", text))
    if date is None or not ns.is_development_section(date):
        text = ns.PR_REFERENCE.sub(r"legacy PR \1", text)
    return text


# Maintainer Prime's ruling of 2026-12-13: release notes do not name where the site is
# deployed from. Bullets are keyed by the SHA-256 of their CHANGELOG.md line, so this
# file does not spell the old wording.
PUBLIC_REWORDS = {
    "f47a99a7d3fc60827a8c2f712dd08b3fe68018f185047fcb7636fbbd6c045b4c":
        "- The contributor instructions now say Cloudflare Pages serves the exported live site "
        "with no build step. Only a `main` commit whose whole suite passed is exported, and a "
        "draft built on the `draft` branch is copied to the draft deployment. "
        "`scripts/pages-build.sh`, `tools/test_pages_build.py` and the suite's `pages-build` "
        "section are removed, since a full suite run covers every check the script ran (PR 37)",
    "0e46a53c4c03b2b341f789878b385146295c833f44f4edbdac78aa566a3597ad":
        "- `DECISIONS.md` records Maintainer Prime's rulings on two site publishing settings: a "
        "name is confirmed, and approval of the most recent push stays off. "
        "`PENDING-DECISIONS.md` closes its two open questions, and two `TODO.md` rows move to "
        "`DONE.md` (PR 40)",
}
# The name the notes must not hold, in the form site_name_lines() compares: its two words in
# lower case with nothing between them, SITE_NAME_LENGTH characters whose SHA-256 is
# SITE_NAME_SHA256. It begins with the project's own name, SITE_NAME_PREFIX, which is found
# first; only the digest says what follows, so this file does not spell the name.
SITE_NAME_SHA256 = "0f9fe3e1ad0cdfcf55021c0ab677ba1b737b990a67d0d7ded7a6f3a1572e7908"
SITE_NAME_LENGTH = 16
SITE_NAME_PREFIX = REPOSITORY.rsplit("/", 1)[-1]
# Letters of other scripts, and Latin small capitals and variants, that look like a Latin
# letter, each read as that letter both before NFKC and case folding (which turn the lunate sigma
# forms U+03F2 and U+03F9 into a sigma no entry maps) and again once NFKC, case folding and NFD
# have run. NFKC already reads fullwidth, mathematical, circled, ligature and long-s forms as
# plain Latin letters.
LOOKALIKES = str.maketrans(dict(zip(
    "\u0430\u0432\u0435\u043a\u043c\u043d\u043e\u043f\u0440\u0441\u0442\u0443\u0445\u044c"
    "\u0455\u0456\u0458\u04bb\u04cf\u0501\u051b\u051d"
    "\u03b1\u03b2\u03b3\u03b5\u03b7\u03b9\u03ba\u03bd\u03bf\u03c1\u03c4\u03c5\u03c7\u03c9"
    "\u03f2\u03f9\u03f3"
    "\u0566\u0570\u0578\u057d\u0581\u0585"
    "\u0131\u0237\u0251\u0261\u0262\u0269\u026a\u0274\u0280\u028f\u0299\u029c\u029f"
    "\u1d00\u1d04\u1d05\u1d07\u1d0a\u1d0b\u1d0d\u1d0f\u1d18\u1d1b\u1d1c\u1d20\u1d21\u1d22"
    "\ua731",
    "abekmhonpctyxb"
    "sijhldqw"
    "abyenikvoptuxw"
    "ccj"
    "qhnugo"
    "ijaggiinrybhl"
    "acdejkmoptuvwz"
    "s")))
# Escapes read before comparing: \u{...}, \x{...}, \UXXXXXXXX, \uXXXX, \xXX, \N{name}, an octal
# escape and any other backslashed character; a control escape such as \n reads as a space.
BACKSLASH_ESCAPE = re.compile(r"\\(?:[uUx]\{([0-9A-Fa-f]{1,6})\}|U([0-9A-Fa-f]{8})"
                              r"|u([0-9A-Fa-f]{4})|x([0-9A-Fa-f]{2})|N\{([^}\n]{1,80})\}"
                              r"|([0-7]{1,3})|(.))")
ESCAPED = re.compile(r"[\\&%]")
# What the compared form drops: every character that is not a letter or a digit (spaces,
# punctuation, dashes of every kind, `_`, format characters such as U+200B and the soft hyphen,
# and combining marks), keeping LF so lines can still be counted.
NOT_COMPARED = re.compile(r"[^\w\n]|_")


def reword_public(lines, table=None):
    """(lines with each line whose SHA-256 is a key of table replaced by its value, the number
    of lines replaced). table defaults to PUBLIC_REWORDS, read when called."""
    table = PUBLIC_REWORDS if table is None else table
    out, count = [], 0
    for line in lines:
        replacement = table.get(hashlib.sha256(line.encode("utf-8")).hexdigest())
        if replacement is None:
            out.append(line)
        else:
            out.append(replacement)
            count += 1
    return out, count


def _unescaped_character(match):
    """The character a BACKSLASH_ESCAPE match stands for; a space when it stands for none."""
    digits = next((group for group in match.group(1, 2, 3, 4) if group), None)
    if digits is not None:
        value = int(digits, 16)
        return chr(value) if value <= 0x10FFFF else " "
    if match.group(5):
        try:
            return unicodedata.lookup(match.group(5))
        except KeyError:
            return " "
    if match.group(6):
        return chr(int(match.group(6), 8))
    return " " if match.group(7) in "abfnrtv" else match.group(7)


def unescaped(line):
    """line with HTML character references, percent-encoding and backslash escapes read, again
    and again until nothing changes (at most eight rounds), so `&amp;#95;` and `%255F` are read
    too. A line feed that this produces reads as a space, so lines keep their numbers."""
    for _ in range(8):
        before = line
        line = html.unescape(line)
        line = urllib.parse.unquote(line, errors="replace")
        line = BACKSLASH_ESCAPE.sub(_unescaped_character, line)
        if line == before:
            break
    return line.replace("\n", " ")


def compared_form(text):
    """text as site_name_lines() compares it: each LOOKALIKES letter read as its Latin letter,
    then NFKC, case folded, decomposed (NFD), with each LOOKALIKES letter read again, then only
    its letters, digits and LFs kept. Reading the table first keeps a letter that NFKC or case
    folding would change, such as the lunate sigma, mapped. So format characters (category Cf,
    the soft hyphen among them), combining marks and every run of other characters between two
    letters are gone."""
    text = unicodedata.normalize("NFKC", text.translate(LOOKALIKES)).casefold()
    text = unicodedata.normalize("NFD", text).translate(LOOKALIKES)
    return NOT_COMPARED.sub("", text)


def site_name_lines(text, digest=None, prefix=None, length=None):
    """The one-based numbers of the lines of text, split on LF alone, that hold the name.

    text is read twice, as written and with each line unescaped(), and each reading is put in
    compared_form() and joined across lines. The name is found where prefix (SITE_NAME_PREFIX,
    in its compared form) starts length (SITE_NAME_LENGTH) characters whose SHA-256 is digest
    (SITE_NAME_SHA256); each is read when called by default. So the name is found in any letter
    case, through look-alike letters, escapes and encodings, with anything or nothing that is
    not a letter or digit between its words or inside them, inside a longer word, and across a
    line break, in which case each line holding part of it is given.
    """
    digest = SITE_NAME_SHA256 if digest is None else digest
    prefix = compared_form(SITE_NAME_PREFIX if prefix is None else prefix)
    length = SITE_NAME_LENGTH if length is None else length
    lines = text.split("\n")
    readings = [text]
    decoded = "\n".join(unescaped(line) if ESCAPED.search(line) else line for line in lines)
    if decoded != text:
        readings.append(decoded)
    found = set()
    for reading in readings:
        parts = compared_form(reading).split("\n")
        starts, at = [], 0
        for part in parts:
            starts.append(at)
            at += len(part)
        joined = "".join(parts)
        index = joined.find(prefix)
        while index != -1:
            window = joined[index:index + length]
            if (len(window) == length
                    and hashlib.sha256(window.encode("utf-8")).hexdigest() == digest):
                first = bisect.bisect_right(starts, index) - 1
                last = bisect.bisect_right(starts, index + length - 1) - 1
                found.update(n + 1 for n in range(first, last + 1) if parts[n])
            index = joined.find(prefix, index + 1)
    return sorted(found)


def leftover_references(text):
    """(line number, token) for each `#N` in text that may still be a pull request reference."""
    return [(number, match.group())
            for number, line in enumerate(text.splitlines(), 1)
            for match in PR_LEFTOVER.finditer(line)]


def pr_groups(legacy, development):
    """The body's list of merged pull requests, in two groups labelled by namespace: the legacy
    merges, at or before the boundary commit, labelled "Numbered before pull request numbers
    started again from a low number" and each written `legacy PR N` as the notes write it, then
    the development merges after it, labelled "Numbered after pull request numbers started again
    from a low number" and each written `PR N`. An empty group is left out."""
    groups = []
    for numbers, when, label in (
            (legacy, "Numbered before pull request numbers started again from a low number",
             "legacy PR"),
            (development, "Numbered after pull request numbers started again from a low number",
             "PR")):
        if numbers:
            listed = ", ".join(f"{label} {n}" for n in sorted(set(numbers)))
            groups.append(f"{when}: {listed}.")
    return " ".join(groups)


def names(tag):
    """The asset names, in SHA256SUMS order: `llms-full.txt`, each zip ARCHIVES lists that the
    tag's version carries (kinds()), the notes and `SHA256SUMS`. archive_name() refuses a latest
    zip name first; the check below refuses a latest name among them again, in case a later name
    does not come from it. CannotCheck also when a part of the version is longer than int()
    reads (4300 digits by default)."""
    try:
        zips = tuple(archive_name(kind, tag[1:]) for kind in kinds(tag[1:]))
    except ArchiveError as exc:
        raise CannotCheck(f"the release's zip names cannot be formed: {exc}") from exc
    except ValueError as exc:
        # kinds() refuses any version VERSION_SHAPE does not match with an ArchiveError, so the
        # one other ValueError is int()'s limit on the digits of a version part. The message
        # leaves the version out, since it can be thousands of digits long.
        raise CannotCheck("the release's zip names cannot be formed: a part of the version is "
                          f"too long to read as an integer: {exc}") from exc
    found = ("llms-full.txt", *zips, f"RELEASE-NOTES-{tag}.md", "SHA256SUMS")
    latest = [name for name in found if name.endswith(LATEST_SUFFIX)]
    if latest:
        raise CannotCheck(f"{', '.join(latest)} would be a release asset, but a latest link is a "
                          "302 redirect with no bytes of its own, so SHA256SUMS lists only "
                          "versioned files")
    return found


def changelog_lines(data):
    """CHANGELOG.md split on LF alone, as check_changelog_format.py reads it."""
    text = data.decode("utf-8")
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    return lines


def dated_sections(lines):
    """Each dated heading's date mapped to its lines, from the heading to the next one."""
    starts = [(i, HEADING.fullmatch(line).group(1)) for i, line in enumerate(lines)
              if HEADING.fullmatch(line)]
    sections = {}
    for k, (i, date) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        body = lines[i:end]
        while body and not body[-1].strip():
            body.pop()
        sections.setdefault(date, body)
    return sections


# A bullet's trailing reference: `(#N)`, `(PR #N)`, `(PR N)` or `(legacy PR N)`, "legacy" in any
# letter case, or several of these in any mix joined by commas, ending the bullet's joined text,
# with one optional `.` after it. This reads more than TRAILING_REF in
# tools/check_changelog_bullets.py, which takes only `(#N)` or `(PR N)`, or several of one of
# those two forms joined by commas.
OWN_ONE = r"(?:#[0-9]+|PR #[0-9]+|(?:[Ll][Ee][Gg][Aa][Cc][Yy] )?PR [0-9]+)"
OWN_REFERENCE = re.compile(rf"\(({OWN_ONE}(?:,\s*{OWN_ONE})*)\)\.?\Z")
# An ATX heading line, which ends a bullet.
ATX_HEADING = re.compile(r" {0,3}#{1,6}(?:[ \t]|$)")


def own_entries(date, body):
    """The set of PullRequest whose own entry is a bullet of one section, read in that date's
    namespace: the pull requests its trailing reference (OWN_REFERENCE) names.

    `body` is the section's lines from its heading on. A bullet is a line starting `- ` plus
    each following line up to the next such line, a blank line or an ATX heading, each stripped
    and joined with one space; other lines outside a bullet are skipped. That differs from
    tools/check_changelog_bullets.py, which also ends a bullet at a fence line, drops a nested
    item's `- ` marker from a following line, and reports a fence line or a line outside a
    bullet as a finding; none of that is done here. A mention anywhere else in a bullet is not
    that pull request's entry.
    """
    found, bullet = set(), []
    for line in [*body[1:], ""]:
        if line.startswith("- ") or not line.strip() or ATX_HEADING.match(line):
            match = OWN_REFERENCE.search(" ".join(bullet).rstrip())
            if match:
                found |= ns.section_references(date, match.group(1))
            bullet = [line[2:].strip()] if line.startswith("- ") else []
        elif bullet:
            bullet.append(line.strip())
    return found


def section_entries(body):
    """[(index, gap, lines)] for each entry of one section, as THE SHARED SECTION in the module
    docstring reads it: `body` is the section's lines from its heading on, index is the entry's
    first line in it, and gap is whether a blank line comes before the entry. An entry is a line
    starting `- `, an ATX heading, the first line after a blank line or the first line after a heading,
    with each following line up to the next of these."""
    found, gap, after = [], True, True
    for index, line in enumerate(body[1:], 1):
        if not line.strip():
            gap = after = True
            continue
        if after or line.startswith("- ") or ATX_HEADING.match(line):
            found.append((index, gap, [line]))
        else:
            found[-1][2].append(line)
        gap, after = False, bool(ATX_HEADING.match(line))
    return found


def new_entries(date, body, before, merged):
    """THE SHARED SECTION in the module docstring, for the section of one date: body holds its
    lines at the target, before its lines at the previous release's commit (none when it had no
    such section), and merged the PullRequests of the range. Returns (lines, named, left,
    unplaced): the section with only this release's entries, or no lines when it has none; the
    range pull requests those entries name; and the indexes in body of the entries left out as an
    earlier release's though before does not hold them, and of those that name neither."""
    def joined(lines):
        return " ".join(line.strip() for line in lines)

    held = collections.Counter(joined(lines) for _, _, lines in section_entries(before))
    kept, named, left, unplaced = [], set(), [], []
    for index, gap, lines in section_entries(body):
        text = joined(lines)
        if held[text]:
            held[text] -= 1
            continue
        trailing = OWN_REFERENCE.search(text)
        references = ns.section_references(date, trailing.group(1) if trailing else text)
        if references & merged:
            named |= references & merged
            kept += ["", *lines] if gap or not kept else lines
        elif trailing and references:
            left.append(index)
        else:
            unplaced.append(index)
    return ([body[0], *kept] if kept else []), named, left, unplaced


def archives(root, target, tag):
    """[(name, bytes)] for each zip ARCHIVES lists that the tag's version carries, from the
    target's `plugin/`. ArchiveError
    when a zip cannot be built."""
    stream = git(root, "-c", "tar.umask=0002", "archive", "--format=tar", target, SOURCE,
                 binary=True)
    return build_all(stream, tag[1:])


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
    listed = git(root, "ls-tree", "-z", target, "--", WORKFLOW, binary=True)
    entry = listed.split(b"\0")[0].decode("utf-8", "replace")
    meta, _, path = entry.partition("\t")
    fields = meta.split()
    if path != WORKFLOW or len(fields) != 3:
        problem = "it does not exist"
    elif fields[1] != "blob" or fields[0] not in REGULAR_MODES:
        problem = f"it is not a regular file (mode {fields[0]}, {fields[1]})"
    else:
        try:
            problem = dispatch_problem(git(root, "cat-file", "blob", fields[2]))
        except UnicodeError:
            problem = "it is not valid UTF-8"
    if problem is None:
        return []
    return [f"{WORKFLOW} at the target: {problem}; a release needs the plain "
            "`workflow_dispatch:` key directly under the file's top-level `on:` block mapping, "
            "as at the merge of #1194 and later"]


def examine(root, main_ref, target, tag, previous, gates_run):
    """Findings for checks 1 to 6, and the regenerated release when they pass."""
    findings = []
    if git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise CannotCheck("the repository is a shallow clone, so the merge history cannot be "
                          "read")
    if not FULL_ID.fullmatch(target):
        raise CannotCheck(f"the target {target!r} is not a full 40-character lowercase commit id")
    if not succeeds(root, "cat-file", "-e", f"{target}^{{commit}}"):
        raise CannotCheck(f"the target {target} is not a commit in {root}")
    if not RUN_ID.fullmatch(gates_run):
        raise CannotCheck(f"--gates-check-run {gates_run!r} is not a numeric check run id")

    # 1. On main's first-parent chain, a pull request merge, and the last merge of its UTC date
    # so far. The date may be today's; the next release picks up any later merge on it (6).
    chain = first_parent(root, main_ref)
    position = next((i for i, (commit, _, _) in enumerate(chain) if commit == target), None)
    subject = git(root, "log", "-1", "--format=%s", target, "--").strip()
    # Subjects are read by tools/_pr_namespaces.py's rule, as check_changelog_prs.py reads them:
    # F and its first-parent ancestors as before, and a later commit by `(PR N)`, `(#N)` or
    # GitHub's merge prefix. F must be on the target's first-parent chain (G-F3).
    split = ns.classify(first_parent(root, target))
    if split is None:
        raise CannotCheck(f"the boundary commit {ns.BOUNDARY} is not on the target's "
                          "first-parent chain, so its pull request namespace cannot be read")
    main_split = ns.classify(chain)
    after_boundary = {c for c, _, _ in split[0] + (main_split[0] if main_split else [])}

    def merge_of(commit, line):
        """The PullRequest a first-parent commit's subject records, or None."""
        space = ns.DEVELOPMENT if commit in after_boundary else ns.LEGACY
        return ns.merge_of(line, space)[0]

    own_pr = merge_of(target, subject)
    if position is None:
        findings.append(f"the target {target[:12]} is not on the first-parent chain of "
                        f"{main_ref}")
    if own_pr is None:
        findings.append(f"the target's subject {subject!r} records no pull request: it neither "
                        "begins `Merge pull request #N from ` nor ends in `(#N)` or, after the "
                        "boundary, `(PR N)`")
    target_date = utc_date(git(root, "log", "-1", "--format=%ct", target, "--").strip())
    if position is not None:
        for commit, date, later in chain[:position]:
            if date == target_date and merge_of(commit, later) is not None:
                findings.append(f"the target is not the last merge of {target_date} UTC on "
                                f"{main_ref}: {commit[:12]} {later!r} merged later that day")
                break
    findings += dispatch_findings(root, target)

    # 2. The tag, VERSION and plugin.json agree.
    version = at_target(root, target, "VERSION").decode("utf-8", "replace").rstrip("\n")
    if not VERSION_SHAPE.fullmatch(version):
        findings.append(f"VERSION at the target is {version!r}, not major.minor.patch: three "
                        "runs of ASCII digits joined by '.', each 0 or with no leading zero")
    if tag != f"v{version}":
        findings.append(f"the tag {tag!r} is not `v` plus VERSION at the target, v{version}")
    try:
        manifest = json.loads(at_target(root, target, "plugin/plugin.json"))
        plugin_version = manifest.get("version") if isinstance(manifest, dict) else None
    except ValueError as exc:
        plugin_version = f"(not JSON: {exc})"
    if plugin_version != version:
        findings.append(f"plugin/plugin.json at the target carries version {plugin_version!r}, "
                        f"not VERSION's {version!r}")
    shaped = TAG_SHAPE.fullmatch(tag)
    if not shaped:
        raise CannotCheck(f"the tag {tag!r} is not shaped v<major>.<minor>.<patch>"
                          + (f"; {findings[0]}" if findings else ""))
    number = version_key(shaped.group(1))

    # 3 and 4. The tag is new, sorts above the previous release by (major, minor, patch), and
    # the previous release's commit is an ancestor, dated on or before the target's UTC date.
    tags = release_tags(root)
    if succeeds(root, "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"):
        findings.append(f"the tag {tag} already exists locally; a published tag is never moved")
    previous_commit = previous_date = None
    if previous is None:
        if tags:
            findings.append(f"--first was given but {', '.join(sorted(tags))} already exists "
                            "locally; pass --previous with the last release's tag")
    else:
        if previous not in tags:
            raise CannotCheck(f"the previous tag {previous!r} is not a local "
                              "v<major>.<minor>.<patch> tag")
        highest = max(tags, key=tags.get)
        if tags[highest] != tags[previous]:
            findings.append(f"the previous tag {previous} is not the highest local release tag "
                            f"by (major, minor, patch); {highest} is")
        if tags[previous] >= number:
            findings.append(f"the tag {tag} does not sort strictly above the previous release "
                            f"{previous} by (major, minor, patch); no release until VERSION is "
                            "raised above it")
        previous_commit = git(root, "rev-parse", "--verify",
                              f"refs/tags/{previous}^{{commit}}").strip()
        on_chain = any(c == previous_commit for c, _, _ in first_parent(root, target)[1:])
        if not on_chain or not succeeds(root, "merge-base", "--is-ancestor", previous_commit,
                                        target):
            findings.append(f"the previous tag {previous} ({previous_commit[:12]}) is not an "
                            "ancestor of the target on its first-parent chain")
            previous_commit = None
        else:
            seconds = git(root, "log", "-1", "--format=%ct", previous_commit, "--").strip()
            previous_date = utc_date(seconds)
            if previous_date > target_date:
                findings.append(f"the target's UTC date {target_date} is before the previous "
                                f"release's {previous_date}")

    # 5 and 6. CHANGELOG.md at the target: format, coverage of the range, and dating.
    try:
        lines = changelog_lines(at_target(root, target, CHANGELOG))
    except (CannotCheck, UnicodeError) as exc:
        findings.append(f"{CHANGELOG} at the target cannot be read: {exc}")
        lines = []
    for line_number, message in format_findings(lines)[0]:
        findings.append(f"{CHANGELOG}:{line_number} at the target: {message}")
    sections = dated_sections(lines)
    if lines and not sections:
        findings.append(f"{CHANGELOG} at the target has no dated `## YYYY-MM-DD` heading")
    stop = previous_commit if previous is not None else None
    merged = []
    if previous is None or previous_commit is not None:
        for commit, date, line in first_parent(root, target, stop):
            pr = merge_of(commit, line)
            if pr is not None:
                merged.append((pr, commit, date))
    if not merged:
        findings.append("no merged pull request was found in the release's range")
    # Each namespace's references (tools/_pr_namespaces.py): `#N` and `legacy PR N` are legacy in
    # every section; a plain `PR N` is legacy before BOUNDARY_DATE and development on or after it.
    refs = ns.references(lines)
    # Each section is read once, in its own date's namespace, for the pull requests whose own
    # entry, a bullet ending in its reference, it holds. A range pull request's homes are the
    # sections dated from the previous release's UTC date through the target's that hold its own
    # entry; a passing mention in another bullet is no home.
    owned = {d: own_entries(d, body) for d, body in sections.items()}
    # A previous release dated after the target gets the date-order finding alone; with no window,
    # the range's merges get no dating findings of their own.
    ordered = previous_date is not None and previous_date <= target_date
    homes = {}
    shared, shared_named, left_out = [], set(), []
    if ordered:
        # THE SHARED SECTION: the previous release's date is a home only by an entry that the
        # previous release did not already publish.
        both = sections.get(previous_date, [])
        before = dated_sections(changelog_lines(at_target(root, previous_commit, CHANGELOG)))
        shared, shared_named, left_out, unplaced = new_entries(
            previous_date, both, before.get(previous_date, []), {pr for pr, _, _ in merged})
        top = lines.index(both[0]) + 1 if both else 0
        left_out = [top + index for index in left_out]
        findings += [f"{CHANGELOG}:{top + index} at the target: this entry under "
                     f"`## {previous_date}`, the date of {previous}, is not in {CHANGELOG} at "
                     f"{previous} and names no pull request merged in this range, so it cannot be "
                     "told which release it belongs to; end it in its pull request's reference"
                     for index in unplaced]
        window = [d for d in sections if previous_date <= d <= target_date]
        new = {**owned, previous_date: own_entries(previous_date, shared)}
        homes = {pr: [d for d in window if pr in new[d]] for pr, _, _ in merged}
    for pr, commit, date in sorted(merged):
        if pr not in refs:
            findings.append(f"{pr.label()} ({commit[:12]}, merged {date} UTC) is in the range but "
                            f"never referenced in {CHANGELOG} at the target")
        elif ordered and not homes.get(pr) and pr in owned.get(previous_date, ()):
            findings.append(f"{pr.label()} ({commit[:12]}, merged {date} UTC) has its own entry, "
                            f"from the previous release's {previous_date} through the target's "
                            f"{target_date}, only in a bullet that {CHANGELOG} at {previous} "
                            f"already holds under `## {previous_date}`, so the notes would repeat "
                            "it or lack it; file a new entry there in a records pull request first")
        elif ordered and not homes.get(pr):
            found = [d for d in sections if pr in owned[d]]
            if found:
                where = f"has its own entry only under {', '.join(f'`## {d}`' for d in found)}"
            elif any(pr in own_entries(d, body) for d, body in ns.sections(lines)):
                where = ("has its own entry only in a repeated dated section, which check 5 "
                         "refuses")
            else:
                where = ("is only mentioned, with no entry of its own (a bullet ending in its "
                         "reference)")
            findings.append(f"{pr.label()} ({commit[:12]}, merged {date} UTC) {where}, not under "
                            f"any section dated from the previous release's {previous_date} "
                            f"through the target's {target_date}; file its entry there in a "
                            "records pull request first")
        if ordered and not previous_date <= date <= target_date:
            findings.append(f"{pr.label()} ({commit[:12]}) merged on {date} UTC, which is not on "
                            "or "
                            f"after the previous release's {previous_date} and on or before the "
                            f"target's {target_date}, so the range's merge dates are out of order")

    if findings:
        return findings, None

    # The release, regenerated from the target.
    # tools/_pr_namespaces.py classifies each merge: a legacy merge, F or before it, goes in the
    # first group, and a development merge, after F, in the second.
    numbers = sorted({pr for pr, _, _ in merged})
    legacy = [pr.number for pr in numbers if pr.namespace == ns.LEGACY]
    development = [pr.number for pr in numbers if pr.namespace == ns.DEVELOPMENT]
    pr_list = pr_groups(legacy, development)
    changelog_url = f"{REPOSITORY}/blob/{tag}/{CHANGELOG}"
    llms, *zip_names, notes_name, sums_name = names(tag)
    # A legacy target reads `legacy PR N`, as every legacy pull request does in the release.
    own = f"legacy PR {own_pr}" if own_pr.namespace == ns.LEGACY else f"PR {own_pr}"
    if previous is None:
        covered = f"up to {target_date} UTC (that date only up to the target)"
        notes = (f"# secureconfig {tag} release notes\n\n"
                 f"This is the first tagged release of secureconfig. Its target commit is "
                 f"`{target}`, the merge of {own} on {target_date} UTC. These notes extract no "
                 f"`{CHANGELOG}` sections: the whole history up to this release is in "
                 f"`{CHANGELOG}` at the tag, {changelog_url}.\n")
        scope = (f"- This is the first tagged release. It covers the history up to the target, "
                 f"{target_date} UTC being the target's date: {target_date} only up to `{target}`, "
                 f"and a merge after the target on that date belongs to the next release. All of "
                 f"it is in `{CHANGELOG}` at the tag.\n")
    else:
        # The section of the previous release's date, which may be the target's date too, is taken
        # when it holds an entry of this release, and then only those entries (THE SHARED
        # SECTION). Each names a pull request merged on that date after the previous target, or
        # one merged after that date and filed under it. With one date for both releases, every
        # range merge is on that date.
        merged_on_previous = any(date == previous_date for _, _, date in merged)
        filed_on_previous = any(pr in shared_named and date != previous_date
                                for pr, _, date in merged)
        taken = {d: body for d, body in sections.items() if previous_date < d <= target_date}
        if shared:
            taken[previous_date] = shared
        dates = sorted(taken, reverse=True)
        start = (f"from {previous_date} UTC after the previous target" if merged_on_previous
                 else f"after {previous_date} UTC")
        covered = (f"on {target_date} UTC, after the previous target and up to this one"
                   if previous_date == target_date else
                   f"{start} up to {target_date} UTC (that date only up to the target)")
        first = (previous_date if merged_on_previous else
                 (datetime.date.fromisoformat(previous_date)
                  + datetime.timedelta(days=1)).isoformat())
        days = (f"UTC date {target_date}" if first == target_date
                else f"UTC dates {first} through {target_date}, both included")
        reach = (f"every merge after the target of {previous}, up to and including this "
                 f"release's own target, on {days}")
        why = [f"merges after the previous target landed on that date and the previous "
               f"release did not cover them"] if merged_on_previous else []
        why += [f"the entry of a pull request in this range is filed under that date"
                ] if filed_on_previous else []
        again_note = (f" The notes include the `{CHANGELOG}` section dated {previous_date}, "
                      f"because {', and '.join(why)}; "
                      f"of that section they hold only the entries that name a pull request "
                      f"merged in this range and that `{CHANGELOG}` at the target of {previous} "
                      f"does not hold."
                      if shared else "")
        # Bullets about where the site is deployed from are reworded first (PUBLIC_REWORDS);
        # the replacements are CHANGELOG text, so the reference rewording below reads them alike.
        public = {}
        reworded = 0
        for d in dates:
            public[d], count = reword_public(taken[d])
            reworded += count
        if reworded:
            copied = (f"copied unchanged except for pull request references and the bullets "
                      f"reworded below. {reworded} "
                      f"{'bullet' if reworded == 1 else 'bullets'} about where the site is "
                      f"deployed {'is' if reworded == 1 else 'are'} reworded here; each keeps "
                      f"what changed and its pull request reference, but not every detail.")
        else:
            copied = "copied unchanged except for pull request references."
        parts = [f"# secureconfig {tag} release notes\n\n"
                 f"Target commit `{target}`, the merge of {own}. These are the sections of "
                 f"`{CHANGELOG}` at the target for {reach}, {copied} "
                 f"On {ns.BOUNDARY_DATE}, pull request numbers started "
                 f"again from a low number, so an older pull request can share its number with "
                 f"a newer one; \"legacy\" marks the older one. Every legacy pull request reads "
                 f"`legacy PR N` here: a `#N` there does in every section, and so does a `PR N` "
                 f"in a section dated before {ns.BOUNDARY_DATE}. A `PR N` in a section dated on "
                 f"or after {ns.BOUNDARY_DATE} was numbered after numbers started again and is "
                 f"kept. A merge after the target on {target_date} belongs "
                 f"to the next release.{again_note}\n"]
        parts += [reword_references("\n".join(public[d]), d) + "\n" for d in dates]
        notes = "\n".join(parts)
        scope = (f"- It covers {reach}. A merge after the target on {target_date} belongs to the "
                 f"next release.{again_note}\n")
    body = (f"secureconfig {tag} is a checksummed snapshot of `main` at `{target}`, the merge "
            f"of {own}.\n\n"
            f"- Tag `{tag}`. `VERSION` and the plugin version at the target are both "
            f"`{version}`.\n"
            f"- A release targets a commit at or after the merge of legacy PR 1194, the "
            f"first merge on `main` whose `.github/workflows/checks.yml` has the "
            f"`workflow_dispatch` trigger. Before the release was cut, the publisher confirmed "
            f"online that check run {gates_run}, a gates check in the project's development "
            f"environment, is from a run of the whole suite whose "
            f"event is `workflow_dispatch` and whose branch is `release-check/{tag}`, a "
            f"branch pushed at the target and kept rather than deleted, and that it "
            f"succeeded on exactly the target commit. These are the publisher's confirmations; "
            f"the offline release check records the id and does not verify them.\n"
            + scope +
            f"- Pull requests merged in that range ({len(numbers)}). {pr_list}\n"
            f"- The full notes are the `{notes_name}` asset, and the history is in "
            f"`{CHANGELOG}` at the tag: {changelog_url}.\n"
            f"- The `{llms}` asset is the committed `site/llms-full.txt` at the target, "
            f"unchanged. Its repository links point at `main`, not at this tag, so they follow "
            f"the moving branch.\n"
            + "".join(f"- The `{name}` asset is {kind.description}.\n"
                      for name, kind in zip(zip_names, kinds(tag[1:]))) +
            f"- `{sums_name}` covers each of the other assets; check a download with "
            f"`sha256sum -c {sums_name}`.\n")
    # Fail closed: a bullet that still names where the site is deployed from, such as one that
    # is new, edited or reordered since PUBLIC_REWORDS was written, stops the release, and the
    # finding gives its line, never the name.
    named = [f"{where} line {number} names the site's deployment source; add its bullet to "
             "PUBLIC_REWORDS"
             for where, text in ((notes_name, notes), ("the release body", body))
             for number in site_name_lines(text)]
    if named:
        return named, None
    try:
        first_build = archives(root, target, tag)
        second_build = archives(root, target, tag)
    except ArchiveError as exc:
        return [f"the release's zips cannot be built from the target: {exc}"], None
    differ = [name for (name, data), (_, again) in zip(first_build, second_build) if data != again]
    if differ:
        return [f"two builds of {name} from the target differ, so it is not reproducible here"
                for name in differ], None
    files = [(llms, at_target(root, target, "site/llms-full.txt")),
             *first_build,
             (notes_name, notes.encode("utf-8"))]
    files.append((sums_name, sums(files)))
    warnings = [f"{notes_name} line {number} keeps {token!r} as written, a shape the rewording "
                "to `PR N` does not read; it may be a pull request reference"
                for number, token in leftover_references(notes)]
    warnings += [f"{CHANGELOG} line {number} at the target is left out of the notes: {CHANGELOG} "
                 f"at {previous} does not hold it as written, but its reference names no pull "
                 "request merged in this range, so it is read as an earlier release's entry, "
                 "reworded or filed late"
                 for number in left_out]
    release = {"body": body.encode("utf-8"), "files": files, "prs": numbers,
               "covered": covered, "previous": previous, "warnings": warnings}
    return [], release


PLATFORM_ADVICE = ("build it on Linux or macOS, where the kernel and the C library offer that "
                   "rename")


def no_rename(why, advice=PLATFORM_ADVICE):
    """The CannotCheck, returned for the caller to raise, for a platform that cannot publish the
    release directory in one step; advice says what to do instead and depends on the cause:
    another platform (the default) when the platform is unsupported or ctypes or its C library
    cannot be imported or loaded, other advice when the C library lacks the function or the call
    fails with ENOSYS, as when the kernel or a sandbox refuses it."""
    return CannotCheck(f"{why}, so --build cannot publish the release directory in one step "
                       f"without replacing an existing entry; {advice}")


def no_file_system_rename(code, destination):
    """The NoFileSystemRename for a file system that refuses the one-step rename with errno name
    code (EINVAL, ENOTSUP or EOPNOTSUPP): the platform has the rename, but the file system holding
    destination (NFS, FUSE or another network or user-space one) cannot do it."""
    return NoFileSystemRename(f"the file system holding {destination.parent} cannot do the rename "
                              f"that refuses an existing destination ({code}), so --build cannot "
                              "publish the release directory in one step without replacing an "
                              "existing entry; build it on a local file system, such as ext4, "
                              "XFS, Btrfs or APFS")


def rename_function():
    """(name, function): the C library's rename that refuses an existing destination, renameat2()
    on Linux and renamex_np() on macOS, or no_rename() raised. The platform is decided before
    ctypes is imported or the C library is loaded, so Windows and every other platform stop with
    no_rename(), and so does a failed import or load of any kind (on Windows ctypes.CDLL(None)
    raises TypeError, not OSError). install() calls this before it writes anything."""
    if sys.platform.startswith("linux"):
        name = "renameat2"
    elif sys.platform == "darwin":
        name = "renamex_np"
    else:
        raise no_rename(f"this platform ({sys.platform}) offers no rename that refuses an "
                        "existing destination")
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        function = getattr(libc, name)
    except AttributeError:
        raise no_rename(f"the C library here has no {name}()",
                        f"use a C library that provides {name}()") from None
    except Exception as exc:  # noqa: BLE001 - ImportError, OSError, TypeError and the like
        raise no_rename(f"the C library cannot be loaded ({type(exc).__name__}: {exc})") from None
    return name, function


def rename_noreplace(source, destination, found=None):
    """Rename source to destination in one step, refusing any existing destination, an empty
    directory included, with found, or rename_function() when found is None. os.rename() would
    replace an empty directory, so it is not used. A kernel without that rename makes the call
    fail with ENOSYS, which raises no_rename(); a file system without it makes the call fail with
    EINVAL, ENOTSUP or EOPNOTSUPP, which raises no_file_system_rename()."""
    name, function = found or rename_function()
    import ctypes
    function.restype = ctypes.c_int
    src, dst = os.fsencode(source), os.fsencode(destination)
    if name == "renameat2":
        function.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
                             ctypes.c_uint)
        done = function(AT_FDCWD, src, AT_FDCWD, dst, RENAME_NOREPLACE)
    else:
        function.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
        done = function(src, dst, RENAME_EXCL)
    if done != 0:
        code = ctypes.get_errno()
        if code == errno.ENOSYS:
            # The C library has the function, so the kernel or a sandbox refused the system call.
            raise no_rename("the kernel here, or a sandbox around this process, refused the "
                            "rename that refuses an existing destination (ENOSYS)",
                            "run it outside any sandbox that blocks that system call, on a "
                            "kernel that provides it")
        # Read at call time, and named here, since macOS numbers EOPNOTSUPP apart from ENOTSUP.
        unsupported = [spelled for spelled in ("EINVAL", "ENOTSUP", "EOPNOTSUPP")
                       if getattr(errno, spelled) == code]
        if unsupported:
            raise no_file_system_rename(unsupported[0], Path(destination))
        raise OSError(code, os.strerror(code), str(destination))


def sync_directory(path):
    """fsync() a directory, so the entries made in it so far survive a crash or power loss."""
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def check_syncable(path):
    """Open the directory path as sync_directory() does, fsync() it and close it again, writing
    nothing, so a platform or directory that cannot be opened or fsynced as a directory stops
    --build before it writes."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    except OSError as exc:
        raise CannotCheck(f"{path} cannot be opened as a directory to fsync it ({exc}), so "
                          "--build cannot make the release directory durable; nothing was "
                          "written") from None
    try:
        os.fsync(descriptor)
    except OSError as exc:
        raise CannotCheck(f"{path} cannot be fsynced as a directory ({exc}), so --build cannot "
                          "make the release directory durable; nothing was written") from None
    finally:
        os.close(descriptor)


class Interrupted(KeyboardInterrupt):
    """--build was interrupted (SIGINT) after the parent was probed; staging is the staging
    directory still left, or None when none is, and placed is the release directory when the
    rename had already put it in place, its parent's fsync not confirmed, or None. main() prints
    one FAIL line and exits 130."""

    def __init__(self, staging, placed=None):
        super().__init__(staging, placed)
        self.staging, self.placed = staging, placed


def write_file(path, data):
    """Write one file of the release directory and fsync() it; install() calls this for each
    file."""
    with open(path, "xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def install(directory, release):
    """Write the release directory all or nothing (THE RELEASE DIRECTORY).

    Covered: the rename is found and the parent opened and fsynced as a directory before anything
    is written, so a platform or parent without them stops with nothing written; an exception
    during a write or the rename removes the staging directory, and the destination only ever
    appears complete, through one rename that refuses an existing entry. Each file and the
    staging directory are fsynced before that rename and the parent after it, so on Linux a crash
    or power loss after a reported success cannot leave empty or truncated files. A parent that
    cannot be fsynced after the rename raises NotDurable, with the complete destination left in
    place. A KeyboardInterrupt (SIGINT) from the staging directory's creation to the rename
    removes the staging directory and raises Interrupted naming it only when it is still left;
    SIGINT is blocked from just before each staging mkdir() until that mkdir() has returned or
    failed and, when it made the directory, staging records it; the old mask is then restored.
    So an entry that already had that name is neither removed nor named, and an interrupt while
    a stalled mkdir() runs takes effect only after that. A second interrupt during that removal
    stops it, and Interrupted then names what is left. One that lands after the rename, during
    the parent's fsync included, raises Interrupted naming the destination as in place but not
    confirmed durable. The destination is named so only after this call's own rename returned,
    never when the rename was not called or failed, as when another entry appeared at the
    destination; such an entry is neither named nor removed.
    Not covered: a SIGKILL, a SIGTERM, a crash or a power loss during the write can leave the
    staging directory behind (never a partial destination), and no later run removes it.
    On macOS fsync() does not flush the drive's own write cache (no F_FULLFSYNC is issued)."""
    if os.path.lexists(directory):
        raise CannotCheck(f"{directory} already exists; --build writes only a new release "
                          "directory and has left the existing entry as it was")
    parent = directory.parent
    found = rename_function()
    # Opened and fsynced as sync_directory() will, so a parent that cannot be stops here, before
    # the staging directory exists.
    check_syncable(parent)
    staging = None
    # install_staged() marks the rename as called, and as failed, so an interrupt never names an
    # entry at directory that its own rename did not put there.
    progress = {}
    try:
        # SIGINT is blocked in this thread, the only one the check runs, from just before each
        # mkdir() until that mkdir() has returned or failed and, when it made the directory,
        # staging records it; the finally then restores the old mask. A SIGINT sent meanwhile
        # stays pending until that restore, so KeyboardInterrupt comes before the mkdir() or
        # after staging is set, never between, and staging names only a directory made here.
        unheld = signal.pthread_sigmask(signal.SIG_BLOCK, ())
        for _ in range(100):
            candidate = parent / f".{directory.name}.staging-{secrets.token_hex(8)}"
            try:
                signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
                candidate.mkdir()
                staging = candidate
                break
            except FileExistsError:
                continue  # not ours
            except OSError as exc:
                if exc.errno == errno.ENAMETOOLONG:
                    raise CannotCheck(f"the staging directory name {candidate.name!r}, 26 "
                                      f"characters longer than {directory.name!r}, is too long "
                                      "here; use a shorter --dir name") from None
                raise
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, unheld)
        else:
            raise CannotCheck(f"no unused staging directory name was found in {parent}")
        install_staged(staging, directory, release, found, progress)
    except KeyboardInterrupt:
        # Python acts on SIGINT only after a C call returns, so an interrupt during the rename
        # lands after it: the staging directory is gone and the destination is in place. Only a
        # rename that was called and did not fail put it there; otherwise an entry at directory
        # is not ours, and it is neither named nor removed.
        if (progress.get("renaming") and not progress.get("failed")
                and staging is not None and not os.path.lexists(staging)
                and os.path.lexists(directory)):
            raise Interrupted(None, directory) from None
        if staging is not None:
            try:
                shutil.rmtree(staging, ignore_errors=True)
            except KeyboardInterrupt:
                pass  # a second interrupt stops the removal; what is left is named below
        left = staging if staging is not None and os.path.lexists(staging) else None
        raise Interrupted(left) from None
    try:
        sync_directory(parent)
    except KeyboardInterrupt:
        raise Interrupted(None, directory) from None
    except OSError as exc:
        raise NotDurable(f"{directory} is in place and complete, but its parent could not be "
                         f"fsynced ({exc}), so it is not confirmed durable; a crash now could "
                         "still lose it") from None


def install_staged(staging, directory, release, found, progress):
    """Write the release into the new staging directory and rename it to directory in one step;
    install() calls this. An Exception removes the staging directory before it propagates, as a
    CannotCheck when the directory is still left; a KeyboardInterrupt or other BaseException
    propagates without removing it, and install() handles a KeyboardInterrupt. progress, a dict,
    gets "renaming" set to True just before the rename is called and "failed" set to True first
    thing when an Exception is caught, so install() names directory as in place only after its
    own rename returned."""
    try:
        (staging / "assets").mkdir()
        write_file(staging / "body.md", release["body"])
        for name, data in release["files"]:
            write_file(staging / "assets" / name, data)
        sync_directory(staging / "assets")
        sync_directory(staging)
        progress["renaming"] = True
        rename_noreplace(staging, directory, found)
    except Exception as exc:  # a KeyboardInterrupt is install()'s to handle
        progress["failed"] = True
        shutil.rmtree(staging, ignore_errors=True)
        if os.path.lexists(staging):
            raise CannotCheck(f"{exc}; the staging directory {staging} could not be removed "
                              "either, so remove it by hand") from exc
        raise


def examined(path):
    """(kind, lstat() result) for the entry at path itself, the result None when it is
    missing; the kinds and errors are entry()'s."""
    try:
        status = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return "missing", None
    mode = status.st_mode
    if stat.S_ISLNK(mode):
        return "symlink", status
    if stat.S_ISDIR(mode):
        return "directory", status
    return ("regular" if stat.S_ISREG(mode) else "other"), status


def entry(path):
    """The kind of the entry at path itself, never following a final symbolic link: "missing",
    "symlink", "directory", "regular" or "other". A path under a regular file or FIFO (ENOTDIR)
    is "missing". Any other OSError from lstat(), such as EACCES, propagates: the check could
    not run, so main() exits 2."""
    return examined(path)[0]


# The errnos an O_NOFOLLOW open() gives on a final symbolic link: ELOOP (Linux, macOS, POSIX),
# EMLINK (FreeBSD) and EFTYPE (NetBSD), each only where the platform defines it.
LINK_ERRNOS = frozenset(getattr(errno, name) for name in ("ELOOP", "EMLINK", "EFTYPE")
                        if hasattr(errno, name))
# The errnos open() gives on a socket swapped in after the lstat(): ENXIO (Linux, POSIX) and
# EOPNOTSUPP (macOS, BSDs), each only where the platform defines it.
SPECIAL_ERRNOS = frozenset(getattr(errno, name) for name in ("ENXIO", "EOPNOTSUPP")
                           if hasattr(errno, name))


def swapped_kind(path):
    """The kind a second lstat() shows for path itself, as after a socket or another entry is
    swapped in: "missing", "symlink", "directory" or "other". None when it shows a regular file,
    or when that lstat() raises any OSError. read_regular() asks this only when an open() fails
    with EOPNOTSUPP, which is read as this kind when it is not None and otherwise propagates (the
    check could not run); ENXIO is always "other" without asking."""
    try:
        kind = examined(path)[0]
    except OSError:
        return None
    return None if kind == "regular" else kind


def read_regular(path):
    """(kind, bytes) for one file of the release directory, the bytes None unless kind is
    "regular"; the kinds are entry()'s and "changed". The file is opened without following a final
    symbolic link (O_NOFOLLOW where the platform has it, with O_NONBLOCK so a FIFO swapped in cannot
    hang the check). Where the platform has O_NOFOLLOW, it refuses a link swapped in after the
    lstat(): the open fails (ELOOP, or EMLINK on FreeBSD and EFTYPE on NetBSD) and the entry is
    "symlink", not read through. An open() failing with ENOENT or ENOTDIR is "missing", and one
    failing with ENXIO, as on a socket swapped in, is "other". One failing with EOPNOTSUPP is read
    as the kind a second lstat() shows, unless that lstat() shows a regular file or fails, when
    the error propagates. fstat() then refuses a directory swapped in as "directory" and anything
    else that is not a regular file, such as a FIFO, as "other". A regular file whose st_dev and
    st_ino differ from the lstat()'s was swapped in after it and is not read: it is "symlink" when
    a second lstat() shows a link, as one followed without O_NOFOLLOW would be, and "changed"
    otherwise, as when another regular file is renamed over it. Any other OSError from lstat(),
    open(), fstat() or read(), such as EACCES, propagates, naming path when it names no file: the
    check could not run, so main() exits 2."""
    kind, before = examined(path)
    if kind != "regular":
        return kind, None
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
             | getattr(os, "O_BINARY", 0))
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        if exc.errno in LINK_ERRNOS:
            return "symlink", None
        if exc.errno in (errno.ENOENT, errno.ENOTDIR):
            return "missing", None
        if exc.errno == getattr(errno, "ENXIO", None):
            return "other", None
        if exc.errno in SPECIAL_ERRNOS:
            swapped = swapped_kind(path)
            if swapped is not None:
                return swapped, None
        raise
    try:
        try:
            # fstat() before fdopen(), which refuses a directory with IsADirectoryError.
            after = os.fstat(descriptor)
            if stat.S_ISDIR(after.st_mode):
                return "directory", None
            if not stat.S_ISREG(after.st_mode):
                return "other", None
            if (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino):
                # A link followed without O_NOFOLLOW, or a regular file renamed over it.
                return ("symlink" if examined(path)[0] == "symlink" else "changed"), None
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                return "regular", stream.read()
        finally:
            os.close(descriptor)
    except OSError as exc:
        if exc.filename is None:
            exc.filename = os.fspath(path)
        raise


LINKED = "a symbolic link; the release directory must hold the file itself"
CHANGED = "changed while being read, so it was not read; run the check again"


def compare(directory, release):
    """Findings for checks 7 and 8: the release directory against the regenerated release.

    `body.md`, `assets/` and each file under it must be the entry itself: a symbolic link is one
    finding naming it, even when its target holds the right bytes, and nothing is read through
    it. The directory itself (--dir) may be a symbolic link. A --dir or assets/ that is missing
    or is not a directory is one finding naming it, and nothing under it is compared. A body.md
    or named asset that is missing, or is a directory, FIFO or other non-regular file, is one
    finding naming it, and SHA256SUMS adds none for it; so is one that read_regular() finds
    "changed", swapped for another regular file after its lstat(). An open() failing with
    EOPNOTSUPP is read as the kind a second lstat() shows, with that kind's finding above; it
    propagates when that lstat() shows a regular file or fails. Any other OSError examining,
    listing or reading any of them, such as EACCES, propagates: the check could not run, so
    main() exits 2, not 1."""
    findings = []
    try:
        top = os.stat(directory).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return [f"{directory} is missing; the release directory must be a directory, so "
                "nothing under it was compared"]
    if not stat.S_ISDIR(top):
        return [f"{directory} is not a directory; the release directory must be one"]
    body_path = directory / "body.md"
    kind, body = read_regular(body_path)
    if kind == "symlink":
        findings.append(f"{body_path} is {LINKED}")
    elif kind == "changed":
        findings.append(f"{body_path} {CHANGED}")
    elif kind in ("directory", "other"):
        findings.append(f"{body_path} is not a regular file")
    elif body is None:
        findings.append(f"{body_path} is missing")
    elif body != release["body"]:
        findings.append(f"{body_path} differs from the body regenerated from the target, so its "
                        "pull request list or a stated fact does not match the range")
    assets = directory / "assets"
    assets_kind = entry(assets)
    if assets_kind == "symlink":
        findings.append(f"{assets} is a symbolic link; the release directory must hold the "
                        "assets/ directory itself, so nothing under it was read")
        return findings
    if assets_kind == "missing":
        findings.append(f"{assets} is missing; the release directory must hold the assets/ "
                        "directory, so nothing under it was compared")
        return findings
    if assets_kind != "directory":
        findings.append(f"{assets} is not a directory; the release directory must hold the "
                        "assets/ directory itself, so nothing under it was read")
        return findings
    expected = dict(release["files"])
    present = sorted(os.listdir(assets))
    for name in present:
        if name not in expected:
            findings.append(f"{assets / name} is not a release asset")
    contents = {}
    # Missing or not regular files, each with its one finding above, so SHA256SUMS adds none.
    linked = set()
    for name, data in release["files"]:
        path = assets / name
        kind, contents[name] = read_regular(path)
        if kind == "symlink":
            linked.add(name)
            findings.append(f"{path} is missing or not a regular file: it is {LINKED}")
        elif kind == "changed":
            linked.add(name)
            findings.append(f"{path} {CHANGED}")
        elif kind in ("directory", "other"):
            linked.add(name)
            what = {"directory": "it is a directory",
                    "other": "it is a FIFO or other special file"}[kind]
            findings.append(f"{path} is missing or not a regular file: {what}")
        elif contents[name] is None:
            linked.add(name)
            findings.append(f"{path} is missing or not a regular file")
        elif contents[name] != data:
            findings.append(f"{path} differs from its rebuild from the target")
    sums_name = release["files"][-1][0]
    sums = contents.get(sums_name)
    if sums is not None:
        for line in sums.decode("ascii", "replace").splitlines():
            digest, _, name = line.partition("  ")
            if name in linked:
                continue  # already its one finding above; never verified through it
            if name not in expected or name == sums_name or contents.get(name) is None:
                findings.append(f"{sums_name} names {name!r}, which is not a release asset here")
            elif hashlib.sha256(contents[name]).hexdigest() != digest:
                findings.append(f"{sums_name} does not verify {name}")
    return findings


def suite(root, target):
    """Findings for check 9, the accepted Python SKIP's match, and the reported shellcheck."""
    with tempfile.TemporaryDirectory(prefix="release-check.") as directory:
        tree = Path(directory) / "tree"
        git(root, "worktree", "add", "--detach", "--quiet", str(tree), target)
        try:
            # One stream, in the order written, so the last line is the suite's last line.
            done = subprocess.run(["bash", SUITE], cwd=tree, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors="replace",
                                  env=suite_environment(tree), timeout=7200)
        except (OSError, subprocess.SubprocessError) as exc:
            return [f"{SUITE} could not run in a worktree of the target: {exc}"], None, None
        finally:
            git(root, "worktree", "remove", "--force", str(tree))
            git(root, "worktree", "prune")
    lines = done.stdout.splitlines()
    python = next((m for m in (PYTHON_SKIP.fullmatch(line.rstrip()) for line in lines) if m),
                  None)
    bad = [line.strip() for line in lines
           if line.startswith("  FAIL  ")
           or (line.startswith("  SKIP  ") and line.rstrip() not in ALLOWED_SKIPS
               and not PYTHON_SKIP.fullmatch(line.rstrip()))]
    last = next((line for line in reversed(lines) if line.strip()), "")
    shell = next((m for m in (SHELL_PASS.fullmatch(line.rstrip()) for line in lines) if m),
                 None)
    if done.returncode or last != SUITE_PASS or bad:
        detail = "; ".join(bad[:5]) or (last[:200] or "no output")
        finding = (f"{SUITE} in a worktree of the target exited {done.returncode} with "
                   f"{len(bad)} FAIL or SKIP lines, last line {last[:80]!r}: {detail}")
    elif not shell:
        finding = (f"{SUITE} in a worktree of the target printed no shell-block pass line "
                   "naming a shellcheck version, so its bash blocks are not shown to have been "
                   "linted")
    else:
        return [], python, shell.group(1)
    return [finding], None, None


def asset_names(arguments):
    """THE ASSET NAMES in the module docstring: arguments is the whole argument list, which must be
    exactly `--asset-names` and a tag TAG_SHAPE fully matches, so trailing text or a newline is
    refused; the exit status."""
    if len(arguments) != 2 or arguments[0] != ASSET_NAMES:
        print(f"usage: check_release.py {ASSET_NAMES} v<X.Y.Z>, with no other argument",
              file=sys.stderr)
        return 2
    tag = arguments[1]
    if not TAG_SHAPE.fullmatch(tag):
        print(f"the tag {tag!r} is not v plus major.minor.patch: three runs of ASCII digits "
              "joined by '.', each 0 or with no leading zero", file=sys.stderr)
        return 2
    try:
        found = names(tag)
    except CannotCheck as exc:
        print(f"cannot give the asset names: {exc}", file=sys.stderr)
        return 2
    data = "".join(f"{name}\n" for name in found)
    try:
        if sys.stdout is None:
            # Python sets sys.stdout to None when it starts with descriptor 1 closed.
            raise OSError(errno.EBADF, "stdout is closed")
        binary = getattr(sys.stdout, "buffer", None)
        if binary is None:
            sys.stdout.write(data)
            sys.stdout.flush()
        else:
            sys.stdout.flush()
            binary.write(data.encode("ascii"))
            binary.flush()
    except OSError as exc:
        print(f"cannot write the asset names to stdout: {exc}", file=sys.stderr)
        if sys.stdout is not None:
            # As Python's signal documentation advises for EPIPE: bytes left in the buffer would
            # fail again at the exit flush, so point the descriptor at os.devnull first.
            try:
                devnull = os.open(os.devnull, os.O_WRONLY)
                try:
                    os.dup2(devnull, sys.stdout.fileno())
                finally:
                    os.close(devnull)
            except (OSError, ValueError):
                pass
        return 2
    return 0


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    if any(argument == ASSET_NAMES or argument.startswith(f"{ASSET_NAMES}=")
           for argument in arguments):
        return asset_names(arguments)
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog=f"{ASSET_NAMES} v<X.Y.Z>, given alone, prints the release's asset names instead "
               "(THE ASSET NAMES in the module docstring)")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--main", default="main",
                        help="the branch whose first-parent chain holds the target")
    parser.add_argument("--target", required=True,
                        help="the full id of the pull request's merge commit or squash commit")
    parser.add_argument("--tag", required=True, help="the new tag, v plus VERSION at the target")
    first = parser.add_mutually_exclusive_group(required=True)
    first.add_argument("--previous", help="the previous release's tag")
    first.add_argument("--first", action="store_true", help="this is the first release")
    parser.add_argument("--gates-check-run", required=True,
                        help="the id of the target's gates check run, found online; printed only")
    parser.add_argument("--dir", required=True, type=Path,
                        help="the release directory, holding body.md and assets/")
    parser.add_argument("--build", action="store_true",
                        help="write the release directory, which must not exist, then stop")
    args = parser.parse_args(argv)
    root = args.repo.resolve()
    try:
        findings, release = examine(root, args.main, args.target, args.tag, args.previous,
                                    args.gates_check_run)
        warnings = [f"  warn  {warning}" for warning in (release or {}).get("warnings", [])]
        if not findings and args.build:
            directory = args.dir
            install(directory, release)
            # Only after install() returns: when it raises, NotDurable included, --build prints
            # its one FAIL line and nothing else.
            for line in warnings:
                print(line)
            print(f"  ok    built {args.tag} at {args.target[:12]} into {directory}: "
                  f"{len(release['prs'])} pull requests; checks 1 to 6 passed, and the release "
                  "is not yet checked: run again without --build")
            return 0
        for line in warnings:
            print(line)
        if not findings:
            findings = compare(args.dir, release)
        suite_ran = False
        python = shellcheck = None
        if not findings and not args.build:
            findings, python, shellcheck = suite(root, args.target)
            suite_ran = True
    except Interrupted as exc:
        if exc.placed is not None:
            left = (f"{exc.placed} is in place and complete, but its parent's fsync was not "
                    "confirmed, so it is not confirmed durable; a rerun refuses it as existing")
        elif exc.staging is not None:
            left = f"the staging directory {exc.staging} is left, remove it by hand"
        else:
            left = "nothing was left"
        print(f"  FAIL  --build was interrupted; {left}")
        return 130
    except NotDurable as exc:
        print(f"  FAIL  {exc}")
        return 2
    except (CannotCheck, OSError, UnicodeError) as exc:
        print(f"  FAIL  cannot check the release candidate: {exc}")
        return 2
    if findings:
        for finding in findings:
            print(f"  FAIL  {finding}")
        if not suite_ran and not args.build:
            print(f"  FAIL  {args.tag} refused; {SUITE} was not run because an earlier check "
                  "failed")
        return 1
    dated = ("each one with its own entry in a section dated within the release's window"
             if release["previous"] else "dating not checked for a first release")
    runtime = ""
    if python:
        runtime = (f" Local python3 {python.group(1)} differed from CI's pinned PYTHON_VERSION "
                   f"{python.group(2)}, so CI's pinned Python is covered by the online gates "
                   "check on the target, which the procedure records.")
    runtime += (f" Its shell-block gate reported shellcheck {shellcheck}, which this check does "
                "not compare with CI's pinned SHELLCHECK_VERSION; CI's pinned shellcheck is "
                "covered by the online gates check on the target.")
    print(f"  ok    {args.tag} at {args.target[:12]}: {len(release['prs'])} pull requests "
          f"merged {release['covered']}, all in {CHANGELOG}, {dated}; notes, body and "
          f"assets match a rebuild of the target and {SUITE} passed in its worktree.{runtime} "
          f"The online gates result, check run {args.gates_check_run}, is recorded, not "
          "verified: confirm it on GitHub before publishing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
