#!/usr/bin/env python3
"""Check that every merged pull request is referenced in CHANGELOG.md.

WHAT THIS CATCHES: a merged pull request whose work is never recorded, so the history
cannot be mapped back to the changes that produced it. Eight such pull requests had
accumulated before anyone noticed, and the gap was found by an audit rather than by a
gate. They were all records maintenance, which is why nobody missed them: the changelog
recorded every content change and omitted only its own upkeep.

It also catches a careless measurement of that gap. The first attempt matched a lone
`(#N)` and silently missed `(#38, #41)`, reporting a larger gap than existed. A gate does
not get to be approximately right.

TWO NAMESPACES: pull request numbers restart at 1 after the boundary commit F and repeat legacy
numbers, so tools/_pr_namespaces.py pins the frozen commit F as BOUNDARY, and a merge's position
on the walk, never its date, says which namespace it is in. A constant cannot move, so no later
subject reclassifies history.
Each namespace below is checked on its own, and the same number in both is two merges.

WHERE MERGES ARE READ: from `git log --first-parent` of `main`, kept only where HEAD's history
also holds the commit, so a branch commit is never a merge and a target behind `main` sees only
its own merges. F must be on that walk; if it is not, the gate fails rather than guessing.

LEGACY MERGES are F and its first-parent ancestors. A commit subject records a merged pull
request in one of two shapes, and the gate reads both:

- a squash merge, whose subject ends in a `(#N)` suffix. The early history used these,
  and pull requests land this way again after the move to squash merges that
  Maintainer Prime's ruling of 2026-11-21 in DECISIONS.md sets out.
- a merge commit, whose subject begins `Merge pull request #N from `. This repository
  merged that way from #299 until that move.

Each legacy merge must appear in a dated `CHANGELOG.md` section: as `#N`, `PR N` or
`legacy PR N` in a section dated before BOUNDARY_DATE, or as `legacy PR N` in a later one. Text
before the first dated heading is no section and references nothing. The forms are strict: in
`PR N` and `legacy PR N` ("legacy" in any letter case) N is ASCII with no leading zero and is not
followed by a word character, `-`, or `.` plus a digit, so `PR 07` and `PR 7.5` reference nothing.

A merge of one branch into another, such as
`Merge remote-tracking branch 'origin/main' into ...`, is neither shape and does not
count, nor does a `#N` anywhere else in a subject. So a squash commit whose subject does
not end in its `(#N)` records no pull request, and this gate does not count it.

DEVELOPMENT MERGES are the first-parent commits after F. Each is numbered by a `(PR N)` suffix,
or else by a `(#N)` suffix or a `Merge pull request #N from ` prefix, which prints a `warn` line.
A subject with no number is a `warn` line too, never a failure. Each development merge must
appear as `PR N` in a section dated on or after BOUNDARY_DATE, normally its own UTC date's.

REFERENCES: a section dated before BOUNDARY_DATE holds only legacy references, in any form
(`#N`, `PR N` or `legacy PR N`). In a section dated on or after BOUNDARY_DATE, a legacy pull
request is written `legacy PR N`, the label the release notes use, and reads as legacy; a plain
`PR N` there is a development reference. So a development merge on the boundary day is
referenced by `PR N` under that day's section. By Maintainer Prime's ruling of 2026-12-11 at 17:34
UTC no merge date is refused. A rewrite of an older bullet stays in its own section: before
BOUNDARY_DATE its `PR N` stays legacy, and on or after it the rewrite writes `legacy PR N`.

REFUSED HEADINGS: a dated heading that is not a calendar date, such as `## 2026-13-45`, and any
fence line are refused. A fence line, after optional spaces or tabs and an optional `-`, `*` or
`+` bullet marker with spaces or tabs after it, starts with three backticks or three tildes, so an
opening and a closing line are each refused (FENCE LINES in tools/_pr_namespaces.py). The whole
gate prints a `FAIL` line with its line number for each one; --require-pr mode prints one `FAIL`
line naming the first and the count. Text under an impossible heading references nothing.

THE R3 WARNING (plan section 3c): every R3 `#N` in a section dated on or after BOUNDARY_DATE
still reads as legacy #N, and prints a `warn` line, on the branch that adds it as well as after
the merge, since a legacy reference there writes `legacy PR N` and a development one `PR N`.
A warning never changes the exit status.

SQUASH SUBJECTS AFTER THE LAST MERGE COMMIT: by Maintainer Prime's ruling of 2026-11-23 in
DECISIONS.md, "Infer from history", every legacy first-parent commit of `main` after the newest
one whose subject begins `Merge pull request #N from ` is treated as squash-landed, and its
subject must end in `(#N)`, or this gate fails naming it. Merge commits cannot land after
the move to squash merges, so that newest merge commit marks the switch and no file has to
record it. Commits at or before it are read exactly as above; none of them is required to
end in `(#N)`. If the legacy part holds no such merge commit, every legacy first-parent commit
is treated as squash-landed. Commits after F are read as development merges instead.

HOW `main` IS TOLD APART FROM A BRANCH: `main` is `refs/remotes/origin/main` when it
exists, else `refs/heads/main`, and if neither exists the gate fails rather than skipping
the rule. A commit is on `main` when `git rev-list --first-parent` from that ref lists it,
and the rule checks those commits only where HEAD's history also holds them. A commit that
the ref's first-parent walk does not list, such as a pull request branch's own commit, a
merge of `main` into that branch, or CI's temporary merge commit at HEAD (two parents, made
by `actions/checkout` on a `pull_request` run), is not on `main` and is skipped. So a local
run on a branch does not fail on the branch's own commits, while a direct commit to `main`
after the switch whose subject does not end in `(#N)` fails. A local run in a clone that has
`refs/remotes/origin/main` therefore checks `origin/main`, not the local `main` branch: a
direct commit on local `main` that has not been pushed is not on that ref, so a local run
skips it, and the rule checks it only once it reaches `origin/main`.

A CLONE OF A FORK: `origin` is whatever remote the clone names so, and the gate does not
ask which repository that is. In a clone made from a fork, `refs/remotes/origin/main` is
the fork's `main` as last fetched, and the gate checks that ref, not this repository's
`main`. A commit on this repository's `main` that the fork has not yet taken in is then
not checked, and a commit on the fork's `main` that never reached this repository is. A
fork's own `main` is not this repository's history, so a finding or a pass there says
nothing about this repository; run the gate where `origin` is this repository, as CI's
checkout of it is, to check this repository's `main`.

ONE EXEMPTION PER NAMESPACE: a pull request cannot reference its own number until it is
opened, so one merge per namespace may be missing its entry. In the legacy namespace that is
the highest-numbered merged pull request, even when a lower-numbered one merged after it.

In the development namespace it is the newest development merge on the walk, since a development
subject may still carry a `(#N)` number, so the highest number need not be the newest merge.
An empty development namespace passes.

That is a tolerance, not a convention: CONTRIBUTING.md's "Shipping a change" section says to
record the change in `CHANGELOG.md` "in the same pull request, not in a later bookkeeping
one". Let a second pull request in one namespace merge without its entry and this gate goes red.
CI's --require-pr step, below, holds each pull request to its own entry before it merges, and
the exemption stays in this whole gate (the orchestrator decision of 2026-12-12 in DECISIONS.md,
awaiting Maintainer Prime's review).

WHY IT FAILS ON A SHALLOW CLONE rather than skipping: `actions/checkout` fetches one
commit by default, and with one commit this gate would find nothing missing and report a
pass. A check whose failure is indistinguishable from its success is the defect this
repository keeps finding, so an unusable history is an error, not a skip. The workflow
sets `fetch-depth: 0` to make the history available. It fails on structure alone: a directory
that is not in a git checkout, a shallow clone, no `main` ref, no history to read, or F missing;
no wrongly worded subject causes these. Each prints one `FAIL` line and exits 1. When git cannot
say whether the directory is in a checkout, that line ends in git's reason, as git_reason() picks
it: the first non-blank stderr line that does not start with `warning:` or `hint:`, else the first
non-blank line, else `exit N`. A line is judged as git wrote it, so a later line of a multi-line
warning, which has no prefix of its own, counts as the reason. That line cannot be told from an
unprefixed error line by its text, so the gate quotes a line git wrote rather than guess; the
choice changes only the FAIL line's wording, never the exit status. It says "not in a git checkout"
only when that reason holds "not a git repository". A git command that fails while the history is
read ends its line in git's reason the same way. A git that cannot start and an owner refusal
have their own lines, and a failed probe of a ref in MAIN_REFS counts as that ref missing, with no
git reason. Git's output and error output are read as UTF-8 with any other byte replaced and split
into lines at LF alone, so a commit subject that is not UTF-8, or holds another line-break
character, gives no traceback and keeps its number, and such a character in a path that a
`warning:` line names cannot split that line.

THE GIT ENVIRONMENT: every git this gate starts, through git_process(), runs as
tools/check_release.py runs its own, with the pieces imported from that module so the two cannot
drift: git_environment() drops every inherited GIT_ variable, so a caller's GIT_DIR,
GIT_WORK_TREE, GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY or GIT_CONFIG_PARAMETERS cannot point the gate
at another history or reconfigure a read, and keeps out the system and user configuration and
refs/replace/; GIT_OPTIONS adds the same command-scope settings; GIT_LOCALE runs git in the C
locale. That module's docstring, THE GIT ENVIRONMENT, lists each setting. No safe.directory is
added, so a repository owned by another user is refused, and the gate prints that module's
owner_refusal() line (THE OWNER there) as its one `FAIL` line. So does any other git failure.

THE --require-pr N MODE: `check_changelog_prs.py --require-pr N` checks one development pull
request before it merges, closing the gap the exemption above leaves open for the newest merge.
`.github/workflows/checks.yml` runs it in the `gates` job on every pull_request event, whatever
the base branch, with N the pull request's own number, passed through the PR_NUMBER environment
variable; a scheduled or manual run skips that step, and so does a draft, whose `gates` job is
skipped. In this repository every pull request targets `main`, and one with another base must
carry its entry too. No pull request is exempt (the orchestrator decision of 2026-12-12 in
DECISIONS.md, awaiting Maintainer Prime's review). It reads no git
history, only CHANGELOG.md, through ns.references() as above. A refused heading (REFUSED HEADINGS
above) fails it first, with one `FAIL` line naming the first problem and the count. It passes,
with one `ok` line and exit 0, when the changelog holds `PR N` read as a development reference: a plain `PR N` in a
section dated on or after BOUNDARY_DATE. Otherwise it
fails, with one `FAIL` line and exit 1, saying only what the mode did not find: a plain `PR N`
under a dated heading on or after BOUNDARY_DATE. Text the mode reads as legacy number N (`#N`,
`legacy PR N` with "legacy" in any letter case, or a `PR N` in a section dated before
BOUNDARY_DATE) never satisfies the mode. When such text exists, the line notes that the changelog has one of those
forms, read as legacy; it does not say the text is a pull request, or a different one. `#N` also
matches an HTML entity such as `&#7;` or a page anchor such as `guide.md#7`, and an R3 `#N` dated
on or after BOUNDARY_DATE may be meant as development PR N. Text before the first dated heading
references nothing. A CHANGELOG.md that is missing, unreadable or not UTF-8 also prints one `FAIL`
line and exits 1.

N is read strictly: a positive ASCII decimal integer with no leading zero, so `0`, `01`, `+1`,
`1.0` and non-ASCII digits are refused. Any argument list other than exactly `--require-pr N`,
including an extra argument, prints one `FAIL` line naming the usage, which says "N a positive
decimal integer, no leading 0", and exits 2. With no
argument the gate runs as described above.

This gate is deterministic and offline: it reads the local git history and one file, and in
--require-pr mode only that file.
"""

import re
import subprocess
import sys
from pathlib import Path

# `python3 -I` leaves the script's folder off sys.path, so put tools/ there for the module.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _pr_namespaces as ns  # noqa: E402
from check_release import (GIT_LOCALE, GIT_OPTIONS, git_environment,  # noqa: E402
                           owner_refusal)

CHANGELOG = "CHANGELOG.md"

# The legacy subject shapes, kept under their old names for readers of this module.
MERGE_SUFFIX = ns.MERGE_SUFFIX
MERGE_COMMIT = ns.MERGE_COMMIT

# The refs that name `main`, in the order they are tried. CI's checkout with fetch-depth 0
# has the remote-tracking ref; a fresh local repository may have only the branch.
MAIN_REFS = ("refs/remotes/origin/main", "refs/heads/main")

# How git, in the C locale (GIT_LOCALE), says a directory is in no repository at all.
NOT_A_REPOSITORY = "not a git repository"

# The --require-pr mode's flag, and its N: a positive ASCII decimal integer with no leading zero.
# [0-9] in a str pattern is ASCII only, and fullmatch() refuses a trailing newline.
REQUIRE_PR = "--require-pr"
REQUIRED_NUMBER = re.compile(r"[1-9][0-9]*")
USAGE = (f"usage: check_changelog_prs.py [{REQUIRE_PR} N], "
         "N a positive decimal integer, no leading 0")


class CannotRead(Exception):
    """A git command could not read the history; the message says why, on one line."""


def git_process(args, root):
    """The finished process of `args`, a git command, run in root as THE GIT ENVIRONMENT in the
    module docstring says. CannotRead when git cannot start or refuses root's owner."""
    try:
        done = subprocess.run(
            [args[0], *GIT_OPTIONS, *args[1:]], cwd=root, capture_output=True,
            env={**git_environment(), **GIT_LOCALE}, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise CannotRead(f"git {args[1]} could not run in {root}: {exc}") from exc
    if done.returncode:
        refusal = owner_refusal(root, done.stderr)
        if refusal:
            raise CannotRead(refusal)
    return done


def git_reason(done):
    """Git's reason for the failed process `done`, on one line: the first non-blank line of its
    stderr that does not start with `warning:` or `hint:`, else the first non-blank line, else
    `exit N`. A warning such as an unreadable attributes file can come before git's real error.
    Each line is judged as git wrote it, so a later line of a multi-line warning, which has no
    prefix of its own, is taken as the reason. That line cannot be told from an unprefixed error
    line by its text, so the gate quotes a line git wrote rather than guess; the choice changes
    only the FAIL line's wording, never the exit status. The stderr is split at LF alone, as in
    first_parent_walk(), so a form feed, CR or U+2028 in a path git names cannot cut a `warning:`
    line in two and leave its unprefixed tail to be taken as the reason."""
    said = [line for line in done.stderr.decode("utf-8", "replace").split("\n") if line.strip()]
    reasons = [line for line in said if not line.startswith(("warning:", "hint:"))]
    if reasons or said:
        return (reasons or said)[0].strip()
    return f"exit {done.returncode}"


def run(args, root):
    """The standard output of the git command `args` in root, with any byte that is not UTF-8
    read as U+FFFD. CannotRead, ending in git_reason(), when it fails."""
    done = git_process(args, root)
    if done.returncode:
        raise CannotRead(f"git {' '.join(args[1:3])} failed in {root}: {git_reason(done)}")
    return done.stdout.decode("utf-8", "replace")


def outside_message(root, done):
    """The one-line reason for the failed `git rev-parse --is-inside-work-tree` process `done` in
    root, ending in git_reason(). It says root is not in a git checkout only when git says so; any
    other failure, such as a corrupt or unreadable repository, is named as the failed command.
    git_process() has already turned an owner refusal into CannotRead."""
    detail = git_reason(done)
    if NOT_A_REPOSITORY in detail:
        return f"{root} is not in a git checkout, so the merge history cannot be read: {detail}"
    return (f"git rev-parse --is-inside-work-tree failed in {root}, so the merge history cannot "
            f"be read: {detail}")


def main_ref(root):
    """The first ref in MAIN_REFS that names a commit, or None."""
    for ref in MAIN_REFS:
        probe = git_process(
            ["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], root
        )
        if probe.returncode == 0:
            return ref
    return None


def first_parent_walk(root, ref):
    """[(sha, subject)] of `ref`'s first-parent commits that HEAD's history holds, newest first.
    git's output is split at LF alone, since str.splitlines() also breaks at characters a subject
    can hold, such as a form feed or U+2028."""
    in_head = set(run(["git", "rev-list", "HEAD"], root).split())
    on_main = []
    for row in run(["git", "log", "--first-parent", "--format=%H %s", ref], root).split("\n"):
        sha, _, subject = row.partition(" ")
        if sha in in_head:
            on_main.append((sha, subject.strip()))
    return on_main


def squash_subjects(root, ref, legacy_part, head_on):
    """Check the legacy first-parent commits after the newest merge commit.

    Returns (findings, note). Each finding names a commit treated as squash-landed whose
    subject does not end in `(#N)`. The note says what was checked and, when HEAD is not
    on `main`, that HEAD was skipped.
    """
    after = legacy_part
    boundary = None
    for index, (sha, subject) in enumerate(legacy_part):
        if MERGE_COMMIT.match(subject):
            after, boundary = legacy_part[:index], subject
            break

    where = f"after {boundary!r}" if boundary else "with no merge commit before them"
    findings = [
        f"{ref}: {sha[:12]} is a first-parent commit {where}, so it is treated as "
        f"squash-landed, but its subject does not end in (#N): {subject}"
        for sha, subject in after
        if not MERGE_SUFFIX.search(subject)
    ]

    count = len(after)
    note = (
        f"{count} first-parent commit{'' if count == 1 else 's'} of {ref} {where} "
        f"end{'s' if count == 1 else ''} in (#N)"
    )
    head = run(["git", "rev-parse", "HEAD"], root).strip()
    if head != head_on:
        parents = len(run(["git", "rev-list", "--parents", "-n", "1", "HEAD"], root).split()) - 1
        if parents > 1:
            note += f"; HEAD {head[:12]} is a temporary merge commit not on {ref}, skipped"
        else:
            note += f"; HEAD {head[:12]} is not on {ref}, so commits not on it are skipped"
    return findings, note


def merged_number(subject):
    """The pull request a legacy commit subject records as merged, or None.

    A merge-commit prefix is read first: its number is the one GitHub wrote, whatever
    the branch name after it happens to end with.
    """
    return ns.legacy_number(subject)


def merged_pull_requests(walk, namespace):
    """({PullRequest: subject}, newest PullRequest or None, [warnings]) for one namespace.

    `walk` is newest first, so the first merge found is the newest by position.
    """
    found, newest, warnings = {}, None, []
    for sha, subject in walk:
        pr, warning = ns.merge_of(subject, namespace)
        if warning:
            warnings.append(f"{sha[:12]} after the boundary: {warning}: {subject}")
        if pr is not None:
            found.setdefault(pr, subject)
            if newest is None:
                newest = pr
    return found, newest, warnings


def changelog_lines(text):
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    return lines


def required_number(args):
    """The N of an argument list that is exactly `--require-pr N`, or None for any other list.

    N must be a positive ASCII decimal integer with no leading zero; a number too long for int()
    is refused too, so the caller exits 2 rather than raising.
    """
    if len(args) != 2 or args[0] != REQUIRE_PR or not REQUIRED_NUMBER.fullmatch(args[1]):
        return None
    try:
        return int(args[1])
    except ValueError:
        return None


def require_pr(root, number):
    """The --require-pr mode: exit 0 with one `ok` line when root's CHANGELOG.md references
    ns.development(number), else exit 1 with one `FAIL` line. It reads no git history.

    The FAIL line says that the mode found no plain PR N under a dated heading on or after
    BOUNDARY_DATE. Text read as legacy number N never satisfies the mode, so it is never given as
    the cause; when the changelog holds some, a note in brackets names the forms read as legacy
    without saying that the text is a pull request, or a different one (the module docstring)."""
    changelog = root / CHANGELOG
    try:
        text = changelog.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        detail = " ".join(str(exc).split())
        print(f"  FAIL  {CHANGELOG} cannot be read, so PR {number} cannot be checked: {detail}")
        return 1
    lines = changelog_lines(text)
    problems = ns.heading_problems(lines)
    if problems:
        line, message = problems[0]
        print(f"  FAIL  {CHANGELOG}:{line}: {message}, so PR {number} cannot be checked "
              f"({len(problems)} refused line{'' if len(problems) == 1 else 's'} in all)")
        return 1
    refs = ns.references(lines)
    if ns.development(number) in refs:
        print(f"  ok    {CHANGELOG} references PR {number} in a section dated on or after "
              f"{ns.BOUNDARY_DATE}")
        return 0
    # The note asserts only how the mode reads the text: a `#N` match may be an HTML entity or a
    # page anchor, and an R3 `#N` after the boundary may have been meant as development PR N.
    context = ""
    if ns.legacy(number) in refs:
        context = (f" (the changelog also has #N, legacy PR N or PR N dated before "
                   f"{ns.BOUNDARY_DATE}, with N = {number}, which this mode reads as legacy and "
                   "never counts)")
    print(f"  FAIL  {CHANGELOG} has no development reference PR {number}: this mode finds no "
          f"plain PR {number} under a heading dated on or after {ns.BOUNDARY_DATE}; write "
          f"PR {number} there{context}")
    return 1


def main(argv=None):
    """Run the gate on the repository holding this file; a git failure is one `FAIL` line.

    `argv`, by default sys.argv[1:], is empty for the whole gate or exactly `--require-pr N` for
    that mode; any other list prints one `FAIL` usage line and exits 2.
    """
    args = sys.argv[1:] if argv is None else list(argv)
    root = Path(__file__).resolve().parent.parent
    if args:
        number = required_number(args)
        if number is None:
            print(f"  FAIL  {USAGE}; got {ascii(args)[:200]}")
            return 2
        return require_pr(root, number)
    try:
        return check(root)
    except CannotRead as exc:
        print(f"  FAIL  {exc}")
        return 1


def check(root):
    findings, warnings = [], []
    boundary = ns.BOUNDARY

    inside = git_process(["git", "rev-parse", "--is-inside-work-tree"], root)
    if inside.returncode:
        print(f"  FAIL  {outside_message(root, inside)}")
        return 1
    if inside.stdout.decode("utf-8", "replace").strip() != "true":
        print(f"  FAIL  {root} is not in a git work tree, so the merge history cannot be read")
        return 1

    shallow = run(["git", "rev-parse", "--is-shallow-repository"], root).strip()
    if shallow == "true":
        print(
            "  FAIL  the repository is a shallow clone, so the merge history cannot be "
            "read; check out with fetch-depth: 0"
        )
        return 1

    changelog = root / CHANGELOG
    if not changelog.is_file():
        print(f"  FAIL  {CHANGELOG} is missing")
        return 1

    ref = main_ref(root)
    if ref is None:
        print(
            f"  FAIL  neither {' nor '.join(MAIN_REFS)} names a commit, so the first-parent "
            "commits of main after its newest merge commit cannot be checked"
        )
        return 1

    walk = first_parent_walk(root, ref)
    if not walk:
        print(f"  FAIL  no first-parent commit of {ref} is in HEAD's history, so there is no "
              "history to read")
        return 1

    split = ns.classify(walk, boundary)
    if split is None:
        print(f"  FAIL  the boundary commit {boundary} is not a first-parent commit of {ref} in "
              "HEAD's history, so the legacy and development namespaces cannot be told apart")
        return 1
    development_part, legacy_part = split

    legacy_merged, _, _ = merged_pull_requests(legacy_part, ns.LEGACY)
    if not legacy_merged:
        print(
            "  FAIL  no merged pull request was found in the history; either the history "
            "is unavailable or the merge convention changed"
        )
        return 1
    dev_merged, dev_newest, dev_warnings = merged_pull_requests(development_part, ns.DEVELOPMENT)
    warnings += dev_warnings

    lines = changelog_lines(changelog.read_text(encoding="utf-8"))
    for line, message in ns.heading_problems(lines):
        findings.append(f"{CHANGELOG}:{line}: {message}")
    refs = ns.references(lines)
    # The R3 warning (plan section 3c): a `#N` on or after BOUNDARY_DATE reads as legacy #N, and
    # every one warns, so an author sees it on the branch that adds it, before the merge.
    for date, number in ns.r3_tokens(lines):
        warnings.append(f"{CHANGELOG} `## {date}` writes #{number}, which reads as legacy "
                        f"#{number}; a legacy reference writes legacy PR {number}, and a "
                        f"development reference writes PR {number} (R3)")

    legacy_newest = max(legacy_merged)
    for pr in sorted(set(legacy_merged) - refs):
        if pr == legacy_newest:
            continue
        findings.append(f"{CHANGELOG}: #{pr.number} merged but never referenced: "
                        f"{legacy_merged[pr]}")
    for pr in sorted(set(dev_merged) - refs):
        if pr == dev_newest:
            continue
        findings.append(f"{CHANGELOG}: PR {pr.number} (a development merge after the boundary) "
                        f"merged but never referenced as PR {pr.number}: {dev_merged[pr]}")

    squash_findings, squash_note = squash_subjects(root, ref, legacy_part, walk[0][0])
    findings.extend(squash_findings)

    for w in warnings:
        print(f"  warn  {w}")
    if findings:
        for f in findings:
            print(f"  FAIL  {f}")
        return 1

    exempt = "" if legacy_newest in refs else f", #{legacy_newest.number} exempt as the newest"
    print(f"  ok    all {len(legacy_merged)} merged pull requests are referenced in {CHANGELOG}"
          f"{exempt}")
    if dev_merged:
        dev_exempt = ("" if dev_newest in refs
                      else f", PR {dev_newest.number} exempt as the newest")
        print(f"  ok    all {len(dev_merged)} development merges after {boundary[:12]} are "
              f"referenced as PR N in {CHANGELOG}{dev_exempt}")
    else:
        print(f"  ok    no development merge after {boundary[:12]} yet")
    print(f"  ok    {squash_note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
