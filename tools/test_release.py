#!/usr/bin/env python3
"""Cases for check_release.py.

Each case builds a throwaway git repository whose first-parent history is a run of pull
request merges with fixed UTC committer dates, each carrying VERSION, plugin/plugin.json,
site/llms-full.txt, CHANGELOG.md and a stub tools/run_all_checks.sh, so the check is exercised
against real history, real `git archive` output and a real `git worktree`, not a stubbed one.
The stub suite stands in for the gate suite and prints its pass line, a FAIL, a SKIP or
nothing, as each case needs.

A release is built with --build and then checked, as the procedure does. Each refusal has a
passing twin that differs only in its defect: the two clean releases below, a first one and a
later one, are the twins, and each finding case changes one thing about them. Every case runs
the shipped entry point under `python3 -I -B`.

Most fixtures land each pull request as one commit with a merge commit's subject. One fixture
lands #10 to #12 as real two-parent merges and #13 and #14 as squash commits whose subjects end
in `(#N)`, as main's history holds both shapes once the repository moves to squash merges.
Releases of a merge commit before the move, of a squash commit across it and of a squash commit
after it pass, and a target on main whose subject has neither shape is refused.

The zips are read from the clean later release, and two builds give byte-equal zips. The skill
zip holds exactly the files git records under `plugin/skills/secureconfig/` at the target, under
one top-level folder `secureconfig/` with `SKILL.md` at `secureconfig/SKILL.md` and no file at
the zip's root, and the plugin zip exactly those under `plugin/`, in sorted order and with equal
bytes. Each entry has the mode 0644, or 0755 for the fixture's executable script,
the date 1980-01-01, create_system 3, no extra field and no directory entry. No asset name,
names() entry or SHA256SUMS line has a `-latest` or `.tar.gz` name. A publisher git config with
tar.umask 0777 changes no asset's bytes. A changed zip, a latest-named file or a `.tar.gz` file
among the assets, a SHA256SUMS line naming a latest zip and a target with no skill `SKILL.md`
are refused. So are a VERSION that is not major.minor.patch, such as one with a leading zero
(check 2: exit 1 with a well-shaped tag, exit 2 with the tag `v` plus it), and a skill folder
that breaks a chat skill upload limit: a second `SKILL.md`, a `.claude-plugin/` entry or 201
files; 200 files pass. A first release of 1.0.0, 0.0.0 or 1.1.0 passes, a release of 1.1.0
after v1.0.1604 passes, and one of 1.0.1604 after v1.1.0 is refused, since tags compare as
(major, minor, patch) tuples; v1.0.999 does not displace v1.0.1604 as the highest tag.

A symlinked body.md whose target holds the right bytes, a symlinked asset, SHA256SUMS or assets/
directory whose target holds other bytes, and a dangling body.md, asset, SHA256SUMS or assets/
link are each refused with one finding naming the path, so nothing is read through the link; a
--dir that is itself a symbolic link to a clean release directory passes. An assets/ or
--dir that is a regular file or FIFO, a body.md or named asset that is a directory or FIFO, and
an extra symbolic link under assets/ are each refused with one finding naming the path. An
asset that cannot be opened (EACCES) and a body.md whose fstat() fails are exit 2, since the
check could not run. In-process, with lstat() patched to hide a link or a directory,
read_regular() still refuses it and compare() reads nothing through it, and an EACCES from
lstat(), open() or listing assets/, or an EIO from fstat() or read(), is raised (exit 2). An
open() failing with EOPNOTSUPP after the file is removed, or replaced by a symbolic link or a
directory, is read as that kind and gives its one finding (exit 1).

One more fixture's first release is at FLAT_SINCE (1.1.0), the first version that carries the
flat skill zip, and it is built and checked end to end as well. It passes only with six assets:
its SHA256SUMS lists five, the flat zip between the skill zip and the plugin zip, as names()
does. The flat zip holds exactly the skill folder's files at its root, under the same zip rules,
and body.md describes it between the two others. A missing flat zip and one changed after the
build are refused.

tools/_archives.py and names() are also called in-process. archive_name() refuses a latest name,
and names() refuses one itself when archive_name() lets it through; archive_name() also refuses
a version with a leading zero or another form, and takes any major.minor.patch version.
version_key() sorts versions part by part, 1.1.0 above 1.0.1604, and TAG_SHAPE reads only `v`
plus such a version. Under `python3 -I -B`, `--asset-names v1.1.0` prints the six names and
`--asset-names v1.0.1422` the five pre-flat names, each exactly names() one per LF-ended line,
with exit 0; the tags `1.1.0`, `V1.1.0`, `vv1.1.0`, `v01.1.0`, `v1.1`, `v1.1.0x` and `v1.1.0`
plus a newline, an extra argument, and the `--asset-names=TAG` form, alone or with another option,
each give exit 2, one stderr line and nothing on stdout. So does a version part of 4301 digits,
past int()'s limit, for which names() also raises CannotCheck in-process, and a stdout pipe whose
reader has gone or a closed stdout gives exit 2, one stderr line and no traceback. In the tar
stream, a symbolic or hard link, an
absolute path, an empty, `.` or `..` component, a path given twice, and bytes that are not a tar
stream or are cut short are refused.
The chat limits are also called in-process, the file count at 200 and 201 files, and the plugin
zip is held to none of them. They refuse the old layout, `SKILL.md` at the zip's root, and any
top-level entry beside `secureconfig/`, and any path that is not a file under that folder. A
Kind whose folder is neither empty nor one name ending in `/` is refused, while an empty folder
is accepted, on a chat_upload kind too (the flat skill zip's shape). A skill build whose
`SKILL.md` front matter `name:` is not the folder's name is refused. Entries
given out of order come out sorted, and
create_system is 3 even where ZipInfo's default is 0.

The repository's own icons are checked in-process too: plugin/plugin.json's "icon" names a file
inside the plugin, agents/openai.yaml's icon_small and icon_large name files relative to the
skill root, openai.yaml is exactly an `interface:` block of its six documented keys, and the skill
zip built from the tracked skill folder holds both icons and openai.yaml within the 200-file
limit. A non-string icon value is refused, not raised. When `git ls-files` cannot list the
tracked skill folder, as outside a git work tree, the run stops at once with one line naming the
git failure. A SKILL.md `name:` is read bare or inside one matching pair of quotes only.

A release may share the previous release's UTC date. same_date_cases() passes one with a merge of
its own, whose notes hold each entry of that merge and none the previous release published, and a
range over two dates that starts on the shared one. It refuses one with no merge of its own, one
whose target is the previous release's commit, one whose previous release is not an ancestor, an
entry under the shared date that names no release's pull request, and a merge whose only entry the
previous release already held. A target dated before the previous release stays refused.

The body and notes write `PR N`, never `#N`. The notes reword each pull request reference in
the sections they copy, `[PR #450](...)` and `pull request #N` included, never as `PR PR N`, and
keep anchors and character references; a kept `#N` is a `warn` line with exit 0. The body lists
the range's merges in two groups labelled by namespace, legacy merges and development merges,
and leaves out an empty group. The first release's body names the branch `release-check/v1.0.11`
as pushed at the target and kept, and holds none of the earlier wording that called it temporary
and said it was deleted.

The notes reword a bullet whose line's SHA-256 PUBLIC_REWORDS lists, and only that exact line,
and say how many they reworded; with none, the notes paragraph is unchanged. site_name_lines()
finds a fixture name by its digest in its plain, upper-case, hyphen and URL forms. It also finds
it through each bypass the reviews named: a Markdown escape, fullwidth, long-s, ligature,
Cyrillic and combining-mark letters, a zero-width space, a soft hyphen, U+2010 and an en dash.
So too a space or dot between its words, a suffix, an HTML character reference,
percent-encoding (also doubled), backslash escapes and a line break. A release whose notes still
hold the name is refused with a finding naming the notes line and PUBLIC_REWORDS, and builds
nothing. named_tracked() finds the name in a tracked file's path, a symlink's target, a file
holding a NUL byte, a file that is not UTF-8 and a tracked file missing from the work tree, and
not in the records. In the checkout, each PUBLIC_REWORDS digest matches exactly one CHANGELOG.md
line, which names the site by the default digest, and each rewording keeps that line's trailing
reference and passes tools/check_changelog_bullets.py. No line of a section release notes copy
names the site once reworded, and no tracked file path or content outside CHANGELOG.md,
DECISIONS.md, DONE.md and TODO.md holds the name. These cases match by digest, so this file does
not spell the name.

The check's git calls are called in-process with a hostile caller environment: planted GIT_DIR,
GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY and other GIT_ variables, a refs/replace/ ref, and a user
configuration whose tar.umask is 0777 and whose core.hooksPath holds a post-checkout hook change
no result of git(), succeeds() or suite(), and the suite inherits no GIT_ variable from the
caller. User attributes and global excludes files, and the repository's own core.attributesFile,
core.excludesFile, post-checkout hook and core.fsmonitor, change neither git()'s archive, its
worktree add nor its status, and the suite's git reads no user attributes or excludes.
GIT_ATTR_NOSYSTEM is set. No git the check starts gets a safe.directory, so a repository that git
treats as owned by another user is refused: git() and succeeds() raise CannotCheck naming its
owner, and the repository's own smudge filter does not run. Given that repository's top level or
a subdirectory, the entry point stops with exit 2 and one line saying to run it as the owner.
Each case first shows that plain git is affected, so it can fail.

--build is all or nothing. An existing destination that is a file, an empty directory or a
non-empty directory is refused with exit 2 and left exactly as it was. A write stopped after two
files, simulated in-process, leaves neither the destination nor a staging directory. So does a
platform with no rename that refuses an existing entry, which stops with exit 2 and one line. The
one-step rename refuses an existing empty directory, which os.rename() would replace. A build
writes body.md and assets/ as before, with no staging directory left.
On win32 the C library is not loaded at all, and a load raising TypeError or OSError, simulated,
stops --build with no_rename() and nothing left; a TypeError through the entry point is exit 2 and
one line. On win32 or plan9, or with a parent that cannot be opened for fsync(), --build stops
before the staging directory is made or any file written; on a simulated Windows, where opening a
directory fails, the entry point prints the no_rename() line, not a permission error. Each
refusal through the entry point is exactly one stdout line with nothing on stderr, also when the
release notes warn, and a build whose notes warn prints the warn lines before its built line. A
rename failing with ENOSYS, EINVAL, ENOTSUP or EOPNOTSUPP (also macOS's own number) stops the
same way, and EACCES stays an OSError; the last three name the file system and suggest a local
one, not another platform. renameat2() and renamex_np() are called with argtypes and restype set,
once, source then destination, with AT_FDCWD and RENAME_NOREPLACE or with RENAME_EXCL. A staging
name too long for the file system (ENAMETOOLONG) stops --build with one line asking for a
shorter --dir name, simulated and with a real name over NAME_MAX, whether the staging name or
--dir itself is too long. ENOSYS advises a kernel and no sandbox, not another platform, and a
darwin C library without renamex_np() is named. The parent is fsynced before anything is
written, and a parent that opens but cannot be fsynced (EINVAL) stops --build before any staging
directory is made. Each file, assets/ and the staging directory are fsynced before the
rename and the parent after it. An interrupt (KeyboardInterrupt) during the write, through the
entry point, is exit 130 and one FAIL line with no traceback: it names the staging directory
when that cannot be removed, and says nothing was left when it was. In process, a real SIGINT
just after the staging mkdir() leaves nothing, one just after the rename or during the parent's
fsync names the complete directory as in place but not confirmed durable (also through the entry
point, exit 130), and a second one during the removal names the staging directory left. A
destination that appears before the staging mkdir(), or just before a rename that then fails on
it, is not named as in place by an interrupt then, and is left as it was. An entry already at
the staging name is left as it was by an interrupt before or after the mkdir() that fails on it,
and SIGINT is never left blocked. The
socket swapped in after the lstat() runs everywhere, with no SKIP line: where AF_UNIX bind() is
refused or the path is too long, lstat() is patched to report the socket. A --build that check 5
refuses for two merges prints exactly one FAIL line per finding. git() names git's fatal: line,
not a warning: line before it. A destination that appears as an empty directory or a file during
the write, a symlink to a directory and a dangling symlink are refused and left as they were, in
process and through the entry point. A failed write whose staging directory cannot be removed is
exit 2 and one line naming it. A parent whose fsync() fails after the rename is exit 2 and one
line saying the complete directory is in place but not confirmed durable. The real one-step rename
case prints a fixed SKIP line only when the host's temporary file system refuses that rename
(no_file_system_rename()); the release check's suite step accepts that line exactly, and still
refuses an unknown SKIP beside it. A platform or C library without the rename (no_rename())
prints a different SKIP naming the cause, which the suite step refuses.
"""
import contextlib
import errno
import hashlib
import io
import os
import pwd
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

GATE = Path(__file__).resolve().parent / "check_release.py"
sys.path.insert(0, str(GATE.parent))
import _archives  # noqa: E402
import check_release  # noqa: E402
import _pr_namespaces as ns  # noqa: E402

# The clean later release's zips and the assets SHA256SUMS lists, in its order.
SKILL_ZIP = "secureconfig-1.0.13.zip"
PLUGIN_ZIP = "secureconfig-plugin-1.0.13.zip"
LATER_ASSETS = ("llms-full.txt", SKILL_ZIP, PLUGIN_ZIP, "RELEASE-NOTES-v1.0.13.md")
# A first release at FLAT_SINCE, the first version that carries the flat skill zip, and the
# assets its SHA256SUMS lists, in its order: the flat zip sits between the two others.
FLAT_TAG = f"v{_archives.FLAT_SINCE}"
FLAT_SKILL_ZIP = f"secureconfig-{FLAT_TAG[1:]}.zip"
FLAT_ZIP = f"secureconfig-flat-{FLAT_TAG[1:]}.zip"
FLAT_PLUGIN_ZIP = f"secureconfig-plugin-{FLAT_TAG[1:]}.zip"
FLAT_ASSETS = ("llms-full.txt", FLAT_SKILL_ZIP, FLAT_ZIP, FLAT_PLUGIN_ZIP,
               f"RELEASE-NOTES-{FLAT_TAG}.md")
# The suffix of the plugin tarball, which the release does not ship; no asset name ends in it.
TARBALL = ".tar.gz"
SKILL_DIR = "plugin/skills/secureconfig/"
SCRIPT = SKILL_DIR + "scripts/update.sh"
OK = "  ok    "
RECORDED = "is recorded, not verified"
RUN = "4242"

# The shell-block gate's pass line, which names the shellcheck version that ran.
SHELL_OK = 'echo "  ok    3 bash blocks in 2 guides parse and pass shellcheck {} at /bin/sc"\n'
# The passing stub prints the shell-block pass line and the one accepted SKIP, and a line on
# stderr before its pass line, so a check that read stderr after stdout would see the wrong last
# line. The other-shellcheck stub differs from it only in the version, which is not compared.
PASSING_LINES = ('echo "  SKIP  .claude/settings.json absent; AIQT hooks are not activated"\n'
                 'echo "a note on stderr" >&2\necho\necho "All gates passed."\n')
PASSING_SUITE = '#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") + PASSING_LINES
OTHER_SHELLCHECK_SUITE = '#!/usr/bin/env bash\n' + SHELL_OK.format("0.10.0") + PASSING_LINES
UNLINTED_SUITE = '#!/usr/bin/env bash\necho "  ok    fixture"\n' + PASSING_LINES
FAILING_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  fixture"\necho\n'
                 'echo "One or more gates failed."\nexit 1\n')
SKIPPING_SUITE = ('#!/usr/bin/env bash\necho "  SKIP  shellcheck is not installed"\necho\n'
                  'echo "All gates passed."\n')
SILENT_SUITE = "#!/usr/bin/env bash\nexit 0\n"
STDERR_FAIL_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  on stderr" >&2\necho\n'
                     'echo "All gates passed."\n')
# The suite's advisory Python SKIP, in its exact wording, which a release accepts beside the
# settings one; the near miss drops its tail, and the unavailable line is a different SKIP.
PYTHON_SKIP = ("  SKIP  python3 3.14.4 differs from CI's pinned PYTHON_VERSION 3.14.7; "
               "html.parser behaviour may differ, so a local green predicts CI less well")
PYTHON_LINES = ('#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") +
                'echo "  SKIP  .claude/settings.json absent; AIQT hooks are not activated"\n'
                f'echo "{PYTHON_SKIP}"\n')
PYTHON_SUITE = PYTHON_LINES + 'echo\necho "All gates passed."\n'
PYTHON_AND_SHELLCHECK_SUITE = (PYTHON_LINES + 'echo "  SKIP  shellcheck is not installed"\n'
                               'echo\necho "All gates passed."\n')
NEAR_MISS_SUITE = ('#!/usr/bin/env bash\n'
                   'echo "  SKIP  python3 3.14.4 differs from CI\'s pinned PYTHON_VERSION 3.14.7"\n'
                   'echo\necho "All gates passed."\n')
UNAVAILABLE_SUITE = ('#!/usr/bin/env bash\n'
                     'echo "  SKIP  Python version comparison unavailable: python3 did not '
                     'complete"\necho\necho "All gates passed."\n')
# The SKIP install_cases() prints when the temporary directory's file system has no rename that
# refuses an existing destination, in its exact wording, which a release accepts; the suite that
# prints it passes, and with a SKIP no release accepts it still refuses the release.
RENAME_SKIP = ("  SKIP  the one-step rename against an existing empty directory: the file system "
               "of this host's temporary directory has no rename that refuses an existing "
               "destination")
# The start of the SKIP printed when the platform or C library has no such rename; the cause
# follows it, so no release accepts it.
RENAME_PLATFORM_SKIP = ("  SKIP  the one-step rename against an existing empty directory did not "
                        "run: ")


def rename_skip(exc):
    """The SKIP line for a CannotCheck from the real one-step rename: RENAME_SKIP only when the
    file system refused it (no_file_system_rename()), else one naming the cause."""
    if isinstance(exc, check_release.NoFileSystemRename):
        return RENAME_SKIP
    return f"{RENAME_PLATFORM_SKIP}{exc}"
RENAME_SKIP_SUITE = ('#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") +
                     f'echo "{RENAME_SKIP}"\n' + PASSING_LINES)
RENAME_AND_UNKNOWN_SKIP_SUITE = ('#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") +
                                 f'echo "{RENAME_SKIP}"\n'
                                 'echo "  SKIP  an unknown gate was not run"\n' + PASSING_LINES)
# A platform refusal, as install_cases() would print it on win32: no release accepts it.
PLATFORM_NO_RENAME = check_release.no_rename("this platform (win32) offers no rename that "
                                             "refuses an existing destination")
RENAME_PLATFORM_SKIP_SUITE = ('#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") +
                              f'echo "{rename_skip(PLATFORM_NO_RENAME)}"\n' + PASSING_LINES)
PYTHON_NOTE = ("Local python3 3.14.4 differed from CI's pinned PYTHON_VERSION 3.14.7, so CI's "
               "pinned Python is covered by the online gates check on the target, which the "
               "procedure records.")

# The body's statement of the run every release dispatches, and of the targets that can have one.
SINCE_1194 = ("A release targets a commit at or after the merge of legacy PR 1194, the first "
              "merge on `main` whose `.github/workflows/checks.yml` has the `workflow_dispatch` "
              "trigger.")
DISPATCH_BODY = ("the publisher confirmed online that check run 4242, a gates check in the "
                 "project's development environment, is from a run of the "
                 "whole suite whose event is `workflow_dispatch` and whose branch is "
                 "`release-check/v1.0.11`")
# What the body says next of that branch, up to CONFIRMED: it is pushed at the target and kept.
BRANCH_KEPT = ", a branch pushed at the target and kept rather than deleted, and that it "
# The earlier wording, which called the branch temporary and said it was deleted; the first release's body holds none of it.
BRANCH_DELETED = ("temporary", "deleted afterwards")
# The body's two groups, labelled by namespace: merges of F or before it, then merges after F.
LEGACY_GROUP = "Numbered before pull request numbers started again from a low number: "
DEVELOPED = "Numbered after pull request numbers started again from a low number: "
# The notes paragraph's statement that pull request references are reworded.
# The fixture's boundary date sits between its two parts, and the notes say what legacy means.
REWORDED = ("copied unchanged except for pull request references. On ",
            ", pull request numbers started again from a low number, so an older pull request "
            "can share its number with a newer one; \"legacy\" marks the older one. Every legacy "
            "pull request reads `legacy PR N` here: a `#N` there does in every section, and so "
            "does a `PR N` in a section dated before ")
# The notes paragraph's statement that a `PR N` dated from the boundary date is kept.
KEPT = "was numbered after numbers started again and is kept."
# A bullet tail with each reference shape the notes reword or keep, and what the notes hold.
# The fixtures' sections are dated after F's date, so a legacy `#N` there reads `legacy PR N`.
SHAPES = (" See [PR #450](https://example.invalid/pull/450), pull request #7, PKCS#8, &#124;, "
          "guide.md#4-bound, #12-#14 and #1580-era")
SHAPES_NOTES = (" See [legacy PR 450](https://example.invalid/pull/450), legacy PR 7, PKCS#8, "
                "&#124;, guide.md#4-bound, #12-#14 and #1580-era")
CONFIRMED = ("succeeded on exactly the target commit. These are the publisher's confirmations; "
             "the offline release check records the id and does not verify them.")

# The fixture's SKILL.md, whose front matter name matches the skill zip's folder secureconfig/.
SKILL_TEXT = "---\nname: secureconfig\ndescription: fixture skill\n---\nfixture skill\n"

# The target's .github/workflows/checks.yml: a stub with the trigger as checks.yml writes it,
# and the variants below, each of which replaces only its `on:` block.
WORKFLOW_HEAD = "name: Checks\n\n# A release runs this on its target.\n"
WORKFLOW_ON = ('on:\n  pull_request:\n    types: [opened, synchronize]\n  schedule:\n'
               '    - cron: "0 6 * * 1"\n  workflow_dispatch: {}\n')
WORKFLOW_TAIL = ("\npermissions:\n  contents: read\n\njobs:\n  gates:\n"
                 "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
                 "          bash tools/run_all_checks.sh\n")
WORKFLOW = WORKFLOW_HEAD + WORKFLOW_ON + WORKFLOW_TAIL
SYMLINK = object()
DIRECTORY = object()
NEEDS_TRIGGER = ("a release needs the plain `workflow_dispatch:` key directly under the file's "
                 "top-level `on:` block mapping, as at the merge of #1194 and later")


def workflow(on):
    """The stub workflow with its `on:` block replaced."""
    return WORKFLOW_HEAD + on + WORKFLOW_TAIL


def valued(value):
    """The stub workflow with the trigger and, on line 6, `pull_request:` holding value."""
    return workflow("on:\n  workflow_dispatch: {}\n  pull_request: " + value + "\n")


# The start of a refusal of line 6 as a form the line model does not list, and the reason
# given for every flow collection other than the two forms read.
FORMS_6 = "line 6 is outside the forms this check reads ("
FLOW_REFUSED = ("a flow collection other than {} or a one-line [a, b] list of names made of "
                "letters, digits and _ . / -, which this check does not read")


# (pull request, UTC committer time, the date heading its entry sits under). #12 and #13 share
# 2026-10-03, so #13 is the last merge of that day and #12 is not.
HISTORY = [
    (10, "2026-10-01T12:00:00Z", "2026-10-01"),
    (11, "2026-10-02T09:00:00Z", "2026-10-02"),
    (12, "2026-10-03T10:00:00Z", "2026-10-03"),
    (13, "2026-10-03T23:30:00Z", "2026-10-03"),
    (14, "2026-10-04T08:00:00Z", "2026-10-04"),
]


def environment(root, when=None):
    """The caller's environment without Git selectors, with discovery stopped above root."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CEILING_DIRECTORIES=str(root.parent))
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    return env


def git(root, *args, when=None):
    done = subprocess.run(
        ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
        cwd=root, capture_output=True, text=True, env=environment(root, when), timeout=60)
    assert done.returncode == 0, (args, done.returncode, done.stdout + done.stderr)
    return done.stdout.strip()


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def changelog(entries, broken=False, pr_form=(), tails=None):
    """CHANGELOG.md for (pull request, heading date) entries, newest date first; a pull request
    in `pr_form` is referenced as `(PR N)`, and `tails` maps a pull request to text added to the
    end of its bullet."""
    dates = sorted({date for _, date in entries}, reverse=True)
    parts = ["# Changelog\n\nFixture preamble.\n"]
    for date in dates:
        bullets = "".join(f"- Change {pr} ({'PR ' if pr in pr_form else '#'}{pr})."
                          f"{(tails or {}).get(pr, '')}\n"
                          for pr, d in entries if d == date)
        gap = "" if broken and date == dates[0] else "\n"
        parts.append(f"## {date}\n{gap}{bullets}")
    return "\n".join(parts)


def full_version(value):
    """`1.0.<value>` for a legacy number, or value itself when it holds a `.`, so a fixture can
    set a whole major.minor.patch VERSION such as `1.1.0`."""
    value = str(value)
    return value if "." in value else f"1.0.{value}"


def build(root, history=HISTORY, suite=PASSING_SUITE, omit=(), version=None, plugin=None,
          broken=None, checks=WORKFLOW, skill=True, extra=(), landing=None, tails=None,
          boundary_pr=9):
    """A repository whose main is `history`; returns each pull request's merge commit.

    `landing` maps a pull request to how it lands on main: "merge" for a real two-parent merge
    of a branch commit, with the subject GitHub writes, or "squash" for one commit whose subject
    ends in `(#N)`. Any other pull request lands as one commit with the merge commit's subject.
    `checks` is the text of .github/workflows/checks.yml, its bytes, None for no such file,
    SYMLINK for a symlink to a file holding the stub, or DIRECTORY for a directory holding it.
    The skill folder holds a guide, an executable script and, unless `skill` is false, SKILL.md.
    `extra` names more files under the skill folder, each committed from the start. `tails`
    maps a pull request to text added to the end of its `CHANGELOG.md` bullet. A pull request
    numbered above `boundary_pr`, the merge the case pins as F, is a development merge, so its
    bullet references it as `PR N`; F and the merges before it are referenced as `#N`.
    """
    root.mkdir(parents=True)
    git(root, "init", "-q")
    write(root, "tools/run_all_checks.sh", suite)
    if checks is SYMLINK:
        write(root, ".github/workflows/real.yml", WORKFLOW)
        (root / ".github/workflows/checks.yml").symlink_to("real.yml")
    elif checks is DIRECTORY:
        write(root, ".github/workflows/checks.yml/checks.yml", WORKFLOW)
    elif isinstance(checks, bytes):
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/checks.yml").write_bytes(checks)
    elif checks is not None:
        write(root, ".github/workflows/checks.yml", checks)
    write(root, "VERSION", "1.0.9\n")
    write(root, "plugin/plugin.json", '{\n  "name": "fixture",\n  "version": "1.0.9"\n}\n')
    write(root, "plugin/always-on.md", "fixture snippet\n")
    if skill:
        write(root, SKILL_DIR + "SKILL.md", SKILL_TEXT)
    write(root, SKILL_DIR + "references/guide.md", "fixture guide\n")
    write(root, SCRIPT, "#!/bin/sh\nexit 0\n")
    (root / SCRIPT).chmod(0o755)
    for relative in extra:
        write(root, SKILL_DIR + relative, f"fixture {relative}\n")
    write(root, "site/llms-full.txt", "bundle 9\n")
    write(root, "CHANGELOG.md", changelog([]) + "\n## 2026-09-30\n\n- Start (#9).\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Start (#9)", when="2026-09-30T12:00:00Z")
    entries = [(9, "2026-09-30")]
    commits = {}
    for pr, when, heading in history:
        if pr not in omit:
            entries.append((pr, heading))
        number = (version or {}).get(pr, pr)
        write(root, "VERSION", f"{full_version(number)}\n")
        shown = (plugin or {}).get(pr, number)
        write(root, "plugin/plugin.json",
              f'{{\n  "name": "fixture",\n  "version": "{full_version(shown)}"\n}}\n')
        write(root, "site/llms-full.txt", f"bundle {pr}\n")
        pr_form = {n for n, form in (landing or {}).items() if form == "pr"}
        pr_form |= {n for n, _, _ in history if n > boundary_pr}
        write(root, "CHANGELOG.md", changelog(entries, broken == pr, pr_form, tails))
        git(root, "add", "-A")
        shape = (landing or {}).get(pr)
        if shape == "squash":
            git(root, "commit", "-q", "-m", f"Change {pr} (#{pr})", when=when)
        elif shape == "pr":
            git(root, "commit", "-q", "-m", f"Change {pr} (PR {pr})", when=when)
        elif shape == "merge":
            git(root, "checkout", "-q", "-b", f"b{pr}")
            git(root, "commit", "-q", "-m", f"Change {pr}", when=when)
            git(root, "checkout", "-q", "main")
            git(root, "merge", "-q", "--no-ff", "-m", f"Merge pull request #{pr} from o/b{pr}",
                f"b{pr}", when=when)
        else:
            git(root, "commit", "-q", "-m", f"Merge pull request #{pr} from o/b{pr}", when=when)
        commits[pr] = git(root, "rev-parse", "HEAD")
    return commits


# The fixtures cannot hold the real boundary commit F, so each run pins its own F, and F's UTC
# committer date as BOUNDARY_DATE, in tools/_pr_namespaces.py before running the check
# unchanged; the check itself has no override.
PINNED = ("import runpy, sys; sys.path.insert(0, sys.argv[1]); import _pr_namespaces as ns; "
          "ns.BOUNDARY = sys.argv[2]; ns.BOUNDARY_DATE = sys.argv[3]; sys.argv = sys.argv[4:]; "
          "runpy.run_path(sys.argv[0], run_name='__main__')")
# The fixture's root commit, `Start (#9)`, is F by default, so the HISTORY merges after it are
# development merges whose subjects use the `(#N)` or merge-prefix shapes, which the
# development namespace still reads, with a warning.


def pinned(root, boundary=None):
    """The command prefix that runs the check with F pinned, by default at the root commit."""
    if boundary is None:
        boundary = git(root, "rev-list", "--max-parents=0", "--all").splitlines()[-1]
    probe = subprocess.run(["git", "log", "-1", "--format=%ct", boundary], cwd=root,
                           capture_output=True, text=True, timeout=30)
    seconds = probe.stdout.strip()
    # A boundary the history does not hold keeps the real BOUNDARY_DATE; the check fails on it.
    boundary_date = (ns.utc_date(seconds) if probe.returncode == 0 and seconds.isdigit()
                     else ns.BOUNDARY_DATE)
    return [sys.executable, "-I", "-B", "-c", PINNED, str(GATE.parent), boundary, boundary_date,
            str(GATE)]


def gate(root, target, tag, previous, out, *extra, config=None, boundary=None, program=None,
         extra_env=None):
    """The check's result; `config`, when given, is the publisher's global git config file, and
    `program`, when given, runs in place of PINNED with `extra_env` added to the environment."""
    selector = ["--first"] if previous is None else ["--previous", previous]
    env = environment(root)
    if config is not None:
        env["GIT_CONFIG_GLOBAL"] = str(config)
    env.update(extra_env or {})
    command = pinned(root, boundary)
    if program is not None:
        command[command.index(PINNED)] = program
    done = subprocess.run(
        [*command, "--repo", str(root), "--target", target,
         "--tag", tag, *selector, "--gates-check-run", RUN, "--dir", str(out), *extra],
        cwd=root, capture_output=True, text=True, env=env, timeout=600)
    return done.returncode, done.stdout + done.stderr


FAILURES = []
COUNT = [0]


def expect(name, result, code, *needles, absent=()):
    COUNT[0] += 1
    got, out = result
    problems = []
    if got != code:
        problems.append(f"expected exit {code}, got {got}")
    problems += [f"expected text {n!r} not in output" for n in needles if n not in out]
    problems += [f"unexpected text {n!r} in output" for n in absent if n in out]
    if problems:
        FAILURES.append(name)
        print(f"  FAIL  {name}: {'; '.join(problems)}")
        print(f"        output: {out.strip()[:400]}")


def release(root, target, tag, previous, out, *extra, boundary=None):
    """Build, then check, as the procedure does; the check's result."""
    built = gate(root, target, tag, previous, out, "--build", *extra, boundary=boundary)
    if built[0] != 0:
        return built
    return gate(root, target, tag, previous, out, *extra, boundary=boundary)


def land(root, subject, when, edits, version):
    """Commit CHANGELOG.md with each (old, new) of edits replaced once and VERSION 1.0.<version>,
    with subject, at when; the commit."""
    text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    for old, new in edits:
        assert text.count(old) == 1, (old, text)
        text = text.replace(old, new)
    write(root, "CHANGELOG.md", text)
    write(root, "VERSION", f"1.0.{version}\n")
    write(root, "plugin/plugin.json",
          f'{{\n  "name": "fixture",\n  "version": "1.0.{version}"\n}}\n')
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", subject, when=when)
    return git(root, "rev-parse", "HEAD")


def window_notes(out):
    """The notes asset --build wrote under out, or "" when it wrote none (a refused release)."""
    notes = list((out / "assets").glob("RELEASE-NOTES-*.md")) if out.is_dir() else []
    return notes[0].read_text(encoding="utf-8") if len(notes) == 1 else ""


def tree_at(root, target, folder):
    """{path under folder: (mode, bytes)} for each file git records under folder at target."""
    found = {}
    for record in git(root, "ls-tree", "-r", "-z", target, "--", folder).split("\0"):
        if record:
            meta, path = record.split("\t", 1)
            mode, _, blob = meta.split()
            done = subprocess.run(["git", "cat-file", "blob", blob], cwd=root, capture_output=True,
                                  env=environment(root), timeout=60)
            assert done.returncode == 0, (blob, done.stderr)
            found[path[len(folder):]] = (int(mode, 8), done.stdout)
    return found


def zip_problems(data, folder):
    """{rule: [problem]} for a zip's bytes against folder, tree_at()'s result, on the rules
    tools/_archives.py states; an empty list for each rule it meets."""
    found = {"entries": [], "modes": [], "directories": [], "fixed": []}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        listed = [info.filename for info in infos]
        if listed != sorted(folder):
            found["entries"].append(f"entries {listed} are not the folder's {sorted(folder)}")
        if archive.comment:
            found["fixed"].append("the zip has a comment")
        for info in infos:
            name = info.filename
            if info.is_dir() or name.endswith("/"):
                found["directories"].append(f"{name} is a directory entry")
            if (info.date_time, info.create_system, info.compress_type, info.extra) != (
                    (1980, 1, 1, 0, 0, 0), 3, zipfile.ZIP_DEFLATED, b""):
                found["fixed"].append(f"{name} has {info.date_time}, system "
                                      f"{info.create_system}, method {info.compress_type}, "
                                      f"extra {info.extra!r}")
            if name in folder:
                mode, content = folder[name]
                if info.external_attr >> 16 != mode:
                    found["modes"].append(f"{name} has mode {oct(info.external_attr >> 16)}, not "
                                          f"{oct(mode)}")
                if archive.read(name) != content:
                    found["entries"].append(f"{name} differs from the folder's file")
    return found


def zip_cases(repo, target, later, again):
    """Check 8's zips in the clean later release at later, built again at again."""
    skill = tree_at(repo, target, SKILL_DIR)
    plugin = tree_at(repo, target, "plugin/")
    meaningful = ("SKILL.md" in skill and plugin.get(SCRIPT[len("plugin/"):], (0,))[0] == 0o100755
                  and any(mode == 0o100644 for mode, _ in plugin.values()))
    expect("the fixture holds SKILL.md, a 100644 file and a 100755 file, so zip cases can fail",
           (0 if meaningful else 1, f"{sorted(skill)}; {sorted(plugin)}"), 0)
    for name in (SKILL_ZIP, PLUGIN_ZIP):
        same = (later / "assets" / name).read_bytes() == (again / "assets" / name).read_bytes()
        expect(f"two builds of {name} are byte-equal", (0 if same else 1, name), 0)
    in_folder = {"secureconfig/" + path: found for path, found in skill.items()}
    for name, folder, what in [(SKILL_ZIP, in_folder,
                                "the skill folder under secureconfig/, SKILL.md at "
                                "secureconfig/SKILL.md"),
                               (PLUGIN_ZIP, plugin, "plugin/")]:
        found = zip_problems((later / "assets" / name).read_bytes(), folder)
        claims = [("entries", f"holds exactly the files of {what}, sorted"),
                  ("modes", "gives each entry mode 0644, or 0755 when git's is 100755"),
                  ("directories", "has no directory entries"),
                  ("fixed", "has fixed dates, Unix system, deflate, no extra and no comment")]
        for rule, claim in claims:
            problems = found[rule]
            expect(f"{name} {claim}", (1 if problems else 0, "; ".join(problems)), 0)
    with zipfile.ZipFile(later / "assets" / SKILL_ZIP) as archive:
        listed = archive.namelist()
    tops = sorted({path.split("/", 1)[0] + ("/" if "/" in path else "") for path in listed})
    expect("the skill zip holds one top-level folder, secureconfig/, with SKILL.md in it and "
           "no file at the zip's root",
           (0 if tops == ["secureconfig/"] and "secureconfig/SKILL.md" in listed
            and "SKILL.md" not in listed else 1, f"{tops}; {listed}"), 0)
    sums = (later / "assets" / "SHA256SUMS").read_text(encoding="ascii")
    listed = tuple(line.split("  ", 1)[1] for line in sums.splitlines())
    present = sorted(os.listdir(later / "assets"))
    clean = (listed == LATER_ASSETS and present == sorted((*LATER_ASSETS, "SHA256SUMS"))
             and not any(n.endswith("-latest.zip") for n in (*listed, *present)))
    expect("the assets and SHA256SUMS name both zips, in names() order, and no -latest name",
           (0 if clean else 1, f"{listed}; {present}"), 0)
    expect("names() gives the five asset names, both zips without a v",
           (0 if check_release.names("v1.0.13") == (*LATER_ASSETS, "SHA256SUMS") else 1,
            str(check_release.names("v1.0.13"))), 0)
    # The release ships no tarball: a `.tar.gz` name in names(), among the built assets or in
    # SHA256SUMS fails this case, whatever the other names are.
    tarballs = [n for n in (*check_release.names("v1.0.13"), *listed, *present)
                if n.lower().endswith(TARBALL)]
    expect("no .tar.gz name is in names(), the built assets or SHA256SUMS",
           (1 if tarballs else 0, str(tarballs)), 0)


def tar_of(members):
    """A tar stream of (path, bytes or None, tar type) members, in the order given; None writes
    a member with no data, such as a link, whose target is SKILL.md."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for path, data, kind in members:
            entry = tarfile.TarInfo(path)
            entry.type = kind
            if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                entry.linkname = SKILL_DIR + "SKILL.md"
            if data is None:
                tar.addfile(entry)
            else:
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
    return stream.getvalue()


def refused(name, call, *needles):
    """Expect call() to raise ArchiveError whose message holds every needle; any other
    exception is recorded as a failure of the case, not a crash of the run."""
    try:
        call()
        got = (0, f"{name}: accepted")
    except _archives.ArchiveError as exc:
        got = (1, str(exc))
    except Exception as exc:  # noqa: BLE001
        got = (2, f"{type(exc).__name__}: {exc}")
    expect(name, got, 1, *needles)


def accepted(name, call):
    """Expect call() to return without an exception."""
    try:
        call()
        got = (0, "")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    expect(name, got, 0)


def skill_files(paths):
    """tree_files()-shaped {path: (mode, bytes)}: SKILL.md and the given paths, under the
    skill folder, each with mode 0644."""
    return {SKILL_DIR + p: (_archives.FILE_MODE, SKILL_TEXT.encode() if p == "SKILL.md"
                            else p.encode()) for p in ("SKILL.md", *paths)}


def flat_cases(skill, flat):
    """The flat skill zip, in-process: the same files as the skill zip with SKILL.md and every
    other file at the zip's root, carried from FLAT_SINCE on, and the same chat upload refusals
    as the skill zip, stated for the flat shape."""
    expect("the flat zip is secureconfig-flat-<version>.zip from the skill folder, at the root",
           (0 if (flat.template, flat.prefix, flat.root_file, flat.folder)
            == ("secureconfig-flat-{version}.zip", skill.prefix, "SKILL.md", "") else 1,
            repr(flat)), 0)
    expect("the wrapped skill zip stays first, the default, with the flat zip after it",
           (0 if _archives.ARCHIVES.index(skill) == 0 and _archives.ARCHIVES.index(flat) == 1
            else 1, str(_archives.ARCHIVES)), 0)
    since = _archives.FLAT_SINCE
    expect("a release before FLAT_SINCE carries no flat zip and one from it on does",
           (0 if flat not in _archives.kinds(_archives.PRE_FLAT)
            and _archives.kinds(since) == _archives.ARCHIVES else 1,
            f"{_archives.kinds(_archives.PRE_FLAT)}; {_archives.kinds(since)}"), 0)
    files = skill_files(["references/a.md", "scripts/run.sh"])
    with zipfile.ZipFile(io.BytesIO(_archives.build(files, flat))) as archive:
        listed = archive.namelist()
    expect("the flat zip has SKILL.md at its root and every file at the root, no folder entry",
           (0 if listed == ["SKILL.md", "references/a.md", "scripts/run.sh"] else 1,
            str(listed)), 0)
    with zipfile.ZipFile(io.BytesIO(_archives.build(files, skill))) as archive:
        wrapped = archive.namelist()
    expect("the flat zip holds the same files as the wrapped skill zip, without secureconfig/",
           (0 if [p[len("secureconfig/"):] for p in wrapped] == listed else 1,
            f"{wrapped}; {listed}"), 0)
    fill = [f"references/g{i:03}.md" for i in range(199)]
    accepted("a flat zip of exactly 200 files is built",
             lambda: _archives.build(skill_files(fill), flat))
    refused("a flat zip of 201 files is refused",
            lambda: _archives.build(skill_files([*fill, "references/g999.md"]), flat),
            "the zip would hold 201 files; a chat skill upload refuses a zip with more than 200")
    for path in ("references/SKILL.md", "references/deep/skill.md", "Skill.MD"):
        refused(f"a second SKILL.md in the flat zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), flat),
                "the zip would hold 2 files named SKILL.md", path,
                "a chat skill upload takes exactly one, SKILL.md")
    for path in (".claude-plugin/plugin.json", "references/.Claude-Plugin/plugin.json",
                 ".claude-plugin"):
        refused(f"a .claude-plugin entry in the flat zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), flat),
                f"the zip would hold {path}; a chat skill upload refuses a zip "
                "with a .claude-plugin/ entry")
    refused("the wrapped layout, SKILL.md under secureconfig/, is refused in the flat zip",
            lambda: _archives.chat_limits(flat, ["secureconfig/SKILL.md", "secureconfig/a.md"]),
            "the zip would hold 1 files named SKILL.md in some letter case "
            "(secureconfig/SKILL.md)", "a chat skill upload takes exactly one, SKILL.md")
    for bad in ("references/", "//a.md", "../x.md", "./a.md", "a//b.md"):
        refused(f"a path {bad} that is not a file at or under the flat zip's root is refused",
                lambda: _archives.chat_limits(flat, ["SKILL.md", bad]), repr(bad))
    refused("a flat zip whose source has no SKILL.md is refused",
            lambda: _archives.build({SKILL_DIR + "references/a.md": (_archives.FILE_MODE, b"x")},
                                    flat),
            "the target has no plugin/skills/secureconfig/SKILL.md, which the zip needs at "
            "SKILL.md")


def chat_limit_cases():
    """The chat skill upload limits on the skill zip, in-process, each at its edge."""
    skill, flat, plugin = _archives.ARCHIVES
    expect("both skill zips are held to the chat limits and the plugin zip is not",
           (0 if skill.chat_upload and flat.chat_upload and not plugin.chat_upload else 1,
            str(_archives.ARCHIVES)), 0)
    flat_cases(skill, flat)
    fill = [f"references/g{i:03}.md" for i in range(199)]
    accepted("a skill zip of exactly 200 files is built",
             lambda: _archives.build(skill_files(fill), skill))
    refused("a skill zip of 201 files is refused",
            lambda: _archives.build(skill_files([*fill, "references/g999.md"]), skill),
            "the zip would hold 201 files; a chat skill upload refuses a zip with more than 200")
    for path in ("references/SKILL.md", "references/deep/skill.md", "Skill.MD"):
        refused(f"a second SKILL.md in the skill zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), skill),
                "the zip would hold 2 files named SKILL.md", "secureconfig/" + path,
                "a chat skill upload takes exactly one, secureconfig/SKILL.md")
    accepted("a file whose name only ends in SKILL.md is not counted as one",
             lambda: _archives.build(skill_files(["references/NOT-SKILL.md"]), skill))
    for path in (".claude-plugin/plugin.json", ".claude-plugin/other.json",
                 "references/.Claude-Plugin/plugin.json", ".claude-plugin"):
        refused(f"a .claude-plugin entry in the skill zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), skill),
                f"the zip would hold secureconfig/{path}; a chat skill upload refuses a zip "
                "with a .claude-plugin/ entry")
    # The old layout, files directly at the zip's root, and any second top-level entry are
    # refused by the limits themselves, whatever entries() puts out.
    refused("the old layout, SKILL.md at the zip's root, is refused",
            lambda: _archives.chat_limits(skill, ["SKILL.md", "references/a.md"]),
            "the zip would hold 1 files named SKILL.md in some letter case (SKILL.md)",
            "a chat skill upload takes exactly one, secureconfig/SKILL.md")
    for extra in ("README.md", "other/a.md", "secureconfig.md", "secureconfigx/a.md"):
        refused(f"a top-level entry {extra} beside secureconfig/ is refused",
                lambda: _archives.chat_limits(skill, ["secureconfig/SKILL.md", extra]),
                f"the zip would hold {extra} outside its one top-level folder secureconfig/")
    accepted("the skill folder under secureconfig/ meets the limits",
             lambda: _archives.chat_limits(skill, ["secureconfig/SKILL.md",
                                                   "secureconfig/references/a.md"]))
    expect("the skill zip's folder is secureconfig/, the skill's name",
           (0 if getattr(skill, "folder", None) == "secureconfig/"
            and getattr(plugin, "folder", None) == "" else 1,
            f"{getattr(skill, 'folder', None)!r}; {getattr(plugin, 'folder', None)!r}"), 0)
    with zipfile.ZipFile(io.BytesIO(_archives.build(skill_files(["references/a.md"]), skill))) \
            as archive:
        listed = archive.namelist()
    expect("the skill zip lists exactly its files under secureconfig/ and no directory entry",
           (0 if listed == ["secureconfig/SKILL.md", "secureconfig/references/a.md"] else 1,
            str(listed)), 0)
    # chat_limits on its own refuses any path that is not a file under the folder.
    for bad in ("secureconfig/", "secureconfig//a.md", "secureconfig/../x.md",
                "secureconfig/./a.md", "secureconfig/references/"):
        refused(f"a path {bad} that is not a file under secureconfig/ is refused",
                lambda: _archives.chat_limits(skill, ["secureconfig/SKILL.md", bad]),
                repr(bad), "which is not a file under secureconfig/")
    # A kind's folder must be empty or one segment ending in /.
    for folder, upload in (("secureconfig", True), ("a/b/", True), ("/", True), ("/", False),
                           ("./", False), ("../", False), ("a/b/", False), ("x", False)):
        refused(f"a kind with the folder {folder!r} (chat_upload {upload}) is refused",
                lambda: _archives.Kind("s-{version}.zip", SKILL_DIR, "SKILL.md", "d",
                                       folder=folder, chat_upload=upload),
                f"the folder {folder!r}, which is neither empty nor one folder name ending in /")
    accepted("a kind with an empty folder that is not chat_upload is accepted",
             lambda: _archives.Kind("p-{version}.zip", "plugin/", "plugin.json", "d"))
    accepted("a chat_upload kind with an empty folder (the flat shape) is accepted",
             lambda: _archives.Kind("f-{version}.zip", SKILL_DIR, "SKILL.md", "d",
                                    chat_upload=True))
    # The folder name must equal the name: in SKILL.md's front matter.
    for text, gives in (("---\nname: other\n---\n", "gives other"),
                        ("no front matter\n", "gives no name:"),
                        ("---\ndescription: x\n---\n", "gives no name:"),
                        ("---\nname: secureconfig\n", "gives no name:")):
        files = {SKILL_DIR + "SKILL.md": (_archives.FILE_MODE, text.encode())}
        refused(f"a SKILL.md whose front matter {gives} is refused",
                lambda: _archives.build(files, skill),
                "the zip's skill name secureconfig is not the skill's name", gives)
        refused(f"a flat zip whose SKILL.md front matter {gives} is refused",
                lambda: _archives.build(files, flat),
                "the zip's skill name secureconfig is not the skill's name", gives)
    accepted("a quoted name: \"secureconfig\" matches the folder",
             lambda: _archives.build({SKILL_DIR + "SKILL.md": (
                 _archives.FILE_MODE, b'---\nname: "secureconfig"\n---\n')}, skill))
    accepted("a single-quoted name: 'secureconfig' matches the folder",
             lambda: _archives.build({SKILL_DIR + "SKILL.md": (
                 _archives.FILE_MODE, b"---\nname: 'secureconfig'\n---\n")}, skill))
    # Only a bare name or one matching pair of quotes is read; any other quoting is refused.
    for value in ("\"secureconfig'", "'secureconfig\"", '""secureconfig""', "''secureconfig''",
                  '"secureconfig', "secureconfig'", 'secure"config', "\"'secureconfig'\""):
        files = {SKILL_DIR + "SKILL.md": (_archives.FILE_MODE,
                                          f"---\nname: {value}\n---\n".encode())}
        refused(f"a SKILL.md whose name: is {value}, not bare or in one matching pair of quotes, "
                "is refused", lambda: _archives.build(files, skill), repr(value),
                "which is neither a bare name nor one inside one matching pair of quotes")
    # The plugin zip, which also holds the skill folder, may exceed every limit.
    big = {f"plugin/{p}": (_archives.FILE_MODE, b"x")
           for p in ("plugin.json", ".claude-plugin/plugin.json", "skills/a/SKILL.md",
                     *(f"skills/b/{i}.md" for i in range(200)))}
    accepted("a plugin zip of 203 files with a .claude-plugin entry and a nested SKILL.md is "
             "built", lambda: _archives.build(big, plugin))


def archive_unit_cases():
    """tools/_archives.py and names() in-process: latest names, the tar stream refusals, the
    sorted order, create_system and the chat limits."""
    latest = _archives.Kind("secureconfig-latest.zip", SKILL_DIR, "SKILL.md", "a latest name")
    try:
        _archives.archive_name(latest, "1.0.13")
        got = (0, "archive_name() returned a latest name")
    except _archives.ArchiveError as exc:
        got = (1, str(exc))
    expect("archive_name() refuses a latest name", got, 1,
           "secureconfig-latest.zip is a latest name")
    for version in ("1.0.012", "01.1.0", "1.01.0", "1.1", "1.1.0.0", "1.0.12a", "v1.0.12",
                    "1.1.0\n", ""):
        try:
            got = (0, _archives.archive_name(_archives.ARCHIVES[0], version))
        except _archives.ArchiveError as exc:
            got = (1, str(exc))
        expect(f"archive_name() refuses the version {version!r}, which the zip names do not "
               "take", got, 1, "is not major.minor.patch: three runs of ASCII digits joined by "
               "'.', each 0 or with no leading zero")
    for version in ("1.1.0", "1.0.0", "0.0.0", "1.0.1604", "2.10.3"):
        try:
            got = (0, _archives.archive_name(_archives.ARCHIVES[0], version))
        except _archives.ArchiveError as exc:
            got = (1, str(exc))
        expect(f"archive_name() takes the major.minor.patch version {version!r}", got, 0,
               f"secureconfig-{version}.zip")
    # Tags compare as (major, minor, patch) tuples of integers, not as strings or by patch alone.
    order = ["1.0.9", "1.0.10", "1.0.999", "1.0.1604", "1.1.0", "1.1.1", "1.2.0", "1.10.0",
             "2.0.0"]
    shuffled = [order[i] for i in (5, 0, 8, 3, 1, 7, 2, 6, 4)]
    got = sorted(shuffled, key=check_release.version_key)
    expect("version_key() sorts versions part by part as integers",
           (0 if got == order else 1, str(got)), 0)
    expect("1.1.0 sorts above 1.0.1604",
           (0 if check_release.version_key("1.1.0") > check_release.version_key("1.0.1604")
            else 1, "1.1.0 is not above 1.0.1604"), 0)
    for tag, want in (("v1.1.0", "1.1.0"), ("v1.0.1604", "1.0.1604"), ("v0.0.0", "0.0.0"),
                      ("v1.0.012", None), ("v1.1", None), ("v1.1.0.0", None), ("1.1.0", None),
                      ("v01.1.0", None), ("v1.1.0-rc", None)):
        match = check_release.TAG_SHAPE.fullmatch(tag)
        got = match.group(1) if match else None
        expect(f"TAG_SHAPE reads {tag!r} as {want!r}", (0 if got == want else 1, str(got)), 0)
    # names() passes on archive_name()'s refusal, and, with archive_name() replaced by one that
    # does not refuse, refuses the latest name itself.
    kept, kept_name = check_release.kinds, check_release.archive_name
    check_release.kinds = lambda version: (*kept(version), latest)
    results = []
    try:
        for plain in (False, True):
            if plain:
                check_release.archive_name = lambda kind, version: kind.template.format(
                    version=version)
            try:
                results.append((0, str(check_release.names("v1.0.13"))))
            except check_release.CannotCheck as exc:
                results.append((2, str(exc)))
    finally:
        check_release.kinds, check_release.archive_name = kept, kept_name
    expect("names() reports archive_name()'s refusal of a latest name as cannot check",
           results[0], 2, "zip names cannot be formed",
           "secureconfig-latest.zip is a latest name")
    expect("names() itself refuses a latest name that archive_name() let through", results[1],
           2, "secureconfig-latest.zip would be a release asset, but a latest link is a 302")

    skill_md = (SKILL_DIR + "SKILL.md", SKILL_TEXT.encode(), tarfile.REGTYPE)
    plugin_json = ("plugin/plugin.json", b"{}\n", tarfile.REGTYPE)
    for name, members, needle in [
        ("a symbolic link", [skill_md, (SKILL_DIR + "link.md", None, tarfile.SYMTYPE)],
         "link.md' is not a regular file (tar type"),
        ("a hard link", [skill_md, (SKILL_DIR + "hard.md", None, tarfile.LNKTYPE)],
         "hard.md' is not a regular file (tar type"),
        ("an absolute path", [skill_md, ("/plugin/x.md", b"x", tarfile.REGTYPE)],
         "the tar entry '/plugin/x.md' is not a plain relative path"),
        ("an empty component", [skill_md, ("plugin//x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin//x.md' is not a plain relative path"),
        ("a . component", [skill_md, ("plugin/./x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin/./x.md' is not a plain relative path"),
        ("a .. component", [skill_md, ("plugin/../x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin/../x.md' is not a plain relative path"),
        ("a path given twice", [skill_md, plugin_json, skill_md],
         f"the tar entry '{SKILL_DIR}SKILL.md' appears twice"),
    ]:
        refused(f"{name} in the tar stream is refused",
                lambda: _archives.build_all(tar_of(members), "1.0.13"), needle)
    for name, data in [("bytes that are not a tar stream", b"not a tar stream\n" * 64),
                       ("the bytes of a tar stream cut short",
                        tar_of([skill_md, plugin_json])[:700])]:
        refused(f"{name} are refused", lambda: _archives.build_all(data, "1.0.13"),
                "the tar stream cannot be read")

    # Entries given out of order come out sorted, whatever order git writes them in.
    shuffled = [plugin_json, (SKILL_DIR + "z.md", b"z", tarfile.REGTYPE),
                (SKILL_DIR + "B.md", b"b", tarfile.REGTYPE), skill_md,
                (SKILL_DIR + "a/a.md", b"a", tarfile.REGTYPE)]
    built = dict(_archives.build_all(tar_of(shuffled), "1.0.13"))
    with zipfile.ZipFile(io.BytesIO(built["secureconfig-1.0.13.zip"])) as archive:
        listed = archive.namelist()
    expect("entries given out of order are sorted in the zip, under its one folder secureconfig/",
           (0 if listed == ["secureconfig/B.md", "secureconfig/SKILL.md", "secureconfig/a/a.md",
                            "secureconfig/z.md"] else 1, str(listed)), 0)
    # ZipInfo defaults create_system to 0 where sys.platform is win32; the build sets 3.
    platform = sys.platform
    try:
        sys.platform = "win32"
        built = dict(_archives.build_all(tar_of(shuffled), "1.0.13"))
    finally:
        sys.platform = platform
    with zipfile.ZipFile(io.BytesIO(built["secureconfig-1.0.13.zip"])) as archive:
        systems = sorted({info.create_system for info in archive.infolist()})
    expect("create_system is 3 even where ZipInfo's default is 0",
           (0 if systems == [3] else 1, str(systems)), 0)
    chat_limit_cases()


def switch_cases(tmp):
    """Check 1 across a move from merge commits to squash merges, as main's history will hold.

    #10 to #12 land as real two-parent merges and #13 and #14 as squash commits, so the
    release before the move, one across it and one after it each have a target of their own
    shape and a range of the shapes the chain holds there. A release that was not built reads
    as empty text, so its own case fails and the cases after it still run.
    """
    def built(path):
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    repo = tmp / "switch"
    c = build(repo, landing={10: "merge", 11: "merge", 12: "merge", 13: "squash", 14: "squash"})
    expect("a first release of a real merge commit before the move to squash merges passes",
           release(repo, c[11], "v1.0.11", None, tmp / "switch-merge"), 0, OK, RECORDED)
    first = tmp / "switch-first"
    expect("a first release of a squash-landed target passes",
           release(repo, c[13], "v1.0.13", None, first), 0, OK, RECORDED)
    body = built(first / "body.md")
    expect("its body names the squash-landed target's pull request and the whole range",
           (0, body), 0, "the merge of PR 13.",
           f"Pull requests merged in that range (5). {LEGACY_GROUP}legacy PR 9. "
           f"{DEVELOPED}PR 10, PR 11, PR 12, PR 13.\n")
    git(repo, "tag", "v1.0.11", c[11])
    expect("a merge-commit target followed on its date by a squash merge is refused",
           release(repo, c[12], "v1.0.12", "v1.0.11", tmp / "switch-midday"), 1,
           "is not the last merge of 2026-10-03 UTC", "'Change 13 (#13)' merged later that day")
    later = tmp / "switch-later"
    expect("a later release from a merge-commit tag to a squash-landed target passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", later), 0, OK, RECORDED,
           "each one with its own entry in a section dated within the release's window")
    notes = built(later / "assets" / "RELEASE-NOTES-v1.0.13.md")
    expect("its notes name the squash-landed target and take the range's merge and squash dates",
           (0, notes), 0, "the merge of PR 13.",
           "## 2026-10-03\n\n- Change 12 (PR 12).\n- Change 13 (PR 13).\n",
           absent=("## 2026-10-02", "## 2026-10-04"))
    body = built(later / "body.md")
    expect("its body lists the merge-commit and the squash pull requests of the range",
           (0, body), 0, f"Pull requests merged in that range (2). {DEVELOPED}PR 12, PR 13.\n",
           absent=(LEGACY_GROUP,))
    git(repo, "tag", "v1.0.13", c[13])
    after = tmp / "switch-after"
    expect("a release from a squash-landed tag to a squash-landed target passes",
           release(repo, c[14], "v1.0.14", "v1.0.13", after), 0, OK, RECORDED)
    body = built(after / "body.md")
    expect("its body lists only the squash pull request after the previous target",
           (0, body), 0, "the merge of PR 14.",
           f"Pull requests merged in that range (1). {DEVELOPED}PR 14.\n",
           absent=(LEGACY_GROUP,))
    # A commit on main's first-parent chain whose subject has neither shape, after #14 and
    # numbered above it, so only its subject keeps it from being a target.
    write(repo, "VERSION", "1.0.15\n")
    write(repo, "plugin/plugin.json", '{\n  "name": "fixture",\n  "version": "1.0.15"\n}\n')
    git(repo, "commit", "-q", "-am", "plain commit", when="2026-10-05T10:00:00Z")
    plain = git(repo, "rev-parse", "HEAD")
    expect("a target on main whose subject records no pull request is refused",
           release(repo, plain, "v1.0.15", "v1.0.13", tmp / "switch-plain"), 1,
           "the target's subject 'plain commit' records no pull request: it neither begins "
           "`Merge pull request #N from ` nor ends in `(#N)`",
           absent=("is not on the first-parent chain",))


def icon_value(text, key):
    """The quoted or bare value of the first line `  <key>: <value>` in openai.yaml's text, or
    None when no such line exists. The file is the flat interface block only, so no YAML
    library is needed to read it."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(key + ":"):
            return stripped[len(key) + 1:].strip().strip("\"'")
    return None


def icon_inside(root, value):
    """(0, path) when value is a `./` path that resolves to a regular file inside root, else
    (1, why)."""
    if not isinstance(value, str) or not value.startswith("./"):
        return (1, f"{value!r} is not a ./ path relative to {root}")
    target = (root / value).resolve()
    if root.resolve() not in target.parents:
        return (1, f"{value!r} resolves to {target}, outside {root}")
    if not target.is_file():
        return (1, f"{value!r} names no regular file under {root}")
    return (0, str(target))


# The keys agents/openai.yaml's interface: block documents, and the only ones it may hold.
INTERFACE_KEYS = ("display_name", "short_description", "icon_small", "icon_large", "brand_color",
                  "default_prompt")


def interface_problems(text):
    """(0, "") when text is exactly an `interface:` line followed by one `  <key>: <value>` line
    for each of INTERFACE_KEYS, each once and with a nonempty value, and nothing else; else
    (1, why)."""
    lines = text.splitlines()
    if lines[:1] != ["interface:"]:
        return (1, f"the first line is {lines[:1]!r}, not 'interface:'")
    keys = []
    for line in lines[1:]:
        key, sep, value = line[2:].partition(": ")
        if (not line.startswith("  ") or not sep or not value.strip()
                or not key.isidentifier()):
            return (1, f"the line {line!r} is not '  <key>: <value>' inside interface:")
        keys.append(key)
    if sorted(keys) != sorted(INTERFACE_KEYS):
        return (1, f"interface: holds the keys {keys}, not exactly {list(INTERFACE_KEYS)}")
    return (0, "")


def skill_listing(repo):
    """(0, {path: (mode, bytes)}) for the files git tracks under SKILL_DIR in repo, or (1, a
    one-line message naming the git failure) when `git ls-files` fails or matches no file, as
    outside a git work tree or in one owned by another user, which git refuses since no
    safe.directory is given. Discovery stops at repo, so an enclosing repository is not used."""
    command = ["git", "-C", str(repo), "ls-files", "-z", "--error-unmatch", "--", SKILL_DIR]
    try:
        listed = subprocess.run(command, capture_output=True, env=environment(repo), timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return (1, f"git ls-files under {SKILL_DIR} in {repo} could not run: "
                   f"{type(exc).__name__}: {exc}")
    if listed.returncode != 0:
        said = listed.stderr.decode("utf-8", "replace").split("\n")
        first = next((line.strip() for line in said if line.strip()), "no message")
        return (1, f"git ls-files under {SKILL_DIR} in {repo} exited {listed.returncode}: "
                   f"{first}")
    return (0, {p: (_archives.FILE_MODE, (repo / p).read_bytes())
                for p in listed.stdout.decode("utf-8").split("\0") if p})


def file_limit(got):
    """(0, count) when got is entries()'s (0, newline-joined paths) within the chat upload's file
    limit; (1, why) when it is over the limit or entries() failed, so a failure never passes."""
    if got[0] != 0:
        return (1, f"entries() failed, so no file count: {got[1]}")
    count = len(got[1].splitlines())
    return (0 if count <= _archives.CHAT_MAX_FILES else 1, f"{count} files")


def icon_cases():
    """The repository's own plugin and skill icons. plugin/plugin.json's "icon" names an image
    file inside the plugin; plugin/skills/secureconfig/agents/openai.yaml's icon_small and
    icon_large name files that exist relative to the skill root; and the skill zip built from the
    tracked skill folder holds both icons and openai.yaml under secureconfig/ within the chat
    upload's 200-file limit. A path that leaves the root or names no file is refused. When git
    cannot list the tracked skill folder, as outside a git work tree, the run stops at once with
    a one-line message naming the git failure."""
    import json
    repo = GATE.parent.parent
    # The skill zip's entries come from the files git tracks under the skill folder, as the
    # fixtures' tree_at() reads them from git; a failed listing ends the run here, not later.
    listing = skill_listing(repo)
    if listing[0] != 0:
        sys.exit(f"  FAIL  icon cases cannot list the skill folder: {listing[1]}")
    files = listing[1]
    plugin = repo / "plugin"
    skill = repo / SKILL_DIR
    icon = json.loads((plugin / "plugin.json").read_text(encoding="utf-8")).get("icon")
    expect("plugin.json's icon names a file inside the plugin", icon_inside(plugin, icon), 0)
    yaml = (skill / "agents" / "openai.yaml").read_text(encoding="utf-8")
    expect("openai.yaml holds exactly an interface: block with the six documented keys",
           interface_problems(yaml), 0)
    for key in ("icon_small", "icon_large"):
        expect(f"openai.yaml's {key} names a file relative to the skill root",
               icon_inside(skill, icon_value(yaml, key)), 0)
    # The checker itself refuses a missing file and a path that leaves the root.
    expect("an icon path naming no file is refused",
           icon_inside(plugin, "./assets/missing.png"), 1, "names no regular file")
    expect("an icon path leaving the root is refused",
           icon_inside(skill, "./../../plugin.json"), 1, "outside")
    expect("an icon path without ./ is refused", icon_inside(plugin, "assets/x.png"), 1,
           "is not a ./ path")
    for value in (None, 7, ["./assets/secureconfig.png"], {"path": "./x.png"}):
        expect(f"a non-string icon value {value!r} is refused, not raised",
               icon_inside(plugin, value), 1, "is not a ./ path")
    # The interface: check refuses any other shape of openai.yaml.
    head = "interface:\n"
    body = "".join(f'  {key}: "v"\n' for key in INTERFACE_KEYS)
    for name, text, needle in (
            ("an extra key", head + body + '  extra: "v"\n', "not exactly"),
            ("a missing key", head + body.replace('  brand_color: "v"\n', ""), "not exactly"),
            ("a repeated key", head + body + '  icon_small: "v"\n', "not exactly"),
            ("a second top-level block", head + body + "other:\n", "is not '  <key>: <value>'"),
            ("a nested key", head + body + '    deep: "v"\n', "is not '  <key>: <value>'"),
            ("an empty value", head + body.replace('brand_color: "v"', "brand_color:"),
             "is not '  <key>: <value>'"),
            ("no interface: line", body, "not 'interface:'"),
            ("a comment before interface:", "# note\n" + head + body, "not 'interface:'")):
        expect(f"an openai.yaml with {name} is refused", interface_problems(text), 1, needle)
    expect("an openai.yaml of exactly the six keys in another order passes",
           interface_problems(head + "".join(f'  {key}: "v"\n'
                                             for key in reversed(INTERFACE_KEYS))), 0)
    # The listing refuses a folder outside any git work tree and a repository that tracks no
    # file under the skill folder, with one line naming the git failure.
    with tempfile.TemporaryDirectory() as directory:
        bare = Path(directory) / "not-a-repo"
        bare.mkdir()
        got = skill_listing(bare)
        expect("listing the skill folder outside a git work tree fails with one line naming git",
               (got[0], got[1] if isinstance(got[1], str) else str(sorted(got[1]))), 1,
               "git ls-files under plugin/skills/secureconfig/", "exited 128")
        expect("that failure is one line", (0 if "\n" not in str(got[1]) else 1, str(got[1])), 0)
        empty = Path(directory) / "empty-repo"
        empty.mkdir()
        git(empty, "init", "-q")
        got = skill_listing(empty)
        expect("listing a repository that tracks no skill file fails rather than listing none",
               (got[0], got[1] if isinstance(got[1], str) else str(sorted(got[1]))), 1,
               "git ls-files under plugin/skills/secureconfig/", "exited 1")
    expect("a failed entries() never passes the file limit",
           file_limit((1, "ArchiveError: the zip would hold 201 files")), 1, "entries() failed")
    expect("201 listed paths fail the file limit",
           file_limit((0, "\n".join(f"secureconfig/{i}" for i in range(201)))), 1, "201 files")
    skill_kind = _archives.ARCHIVES[0]
    try:
        paths = [path for path, _, _ in _archives.entries(files, skill_kind)]
        got = (0, "\n".join(paths))
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    expect("the skill zip holds both icons and openai.yaml under secureconfig/", got, 0,
           "secureconfig/assets/secureconfig.svg", "secureconfig/assets/secureconfig.png",
           "secureconfig/agents/openai.yaml")
    expect("the skill zip stays within the chat upload's file limit", file_limit(got), 0)


def flat_release_cases(tmp):
    """A first release at FLAT_SINCE, built and checked end to end by the shipped entry point:
    six assets, a five-line SHA256SUMS with the flat zip between the two others, a flat zip
    holding the skill folder's files at its root, the flat description in body.md, and a
    missing or tampered flat zip refused."""
    repo = tmp / "flat"
    c = build(repo, version={11: _archives.FLAT_SINCE})
    out = tmp / "flat-out"
    code, text = release(repo, c[11], FLAT_TAG, None, out)
    sums = (out / "assets" / "SHA256SUMS").read_text(encoding="ascii") \
        if (out / "assets" / "SHA256SUMS").is_file() else ""
    listed = tuple(line.split("  ", 1)[1] for line in sums.splitlines())
    present = sorted(os.listdir(out / "assets")) if (out / "assets").is_dir() else []
    six = listed == FLAT_ASSETS and present == sorted((*FLAT_ASSETS, "SHA256SUMS"))
    expect(f"a first release at FLAT_SINCE, {FLAT_TAG}, passes with six assets, its SHA256SUMS "
           "listing five with the flat zip after the skill zip",
           (code if code != 0 or six else 1, f"listed {listed}; present {present}\n{text}"), 0,
           OK, RECORDED)
    expect("names() gives the six asset names at FLAT_SINCE",
           (0 if check_release.names(FLAT_TAG) == (*FLAT_ASSETS, "SHA256SUMS") else 1,
            str(check_release.names(FLAT_TAG))), 0)
    if (out / "assets" / FLAT_ZIP).is_file():
        found = zip_problems((out / "assets" / FLAT_ZIP).read_bytes(),
                             tree_at(repo, c[11], SKILL_DIR))
        problems = [problem for rule in found.values() for problem in rule]
    else:
        problems = [f"{FLAT_ZIP} was not built"]
    expect("the flat zip holds exactly the skill folder's files at its root, with the zip rules",
           (1 if problems else 0, "; ".join(problems)), 0)
    body = (out / "body.md").read_text(encoding="utf-8") if (out / "body.md").is_file() else ""
    expect("the body describes the flat zip between the skill zip and the plugin zip",
           (0 if body.find(FLAT_SKILL_ZIP) < body.find(FLAT_ZIP) < body.find(FLAT_PLUGIN_ZIP)
            else 1, body), 0,
           f"- The `{FLAT_ZIP}` asset is the same skill files as the skill zip with no top-level "
           "folder, so `SKILL.md` and every other file are at the zip's root.\n")
    copy = tmp / "flat-missing"
    gate(repo, c[11], FLAT_TAG, None, copy, "--build")
    if (copy / "assets" / FLAT_ZIP).is_file():
        (copy / "assets" / FLAT_ZIP).unlink()
    expect("a release at FLAT_SINCE whose flat zip is missing is refused",
           gate(repo, c[11], FLAT_TAG, None, copy), 1,
           f"{FLAT_ZIP} is missing or not a regular file",
           "was not run because an earlier check failed")
    copy = tmp / "flat-tampered"
    gate(repo, c[11], FLAT_TAG, None, copy, "--build")
    if (copy / "assets").is_dir():
        (copy / "assets" / FLAT_ZIP).write_bytes(b"PK\x05\x06" + bytes(18))
    expect("a release at FLAT_SINCE whose flat zip was changed after the build is refused",
           gate(repo, c[11], FLAT_TAG, None, copy), 1,
           f"{FLAT_ZIP} differs from its rebuild", f"SHA256SUMS does not verify {FLAT_ZIP}",
           "was not run because an earlier check failed")


def snapshot(path):
    """What path holds, to show a refused --build left it exactly as it was: its kind, mode and
    modification time, and for a directory each entry's relative path, kind and bytes."""
    info = path.lstat()
    if not path.is_dir():
        return ("file", info.st_mode, info.st_mtime_ns, path.read_bytes())
    entries = {str(p.relative_to(path)): (p.read_bytes() if p.is_file() else None)
               for p in sorted(path.rglob("*"))}
    return ("directory", info.st_mode, info.st_mtime_ns, entries)


def tree_files(path):
    """{relative path: bytes} for each file under path, and each directory's relative path."""
    return {str(p.relative_to(path)): (p.read_bytes() if p.is_file() else None)
            for p in sorted(path.rglob("*"))}


# A release, as examine() returns it, for the in-process cases of install().
FAKE_RELEASE = {"body": b"body\n", "files": [("one.txt", b"1\n"), ("two.txt", b"2\n"),
                                             ("SHA256SUMS", b"sums\n")]}
# The entry point with sys.platform set to one that has no rename refusing an existing entry.
NO_RENAME = PINNED.replace("runpy.run_path", "sys.platform = 'plan9'; runpy.run_path")
# The entry point with ctypes.CDLL replaced by None, so loading the C library raises TypeError,
# as ctypes.CDLL(None) does on Windows.
LOAD_TYPEERROR = PINNED.replace("runpy.run_path", "import ctypes; ctypes.CDLL = None; "
                                "runpy.run_path")
# The entry point on a simulated Windows: sys.platform is win32, set after the standard library
# modules the check imports are loaded (subprocess and shutil read it once, at import), and
# os.open() of a directory raises PermissionError, as it does there.
WINDOWS = ("import argparse, dataclasses, datetime, errno, hashlib, io, json, os, pathlib, re\n"
           "import secrets, shutil, stat, subprocess, sys, tarfile, tempfile, time, zipfile\n"
           "real_open = os.open\n"
           "def windows_open(path, flags, *args, **kwargs):\n"
           "    if os.path.isdir(path):\n"
           "        raise PermissionError(13, 'Permission denied (simulated)', path)\n"
           "    return real_open(path, flags, *args, **kwargs)\n"
           "os.open = windows_open\n"
           "sys.platform = 'win32'\n" + PINNED)
# The entry point with one file of the release directory, RELEASE_FAULT_PATH, failing as
# RELEASE_FAULT_CALL says: "open" makes os.open() of it raise EACCES, as for a file the publisher
# cannot read where a mode of 0 does not stop the test, and "fstat" makes os.fstat() of the
# descriptor opened on it raise EIO.
FAULT = ("import os\n"
         "FAULT_PATH = os.environ['RELEASE_FAULT_PATH']\n"
         "FAULT_CALL = os.environ['RELEASE_FAULT_CALL']\n"
         "WATCHED = set()\n"
         "real_open, real_fstat = os.open, os.fstat\n"
         "def faulty_open(path, flags, *args, **kwargs):\n"
         "    if FAULT_CALL == 'open' and os.fspath(path) == FAULT_PATH:\n"
         "        raise PermissionError(13, 'Permission denied (simulated)', FAULT_PATH)\n"
         "    descriptor = real_open(path, flags, *args, **kwargs)\n"
         "    if os.fspath(path) == FAULT_PATH:\n"
         "        WATCHED.add(descriptor)\n"
         "    return descriptor\n"
         "def faulty_fstat(descriptor, *args, **kwargs):\n"
         "    if FAULT_CALL == 'fstat' and descriptor in WATCHED:\n"
         "        WATCHED.discard(descriptor)\n"
         "        raise OSError(5, 'Input/output error (simulated)')\n"
         "    return real_fstat(descriptor, *args, **kwargs)\n"
         "os.open, os.fstat = faulty_open, faulty_fstat\n" + PINNED)
# The entry point with os.fsync() patched: DEST is the --dir argument, and STEP(descriptor) runs
# before each real fsync(); FILES counts the regular files fsynced so far.
FSYNC_HOOK = ("import os, shutil, stat, sys\n"
              "DEST = sys.argv[sys.argv.index('--dir') + 1]\n"
              "PARENT = os.stat(os.path.dirname(DEST))\n"
              "FILES = []\n"
              "real_fsync = os.fsync\n"
              "def hooked(descriptor):\n"
              "    info = os.fstat(descriptor)\n"
              "    if stat.S_ISREG(info.st_mode):\n"
              "        FILES.append(descriptor)\n"
              "    STEP(info)\n"
              "    return real_fsync(descriptor)\n"
              "os.fsync = hooked\n")
# The parent's fsync after the rename fails with EIO; the probe before any write, while DEST does
# not exist yet, succeeds.
PARENT_EIO = (FSYNC_HOOK
              + "def STEP(info):\n"
                "    if ((info.st_dev, info.st_ino) == (PARENT.st_dev, PARENT.st_ino)\n"
                "            and os.path.lexists(DEST)):\n"
                "        raise OSError(5, 'Input/output error (simulated)')\n" + PINNED)
# A KeyboardInterrupt (SIGINT) at the parent's fsync after the rename, once DEST is in place.
PARENT_INTERRUPT = PARENT_EIO.replace("raise OSError(5, 'Input/output error (simulated)')",
                                      "raise KeyboardInterrupt")
# A destination appears, as an empty directory or a file, after two files are written.
RACE = (FSYNC_HOOK
        + "def STEP(info):\n"
          "    if len(FILES) == 2 and not os.path.lexists(DEST):\n"
          "        if os.environ.get('RACE_KIND') == 'file':\n"
          "            with open(DEST, 'xb') as stream:\n"
          "                stream.write(b'theirs\\n')\n"
          "        else:\n"
          "            os.mkdir(DEST)\n" + PINNED)
# The third file's fsync fails with ENOSPC, and removing the staging directory does nothing.
STAGING_KEPT = (FSYNC_HOOK
                + "def STEP(info):\n"
                  "    if len(FILES) == 3:\n"
                  "        raise OSError(28, 'No space left on device (simulated)')\n"
                  "real_rmtree = shutil.rmtree\n"
                  "def kept(path, *args, **kwargs):\n"
                  "    if '.staging-' not in os.path.basename(path):\n"
                  "        return real_rmtree(path, *args, **kwargs)\n"
                  "shutil.rmtree = kept\n" + PINNED)
# A KeyboardInterrupt (SIGINT) at the third file's fsync; with RELEASE_KEEP_STAGING set, removing
# the staging directory does nothing.
INTERRUPTED = (FSYNC_HOOK
               + "def STEP(info):\n"
                 "    if len(FILES) == 3:\n"
                 "        raise KeyboardInterrupt\n"
                 "real_rmtree = shutil.rmtree\n"
                 "def kept(path, *args, **kwargs):\n"
                 "    if '.staging-' not in os.path.basename(path):\n"
                 "        return real_rmtree(path, *args, **kwargs)\n"
                 "if os.environ.get('RELEASE_KEEP_STAGING'):\n"
                 "    shutil.rmtree = kept\n" + PINNED)


class FakeRename:
    """A stand-in for renameat2() or renamex_np(): it records the argtypes and restype set on it
    when called, and the arguments of each call, and fails with errno code, or succeeds when code
    is 0."""

    def __init__(self, code):
        self.code, self.argtypes, self.restype, self.seen, self.calls = code, None, None, [], []

    def __call__(self, *args):
        import ctypes
        self.seen.append((self.argtypes, self.restype))
        self.calls.append(args)
        if self.code:
            ctypes.set_errno(self.code)
            return -1
        return 0


@contextlib.contextmanager
def patched(platform=None, load=None):
    """sys.platform and ctypes.CDLL replaced for one in-process case, then restored."""
    import ctypes
    saved = sys.platform, ctypes.CDLL
    try:
        if platform is not None:
            sys.platform = platform
        if load is not None:
            ctypes.CDLL = load
        yield
    finally:
        sys.platform, ctypes.CDLL = saved


def fake_libc(rename):
    """A ctypes.CDLL replacement whose C library offers rename as renameat2 and renamex_np."""
    def load(*args, **kwargs):
        return type("FakeLibc", (), {"renameat2": rename, "renamex_np": rename})()
    return load


def raising(error, loads):
    """A ctypes.CDLL replacement that records the platform it was called on, then raises."""
    def load(*args, **kwargs):
        loads.append(sys.platform)
        raise error
    return load


def build_with(repo, target, out, program, extra_env=None):
    """The finished --build of the first release into out, run through the entry point with
    program in place of PINNED."""
    command = pinned(repo)
    command[command.index(PINNED)] = program
    env = environment(repo)
    env.update(extra_env or {})
    return subprocess.run([*command, "--repo", str(repo), "--target", target, "--tag", "v1.0.11",
                           "--first", "--gates-check-run", RUN, "--dir", str(out), "--build"],
                          cwd=repo, capture_output=True, text=True, env=env, timeout=600)


def one_line(done, *needles):
    """(0 when done printed exactly one stdout line, a FAIL line holding every needle, and nothing
    on stderr, else 1, and what it printed)."""
    lines = done.stdout.splitlines()
    ok = (len(lines) == 1 and lines[0].startswith("  FAIL  ")
          and all(n in lines[0] for n in needles) and not done.stderr)
    return 0 if ok else 1, f"stdout {done.stdout!r}; stderr {done.stderr!r}"


def install_outcome(parent, platform=None, load=None):
    """(the exception install() raised into parent/out under the patches, or None, and the
    entries then left in parent)."""
    parent.mkdir()
    try:
        with patched(platform, load):
            check_release.install(parent / "out", FAKE_RELEASE)
        raised = None
    except Exception as exc:  # noqa: BLE001
        raised = exc
    return raised, sorted(os.listdir(parent))


def install_fix_cases(tmp, repo, target):
    """The review fixes: the platform is decided before the C library is loaded, and a load that
    raises TypeError or OSError stops with no_rename(); each errno that means the file system has
    no such rename stops with no_rename(), another stays an OSError; the rename function gets
    argtypes and restype; every file, the staging directory and the parent are fsynced; and a
    destination that appears during the write, or is a symlink, is refused and left as it was."""
    one_step = "cannot publish the release directory in one step"
    loads = []
    for number, (platform, error) in enumerate((
            ("win32", TypeError("no library named None (simulated)")),
            (None, TypeError("no library named None (simulated)")),
            (None, OSError(2, "no C library (simulated)")),
            ("darwin", OSError(2, "no C library (simulated)")))):
        del loads[:]
        raised, left = install_outcome(tmp / f"load-{number}", platform, raising(error, loads))
        named = platform or sys.platform
        ok = (isinstance(raised, check_release.CannotCheck) and one_step in str(raised)
              and "\n" not in str(raised) and not left
              and loads == ([] if named == "win32" else [named]))
        expect(f"on {named} a C library load raising {type(error).__name__} stops --build with "
               "no_rename() and leaves nothing", (0 if ok else 1,
                                                 f"{raised!r}; loads {loads}; left {left}"), 0)

    parent = tmp / "load-typeerror"
    parent.mkdir()
    command = pinned(repo)
    command[command.index(PINNED)] = LOAD_TYPEERROR
    done = subprocess.run([*command, "--repo", str(repo), "--target", target, "--tag", "v1.0.11",
                           "--first", "--gates-check-run", RUN, "--dir", str(parent / "out"),
                           "--build"], cwd=repo, capture_output=True, text=True,
                          env=environment(repo), timeout=600)
    left = sorted(os.listdir(parent))
    expect("a C library load raising TypeError stops --build with exit 2 and no traceback",
           (done.returncode, done.stdout + done.stderr), 2, one_step, "TypeError",
           absent=("  ok    built", "Traceback"))
    got = one_line(done, one_step)
    expect("that refusal is one stdout line, nothing on stderr, and leaves nothing",
           (got[0] or (1 if left else 0), f"{got[1]}; left {left}"), 0)

    # The platform and the directory fsync are decided before the staging directory is made.
    made, wrote = [], []
    real_mkdir, real_write = os.mkdir, check_release.write_file
    for number, (platform, denied) in enumerate((("win32", False), ("plan9", False),
                                                 (None, True))):
        del made[:], wrote[:]
        real_open = os.open

        def refusing_open(path, flags, *args, **kwargs):
            if denied and os.path.isdir(path):
                raise PermissionError(13, "Permission denied (simulated)", path)
            return real_open(path, flags, *args, **kwargs)

        try:
            os.mkdir = lambda path, *args, **kwargs: (made.append(path),
                                                      real_mkdir(path, *args, **kwargs))
            check_release.write_file = lambda path, data: (wrote.append(path),
                                                           real_write(path, data))
            os.open = refusing_open
            raised, left = install_outcome(tmp / f"early-{number}", platform)
        finally:
            os.mkdir, check_release.write_file, os.open = real_mkdir, real_write, real_open
        needle = "cannot be opened as a directory to fsync it" if denied else one_step
        ok = (isinstance(raised, check_release.CannotCheck) and needle in str(raised)
              and "\n" not in str(raised) and not made[1:] and not wrote and not left)
        what = ("a parent that cannot be opened for fsync()" if denied
                else f"the platform {platform}")
        expect(f"{what} stops --build before the staging directory is made or anything written",
               (0 if ok else 1, f"{raised!r}; made {made}; wrote {wrote}; left {left}"), 0)

    parent = tmp / "windows"
    parent.mkdir()
    done = build_with(repo, target, parent / "out", WINDOWS)
    left = sorted(os.listdir(parent))
    expect("on simulated Windows, where a directory cannot be opened, --build stops with exit 2 "
           "and the no_rename() line, not a permission error",
           (done.returncode, done.stdout + done.stderr), 2, one_step, "(win32)",
           absent=("  ok    built", "Traceback", "Permission denied"))
    got = one_line(done, one_step)
    expect("that refusal is one stdout line, nothing on stderr, and writes nothing",
           (got[0] or (1 if left else 0), f"{got[1]}; left {left}"), 0)

    import ctypes
    import errno
    host_same = errno.EOPNOTSUPP == errno.ENOTSUP
    for name in ("ENOSYS", "EINVAL", "ENOTSUP", "EOPNOTSUPP", "EOPNOTSUPP on macOS"):
        rename = FakeRename(102 if name == "EOPNOTSUPP on macOS" else getattr(errno, name))
        saved = errno.EOPNOTSUPP
        try:
            if name == "EOPNOTSUPP on macOS" and host_same:
                # macOS numbers EOPNOTSUPP 102 and ENOTSUP 45; here both are one number.
                errno.EOPNOTSUPP = 102
            folder = f"errno-{name.split()[0]}" + ("-macos" if " " in name else "")
            raised, left = install_outcome(tmp / folder, None, fake_libc(rename))
        finally:
            errno.EOPNOTSUPP = saved
        ok = (isinstance(raised, check_release.CannotCheck) and one_step in str(raised)
              and len(rename.seen) == 1 and not left)
        made = "no_rename()" if name == "ENOSYS" else "no_file_system_rename()"
        kind = (not isinstance(raised, check_release.NoFileSystemRename) if name == "ENOSYS"
                else isinstance(raised, check_release.NoFileSystemRename))
        expect(f"a rename failing with {name} stops --build with {made} and leaves nothing",
               (0 if ok and kind else 1, f"{raised!r}; left {left}"), 0)
        if name == "ENOSYS":
            # The C library has the rename, so the kernel or a sandbox refused it; no_rename()
            # advises a kernel and no sandbox, not another platform.
            expect("a rename failing with ENOSYS names the kernel and advises running outside a "
                   "sandbox on a kernel that has it, not another platform, the C library or a "
                   "file system", (0, str(raised)), 0,
                   "the kernel here", "(ENOSYS)",
                   "run it outside any sandbox that blocks that system call, on a kernel that "
                   "provides it",
                   absent=("glibc", "file system", "Linux or macOS"))
        else:
            # The platform has the rename; the file system holding the destination does not.
            # Where EOPNOTSUPP and ENOTSUP are one number, the message names it ENOTSUP.
            spelled = "ENOTSUP" if name == "EOPNOTSUPP" and host_same else name.split()[0]
            expect(f"a rename failing with {name} names the file system and a local one, not "
                   "another platform", (0, str(raised)), 0,
                   f"the file system holding {tmp / folder} cannot do the rename",
                   f"({spelled})", "build it on a local file system",
                   absent=("Linux or macOS", "ENETRESET"))
    rename = FakeRename(errno.EACCES)
    raised, left = install_outcome(tmp / "errno-EACCES", None, fake_libc(rename))
    ok = (isinstance(raised, OSError) and raised.errno == errno.EACCES
          and not isinstance(raised, check_release.CannotCheck) and not left)
    expect("a rename failing with another errno raises that OSError and leaves nothing",
           (0 if ok else 1, f"{raised!r}; left {left}"), 0)

    for platform, argtypes in (("linux", (ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                                          ctypes.c_char_p, ctypes.c_uint)),
                               ("darwin", (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint))):
        rename = FakeRename(0)
        parent = tmp / f"argtypes-{platform}"
        parent.mkdir()
        try:
            with patched(platform, fake_libc(rename)):
                check_release.rename_noreplace(parent / "src", parent / "dst")
            got = (0 if rename.seen and tuple(rename.seen[0][0] or ()) == argtypes
                   and rename.seen[0][1] is ctypes.c_int else 1, str(rename.seen))
        except Exception as exc:  # noqa: BLE001
            got = (1, f"{type(exc).__name__}: {exc}")
        expect(f"the {platform} rename is called with its argtypes and restype set", got, 0)
        src, dst = os.fsencode(parent / "src"), os.fsencode(parent / "dst")
        # The C headers' values, written out so a changed constant fails here too.
        wanted = ((-100, src, -100, dst, 1) if platform == "linux" else (src, dst, 0x4))
        expect(f"the {platform} rename is called once, source then destination, with its flag "
               + ("RENAME_NOREPLACE and AT_FDCWD" if platform == "linux" else "RENAME_EXCL"),
               (0 if rename.calls == [wanted] else 1, f"calls {rename.calls}; wanted {wanted}"),
               0)

    parent = tmp / "nametoolong"
    parent.mkdir()
    real_mkdir = os.mkdir

    def too_long(path, *args, **kwargs):
        if ".staging-" in os.path.basename(path):
            raise OSError(errno.ENAMETOOLONG, "File name too long (simulated)", path)
        return real_mkdir(path, *args, **kwargs)

    try:
        os.mkdir = too_long
        check_release.install(parent / "out", FAKE_RELEASE)
        got = (1, "install() returned after the staging name was too long")
    except check_release.CannotCheck as exc:
        left = sorted(os.listdir(parent))
        ok = ("staging directory name '.out.staging-" in str(exc)
              and "26 characters longer than 'out', is too long here" in str(exc)
              and "use a shorter --dir name" in str(exc) and "\n" not in str(exc) and not left)
        got = (0 if ok else 1, f"{exc}; left {left}")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    finally:
        os.mkdir = real_mkdir
    expect("a staging directory name too long for the file system (ENAMETOOLONG) stops --build "
           "with one line asking for a shorter --dir name, and leaves nothing", got, 0)

    parent = tmp / "fsync"
    parent.mkdir()
    out = parent / "out"
    synced = []
    original = os.fsync

    def recording(descriptor):
        info = os.fstat(descriptor)
        synced.append(((info.st_dev, info.st_ino), os.path.lexists(out)))
        return original(descriptor)

    try:
        os.fsync = recording
        check_release.install(out, FAKE_RELEASE)
        got = None
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    finally:
        os.fsync = original
    if got is None:
        def key(path):
            info = path.lstat()
            return info.st_dev, info.st_ino
        before = {key(p) for p in [out, *out.rglob("*")]}
        early = {node for node, published in synced[1:-1] if not published}
        ok = (synced[0] == (key(parent), False) and early == before
              and len(synced) == len(before) + 2 and synced[-1] == (key(parent), True))
        got = (0 if ok else 1, f"synced {synced}; expected the parent, then {sorted(before)}, "
               "then the parent")
    expect("a --build fsyncs the parent before it writes, each file, assets/ and the staging "
           "directory before the rename, and the parent after it", got, 0)

    for kind in ("an empty directory", "a file"):
        parent = tmp / f"race-{kind.split()[-1]}"
        parent.mkdir()
        out = parent / "out"
        written = []
        state = {}
        original = check_release.write_file

        def racing(path, data):
            if len(written) == 2:
                if kind == "a file":
                    out.write_bytes(b"theirs\n")
                else:
                    out.mkdir()
                state["before"] = snapshot(out)
            original(path, data)
            written.append(path.name)

        try:
            check_release.write_file = racing
            check_release.install(out, FAKE_RELEASE)
            got = (1, "install() replaced or wrote over the entry that appeared")
        except FileExistsError as exc:
            left = sorted(os.listdir(parent))
            ok = snapshot(out) == state.get("before") and left == ["out"]
            got = (0 if ok else 1, f"{exc}; left {left}")
        except Exception as exc:  # noqa: BLE001
            got = (1, f"{type(exc).__name__}: {exc}")
        finally:
            check_release.write_file = original
        expect(f"a destination that appears as {kind} during the write is refused, left as it "
               "was, and no staging directory is left", got, 0)

    for kind in ("a symlink to a directory", "a dangling symlink"):
        parent = tmp / f"symlink-{kind.split()[1]}"
        parent.mkdir()
        (parent / "elsewhere").mkdir()
        out = parent / "out"
        out.symlink_to("elsewhere" if kind == "a symlink to a directory" else "missing")
        before = (os.readlink(out), sorted(os.listdir(parent)), os.listdir(parent / "elsewhere"))
        try:
            check_release.install(out, FAKE_RELEASE)
            got = (1, "install() wrote through or over the symlink")
        except check_release.CannotCheck as exc:
            after = (os.readlink(out), sorted(os.listdir(parent)),
                     os.listdir(parent / "elsewhere"))
            got = (0 if "already exists" in str(exc) and after == before else 1,
                   f"{exc}; {after}")
        except Exception as exc:  # noqa: BLE001
            got = (1, f"{type(exc).__name__}: {exc}")
        expect(f"a destination that is {kind} is refused and left as it was", got, 0)


def symlink_cases(tmp, repo, target, built):
    """Checks 7 and 8 refuse a symbolic link in the release directory: each case is exit 1 with
    exactly one finding line naming the path, then the suite's not-run line. The links are a
    body.md whose target holds the right bytes, and a skill zip, an assets/ directory and a
    SHA256SUMS whose targets hold other bytes, so reading or verifying anything through the
    link would add a "differs" or "does not verify" line; and a dangling body.md, skill zip,
    SHA256SUMS and assets/. A --dir that is itself a symbolic link to a clean release directory
    (built, the clean later release) passes. An assets/ or --dir that is a regular file or FIFO,
    and a body.md or named asset that is a directory or FIFO, are each one finding naming it, as
    is an extra symbolic link under assets/. An asset that cannot be opened (EACCES) and a
    body.md whose fstat() fails (EIO) are exit 2 with one cannot-check line naming it. Then
    read_regular_cases() runs read_regular() and compare() in-process."""
    refused = "was not run because an earlier check failed"

    def one_finding(result, path):
        """result, with a marker appended unless exactly one finding line names path."""
        code, out = result
        fails = [line for line in out.splitlines() if line.startswith("  FAIL  ")]
        findings = [line for line in fails if refused not in line]
        if len(findings) == 1 and str(path) in findings[0]:
            return code, out
        return code, out + "\n[not exactly one finding line naming the path]"

    def fresh(name):
        copy = tmp / name
        gate(repo, target, "v1.0.13", "v1.0.11", copy, "--build")
        return copy

    def relink(path, outside, data=None):
        """path replaced by a link to outside, which holds data, or path's own bytes."""
        outside.write_bytes(path.read_bytes() if data is None else data)
        path.unlink()
        path.symlink_to(outside)

    def clone(name):
        copy = tmp / name
        shutil.copytree(built, copy, symlinks=True)
        return copy

    linked = "is a symbolic link; the release directory must hold the file itself"
    copy = fresh("symlinked-body")
    relink(copy / "body.md", tmp / "outside-body.md")
    expect("a symlinked body.md with the right bytes is refused with one finding naming it",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "body.md"), 1,
           f"{copy / 'body.md'} {linked}", refused,
           absent=("[not exactly one", "body.md is missing"))

    copy = fresh("symlinked-zip")
    asset = copy / "assets" / SKILL_ZIP
    relink(asset, tmp / f"outside-{SKILL_ZIP}", b"other bytes, not the skill zip\n")
    expect("a symlinked asset whose target holds other bytes is refused with one finding naming "
           "it as a link, and nothing is compared or verified through it",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), asset), 1,
           f"{asset} is missing or not a regular file: it {linked}", refused,
           absent=("[not exactly one", "does not verify", "differs", "not a release asset here"))

    copy = fresh("symlinked-assets")
    moved = tmp / "outside-assets"
    (copy / "assets").rename(moved)
    (moved / SKILL_ZIP).write_bytes(b"other bytes, not the skill zip\n")
    (copy / "assets").symlink_to(moved, target_is_directory=True)
    expect("a symlinked assets/ directory whose skill zip holds other bytes is refused with one "
           "finding, and nothing under it is read",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "assets"), 1,
           f"{copy / 'assets'} is a symbolic link; the release directory must hold the assets/ "
           "directory itself", refused,
           absent=("[not exactly one", "not a regular file", "differs", "does not verify"))

    copy = fresh("dangling-body")
    (copy / "body.md").unlink()
    (copy / "body.md").symlink_to(tmp / "no-such-body.md")
    expect("a dangling body.md symlink is refused as a link, not reported as missing",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "body.md"), 1,
           f"{copy / 'body.md'} {linked}", refused,
           absent=("[not exactly one", "body.md is missing"))

    alias = tmp / "linked-dir"
    alias.symlink_to(built, target_is_directory=True)
    expect("a --dir that is itself a symbolic link to a clean release directory passes",
           gate(repo, target, "v1.0.13", "v1.0.11", alias), 0, OK, RECORDED,
           absent=("FAIL",))

    copy = clone("symlinked-sums")
    sums = copy / "assets" / "SHA256SUMS"
    wrong = b"".join(b"0" * 64 + line[64:] for line in sums.read_bytes().splitlines(True))
    relink(sums, tmp / "outside-SHA256SUMS", wrong)
    expect("a symlinked SHA256SUMS whose target holds wrong digests is refused with one finding "
           "naming it, and nothing is verified through it",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), sums), 1,
           f"{sums} is missing or not a regular file: it {linked}", refused,
           absent=("[not exactly one", "does not verify", "not a release asset here"))

    for name in (SKILL_ZIP, "SHA256SUMS"):
        copy = clone(f"dangling-{name}")
        dangling = copy / "assets" / name
        dangling.unlink()
        dangling.symlink_to(tmp / f"no-such-{name}")
        expect(f"a dangling {name} symlink is refused once as a link, not reported as missing",
               one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), dangling), 1,
               f"{dangling} is missing or not a regular file: it {linked}", refused,
               absent=("[not exactly one", "not a release asset here", "does not verify"))

    copy = clone("dangling-assets")
    shutil.rmtree(copy / "assets")
    (copy / "assets").symlink_to(tmp / "no-such-assets", target_is_directory=True)
    expect("a dangling assets/ symlink is refused with one finding naming it as a link",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "assets"), 1,
           f"{copy / 'assets'} is a symbolic link", refused,
           absent=("[not exactly one", "assets is missing"))

    for kind in ("regular file", "FIFO"):
        copy = clone(f"assets-{kind.split()[0]}")
        shutil.rmtree(copy / "assets")
        if kind == "FIFO":
            os.mkfifo(copy / "assets")
        else:
            (copy / "assets").write_bytes(b"not a directory\n")
        expect(f"an assets/ that is a {kind} is one finding naming it, not a crash",
               one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "assets"), 1,
               f"{copy / 'assets'} is not a directory", refused,
               absent=("[not exactly one", "cannot check", "Traceback"))

        not_dir = tmp / f"dir-{kind.split()[0]}"
        if kind == "FIFO":
            os.mkfifo(not_dir)
        else:
            not_dir.write_bytes(b"not a directory\n")
        expect(f"a --dir that is a {kind} is one finding naming it, not a crash",
               one_finding(gate(repo, target, "v1.0.13", "v1.0.11", not_dir), not_dir), 1,
               f"{not_dir} is not a directory", refused,
               absent=("[not exactly one", "cannot check", "Traceback"))

    for kind in ("directory", "FIFO"):
        copy = clone(f"body-{kind}")
        (copy / "body.md").unlink()
        if kind == "FIFO":
            os.mkfifo(copy / "body.md")
        else:
            (copy / "body.md").mkdir()
        expect(f"a body.md that is a {kind} is refused once as not a regular file",
               one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "body.md"), 1,
               f"{copy / 'body.md'} is not a regular file", refused,
               absent=("[not exactly one", "body.md is missing", "cannot check"))

        copy = clone(f"asset-{kind}")
        asset = copy / "assets" / SKILL_ZIP
        asset.unlink()
        if kind == "FIFO":
            os.mkfifo(asset)
        else:
            asset.mkdir()
        expect(f"a named asset that is a {kind} is refused once as not a regular file, and "
               "SHA256SUMS does not add a second finding for it",
               one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), asset), 1,
               f"{asset} is missing or not a regular file: it is a", refused,
               absent=("[not exactly one", "not a release asset here", "cannot check"))

    copy = clone("extra-link")
    extra = copy / "assets" / "extra.txt"
    (tmp / "outside-extra.txt").write_bytes(b"not a release asset\n")
    extra.symlink_to(tmp / "outside-extra.txt")
    expect("an extra symlinked entry under assets/ is one finding naming it as not a release "
           "asset", one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), extra), 1,
           f"{extra} is not a release asset", refused,
           absent=("[not exactly one", "cannot check", "does not verify", "differs"))

    copy = clone("missing-asset")
    asset = copy / "assets" / SKILL_ZIP
    asset.unlink()
    expect("a missing asset is exactly one finding naming it, and SHA256SUMS does not add a "
           "second one for it", one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), asset),
           1, f"{asset} is missing or not a regular file", refused,
           absent=("[not exactly one", "not a release asset here", "cannot check"))

    copy = clone("missing-assets")
    shutil.rmtree(copy / "assets")
    expect("a missing assets/ is exactly one finding naming it, and nothing under it is compared",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", copy), copy / "assets"), 1,
           f"{copy / 'assets'} is missing", refused,
           absent=("[not exactly one", "not a regular file", "cannot check"))

    absent_dir = tmp / "no-such-release-dir"
    expect("a missing --dir is exactly one finding naming it, and nothing under it is compared",
           one_finding(gate(repo, target, "v1.0.13", "v1.0.11", absent_dir), absent_dir), 1,
           f"{absent_dir} is missing", refused,
           absent=("[not exactly one", "body.md is missing", "not a regular file", "cannot check"))

    def cannot_check(result, path):
        """result, with a marker appended unless its only FAIL line is the cannot-check line
        naming path."""
        code, out = result
        fails = [line for line in out.splitlines() if line.startswith("  FAIL  ")]
        if (len(fails) == 1 and "cannot check the release candidate" in fails[0]
                and str(path) in fails[0]):
            return code, out
        return code, out + "\n[not exactly one cannot-check line naming the path]"

    copy = clone("unreadable-asset")
    asset = copy / "assets" / SKILL_ZIP
    asset.chmod(0)
    try:
        if os.access(asset, os.R_OK):  # privileged, so a mode of 0 does not stop reading
            result = gate(repo, target, "v1.0.13", "v1.0.11", copy, program=FAULT,
                          extra_env={"RELEASE_FAULT_PATH": str(asset),
                                     "RELEASE_FAULT_CALL": "open"})
        else:
            result = gate(repo, target, "v1.0.13", "v1.0.11", copy)
    finally:
        asset.chmod(0o644)
    expect("an asset that cannot be opened (EACCES) means the check could not run: exit 2 with "
           "one line naming it, not a finding", cannot_check(result, asset), 2,
           "Permission denied", absent=("[not exactly one", refused, "not a regular file"))

    copy = clone("fstat-body")
    result = gate(repo, target, "v1.0.13", "v1.0.11", copy, program=FAULT,
                  extra_env={"RELEASE_FAULT_PATH": str(copy / "body.md"),
                             "RELEASE_FAULT_CALL": "fstat"})
    expect("an fstat() of body.md failing with EIO means the check could not run: exit 2 with "
           "one line naming it, not a finding", cannot_check(result, copy / "body.md"), 2,
           "Input/output error", absent=("[not exactly one", refused, "not a regular file"))

    read_regular_cases(tmp)


@contextlib.contextmanager
def os_patched(name, replacement):
    """os.<name> replaced by replacement(real) for the block, then restored."""
    real = getattr(os, name)
    setattr(os, name, replacement(real))
    try:
        yield
    finally:
        setattr(os, name, real)


def attempt(function, *args):
    """function(*args), or the name and text of the exception it raised."""
    try:
        return function(*args)
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {exc}"


def read_regular_cases(tmp):
    """read_regular() and compare() in-process, with lstat() patched to hide what is really at a
    path, as if it were swapped in after the lstat(): a link is still refused by O_NOFOLLOW and
    never read through, even when its target holds other bytes, a FIFO is refused by fstat()
    without hanging, a directory is refused by fstat() as a directory, and every errno the
    platform gives O_NOFOLLOW on a link is read as a link. An EACCES from lstat() or open() on
    body.md or from listing assets/, and an EIO from fstat() or read(), is raised naming the
    path, so main() exits 2: the check could not run, which is not a finding."""
    linked = check_release.LINKED
    files = [("one.txt", b"1\n"), ("two.txt", b"2\n")]
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files)
    release = {"body": b"body\n", "files": [*files, ("SHA256SUMS", sums.encode())]}
    directory = tmp / "in-process-release"
    (directory / "assets").mkdir(parents=True)
    (directory / "body.md").write_bytes(release["body"])
    for name, data in release["files"]:
        (directory / "assets" / name).write_bytes(data)
    clean = check_release.compare(directory, release)
    expect("compare() in-process passes a clean release directory", (len(clean), repr(clean)), 0)

    hidden = directory / "assets" / "one.txt"
    elsewhere = tmp / "in-process-elsewhere"
    elsewhere.write_bytes(b"other bytes\n")
    hidden.unlink()
    hidden.symlink_to(elsewhere)
    regular = os.stat(elsewhere)

    def hiding(real):
        return lambda path, *a, **k: regular if Path(path) == hidden else real(path, *a, **k)

    with os_patched("lstat", hiding):
        got = attempt(check_release.read_regular, hidden)
        findings = attempt(check_release.compare, directory, release)
    expect("a link hidden from lstat() is refused by O_NOFOLLOW and not read through",
           (0 if got == ("symlink", None) else 1, repr(got)), 0)
    want = [f"{hidden} is missing or not a regular file: it is {linked}"]
    expect("compare() with a link hidden from lstat() gives the one link finding and reads "
           "nothing through it", (0 if findings == want else 1, repr(findings)), 0)

    hidden.unlink()
    os.mkfifo(hidden)
    with os_patched("lstat", hiding):
        got = attempt(check_release.read_regular, hidden)
    expect("a FIFO hidden from lstat() is refused by fstat() as other, without hanging",
           (0 if got == ("other", None) else 1, repr(got)), 0)
    hidden.unlink()
    hidden.mkdir()
    with os_patched("lstat", hiding):
        got = attempt(check_release.read_regular, hidden)
        findings = attempt(check_release.compare, directory, release)
    expect("a directory swapped in after the lstat() is refused by fstat() as a directory",
           (0 if got == ("directory", None) else 1, repr(got)), 0)
    want = [f"{hidden} is missing or not a regular file: it is a directory"]
    expect("compare() with a directory swapped in after the lstat() gives one finding naming "
           "it", (0 if findings == want else 1, repr(findings)), 0)
    hidden.rmdir()
    hidden.write_bytes(b"1\n")

    for name in ("ELOOP", "EMLINK", "EFTYPE"):
        code = getattr(errno, name, None)
        if code is None:
            continue

        def refusing(real, code=code):
            def fake(path, *a, **k):
                if Path(path) == hidden:
                    raise OSError(code, os.strerror(code), str(path))
                return real(path, *a, **k)
            return fake

        with os_patched("open", refusing):
            got = attempt(check_release.read_regular, hidden)
        expect(f"an O_NOFOLLOW open() failing with {name} is read as a link",
               (0 if got == ("symlink", None) else 1, repr(got)), 0)

    def failing_open(code):
        def replacement(real):
            def fake(path, *a, **k):
                if Path(path) == hidden:
                    raise OSError(code, os.strerror(code), str(path))
                return real(path, *a, **k)
            return fake
        return replacement

    # PR 16 LOW: EOPNOTSUPP while the regular file is still in place is not a special file swapped
    # in, so the check could not run (exit 2), not one finding (exit 1).
    with os_patched("open", failing_open(errno.EOPNOTSUPP)):
        got = attempt(check_release.read_regular, hidden)
        findings = attempt(check_release.compare, directory, release)
    expect("an open() failing with EOPNOTSUPP while the regular file is still in place propagates "
           "as an OSError, not a special-file finding",
           (0 if isinstance(got, str) and got.startswith("OSError:")
            and isinstance(findings, str) and findings.startswith("OSError:") else 1,
            f"{got!r}; {findings!r}"), 0)

    # PR 18 LOW: EOPNOTSUPP whose second lstat() finds the file missing, a symbolic link or a
    # directory is that kind's one finding (exit 1), not an OSError (exit 2).
    def swapped_then_unsupported(kind):
        def replacement(real):
            def fake(path, *a, **k):
                if Path(path) == hidden:
                    hidden.unlink()
                    if kind == "symlink":
                        hidden.symlink_to(elsewhere)
                    elif kind == "directory":
                        hidden.mkdir()
                    raise OSError(errno.EOPNOTSUPP, os.strerror(errno.EOPNOTSUPP), str(path))
                return real(path, *a, **k)
            return fake
        return replacement

    def restore_hidden():
        if hidden.is_dir() and not hidden.is_symlink():
            hidden.rmdir()
        elif os.path.lexists(hidden):
            hidden.unlink()
        hidden.write_bytes(b"1\n")

    for kind, swap, finding in (
            ("missing", "removed", f"{hidden} is missing or not a regular file"),
            ("symlink", "replaced by a symbolic link",
             f"{hidden} is missing or not a regular file: it is {linked}"),
            ("directory", "replaced by a directory",
             f"{hidden} is missing or not a regular file: it is a directory")):
        try:
            with os_patched("open", swapped_then_unsupported(kind)):
                got = attempt(check_release.read_regular, hidden)
        finally:
            restore_hidden()
        try:
            with os_patched("open", swapped_then_unsupported(kind)):
                findings = attempt(check_release.compare, directory, release)
        finally:
            restore_hidden()
        expect(f"an open() failing with EOPNOTSUPP after the file is {swap} is read as {kind}, "
               "not raised", (0 if got == (kind, None) else 1, repr(got)), 0)
        expect(f"compare() with an open() failing with EOPNOTSUPP after the file is {swap} gives "
               "exactly one finding naming the asset",
               (0 if findings == [finding] else 1, repr(findings)), 0)

    import socket
    import stat
    saved_bytes = hidden.read_bytes()
    # A real socket needs AF_UNIX, a bind() the host allows and a path within sun_path's limit
    # (about 104 bytes); a probe at a path of the same length in the same directory decides.
    # Without one, lstat() reports a socket at the path after the swap, so the same code path
    # runs everywhere and no SKIP line is printed.
    probe = hidden.parent / ("s" * len(hidden.name))
    real_socket = hasattr(socket, "AF_UNIX")
    if real_socket:
        try:
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(str(probe))
        except OSError:
            real_socket = False
        finally:
            if os.path.lexists(probe):
                probe.unlink()
    for label, function, want in (
            ("read_regular()", lambda: check_release.read_regular(hidden), ("other", None)),
            ("compare()", lambda: check_release.compare(directory, release),
             [f"{hidden} is missing or not a regular file: it is a FIFO or other special file"])):
        listeners = []
        swapped = []

        def socket_swapped_in(real):
            def fake(path, *a, **k):
                if Path(path) == hidden:
                    # A socket replaces the regular file between the lstat() and the open().
                    if real_socket:
                        hidden.unlink()
                        listener = socket.socket(socket.AF_UNIX)
                        listeners.append(listener)
                        listener.bind(str(hidden))
                    swapped.append(path)
                    raise OSError(errno.EOPNOTSUPP, os.strerror(errno.EOPNOTSUPP), str(path))
                return real(path, *a, **k)
            return fake

        def socket_reported(real):
            def fake(path, *a, **k):
                status = real(path, *a, **k)
                if swapped and Path(path) == hidden:
                    # After the swap only: the first lstat() still sees the regular file.
                    return os.stat_result((stat.S_IFSOCK | 0o600, *tuple(status)[1:10]))
                return status
            return fake

        try:
            with contextlib.ExitStack() as stack:
                stack.enter_context(os_patched("open", socket_swapped_in))
                if not real_socket:
                    stack.enter_context(os_patched("lstat", socket_reported))
                got = attempt(function)
        finally:
            for listener in listeners:
                listener.close()
            if os.path.lexists(hidden):
                hidden.unlink()
            hidden.write_bytes(saved_bytes)
        expect(f"{label} with an open() failing with EOPNOTSUPP on a socket swapped in after the "
               "lstat() reads it as other",
               (0 if got == want and swapped and (listeners or not real_socket) else 1,
                repr(got)), 0)

    for name, kind, finding in (
            ("ENXIO", "other", f"{hidden} is missing or not a regular file: it is a FIFO or other "
             "special file"),
            ("ENOENT", "missing", f"{hidden} is missing or not a regular file"),
            ("ENOTDIR", "missing", f"{hidden} is missing or not a regular file")):
        code = getattr(errno, name, None)
        if code is None:
            continue
        with os_patched("open", failing_open(code)):
            got = attempt(check_release.read_regular, hidden)
            findings = attempt(check_release.compare, directory, release)
        expect(f"an open() failing with {name} after the lstat() is read as {kind}",
               (0 if got == (kind, None) else 1, repr(got)), 0)
        expect(f"compare() with an open() failing with {name} after the lstat() gives exactly "
               "one finding naming the asset", (0 if findings == [finding] else 1, repr(findings)),
               0)

    swapped = os.stat(elsewhere)

    def swapping(real):
        return lambda path, *a, **k: swapped if Path(path) == hidden else real(path, *a, **k)

    with os_patched("lstat", swapping):
        got = attempt(check_release.read_regular, hidden)
        findings = attempt(check_release.compare, directory, release)
    expect("a regular file whose fstat() st_dev and st_ino differ from the lstat()'s, with a "
           "regular file still there, is refused as changed while being read, not as a link, "
           "and not read", (0 if got == ("changed", None) else 1, repr(got)), 0)
    want = [f"{hidden} {check_release.CHANGED}"]
    expect("compare() with a regular file renamed over it after the lstat() gives exactly one "
           "finding saying it changed while being read, not that it is a symbolic link",
           (0 if findings == want and "symbolic link" not in findings[0] else 1,
            repr(findings)), 0)

    # A link followed (no O_NOFOLLOW): the lstat() saw a regular file, the open() reached another
    # one, and the second lstat() shows a link.
    link = tmp / "in-process-lstat-link"
    link.symlink_to(elsewhere)
    link_status = os.lstat(link)

    def swapping_then_link(real):
        calls = []

        def fake(path, *a, **k):
            if Path(path) == hidden:
                calls.append(path)
                return swapped if len(calls) == 1 else link_status
            return real(path, *a, **k)
        return fake

    with os_patched("lstat", swapping_then_link):
        got = attempt(check_release.read_regular, hidden)
    with os_patched("lstat", swapping_then_link):
        findings = attempt(check_release.compare, directory, release)
    expect("a regular file whose fstat() st_dev and st_ino differ from the lstat()'s, with a "
           "link there at the second lstat(), is refused as a link and not read",
           (0 if got == ("symlink", None) else 1, repr(got)), 0)
    want = [f"{hidden} is missing or not a regular file: it is {linked}"]
    expect("compare() with a link followed after the lstat() gives exactly one finding naming "
           "the link", (0 if findings == want else 1, repr(findings)), 0)

    body_md = directory / "body.md"

    def swapping_body(real):
        return lambda path, *a, **k: swapped if Path(path) == body_md else real(path, *a, **k)

    with os_patched("lstat", swapping_body):
        findings = attempt(check_release.compare, directory, release)
    want = [f"{body_md} {check_release.CHANGED}"]
    expect("compare() with a regular file renamed over body.md after the lstat() gives exactly "
           "one finding saying it changed while being read", (0 if findings == want else 1,
                                                              repr(findings)), 0)

    hidden.unlink()
    findings = attempt(check_release.compare, directory, release)
    want = [f"{hidden} is missing or not a regular file"]
    expect("compare() with a missing asset gives exactly one finding, with no second SHA256SUMS "
           "line", (0 if findings == want else 1, repr(findings)), 0)
    hidden.write_bytes(b"1\n")

    assets = directory / "assets"
    moved = tmp / "in-process-assets-moved"
    assets.rename(moved)
    try:
        findings = attempt(check_release.compare, directory, release)
    finally:
        moved.rename(assets)
    want = [f"{assets} is missing; the release directory must hold the assets/ directory, so "
            "nothing under it was compared"]
    expect("compare() with a missing assets/ gives exactly one finding and compares nothing "
           "under it", (0 if findings == want else 1, repr(findings)), 0)

    absent_dir = tmp / "in-process-no-such-dir"
    findings = attempt(check_release.compare, absent_dir, release)
    want = [f"{absent_dir} is missing; the release directory must be a directory, so nothing "
            "under it was compared"]
    expect("compare() with a missing --dir gives exactly one finding and compares nothing under "
           "it", (0 if findings == want else 1, repr(findings)), 0)

    def denying(real):
        def fake(path, *a, **k):
            if Path(path) == directory / "body.md":
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return real(path, *a, **k)
        return fake

    def raised(got, kind, path):
        """(0 when got is the text of a kind exception naming path, else 1, and got)."""
        ok = isinstance(got, str) and got.startswith(f"{kind}: ") and str(path) in got
        return 0 if ok else 1, repr(got)

    body_path = directory / "body.md"
    with os_patched("lstat", denying):
        findings = attempt(check_release.compare, directory, release)
    expect("an lstat() failing with EACCES is raised to main() (exit 2), not a finding",
           raised(findings, "PermissionError", body_path), 0)

    with os_patched("open", denying):
        got = attempt(check_release.read_regular, body_path)
        findings = attempt(check_release.compare, directory, release)
    expect("an open() failing with EACCES is raised by read_regular(), as from lstat()",
           raised(got, "PermissionError", body_path), 0)
    expect("an open() failing with EACCES is raised to main() (exit 2), not a finding",
           raised(findings, "PermissionError", body_path), 0)

    def failing_fstat(real):
        def fake(descriptor, *a, **k):
            raise OSError(errno.EIO, "Input/output error (simulated)")
        return fake

    with os_patched("fstat", failing_fstat):
        got = attempt(check_release.read_regular, body_path)
    expect("an fstat() failing with EIO is raised by read_regular() naming the path (exit 2)",
           raised(got, "OSError", body_path), 0)

    class Unreadable:
        """A stream whose read() fails with EIO."""

        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def fileno(self):
            return self.stream.fileno()

        def read(self, *a):
            raise OSError(errno.EIO, "Input/output error (simulated)")

    def failing_read(real):
        return lambda descriptor, *a, **k: Unreadable(real(descriptor, *a, **k))

    with os_patched("fdopen", failing_read):
        got = attempt(check_release.read_regular, body_path)
    expect("a read() failing with EIO is raised by read_regular() naming the path (exit 2)",
           raised(got, "OSError", body_path), 0)

    def unlistable(real):
        def fake(path, *a, **k):
            if Path(path) == directory / "assets":
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return real(path, *a, **k)
        return fake

    with os_patched("listdir", unlistable):
        findings = attempt(check_release.compare, directory, release)
    expect("listing assets/ failing with EACCES is raised to main() (exit 2), not a finding",
           raised(findings, "PermissionError", directory / "assets"), 0)


def install_cases(tmp, repo, target, built):
    """--build is all or nothing: an existing destination of any kind is refused and left as it
    was, a write stopped partway and a platform without the one-step rename leave neither the
    destination nor a staging directory, and a build writes the files it wrote before."""
    for number, kind in enumerate(("a file", "an empty directory", "a non-empty directory")):
        parent = tmp / f"existing-{number}"
        parent.mkdir()
        out = parent / "out"
        if kind == "a file":
            out.write_bytes(b"kept\n")
        else:
            out.mkdir()
            if kind == "a non-empty directory":
                (out / "keep.txt").write_bytes(b"kept\n")
        before, listing = snapshot(out), sorted(os.listdir(parent))
        expect(f"--build refuses an existing destination that is {kind}, with exit 2",
               gate(repo, target, "v1.0.11", None, out, "--build"), 2,
               "cannot check", "already exists; --build writes only a new release directory",
               absent=("  ok    built",))
        after = sorted(os.listdir(parent))
        expect(f"a refused --build leaves {kind} exactly as it was, and no staging directory",
               (0 if snapshot(out) == before and after == listing else 1, str(after)), 0)

    parent = tmp / "partway"
    parent.mkdir()
    written = []
    original = getattr(check_release, "write_file", None)

    def failing(path, data):
        if len(written) == 2:
            raise OSError(28, "No space left on device (simulated)", str(path))
        path.write_bytes(data)
        written.append(path.name)

    try:
        check_release.write_file = failing
        check_release.install(parent / "out", FAKE_RELEASE)
        got = (1, "install() returned after a failed write")
    except OSError as exc:
        got = (0 if "simulated" in str(exc) and len(written) == 2 else 1,
               f"{exc}; written {written}")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    finally:
        check_release.write_file = original
    left = sorted(os.listdir(parent))
    expect("a --build write stopped after two files leaves neither the destination nor a "
           "staging directory", (got[0] or (1 if left else 0), f"{got[1]}; left {left}"), 0)

    parent = tmp / "no-rename"
    parent.mkdir()
    out = parent / "out"
    command = pinned(repo)
    command[command.index(PINNED)] = NO_RENAME
    done = subprocess.run([*command, "--repo", str(repo), "--target", target, "--tag", "v1.0.11",
                           "--first", "--gates-check-run", RUN, "--dir", str(out), "--build"],
                          cwd=repo, capture_output=True, text=True, env=environment(repo),
                          timeout=600)
    left = sorted(os.listdir(parent))
    expect("a platform with no rename refusing an existing entry stops --build with exit 2, one "
           "line and nothing left", (done.returncode, done.stdout + done.stderr), 2,
           "cannot publish the release directory in one step",
           absent=("  ok    built",))
    got = one_line(done, "cannot publish the release directory in one step")
    expect("that refusal is one stdout line, nothing on stderr, and leaves neither the "
           "destination nor a staging directory",
           (got[0] or (1 if left else 0), f"{got[1]}; left {left}"), 0)

    parent = tmp / "rename"
    parent.mkdir()
    (parent / "src").mkdir()
    (parent / "src" / "new.txt").write_bytes(b"new\n")
    (parent / "dst").mkdir()
    try:
        check_release.rename_noreplace(parent / "src", parent / "dst")
        got = (1, "an existing empty directory was replaced")
    except FileExistsError as exc:
        kept = (parent / "src" / "new.txt").is_file() and not os.listdir(parent / "dst")
        got = (0 if kept else 1, str(exc))
    except check_release.CannotCheck as exc:
        # Nothing here to test. Only a file system refusal prints the fixed line the release
        # check's suite step accepts (ALLOWED_SKIPS); a platform or C library refusal prints a
        # SKIP naming the cause, which it refuses.
        got = None
        print(rename_skip(exc))
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    if got is not None:
        expect("the one-step rename refuses an existing empty directory, which os.rename() "
               "replaces", got, 0)

    parent = tmp / "fresh"
    parent.mkdir()
    out = parent / "out"
    expect("a --build into a new directory passes",
           gate(repo, target, "v1.0.11", None, out, "--build"), 0, "checks 1 to 6 passed")
    left = sorted(os.listdir(parent))
    same = tree_files(out) == tree_files(built) if out.is_dir() else False
    expect("a --build writes the same files, byte for byte, as the first release's build, and no "
           "staging directory is left", (0 if same and left == ["out"] else 1, f"left {left}"), 0)
    try:
        parent = tmp / "in-process"
        parent.mkdir()
        check_release.install(parent / "out", FAKE_RELEASE)
        expected = {"assets": None, "body.md": b"body\n", "assets/one.txt": b"1\n",
                    "assets/two.txt": b"2\n", "assets/SHA256SUMS": b"sums\n"}
        found = tree_files(parent / "out")
        got = (0 if found == expected and os.listdir(parent) == ["out"] else 1, str(found))
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    expect("install() writes body.md and each asset under assets/, and only the destination",
           got, 0)
    install_fix_cases(tmp, repo, target)
    install_entry_cases(tmp, repo, target, built)


def install_entry_cases(tmp, repo, target, built):
    """Through the entry point: a destination that appears during the write, a symlink
    destination, a staging directory that cannot be removed, and a parent that cannot be fsynced
    after the rename each stop --build with exit 2, one stdout line and nothing on stderr."""
    for kind in ("an empty directory", "a file"):
        parent = tmp / f"entry-race-{kind.split()[-1]}"
        parent.mkdir()
        out = parent / "out"
        done = build_with(repo, target, out, RACE,
                          {"RACE_KIND": "file" if kind == "a file" else "directory"})
        left = sorted(os.listdir(parent))
        expected = (out.read_bytes() == b"theirs\n" if kind == "a file"
                    else out.is_dir() and not out.is_symlink() and not os.listdir(out))
        got = one_line(done, "cannot check the release candidate", "File exists", str(out))
        expect(f"through the entry point, a destination that appears as {kind} during the write "
               "stops --build with exit 2 and one line, and is left as it was",
               (got[0] or (0 if done.returncode == 2 and expected and left == ["out"] else 1),
                f"exit {done.returncode}; {got[1]}; left {left}"), 0)

    for kind in ("a symlink to a directory", "a dangling symlink"):
        parent = tmp / f"entry-symlink-{kind.split()[1]}"
        parent.mkdir()
        (parent / "elsewhere").mkdir()
        out = parent / "out"
        out.symlink_to("elsewhere" if kind == "a symlink to a directory" else "missing")
        before = (os.readlink(out), sorted(os.listdir(parent)), os.listdir(parent / "elsewhere"))
        done = build_with(repo, target, out, PINNED)
        after = (os.readlink(out), sorted(os.listdir(parent)), os.listdir(parent / "elsewhere"))
        got = one_line(done, "already exists; --build writes only a new release directory")
        expect(f"through the entry point, a destination that is {kind} stops --build with exit 2 "
               "and one line, and is left as it was",
               (got[0] or (0 if done.returncode == 2 and after == before else 1),
                f"exit {done.returncode}; {got[1]}; {after}"), 0)

    parent = tmp / "entry-staging-kept"
    parent.mkdir()
    done = build_with(repo, target, parent / "out", STAGING_KEPT)
    left = sorted(os.listdir(parent))
    staging = [name for name in left if name.startswith(".out.staging-")]
    got = one_line(done, "No space left on device (simulated)",
                   "could not be removed either, so remove it by hand",
                   *(str(parent / name) for name in staging))
    expect("through the entry point, a failed write whose staging directory cannot be removed "
           "stops --build with exit 2 and one line naming it, and leaves no destination",
           (got[0] or (0 if done.returncode == 2 and left == staging and len(staging) == 1
                       else 1), f"exit {done.returncode}; {got[1]}; left {left}"), 0)

    parent = tmp / "entry-parent-eio"
    parent.mkdir()
    out = parent / "out"
    done = build_with(repo, target, out, PARENT_EIO)
    left = sorted(os.listdir(parent))
    same = tree_files(out) == tree_files(built) if out.is_dir() else False
    got = one_line(done, f"{out} is in place and complete", "could not be fsynced",
                   "Input/output error (simulated)", "not confirmed durable")
    expect("through the entry point, a parent that cannot be fsynced after the rename stops "
           "--build with exit 2 and one line saying the complete release directory is in place "
           "but not confirmed durable",
           (got[0] or (0 if done.returncode == 2 and same and left == ["out"] else 1),
            f"exit {done.returncode}; {got[1]}; left {left}; same {same}"), 0)
    expect("that line does not say the candidate could not be checked",
           (done.returncode, done.stdout + done.stderr), 2,
           absent=("cannot check the release candidate", "Traceback", "  ok    built"))

    parent = tmp / "parent-eio"
    parent.mkdir()
    out = parent / "out"
    original = os.fsync
    home = parent.stat()

    def failing(descriptor):
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) == (home.st_dev, home.st_ino) and os.path.lexists(out):
            raise OSError(5, "Input/output error (simulated)")
        return original(descriptor)

    try:
        os.fsync = failing
        check_release.install(out, FAKE_RELEASE)
        got = (1, "install() returned after the parent's fsync failed")
    except check_release.NotDurable as exc:
        expected = {"assets": None, "body.md": b"body\n", "assets/one.txt": b"1\n",
                    "assets/two.txt": b"2\n", "assets/SHA256SUMS": b"sums\n"}
        ok = (tree_files(out) == expected and os.listdir(parent) == ["out"]
              and "\n" not in str(exc) and "not confirmed durable" in str(exc))
        got = (0 if ok else 1, f"{exc}; left {os.listdir(parent)}")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    finally:
        os.fsync = original
    expect("a parent fsync failing after the rename raises NotDurable and leaves the complete "
           "destination in place", got, 0)

    # The probe: a parent that opens but cannot be fsynced stops --build before any staging
    # directory is made.
    parent = tmp / "probe-einval"
    parent.mkdir()
    out = parent / "out"
    home = parent.stat()
    made = []
    real_mkdir = os.mkdir

    def refusing(descriptor):
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) == (home.st_dev, home.st_ino) and not os.path.lexists(out):
            raise OSError(errno.EINVAL, "Invalid argument (simulated)")
        return original(descriptor)

    def recording(path, *args, **kwargs):
        made.append(os.fspath(path))
        return real_mkdir(path, *args, **kwargs)

    try:
        os.fsync, os.mkdir = refusing, recording
        check_release.install(out, FAKE_RELEASE)
        got = (1, "install() returned after the parent could not be fsynced")
    except check_release.CannotCheck as exc:
        left = os.listdir(parent)
        ok = ("cannot be fsynced as a directory" in str(exc) and "nothing was written" in str(exc)
              and not made and not left and not isinstance(exc, check_release.NotDurable))
        got = (0 if ok else 1, f"{exc}; made {made}; left {left}")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    finally:
        os.fsync, os.mkdir = original, real_mkdir
    expect("a parent that opens but cannot be fsynced (EINVAL) stops --build with CannotCheck "
           "before any staging directory is made, and leaves nothing", got, 0)

    # An interrupt (SIGINT) during the write, through the entry point.
    for keep in (True, False):
        parent = tmp / f"entry-interrupted-{'kept' if keep else 'removed'}"
        parent.mkdir()
        done = build_with(repo, target, parent / "out", INTERRUPTED,
                          {"RELEASE_KEEP_STAGING": "1"} if keep else None)
        left = sorted(os.listdir(parent))
        staging = [name for name in left if name.startswith(".out.staging-")]
        if keep:
            got = one_line(done, "--build was interrupted; the staging directory",
                           "is left, remove it by hand", ".out.staging-",
                           *(str(parent / name) for name in staging))
            ok = done.returncode == 130 and left == staging and len(staging) == 1
            what = ("an interrupt whose staging directory cannot be removed stops --build with "
                    "exit 130 and one FAIL line naming it, and no traceback")
        else:
            got = one_line(done, "--build was interrupted; nothing was left")
            ok = done.returncode == 130 and not left
            what = ("an interrupt during the write removes the staging directory and stops "
                    "--build with exit 130 and one FAIL line saying nothing was left")
        lines = done.stdout.splitlines()
        expect(f"through the entry point, {what}",
               (got[0] or (0 if ok and len(lines) == 1 and lines[0].startswith("  FAIL  ")
                           and "Traceback" not in done.stderr else 1),
                f"exit {done.returncode}; {got[1]}; stderr {done.stderr[-300:]!r}; left {left}"),
               0)

    # Fix round 1: a KeyboardInterrupt injected at each point install() must report truthfully.
    # held["after"] is whether install() left SIGINT blocked, read before it is restored.
    held = {}
    foreign = ".out.staging-0000000000000000"

    def interrupted(label, patches, foreign_entry=False):
        """(the Interrupted install() raised into a new parent/out with patches, a list of
        (object, attribute, replacement(real)), applied, or None, and the entries left). A real
        SIGINT raises KeyboardInterrupt and is not blocked during the call, and both are restored
        after it. foreign_entry first makes parent/<foreign>/keep, an entry this run did not
        make at the staging name check_release.secrets.token_hex patched to count from 0 gives."""
        parent = tmp / f"interrupt-{label}"
        parent.mkdir()
        if foreign_entry:
            (parent / foreign).mkdir()
            (parent / foreign / "keep").write_bytes(b"keep\n")
        saved = [(owner, name, getattr(owner, name)) for owner, name, _ in patches]
        raised = None
        handler = signal.signal(signal.SIGINT, signal.default_int_handler)
        mask = signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})
        try:
            for (owner, name, replacement), (_, _, real) in zip(patches, saved):
                setattr(owner, name, replacement(real))
            check_release.install(parent / "out", FAKE_RELEASE)
        except BaseException as exc:  # noqa: BLE001 - Interrupted is a KeyboardInterrupt
            raised = exc
        finally:
            for owner, name, real in saved:
                setattr(owner, name, real)
            held["after"] = signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, ())
            signal.signal(signal.SIGINT, signal.SIG_IGN)  # drops a SIGINT left pending, if any
            signal.pthread_sigmask(signal.SIG_SETMASK, mask)
            signal.signal(signal.SIGINT, handler)
        return parent, raised, sorted(os.listdir(parent))

    def after_mkdir(real):
        def fake(path, *args, **kwargs):
            real(path, *args, **kwargs)
            if ".staging-" in os.path.basename(os.fspath(path)):
                os.kill(os.getpid(), signal.SIGINT)  # a real one, acted on once it is not held
        return fake

    parent, raised, left = interrupted("mkdir", [(os, "mkdir", after_mkdir)])
    expect("a real SIGINT just after the staging directory's mkdir() removes it, raises "
           "Interrupted naming nothing left, and leaves SIGINT unblocked",
           (0 if isinstance(raised, check_release.Interrupted) and raised.staging is None
            and getattr(raised, "placed", None) is None and not left and not held["after"]
            else 1, f"{raised!r}; left {left}; SIGINT blocked after {held['after']}"), 0)

    def after_rename(real):
        def fake(*args, **kwargs):
            real(*args, **kwargs)
            raise KeyboardInterrupt
        return fake

    def after_parent_sync(real):
        def fake(path):
            real(path)
            if os.path.basename(os.fspath(path)) == "interrupt-parent-fsync":
                raise KeyboardInterrupt
        return fake

    for label, patch, what in (
            ("rename", (check_release, "rename_noreplace", after_rename),
             "just after the rename returns"),
            ("parent-fsync", (check_release, "sync_directory", after_parent_sync),
             "during the parent's fsync after the rename")):
        parent, raised, left = interrupted(label, [patch])
        out = parent / "out"
        ok = (isinstance(raised, check_release.Interrupted)
              and getattr(raised, "placed", None) == out and raised.staging is None
              and left == ["out"]
              and (out / "body.md").read_bytes() == b"body\n"
              and sorted(os.listdir(out / "assets")) == ["SHA256SUMS", "one.txt", "two.txt"])
        expect(f"an interrupt {what} raises Interrupted naming the complete release directory "
               "as in place but not confirmed durable", (0 if ok else 1,
                                                         f"{raised!r}; left {left}"), 0)

    def second_write(real):
        calls = []

        def fake(path, data):
            calls.append(path)
            if len(calls) == 2:
                raise KeyboardInterrupt
            return real(path, data)
        return fake

    removals = []

    def partial_rmtree(real):
        def fake(path, *args, **kwargs):
            # A second interrupt partway through the removal: body.md is gone, assets/ is not.
            removals.append(path)
            os.unlink(os.path.join(path, "body.md"))
            raise KeyboardInterrupt
        return fake

    parent, raised, left = interrupted("second", [(check_release, "write_file", second_write),
                                                  (shutil, "rmtree", partial_rmtree)])
    staging = [parent / name for name in left if name.startswith(".out.staging-")]
    expect("a second interrupt during the staging directory's removal stops it, and Interrupted "
           "names the staging directory left",
           (0 if isinstance(raised, check_release.Interrupted) and len(staging) == 1
            and raised.staging == staging[0] and getattr(raised, "placed", None) is None
            and left == [staging[0].name] and removals == staging
            and os.listdir(staging[0]) == ["assets"] else 1, f"{raised!r}; left {left}"), 0)

    # PR 18 LOW: an entry that appears at the destination is not ours, so an interrupt never names
    # it as in place, whether the rename failed on it or was never called.
    def foreign_rename(real):
        def fake(source, destination, found):
            os.mkdir(destination)  # appears just before the rename, which then fails (EEXIST)
            return real(source, destination, found)
        return fake

    def interrupting_rmtree(real):
        def fake(path, *args, **kwargs):
            real(path, *args, **kwargs)
            if ".staging-" in os.path.basename(os.fspath(path)):
                raise KeyboardInterrupt
        return fake

    def foreign_mkdir(real):
        def fake(path, *args, **kwargs):
            if ".staging-" in os.path.basename(os.fspath(path)):
                real(Path(path).parent / "out")  # appears before the staging mkdir() runs
                raise KeyboardInterrupt
            return real(path, *args, **kwargs)
        return fake

    for label, patches, what in (
            ("foreign-rename", [(check_release, "rename_noreplace", foreign_rename),
                                (shutil, "rmtree", interrupting_rmtree)],
             "after a rename that failed on it, during the staging directory's removal"),
            ("foreign-mkdir", [(os, "mkdir", foreign_mkdir)],
             "after the staging directory is named and before its mkdir()")):
        parent, raised, left = interrupted(label, patches)
        out = parent / "out"
        ok = (isinstance(raised, check_release.Interrupted)
              and getattr(raised, "placed", None) is None and raised.staging is None
              and left == ["out"] and out.is_dir() and not os.listdir(out))
        expect(f"an interrupt {what} does not name a destination that appeared there as in place, "
               "and leaves it as it was", (0 if ok else 1, f"{raised!r}; left {left}"), 0)

    # PR 23: an entry already at the staging name is not this run's, so an interrupt never
    # removes it, before or after the mkdir() that fails on it. token_hex counts from 0, so the
    # first name is foreign's and the second is free.
    def counting(real):
        names = iter(range(1 << 16))
        return lambda *args, **kwargs: f"{next(names):016x}"

    def after_exists(real):
        """install() run with a trace that raises KeyboardInterrupt at its first line event after
        a FileExistsError reaches its frame, whatever the line numbers."""
        def fake(*args, **kwargs):
            state = {"seen": False, "done": False}

            def local(frame, event, arg):
                if state["done"]:
                    return None
                if event == "exception" and issubclass(arg[0], FileExistsError):
                    state["seen"] = True
                elif event == "line" and state["seen"]:
                    state["done"] = True
                    raise KeyboardInterrupt
                return local

            previous = sys.gettrace()
            sys.settrace(lambda frame, event, arg: local if frame.f_code is real.__code__
                         else None)
            try:
                return real(*args, **kwargs)
            finally:
                sys.settrace(previous)
        return fake

    def before_failing_mkdir(real):
        def fake(path, *args, **kwargs):
            if os.path.basename(os.fspath(path)) == foreign:
                os.kill(os.getpid(), signal.SIGINT)  # a real one, acted on once it is not held
            return real(path, *args, **kwargs)
        return fake

    for label, patch, what in (
            ("exists-handler", (check_release, "install", after_exists),
             "injected just after the mkdir() that failed on it"),
            ("exists-sigint", (os, "mkdir", before_failing_mkdir),
             "from a real SIGINT just before the mkdir() that fails on it")):
        parent, raised, left = interrupted(
            label, [(check_release.secrets, "token_hex", counting), patch], foreign_entry=True)
        keep = parent / foreign / "keep"
        ok = (isinstance(raised, check_release.Interrupted) and raised.staging is None
              and getattr(raised, "placed", None) is None and left == [foreign]
              and keep.is_file() and keep.read_bytes() == b"keep\n" and not held["after"])
        expect(f"an interrupt {what} leaves an entry already at the staging name as it was, names "
               "nothing left, and leaves SIGINT unblocked",
               (0 if ok else 1, f"{raised!r}; left {left}; SIGINT blocked after {held['after']}"),
               0)

    def pending_at_hold(real):
        def fake(how, mask):
            old = real(how, mask)
            if how == signal.SIG_BLOCK and signal.SIGINT in set(mask):
                raise KeyboardInterrupt  # as CPython does with a SIGINT pending at the block
            return old
        return fake

    parent, raised, left = interrupted(
        "pending-at-hold", [(check_release.secrets, "token_hex", counting),
                            (signal, "pthread_sigmask", pending_at_hold)], foreign_entry=True)
    expect("an interrupt raised by the call that blocks SIGINT for the staging mkdir() raises "
           "Interrupted naming nothing left, leaves only the entry already at that name, and "
           "leaves SIGINT unblocked",
           (0 if isinstance(raised, check_release.Interrupted) and raised.staging is None
            and getattr(raised, "placed", None) is None and left == [foreign]
            and not held["after"] else 1,
            f"{raised!r}; left {left}; SIGINT blocked after {held['after']}"), 0)

    during = []

    def recording_mask(real):
        def fake(path, *args, **kwargs):
            if ".staging-" in os.path.basename(os.fspath(path)):
                during.append(signal.SIGINT in signal.pthread_sigmask(signal.SIG_BLOCK, ()))
            return real(path, *args, **kwargs)
        return fake

    parent, raised, left = interrupted("held", [(os, "mkdir", recording_mask)])
    expect("a --build that is not interrupted blocks SIGINT during the staging mkdir() and leaves "
           "it unblocked afterwards",
           (0 if raised is None and left == ["out"] and during == [True] and not held["after"]
            else 1, f"{raised!r}; left {left}; blocked during mkdir() {during}; "
            f"blocked after {held['after']}"), 0)

    # Through the entry point: an interrupt during the parent's fsync after the rename.
    parent = tmp / "entry-interrupted-parent-fsync"
    parent.mkdir()
    done = build_with(repo, target, parent / "out", PARENT_INTERRUPT)
    left = sorted(os.listdir(parent))
    got = one_line(done, "--build was interrupted;", f"{parent / 'out'} is in place and complete",
                   "not confirmed durable", "a rerun refuses it as existing")
    expect("through the entry point, an interrupt during the parent's fsync after the rename "
           "stops --build with exit 130 and one FAIL line saying the directory is in place but "
           "not confirmed durable, and no traceback",
           (got[0] or (0 if done.returncode == 130 and left == ["out"] else 1),
            f"exit {done.returncode}; {got[1]}; left {left}"), 0)

    # Pins with no code change behind them: macOS without renamex_np(), and a real ENAMETOOLONG.
    def no_renamex(*args, **kwargs):
        return type("FakeLibc", (), {"renameat2": FakeRename(0)})()

    try:
        with patched("darwin", no_renamex):
            check_release.rename_function()
        got = (1, "rename_function() returned without renamex_np()")
    except check_release.CannotCheck as exc:
        got = (0 if "the C library here has no renamex_np()" in str(exc)
               and "use a C library that provides renamex_np()" in str(exc) else 1, str(exc))
    expect("on darwin, a C library without renamex_np() raises no_rename() naming renamex_np()",
           got, 0)

    parent = tmp / "real-nametoolong"
    parent.mkdir()
    limit = os.pathconf(parent, "PC_NAME_MAX")
    for label, length in (("whose staging name goes over NAME_MAX", limit - 10),
                          ("that itself goes over NAME_MAX", limit + 1)):
        try:
            check_release.install(parent / ("d" * length), FAKE_RELEASE)
            got = (1, "install() returned")
        except check_release.CannotCheck as exc:
            left = os.listdir(parent)
            got = (0 if "use a shorter --dir name" in str(exc) and not left else 1,
                   f"{exc}; left {left}")
        except Exception as exc:  # noqa: BLE001
            got = (1, f"{type(exc).__name__}: {exc}")
        expect(f"a real --dir name {label} stops --build with the shorter --dir name line and "
               "leaves nothing", got, 0)

    # PR 16 LOW: a --dir that is a dangling symbolic link or one to a non-directory.
    parent = tmp / "dir-links"
    parent.mkdir()
    (parent / "file").write_bytes(b"x\n")
    (parent / "dangling").symlink_to("absent")
    (parent / "to-file").symlink_to("file")
    for name, needle in (("dangling", "is missing; the release directory must be a directory"),
                         ("to-file", "is not a directory; the release directory must be one")):
        findings = attempt(check_release.compare, parent / name, FAKE_RELEASE)
        expect(f"compare() with a --dir that is a {name} symbolic link gives one finding naming it",
               (0 if isinstance(findings, list) and len(findings) == 1
                and findings[0].startswith(f"{parent / name} {needle.split(';')[0]}") else 1,
                repr(findings)), 0, needle)


def cases(tmp):
    # The two clean releases, which every finding case below differs from by one thing.
    repo = tmp / "clean"
    c = build(repo)
    first = tmp / "first"
    expect("a first release of the last merge of a UTC day passes",
           release(repo, c[11], "v1.0.11", None, first), 0, OK, RECORDED, "check run 4242",
           "dating not checked for a first release",
           "Its shell-block gate reported shellcheck 0.11.0, which this check does not compare",
           absent=("differed from CI's pinned",))
    body = (first / "body.md").read_text(encoding="utf-8")
    notes = (first / "assets" / "RELEASE-NOTES-v1.0.11.md").read_text(encoding="utf-8")
    # F is pinned at the root commit, `Start (#9)`, so #9 is a legacy merge and #10 on are
    # development merges, each in its own group.
    expect("the first release's body lists every pull request up to the target",
           (0, body), 0,
           f"Pull requests merged in that range (3). {LEGACY_GROUP}legacy PR 9. "
           f"{DEVELOPED}PR 10, PR 11.\n",
           "This is the first tagged release.", "/blob/v1.0.11/CHANGELOG.md",
           "follow the moving branch", SINCE_1194,
           f"{DISPATCH_BODY}{BRANCH_KEPT}{CONFIRMED}",
           absent=("#12", "PR 12", "push to `main`", "pull request #", "#9", "#11",
                   "merge of PR 1194", *BRANCH_DELETED))
    expect("the first release's notes extract no sections and point to CHANGELOG.md at the tag",
           (0, notes), 0, "first tagged release", "/blob/v1.0.11/CHANGELOG.md",
           absent=("## 2026-",))
    worktrees = git(repo, "worktree", "list")
    expect("the check leaves no worktree behind", (0, worktrees), 0,
           absent=("release-check.",))
    expect("the release directory must be new for --build",
           gate(repo, c[11], "v1.0.11", None, first, "--build"), 2, "cannot check")
    install_cases(tmp, repo, c[11], first)

    git(repo, "tag", "v1.0.11", c[11])
    later = tmp / "later"
    expect("a later release from the previous tag passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", later), 0, OK, RECORDED,
           "each one with its own entry in a section dated within the release's window")
    notes = (later / "assets" / "RELEASE-NOTES-v1.0.13.md").read_text(encoding="utf-8")
    expect("the later notes hold exactly the sections after the previous release's date",
           (0, notes), 0, "## 2026-10-03\n\n- Change 12 (PR 12).\n- Change 13 (PR 13).\n",
           "every merge after the target of v1.0.11, up to and including this release's own "
           "target, on UTC date 2026-10-03", *REWORDED, KEPT,
           absent=("## 2026-10-02", "## 2026-10-04", "(#1", "PR PR", "UTC dates after",
                   "the date of v", "a later section", "development pull request"))
    body = (later / "body.md").read_text(encoding="utf-8")
    expect("the later body lists exactly the range's pull requests",
           (0, body), 0, f"Pull requests merged in that range (2). {DEVELOPED}PR 12, PR 13.\n",
           f"- The `{SKILL_ZIP}` asset is the skill folder `plugin/skills/secureconfig/` at the "
           "target, as the zip's one top-level folder `secureconfig/`, with `SKILL.md` at "
           "`secureconfig/SKILL.md`.\n",
           f"- The `{PLUGIN_ZIP}` asset is the `plugin/` folder at the target, with that "
           "folder's contents at the zip's root.\n",
           "`SHA256SUMS` covers each of the other assets",
           absent=("three", "-latest", TARBALL, "tarball", "Development merges", "Legacy merges",
                   "UTC dates after"))
    again = tmp / "again"
    gate(repo, c[13], "v1.0.13", "v1.0.11", again, "--build")
    same = all((later / p).read_bytes() == (again / p).read_bytes()
               for p in ["body.md", *(f"assets/{n}" for n in sorted(os.listdir(later / "assets")))])
    expect("two builds of one release are byte-identical", (0 if same else 1, ""), 0)
    zip_cases(repo, c[13], later, again)
    # A publisher whose git config masks every mode bit in `git archive`: the release check
    # pins tar.umask for its `git archive` call, so no asset's bytes change.
    masking = tmp / "masking.gitconfig"
    masking.write_text("[tar]\n\tumask = 0777\n", encoding="utf-8")
    masked = tmp / "masked"
    gate(repo, c[13], "v1.0.13", "v1.0.11", masked, "--build", config=masking)
    same = all((masked / "assets" / n).is_file()
               and (later / "assets" / n).read_bytes() == (masked / "assets" / n).read_bytes()
               for n in (*LATER_ASSETS, "SHA256SUMS"))
    expect("a publisher's tar.umask of 0777 changes no asset, so the script keeps 0755",
           (0 if same else 1, str(sorted(os.listdir(masked / "assets")))
            if (masked / "assets").is_dir() else "no assets"), 0)
    archive_unit_cases()
    noskill = tmp / "noskill"
    merges = build(noskill, skill=False)
    expect("a target whose skill folder has no SKILL.md is refused, so no skill zip lacks it",
           gate(noskill, merges[11], "v1.0.11", None, tmp / "noskill-out", "--build"), 1,
           "the release's zips cannot be built from the target: the target has no "
           "plugin/skills/secureconfig/SKILL.md")
    # The chat skill upload limits, through the check: the skill folder already holds SKILL.md,
    # the guide and the script, so 197 more files make 200 and 198 make 201.
    fill = [f"references/g{i:03}.md" for i in range(198)]
    for name, extra, code, needle in [
        ("a skill folder of 200 files passes checks 1 to 6", fill[:197], 0,
         "checks 1 to 6 passed"),
        ("a skill folder of 201 files is refused", fill, 1,
         "the zip would hold 201 files; a chat skill upload refuses a zip with more than 200"),
        ("a skill folder with a second SKILL.md is refused", ["references/SKILL.md"], 1,
         "the zip would hold 2 files named SKILL.md"),
        ("a skill folder with .claude-plugin/plugin.json is refused",
         [".claude-plugin/plugin.json"], 1,
         "the zip would hold secureconfig/.claude-plugin/plugin.json; a chat skill upload "
         "refuses"),
    ]:
        other = tmp / f"chat{COUNT[0]}"
        merges = build(other, extra=extra)
        prefix = "" if code == 0 else "the release's zips cannot be built from the target: "
        expect(name, gate(other, merges[11], "v1.0.11", None, tmp / f"chat-out{COUNT[0]}",
                          "--build"), code, prefix + needle)
    flat_release_cases(tmp)

    # Checks 7 and 8: the release directory, each mutated once from the clean later release.
    mutations = [
        ("an asset changed after the build is refused", "assets/llms-full.txt", b"other\n",
         ["differs from its rebuild", "does not verify llms-full.txt"]),
        ("a body whose pull request list was edited is refused", "body.md",
         body.replace("PR 12, PR 13", "PR 13").encode(), ["body regenerated from the target"]),
        ("an extra file among the assets is refused", "assets/extra.txt", b"x\n",
         ["is not a release asset"]),
        ("edited notes are refused", "assets/RELEASE-NOTES-v1.0.13.md", b"# notes\n",
         ["RELEASE-NOTES-v1.0.13.md differs"]),
        ("a SHA256SUMS changed after the build, with the assets unchanged, is refused",
         "assets/SHA256SUMS", b"0" * 64 + b"  llms-full.txt\n",
         ["SHA256SUMS differs from its rebuild", "SHA256SUMS does not verify llms-full.txt"]),
        ("a zip changed after the build is refused", f"assets/{SKILL_ZIP}",
         b"PK\x05\x06" + bytes(18),
         [f"{SKILL_ZIP} differs from its rebuild", f"SHA256SUMS does not verify {SKILL_ZIP}"]),
        ("a latest-named zip among the assets is refused", "assets/secureconfig-latest.zip",
         b"PK\x05\x06" + bytes(18), ["secureconfig-latest.zip is not a release asset"]),
        ("a tarball among the assets is refused", "assets/secureconfig-plugin-v1.0.13.tar.gz",
         b"\x1f\x8b" + bytes(18), ["secureconfig-plugin-v1.0.13.tar.gz is not a release asset"]),
        ("a SHA256SUMS line naming a latest zip is refused", "assets/SHA256SUMS",
         (later / "assets" / "SHA256SUMS").read_bytes() + b"0" * 64
         + b"  secureconfig-plugin-latest.zip\n",
         ["SHA256SUMS differs from its rebuild",
          "SHA256SUMS names 'secureconfig-plugin-latest.zip', which is not a release asset here"]),
    ]
    for name, relative, data, needles in mutations:
        copy = tmp / f"mutated{COUNT[0]}"
        gate(repo, c[13], "v1.0.13", "v1.0.11", copy, "--build")
        (copy / relative).write_bytes(data)
        expect(name, gate(repo, c[13], "v1.0.13", "v1.0.11", copy), 1, *needles,
               "was not run because an earlier check failed")
    copy = tmp / "unlinked"
    gate(repo, c[13], "v1.0.13", "v1.0.11", copy, "--build")
    (copy / "assets" / "RELEASE-NOTES-v1.0.13.md").unlink()
    expect("a missing asset is refused", gate(repo, c[13], "v1.0.13", "v1.0.11", copy), 1,
           "RELEASE-NOTES-v1.0.13.md is missing or not a regular file",
           "was not run because an earlier check failed")
    # A symlink to a file holding the right bytes: the asset must be the regular file itself.
    copy = tmp / "symlinked"
    gate(repo, c[13], "v1.0.13", "v1.0.11", copy, "--build")
    outside = tmp / "outside-llms-full.txt"
    outside.write_bytes((copy / "assets" / "llms-full.txt").read_bytes())
    (copy / "assets" / "llms-full.txt").unlink()
    (copy / "assets" / "llms-full.txt").symlink_to(outside)
    expect("a symlinked asset with the right bytes is refused",
           gate(repo, c[13], "v1.0.13", "v1.0.11", copy), 1,
           "llms-full.txt is missing or not a regular file",
           "was not run because an earlier check failed")
    symlink_cases(tmp, repo, c[13], later)

    # Check 1: the target.
    expect("a target that is not the last merge of its UTC day is refused",
           release(repo, c[12], "v1.0.12", "v1.0.11", tmp / "midday"), 1,
           "is not the last merge of 2026-10-03 UTC")
    git(repo, "checkout", "-q", "-b", "side", c[11])
    write(repo, "VERSION", "1.0.15\n")
    git(repo, "commit", "-q", "-am", "Merge pull request #15 from o/b15",
        when="2026-10-02T10:00:00Z")
    side = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "main")
    expect("a target off main's first-parent chain is refused",
           release(repo, side, "v1.0.15", "v1.0.11", tmp / "side"), 1,
           "is not on the first-parent chain of main")
    switch_cases(tmp)
    expect("an abbreviated target id cannot be checked",
           release(repo, c[13][:12], "v1.0.13", "v1.0.11", tmp / "short"), 2,
           "not a full 40-character")
    expect("a non-numeric gates check run id cannot be checked",
           subprocess_result(repo, c[13], "abc"), 2, "not a numeric check run id")

    # Check 1 again: the target's checks.yml has the workflow_dispatch trigger. The clean
    # releases above pass with `workflow_dispatch: {}`; these other accepted forms pass checks 1
    # to 6 with --build, and each refused form is checked for the message it expects.
    accepted = [
        ("a bare `workflow_dispatch:` with a comment",
         workflow("on:  # triggers\n  pull_request:\n  workflow_dispatch:  # on demand\n")),
        ("`workflow_dispatch:` with a nested block mapping",
         workflow("on:\n  workflow_dispatch:\n    inputs:\n      reason:\n"
                  "        description: why\n  pull_request:\n")),
        ("CRLF line endings and a leading ---", "---\r\n" + WORKFLOW.replace("\n", "\r\n")),
        # Rules of the pins gate that are not the release check's: the word `uses` in a block
        # scalar, and a quoted `"uses"` key.
        ("the word `uses` in a block scalar and a quoted `\"uses\"` key",
         WORKFLOW + "      - \"uses\": ./local\n      - run: |\n          echo uses\n"),
        ("block sequences at their key's own column and nested deeper",
         workflow("on:\n  schedule:\n  - cron: \"0 6 * * 1\"\n  pull_request:\n    types:\n"
                  "    - opened\n    - - nested\n      - key: value\n        other: value\n"
                  "  workflow_dispatch:\n    inputs:\n      kind:\n        options:\n"
                  "        - quick\n")),
        # The longest key read: 1,024 characters from its first to its `:`.
        ("a key of 1,024 characters",
         workflow("on:\n  workflow_dispatch: {}\n  " + "k" * 1024 + ": x\n")),
        # Every flow sequence entry character the line model reads, and a comment after it.
        ("a flow sequence of names using every character it reads",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n"
                  "    types: [Opened_1, a.b/c-d, 9]  # c\n")),
    ]
    for name, text in accepted:
        other = tmp / f"dispatch{COUNT[0]}"
        merges = build(other, checks=text)
        expect(f"a target whose checks.yml has {name} passes checks 1 to 6",
               gate(other, merges[11], "v1.0.11", None, tmp / f"dispatch-out{COUNT[0]}",
                    "--build"), 0, "checks 1 to 6 passed", absent=("FAIL",))
    refused = [
        ("no checks.yml", None, "checks.yml at the target: it does not exist"),
        ("a symlinked checks.yml", SYMLINK, "it is not a regular file (mode 120000, blob)"),
        ("no workflow_dispatch key",
         workflow("on:\n  pull_request:\n  schedule:\n    - cron: \"0 6 * * 1\"\n"),
         "the top-level `on:` has no `workflow_dispatch` key"),
        ("the key only nested under another trigger",
         workflow("on:\n  pull_request:\n    workflow_dispatch: {}\n"),
         "`workflow_dispatch` is a key only at line 6, which is not directly under"),
        ("the key only at the top level, beside `on:`",
         workflow("on:\n  pull_request:\nworkflow_dispatch: {}\n"),
         "`workflow_dispatch` is a key only at line 6, which is not directly under"),
        ("the key only in a comment",
         workflow("on:\n  pull_request:\n  # workflow_dispatch: {}\n"),
         "`workflow_dispatch` appears only in a comment or a scalar, first at line 6"),
        ("the key only in a string",
         workflow("on:\n  pull_request:\n    types: \"workflow_dispatch\"\n"),
         "`workflow_dispatch` appears only in a comment or a scalar, first at line 6"),
        ("`on:` as a plain string", workflow("on: workflow_dispatch\n"),
         "line 4: the top-level `on:` is a plain string, 'workflow_dispatch', not a block mapping"),
        ("`on:` as a quoted string", workflow("on: \"workflow_dispatch\"\n"),
         "the top-level `on:` is a quoted string"),
        ("`on:` as a flow sequence", workflow("on: [pull_request, workflow_dispatch]\n"),
         "the top-level `on:` is a flow sequence"),
        ("`on:` as a flow mapping", workflow("on: {}\n"),
         "line 4: the top-level `on:` is a flow mapping, '{}', not a block mapping"),
        ("`on:` as an indented block sequence",
         workflow("on:\n  - pull_request\n  - workflow_dispatch\n"),
         "line 5: the top-level `on:` holds a block sequence"),
        ("`on:` as a block sequence at column 0",
         workflow("on:\n- pull_request\n- workflow_dispatch\n"),
         "line 5: the top-level `on:` holds a block sequence"),
        ("`on:` as a block scalar", workflow("on: |\n  workflow_dispatch\n"),
         "the top-level `on:` is a block scalar"),
        ("`on:` with nothing beneath it", workflow("on:\n"),
         "line 4: the top-level `on:` has nothing beneath it"),
        # Refused at the next line, before the second `on:` could be named instead.
        ("`on:` with nothing beneath it before a second `on:`",
         workflow("on:\nname: x\non:\n  workflow_dispatch: {}\n"),
         "line 4: the top-level `on:` has nothing beneath it"),
        ("no top-level `on:`", workflow(""), "there is no top-level `on:` key"),
        ("a second top-level `on:`",
         workflow("on:\n  workflow_dispatch: {}\non:\n  pull_request:\n"),
         "line 6: a second top-level `on:` key; the first is at line 4"),
        ("a double-quoted `on` key", workflow("\"on\":\n  workflow_dispatch: {}\n"),
         "the top-level key is written '\"on\"'; only the plain key `on` is read"),
        ("an `on` key in another case", workflow("On:\n  workflow_dispatch: {}\n"),
         "the top-level key is written 'On'; only the plain key `on` is read"),
        ("a double-quoted `workflow_dispatch` key",
         workflow("on:\n  \"workflow_dispatch\": {}\n"),
         "the key under `on:` is written '\"workflow_dispatch\"'; only the plain key"),
        ("a single-quoted `workflow_dispatch` key",
         workflow("on:\n  'workflow_dispatch':\n"),
         "the key under `on:` is written \"'workflow_dispatch'\"; only the plain key"),
        ("a `workflow_dispatch` key in another case",
         workflow("on:\n  Workflow_Dispatch: {}\n"),
         "the key under `on:` is written 'Workflow_Dispatch'"),
        ("a second `workflow_dispatch` key",
         workflow("on:\n  workflow_dispatch:\n  workflow_dispatch: {}\n"),
         "line 6: a second `workflow_dispatch:` under `on:`; the first is at line 5"),
        ("`workflow_dispatch:` with a plain value", workflow("on:\n  workflow_dispatch: true\n"),
         "`workflow_dispatch:` under `on:` is a plain string, 'true'; only no value"),
        ("`workflow_dispatch:` with a flow sequence",
         workflow("on:\n  workflow_dispatch: [inputs]\n"),
         "`workflow_dispatch:` under `on:` is a flow sequence, '[inputs]'; only no value"),
        ("`workflow_dispatch:` holding a block sequence",
         workflow("on:\n  workflow_dispatch:\n    - inputs\n"),
         "line 6: `workflow_dispatch:` holds a block sequence"),
        ("an anchor on `on:`", workflow("on: &triggers\n  workflow_dispatch: {}\n"),
         "line 4 is outside the forms this check reads (an anchor"),
        ("a top level indented past column 0", "  on:\n    workflow_dispatch: {}\n",
         "line 1: the document's top level is not a block mapping at column 0"),
        ("a second document", WORKFLOW + "---\non:\n  pull_request:\n",
         "a YAML directive or document marker"),
        # The target's path holds something other than a regular file of UTF-8 text.
        ("a directory at the path of checks.yml", DIRECTORY,
         "it is not a regular file (mode 040000, tree)"),
        ("bytes that are not UTF-8", WORKFLOW.encode() + b"# \xff\n", "it is not valid UTF-8"),
        ("a lone CR", workflow("on:\n  workflow_dispatch: {}\r  pull_request:\n"),
         "line 5 has the character U+000D, which is outside the forms this check reads"),
        # Indentation that opens no block: a dedent to a column no open collection uses (the
        # three examples from QA round 1), and lines deeper than a line that opened no block.
        ("a key dedenting below `inputs:` to a column no mapping opened",
         workflow("on:\n  workflow_dispatch:\n      inputs:\n    bogus:\n"),
         "line 7 is outside the forms this check reads (its indentation, column 5, is not "
         "that of any block mapping or sequence still open there)"),
        # The second example's `inputs: {}` is now refused first; its variant below keeps the
        # dedent with a block mapping under `inputs:`.
        ("a key dedenting below a flow `inputs:` to a column no mapping opened",
         workflow("on:\n  workflow_dispatch:\n      inputs: {}\n    foo: {}\n"),
         "line 6: `inputs:` under `workflow_dispatch:` is a flow mapping, '{}'; only a block "
         "mapping beneath it is read"),
        ("a key dedenting below a block `inputs:` to a column no mapping opened",
         workflow("on:\n  workflow_dispatch:\n      inputs:\n        a: {}\n    foo: {}\n"),
         "line 8 is outside the forms this check reads (its indentation, column 5, is not"),
        ("a key in a job dedenting to a column no mapping opened",
         WORKFLOW_HEAD + "on:\n  workflow_dispatch: {}\n\njobs:\n  gates:\n    a: 1\n   b: 2\n",
         "line 10 is outside the forms this check reads (its indentation, column 4, is not"),
        ("a key under `on:` less indented than the first",
         workflow("on:\n    workflow_dispatch: {}\n  pull_request:\n"),
         "line 6 is less indented than the first key under `on:`, at column 5"),
        ("a key under `on:` deeper than a key with a value",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request: x\n    types: [opened]\n"),
         "line 7: a scalar from an earlier line continues onto this more indented line"),
        ("a key after `on:` deeper than a key with a value",
         workflow("on:\n  workflow_dispatch: {}\nconcurrency: x\n  group: y\n"),
         "line 7: a scalar from an earlier line continues onto this more indented line"),
        ("a line that is neither a key nor a sequence entry",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    opened\n"),
         "line 7 is outside the forms this check reads (a line that is neither a key nor"),
        ("a sequence entry among the keys under `on:`",
         workflow("on:\n  workflow_dispatch: {}\n  - pull_request\n"),
         "line 6: a sequence entry among the keys of the top-level `on:`"),
        ("a sequence entry among a deeper mapping's keys",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: [opened]\n    - x\n"),
         "line 8 is outside the forms this check reads (a sequence entry among the keys of "
         "a block mapping)"),
        ("a key among a block sequence's entries",
         workflow("on:\n  workflow_dispatch: {}\n  schedule:\n    - cron: x\n    other: y\n"),
         "line 8 is outside the forms this check reads (a key among the entries of a block "
         "sequence)"),
        ("a sequence entry at the top level", WORKFLOW_HEAD + "- x\n" + WORKFLOW_ON,
         "line 4: the document's top level is not a block mapping"),
        ("`on:` with nothing beneath it at the end of the file", WORKFLOW_HEAD + "on:\n",
         "line 4: the top-level `on:` has nothing beneath it"),
        # Block scalars.
        ("a block scalar line less indented than its content but more than its key",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: |\n        opened\n"
                  "      closed\n"),
         "line 9 is outside the forms this check reads (a line less indented than its "
         "block scalar's content but more than the key or dash that opened it)"),
        ("a blank line before a block scalar's content holding more spaces than it",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: |\n          \n"
                  "        opened\n"),
         "line 8 is outside the forms this check reads (a blank line at the start of a "
         "block scalar holding more spaces"),
        ("a block scalar header with an indentation indicator",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request: |2\n    x\n"),
         "line 6 is outside the forms this check reads (a block scalar header with an "
         "indentation indicator"),
        # What `workflow_dispatch:` may hold.
        ("a key other than `inputs:` under `workflow_dispatch:`",
         workflow("on:\n  workflow_dispatch:\n    bogus: 1\n"),
         "line 6: the key under `workflow_dispatch:` is written 'bogus'; only the plain key "
         "`inputs` is read there"),
        ("a quoted `inputs` key under `workflow_dispatch:`",
         workflow("on:\n  workflow_dispatch:\n    \"inputs\": {}\n"),
         "line 6: the key under `workflow_dispatch:` is written '\"inputs\"'"),
        ("a second `inputs:` under `workflow_dispatch:`",
         workflow("on:\n  workflow_dispatch:\n    inputs:\n      a: {}\n    inputs:\n"),
         "line 8: a second `inputs:` under `workflow_dispatch:`; the first is at line 6"),
        ("`inputs:` with a plain value", workflow("on:\n  workflow_dispatch:\n    inputs: foo\n"),
         "line 6: `inputs:` under `workflow_dispatch:` is a plain string, 'foo'; only a block "
         "mapping beneath it is read"),
        ("`inputs:` with a block scalar",
         workflow("on:\n  workflow_dispatch:\n    inputs: |\n      a\n"),
         "line 6: `inputs:` under `workflow_dispatch:` is a block scalar"),
        ("`inputs:` with nothing beneath it before another key",
         workflow("on:\n  workflow_dispatch:\n    inputs:\n  pull_request:\n"),
         "line 6: `inputs:` under `workflow_dispatch:` has nothing beneath it"),
        ("`inputs:` with nothing beneath it at the end of the file",
         WORKFLOW_HEAD + "on:\n  workflow_dispatch:\n    inputs:\n  # end\n",
         "line 6: `inputs:` under `workflow_dispatch:` has nothing beneath it"),
        ("`inputs:` holding a block sequence",
         workflow("on:\n  workflow_dispatch:\n    inputs:\n      - a\n"),
         "line 7: `inputs:` under `workflow_dispatch:` holds a block sequence"),
        ("`inputs:` holding a block sequence at its own column",
         workflow("on:\n  workflow_dispatch:\n    inputs:\n    - a\n"),
         "line 7: `inputs:` under `workflow_dispatch:` holds a block sequence"),
        ("`workflow_dispatch:` holding a block sequence at its own column",
         workflow("on:\n  workflow_dispatch:\n  - inputs\n"),
         "line 6: `workflow_dispatch:` holds a block sequence"),
        # Lines in forms the line model does not list.
        ("a tab", workflow("on:\n  workflow_dispatch: {}\n  pull_request:\t{}\n"),
         "line 6 is outside the forms this check reads (a tab"),
        ("a quoted key that is not a plain name",
         workflow("on:\n  workflow_dispatch: {}\n  \"pull request\": {}\n"),
         "line 6 is outside the forms this check reads (a quoted key that is not a plain"),
        ("an alias", workflow("on:\n  workflow_dispatch: *trigger\n"),
         "line 5 is outside the forms this check reads (an alias (*)"),
        ("a tag", workflow("on:\n  workflow_dispatch: !!map {}\n"),
         "line 5 is outside the forms this check reads (a tag (!)"),
        ("a sequence entry on its key's line", valued("- opened"),
         FORMS_6 + "a value starting with '-'"),
        ("a quoted scalar running past its line", valued("\"opened"),
         FORMS_6 + "a quoted scalar that runs past"),
        ("text after a flow collection", workflow("on:\n  workflow_dispatch: {} x\n"),
         "line 5 is outside the forms this check reads (text follows a flow collection"),
        ("text after a quoted scalar", valued("\"opened\" x"),
         FORMS_6 + "text follows a quoted scalar"),
        ("a plain scalar holding ': '", valued("a: b"),
         FORMS_6 + "a plain scalar holding ': '"),
        # QA round 2: each condition below was untested or missing.
        ("a plain scalar ending in ':'", valued("value:"),
         FORMS_6 + "a plain scalar holding ': ' or ending in ':'"),
        ("a '#' in a plain scalar with no space before it", valued("a#b"),
         FORMS_6 + "a '#' in a plain scalar with no space before it"),
        ("a '#' right after a closed quoted scalar", valued("'x'#c"),
         FORMS_6 + "text follows a quoted scalar"),
        ("a '#' right after `{}`", workflow("on:\n  workflow_dispatch: {}#c\n"),
         "line 5 is outside the forms this check reads (text follows a flow collection"),
        ("a '#' right after a flow sequence", valued("[a]#c"),
         FORMS_6 + "text follows a flow collection"),
        ("a backslash in a double-quoted value", valued("\"\\q\""),
         FORMS_6 + "a backslash in a double-quoted scalar"),
        ("a backslash in a double-quoted sequence entry",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    - \"C:\\dir\"\n"),
         "line 7 is outside the forms this check reads (a backslash in a double-quoted scalar"),
        ("a backslash in a double-quoted key",
         workflow("on:\n  workflow_dispatch: {}\n  \"a\\b\": x\n"),
         FORMS_6 + "a backslash in a double-quoted scalar"),
        ("a plain key of 1,025 characters",
         workflow("on:\n  workflow_dispatch: {}\n  " + "k" * 1025 + ": x\n"),
         FORMS_6 + "a key spanning 1025 characters before its ':', more than the 1,024"),
        ("a quoted key spanning 1,025 characters with the spaces before its ':'",
         workflow("on:\n  workflow_dispatch: {}\n  \"" + "k" * 1020 + "\"   : x\n"),
         FORMS_6 + "a key spanning 1025 characters before its ':'"),
        # Each range or character of the refused set.
        *[(f"the character U+{c:04X}",
           workflow("on:\n  workflow_dispatch: {}\n  # a" + chr(c) + "b\n"),
           f"line 6 has the character U+{c:04X}, which is outside the forms this check reads")
          for c in (0x00, 0x7F, 0x85, 0x2028, 0x2029, 0xFEFF, 0xFFFE, 0xFFFF)],
        # Directives and document markers: only one line that is exactly `---`, before the
        # first structural line, is read.
        ("a directive", "%YAML 1.2\n---\n" + WORKFLOW,
         "line 1: a YAML directive or document marker"),
        ("a `...` marker", WORKFLOW + "...\n", "line 20: a YAML directive or document marker"),
        ("a `...` marker with a comment", WORKFLOW + "... # end\n",
         "line 20: a YAML directive or document marker"),
        ("a leading `---` with a comment", "--- # c\n" + WORKFLOW,
         "line 1: a YAML directive or document marker"),
        ("an indented leading `---`", "  ---\n" + WORKFLOW,
         "line 1: a YAML directive or document marker"),
        ("a second leading `---`", "---\n---\n" + WORKFLOW,
         "line 2: a YAML directive or document marker"),
        # Each indicator a plain scalar may not start with.
        *[(f"a value starting with {start!r}", valued(start),
           FORMS_6 + f"a value starting with {start[0]!r}")
          for start in ("?x", "%x", "@x", "`x", ",x", "]x", "}x", "-", ": x", ":")],
        # Flow collections: only `{}` and a one-line `[a, b]` list of names are read.
        *[(f"the flow collection {flow!r}", valued(flow), FORMS_6 + FLOW_REFUSED)
          for flow in ("[a,,b]", "[a, , b]", "[, a]", "[a, ]", "[- a]", "[]", "[a,b]",
                       "[a,  b]", "[ a]", "[a ]", "[\"a\"]", "['a']", "[a #b]", "[a, [b]]",
                       "[a: b]", "[.a]", "[-a]", "[a b]", "[a, b", "[*opened]", "[\"opened]",
                       "{a: b: c}", "{\"a\" \"b\"}", "{: }", "{ }", "{a: [b,,c]}", "{a: b}",
                       "{]", "{")],
        ("a flow sequence over two lines",
         workflow("on:\n  workflow_dispatch: {}\n  pull_request: [a,\n    b]\n"),
         FORMS_6 + FLOW_REFUSED),
        ("`on:` as a non-empty flow mapping", workflow("on: {workflow_dispatch: {}}\n"),
         "line 4 is outside the forms this check reads (" + FLOW_REFUSED),
    ]
    for name, text, needle in refused:
        other = tmp / f"dispatch{COUNT[0]}"
        merges = build(other, checks=text)
        expect(f"a target with {name} in checks.yml is refused",
               release(other, merges[11], "v1.0.11", None, tmp / f"dispatch-out{COUNT[0]}"), 1,
               needle, NEEDS_TRIGGER)

    # Checks 2 and 3: the tag.
    expect("a tag that is not v plus VERSION at the target is refused",
           release(repo, c[13], "v1.0.14", "v1.0.11", tmp / "wrongtag"), 1,
           "is not `v` plus VERSION at the target, v1.0.13")
    expect("a tag that already exists locally is refused",
           release(repo, c[11], "v1.0.11", None, tmp / "exists"), 1,
           "already exists locally", "--first was given")
    expect("a previous tag that does not exist locally cannot be checked",
           release(repo, c[13], "v1.0.13", "v1.0.12", tmp / "absent"), 2,
           "the previous tag 'v1.0.12' is not a local v<major>.<minor>.<patch> tag")
    git(repo, "tag", "v1.0.10", c[10])
    expect("a previous tag that is not the highest local release tag is refused",
           release(repo, c[13], "v1.0.13", "v1.0.10", tmp / "nothighest"), 1,
           "is not the highest local release tag by (major, minor, patch); v1.0.11 is")
    # With no ancestor to start from, the range is empty, so that finding comes too; a valid
    # range always holds the target's own merge, so it cannot arise alone.
    git(repo, "tag", "v1.0.20", side)
    expect("a previous tag that is not an ancestor of the target is refused",
           release(repo, c[13], "v1.0.13", "v1.0.20", tmp / "notancestor"), 1,
           "is not an ancestor of the target", "does not sort strictly above",
           "no merged pull request was found in the release's range")

    # Checks 5 and 6: CHANGELOG.md at the target, in fixtures that differ by one entry.
    repo = tmp / "missing"
    c = build(repo, omit=(13,))
    git(repo, "tag", "v1.0.11", c[11])
    expect("a target whose own entry is missing is refused, with no newest exemption",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "m"), 1,
           "PR 13 (","never referenced")
    # A --build that check 5 refuses for two merges prints one FAIL line per finding and nothing
    # else, and writes no --dir.
    repo = tmp / "missingtwo"
    c = build(repo, omit=(12, 13))
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "m2"
    got = gate(repo, c[13], "v1.0.13", "v1.0.11", out, "--build")
    lines = got[1].splitlines()
    expect("a --build failing check 5 for two merges prints exactly two FAIL lines, one per "
           "finding, and writes no --dir",
           (got[0] if len(lines) == 2 and all(line.startswith("  FAIL  ") for line in lines)
            and not os.path.lexists(out) else 99, got[1]), 1,
           "PR 12 (", "PR 13 (", absent=("ok    built", "was not run"))
    repo = tmp / "misdated"
    c = build(repo, history=[*HISTORY[:3], (13, "2026-10-03T23:30:00Z", "2026-10-04"),
                             HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    expect("an entry dated after the target's UTC date is refused",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "d"), 1,
           "PR 13 (","has its own entry only under `## 2026-10-04`")
    repo = tmp / "format"
    c = build(repo, broken=13)
    git(repo, "tag", "v1.0.11", c[11])
    expect("a CHANGELOG.md at the target that fails the format rules is refused",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "f"), 1,
           "at the target: `## 2026-10-03` is not followed by a blank line")
    # A previous release that was the last merge of its UTC date when cut, with #12 merging
    # after it on that date: the later release must cover #12, take that date's section and say
    # so, refuse when #12's entry is missing, and pass with it filed under a later window date.
    sameday = [HISTORY[0], HISTORY[1], (12, "2026-10-02T10:00:00Z", "2026-10-02"),
               HISTORY[3], HISTORY[4]]
    repo = tmp / "sameday"
    c = build(repo, history=sameday)
    sameday_commits = c
    git(repo, "tag", "v1.0.11", c[11])
    sd = tmp / "sd"
    expect("a range pull request merged on the previous release's UTC date, after its target, "
           "passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", sd), 0, OK, RECORDED,
           "from 2026-10-02 UTC after the previous target up to 2026-10-03 UTC")
    notes = (sd / "assets" / "RELEASE-NOTES-v1.0.13.md").read_text(encoding="utf-8")
    expect("the notes then take the previous date's section too and say why",
           (0, notes), 0, "## 2026-10-02\n\n- Change 12 (PR 12).\n",
           "## 2026-10-03\n\n- Change 13 (PR 13).\n",
           "The notes include the `CHANGELOG.md` section dated 2026-10-02, because merges after "
           "the previous target landed on that date and the previous release did not cover them; "
           "of that section they hold only the entries that name a pull request merged in this "
           "range and that `CHANGELOG.md` at the target of v1.0.11 does not hold.\n",
           "A merge after the target on 2026-10-03 belongs to the next release.",
           absent=("## 2026-10-04", "Change 11", "also holds entries"))
    body = (sd / "body.md").read_text(encoding="utf-8")
    expect("the body lists the later same-date merge and says the date is taken again",
           (0, body), 0, f"Pull requests merged in that range (2). {DEVELOPED}PR 12, PR 13.\n",
           "on UTC dates 2026-10-02 through 2026-10-03, both included",
           "The notes include the `CHANGELOG.md` section dated 2026-10-02, because merges "
           "after the previous target landed on that date and the previous release did not "
           "cover them; of that section they hold only the entries that name a pull request "
           "merged in this range and that `CHANGELOG.md` at the target of v1.0.11 does not "
           "hold.\n",
           absent=("Development merges", "Legacy merges", "UTC dates after"))
    repo = tmp / "samedayomit"
    c = build(repo, history=sameday, omit=(12,))
    git(repo, "tag", "v1.0.11", c[11])
    expect("a later same-date merge with no entry is refused by the next release",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "sdo"), 1,
           "PR 12 (","never referenced")
    repo = tmp / "samedaymisdated"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-02T10:00:00Z", "2026-10-03"),
                             HISTORY[3], HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    sdm = tmp / "sdm"
    expect("a later same-date merge filed under a later date in the window passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", sdm), 0, OK, RECORDED)
    notes = window_notes(sdm)
    expect("its notes hold its entry and leave out the previous date, which holds no new entry",
           (0, notes), 0, "on UTC dates 2026-10-02 through 2026-10-03, both included",
           "- Change 12 (PR 12).\n",
           absent=("## 2026-10-02", "Change 11", "The notes include the "))
    repo = tmp / "samedaybefore"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-01T20:00:00Z", "2026-10-01"),
                             HISTORY[3], HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    expect("a range pull request merged before the previous release's UTC date is refused, "
           "even with its entry under its own date",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "sdb"), 1,
           "PR 12 (","not on or after the previous release's 2026-10-02",
           "on or before the target's 2026-10-03, so the range's merge dates are out of order")
    # Check 6 accepts an entry under any date from the previous release's UTC date through the
    # target's (the ruling of 2026-12-12), and the notes still hold every range pull request.
    repo = tmp / "toronto"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-03T01:30:00Z", "2026-10-02"),
                             HISTORY[3], HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "tor"
    expect("a merge after UTC midnight filed under the previous UTC date in the window passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", out), 0, OK, RECORDED)
    expect("its notes take the previous release's date, say why, and hold its entry",
           (0, window_notes(out)), 0, "## 2026-10-02\n\n", "- Change 12 (PR 12).\n",
           "because the entry of a pull request in this range is filed under that date",
           "## 2026-10-03\n\n- Change 13 (PR 13).\n")
    repo = tmp / "beforewindow"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-03T10:00:00Z", "2026-10-01"),
                             HISTORY[3], HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    expect("an entry dated before the previous release's UTC date is refused",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "bw"), 1,
           "PR 12 (", "has its own entry only under `## 2026-10-01`",
           "from the previous release's 2026-10-02 through the target's 2026-10-03")
    # Only a pull request's own bullet, the one ending in its reference, is its entry: a passing
    # mention in PR 13's bullet neither places PR 12 in the window nor keeps its own entry, under
    # the previous release's date, out of the notes.
    follow_up = {13: "\n- A follow-up to PR 12 (PR 13)."}
    repo = tmp / "mentioned"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-03T01:30:00Z", "2026-10-02"),
                             HISTORY[3], HISTORY[4]], tails=follow_up)
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "men"
    got = release(repo, c[13], "v1.0.13", "v1.0.11", out)
    expect("an entry under the previous date, mentioned again under a later one, passes, and "
           "the notes take the previous date and hold the pull request's own entry",
           (got[0], got[1] + window_notes(out)), 0, OK, RECORDED, "## 2026-10-02\n\n",
           "- Change 12 (PR 12).\n",
           "because the entry of a pull request in this range is filed under that date",
           "## 2026-10-03\n\n- Change 13 (PR 13).\n- A follow-up to PR 12 (PR 13).\n")
    repo = tmp / "mentionedbefore"
    c = build(repo, history=[HISTORY[0], HISTORY[1], (12, "2026-10-03T10:00:00Z", "2026-10-01"),
                             HISTORY[3], HISTORY[4]], tails=follow_up)
    git(repo, "tag", "v1.0.11", c[11])
    expect("a passing mention in the window does not stand in for an entry dated before it",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "mb"), 1,
           "PR 12 (", "has its own entry only under `## 2026-10-01`, not under any section "
           "dated from the previous release's 2026-10-02")
    repo = tmp / "mentionedonly"
    c = build(repo, omit=(12,), tails=follow_up)
    git(repo, "tag", "v1.0.11", c[11])
    expect("a pull request only mentioned in another bullet has no entry and is refused",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "mo"), 1,
           "PR 12 (", "is only mentioned, with no entry of its own (a bullet ending in its "
           "reference), not under any section dated from the previous release's 2026-10-02",
           absent=("never referenced",))
    # A legacy bullet ending in `(PR #N)`, a form CHANGELOG.md holds, is that pull request's own
    # entry. Every merge here is legacy, F being #13. #12's only such bullet is dated before the
    # window and a passing `#12` sits in the window, so the release is refused for that date:
    # reading any mention as an entry would pass it, and missing the `(PR #12)` form would
    # call #12 only mentioned.
    repo = tmp / "prhash"
    c = build(repo, omit=(12,), boundary_pr=13,
              tails={10: "\n- Change 12 (PR #12).", 13: "\n- A follow-up to #12 (#13)."})
    git(repo, "tag", "v1.0.11", c[11])
    expect("a legacy bullet ending in `(PR #12)` is #12's own entry, so one dated before the "
           "window is refused even with a passing `#12` in it",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "ph", boundary=c[13]), 1,
           "#12 (", "has its own entry only under `## 2026-10-01`, not under any section "
           "dated from the previous release's 2026-10-02", absent=("only mentioned",))
    repo = tmp / "midnight"
    c = build(repo, history=[*HISTORY[:3], (13, "2026-10-03T23:30:00Z", "2026-10-02"),
                             HISTORY[4]])
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "mid"
    expect("the target's own entry filed under an earlier date in the window passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", out), 0, OK, RECORDED)
    expect("its notes take the previous release's date with the target's entry",
           (0, window_notes(out)), 0, "- Change 13 (PR 13).\n",
           "The notes include the `CHANGELOG.md` section dated 2026-10-02, because the entry of "
           "a pull request in this range is filed under that date")
    expect("the ok line of a release whose previous date is taken only for an entry starts "
           "after that date", release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "mid2"), 0,
           "after 2026-10-02 UTC up to 2026-10-03 UTC",
           absent=("from 2026-10-02 UTC after the previous target",))
    expect("the window sentence of a release whose previous date is taken only for an entry "
           "names the merges' own date alone",
           (0, (out / "body.md").read_text(encoding="utf-8") + window_notes(out)), 0,
           "every merge after the target of v1.0.11, up to and including this release's own "
           "target, on UTC date 2026-10-03",
           absent=("UTC dates 2026-10-02", "through 2026-10-03"))
    # A window over several days with no merge on the previous release's date: the window
    # starts the day after that date, and that date's section is not taken.
    repo = tmp / "multiday"
    c = build(repo)
    git(repo, "tag", "v1.0.10", c[10])
    out = tmp / "md"
    expect("a release two days after the previous one, with no merge on its date, passes",
           release(repo, c[13], "v1.0.13", "v1.0.10", out), 0, OK, RECORDED,
           "after 2026-10-01 UTC up to 2026-10-03 UTC",
           absent=("from 2026-10-01 UTC after the previous target",))
    expect("its window sentence names both ends, from the day after the previous date",
           (0, (out / "body.md").read_text(encoding="utf-8") + window_notes(out)), 0,
           "every merge after the target of v1.0.10, up to and including this release's own "
           "target, on UTC dates 2026-10-02 through 2026-10-03, both included",
           "## 2026-10-02\n\n- Change 11 (PR 11).\n",
           absent=("## 2026-10-01", "UTC date 2026-10-03,", "The notes include the "))
    # A range merge on the previous release's date and an entry filed only under it: the notes
    # give both reasons for taking that date.
    repo = tmp / "bothreasons"
    c = build(repo, history=[*HISTORY[:2], (12, "2026-10-02T10:00:00Z", "2026-10-03"),
                             (13, "2026-10-03T23:30:00Z", "2026-10-02")])
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "both"
    expect("a merge on the previous date and an entry filed only under it pass",
           release(repo, c[13], "v1.0.13", "v1.0.11", out), 0, OK, RECORDED)
    expect("its notes give both reasons for taking the previous date",
           (0, window_notes(out)), 0, "The notes include the `CHANGELOG.md` section dated "
           "2026-10-02, because merges after "
           "the previous target landed on that date and the previous release did not cover "
           "them, and the entry of a pull request in this range is filed under that date; of "
           "that section they hold only the entries that name a pull request merged in this range "
           "and that `CHANGELOG.md` at the target of v1.0.11 does not hold.", absent=("Change 11",))
    # A previous release dated after the target: only the date-order finding, with no dating
    # finding per merge.
    repo = tmp / "previousafter"
    c = build(repo, history=[HISTORY[0], (11, "2026-10-04T09:00:00Z", "2026-10-04"),
                             (12, "2026-10-03T10:00:00Z", "2026-10-03"),
                             (13, "2026-10-03T23:30:00Z", "2026-10-03")])
    git(repo, "tag", "v1.0.11", c[11])
    expect("a previous release dated after the target gets only the date-order finding",
           gate(repo, c[13], "v1.0.13", "v1.0.11", tmp / "pa"), 1,
           "the target's UTC date 2026-10-03 is before the previous release's 2026-10-04",
           absent=("own entry only", "only mentioned", "out of order", "not on or after"))
    # PR 13's only entry is under a repeated `## 2026-10-03` heading, which check 5 refuses;
    # check 6 names that, not an empty list of dates.
    repo = tmp / "repeated"
    c = build(repo, omit=(13,), tails={11: "\n\n## 2026-10-03\n\n- Change 13 (PR 13)."})
    git(repo, "tag", "v1.0.11", c[11])
    expect("an entry only under a repeated dated heading is refused with a whole message",
           gate(repo, c[13], "v1.0.13", "v1.0.11", tmp / "rep"), 1,
           "PR 13 (", "has its own entry only in a repeated dated section, which check 5 refuses",
           absent=("only under ,",))
    # A plain `PR N` in a section dated before BOUNDARY_DATE is legacy and never names a
    # development merge. F is #11 at 2026-10-02T00:30:00Z, so BOUNDARY_DATE is 2026-10-02, and
    # development PR 12 merges an hour later with its entry under 2026-10-04, after the target,
    # while a bullet under 2026-10-01, in the window, ends in an old legacy `(PR 12)`: the
    # release is refused, not passed on that legacy bullet.
    misread = [HISTORY[0], (11, "2026-10-02T00:30:00Z", "2026-10-02"),
               (12, "2026-10-02T01:30:00Z", "2026-10-04"), HISTORY[3]]
    repo = tmp / "misread"
    c = build(repo, history=misread, landing={12: "pr", 13: "pr"}, boundary_pr=11,
              tails={10: "\n- Old output (PR 12)."})
    git(repo, "tag", "v1.0.10", c[10])
    expect("a legacy `(PR 12)` bullet before BOUNDARY_DATE is never development PR 12's entry",
           release(repo, c[13], "v1.0.13", "v1.0.10", tmp / "misread-out", boundary=c[11]), 1,
           "PR 12 (", "merged 2026-10-02 UTC) has its own entry only under `## 2026-10-04`, not "
           "under any section dated from the previous release's 2026-10-01",
           absent=("`## 2026-10-01`,", "never referenced"))
    # The shape CHANGELOG.md has: the day before BOUNDARY_DATE holds only `#N` references, and
    # every development entry sits under BOUNDARY_DATE or later. F is legacy #12, its entry
    # under BOUNDARY_DATE 2026-10-02 as legacy PR 1604's is; PR 13 merges early that UTC day and
    # PR 14 after UTC midnight, both filed under 2026-10-02.
    shape = [HISTORY[0], (11, "2026-10-01T20:00:00Z", "2026-10-01"),
             (12, "2026-10-02T00:30:00Z", "2026-10-02"),
             (13, "2026-10-02T01:30:00Z", "2026-10-02"),
             (14, "2026-10-03T01:30:00Z", "2026-10-02")]
    repo = tmp / "shape"
    c = build(repo, history=shape, landing={13: "pr", 14: "pr"}, boundary_pr=12)
    git(repo, "tag", "v1.0.10", c[10])
    out = tmp / "shape-out"
    expect("the current CHANGELOG.md shape around BOUNDARY_DATE passes",
           release(repo, c[14], "v1.0.14", "v1.0.10", out, boundary=c[12]), 0, OK, RECORDED,
           absent=("never referenced", "own entry only", "only mentioned"))
    # v1.0.10 published PR 10's entry on 2026-10-01, so the notes hold only PR 11's of that date.
    expect("its notes read the day before as legacy and keep each development `PR N`",
           (0, window_notes(out)), 0,
           "## 2026-10-02\n\n- Change 12 (legacy PR 12).\n- Change 13 (PR 13).\n"
           "- Change 14 (PR 14).\n",
           "## 2026-10-01\n\n- Change 11 (legacy PR 11).\n",
           absent=("Change 10", "(#", "legacy PR 13", "legacy PR 14", "Toronto evening"))
    same_date_cases(tmp, tmp / "sameday", sameday_commits)

    # Checks 2 and 3 again: out-of-order merges that share one VERSION, and a lagging manifest.
    repo = tmp / "outoforder"
    c = build(repo, history=[HISTORY[0], (13, "2026-10-02T09:00:00Z", "2026-10-02"),
                             (12, "2026-10-03T23:30:00Z", "2026-10-03"), HISTORY[4]],
              version={12: 13})
    git(repo, "tag", "v1.0.13", c[13])
    expect("a release whose VERSION did not move past the previous one is refused",
           release(repo, c[12], "v1.0.13", "v1.0.13", tmp / "o"), 1,
           "already exists locally", "does not sort strictly above the previous release v1.0.13 "
           "by (major, minor, patch)")
    repo = tmp / "manifest"
    c = build(repo, plugin={11: 10})
    expect("a plugin.json version that differs from VERSION is refused",
           release(repo, c[11], "v1.0.11", None, tmp / "p"), 1,
           "plugin/plugin.json at the target carries version '1.0.10'")
    repo = tmp / "badversion"
    c = build(repo, version={11: "11-rc"}, plugin={11: "11-rc"})
    expect("a malformed VERSION is refused",
           release(repo, c[11], "v1.0.11-rc", None, tmp / "b"), 2,
           "is not shaped v<major>.<minor>.<patch>", "VERSION at the target is '1.0.11-rc'")
    # A VERSION the zip names do not take is check 2's finding. A tag of `v` plus it is not
    # shaped as a release tag, so the check stops with that finding; with a well-shaped tag the
    # finding is a refusal (exit 1).
    for value in ("1.0.012", "01.1.0", "1.1"):
        repo = tmp / f"zipversion{value}"
        c = build(repo, version={11: value}, plugin={11: value})
        finding = (f"VERSION at the target is '{value}', not major.minor.patch: three runs of "
                   "ASCII digits joined by '.', each 0 or with no leading zero")
        expect(f"a VERSION of {value} with the tag v{value} cannot be checked",
               release(repo, c[11], f"v{value}", None, tmp / f"zv{value}"), 2,
               "is not shaped v<major>.<minor>.<patch>", finding)
        expect(f"a VERSION of {value} with a well-shaped tag is refused by check 2",
               release(repo, c[11], "v1.0.11", None, tmp / f"zw{value}"), 1, finding,
               "is not `v` plus VERSION at the target", absent=("cannot check",))
    # Any major.minor.patch VERSION is taken, a part of 0 included: a first release of 1.0.0,
    # 0.0.0 or 1.1.0 passes with zips named for it.
    for value in ("1.0.0", "0.0.0", "1.1.0"):
        repo = tmp / f"xyz{value}"
        c = build(repo, version={11: value})
        out = tmp / f"xyz{value}-out"
        expect(f"a first release with VERSION {value} passes",
               release(repo, c[11], f"v{value}", None, out), 0, OK, RECORDED)
        expect(f"the release with VERSION {value} names its zips for it",
               (0 if (out / "assets" / f"secureconfig-{value}.zip").is_file()
                and (out / "assets" / f"secureconfig-plugin-{value}.zip").is_file() else 1,
                str(sorted(p.name for p in (out / "assets").iterdir()))), 0)

    # Checks 2 and 3 under major.minor.patch: 1.1.0 sorts above 1.0.1604 as (major, minor,
    # patch) tuples, so a release of 1.1.0 after v1.0.1604 passes, and a lower minor with a
    # higher patch is refused.
    repo = tmp / "minor"
    c = build(repo, version={11: "1.0.1604", 12: "1.0.1604", 13: "1.1.0"})
    git(repo, "tag", "v1.0.1604", c[11])
    expect("a release of 1.1.0 after v1.0.1604 passes",
           release(repo, c[13], "v1.1.0", "v1.0.1604", tmp / "minor-out"), 0, OK, RECORDED)
    # v1.0.999 sorts below v1.0.1604 as a tuple, though above it as a string.
    git(repo, "tag", "v1.0.999", c[10])
    expect("a lower patch tag that sorts higher as a string leaves v1.0.1604 the highest",
           release(repo, c[13], "v1.1.0", "v1.0.1604", tmp / "minor-999"), 0, OK, RECORDED)
    expect("that lower patch tag is not the previous release",
           release(repo, c[13], "v1.1.0", "v1.0.999", tmp / "minor-999-previous"), 1,
           "the previous tag v1.0.999 is not the highest local release tag by (major, minor, "
           "patch); v1.0.1604 is")
    repo = tmp / "downgrade"
    c = build(repo, version={11: "1.1.0", 12: "1.1.0", 13: "1.0.1604"})
    git(repo, "tag", "v1.1.0", c[11])
    expect("a release of 1.0.1604 after v1.1.0 is refused",
           release(repo, c[13], "v1.0.1604", "v1.1.0", tmp / "downgrade-out"), 1,
           "the tag v1.0.1604 does not sort strictly above the previous release v1.1.0 by "
           "(major, minor, patch); no release until VERSION is raised above it")

    # Check 1 again: a UTC date that has not ended (2099 stands for one) is no longer refused;
    # the release covers that date only up to its target, and says so.
    repo = tmp / "future"
    c = build(repo, history=[*HISTORY, (15, "2099-01-01T12:00:00Z", "2099-01-01")])
    future = tmp / "future-out"
    expect("a first release whose target date has not ended passes",
           release(repo, c[15], "v1.0.15", None, future), 0, OK, RECORDED,
           "up to 2099-01-01 UTC (that date only up to the target)", absent=("has not ended",))
    body = (future / "body.md").read_text(encoding="utf-8")
    expect("its body says the date is covered only up to the target",
           (0, body), 0, "2099-01-01 only up to `" + c[15] + "`",
           "a merge after the target on that date belongs to the next release")
    # A later merge on the same date: the first target is no longer the last merge of its date,
    # so it is still refused; a release of the later merge itself shares the previous date and
    # passes, since no release waits for a day (same_date_cases()).
    repo = tmp / "future2"
    c = build(repo, history=[*HISTORY, (15, "2099-01-01T12:00:00Z", "2099-01-01"),
                             (16, "2099-01-01T18:00:00Z", "2099-01-01"),
                             (17, "2099-01-02T08:00:00Z", "2099-01-02")])
    expect("a same-day target that is no longer the last merge of its date is still refused",
           release(repo, c[15], "v1.0.15", None, tmp / "future2-late"), 1,
           "is not the last merge of 2099-01-01 UTC")
    repo = tmp / "future3"
    c = build(repo, history=[*HISTORY, (15, "2099-01-01T12:00:00Z", "2099-01-01"),
                             (16, "2099-01-01T18:00:00Z", "2099-01-01")])
    git(repo, "tag", "v1.0.15", c[15])
    expect("a second release on the date of the previous one passes",
           release(repo, c[16], "v1.0.16", "v1.0.15", tmp / "future3-next"), 0, OK, RECORDED)

    # Check 9: the suite in a worktree of the target.
    for name, suite, needle in [
        ("a suite that fails in the target's worktree refuses the release", FAILING_SUITE,
         "exited 1 with 1 FAIL or SKIP lines"),
        ("a suite that skips a gate refuses the release", SKIPPING_SUITE,
         "SKIP  shellcheck is not installed"),
        ("a suite that exits 0 without its pass line refuses the release", SILENT_SUITE,
         "last line ''"),
        ("a FAIL the suite prints on stderr refuses the release", STDERR_FAIL_SUITE,
         "FAIL  on stderr"),
        ("an accepted Python SKIP does not excuse another SKIP", PYTHON_AND_SHELLCHECK_SUITE,
         "exited 0 with 1 FAIL or SKIP lines, last line 'All gates passed.': SKIP  shellcheck"),
        ("a Python SKIP in other wording refuses the release", NEAR_MISS_SUITE,
         "SKIP  python3 3.14.4 differs from CI's pinned PYTHON_VERSION 3.14.7"),
        ("a Python comparison that could not run refuses the release", UNAVAILABLE_SUITE,
         "SKIP  Python version comparison unavailable"),
        ("a suite with no shell-block pass line refuses the release", UNLINTED_SUITE,
         "printed no shell-block pass line naming a shellcheck version"),
        ("the accepted one-step rename SKIP does not excuse an unknown SKIP",
         RENAME_AND_UNKNOWN_SKIP_SUITE,
         "exited 0 with 1 FAIL or SKIP lines, last line 'All gates passed.': SKIP  an unknown "
         "gate was not run"),
        ("the SKIP for a platform with no one-step rename refuses the release",
         RENAME_PLATFORM_SKIP_SUITE,
         "exited 0 with 1 FAIL or SKIP lines, last line 'All gates passed.': SKIP  the one-step "
         "rename against an existing empty directory did not run: this platform (win32)"),
    ]:
        repo = tmp / f"suite{COUNT[0]}"
        c = build(repo, suite=suite)
        expect(name, release(repo, c[11], "v1.0.11", None, tmp / f"suite-out{COUNT[0]}"), 1,
               needle)
    repo = tmp / "python"
    c = build(repo, suite=PYTHON_SUITE)
    expect("the suite's advisory Python SKIP passes, and the pass line says CI's Python is "
           "covered online", release(repo, c[11], "v1.0.11", None, tmp / "python-out"), 0, OK,
           PYTHON_NOTE, RECORDED, absent=("FAIL",))
    expect("the one-step rename SKIP test_release.py prints is one a release accepts, exactly",
           (0 if RENAME_SKIP in check_release.ALLOWED_SKIPS else 1,
            repr(check_release.ALLOWED_SKIPS)), 0)
    fs_refusal = check_release.no_file_system_rename("EINVAL", tmp / "nfs" / "out")
    expect("only a file system refusal (no_file_system_rename()) prints the accepted rename SKIP",
           (0 if rename_skip(fs_refusal) == RENAME_SKIP else 1, rename_skip(fs_refusal)), 0)
    # The ENOSYS refusal as rename_noreplace() itself raises it, not a literal string.
    try:
        check_release.rename_noreplace(tmp / "enosys-src", tmp / "enosys-dst",
                                       ("renameat2", FakeRename(errno.ENOSYS)))
        enosys = None
    except check_release.CannotCheck as exc:
        enosys = exc
    expect("rename_noreplace() failing with ENOSYS raises a no_rename() refusal naming (ENOSYS)",
           (0 if enosys is not None
            and not isinstance(enosys, check_release.NoFileSystemRename) else 1,
            str(enosys)), 0, "(ENOSYS)")
    for label, refusal in [
            ("win32", PLATFORM_NO_RENAME),
            ("a C library without renameat2()",
             check_release.no_rename("the C library here has no renameat2()")),
            ("ENOSYS", enosys)]:
        line = rename_skip(refusal)
        accepted = (line.rstrip() in check_release.ALLOWED_SKIPS
                    or check_release.PYTHON_SKIP.fullmatch(line.rstrip()))
        expect(f"a no_rename() refusal for {label} prints a SKIP naming its cause, which no "
               "release accepts", (1 if accepted or line == RENAME_SKIP else 0, line), 0,
               RENAME_PLATFORM_SKIP, str(refusal))
    repo = tmp / "renameskip"
    c = build(repo, suite=RENAME_SKIP_SUITE)
    expect("a suite that prints the one-step rename SKIP passes the suite step",
           release(repo, c[11], "v1.0.11", None, tmp / "renameskip-out"), 0, OK, RECORDED,
           absent=("FAIL",))
    repo = tmp / "othershellcheck"
    c = build(repo, suite=OTHER_SHELLCHECK_SUITE)
    expect("a shellcheck other than CI's pin passes, and the pass line names it uncompared",
           release(repo, c[11], "v1.0.11", None, tmp / "othershellcheck-out"), 0, OK,
           "reported shellcheck 0.10.0, which this check does not compare with CI's pinned "
           "SHELLCHECK_VERSION", RECORDED)

    namespace_cases(tmp)

    # A shallow clone cannot show the history, so it fails closed rather than passing.
    shallow = tmp / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--no-local", str(tmp / "clean"),
                    str(shallow)], check=True, capture_output=True, text=True,
                   env=environment(tmp / "clean"), timeout=60)
    head = git(shallow, "rev-parse", "HEAD")
    expect("a shallow clone fails closed",
           release(shallow, head, "v1.0.14", None, tmp / "s"), 2, "shallow clone")


def same_date_cases(tmp, repo, c):
    """A release that shares the previous release's UTC date. repo is the sameday fixture, whose
    v1.0.11 is PR 11 on 2026-10-02, with PR 12 later that day and PR 13 on 2026-10-03; c is its
    commits."""
    out = tmp / "sd12"
    expect("a release on the previous release's UTC date, with one merge of its own, passes",
           release(repo, c[12], "v1.0.12", "v1.0.11", out), 0, OK, RECORDED,
           "1 pull requests merged on 2026-10-02 UTC, after the previous target and up to this "
           "one, all in CHANGELOG.md", absent=("warn", "from 2026-10-02 UTC"))
    expect("its notes hold the shared date's new entry and none the previous release published",
           (0, window_notes(out)), 0, "\n\n## 2026-10-02\n\n- Change 12 (PR 12).\n",
           "including this release's own target, on UTC date 2026-10-02, copied unchanged",
           "of that section they hold only the entries that name a pull request merged in this "
           "range and that `CHANGELOG.md` at the target of v1.0.11 does not hold.\n",
           absent=("Change 11", "also holds entries", "UTC dates"))
    body = out / "body.md"
    expect("its body lists that merge alone and says the shared section is taken in part",
           (0, body.read_text(encoding="utf-8") if body.is_file() else ""), 0,
           f"Pull requests merged in that range (1). {DEVELOPED}PR 12.\n",
           "of that section they hold only the entries that name a pull request merged in this "
           "range", absent=("PR 11,", "PR 11.", "also holds entries"))
    # The next date's release, once v1.0.12 has covered the rest of 2026-10-02.
    git(repo, "tag", "v1.0.12", c[12])
    out = tmp / "sd13"
    expect("the release after two on one date passes",
           release(repo, c[13], "v1.0.13", "v1.0.12", out), 0, OK, RECORDED,
           "after 2026-10-02 UTC up to 2026-10-03 UTC")
    expect("its notes hold neither release's entries of that date",
           (0, window_notes(out)), 0, "## 2026-10-03\n\n- Change 13 (PR 13).\n",
           absent=("## 2026-10-02", "Change 11", "Change 12", "The notes include the "))

    first = [HISTORY[0], HISTORY[1]]
    noon, evening = "2026-10-02T12:00:00Z", "2026-10-02T18:00:00Z"
    old = "- Change 11 (PR 11).\n"

    def fixture(name, tails=None):
        repo = tmp / name
        commits = build(repo, history=first, tails=tails)
        git(repo, "tag", "v1.0.11", commits[11])
        return repo, commits

    repo, c = fixture("sdnomerge")
    target = land(repo, "Tidy with no number", noon, [(old, old + "- Tidied.\n")], 12)
    expect("a release on the previous release's date with no merge of its own is refused",
           gate(repo, target, "v1.0.12", "v1.0.11", tmp / "sdnomerge-out", "--build"), 1,
           "no merged pull request was found in the release's range",
           "'Tidy with no number' records no pull request", absent=("UTC date",))
    expect("a target that is the previous release's own commit is refused",
           gate(repo, c[11], "v1.0.12", "v1.0.11", tmp / "sdself-out", "--build"), 1,
           "the previous tag v1.0.11 (", "is not an ancestor of the target on its first-parent "
           "chain", "no merged pull request was found in the release's range")

    # v1.0.11 is cut on a side branch at 12:00, and main's PR 12 lands at 18:00 that day.
    repo = tmp / "sdside"
    c = build(repo, history=first)
    git(repo, "checkout", "-q", "-b", "side")
    git(repo, "tag", "v1.0.11", land(repo, "Side (PR 20)", noon, [(old, old + "- Side (PR 20).\n")],
                                     11))
    git(repo, "checkout", "-q", "main")
    target = land(repo, "Change 12 (PR 12)", evening, [(old, old + "- Change 12 (PR 12).\n")], 12)
    expect("a previous release on the same date that is not an ancestor is refused",
           gate(repo, target, "v1.0.12", "v1.0.11", tmp / "sdside-out", "--build"), 1,
           "the previous tag v1.0.11 (", "is not an ancestor of the target on its first-parent "
           "chain")
    # The same side commit merged as a second parent is an ancestor, but not on the chain.
    git(repo, "merge", "-q", "--no-ff", "-s", "ours", "-m", "Merge pull request #13 from o/side",
        "side", when="2026-10-02T19:00:00Z")
    expect("so is one that is an ancestor only through a second parent",
           gate(repo, git(repo, "rev-parse", "HEAD"), "v1.0.12", "v1.0.11", tmp / "sdside2-out",
                "--build"), 1, "is not an ancestor of the target on its first-parent chain")

    # Each entry of the range is kept: one over two lines, and one whose reference is not last. An
    # entry the previous release held in other words is left out, and a warn line says so.
    repo, c = fixture("sdentries", {11: "\n- Old words here (PR 11)."})
    target = land(repo, "Change 12 (PR 12)", noon,
                  [(old, "- First new,\n  on two lines (PR 12).\n" + old),
                   ("- Old words here (PR 11).\n",
                    "- New words here (PR 11).\n- Second new (PR 12). It says more.\n")], 12)
    out = tmp / "sdentries-out"
    expect("a reworded entry of the previous release passes with one warn line",
           gate(repo, target, "v1.0.12", "v1.0.11", out, "--build"), 0, "ok    built",
           "  warn  CHANGELOG.md line 10 at the target is left out of the notes")
    expect("the notes hold every new entry in order, and none of the previous release's",
           (0, window_notes(out)), 0, "## 2026-10-02\n\n- First new,\n  on two lines (PR 12).\n"
           "- Second new (PR 12). It says more.\n", absent=("words here", "Change 11"))
    repo, c = fixture("sdunplaced")
    target = land(repo, "Change 12 (PR 12)", noon,
                  [(old, old + "- Change 12 (PR 12).\n- Whose is this?\n")], 12)
    expect("a new entry under the shared date that names no pull request of the range is refused",
           gate(repo, target, "v1.0.12", "v1.0.11", tmp / "sdunplaced-out", "--build"), 1,
           "CHANGELOG.md:9 at the target: this entry under `## 2026-10-02`, the date of v1.0.11, ",
           "so it cannot be told which release it belongs to", absent=("Whose is this",))
    repo, c = fixture("sdheld", {11: "\n- Change 12 (PR 12)."})
    target = land(repo, "Change 12 (PR 12)", noon, [], 12)
    expect("a merge whose only entry the previous release already held is refused",
           gate(repo, target, "v1.0.12", "v1.0.11", tmp / "sdheld-out", "--build"), 1,
           "PR 12 (", "only in a bullet that CHANGELOG.md at v1.0.11 already holds under "
           "`## 2026-10-02`", absent=("not under any section",))

    # A range over two dates that starts on the shared one: PR 12 lands on it, and PR 13 the next
    # day files one entry under each date.
    repo, c = fixture("sdtwo")
    land(repo, "Change 12 (PR 12)", noon, [(old, old + "- Change 12 (PR 12).\n")], 12)
    target = land(repo, "Change 13 (PR 13)", "2026-10-03T09:00:00Z",
                  [("## 2026-10-02\n\n", "## 2026-10-03\n\n- Change 13 (PR 13).\n\n"
                    "## 2026-10-02\n\n- Late note (PR 13).\n")], 13)
    out = tmp / "sdtwo-out"
    expect("a range over two dates that starts on the shared one passes",
           release(repo, target, "v1.0.13", "v1.0.11", out), 0, OK, RECORDED,
           "from 2026-10-02 UTC after the previous target up to 2026-10-03 UTC")
    expect("its notes hold every new entry of both dates and none the previous release published",
           (0, window_notes(out)), 0, "## 2026-10-03\n\n- Change 13 (PR 13).\n\n"
           "## 2026-10-02\n\n- Late note (PR 13).\n- Change 12 (PR 12).\n",
           "on UTC dates 2026-10-02 through 2026-10-03, both included",
           absent=("Change 11", "also holds entries"))


def namespace_cases(tmp):
    """Step 16: the target and range read by the namespace rule, with F pinned per fixture."""
    developed = {15: "pr", 16: "pr", 17: "pr"}
    later = [(15, "2026-10-05T08:00:00Z", "2026-10-05"), (16, "2026-10-06T08:00:00Z", "2026-10-06"),
             (17, "2026-10-07T08:00:00Z", "2026-10-07")]
    repo = tmp / "ns-behind"
    c = build(repo, history=[*HISTORY, *later], landing=developed)
    expect("a (PR N) target two merges behind main passes",
           release(repo, c[15], "v1.0.15", None, tmp / "ns-behind-out"), 0, OK, RECORDED)
    expect("a (PR N) target at main's tip passes",
           release(repo, c[17], "v1.0.17", None, tmp / "ns-tip-out"), 0, OK, RECORDED)

    repo = tmp / "ns-sameday"
    c = build(repo, history=[*HISTORY, (15, "2026-10-05T08:00:00Z", "2026-10-05"),
                             (16, "2026-10-05T18:00:00Z", "2026-10-05")], landing=developed)
    expect("a later same-day (PR N) squash refuses the target",
           gate(repo, c[15], "v1.0.15", None, tmp / "ns-sameday-out"), 1,
           "is not the last merge of 2026-10-05 UTC", "'Change 16 (PR 16)' merged later that day")

    repo = tmp / "ns-legacy"
    c = build(repo, boundary_pr=13)
    expect("a target at F is read as legacy, as before the boundary",
           release(repo, c[13], "v1.0.13", None, tmp / "ns-legacy-out", boundary=c[13]),
           0, OK, RECORDED)
    # A legacy target is written `legacy PR N`, as every legacy pull request is in the release.
    built = tmp / "ns-legacy-out" / "body.md"
    text = built.read_text(encoding="utf-8") if built.is_file() else ""
    expect("its body names the legacy target as `legacy PR 13`, never as a plain `PR 13`",
           (0, text), 0, "the merge of legacy PR 13.\n", absent=("merge of PR 13",))
    built = tmp / "ns-legacy-out" / "assets" / "RELEASE-NOTES-v1.0.13.md"
    text = built.read_text(encoding="utf-8") if built.is_file() else ""
    expect("its notes name the legacy target as `legacy PR 13`, never as a plain `PR 13`",
           (0, text), 0, "the merge of legacy PR 13 on ", absent=("merge of PR 13",))
    expect("F missing from the target's first-parent chain fails on structure",
           gate(repo, c[13], "v1.0.13", None, tmp / "ns-missing-out", boundary="0" * 40), 2,
           "is not on the target's first-parent chain")
    expect("a target before F fails on structure, since F is not on its chain",
           gate(repo, c[11], "v1.0.11", None, tmp / "ns-before-out", boundary=c[13]), 2, "is not on the target's first-parent chain")
    git(repo, "tag", "v1.0.11", c[11])
    later = tmp / "ns-legacy-later"
    expect("a later release whose target is a legacy merge passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", later, boundary=c[13]), 0, OK, RECORDED)
    built = later / "assets" / "RELEASE-NOTES-v1.0.13.md"
    text = built.read_text(encoding="utf-8") if built.is_file() else ""
    expect("its notes name the legacy target as `legacy PR 13`, never as a plain `PR 13`",
           (0, text), 0, "the merge of legacy PR 13. ", absent=("merge of PR 13",))
    built = later / "body.md"
    text = built.read_text(encoding="utf-8") if built.is_file() else ""
    expect("its body lists the range's legacy merges as `legacy PR N`",
           (0, text), 0, "the merge of legacy PR 13.\n",
           f"Pull requests merged in that range (2). {LEGACY_GROUP}legacy PR 12, legacy PR 13.\n",
           absent=("merge of PR 13", DEVELOPED))

    # The same N in both namespaces is two merges: legacy #10 and development PR 10.
    for name, dev_bullet, code, needles in [
        ("the same N in both namespaces is two merges, so legacy #10 does not cover PR 10",
         "- Change ten, see the legacy entry.\n", 1,
         ("PR 10 (", "is in the range but never referenced")),
        ("the same N in both namespaces passes when each is referenced in its own section",
         "- Change ten (PR 10).\n", 0, (OK, RECORDED)),
    ]:
        repo = tmp / f"ns-same{code}"
        c = build(repo, history=HISTORY[:2], boundary_pr=11)
        text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
        text = text.replace("Fixture preamble.\n\n", "Fixture preamble.\n\n## 2026-10-05\n\n"
                            + dev_bullet + "\n", 1)
        write(repo, "CHANGELOG.md", text)
        write(repo, "VERSION", "1.0.10\n")
        write(repo, "plugin/plugin.json", '{\n  "name": "fixture",\n  "version": "1.0.10"\n}\n')
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "Change ten (PR 10)", when="2026-10-05T08:00:00Z")
        target = git(repo, "rev-parse", "HEAD")
        expect(name, release(repo, target, "v1.0.10", None, tmp / f"ns-same{code}-out",
                             boundary=c[11]), code, *needles)

    # No boundary-date rule (Maintainer Prime's ruling of 2026-12-11 in DECISIONS.md): F is #10 at
    # 2026-10-01T12:00:00Z, and PR 11 merges later that UTC day. A `PR 11` bullet under
    # `## 2026-10-01`, the boundary day, counts; without it the release is refused.
    boundary_day = [HISTORY[0], (11, "2026-10-01T20:00:00Z", "2026-10-01")]
    repo = tmp / "ns-boundary-day"
    c = build(repo, history=boundary_day, landing={11: "pr"}, boundary_pr=10)
    expect("a PR N bullet in a section dated on the boundary day counts",
           release(repo, c[11], "v1.0.11", None, tmp / "ns-boundary-day-out", boundary=c[10]),
           0, OK, RECORDED, absent=("boundary-date", "FAIL"))
    repo = tmp / "ns-boundary-day-missing"
    c = build(repo, history=boundary_day, landing={11: "pr"}, boundary_pr=10, omit=(11,))
    expect("the same boundary-day release is refused once that PR N bullet is gone",
           gate(repo, c[11], "v1.0.11", None, tmp / "ns-boundary-day-missing-out",
                boundary=c[10]), 1,
           "PR 11 (", "merged 2026-10-01 UTC) is in the range but never referenced")

    # A `#N` bullet in a section dated after the boundary day still references a legacy merge:
    # legacy #10 is referenced only by a `#10` in the `## 2026-10-02` bullet of PR 11.
    after_day = [HISTORY[0], (11, "2026-10-02T09:00:00Z", "2026-10-02")]
    repo = tmp / "ns-after-day"
    c = build(repo, history=after_day, landing={11: "pr"}, boundary_pr=10, omit=(10,),
              tails={11: " Also records Change 10 (#10)."})
    expect("a #N bullet in a section after the boundary day still counts as legacy",
           release(repo, c[11], "v1.0.11", None, tmp / "ns-after-day-out", boundary=c[10]),
           0, OK, RECORDED, absent=("FAIL",))
    repo = tmp / "ns-after-day-missing"
    c = build(repo, history=after_day, landing={11: "pr"}, boundary_pr=10, omit=(10,))
    expect("the same release is refused once that later #N bullet is gone",
           gate(repo, c[11], "v1.0.11", None, tmp / "ns-after-day-missing-out",
                boundary=c[10]), 1,
           "#10 (", "is in the range but never referenced")

    # The notes keep the two numberings apart: in a section dated on or after BOUNDARY_DATE a
    # legacy `#10` reads `legacy PR 10`, never the `PR 10` a development pull request reads.
    bullet = "- Change 11 (PR 11). Also records Change 10 (#10). Both #2 and PR 2 differ."
    after = check_release.reword_references(bullet, ns.BOUNDARY_DATE)
    expect("notes on or after the boundary date keep legacy and development references apart",
           (0, after), 0, "(PR 11). Also records Change 10 (legacy PR 10). Both legacy PR 2 "
           "and PR 2 differ.", absent=("(PR 10)", "#"))
    before = check_release.reword_references("- Change 10 (#10). PR 9 of a wave.", "2026-12-10")
    expect("notes before the boundary date read every reference as `legacy PR N`",
           (0, before), 0, "- Change 10 (legacy PR 10). legacy PR 9 of a wave.",
           absent=("legacy legacy", "#"))
    # One label for a legacy pull request in every section, never doubled.
    for date in ("2026-12-10", ns.BOUNDARY_DATE):
        kept = check_release.reword_references("Legacy PR 5, legacy #6 and legacy PR #7.", date)
        expect(f"notes dated {date} keep `legacy PR N` and reword `legacy #N` once",
               (0, kept), 0, "Legacy PR 5, legacy PR 6 and legacy PR 7.",
               absent=("legacy legacy", "egacy Legacy", "#"))
    # Forms the strict patterns read as no plain `PR N` are left as written before BOUNDARY_DATE:
    # a reworder that loosened them would write `legacy PR 07` or `legacy LEGACY PR 7`.
    loose = "- See PR 07, PR 7.5, LEGACY PR 7, pre-legacy PR 8 and NONLEGACY PR 9."
    expect("notes before the boundary date leave PR 07, PR 7.5 and LEGACY PR N as written",
           (0, check_release.reword_references(loose, "2026-12-10")), 0, loose,
           absent=("legacy PR 07", "legacy PR 7.5", "legacy LEGACY", "legacy legacy",
                   "legacy NONLEGACY", "NONLEGACY legacy"))
    # The check reads references by the same rule (tools/_pr_namespaces.py).
    legacy_day = ns.section_references("2026-11-26", "PR 1 of the guide's fix wave (#1409).")
    boundary_day = ns.section_references(ns.BOUNDARY_DATE, "X (PR 1). Late note (#1409).")
    expect("a PR N in a pre-boundary section is legacy, and on the boundary day development",
           (0, f"{sorted(legacy_day)} {sorted(boundary_day)}"), 0,
           f"{sorted({ns.legacy(1), ns.legacy(1409)})} "
           f"{sorted({ns.development(1), ns.legacy(1409)})}")
    rewritten = ns.section_references(ns.BOUNDARY_DATE, "- A boundary-day fix (legacy PR 5).")
    expect("a `legacy PR N` on the boundary day is legacy, never development",
           (0, f"{sorted(rewritten)}"), 0, f"{[ns.legacy(5)]}")

    # A commit whose subject records no pull request is no merge: a numberless commit between F
    # and a (PR N) target, on any UTC date, is skipped and the release passes.
    for name, subject_date, code, needles, absent in [
        ("a numberless commit on F's UTC day inside the range is skipped, so the release "
         "passes", "2026-10-01T18:00:00Z", 0, (OK, RECORDED), ("FAIL",)),
        ("a numberless commit dated before F inside the range is skipped too",
         "2026-09-29T12:00:00Z", 0, (OK, RECORDED), ("FAIL",)),
    ]:
        repo = tmp / f"ns-numberless{COUNT[0]}"
        c = build(repo, history=HISTORY[:1], boundary_pr=10)
        write(repo, "notes.txt", "tidied\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "Tidy whitespace", when=subject_date)
        tidy = git(repo, "rev-parse", "HEAD")
        text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
        text = text.replace("Fixture preamble.\n\n", "Fixture preamble.\n\n## 2026-10-03\n\n"
                            "- Change 11 (PR 11).\n\n", 1)
        write(repo, "CHANGELOG.md", text)
        write(repo, "VERSION", "1.0.11\n")
        write(repo, "plugin/plugin.json", '{\n  "name": "fixture",\n  "version": "1.0.11"\n}\n')
        write(repo, "site/llms-full.txt", "bundle 11\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "Change 11 (PR 11)", when="2026-10-03T08:00:00Z")
        target = git(repo, "rev-parse", "HEAD")
        expect(name, release(repo, target, "v1.0.11", None, tmp / f"{repo.name}-out",
                             boundary=c[10]), code, *needles,
               absent=(*absent, tidy[:12]))


def reference_cases(tmp):
    """The notes' rewording of pull request references, and the body's two groups.

    In-process: each shape the 3c pattern names is reworded or kept as that pattern says, `PR #N`
    and `pull request #N` become `PR N` and never `PR PR N`, and a kept `#N` is listed by line.
    The groups list legacy and development numbers apart, each sorted once, and leave out an
    empty one. Then a real later release whose bullet holds those shapes passes, with notes that
    reword them and `warn` lines for the kept tokens that change no exit status. Last, the body
    of a release whose range crosses F lists the merges tools/_pr_namespaces.py classifies as
    legacy and as development in their own groups.
    """
    reword = check_release.reword_references
    for name, text, want in (
            ("a squash suffix", "- A (#1412).", "- A (legacy PR 1412)."),
            ("a mention before a full stop", "see #12.", "see legacy PR 12."),
            ("a mention mid-sentence", "before #1580 added", "before legacy PR 1580 added"),
            ("a linked `PR #N`", "[PR #450](https://example.invalid/pull/450)",
             "[legacy PR 450](https://example.invalid/pull/450)"),
            ("a bare `PR #N`", "PR #2 and PR #1", "legacy PR 2 and legacy PR 1"),
            ("`pull request #N`", "the merge of pull request #1194",
             "the merge of legacy PR 1194"),
            ("a list in parentheses", "(#38, #41)", "(legacy PR 38, legacy PR 41)"),
            ("PKCS#8", "PKCS#8", "PKCS#8"),
            ("a character reference", "a `&#124;` and &#9;", "a `&#124;` and &#9;"),
            ("an anchor after a word", "guide.md#4-bound", "guide.md#4-bound"),
            ("an anchor in parentheses", "(#4-bound)", "(#4-bound)"),
            ("a path then `#N`", "x/#12", "x/#12"),
            ("a shell length", "${#5}", "${#5}"),
            ("a range", "#12-#14", "#12-#14"),
            ("an era", "#1580-era", "#1580-era"),
            ("a slash pair", "#12/#13", "legacy PR 12/#13"),
            ("text already reworded", "legacy PR 450 and legacy PR 7",
             "legacy PR 450 and legacy PR 7"),
            ("an undated plain `PR N`, read as legacy", "PR 450 and PR 7",
             "legacy PR 450 and legacy PR 7")):
        got = reword(text)
        expect(f"the notes reword {name} as the 3c pattern says",
               (0 if got == want else 1, got), 0, want, absent=("PR PR", "legacy legacy"))
    expect("the notes' pattern is the 3c pattern tools/_pr_namespaces.py holds",
           (0 if check_release.PR_REFERENCE is check_release.ns.R3_REFERENCE else 1, ""), 0)
    leftovers = check_release.leftover_references(
        "PKCS#8 &#124; guide.md#4-bound ${#5}\n#12-#14 and #1580-era\nPR 12/#13\n")
    expect("a kept `#N` is listed by its line, and an anchor or character reference is not",
           (0, repr(leftovers)), 0,
           "[(2, '#12'), (2, '#14'), (2, '#1580'), (3, '#13')]")
    groups = check_release.pr_groups
    expect("the body lists legacy and development merges in two groups, each sorted once",
           (0, groups([13, 12, 12], [2, 1])), 0,
           f"{LEGACY_GROUP}legacy PR 12, legacy PR 13. {DEVELOPED}PR 1, PR 2.")
    expect("the same number in both groups is listed in each",
           (0, groups([2], [2])), 0,
           f"{LEGACY_GROUP}legacy PR 2. {DEVELOPED}PR 2.")
    expect("an empty legacy group is left out",
           (0, groups([], [3])), 0, f"{DEVELOPED}PR 3.",
           absent=(LEGACY_GROUP, "legacy PR"))
    expect("an empty development group is left out",
           (0, groups([4], [])), 0, f"{LEGACY_GROUP}legacy PR 4.",
           absent=(DEVELOPED,))
    expect("the legacy group writes each legacy merge as `legacy PR N`, never as a plain `PR N`",
           (0, groups([7, 5], [])), 0, f"{LEGACY_GROUP}legacy PR 5, legacy PR 7.",
           absent=("a low number: PR", ", PR "))

    # The tail ends in `(PR 12)` again, so the bullet stays PR 12's own entry for check 6.
    repo = tmp / "shapes"
    c = build(repo, tails={12: SHAPES + " (PR 12)"})
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "shapes-out"
    result = release(repo, c[13], "v1.0.13", "v1.0.11", out)
    expect("a release whose notes keep a `#N` passes and warns once per kept token",
           result, 0, OK, RECORDED,
           "  warn  RELEASE-NOTES-v1.0.13.md line 7 keeps '#12' as written",
           "  warn  RELEASE-NOTES-v1.0.13.md line 7 keeps '#14' as written",
           "  warn  RELEASE-NOTES-v1.0.13.md line 7 keeps '#1580' as written",
           "it may be a pull request reference", absent=("FAIL", "'#8'", "'#124'", "'#4'"))
    notes = out / "assets" / "RELEASE-NOTES-v1.0.13.md"
    text = notes.read_text(encoding="utf-8") if notes.is_file() else ""
    expect("its notes reword `[PR #450](...)` and `pull request #7` and keep the other shapes",
           (0, text), 0, f"- Change 12 (PR 12).{SHAPES_NOTES} (PR 12)\n", *REWORDED,
           absent=("PR PR", "PR #450", "pull request #7", "(#12)"))
    # Those notes warn, and a --build refusal still prints its FAIL line alone.
    got = gate(repo, c[13], "v1.0.13", "v1.0.11", out, "--build")
    lines = got[1].splitlines()
    expect("a --build refused for an existing destination, whose notes warn, prints exactly one "
           "line, the FAIL line, and no warn line",
           (got[0] if len(lines) == 1 and lines[0].startswith("  FAIL  ") else 99, got[1]), 2,
           "already exists; --build writes only a new release directory", absent=("warn",))
    got = gate(repo, c[13], "v1.0.13", "v1.0.11", tmp / "shapes-again", "--build")
    lines = got[1].splitlines()
    shaped = (len(lines) >= 2 and all(line.startswith("  warn  ") for line in lines[:-1])
              and lines[-1].startswith("  ok    built"))
    expect("a --build whose notes warn still prints each warn line, then the built line last",
           (got[0] if shaped else 99, got[1]), 0,
           "  warn  RELEASE-NOTES-v1.0.13.md line 7 keeps '#12' as written",
           "into " + str(tmp / "shapes-again") + ": ")
    repo = tmp / "plain"
    c = build(repo)
    git(repo, "tag", "v1.0.11", c[11])
    expect("a release whose notes keep no `#N` prints no warn line",
           release(repo, c[13], "v1.0.13", "v1.0.11", tmp / "plain-out"), 0, OK,
           absent=("warn",))

    # F pinned at #11: #10 and #11 are legacy merges, and #12 and #13 after F are development
    # merges, so a release across F lists the two namespaces in their own groups.
    repo = tmp / "groups"
    c = build(repo, boundary_pr=11)
    git(repo, "tag", "v1.0.10", c[10])
    out = tmp / "groups-out"
    expect("a release across F passes",
           release(repo, c[13], "v1.0.13", "v1.0.10", out, boundary=c[11]),
           0, OK, RECORDED)
    body = out / "body.md"
    text = body.read_text(encoding="utf-8") if body.is_file() else ""
    expect("its body lists the legacy merge and the development merges in their own groups",
           (0, text), 0,
           f"Pull requests merged in that range (3). {LEGACY_GROUP}legacy PR 11. "
           f"{DEVELOPED}PR 12, PR 13.\n",
           absent=("#1",))
    repo = tmp / "groups-dev"
    c = build(repo, landing={12: "pr", 13: "pr"}, boundary_pr=11)
    git(repo, "tag", "v1.0.11", c[11])
    out = tmp / "groups-dev-out"
    expect("a release after F of (PR N) squash merges passes",
           release(repo, c[13], "v1.0.13", "v1.0.11", out, boundary=c[11]),
           0, OK, RECORDED)
    body = out / "body.md"
    text = body.read_text(encoding="utf-8") if body.is_file() else ""
    expect("its body lists only the development group, and the target as PR 13",
           (0, text), 0, "the merge of PR 13.",
           f"Pull requests merged in that range (2). {DEVELOPED}PR 12, PR 13.\n",
           absent=(LEGACY_GROUP,))


def digest_of(text):
    """The SHA-256 of text's UTF-8 bytes, as PUBLIC_REWORDS and SITE_NAME_SHA256 hold it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# The fixture name standing in for the site's, in a bullet tail that keeps PR 12's own entry. Its
# letters let the look-alike cases use a ligature `fi`, a long s and a Cyrillic `с` and `е`.
FIXTURE_PREFIX = "fiscal"
FIXTURE_NAME = f"{FIXTURE_PREFIX}_site"
# site_name_lines()'s digest, prefix and length for the fixture name, in its compared form.
FIXTURE = {"digest": hashlib.sha256(b"fiscalsite").hexdigest(), "prefix": FIXTURE_PREFIX,
           "length": len("fiscalsite")}
NAMED_TAIL = f" It names {FIXTURE_NAME} (PR 12)"
NAMED_LINE = f"- Change 12 (PR 12).{NAMED_TAIL}"
CLEAN_LINE = "- Change 12, reworded without the name (PR 12)"
# The notes paragraph's statements when one bullet is reworded.
REWORDED_ONE = ("copied unchanged except for pull request references and the bullets reworded "
                "below.", "1 bullet about where the site is deployed is reworded here; each "
                "keeps what changed and its pull request reference, but not every detail.")
# The records that may still name the site: their subject is the serving repository itself.
NAMED_RECORDS = {"CHANGELOG.md", "DECISIONS.md", "DONE.md", "TODO.md"}
# The fixture name in each form site_name_lines() must find. The first five are the forms the
# token check already caught; the rest are the bypasses the round-1 reviews of PR 64 named.
NAME_FORMS = (
    ("plain", FIXTURE_NAME),
    ("in code", f"`{FIXTURE_NAME}`"),
    ("hyphen and capitals", "Fiscal-Site"),
    ("upper case", "see FISCAL_SITE."),
    ("URL path", f"https://example.invalid/o/{FIXTURE_NAME}/pull/1"),
    ("Markdown escape", "fiscal\\_site"),
    ("fullwidth low line", "fiscal＿site"),
    ("fullwidth f", "ｆiscal_site"),
    ("fullwidth s", "fiscal_ｓite"),
    ("long s", "fiscal_ſite"),
    ("fi ligature", "ﬁscal_site"),
    ("Cyrillic es", "fisсal_site"),
    ("Cyrillic ie", "fiscal_sitе"),
    ("small capital c and Greek iota", "fisᴄal_sιte"),
    ("Greek lunate sigma", "fisϲal_site"),
    ("Greek capital lunate sigma", "FISϹAL_SITE"),
    ("\\u escaped lunate sigma", "fis\\u03f2al_site"),
    ("zero-width space", "fiscal​_site"),
    ("zero-width space inside a word", "fiscal_si​te"),
    ("soft hyphen", "fis­cal_site"),
    ("U+2010 hyphen", "fiscal‐site"),
    ("en dash", "FISCAL–SITE"),
    ("combining mark", "fiscal_s̵ite"),
    ("precomposed accent", "fiscal_síte"),
    ("space", "fiscal site"),
    ("dot", "fiscal.site"),
    ("no separator", "fiscalsite"),
    ("_x suffix", "fiscal_site_x"),
    ("s suffix", "fiscal_sites"),
    ("prefix", "my_fiscal_site"),
    ("decimal character reference", "fiscal&#95;site"),
    ("named character reference", "fiscal&lowbar;site"),
    ("escaped character reference", "fiscal&amp;#x5f;site"),
    ("percent-encoding", "fiscal%5Fsite"),
    ("doubled percent-encoding", "fiscal%255Fsite"),
    ("percent-encoded letter", "fiscal_%73ite"),
    ("\\x escape", "fiscal\\x5fsite"),
    ("\\u escape", "fiscal\\u005fsite"),
    ("\\u escaped letter", "fiscal_\\u0073ite"),
    ("\\N escape", "fiscal\\N{LOW LINE}site"),
)
# Text holding no fixture name, though some of it is close.
NAMELESS = ("test_build_site.py", "same_site", "fiscal_sit", "site fiscal",
            "fiscal year on site")


def overridden(table, name=None):
    """PINNED, but running check_release imported as a module with PUBLIC_REWORDS, and the name
    SITE_NAME_SHA256, SITE_NAME_PREFIX and SITE_NAME_LENGTH stand for, replaced, so a fixture
    name (FIXTURE by default) and bullet stand in for the real ones."""
    name = FIXTURE if name is None else name
    return PINNED.replace("runpy.run_path(sys.argv[0], run_name='__main__')",
                          f"import check_release as cr; cr.SITE_NAME_SHA256 = {name['digest']!r}; "
                          f"cr.SITE_NAME_PREFIX = {name['prefix']!r}; "
                          f"cr.SITE_NAME_LENGTH = {name['length']!r}; "
                          f"cr.PUBLIC_REWORDS = {table!r}; sys.exit(cr.main())")


def named_tracked(root, name=None):
    """(findings, git failure) for root's tracked files outside NAMED_RECORDS: `path (its path)`
    for each tracked path holding the name, `path (its link target)` for a symlink whose target
    does, and `path:N` for each line N of a file's bytes, decoded as UTF-8 with errors replaced,
    that does. Nothing is skipped: a file holding NUL bytes or bytes that are not UTF-8 is read
    the same way, and a tracked file missing from the work tree is read from its index blob.
    name is site_name_lines()'s keyword arguments, the real name's by default."""
    name = {} if name is None else name
    listed = subprocess.run(["git", "ls-files", "-z", "--stage"], cwd=root, capture_output=True,
                            env=environment(root), timeout=60)
    if listed.returncode != 0:
        return [], f"git ls-files exited {listed.returncode}: " + listed.stderr.decode(
            "utf-8", "replace")
    found = []
    entries = sorted((raw, meta) for meta, _, raw in
                     (e.partition(b"\t") for e in listed.stdout.split(b"\0") if e))
    for raw, meta in entries:
        mode, blob = meta.split(b" ")[:2]
        shown = raw.decode("utf-8", "replace")
        if check_release.site_name_lines(shown, **name):
            found.append(f"{shown} (its path)")
        if shown in NAMED_RECORDS or mode == b"160000":
            continue
        path = root / os.fsdecode(raw)
        if path.is_symlink():
            target = os.fsencode(os.readlink(path)).decode("utf-8", "replace")
            if check_release.site_name_lines(target, **name):
                found.append(f"{shown} (its link target)")
            continue
        if path.is_file():
            data = path.read_bytes()
        else:
            read = subprocess.run(["git", "cat-file", "blob", blob.decode("ascii")], cwd=root,
                                  capture_output=True, env=environment(root), timeout=60)
            if read.returncode != 0:
                return found, (f"git cat-file cannot read {shown}: "
                               + read.stderr.decode("utf-8", "replace"))
            data = read.stdout
        if mode == b"120000" and not path.is_symlink():
            if check_release.site_name_lines(data.decode("utf-8", "replace"), **name):
                found.append(f"{shown} (its link target)")
            continue
        found += [f"{shown}:{n}"
                  for n in check_release.site_name_lines(data.decode("utf-8", "replace"), **name)]
    return found, None


def public_reword_cases(tmp):
    """The notes' rewording of bullets about where the site is deployed, and its gates.

    In-process: reword_public() replaces only an exact line its table lists, and counts it, and
    site_name_lines() finds the fixture name in each of NAME_FORMS and in none of NAMELESS. Then
    a real release whose notes hold the fixture name, plainly or through look-alikes, is
    refused, and passes once its bullet is listed. named_tracked() reads every planted tracked
    file of a fixture repository. Last, the checkout's own CHANGELOG.md and tracked files are
    read: every digest matches one line naming the site, every rewording complies, and the name
    is left only in the records NAMED_RECORDS lists.
    """
    reword = check_release.reword_public
    fixture = "- Change 12 (PR 12)."
    table = {digest_of(fixture): "- Change 12, reworded (PR 12)."}
    got, count = reword(["## 2026-10-03", "", fixture, "- Change 13 (PR 13)."], table)
    expect("reword_public() replaces the listed line, keeps the others and counts one",
           (0 if (got, count) == (["## 2026-10-03", "", "- Change 12, reworded (PR 12).",
                                   "- Change 13 (PR 13)."], 1) else 1, repr((got, count))), 0)
    got, count = reword([fixture + " ", fixture[:-1]], table)
    expect("reword_public() keeps a line that differs by one byte from a listed one",
           (0 if (got, count) == ([fixture + " ", fixture[:-1]], 0) else 1, repr((got, count))),
           0)
    def names(text, **name):
        return check_release.site_name_lines(text, **(name or FIXTURE))

    for label, text in NAME_FORMS:
        got = names(f"first\n{text}\nlast")
        expect(f"site_name_lines() finds the name in its {label} form {text!r}",
               (0 if got == [2] else 1, repr(got)), 0)
    for text in NAMELESS:
        expect(f"site_name_lines() finds no name in {text!r}",
               (0 if names(text) == [] else 1, repr(names(text))), 0)
    got = names("first\nsee fiscal\nsite now\n\nlast")
    expect("site_name_lines() finds a name broken across lines, giving both lines",
           (0 if got == [2, 3] else 1, repr(got)), 0)
    got = names("one fiscal_site\ntwo\nthree FISCAL-SITE and fiscal.site")
    expect("site_name_lines() gives each line holding the name once",
           (0 if got == [1, 3] else 1, repr(got)), 0)
    got = check_release.site_name_lines(FIXTURE_NAME)
    expect("site_name_lines() reads SITE_NAME_SHA256, SITE_NAME_PREFIX and SITE_NAME_LENGTH by "
           "default", (0 if got == [] else 1, repr(got)), 0)
    table = check_release.LOOKALIKES
    expect("LOOKALIKES reads 73 look-alike letters, each as a lower-case Latin letter",
           (0 if len(table) == 73 and all(len(v) == 1 and v in "abcdefghijklmnopqrstuvwxyz"
                                          for v in table.values()) else 1, repr(table)), 0)
    lost = {chr(k): v for k, v in table.items() if check_release.compared_form(chr(k)) != v}
    expect("compared_form() still reads every LOOKALIKES letter as its Latin letter",
           (0 if not lost else 1, repr(lost)), 0)

    # A release whose notes hold the fixture name is refused, before anything is built; so is
    # one whose notes hold it only through a look-alike letter and a soft hyphen.
    for number, (label, tail) in enumerate((
            (" through a look-alike letter and a soft hyphen",
             " It names fisсal­_site (PR 12)"),
            ("", NAMED_TAIL))):
        repo = tmp / f"named{number}"
        c = build(repo, tails={12: tail})
        git(repo, "tag", "v1.0.11", c[11])
        out = tmp / f"named{number}-out"
        result = gate(repo, c[13], "v1.0.13", "v1.0.11", out, "--build",
                      program=overridden({}))
        expect(f"a release whose notes name the site{label} is refused, naming the notes line",
               result, 1, "  FAIL  RELEASE-NOTES-v1.0.13.md line 7 names the site's deployment "
               "source; add its bullet to PUBLIC_REWORDS", absent=(FIXTURE_NAME, OK))
        expect(f"that refused release{label} builds no directory",
               (0 if not out.exists() else 1, ""), 0)
    # The same release (the plain form, built last), with the bullet listed, passes and holds
    # the rewording.
    command = overridden({digest_of(NAMED_LINE): CLEAN_LINE})
    built = gate(repo, c[13], "v1.0.13", "v1.0.11", out, "--build", program=command)
    result = (built if built[0] != 0
              else gate(repo, c[13], "v1.0.13", "v1.0.11", out, program=command))
    expect("the release passes once PUBLIC_REWORDS lists its bullet", result, 0, OK, RECORDED,
           absent=("FAIL",))
    text = window_notes(out)
    expect("its notes hold the rewording and say one bullet is reworded",
           (0, text), 0, CLEAN_LINE + "\n", *REWORDED_ONE, KEPT, absent=(FIXTURE_NAME,))
    # The real table, which lists no fixture line, leaves the notes paragraph as it was.
    out = tmp / "plain-notes-out"
    plain = build(tmp / "plain-notes")
    git(tmp / "plain-notes", "tag", "v1.0.11", plain[11])
    expect("a release with nothing to reword passes",
           release(tmp / "plain-notes", plain[13], "v1.0.13", "v1.0.11", out), 0, OK)
    expect("its notes paragraph is the one with no bullet reworded",
           (0, window_notes(out)), 0, *REWORDED, absent=(REWORDED_ONE[0], "is reworded here"))

    # The checkout's own CHANGELOG.md.
    import check_changelog_bullets as bullets_gate
    root = GATE.parent.parent
    lines = check_release.changelog_lines((root / "CHANGELOG.md").read_bytes())
    for key, replacement in check_release.PUBLIC_REWORDS.items():
        matched = [n for n, line in enumerate(lines, 1) if digest_of(line) == key]
        expect(f"PUBLIC_REWORDS digest {key[:12]} matches exactly one CHANGELOG.md line",
               (0 if len(matched) == 1 else 1, repr(matched)), 0)
        # The plain form of the real name still fails: by the default digest, prefix and length,
        # site_name_lines() finds it in the line the rewording replaces.
        got = check_release.site_name_lines(lines[matched[0] - 1]) if matched else None
        expect(f"site_name_lines() finds the real name in the line {key[:12]} rewords",
               (0 if got == [1] else 1, repr(got)), 0)
        old = check_release.OWN_REFERENCE.search(lines[matched[0] - 1]) if matched else None
        new = check_release.OWN_REFERENCE.search(replacement)
        expect(f"the rewording for {key[:12]} keeps its line's trailing reference",
               (0 if old and new and old.group() == new.group() else 1, replacement[-20:]), 0)
    reworded, count = check_release.reword_public(lines)
    legacy = (root / bullets_gate.LEGACY).read_bytes().decode("utf-8")
    changed = {n for n, (a, b) in enumerate(zip(lines, reworded), 1) if a != b}
    findings = [f"line {n}: {message}"
                for _, n, message in bullets_gate.check(reworded, legacy)[0] if n in changed]
    expect("each rewording passes tools/check_changelog_bullets.py",
           (0 if count == len(check_release.PUBLIC_REWORDS) and not findings else 1,
            f"{count} reworded; " + "; ".join(findings)), 0)
    public = [line for date, body in check_release.dated_sections(reworded).items()
              if date >= bullets_gate.PUBLIC_SINCE for line in body]
    left = check_release.site_name_lines("\n".join(public))
    expect(f"no line of a CHANGELOG.md section dated from {bullets_gate.PUBLIC_SINCE} names the "
           "site once reworded; add a new bullet to PUBLIC_REWORDS or reword it",
           (0 if not left else 1, f"{len(left)} section lines name it"), 0)

    # named_tracked() skips no tracked file: a fixture repository plants the fixture name in a
    # path, a symlink's target, a file with NUL bytes, a file that is not UTF-8 and a file
    # missing from the work tree, beside a clean file and a record that may hold it.
    planted = tmp / "tracked"
    planted.mkdir()
    git(planted, "init", "-q")
    write(planted, "clean.txt", "nothing to see\n")
    write(planted, "CHANGELOG.md", f"{FIXTURE_NAME}\n")
    write(planted, "docs/Fiscal-Site/readme.md", "clean\n")
    write(planted, "escaped.md", "one\nfiscal\\_site\n")
    (planted / "nul.bin").write_bytes(b"\0\0\nhead \0fiscal_site\0\n")
    (planted / "latin1.txt").write_bytes(b"caf\xe9\n\xff fis\xadcal_site \xfe\n")
    (planted / "missing.txt").write_bytes(b"x\ny\nfiscal.site\n")
    os.symlink("../fiscal_site/target", planted / "link")
    git(planted, "add", "-A")
    (planted / "missing.txt").unlink()
    found, failure = named_tracked(planted, FIXTURE)
    wanted = ["docs/Fiscal-Site/readme.md (its path)", "escaped.md:2", "latin1.txt:2",
              "link (its link target)", "missing.txt:3", "nul.bin:2"]
    expect("named_tracked() finds the name in a path, a symlink target, a NUL-holding file, a "
           "non-UTF-8 file, a missing file and an escaped form, and not in a record",
           (0 if failure is None and found == wanted else 1, f"{failure}; {found!r}"), 0)

    # No tracked file path or content outside the records names the site.
    found, failure = named_tracked(root)
    expect("git ls-files lists the checkout's tracked files", (0 if failure is None else 1,
                                                               str(failure)), 0)
    expect("no tracked file path or content outside CHANGELOG.md, DECISIONS.md, DONE.md and "
           "TODO.md names the site", (0 if not found else 1, ", ".join(found)), 0)


def subprocess_result(repo, target, run_id):
    done = subprocess.run(
        [*pinned(repo), "--repo", str(repo), "--target", target,
         "--tag", "v1.0.13", "--previous", "v1.0.11", "--gates-check-run", run_id,
         "--dir", str(repo.parent / "runid"), "--build"],
        cwd=repo, capture_output=True, text=True, env=environment(repo), timeout=600)
    return done.returncode, done.stdout + done.stderr


# Inherited variables that would redirect or reconfigure an unhardened git read; GIT_DIR is set
# per case. GIT_PLANTED_MARKER stands for any other GIT_ variable a caller might hold.
PLANTED_GIT = {"GIT_INDEX_FILE": "/nonexistent/index", "GIT_OBJECT_DIRECTORY": "/nonexistent",
               "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/nonexistent",
               "GIT_CONFIG_PARAMETERS": "'tar.umask'='0777'", "GIT_PLANTED_MARKER": "1"}
# A suite that passes only when no planted GIT_ variable reached it and its own git read of
# VERSION gets the committed blob, not its replacement.
ENV_SUITE = ('#!/usr/bin/env bash\n'
             'leaked=$(env | grep -E "^GIT_(DIR|INDEX_FILE|OBJECT_DIRECTORY|'
             'ALTERNATE_OBJECT_DIRECTORIES|CONFIG_PARAMETERS|PLANTED_MARKER)=")\n'
             'if [ -z "$leaked" ] && [ "$(git cat-file blob HEAD:VERSION)" = real ] '
             '&& [ -z "$(git check-attr -a -- VERSION)" ] && ! git check-ignore -q leaked.secret; '
             'then\n'
             + SHELL_OK.format("0.11.0") + PASSING_LINES +
             'else\necho "  FAIL  the suite saw $leaked or a replaced VERSION"\n'
             'echo\necho "One or more gates failed."\nexit 1\nfi\n')


class Planted:
    """Set environment variables in this process for a with block, then restore them."""

    def __init__(self, **values):
        self.values = values
        self.saved = {}

    def __enter__(self):
        self.saved = {name: os.environ.get(name) for name in self.values}
        os.environ.update(self.values)

    def __exit__(self, *exc):
        for name, value in self.saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def plain_git(root, env, *args):
    """git with exactly env, as an unhardened call would run it; (exit, stdout bytes)."""
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, env=env, timeout=60)
    return done.returncode, done.stdout


def archive_modes(data):
    """{name: mode} of the regular files in a tar stream."""
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name: m.mode for m in tar.getmembers() if m.isfile()}


# Attributes that drop the fixture's script from `git archive` and check VERSION out with CRLF,
# and an excludes pattern that hides an untracked file from `git status`.
PLANTED_ATTRIBUTES = "**/update.sh export-ignore\nVERSION text eol=crlf\n"
PLANTED_IGNORE = "*.secret\n"
LEAKED = "leaked.secret"


def hardened(call):
    """call()'s result, or the CannotCheck it raised as text."""
    try:
        return call()
    except check_release.CannotCheck as exc:
        return repr(exc)


def archived(data):
    """The regular file names in a tar stream, or the text given instead of one."""
    return sorted(archive_modes(data)) if isinstance(data, bytes) else data


def checked_out(r, run, tree, head):
    """VERSION's bytes in a worktree that run(*args) adds at tree, which is then removed."""
    try:
        run("worktree", "add", "--detach", "--quiet", str(tree), head)
        found = (tree / "VERSION").read_bytes() if (tree / "VERSION").is_file() else b""
    except check_release.CannotCheck as exc:
        found = repr(exc)
    plain_git(r, environment(r), "worktree", "remove", "--force", str(tree))
    git(r, "worktree", "prune")
    return found


def git_file_cases(tmp, r, head, home, user, marker):
    """The attributes, excludes, hook and fsmonitor protections of git() and succeeds(), against
    the user's files and the repository's own configuration alike, and their refusal of a
    repository owned by another user (owner_cases()); each case first shows that plain git is
    affected, so the case can fail."""
    xdg = home / ".config" / "git"
    xdg.mkdir(parents=True, exist_ok=True)
    (xdg / "attributes").write_text(PLANTED_ATTRIBUTES, encoding="utf-8")
    (xdg / "ignore").write_text(PLANTED_IGNORE, encoding="utf-8")
    repo_attributes = tmp / "gitenv-attributes"
    repo_attributes.write_text(PLANTED_ATTRIBUTES, encoding="utf-8")
    repo_ignore = tmp / "gitenv-ignore"
    repo_ignore.write_text(PLANTED_IGNORE, encoding="utf-8")
    (r / LEAKED).write_text("x\n", encoding="utf-8")
    local = environment(r)
    planted_home = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config")}

    def plain(env):
        return lambda *args: plain_git(r, env, *args)

    def through(*args):
        return check_release.git(r, *args, binary=True)

    for where, env, setting in (("the user's", user, None),
                                ("the repository's core.attributesFile", local,
                                 ("core.attributesFile", repo_attributes))):
        if setting:
            git(r, "config", setting[0], str(setting[1]))
        got = plain(env)("archive", "--format=tar", head, "plugin")
        expect(f"plain git archive reads {where} attributes, so the case can fail",
               (0 if got[0] == 0 and SCRIPT not in archived(got[1]) else 1, repr(got[0])), 0)
        # Plain git also follows the refs/replace/ ref, so only the line ending is compared.
        vers = checked_out(r, plain(env), tmp / "gitenv-attr-plain", head)
        if marker.exists():
            marker.unlink()
        expect(f"plain git worktree add checks VERSION out with CRLF from {where} attributes, so "
               "the case can fail",
               (0 if isinstance(vers, bytes) and vers.endswith(b"\r\n") else 1, repr(vers)), 0)
        with Planted(**planted_home):
            names = archived(hardened(lambda: through("-c", "tar.umask=0002", "archive",
                                                      "--format=tar", head, "plugin")))
            vers = checked_out(r, through, tmp / "gitenv-attr-tree", head)
        expect(f"{where} attributes change no member of git()'s archive",
               (0 if isinstance(names, list) and SCRIPT in names else 1, repr(names)), 0)
        expect(f"{where} attributes do not reach git()'s worktree add",
               (0 if vers == b"real\n" else 1, repr(vers)), 0)
        if setting:
            git(r, "config", "--unset", setting[0])

    for where, env, setting in (("the user's global excludes file", user, None),
                                ("the repository's core.excludesFile", local,
                                 ("core.excludesFile", repo_ignore))):
        if setting:
            git(r, "config", setting[0], str(setting[1]))
        got = plain(env)("status", "--porcelain", "--untracked-files=all")
        expect(f"plain git status hides {LEAKED} by {where}, so the case can fail",
               (0 if got[0] == 0 and LEAKED not in got[1].decode() else 1, repr(got)), 0)
        with Planted(**planted_home):
            shown = hardened(lambda: check_release.git(r, "status", "--porcelain",
                                                       "--untracked-files=all"))
        expect(f"{where} hides nothing from git()",
               (0 if f"?? {LEAKED}" in shown else 1, shown), 0)
        if setting:
            git(r, "config", "--unset", setting[0])
    (r / LEAKED).unlink()

    # The repository's own post-checkout hook and core.fsmonitor command.
    ran = tmp / "gitenv-local-hook-ran"
    hook = r / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(f"#!/bin/sh\necho ran >> '{ran}'\n", encoding="utf-8")
    hook.chmod(0o755)
    checked_out(r, plain(local), tmp / "gitenv-hook-plain", head)
    expect("plain git worktree add runs the repository's post-checkout hook, so the case can fail",
           (0 if ran.exists() else 1, ""), 0)
    if ran.exists():
        ran.unlink()
    vers = checked_out(r, through, tmp / "gitenv-hook-tree", head)
    expect("git()'s worktree add runs no hook in the repository's .git/hooks",
           (0 if vers == b"real\n" and not ran.exists() else 1, repr(vers)), 0)
    hook.unlink()
    monitor = tmp / "gitenv-fsmonitor"
    monitor.write_text(f"#!/bin/sh\necho ran >> '{ran}'\nexit 1\n", encoding="utf-8")
    monitor.chmod(0o755)
    git(r, "config", "core.fsmonitor", str(monitor))
    plain_git(r, local, "status", "--porcelain")
    expect("plain git status runs the repository's core.fsmonitor command, so the case can fail",
           (0 if ran.exists() else 1, ""), 0)
    if ran.exists():
        ran.unlink()
    shown = hardened(lambda: check_release.git(r, "status", "--porcelain"))
    expect("git() runs no core.fsmonitor command from the repository's configuration",
           (0 if isinstance(shown, str) and not shown.startswith("CannotCheck")
            and not ran.exists() else 1, shown), 0)
    git(r, "config", "--unset", "core.fsmonitor")

    # The system attributes file sits at a fixed path the run cannot write, so the variable that
    # keeps it out is checked as set.
    expect("git_environment() sets GIT_ATTR_NOSYSTEM=1, so no system attributes file is read",
           (0 if check_release.git_environment().get("GIT_ATTR_NOSYSTEM") == "1" else 1,
            repr(check_release.git_environment().get("GIT_ATTR_NOSYSTEM"))), 0)

    owner_cases(tmp, r, head, local)
    git_stderr_cases(tmp, r, head)


def git_stderr_cases(tmp, r, head):
    """A git failure whose stderr holds several lines: git() names only the first, so a --build
    refused by it prints exactly one stdout line."""
    said = b"fatal: planted first line\nhint: planted second line\nhint: planted third line\n"

    def failing(root, args):
        return subprocess.CompletedProcess(["git", *args], 128, b"", said)

    kept = check_release.run_git
    check_release.run_git = failing
    try:
        raised = hardened(lambda: check_release.git(r, "rev-parse", "HEAD"))
        out = tmp / "gitenv-stderr-out"
        got = entry_point(["--repo", str(r), "--target", head, "--tag", "v1.0.1", "--first",
                           "--gates-check-run", RUN, "--dir", str(out), "--build"])
    finally:
        check_release.run_git = kept
    expect("git() names only the first line of a multi-line git stderr",
           (0 if isinstance(raised, str) and raised.startswith("CannotCheck(") else 1, raised),
           0, "git rev-parse HEAD failed: fatal: planted first line", absent=("hint:", "\\n"))
    lines = got[1].splitlines()
    expect("a --build refused by git with a multi-line stderr prints exactly one stdout line and "
           "writes nothing",
           (got[0] if len(lines) == 1 and lines[0].startswith("  FAIL  ")
            and not out.exists() else 99, got[1]), 2,
           "cannot check the release candidate: git ", "fatal: planted first line",
           absent=("hint:", "planted second", "planted third"))

    # A warning before the fatal line: git() names the fatal line, not the warning.
    warned = b"warning: planted warning\nfatal: planted fatal\n"

    def warning_first(root, args):
        return subprocess.CompletedProcess(["git", *args], 128, b"", warned)

    check_release.run_git = warning_first
    try:
        raised = hardened(lambda: check_release.git(r, "rev-parse", "HEAD"))
    finally:
        check_release.run_git = kept
    expect("git() names git's fatal: line, not a warning: line before it",
           (0 if isinstance(raised, str) and raised.startswith("CannotCheck(") else 1, raised),
           0, "git rev-parse HEAD failed: fatal: planted fatal", absent=("planted warning",))
    picked = [check_release.stderr_line(text) for text in (
        b"hint: h\nwarning: w\nerror: planted error\n", "warning: w\nplanted plain\n",
        b"warning: only warning\nhint: h\n", b"  \n")]
    expect("stderr_line() takes the first fatal: or error: line, else the first line that is no "
           "warning: or hint:, else the first line, and accepts bytes or str",
           (0 if picked == ["error: planted error", "planted plain", "warning: only warning", ""]
            else 1, repr(picked)), 0)


def entry_point(argv):
    """check_release.main(argv) run in-process: (its exit status, what it printed)."""
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            code = check_release.main(argv)
    except SystemExit as exc:
        code = exc.code
    return code, printed.getvalue()


def asset_names_run(tmp, *arguments):
    """The shipped entry point under `python3 -I -B` with arguments, in tmp: (its exit status,
    its stdout bytes, its stderr bytes)."""
    done = subprocess.run([sys.executable, "-I", "-B", str(GATE), *arguments], cwd=tmp,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    return done.returncode, done.stdout, done.stderr


def asset_names_unwritable(tmp, closed):
    """The shipped entry point under `python3 -I -B` with `--asset-names v1.1.0`, in tmp, whose
    stdout is a pipe with its read end closed before the run, or, when closed, whose descriptor 1
    is closed before Python starts: (its exit status, its stderr bytes)."""
    command = [sys.executable, "-I", "-B", str(GATE), "--asset-names", "v1.1.0"]
    if closed:
        done = subprocess.run(command, cwd=tmp, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              preexec_fn=lambda: os.close(1), timeout=60)
        return done.returncode, done.stderr
    reader, writer = os.pipe()
    os.close(reader)
    try:
        done = subprocess.run(command, cwd=tmp, stdin=subprocess.DEVNULL, stdout=writer,
                              stderr=subprocess.PIPE, timeout=60)
    finally:
        os.close(writer)
    return done.returncode, done.stderr


def asset_names_cases(tmp):
    """THE ASSET NAMES in check_release.py's docstring: `--asset-names v<X.Y.Z>` alone prints
    names() one per LF-ended line and exits 0; a malformed tag, an extra argument, the
    `--asset-names=TAG` form, a version part too long for int() and a stdout that is closed or
    whose reader has gone each print one line on stderr, nothing on stdout, and exit 2."""
    printed = {
        "v1.1.0": ("llms-full.txt", "secureconfig-1.1.0.zip", "secureconfig-flat-1.1.0.zip",
                   "secureconfig-plugin-1.1.0.zip", "RELEASE-NOTES-v1.1.0.md", "SHA256SUMS"),
        "v1.0.1422": ("llms-full.txt", "secureconfig-1.0.1422.zip",
                      "secureconfig-plugin-1.0.1422.zip", "RELEASE-NOTES-v1.0.1422.md",
                      "SHA256SUMS"),
    }
    for tag, wanted in printed.items():
        code, out, err = asset_names_run(tmp, "--asset-names", tag)
        expected = "".join(f"{name}\n" for name in wanted).encode("ascii")
        expect(f"--asset-names {tag} prints its {len(wanted)} asset names in SHA256SUMS order, "
               "one per LF-ended line, and exits 0",
               (code if code != 0 or (out == expected and err == b"") else 1,
                f"stdout {out!r}; stderr {err!r}"), 0)
        names = "".join(f"{name}\n" for name in check_release.names(tag)).encode("ascii")
        expect(f"--asset-names {tag} prints exactly names({tag!r})",
               (code if code != 0 or out == names else 1, f"stdout {out!r}; names {names!r}"), 0)
    huge = "v1.0." + "9" * 4301
    refusals = ((("--asset-names", "1.1.0"), "is not v plus major.minor.patch"),
                (("--asset-names", "V1.1.0"), "is not v plus major.minor.patch"),
                (("--asset-names", "vv1.1.0"), "is not v plus major.minor.patch"),
                (("--asset-names", "v1.1"), "is not v plus major.minor.patch"),
                (("--asset-names", "v01.1.0"), "is not v plus major.minor.patch"),
                (("--asset-names", "v1.1.0x"), "is not v plus major.minor.patch"),
                (("--asset-names", "v1.1.0\n"), "is not v plus major.minor.patch"),
                (("--asset-names", "v1.1.0", "extra"), "with no other argument"),
                (("--asset-names=v1.1.0",), "with no other argument"),
                (("--asset-names=v1.1.0", "--tag", "v1.1.0"), "with no other argument"),
                (("--asset-names", huge), "too long to read as an integer"))
    for arguments, needle in refusals:
        code, out, err = asset_names_run(tmp, *arguments)
        text = err.decode("utf-8", "replace")
        one_line = text.endswith("\n") and text.count("\n") == 1
        shown = " ".join(arguments).replace(huge, "v1.0. plus 4301 nines")
        expect(f"{shown!r} exits 2 with one stderr line and nothing on stdout",
               (code if out == b"" and one_line else 1, f"stdout {out!r}; stderr {text}"), 2,
               needle, absent=("Traceback",))
    try:
        check_release.names(huge)
        raised = "no exception"
    except check_release.CannotCheck as exc:
        raised = f"CannotCheck: {exc}"
    except Exception as exc:  # noqa: BLE001 - the case reports whatever else is raised
        raised = f"{type(exc).__name__}: {exc}"
    expect("names() raises CannotCheck for a version part longer than int() reads",
           (0 if raised.startswith("CannotCheck: ") else 1, raised), 0,
           "too long to read as an integer")
    for closed, how in ((False, "a stdout pipe whose reader has gone"),
                        (True, "a closed stdout")):
        code, err = asset_names_unwritable(tmp, closed)
        text = err.decode("utf-8", "replace")
        one_line = (text.endswith("\n") and text.count("\n") == 1
                    and text.startswith("cannot write the asset names to stdout:"))
        expect(f"--asset-names v1.1.0 with {how} exits 2 with one stderr line",
               (code if one_line else 1, f"stderr {text}"), 2,
               absent=("Traceback", "Exception ignored"))


def owner_cases(tmp, r, head, local):
    """THE OWNER in check_release.py's docstring. git's GIT_TEST_ASSUME_DIFFERENT_OWNER makes
    every repository look owned by another user; the check drops inherited GIT_ variables, so
    these cases add it to check_release.GIT_ENV. The repository plants a smudge filter in its own
    .git/config and .git/info/attributes, as another user who owns it could."""
    other_owner = {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}
    top = r.resolve()
    keys = [value.lower() for key, value in check_release.suite_environment(r).items()
            if key.startswith("GIT_CONFIG_KEY_")]
    options = " ".join(check_release.GIT_OPTIONS).lower()
    expect("no git the check starts gets a safe.directory: GIT_OPTIONS and the suite's settings "
           "hold none", (0 if "safe.directory" not in options and "safe.directory" not in keys
                         else 1, f"{options}; {keys}"), 0)
    smudged = tmp / "gitenv-smudge-ran"
    smudge = tmp / "gitenv-smudge"
    smudge.write_text(f"#!/bin/sh\necho ran >> '{smudged}'\ncat\n", encoding="utf-8")
    smudge.chmod(0o755)
    attributes = r / ".git" / "info" / "attributes"
    attributes.parent.mkdir(parents=True, exist_ok=True)
    attributes.write_text("VERSION filter=planted\n", encoding="utf-8")
    git(r, "config", "filter.planted.smudge", str(smudge))
    foreign = dict(local, **other_owner)
    got = plain_git(r, foreign, "rev-parse", "HEAD")
    expect("plain git refuses a repository owned by another user, so the case can fail",
           (0 if got[0] != 0 else 1, repr(got)), 0)
    # A safe.directory naming the repository, as the check passed before, lets its filter run.
    # Plain git also follows the refs/replace/ ref, so only the checkout and the filter count.
    trusted = checked_out(r, lambda *args: plain_git(r, foreign, "-c", f"safe.directory={top}",
                                                     *args), tmp / "gitenv-owner-plain", head)
    expect("plain git given a safe.directory for that repository runs its smudge filter in "
           "worktree add, so the case can fail",
           (0 if isinstance(trusted, bytes) and trusted and smudged.exists() else 1,
            repr(trusted)), 0)
    if smudged.exists():
        smudged.unlink()
    try:
        owner = pwd.getpwuid(os.stat(top).st_uid).pw_name
    except KeyError:
        owner = f"uid {os.stat(top).st_uid}"
    said = (f"the repository at {top} is owned by another user, {owner}, so git refuses to read "
            "it as the current user, and this check adds no safe.directory to trust it; run the "
            f"check as {owner} with the same arguments")
    kept = check_release.GIT_ENV
    check_release.GIT_ENV = dict(kept, **other_owner)
    try:
        refusals = [hardened(lambda: check_release.git(r, "rev-parse", "HEAD")),
                    hardened(lambda: check_release.succeeds(r, "cat-file", "-e",
                                                            f"{head}^{{commit}}")),
                    hardened(lambda: check_release.git(r, "archive", "--format=tar", head,
                                                       "VERSION", binary=True))]
        tree = checked_out(r, lambda *args: check_release.git(r, *args),
                           tmp / "gitenv-owner-tree", head)
        runs = [entry_point(["--repo", str(repo), "--target", head, "--tag", "v1.0.1", "--first",
                             "--gates-check-run", RUN, "--dir", str(tmp / "gitenv-owner-out")])
                for repo in (r, r / "tools")]
    finally:
        check_release.GIT_ENV = kept
    expect("git() and succeeds() refuse a repository owned by another user, naming its owner",
           (0 if all(isinstance(got, str) and got.startswith("CannotCheck(") and said in got
                     for got in refusals) else 1, repr(refusals)), 0)
    expect("git()'s worktree add of a repository owned by another user stops before its smudge "
           "filter runs",
           (0 if isinstance(tree, str) and said in tree and not smudged.exists() else 1,
            repr(tree)), 0)
    for (code, out), where in zip(runs, ("its top level", "a subdirectory")):
        lines = out.splitlines()
        expect(f"the check of a repository owned by another user, given {where} as --repo, stops "
               "with exit 2 and one line saying to run it as the owner",
               (code if len(lines) == 1 else 1, out), 2,
               f"  FAIL  cannot check the release candidate: {said}, for example by putting ")
    if smudged.exists():
        smudged.unlink()
    git(r, "config", "--unset", "filter.planted.smudge")
    attributes.unlink()


def git_environment_cases(tmp):
    """THE GIT ENVIRONMENT in check_release.py's docstring: planted GIT_ variables, a
    refs/replace/ ref and a user configuration's tar.umask and core.hooksPath change no result of
    git(), succeeds() or suite(), and the suite inherits no GIT_ variable from the caller. Each
    case first shows that plain git is affected, so the case can fail."""
    r = tmp / "gitenv"
    r.mkdir()
    git(r, "init", "-q")
    write(r, "tools/run_all_checks.sh", ENV_SUITE)
    write(r, "VERSION", "real\n")
    write(r, SCRIPT, "#!/bin/sh\nexit 0\n")
    (r / SCRIPT).chmod(0o755)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "Env (#1)", when="2026-10-01T00:00:00Z")
    head = git(r, "rev-parse", "HEAD")
    other = tmp / "gitenv-other"
    other.mkdir()
    git(other, "init", "-q")
    write(other, "VERSION", "other\n")
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", "Other (#2)", when="2026-10-02T00:00:00Z")
    other_head = git(other, "rev-parse", "HEAD")

    # Planted GIT_DIR, GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY and the rest.
    planted = dict(PLANTED_GIT, GIT_DIR=str(other / ".git"))
    env = environment(r)
    env.update(planted)
    got = plain_git(r, env, "rev-parse", "HEAD")
    expect("plain git with planted GIT_ variables does not read the repository, so the case "
           "can fail", (0 if got[1].decode().strip() != head else 1, repr(got)), 0)
    with Planted(**planted):
        try:
            read = (check_release.git(r, "rev-parse", "HEAD").strip(),
                    check_release.git(r, "cat-file", "blob", f"{head}:VERSION"),
                    check_release.git(r, "ls-files", "--", "VERSION").strip(),
                    check_release.succeeds(r, "cat-file", "-e", f"{head}^{{commit}}"),
                    check_release.succeeds(r, "cat-file", "-e", f"{other_head}^{{commit}}"))
        except check_release.CannotCheck as exc:
            read = repr(exc)
    expect("git() and succeeds() read the repository itself under planted GIT_DIR, "
           "GIT_INDEX_FILE and GIT_OBJECT_DIRECTORY",
           (0 if read == (head, "real\n", "VERSION", True, False) else 1, repr(read)), 0)

    # A refs/replace/ ref for the committed VERSION blob.
    real = git(r, "rev-parse", f"{head}:VERSION")
    swap = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=r, input=b"replaced\n",
                          capture_output=True, env=environment(r), timeout=60)
    git(r, "replace", real, swap.stdout.decode().strip())
    got = plain_git(r, environment(r), "cat-file", "blob", f"{head}:VERSION")
    expect("plain git follows the replacement, so the case can fail",
           (got[0], got[1].decode()), 0, "replaced")
    try:
        read = check_release.git(r, "cat-file", "blob", f"{head}:VERSION")
    except check_release.CannotCheck as exc:
        read = repr(exc)
    expect("git() ignores a refs/replace/ ref", (0 if read == "real\n" else 1, read), 0)

    # A user configuration with tar.umask 0777 and a core.hooksPath whose post-checkout hook
    # leaves a marker, read from HOME and XDG_CONFIG_HOME.
    home = tmp / "gitenv-home"
    hooks = home / "hooks"
    hooks.mkdir(parents=True)
    marker = tmp / "gitenv-hook-ran"
    (hooks / "post-checkout").write_text(f"#!/bin/sh\necho ran >> '{marker}'\n",
                                         encoding="utf-8")
    (hooks / "post-checkout").chmod(0o755)
    (home / ".gitconfig").write_text(f"[tar]\n\tumask = 0777\n[core]\n\thooksPath = {hooks}\n",
                                     encoding="utf-8")
    user = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    user.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"))
    got = plain_git(r, user, "archive", "--format=tar", head, "plugin")
    modes = archive_modes(got[1]) if got[0] == 0 else {}
    expect("plain git reads the user's tar.umask, so the case can fail",
           (0 if modes.get(SCRIPT) == 0 else 1, repr(modes)), 0)
    probe = tmp / "gitenv-probe"
    plain_git(r, user, "worktree", "add", "--detach", "--quiet", str(probe), head)
    ran = marker.exists()
    git(r, "worktree", "remove", "--force", str(probe))
    if marker.exists():
        marker.unlink()
    expect("plain git worktree add runs the user's core.hooksPath hook, so the case can fail",
           (0 if ran else 1, ""), 0)
    with Planted(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config")):
        try:
            modes = archive_modes(check_release.git(r, "archive", "--format=tar", head, "plugin",
                                                    binary=True))
        except check_release.CannotCheck as exc:
            modes = repr(exc)
        # 0775 is the script's 0755 under git's own default tar.umask of 0002.
        expect("a user configuration's tar.umask does not reach git()",
               (0 if isinstance(modes, dict) and modes.get(SCRIPT) == 0o775 else 1,
                repr(modes)), 0)
        tree = tmp / "gitenv-tree"
        try:
            check_release.git(r, "worktree", "add", "--detach", "--quiet", str(tree), head)
            check_release.git(r, "worktree", "remove", "--force", str(tree))
            done = ""
        except check_release.CannotCheck as exc:
            done = repr(exc)
        expect("a user configuration's core.hooksPath runs no hook from git()",
               (0 if not done and not marker.exists() else 1, done), 0)
    git_file_cases(tmp, r, head, home, user, marker)

    # The suite, with planted GIT_ variables, the user configuration, the user's attributes and
    # excludes files and the replacement.
    with Planted(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), **planted):
        hardened = check_release.git_environment()
        try:
            findings = check_release.suite(r, head)[0]
        except check_release.CannotCheck as exc:
            findings = [repr(exc)]
    leaked = sorted(key for key in hardened if key.startswith("GIT_")
                    and key not in check_release.GIT_ENV)
    expect("git_environment() keeps no GIT_ variable from the caller",
           (0 if not leaked else 1, repr(leaked)), 0)
    expect("the suite's environment has no GIT_ variable from the caller, its git ignores the "
           "replacement and no user hook runs",
           (0 if not findings and not marker.exists() else 1, "; ".join(findings)), 0)


def main():
    icon_cases()
    with tempfile.TemporaryDirectory() as directory:
        asset_names_cases(Path(directory))
        cases(Path(directory))
        reference_cases(Path(directory))
        public_reword_cases(Path(directory))
        git_environment_cases(Path(directory))
    if FAILURES:
        print(f"  FAIL  {len(FAILURES)} of {COUNT[0]} recorded cases for the release check")
        return 1
    print(f"  ok    {COUNT[0]} recorded cases for the release check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
