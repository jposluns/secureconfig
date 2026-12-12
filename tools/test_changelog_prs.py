#!/usr/bin/env python3
"""Cases for check_changelog_prs.py.

Each case builds a throwaway git repository, so the gate is exercised against real
history rather than a stubbed one. A case earns its place by failing when the defect it
describes is restored: every case below is run in BOTH states where that is meaningful,
the broken one expecting a non-zero exit and the fixed one expecting zero.
"""

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest.mock
from pathlib import Path

# `python3 -I` leaves the script's folder off sys.path, so put tools/ there for _walk.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _walk import isolated_git_environment  # noqa: E402
import check_changelog_prs as gate  # noqa: E402

GATE = Path(__file__).resolve().parent / "check_changelog_prs.py"
NAMESPACES = GATE.parent / "_pr_namespaces.py"
# The gate imports its git environment from check_release.py, which imports these two, so each
# fixture gets a copy of all three beside the gate.
SHARED = ("check_release.py", "_archives.py", "check_changelog_format.py")
import _pr_namespaces as ns  # noqa: E402

# Each fixture pins its own boundary commit F in its copy of tools/_pr_namespaces.py, with
# BOUNDARY_DATE set to BOUNDARY_DAY. A section dated before it holds only legacy references; on or
# after it, a plain `PR N` is development, and `legacy PR N` and `#N` (which warns) legacy.
# BOUNDARY_DAY is also the UTC date the boundary-day cases give F and the merges around it.
BOUNDARY_DAY = "2026-10-15"
LEGACY_HEADING = "## 2026-10-01"
DEVELOPMENT_HEADING = "## 2026-11-01"
# Every character str.splitlines() breaks a line at, other than LF, which is git's own line end:
# CR, the C0 controls VT, FF, FS, GS and RS, U+0085, U+2028 and U+2029. Worked out from
# splitlines() itself, so a Python that breaks at more characters adds cases rather than skips them.
SPLIT_AT = tuple(char for char in map(chr, range(0x110000))
                 if char != "\n" and len(f"a{char}b".splitlines()) > 1)


def git(repo, *args, when=None):
    """Run git in repo; `when`, if given, is the commit's author and committer date."""
    env = None
    if when:
        env = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True, timeout=30, env=env
    ).stdout.strip()


def build(repo, subjects, changelog):
    """A repository whose commit subjects are `subjects`, with the given CHANGELOG.md.

    A changelog with no dated heading gets one heading dated before BOUNDARY_DAY after its
    title, since only dated sections hold references.
    """
    if "\n## " not in changelog:
        changelog = changelog.replace("# Changelog\n\n", f"# Changelog\n\n{LEGACY_HEADING}\n\n", 1)
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "t")
    install(repo, changelog)
    for subject in subjects:
        commit(repo, subject)
    return repo


def install(repo, changelog):
    """Put the gate, the modules it imports and the given CHANGELOG.md into repo."""
    (repo / "tools").mkdir(parents=True, exist_ok=True)
    for name in (GATE.name, *SHARED):
        source = GATE.parent / name
        (repo / "tools" / name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    pin(repo, ns.BOUNDARY)
    (repo / "CHANGELOG.md").write_text(changelog, encoding="utf-8")


def pin(repo, boundary):
    """Write the fixture's tools/_pr_namespaces.py with its own BOUNDARY and BOUNDARY_DATE."""
    text = NAMESPACES.read_text(encoding="utf-8")
    old = f'BOUNDARY = "{ns.BOUNDARY}"\n'
    old_date = f'BOUNDARY_DATE = "{ns.BOUNDARY_DATE}"\n'
    assert old in text and old_date in text, "the module's constants moved; update pin()"
    text = text.replace(old, f'BOUNDARY = "{boundary}"\n')
    text = text.replace(old_date, f'BOUNDARY_DATE = "{BOUNDARY_DAY}"\n')
    (repo / "tools" / NAMESPACES.name).write_text(text, encoding="utf-8")


def main_tip(repo):
    """The commit main's ref names, as the gate picks the ref, else HEAD."""
    for ref in ("refs/remotes/origin/main", "refs/heads/main"):
        probe = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                               cwd=repo, capture_output=True, text=True, timeout=30)
        if probe.returncode == 0:
            return probe.stdout.strip()
    return git(repo, "rev-parse", "HEAD")


def commit(repo, subject, name="f.txt"):
    """Commit `subject`, or a (subject, date) pair, which also sets the commit's date."""
    subject, when = subject if isinstance(subject, tuple) else (subject, None)
    (repo / name).write_text(subject, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", subject, when=when)


def run_gate(repo, boundary=None, planted=None):
    """Run the gate in `repo`, with F pinned at `boundary`, by default main's tip, so every
    commit on main is legacy, as in the history before the boundary. `planted`, if given, adds
    variables to the environment the gate is started with."""
    pin(repo, boundary or main_tip(repo))
    r = subprocess.run(
        [sys.executable, str(repo / "tools" / GATE.name)],
        cwd=repo, capture_output=True, text=True, timeout=60,
        env={**os.environ, **planted} if planted else None,
    )
    return r.returncode, (r.stdout + r.stderr)


CASES = []


def case(name, subjects, changelog, expect_fail, expect_text=None):
    CASES.append((name, subjects, changelog, expect_fail, expect_text))


# The defect this gate exists for: a merged pull request with no entry. Two merges, so
# the newest-exemption cannot account for the missing one.
case(
    "a merged pull request with no reference fails",
    ["Add a thing (#10)", "Add another (#11)"],
    "# Changelog\n\n- nothing referenced here\n",
    True,
    "#10 merged but never referenced",
)
case(
    "the same history passes once the entry exists",
    ["Add a thing (#10)", "Add another (#11)"],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)

# The exemption, and its limit.
case(
    "the newest merged pull request may be unreferenced",
    ["Add a thing (#10)", "Add another (#11)"],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)
case(
    "the exemption covers exactly one, not two",
    ["A (#10)", "B (#11)", "C (#12)"],
    "# Changelog\n\n- Added a thing (#10).\n",
    True,
    "#11 merged but never referenced",
)

# The exemption is the highest number, not the latest merge, and pull requests do merge
# out of number order (#299 merged after #302). Here #11 merges after #12: exempting the
# latest merge instead would demand an entry for #12.
case(
    "the exemption follows the highest number, not the latest merge",
    ["A (#10)", "Merge pull request #12 from o/c", "Merge pull request #11 from o/b"],
    "# Changelog\n\n- A (#10). B (#11).\n",
    False,
)

# The mismeasurement that prompted the gate: a reference sharing a parenthesis with
# another must still count.
case(
    "a grouped reference counts, as in (#38, #41)",
    ["A (#38)", "B (#41)", "C (#42)"],
    "# Changelog\n\n- Both landed (#38, #41).\n",
    False,
)

# A number in the middle of a subject is not a merge suffix. The revert shape is the
# one with teeth: an unanchored pattern reads the quoted (#10) as a second merge, so it
# demands an entry for a pull request that merged long ago and may sit far from newest.
case(
    "a number mid-subject is not read as a merge",
    ["Mentions #99 in passing (#10)", "B (#11)"],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)
case(
    "a revert subject quoting an older merge does not re-open it",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    "# Changelog\n\n- Added a thing (#10). Reverted (#25).\n",
    False,
)
case(
    "the revert case discriminates: drop #10's entry and it must fail",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    "# Changelog\n\n- Reverted (#25).\n",
    True,
    "#10 merged but never referenced",
)
# The mutant this exists to kill: dropping the end anchor from MERGE_SUFFIX. `search`
# returns the FIRST match, so an unanchored pattern reads the quoted (#10) and silently
# never records the revert's own #25 as merged at all. The gate then cannot notice #25
# is unreferenced, and reports a pass over a real gap.
case(
    "a revert's own number is the merge, not the number it quotes",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    "# Changelog\n\n- Added a thing (#10). And later (#26).\n",
    True,
    "#25 merged but never referenced",
)

# From #299 this repository merged with merge commits, whose subject GitHub writes as
# `Merge pull request #N from <owner>/<branch>`, until the move to squash merges that
# Maintainer Prime's ruling of 2026-11-21 in DECISIONS.md sets out; main keeps both shapes after
# that move, so the merge-commit cases below still apply. A gate reading only the
# squash suffix read none of those subjects, so it checked such a pull request only when
# another commit happened to end in its `(#N)`, and it still reported a pass. Two merges,
# as above, so the newest-exemption cannot account for the missing one.
case(
    "a merge-commit pull request with no reference fails",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b"],
    "# Changelog\n\n- nothing referenced here\n",
    True,
    "#10 merged but never referenced",
)
case(
    "the same merge-commit history passes once the entry exists",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b"],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)

# Both shapes in one history, as on main: the squash suffix still counts after merge
# commits arrive, and a merge commit counts after squash merges.
case(
    "a squash pull request is still checked alongside merge commits",
    ["A (#10)", "B (#11)", "Merge pull request #12 from o/c"],
    "# Changelog\n\n- B (#11). C (#12).\n",
    True,
    "#10 merged but never referenced",
)
case(
    "a merge-commit pull request is checked alongside squash merges",
    ["A (#10)", "Merge pull request #11 from o/b", "Merge pull request #12 from o/c"],
    "# Changelog\n\n- A (#10). C (#12).\n",
    True,
    "#11 merged but never referenced",
)

# The merge-commit pattern is anchored at the start of the subject. The revert line is
# the one that tests the anchor: GitHub's revert of a merge commit quotes the prefix, so
# an unanchored search reads #4, which is not the newest, and demands an entry for it.
# The branch commit leading with its pull request number does not contain the prefix,
# so it does not exercise the anchor.
case(
    "a #N mid-subject is not read as a merge-commit pull request",
    [
        "Merge pull request #10 from o/a",
        "#11 r1 fix: mentions #3 in passing",
        'Revert "Merge pull request #4 from o/d"',
        "Merge pull request #11 from o/b",
    ],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)
# The merge-commit prefix wins over a suffix-shaped branch name, so the number read is
# the one GitHub wrote. Reading the suffix first records #3 and never records #11.
case(
    "a merge commit's own number wins over a suffix in its branch name",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b-(#3)", "Merge pull request #12 from o/c"],
    "# Changelog\n\n- A (#10). C (#12).\n",
    True,
    "#11 merged but never referenced",
)

# GitHub writes ` from ` after the number, and the pattern requires it. A subject that
# only starts like GitHub's, or another merge subject carrying a number, is not a merged
# pull request: dropping ` from ` reads #5, and reading any `Merge` subject with a
# number reads #5 and #6.
case(
    "only GitHub's merge-commit subject counts, not a subject that starts like it",
    ["Merge pull request #10 from o/a", "Merge pull request #5 was superseded",
     "Merge branch 'issue-#6' into o/b", "Merge pull request #11 from o/b"],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)

# Merging main into a branch writes a merge commit too, with no pull request in it, and
# main carries many of them. It must not count: it adds no number, and a history holding
# only such merges still fails closed rather than passing.
case(
    "merging main into a branch is not a merged pull request",
    [
        "Merge pull request #10 from o/a",
        "Merge remote-tracking branch 'origin/main' into o/b",
        "Merge pull request #11 from o/b",
    ],
    "# Changelog\n\n- Added a thing (#10).\n",
    False,
)
case(
    "a history of only branch merges fails rather than reporting a pass",
    ["plain commit", "Merge remote-tracking branch 'origin/main' into o/b"],
    "# Changelog\n\n- nothing\n",
    True,
    "no merged pull request was found",
)

# Fail closed rather than pass vacuously.
case(
    "a history with no merges fails rather than reporting a pass",
    ["plain commit", "another plain commit"],
    "# Changelog\n\n- nothing\n",
    True,
    "no merged pull request was found",
)


# Row 3.128, by Maintainer Prime's ruling of 2026-11-23, "Infer from history": every
# first-parent commit of main after the newest `Merge pull request #N from ` commit is
# squash-landed and must end in `(#N)`. Each case below builds main from its subjects and
# then runs its shape, which may move HEAD off main or return a clone, and the gate runs in
# the clone when there is one. Every one of them fails on the gate before that change: a
# case expecting failure because that gate passes over the commit or the missing ref, and a
# case expecting a pass because that gate never checks first-parent subjects, so the text it
# expects is absent. Each case expecting a pass has a partner of the same shape expecting
# failure, so the pair asserts that the check still runs in that shape, not only the note.
SHAPED = []


def shaped(name, subjects, shape, changelog, expect_fail, expect_text):
    """`expect_text` is one string, or a tuple of strings that must all be in the output."""
    SHAPED.append((name, subjects, shape, changelog, expect_fail, expect_text))


# Branch commits write their own file, so merging main into the branch cannot conflict.
BRANCH_FILE = "branch.txt"


def on_main(repo):
    """HEAD is main's tip, as on a scheduled run."""


def temporary_merge(repo):
    """CI's pull_request checkout: a two-parent merge of the branch into main, detached."""
    git(repo, "checkout", "-q", "-b", "o/d")
    commit(repo, "work in progress, no number yet", BRANCH_FILE)
    git(repo, "checkout", "-q", "--detach", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge 0123abc into 4567def", "o/d")


def branch_commit(repo):
    """A local run on a pull request's branch, one commit ahead of main."""
    git(repo, "checkout", "-q", "-b", "o/d")
    commit(repo, "work in progress, no number yet", BRANCH_FILE)


def main_merged_into_branch(subject):
    """A branch that merged main in after main gained `subject`."""
    def shape(repo):
        git(repo, "checkout", "-q", "-b", "o/d")
        commit(repo, "work in progress, no number yet", BRANCH_FILE)
        git(repo, "checkout", "-q", "main")
        commit(repo, subject)
        git(repo, "checkout", "-q", "o/d")
        git(repo, "merge", "-q", "--no-ff", "-m", "Merge branch 'main' into o/d", "main")
        commit(repo, "more work, still no number", BRANCH_FILE)
    return shape


def pull_request_clone(repo):
    """CI's pull_request checkout with fetch-depth 0, cloned from `repo` as its origin.

    The origin gains a branch and GitHub's refs/pull/1/merge, a two-parent merge of that
    branch into main. The clone fetches the origin's branches as refs/remotes/origin/* and
    that merge ref, then checks the merge out detached, as actions/checkout does, so it has
    no refs/heads/main and the gate has to take refs/remotes/origin/main.
    """
    temporary_merge(repo)
    git(repo, "update-ref", "refs/pull/1/merge", "HEAD")
    git(repo, "checkout", "-q", "main")
    clone = repo.parent / f"{repo.name}-clone"
    clone.mkdir()
    git(clone, "init", "-q")
    git(clone, "remote", "add", "origin", f"file://{repo}")
    git(clone, "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*",
        "+refs/pull/1/merge:refs/remotes/pull/1/merge")
    git(clone, "checkout", "-q", "--detach", "refs/remotes/pull/1/merge")
    return clone


def local_main_ahead(subject):
    """A clone of `repo` that has both refs/remotes/origin/main and refs/heads/main, where
    local main is one unpushed commit, `subject`, ahead of origin/main and HEAD is local
    main, as in a developer's clone after a local commit."""
    def shape(repo):
        clone = repo.parent / f"{repo.name}-clone"
        subprocess.run(
            ["git", "clone", "-q", f"file://{repo}", str(clone)],
            check=True, capture_output=True, text=True, timeout=60,
        )
        git(clone, "config", "user.email", "t@example.com")
        git(clone, "config", "user.name", "t")
        commit(clone, subject)
        return clone
    return shape


def no_main_ref(repo):
    """A repository whose branch is `trunk`, with no origin, so neither ref names main."""
    git(repo, "branch", "-q", "-m", "main", "trunk")


MERGED = "# Changelog\n\n- A (#10). B (#11). C (#12).\n"

shaped(
    "a squash commit without (#N) after the newest merge commit fails, naming it",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    on_main, MERGED, True,
    "its subject does not end in (#N): C landed without its number",
)
shaped(
    "a squash commit with (#N) after the newest merge commit passes",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    on_main, MERGED, False,
    "1 first-parent commit of refs/heads/main after 'Merge pull request #11 from o/b' ends in (#N)",
)
# A naive walk from HEAD would read CI's merge subject, which has no `(#N)`, and fail.
shaped(
    "a temporary merge commit at HEAD is skipped",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    temporary_merge, MERGED, False,
    "is a temporary merge commit not on refs/heads/main, skipped",
)
# Skipping HEAD must not skip main: a gate that checked nothing when HEAD is not on main
# would pass the case above.
shaped(
    "a bad squash subject on main fails under a temporary merge commit at HEAD",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    temporary_merge, MERGED, True,
    "its subject does not end in (#N): C landed without its number",
)
# A naive walk from HEAD would read the branch's own commit, which has no `(#N)`, and fail.
shaped(
    "a branch commit on top of main is skipped",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    branch_commit, MERGED, False,
    "is not on refs/heads/main, so commits not on it are skipped",
)
shaped(
    "a bad squash subject on main fails under a branch commit at HEAD",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    branch_commit, MERGED, True,
    "its subject does not end in (#N): C landed without its number",
)
# The walk is main's, not HEAD's: a branch that merged main in still has main's later
# commits checked, though HEAD's own first-parent walk never reaches them.
shaped(
    "main's commits are still checked on a branch that merged main in",
    ["A (#10)", "Merge pull request #11 from o/b"],
    main_merged_into_branch("C (#12)"), MERGED, False,
    "1 first-parent commit of refs/heads/main after 'Merge pull request #11 from o/b' ends in (#N)",
)
shaped(
    "a bad squash subject on main fails on a branch that merged main in",
    ["A (#10)", "Merge pull request #11 from o/b"],
    main_merged_into_branch("C landed without its number"), MERGED, True,
    "its subject does not end in (#N): C landed without its number",
)
# Behaviour before the boundary is unchanged: a commit at or before the newest merge
# commit need not end in (#N).
shaped(
    "a commit before the newest merge commit need not end in (#N)",
    ["an early commit with no number", "Merge pull request #11 from o/b", "C (#12)"],
    on_main, MERGED, False,
    "1 first-parent commit of refs/heads/main after 'Merge pull request #11 from o/b' ends in (#N)",
)

# The CI path. Every case above has refs/heads/main and no remote, so a gate that dropped
# refs/remotes/origin/main from the refs it tries passed them all. In CI's pull_request
# checkout only refs/remotes/origin/main names main, and the gate must check it.
shaped(
    "CI's pull_request checkout checks refs/remotes/origin/main and skips its merge",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    pull_request_clone, MERGED, False,
    ("1 first-parent commit of refs/remotes/origin/main after 'Merge pull request #11 from o/b' "
     "ends in (#N)",
     "is a temporary merge commit not on refs/remotes/origin/main, skipped"),
)
shaped(
    "a bad squash subject on refs/remotes/origin/main fails in CI's pull_request checkout",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    pull_request_clone, MERGED, True,
    ("FAIL  refs/remotes/origin/main: ",
     "its subject does not end in (#N): C landed without its number"),
)
# Both refs exist and differ, as in a developer's clone with an unpushed commit on local
# main: the gate must take refs/remotes/origin/main, the first of MAIN_REFS, so the unpushed
# commit is skipped. Every case above has only one of the two refs, so a gate that tried
# refs/heads/main first passed them all; here it would check the unpushed commit and fail.
shaped(
    "with both refs, refs/remotes/origin/main is checked and an unpushed local commit skipped",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    local_main_ahead("D committed locally without its number"), MERGED, False,
    ("1 first-parent commit of refs/remotes/origin/main after 'Merge pull request #11 from o/b' "
     "ends in (#N)",
     "is not on refs/remotes/origin/main, so commits not on it are skipped"),
)
# Its partner: the check still runs on refs/remotes/origin/main when local main is ahead, and
# the finding names that ref; a gate that tried refs/heads/main first names refs/heads/main.
shaped(
    "with both refs, a bad squash subject on refs/remotes/origin/main fails, naming that ref",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    local_main_ahead("D (#13)"), MERGED, True,
    ("FAIL  refs/remotes/origin/main: ",
     "its subject does not end in (#N): C landed without its number"),
)
# Fail closed: with neither ref the rule cannot be checked, so the gate exits 1 and says why
# rather than passing. Every subject is good, so that is the only reason it can fail.
shaped(
    "neither refs/remotes/origin/main nor refs/heads/main fails rather than passing",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    no_main_ref, MERGED, True,
    "neither refs/remotes/origin/main nor refs/heads/main names a commit, so the first-parent "
    "commits of main after its newest merge commit cannot be checked",
)


# Step 16: two namespaces split at the pinned commit F. Each case commits `legacy` subjects,
# pins F at their tip, commits `development` subjects after it, then runs its shape, if any.
NAMESPACED = []
# A shape returns TIP to pin F at main's tip after it runs, so its commits are legacy.
TIP = object()


def namespaced(name, legacy, development, changelog, expect_fail, texts, absent=(), shape=None):
    NAMESPACED.append((name, legacy, development, changelog, expect_fail, texts, absent, shape))


def log(legacy_bullets, development_bullets=None):
    """A changelog with a section dated before BOUNDARY_DAY and, when given, a later one."""
    text = "# Changelog\n\n"
    if development_bullets is not None:
        text += f"{DEVELOPMENT_HEADING}\n\n{development_bullets}\n\n"
    return text + f"{LEGACY_HEADING}\n\n{legacy_bullets}\n"


def side_branch(branch_subject, merge_subject, later):
    """main gains a two-parent merge of a branch whose own commit is `branch_subject`."""
    def shape(repo, boundary):
        git(repo, "checkout", "-q", "-b", "o/side")
        commit(repo, branch_subject, BRANCH_FILE)
        git(repo, "checkout", "-q", "main")
        git(repo, "merge", "-q", "--no-ff", "-m", merge_subject, "o/side")
        commit(repo, later)
    return shape


def behind_main(steps):
    """HEAD is detached `steps` first-parent commits behind main, as a release target is."""
    def shape(repo, boundary):
        git(repo, "checkout", "-q", "--detach", f"main~{steps}")
    return shape


def missing_boundary(repo, boundary):
    """F is pinned to a commit the history does not hold."""
    return "0" * 40


namespaced(
    "the same N in both namespaces is two merges: legacy #1 does not reference PR 1",
    ["A (#1)", "B (#2)"], ["C (PR 1)", "D (PR 2)"],
    log("- A (#1). B (#2).", "- D (PR 2)."), True,
    ("FAIL  CHANGELOG.md: PR 1 (a development merge",),
)
namespaced(
    "the same N in both namespaces passes once each is referenced in its own namespace",
    ["A (#1)", "B (#2)"], ["C (PR 1)", "D (PR 2)"],
    log("- A (#1). B (#2).", "- C (PR 1). D (PR 2)."), False,
    ("all 2 merged pull requests are referenced", "all 2 development merges after"),
    absent=("  warn  ",),
)
namespaced(
    "the same passing history fails once the changelog adds an impossible dated heading",
    ["A (#1)", "B (#2)"], ["C (PR 1)", "D (PR 2)"],
    log("- A (#1). B (#2).", "- C (PR 1). D (PR 2).") + "\n## 2026-13-45\n", True,
    ("not a calendar date",),
)
namespaced(
    "the passing history fails once the changelog adds a fenced block, naming both fence lines",
    ["A (#1)", "B (#2)"], ["C (PR 1)", "D (PR 2)"],
    log("- A (#1). B (#2).", "- C (PR 1). D (PR 2).\n\n```\n- E (PR 3).\n```"), True,
    ("CHANGELOG.md:7: this line starts with a code fence marker",
     "CHANGELOG.md:9: this line starts with a code fence marker"),
)
namespaced(
    "a development PR 1 does not reference legacy #1",
    ["A (#1)", "B (#2)"], ["C (PR 1)"],
    log("- B (#2).", "- C (PR 1)."), True,
    ("#1 merged but never referenced",),
)
namespaced(
    "an empty development namespace passes",
    ["A (#10)", "B (#11)"], [],
    log("- A (#10)."), False,
    ("no development merge after",),
)
namespaced(
    "a development branch commit is not a merge",
    ["A (#10)"], [],
    log("- A (#10).", "- Landed the side work (PR 8)."), False,
    ("all 2 development merges after", "PR 9 exempt as the newest"),
    shape=side_branch("Side work (PR 7)", "Land side work (PR 8)", "E (PR 9)"),
)
namespaced(
    "a legacy branch commit is not a merge either",
    ["A (#10)"], [],
    log("- A (#10). Side (#31)."), False,
    ("all 3 merged pull requests are referenced",),
    shape=lambda repo, boundary: (side_branch("Side (#30)", "Merge pull request #31 from o/side",
                                              "C (#32)")(repo, boundary), TIP)[1],
)
namespaced(
    "old PR 2 wording in a pre-boundary section does not reference development PR 2",
    ["A (#1)"], ["X (PR 2)", "Y (PR 3)"],
    log("- PR 2 of a fix wave (#1).", "- Y (PR 3)."), True,
    ("FAIL  CHANGELOG.md: PR 2 (a development merge",),
)
namespaced(
    "old PR 1 wording in a pre-boundary section does not satisfy development PR 1",
    ["A (#1)"], ["X (PR 1)", "Y (PR 2)"],
    log("- A (#1). PR 1 of the guide's fix wave.", "- Y (PR 2)."), True,
    ("FAIL  CHANGELOG.md: PR 1 (a development merge",),
)
namespaced(
    "a rewritten legacy bullet stays legacy: its PR N references legacy #N",
    ["A (#1)", "B (#2)"], ["Y (PR 2)"],
    log("- A (PR 1). B (PR 2).", "- Y (PR 2)."), False,
    ("all 2 merged pull requests are referenced", "all 1 development merges after"),
    absent=("FAIL", "warn"),
)
namespaced(
    "a rewritten legacy bullet stays legacy: its PR N never satisfies development PR N",
    ["A (#1)", "B (#2)"], ["X (PR 1)", "Y (PR 2)"],
    log("- A (PR 1). B (PR 2).", "- Y (PR 2)."), True,
    ("FAIL  CHANGELOG.md: PR 1 (a development merge",),
    absent=("#1 merged but never referenced",),
)
namespaced(
    "a (#N) subject after F counts as development and warns",
    ["A (#1)"], ["Old-style work (#1600)", "Y (PR 1)"],
    log("- A (#1).", "- Old-style work (PR 1600). Y (PR 1)."), False,
    ("warn  ", "numbers it as #1600, not with a (PR 1600) suffix",
     "all 2 development merges after"),
)
namespaced(
    "a (#N) subject after F referenced only as #1600 is unreferenced, since #N is legacy",
    ["A (#1)"], ["Old-style work (#1600)", "Y (PR 1)"],
    log("- A (#1). Old-style work (#1600).", "- Y (PR 1)."), True,
    ("FAIL  CHANGELOG.md: PR 1600 (a development merge",),
)
namespaced(
    "a (#N) merge after F, followed by a later merge, referenced only by another number fails",
    ["A (#1)"], ["Old-style work (#1600)", "Later work (PR 1)"],
    log("- A (#1).", "- Old-style work, recorded later (PR 1)."), True,
    ("FAIL  CHANGELOG.md: PR 1600 (a development merge",),
)
namespaced(
    "a subject with no number after F is a warning, never a failure",
    ["A (#1)"], ["landed without a number", "Y (PR 1)"],
    log("- A (#1).", "- Y (PR 1)."), False,
    ("warn  ", "its subject ends in no (PR N) suffix", "all 1 development merges after"),
)
namespaced(
    "a target two merges behind main passes on its own merges",
    ["A (#1)"], ["W (PR 1)", "X (PR 2)", "Y (PR 3)", "Z (PR 4)"],
    log("- A (#1).", "- W (PR 1)."), False,
    ("all 2 development merges after", "PR 2 exempt as the newest"),
    shape=behind_main(2),
)
namespaced(
    "the same changelog fails at main's tip, two merges later",
    ["A (#1)"], ["W (PR 1)", "X (PR 2)", "Y (PR 3)", "Z (PR 4)"],
    log("- A (#1).", "- W (PR 1)."), True,
    ("FAIL  CHANGELOG.md: PR 2 (a development merge", "FAIL  CHANGELOG.md: PR 3 (a development"),
)
namespaced(
    "F missing from the history fails on structure",
    ["A (#1)", "B (#2)"], [],
    log("- A (#1). B (#2)."), True,
    ("FAIL  the boundary commit 0000000000000000000000000000000000000000 is not a first-parent",),
    shape=missing_boundary,
)
namespaced(
    "a legacy squash subject without (#N) before F still fails",
    ["A (#1)", "Merge pull request #2 from o/b", "landed without its number"], ["Y (PR 1)"],
    log("- A (#1). B (#2).", "- Y (PR 1)."), True,
    ("its subject does not end in (#N): landed without its number",),
)
namespaced(
    "a #N in a later section is a legacy reference, never a development one",
    ["A (#1)"], ["X (PR 5)", "Y (PR 6)"],
    log("- A (#1).", "- X, see #5."), True,
    ("FAIL  CHANGELOG.md: PR 5 (a development merge", "writes #5, which reads as legacy #5"),
)
# The R3 warning (DECISIONS.md, the `PR N` writing ruling): the newest development merge is
# exempt, so the `(#7)` written where `PR 7` is due only shows as a warning.
namespaced(
    "a #N where the newest development PR N is due warns (R3), and the exit stays 0",
    ["A (#1)", "B (#7)"], ["X (PR 6)", "Y (PR 7)"],
    log("- A (#1). B (#7).", "- X (PR 6). Y (#7)."), False,
    ("warn  CHANGELOG.md `## 2026-11-01` writes #7", "a development reference writes PR 7 (R3)",
     "PR 7 exempt as the newest"),
)


def boundary_day_log(boundary_day_bullets, later_bullets=None):
    """A changelog with a legacy-dated section, a section dated BOUNDARY_DAY, and a later one."""
    text = "# Changelog\n\n"
    if later_bullets is not None:
        text += f"{DEVELOPMENT_HEADING}\n\n{later_bullets}\n\n"
    text += f"## {BOUNDARY_DAY}\n\n{boundary_day_bullets}\n\n"
    return text + f"{LEGACY_HEADING}\n\n- A (#1).\n"


# No boundary-date rule (Maintainer Prime's ruling of 2026-12-11 in DECISIONS.md): F and the
# development merges after it share one UTC day, and a `PR N` bullet in the section dated
# that day counts. The partner case drops the bullet, so it fails.
BOUNDARY_DAY_LEGACY = ["A (#1)", ("B (#2)", f"{BOUNDARY_DAY}T03:02:42Z")]
BOUNDARY_DAY_DEVELOPMENT = [("C (PR 1)", f"{BOUNDARY_DAY}T09:00:00Z"),
                            ("D (PR 2)", f"{BOUNDARY_DAY}T20:00:00Z")]
namespaced(
    "a PR N bullet in a section dated on the boundary day counts",
    BOUNDARY_DAY_LEGACY, BOUNDARY_DAY_DEVELOPMENT,
    boundary_day_log("- B (#2). C (PR 1)."), False,
    ("all 2 development merges after", "PR 2 exempt as the newest"),
    absent=("FAIL", "boundary-date"),
)
namespaced(
    "the same boundary-day history fails once that PR N bullet is gone",
    BOUNDARY_DAY_LEGACY, BOUNDARY_DAY_DEVELOPMENT,
    boundary_day_log("- B (#2)."), True,
    ("FAIL  CHANGELOG.md: PR 1 (a development merge",),
)
# On or after the boundary day a legacy pull request is written `legacy PR N`, which reads as
# legacy and never warns; a rewrite of a boundary-day legacy bullet writes it too.
namespaced(
    "a legacy PR N bullet on and after the boundary day counts as legacy, with no warning",
    ["A (#1)", "B (#2)", ("C (#3)", f"{BOUNDARY_DAY}T03:02:42Z")],
    [("D (PR 1)", f"{BOUNDARY_DAY}T09:00:00Z")],
    boundary_day_log("- C (legacy PR 3).", "- D (PR 1). A late note on legacy PR 2."), False,
    ("all 3 merged pull requests are referenced", "all 1 development merges after"),
    absent=("FAIL", "warn"),
)
namespaced(
    "a legacy PR N on the boundary day never satisfies development PR N",
    ["A (#1)", ("B (#2)", f"{BOUNDARY_DAY}T03:02:42Z")],
    [("C (PR 1)", f"{BOUNDARY_DAY}T09:00:00Z"), ("D (PR 2)", f"{BOUNDARY_DAY}T20:00:00Z")],
    boundary_day_log("- B (legacy PR 2). Reverts the legacy PR 1 change."), True,
    ("FAIL  CHANGELOG.md: PR 1 (a development merge",),
    absent=("#1 merged but never referenced",),
)
# A `#N` bullet in a section dated after the boundary day still references a legacy merge, and
# it is the R3 warning case.
namespaced(
    "a #N bullet in a section after the boundary day still counts as legacy, and warns",
    ["A (#1)", "B (#2)", ("C (#3)", f"{BOUNDARY_DAY}T03:02:42Z")],
    [("D (PR 1)", f"{BOUNDARY_DAY}T09:00:00Z")],
    boundary_day_log("- C (legacy PR 3).", "- D (PR 1). A late note on B (#2)."), False,
    ("all 3 merged pull requests are referenced", "all 1 development merges after",
     "warn  CHANGELOG.md `## 2026-11-01` writes #2", "a legacy reference writes legacy PR 2"),
    absent=("FAIL",),
)
# Round 7: the R3 warning fires on the branch that adds the `#N`, before its own merge.
namespaced(
    "a #N for a development pull request not yet merged warns on its own branch",
    ["A (#1)", "B (#3)"], ["X (PR 1)", "Y (PR 2)"],
    log("- A (#1). B (#3).", "- X (PR 1). Y (PR 2). Z (#3)."), False,
    ("warn  CHANGELOG.md `## 2026-11-01` writes #3", "a development reference writes PR 3 (R3)"),
    absent=("FAIL",),
)
namespaced(
    "the same history fails once that later #N bullet is gone",
    ["A (#1)", "B (#2)", ("C (#3)", f"{BOUNDARY_DAY}T03:02:42Z")],
    [("D (PR 1)", f"{BOUNDARY_DAY}T09:00:00Z")],
    boundary_day_log("- C (#3).", "- D (PR 1)."), True,
    ("FAIL  CHANGELOG.md: #2 merged but never referenced",),
)

# Plan section 3c's fixtures for the R3 pattern: each listed token matches or does not.
R3_MATCH = ("(#1412)", "see #12.", "before #1580 added", "[PR #450](https://example.invalid/450)")
R3_NO_MATCH = ("PKCS#8", "&#124;", "md#4-bound", "(#4-bound)", "x/#12", "${#5}")


def r3_cases():
    failures = []
    for text in R3_MATCH:
        if not ns.R3_REFERENCE.search(text):
            failures.append(f"the R3 pattern misses {text!r}")
    for text in R3_NO_MATCH:
        if ns.R3_REFERENCE.search(text):
            failures.append(f"the R3 pattern matches {text!r}")
    return failures


# The PR N writing rule by section date (DECISIONS.md): (date, text, references, R3 numbers).
# BOUNDARY_DAY-dated cases use the module's own BOUNDARY_DATE, passed explicitly.
READING = (
    ("2026-12-11", "Reverts the legacy PR 5 change.", {ns.legacy(5)}, []),
    ("2026-12-12", "Legacy PR 5 is reverted.", {ns.legacy(5)}, []),
    ("2026-12-11", "Fix (PR 5).", {ns.development(5)}, []),
    ("2026-12-12", "See #5.", {ns.legacy(5)}, [5]),
    ("2026-12-12", "Reverts the legacy PR 1602 change (PR 3).",
     {ns.legacy(1602), ns.development(3)}, []),
    ("2026-12-10", "#5, PR 6 and legacy PR 7.", {ns.legacy(5), ns.legacy(6), ns.legacy(7)}, []),
    # The strict forms: no leading zero, no decimal part, and "legacy" in any letter case.
    ("2026-12-12", "PR 07", set(), []),
    ("2026-12-12", "PR 7.5 fix", set(), []),
    ("2026-12-12", "LEGACY PR 7", {ns.legacy(7)}, []),
    ("2026-12-12", "Reverts legacy PR 07.", set(), []),
    ("2026-12-12", "Reverts legacy PR 7.5 here.", set(), []),
    ("2026-12-12", "Fixed in PR 7.", {ns.development(7)}, []),
    # "legacy" only as a whole word makes a legacy reference, and a `PR N` right after "legacy"
    # and a space as part of a longer word is no plain `PR N` either, so it references nothing.
    ("2026-12-12", "NONLEGACY PR 7 and pre-legacy PR 8.", set(), []),
    ("2026-12-10", "NONLEGACY PR 7 and pre-legacy PR 8.", set(), []),
    # A `#N` reads its ASCII digits only: `#٧` is nothing, and `#7٧` is legacy 7, not 77.
    ("2026-12-12", "See #٧.", set(), []),
    ("2026-12-12", "See #7٧.", {ns.legacy(7)}, []),
    # The ASCII `#N` forms read as before PR 17: unlike `PR N`, `#07` and `#7.5` are legacy 7.
    ("2026-12-12", "See #07 and #7.5.", {ns.legacy(7)}, [7, 7]),
    ("2026-12-10", "See #07 and #7.5.", {ns.legacy(7)}, []),
    # A section whose date is not a calendar date references nothing and gives no R3 token.
    ("2026-13-45", "Fix (PR 7), #8 and legacy PR 9.", set(), []),
)


def reading_cases():
    failures = []
    for date, text, want, r3 in READING:
        got = ns.section_references(date, text, "2026-12-11")
        if got != want:
            failures.append(f"{date} {text!r} reads {sorted(got)}, not {sorted(want)}")
        tokens = [n for _, n in ns.r3_tokens([f"## {date}", text], "2026-12-11")]
        if tokens != r3:
            failures.append(f"{date} {text!r} gives R3 tokens {tokens}, not {r3}")
    return failures


# The fence-line rule (FENCE LINES in tools/_pr_namespaces.py): (line, refused).
FENCE_LINES = (
    ("```", True),
    ("~~~", True),
    ("```python", True),
    ("   ~~~", True),
    ("    ```", True),
    ("\t~~~", True),
    ("- ```", True),
    ("  * ~~~", True),
    ("+\t```sh", True),
    ("```foo``` is inline code here, refused all the same", True),
    ("``", False),
    ("~~", False),
    ("-```", False),
    ("- Uses ``` later in the line.", False),
    ("Text ~~~", False),
    # No other container is modelled: ordered-list and blockquote fences are not refused.
    ("1. ```", False),
    ("> ```", False),
    ("> ~~~", False),
)


def fence_cases():
    """Each FENCE_LINES line is refused or accepted as listed, and an opening and a closing fence
    line are each named once, by line number."""
    failures = []
    for line, refused in FENCE_LINES:
        got = [n for n, _ in ns.heading_problems(["## 2026-12-12", line])]
        if got != ([2] if refused else []):
            failures.append(f"fence line {line!r} gives problems on lines {got}, not "
                            f"{'[2]' if refused else '[]'}")
    got = [n for n, _ in ns.heading_problems(["## 2026-12-12", "~~~", "- Fix (PR 7).", "~~~"])]
    if got != [2, 4]:
        failures.append(f"a tilde fence block gives problems on lines {got}, not [2, 4]")
    return failures


def run_namespaced(tmp, i, case_):
    name, legacy, development, changelog, expect_fail, texts, absent, shape = case_
    repo = build(Path(tmp) / f"ns{i}", legacy, changelog)
    boundary = git(repo, "rev-parse", "HEAD")
    pin(repo, boundary)
    for subject in development:
        commit(repo, subject)
    if shape is not None:
        moved = shape(repo, boundary)
        if moved is TIP:
            boundary = main_tip(repo)
        elif moved:
            boundary = moved
    code, out = run_gate(repo, boundary)
    problems = []
    if (code != 0) != expect_fail:
        problems.append(f"expected {'failure' if expect_fail else 'pass'}, got exit {code}")
    problems += [f"expected text {t!r} not in output" for t in texts if t not in out]
    problems += [f"unexpected text {t!r} in output" for t in absent if t in out]
    return [f"{name}: {p}\n        output: {out.strip()[:400]}" for p in problems[:1]]


def fed_git_failure(stderr, inside=False):
    """(exit, output) of the gate's main(), run in this process with every git it starts answering
    exit 128 and the bytes `stderr`, as git does when it refuses or cannot read a repository. With
    `inside`, `git rev-parse --is-inside-work-tree` instead answers `true`, so the failure reaches
    the gate's run()."""
    def failing(args, **kwargs):
        if inside and args[-1] == "--is-inside-work-tree":
            return subprocess.CompletedProcess(args, 0, b"true\n", b"")
        return subprocess.CompletedProcess(args, 128, b"", stderr)
    out = io.StringIO()
    with unittest.mock.patch.object(gate.subprocess, "run", failing), \
            contextlib.redirect_stdout(out):
        # An explicit empty list: with no argument main() would read this test runner's own
        # sys.argv[1:], and any argument given to it would send these cases down the usage path.
        code = gate.main([])
    return code, out.getvalue()


# The --require-pr N mode: (name, changelog, arguments, exit, texts, absent). The changelog is
# text, raw bytes, or None for no CHANGELOG.md at all. A case passes when the gate exits as
# expected and prints exactly one line, on stdout, holding every text and none of the absent ones,
# with nothing on stderr. That the mode reads no git history is shown by NO_HISTORY below.
# NUMBERED references PR 0, 1, 7, 8 and 10 as development, so a lenient parser that accepted 0,
# 01, 1.0, 1_0, +7, a trailing newline or a non-ASCII 7 would exit 0, and one that ignored the flag
# name would exit 0 on PR 7. One that accepted -7 would exit 1, and one that handed int() a missing
# or over-long N would crash; each of these is refused with exit 2 and one usage line instead.
NUMBERED = f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Things (PR 0, PR 1, PR 7, PR 8, PR 10).\n"
NO_DEVELOPMENT = "has no development reference PR 7"
LEGACY_CONTEXT = "with N = 7, which this mode reads as legacy and never counts"
REQUIRED = (
    ("PR N on or after the boundary date passes",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (PR 7).\n\n{LEGACY_HEADING}\n\n- Old (#7).\n",
     ["--require-pr", "7"], 0, ("references PR 7",), ()),
    ("PR N under the boundary day's own heading passes",
     f"# Changelog\n\n## {BOUNDARY_DAY}\n\n- Fix (PR 7).\n", ["--require-pr", "7"], 0,
     ("references PR 7",), ()),
    ("only #N on or after the boundary date fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (#7).\n", ["--require-pr", "7"], 1,
     (NO_DEVELOPMENT, LEGACY_CONTEXT), ()),
    ("only legacy PR N on or after the boundary date fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Reverts the legacy PR 7 change.\n",
     ["--require-pr", "7"], 1, (NO_DEVELOPMENT, LEGACY_CONTEXT), ()),
    ("only Legacy PR N, capital L, on or after the boundary date fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Legacy PR 7 is reverted.\n",
     ["--require-pr", "7"], 1, (NO_DEVELOPMENT, LEGACY_CONTEXT), ()),
    ("PR N only in an earlier-dated section fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Other (PR 8).\n\n{LEGACY_HEADING}\n\n"
     "- Fix (PR 7).\n", ["--require-pr", "7"], 1, (NO_DEVELOPMENT, LEGACY_CONTEXT), ()),
    # Round 1 LOW 1: an unrelated old #7 is context, never named as the cause of the failure.
    # Round 2 NEW-1: nor is it called a pull request, or a different one; REQUIRED_EXACT pins it.
    ("an unrelated old #N is not given as the cause when PR N was never written",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Other (PR 8).\n\n{LEGACY_HEADING}\n\n"
     "- Old fix (#7).\n", ["--require-pr", "7"], 1, (NO_DEVELOPMENT, LEGACY_CONTEXT),
     ("only as a legacy", "pull request", "different")),
    ("a missing reference fails, and PR 17 or PR 70 is not PR 7",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Others (PR 17, PR 70, PR 8).\n",
     ["--require-pr", "7"], 1, (NO_DEVELOPMENT,), ("legacy",)),
    ("PR N before the first dated heading is no reference",
     f"# Changelog\n\nPR 7 is coming.\n\n{DEVELOPMENT_HEADING}\n\n- Other (PR 8).\n",
     ["--require-pr", "7"], 1, (NO_DEVELOPMENT,), ("legacy",)),
    ("a missing CHANGELOG.md fails", None, ["--require-pr", "7"], 1,
     ("CHANGELOG.md cannot be read, so PR 7 cannot be checked",), ()),
    # It references PR 7, so a reader that replaced the bad byte would pass it.
    ("a CHANGELOG.md that is not UTF-8 fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (PR 7) \xff.\n".encode("latin-1"),
     ["--require-pr", "7"], 1, ("CHANGELOG.md cannot be read, so PR 7 cannot be checked",), ()),
    ("N 0 exits 2", NUMBERED, ["--require-pr", "0"], 2, ("usage",), ()),
    ("N 01 exits 2", NUMBERED, ["--require-pr", "01"], 2, ("usage",), ()),
    ("N 1.0 exits 2", NUMBERED, ["--require-pr", "1.0"], 2, ("usage",), ()),
    ("N 1_0 exits 2", NUMBERED, ["--require-pr", "1_0"], 2, ("usage",), ()),
    ("N -7 exits 2", NUMBERED, ["--require-pr", "-7"], 2, ("usage",), ()),
    # Longer than int()'s default limit of 4300 digits, so int() alone would raise ValueError.
    ("an N too long for int() exits 2", NUMBERED, ["--require-pr", "1" + "0" * 5000], 2,
     ("usage",), ()),
    ("a non-ASCII digit exits 2", NUMBERED, ["--require-pr", "٧"], 2, ("usage",), ()),
    ("a fullwidth digit exits 2", NUMBERED, ["--require-pr", "７"], 2, ("usage",), ()),
    ("+7 exits 2", NUMBERED, ["--require-pr", "+7"], 2, ("usage",), ()),
    ("a trailing newline exits 2", NUMBERED, ["--require-pr", "7\n"], 2, ("usage",), ()),
    ("an extra argument exits 2", NUMBERED, ["--require-pr", "7", "8"], 2, ("usage",), ()),
    ("a missing N exits 2", NUMBERED, ["--require-pr"], 2, ("usage",), ()),
    ("--require-pr=7 exits 2", NUMBERED, ["--require-pr=7"], 2, ("usage",), ()),
    ("an unknown flag --required-pr exits 2", NUMBERED, ["--required-pr", "7"], 2, ("usage",), ()),
    ("a differently cased flag exits 2", NUMBERED, ["--Require-PR", "7"], 2, ("usage",), ()),
    ("a short flag -r exits 2", NUMBERED, ["-r", "7"], 2, ("usage",), ()),
    ("--help exits 2", NUMBERED, ["--help"], 2, ("usage",), ()),
    # Pins only: these pass today, and fail if someone loosened REQUIRED_NUMBER with .strip().
    ("an empty N exits 2", NUMBERED, ["--require-pr", ""], 2, ("usage",), ()),
    ("a space before N exits 2", NUMBERED, ["--require-pr", " 7"], 2, ("usage",), ()),
    ("a space after N exits 2", NUMBERED, ["--require-pr", "7 "], 2, ("usage",), ()),
    ("a tab before N exits 2", NUMBERED, ["--require-pr", "\t7"], 2, ("usage",), ()),
    ("the usage line says integer", NUMBERED, ["--require-pr", "x"], 2,
     ("a positive decimal integer",), ("decimal number",)),
    # Refused headings fail in this mode too, and the loose forms reference nothing.
    ("an impossible dated heading fails",
     "# Changelog\n\n## 2026-13-45\n\n- Fix (PR 7).\n", ["--require-pr", "7"], 1,
     ("CHANGELOG.md:3: `## 2026-13-45` is not a calendar date", "(1 refused line in all)"), ()),
    ("a fenced block fails, naming its opening line and counting both fence lines",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n```\n- Fix (PR 7).\n```\n", ["--require-pr", "7"],
     1, ("CHANGELOG.md:5: this line starts with a code fence marker", "(2 refused lines in all)"),
     ("CHANGELOG.md:7", "references PR 7")),
    ("an indented tilde fence in a bullet fails",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Example:\n\n    ~~~\n    - Fix (PR 7).\n    ~~~\n",
     ["--require-pr", "7"], 1, ("CHANGELOG.md:7: this line starts with a code fence marker",
                                "(2 refused lines in all)"), ()),
    ("PR 07 is no reference",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (PR 07).\n", ["--require-pr", "7"], 1,
     (NO_DEVELOPMENT,), ()),
    ("PR 7.5 is no reference",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (PR 7.5).\n", ["--require-pr", "7"], 1,
     (NO_DEVELOPMENT,), ()),
    ("LEGACY PR N in capitals reads as legacy",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Reverts LEGACY PR 7.\n", ["--require-pr", "7"], 1,
     (NO_DEVELOPMENT, LEGACY_CONTEXT), ()),
    ("a non-ASCII #N is no legacy reference",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- See #٧.\n", ["--require-pr", "7"], 1,
     (NO_DEVELOPMENT,), (LEGACY_CONTEXT,)),
)
WORD = {0: "  ok    ", 1: "  FAIL  ", 2: "  FAIL  "}


def required_install(plain, changelog):
    """install() the gate in plain, then give it `changelog`: text, raw bytes, or None for none."""
    install(plain, "")
    if changelog is None:
        (plain / "CHANGELOG.md").unlink()
    elif isinstance(changelog, bytes):
        (plain / "CHANGELOG.md").write_bytes(changelog)
    else:
        (plain / "CHANGELOG.md").write_text(changelog, encoding="utf-8")


def required_run(plain, args, env=None):
    """The finished `check_changelog_prs.py args` process for plain's copy of the gate."""
    return subprocess.run([sys.executable, "-I", "-B", str(plain / "tools" / GATE.name), *args],
                          cwd=plain, capture_output=True, text=True, timeout=60, env=env)


def one_line(r, want, texts, absent=()):
    """A problem with process r's result, or None: it must exit `want` and print exactly one line,
    on stdout, holding every text and no absent one, and nothing at all on stderr."""
    lines = r.stdout.splitlines()
    if (r.returncode != want or len(lines) != 1 or not lines[0].startswith(WORD[want])
            or r.stderr or any(t not in r.stdout for t in texts)
            or any(t in r.stdout for t in absent)):
        return (f"expected exit {want} with one stdout line holding {list(texts)!r} and none of "
                f"{list(absent)!r}, and no stderr; got exit {r.returncode}, stdout "
                f"{r.stdout.strip()[:300]!r}, stderr {r.stderr.strip()[:200]!r}")
    return None


def required_cases(tmp):
    """Run each REQUIRED case on its own copy of the gate."""
    failures = []
    for i, (name, changelog, args, want, texts, absent) in enumerate(REQUIRED):
        plain = Path(tmp) / f"required{i}"
        required_install(plain, changelog)
        problem = one_line(required_run(plain, args), want, texts, absent)
        if problem:
            failures.append(f"--require-pr: {name}: {problem}")
    return failures


# Round 2 NEW-1 and NEW-2: the FAIL line asserts nothing that can be false. `#N` also matches an
# HTML entity and a page anchor, which are no pull request, and a `legacy PR N` in a later section
# is visible text, so the line must not say there is no PR N there. Each case is (name,
# changelog, the exact stdout); the case passes on exit 1, that stdout and nothing on stderr.
FAIL_7 = (f"  FAIL  CHANGELOG.md has no development reference PR 7: this mode finds no plain PR 7 "
          f"under a heading dated on or after {BOUNDARY_DAY}; write PR 7 there")
NOTE_7 = (f" (the changelog also has #N, legacy PR N or PR N dated before {BOUNDARY_DAY}, "
          "with N = 7, which this mode reads as legacy and never counts)")
REQUIRED_EXACT = (
    ("an &#N; HTML entity is noted only as text read as legacy",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Escapes the bell character as &#7; (PR 8).\n",
     f"{FAIL_7}{NOTE_7}\n"),
    ("a guide.md#N page anchor is noted only as text read as legacy",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Links to guide.md#7 from the index (PR 8).\n",
     f"{FAIL_7}{NOTE_7}\n"),
    ("legacy PR N in a later section is not denied, only noted as read as legacy",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Reverts the legacy PR 7 change (PR 8).\n\n"
     f"{LEGACY_HEADING}\n\n- Old (#1).\n",
     f"{FAIL_7}{NOTE_7}\n"),
    ("an R3 #N in a later section, perhaps meant as PR N, is noted only as read as legacy",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (#7).\n", f"{FAIL_7}{NOTE_7}\n"),
    ("no text read as legacy 7 gives the line with no note",
     f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Others (PR 17, PR 70, PR 8, #70).\n",
     f"{FAIL_7}\n"),
)


def required_exact_cases(tmp):
    """Run each REQUIRED_EXACT case on its own copy of the gate with `--require-pr 7`."""
    failures = []
    for i, (name, changelog, want) in enumerate(REQUIRED_EXACT):
        plain = Path(tmp) / f"required-exact{i}"
        required_install(plain, changelog)
        r = required_run(plain, ["--require-pr", "7"])
        if r.returncode != 1 or r.stdout != want or r.stderr:
            failures.append(f"--require-pr: {name}: expected exit 1, stdout {want!r} and no "
                            f"stderr; got exit {r.returncode}, stdout {r.stdout[:400]!r}, "
                            f"stderr {r.stderr.strip()[:200]!r}")
    return failures


# CI runs the --require-pr mode for every pull request (the orchestrator decision of 2026-12-12 in
# DECISIONS.md, awaiting Maintainer Prime's review), whatever its base branch, in this step of the
# `gates` job of the real .github/workflows/checks.yml. The number reaches the shell
# only through PR_NUMBER, so the run line holds no ${{ }} expression, and the `if:` skips the step
# only on schedule and workflow_dispatch runs, which have no pull request.
WORKFLOW = GATE.parent.parent / ".github" / "workflows" / "checks.yml"
REQUIRE_STEP = (
    "      - name: Require this pull request's own CHANGELOG.md entry\n"
    "        if: github.event_name == 'pull_request'\n"
    "        env:\n"
    "          PR_NUMBER: ${{ github.event.pull_request.number }}\n"
    '        run: python3 -I -B tools/check_changelog_prs.py --require-pr "$PR_NUMBER"\n'
)
CHECKOUT_STEP = "      - uses: actions/checkout@"
PYTHON_STEP = "      - name: Assert the pinned Python is the one on PATH\n"
SUITE_STEP = "      - name: Run the gate suite\n"
# A key line that adds a condition to a step, quoted or not.
IF_KEY = re.compile(r"""(?:- )?["']?if["']?\s*:""")


GATES_JOB = "  gates:"
# The gates job's own condition: it skips a draft pull request and nothing else.
GATES_IF = "    if: github.event_name != 'pull_request' || github.event.pull_request.draft == false"


def is_code(line):
    """Whether `line` is neither blank nor a YAML comment."""
    stripped = line.lstrip(" ")
    return bool(stripped) and not stripped.startswith("#")


def indent(line):
    return len(line) - len(line.lstrip(" "))


def gates_job(text):
    """The `gates` job of workflow text `text`, as (header, steps), or None when it has no such job
    with a `steps:` key. `header` is every job line outside `steps:`, both before it and after the
    steps block ends at a line outside a comment at indent 4 or less, so a job key placed after the
    steps is still read. Lines nested under a later job key, such as `services:` or `env:`, are
    kept in `header` too, but workflow_problems() reads job keys only at indent 4, so they are not
    read as the job's own keys. `steps` is a list of steps, each the list of its lines, starting
    with its `      - ` line. A step runs up to the next step or the end of the steps block, so a
    comment, at any indent, never ends a step: YAML ignores comments, and a key after one still
    belongs to the step."""
    lines = text.splitlines()
    if GATES_JOB not in lines:
        return None
    job = []
    for line in lines[lines.index(GATES_JOB) + 1:]:
        if is_code(line) and indent(line) <= 2:
            break
        job.append(line)
    if "    steps:" not in job:
        return None
    at = job.index("    steps:")
    steps = []
    after = []
    for line in job[at + 1:]:
        if after or (is_code(line) and indent(line) <= 4):
            after.append(line)
        elif line.startswith("      - "):
            steps.append([line])
        elif steps:
            steps[-1].append(line)
    return job[:at] + after, steps


def first_step(steps, want):
    """The index of the first step whose first line starts with `want`, or None."""
    return next((k for k, step in enumerate(steps) if step[0].startswith(want)), None)


def workflow_problems(text):
    """What is wrong with the --require-pr step in workflow text `text`, as a list of strings.

    The step must appear once, exactly as REQUIRE_STEP, as a step of the `gates` job, after that
    job's actions/checkout and pinned-Python assertion steps and before its gate suite's step. Every
    line of the step outside a comment is checked: none may hold continue-on-error or an `if:` other
    than REQUIRE_STEP's event check, and the step may hold no line outside a comment beyond
    REQUIRE_STEP's. The job's own keys, its lines outside `steps:` at exactly indent 4, before it
    and after the steps block, must hold GATES_IF as their only `if:` and no continue-on-error; a
    line nested under another job key is not read. The step's run line must be the only line
    outside a comment that names --require-pr."""
    if text.count(REQUIRE_STEP) != 1:
        return ["checks.yml does not hold the --require-pr step exactly once, as REQUIRE_STEP"]
    parsed = gates_job(text)
    if parsed is None:
        return ["checks.yml has no gates job with steps"]
    header, steps = parsed
    header_code = [line for line in header if is_code(line) and indent(line) == 4]
    if any("continue-on-error" in line for line in header_code):
        return ["the gates job carries continue-on-error"]
    job_ifs = [line for line in header_code if IF_KEY.match(line.lstrip(" "))]
    if job_ifs != [GATES_IF]:
        return [f"the gates job's if: lines are {job_ifs!r}, not only {GATES_IF!r}"]
    required = REQUIRE_STEP.splitlines()
    here = first_step(steps, required[0])
    if here is None:
        return ["the --require-pr step is not a step of the gates job"]
    code = [line for line in steps[here] if is_code(line)]
    extra = code[len(required):]
    if any("continue-on-error" in line for line in extra):
        return [f"the --require-pr step carries continue-on-error in {extra!r}"]
    if any(IF_KEY.match(line.lstrip(" ")) for line in extra):
        return [f"the --require-pr step carries another if: in {extra!r}"]
    if code[:len(required)] != required or extra:
        return [f"the --require-pr step goes on past REQUIRE_STEP with {extra!r}, not a comment or "
                f"a new step"]
    checkout = first_step(steps, CHECKOUT_STEP)
    if checkout is None or checkout > here:
        return ["the --require-pr step does not come after actions/checkout"]
    python = first_step(steps, PYTHON_STEP.rstrip("\n"))
    if python is None or python > here:
        return ["the --require-pr step does not come after the pinned-Python assertion"]
    suite = first_step(steps, SUITE_STEP.rstrip("\n"))
    if suite is None or suite < here:
        return ["the --require-pr step does not come before the gate suite's step"]
    calls = [line for line in text.splitlines()
             if "--require-pr" in line and not line.lstrip(" ").startswith("#")]
    if calls != [REQUIRE_STEP.splitlines()[-1]]:
        return [f"lines outside comments naming --require-pr are {calls!r}, not the step's run line"]
    return []


def at_gates_end(text, extra):
    """`text` with `extra` inserted where the gates job ends: before the first line outside a
    comment at indent 2 or less after GATES_JOB, or at the end of the text. So a mutation lands
    after the gates job's steps whether or not another job follows it."""
    lines = text.splitlines(keepends=True)
    start = next((k for k, line in enumerate(lines) if line.rstrip("\n") == GATES_JOB), None)
    if start is None:
        return text
    end = next((k for k in range(start + 1, len(lines))
                if is_code(lines[k].rstrip("\n")) and indent(lines[k]) <= 2), len(lines))
    return "".join(lines[:end]) + extra + "".join(lines[end:])


RUN_LINE = REQUIRE_STEP.splitlines()[-1] + "\n"
IF_LINE = REQUIRE_STEP.splitlines()[1] + "\n"
# Each mutation of the real workflow text, and a text the problem must hold.
WORKFLOW_MUTATIONS = (
    ("the number interpolated into the run line",
     lambda t: t.replace(RUN_LINE, "        run: python3 -I -B tools/check_changelog_prs.py "
                         "--require-pr ${{ github.event.pull_request.number }}\n"), "REQUIRE_STEP"),
    ("no if: condition, so a scheduled run has no number",
     lambda t: t.replace(IF_LINE, ""), "REQUIRE_STEP"),
    ("a base-branch condition, so a retargeted pull request can skip the step",
     lambda t: t.replace(IF_LINE, IF_LINE[:-1] + " && github.event.pull_request.base.ref == "
                                  "'main'\n"), "REQUIRE_STEP"),
    ("continue-on-error added after the run line",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "        continue-on-error: true\n"),
     "continue-on-error"),
    ("another key added after the run line",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "        timeout-minutes: 1\n"),
     "not a comment or a new step"),
    ("continue-on-error added after a comment line in the step",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "        # note\n        continue-on-error: true\n"),
     "continue-on-error"),
    ("a second if: added after a comment line in the step",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "        # note\n        if: false\n"),
     "another if:"),
    ("a quoted if: added after a blank line in the step",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "\n        'if': false\n"), "another if:"),
    ("the step removed", lambda t: t.replace(REQUIRE_STEP, ""), "REQUIRE_STEP"),
    ("the step moved before actions/checkout",
     lambda t: t.replace(REQUIRE_STEP, "").replace(CHECKOUT_STEP, REQUIRE_STEP + CHECKOUT_STEP, 1),
     "after actions/checkout"),
    ("the step moved before the pinned-Python assertion",
     lambda t: t.replace(REQUIRE_STEP, "").replace(PYTHON_STEP, REQUIRE_STEP + PYTHON_STEP, 1),
     "after the pinned-Python assertion"),
    ("the step moved after the gate suite",
     lambda t: t.replace(REQUIRE_STEP, "") + REQUIRE_STEP, "before the gate suite"),
    ("the step moved into another job before gates, with its own checkout and Python steps",
     lambda t: t.replace(REQUIRE_STEP, "").replace(
         GATES_JOB + "\n", "  other:\n    runs-on: ubuntu-latest\n    steps:\n"
         + CHECKOUT_STEP + "11d5960a326750d5838078e36cf38b85af677262\n" + PYTHON_STEP
         + "        run: python3 --version\n" + REQUIRE_STEP + "      - run: true\n" + GATES_JOB
         + "\n", 1),
     "not a step of the gates job"),
    ("the step moved before the gates job's checkout, with both anchors in an earlier job",
     lambda t: t.replace(REQUIRE_STEP, "").replace(CHECKOUT_STEP, REQUIRE_STEP + CHECKOUT_STEP, 1)
     .replace(GATES_JOB + "\n", "  other:\n    runs-on: ubuntu-latest\n    steps:\n"
              + CHECKOUT_STEP + "11d5960a326750d5838078e36cf38b85af677262\n" + PYTHON_STEP
              + "        run: python3 --version\n" + GATES_JOB + "\n", 1),
     "after actions/checkout"),
    ("continue-on-error added after a comment at the step's own indent",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "      # note\n        continue-on-error: true\n"),
     "continue-on-error"),
    ("another key added after a comment at the step's own indent",
     lambda t: t.replace(RUN_LINE, RUN_LINE + "      # note\n        shell: sh\n"),
     "not a comment or a new step"),
    ("continue-on-error added to the gates job",
     lambda t: t.replace(GATES_IF + "\n", GATES_IF + "\n    continue-on-error: true\n", 1),
     "the gates job carries continue-on-error"),
    ("the gates job's if: also skipping ready pull requests",
     lambda t: t.replace(GATES_IF + "\n", "    if: github.event_name != 'pull_request'\n", 1),
     "the gates job's if:"),
    ("continue-on-error added at the gates job's level after its steps",
     lambda t: at_gates_end(t, "    continue-on-error: true\n"),
     "the gates job carries continue-on-error"),
    ("an if: added at the gates job's level after its steps",
     lambda t: at_gates_end(t, "    if: always()\n"), "the gates job's if:"),
    ("an if: added after the gates job's steps, with another job after gates",
     lambda t: at_gates_end(t, "    if: always()\n") + "  later:\n    runs-on: ubuntu-latest\n"
     "    steps:\n      - run: true\n", "the gates job's if:"),
    ("a second call with an interpolated number",
     lambda t: t + "      - run: python3 tools/check_changelog_prs.py --require-pr "
                   "${{ github.event.number }}\n", "not the step's run line"),
)


# The widest comment line checks.yml may hold, the width its comments are wrapped to.
COMMENT_WIDTH = 100


INLINE_COMMENT = re.compile(r"[ \t]#")


def long_comments(text):
    """The one-based numbers of the lines of `text` that hold a comment, as a whole line after
    spaces or tabs or after a space or tab and `#` anywhere on a line, and are wider than
    COMMENT_WIDTH. Quote marks are not read: in a plain YAML value they are ordinary characters
    and a space and `#` still starts a comment, and a `#` inside a quoted YAML value is counted
    too, so the check errs toward reporting a line."""
    return [k for k, line in enumerate(text.splitlines(), 1)
            if (line.lstrip(" \t").startswith("#") or INLINE_COMMENT.search(line))
            and len(line) > COMMENT_WIDTH]


# A later job whose own if: and continue-on-error must not be read as the gates job's.
LATER_JOB = ("  later:\n    runs-on: ubuntu-latest\n    if: always()\n    continue-on-error: true\n"
             "    steps:\n      - run: true\n")
# Comment lines one wider than COMMENT_WIDTH allows, each of which long_comments() must find.
WIDE_COMMENTS = tuple(prefix + "x" * (COMMENT_WIDTH + 1 - len(prefix))
                      for prefix in ("      # ", "\t# ", "      - run: true  # ",
                                     "      - run: true\t# "))
# A comment line exactly COMMENT_WIDTH wide, which long_comments() must not find.
EXACT_COMMENT = "      # " + "x" * (COMMENT_WIDTH - len("      # "))
# A long line whose plain YAML value holds ` #` between quote marks. YAML reads that ` #` as a
# comment, as PyYAML does (`run: echo "a #b" x` gives `echo "a`), so long_comments() must find it.
QUOTED_HASH = '      - run: echo "a #b" ' + "x" * COMMENT_WIDTH
# The limit itself, as literal widths that do not follow COMMENT_WIDTH: a 101-character comment
# must be found and a 100-character one must not, so a COMMENT_WIDTH other than 100 fails.
PINNED_WIDE = "      # " + "x" * 93
PINNED_FIT = "      # " + "x" * 92
# A later job key of the gates job, after its steps, whose nested lines hold continue-on-error;
# they are no job key of gates, so workflow_problems() must not read them as its own.
NESTED_KEYS = ("    services:\n      probe:\n        image: busybox\n        env:\n"
               "          continue-on-error: \"true\"\n")
# The checks workflow_cases() makes besides WIDE_COMMENTS and WORKFLOW_MUTATIONS: the real file,
# its comment widths, the later job, EXACT_COMMENT, QUOTED_HASH, NESTED_KEYS and the two PINNED_
# lines.
WORKFLOW_FIXED_CHECKS = 8


def workflow_cases():
    """The real checks.yml passes workflow_problems(), each mutation of it fails there, no
    comment line of it is wider than COMMENT_WIDTH, a wider comment would be found, and the keys
    of a job after gates are not read as the gates job's."""
    try:
        text = WORKFLOW.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read {WORKFLOW}: {exc}"]
    failures = [f"the real checks.yml: {p}" for p in workflow_problems(text)]
    if long_comments(text):
        failures.append(f"checks.yml comment lines over {COMMENT_WIDTH} characters: "
                        f"{long_comments(text)!r}")
    if workflow_problems(text + LATER_JOB):
        failures.append(f"a later job's if: and continue-on-error are read as the gates job's: "
                        f"{workflow_problems(text + LATER_JOB)!r}")
    added = len(text.splitlines()) + 1
    for wide in WIDE_COMMENTS:
        if len(wide) != COMMENT_WIDTH + 1 or long_comments(text + wide + "\n") != [added]:
            failures.append(f"a comment line one wider than {COMMENT_WIDTH} ({len(wide)} "
                            f"characters) is not found: {wide!r}")
    if len(EXACT_COMMENT) != COMMENT_WIDTH or long_comments(text + EXACT_COMMENT + "\n"):
        failures.append(f"a comment line exactly {COMMENT_WIDTH} wide is reported: "
                        f"{EXACT_COMMENT!r}")
    if added not in long_comments(text + QUOTED_HASH + "\n"):
        failures.append(f"a ` #` between quote marks in a plain value is not read as a comment: "
                        f"{QUOTED_HASH!r}")
    if len(PINNED_WIDE) != 101 or long_comments(text + PINNED_WIDE + "\n") != [added]:
        failures.append(f"a 101-character comment line is not found: {PINNED_WIDE!r}")
    if len(PINNED_FIT) != 100 or long_comments(text + PINNED_FIT + "\n"):
        failures.append(f"a 100-character comment line is reported: {PINNED_FIT!r}")
    if workflow_problems(at_gates_end(text, NESTED_KEYS)):
        failures.append(f"a nested line under a later key of the gates job is read as the job's "
                        f"own key: {workflow_problems(at_gates_end(text, NESTED_KEYS))!r}")
    for name, mutate, want in WORKFLOW_MUTATIONS:
        mutated = mutate(text)
        problems = workflow_problems(mutated)
        if mutated == text or not any(want in p for p in problems):
            failures.append(f"checks.yml with {name}: expected a problem holding {want!r}, got "
                            f"{problems!r}")
    return failures


# The --require-pr mode reads no git history. A mode that tried git and fell back to the
# changelog when git failed would still pass every REQUIRED case outside a checkout, so these two
# cases put the gate where reading history would change the result.
PR7 = f"# Changelog\n\n{DEVELOPMENT_HEADING}\n\n- Fix (PR 7).\n"
NO_HISTORY = 2


def no_history_cases(tmp):
    """The --require-pr mode passes inside a checkout whose history lacks the boundary commit F,
    where the whole gate fails, and it starts no git at all when git is a failing program. Each
    of the NO_HISTORY cases reports at most one problem, so one cause is counted once."""
    lacking_problems, failing_problems = [], []
    # A checkout lacking F: install() pins the real F, which this fixture's history never holds.
    lacking = build(Path(tmp) / "lacking", ["A (#10)", "B (#11)"], PR7)
    problem = one_line(required_run(lacking, ["--require-pr", "7"]), 0, ("references PR 7",))
    if problem:
        lacking_problems.append(f"--require-pr in a checkout lacking F: {problem}")
    whole = required_run(lacking, [])
    if whole.returncode != 1 or "is not a first-parent commit" not in whole.stdout:
        lacking_problems.append(f"the whole gate must fail on a checkout lacking F, so the case "
                                f"means something; got exit {whole.returncode}: "
                                f"{whole.stdout.strip()[:300]}")

    # A failing git first on PATH, which records every call: the mode must never start it.
    plain = Path(tmp) / "failing-git"
    required_install(plain, PR7)
    bin_dir = Path(tmp) / "failing-git-bin"
    bin_dir.mkdir()
    called = Path(tmp) / "failing-git-called"
    fake = bin_dir / "git"
    fake.write_text(f"#!/bin/sh\necho called >> '{called}'\nexit 128\n", encoding="utf-8")
    fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
    problem = one_line(required_run(plain, ["--require-pr", "7"], env), 0, ("references PR 7",))
    if problem or called.exists():
        failing_problems.append(f"--require-pr with a failing git on PATH must pass without "
                                f"starting it: {problem or 'it started git'}")
    # The whole gate does start that git, so the fake is the git a reader of history would find.
    whole = required_run(plain, [], env)
    if whole.returncode != 1 or not called.exists():
        failing_problems.append(f"the whole gate must start the failing git on PATH and exit 1, "
                                f"so the case means something; got exit {whole.returncode}, "
                                f"started {called.exists()}: {whole.stdout.strip()[:300]}")
    return [problems[0] for problems in (lacking_problems, failing_problems) if problems]


@isolated_git_environment()
def main():
    failures = 0
    run = 0
    for problem in r3_cases():
        print(f"  FAIL  {problem}")
        failures += 1
    run += len(R3_MATCH) + len(R3_NO_MATCH)
    for problem in reading_cases():
        print(f"  FAIL  {problem}")
        failures += 1
    run += len(READING)
    for problem in fence_cases():
        print(f"  FAIL  {problem}")
        failures += 1
    run += len(FENCE_LINES) + 1
    for problem in workflow_cases():
        print(f"  FAIL  {problem}")
        failures += 1
    run += WORKFLOW_FIXED_CHECKS + len(WIDE_COMMENTS) + len(WORKFLOW_MUTATIONS)
    with tempfile.TemporaryDirectory() as tmp:
        for i, case_ in enumerate(NAMESPACED):
            run += 1
            for problem in run_namespaced(tmp, i, case_):
                print(f"  FAIL  {problem}")
                failures += 1

        for i, (name, subjects, changelog, expect_fail, expect_text) in enumerate(CASES):
            repo = build(Path(tmp) / f"case{i}", subjects, changelog)
            code, out = run_gate(repo)
            run += 1
            failed = code != 0
            if failed != expect_fail:
                print(f"  FAIL  {name}: expected {'failure' if expect_fail else 'pass'}, got exit {code}")
                print(f"        output: {out.strip()[:200]}")
                failures += 1
                continue
            if expect_text and expect_text not in out:
                print(f"  FAIL  {name}: expected text {expect_text!r} not in output")
                print(f"        output: {out.strip()[:200]}")
                failures += 1

        for i, (name, subjects, shape, changelog, expect_fail, expect_text) in enumerate(SHAPED):
            repo = build(Path(tmp) / f"shaped{i}", subjects, changelog)
            code, out = run_gate(shape(repo) or repo)
            run += 1
            failed = code != 0
            if failed != expect_fail:
                print(f"  FAIL  {name}: expected {'failure' if expect_fail else 'pass'}, got exit {code}")
                print(f"        output: {out.strip()[:300]}")
                failures += 1
                continue
            texts = (expect_text,) if isinstance(expect_text, str) else expect_text
            missing = [text for text in texts if text not in out]
            if missing:
                print(f"  FAIL  {name}: expected text {missing[0]!r} not in output")
                print(f"        output: {out.strip()[:300]}")
                failures += 1

        # A shallow clone must fail rather than skip.
        src = build(Path(tmp) / "deep", ["A (#10)", "B (#11)"], "# Changelog\n\n- A (#10).\n")
        shallow = Path(tmp) / "shallow"
        subprocess.run(
            ["git", "clone", "-q", "--depth", "1", f"file://{src}", str(shallow)],
            check=True, capture_output=True, text=True, timeout=60,
        )
        code, out = run_gate(shallow)
        run += 1
        if code == 0 or "shallow clone" not in out:
            print(f"  FAIL  a shallow clone must fail closed, got exit {code}: {out.strip()[:200]}")
            failures += 1

        # A GIT_DIR in the caller's environment must not point the gate at another history. The
        # gate reads here's CHANGELOG.md from disk either way, but `there` commits a different
        # CHANGELOG.md, so its commits have other SHAs and its history lacks the F pinned at
        # here's tip: a gate that read it fails on the missing boundary commit.
        here = build(Path(tmp) / "here", ["A (#10)", "B (#11)", "C (#12)"],
                     "# Changelog\n\n- A (#10).\n- B (#11).\n")
        there = build(Path(tmp) / "there", ["A (#10)", "B (#11)", "C (#12)"],
                      "# Changelog\n\n- A (#10).\n")
        clean = run_gate(here)
        planted = run_gate(here, planted={"GIT_DIR": str(there / ".git")})
        run += 1
        if clean[0] != 0 or planted != clean:
            print(f"  FAIL  a planted GIT_DIR changed the result: exit {clean[0]} without it, "
                  f"exit {planted[0]} with it: {planted[1].strip()[:300]}")
            failures += 1

        # A GIT_CONFIG_PARAMETERS in the caller's environment must not reconfigure the gate's
        # reads. This one has git log write subjects in UTF-16, so a gate that kept it cannot read
        # them as the UTF-8 it expects.
        planted = run_gate(
            here, planted={"GIT_CONFIG_PARAMETERS": "'i18n.logoutputencoding'='UTF-16'"})
        run += 1
        if clean[0] != 0 or planted != clean:
            print(f"  FAIL  a planted GIT_CONFIG_PARAMETERS changed the result: exit {clean[0]} "
                  f"without it, exit {planted[0]} with it: {planted[1].strip()[:300]}")
            failures += 1

        # A refs/replace/ ref must not stand in for a commit the gate reads. It replaces B (#11)
        # with a commit of the same tree and parent whose subject has no (#N), so a gate that
        # honoured it would fail that subject, as every legacy commit here is squash-landed.
        replaced = build(Path(tmp) / "replaced", ["A (#10)", "B (#11)", "C (#12)"],
                         "# Changelog\n\n- A (#10).\n- B (#11).\n")
        clean = run_gate(replaced)
        stand_in = git(replaced, "commit-tree", "HEAD~1^{tree}", "-p", "HEAD~2",
                       "-m", "B landed without its number")
        git(replaced, "replace", git(replaced, "rev-parse", "HEAD~1"), stand_in)
        swapped = run_gate(replaced)
        run += 1
        if clean[0] != 0 or swapped != clean:
            print(f"  FAIL  a refs/replace/ ref changed the result: exit {clean[0]} without it, "
                  f"exit {swapped[0]} with it: {swapped[1].strip()[:300]}")
            failures += 1

        # Outside a git checkout the gate fails with one FAIL line, not a traceback.
        plain = Path(tmp) / "plain"
        install(plain, "# Changelog\n\n- A (#10).\n")
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=plain,
                               capture_output=True, text=True, timeout=30)
        code, out = run_gate(plain, boundary=ns.BOUNDARY)
        run += 1
        lines = out.splitlines()
        if probe.returncode == 0:
            print(f"  FAIL  {plain} is inside a git checkout, so the case outside one cannot run; "
                  "set TMPDIR to a directory outside any checkout")
            failures += 1
        elif (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL")
              or "is not in a git checkout" not in out or "not a git repository" not in out):
            print(f"  FAIL  outside a git checkout the gate must print one FAIL line that says so "
                  f"and quotes git, and exit 1, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # A repository owned by another user cannot be made here, so git's refusal of one is fed
        # to the gate: its one FAIL line is owner_refusal()'s, naming the repository git names.
        refused = Path(tmp) / "refused"
        refused.mkdir()
        code, out = fed_git_failure(
            f"fatal: detected dubious ownership in repository at '{refused}'\n"
            "To add an exception for this directory, call:\n\n"
            f"\tgit config --global --add safe.directory {refused}\n".encode())
        run += 1
        lines = out.splitlines()
        if (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
                or f"the repository at {refused} is owned by another user" not in out):
            print(f"  FAIL  git's owner refusal must give one FAIL line naming the owner and exit 1, "
                  f"got exit {code}: {out.strip()[:300]}")
            failures += 1

        # Any other git failure is not reported as "not in a git checkout": the one FAIL line
        # names the failed command and quotes git's reason, here its first stderr line, error:.
        corrupt = "error: object file .git/objects/01/23 is empty"
        code, out = fed_git_failure(f"{corrupt}\nfatal: bad object HEAD\n".encode())
        run += 1
        lines = out.splitlines()
        if (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
                or corrupt not in out or "not in a git checkout" in out):
            print(f"  FAIL  a git failure other than no repository must give one FAIL line quoting "
                  f"git and exit 1, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # git's reason is its first stderr line that is not a warning: or hint: line, so a
        # warning before "not a git repository" still says the directory is not in a checkout.
        warning = b"warning: unable to access '/x/.config/git/attributes': Permission denied\n"
        code, out = fed_git_failure(
            warning + b"fatal: not a git repository (or any of the parent directories): .git\n")
        run += 1
        lines = out.splitlines()
        if (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
                or "is not in a git checkout" not in out or "fatal: not a git repository" not in out
                or "warning:" in out):
            print(f"  FAIL  a warning before git's not-a-repository line must give one FAIL line "
                  f"saying not in a git checkout, quoting the fatal: line, and exit 1, got exit "
                  f"{code}: {out.strip()[:300]}")
            failures += 1

        # The same rule in run(): a later git command's warning is not given as its reason.
        code, out = fed_git_failure(warning + b"fatal: bad object HEAD\n", inside=True)
        run += 1
        lines = out.splitlines()
        if (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
                or "fatal: bad object HEAD" not in out or "warning:" in out):
            print(f"  FAIL  a warning before a failed git command's fatal: line must give one FAIL "
                  f"line quoting the fatal: line, and exit 1, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # A hint: line is skipped like a warning: line.
        code, out = fed_git_failure(
            b"hint: see git help\nfatal: not a git repository (or any of the parent directories)\n")
        run += 1
        if (code != 1 or len(out.splitlines()) != 1 or "is not in a git checkout" not in out
                or "hint:" in out):
            print(f"  FAIL  a hint: before git's not-a-repository line must give one FAIL line "
                  f"saying not in a git checkout, and exit 1, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # When every non-blank line is a warning, the first one is git's reason.
        code, out = fed_git_failure(b"\nwarning: first\nwarning: second\n")
        run += 1
        if (code != 1 or len(out.splitlines()) != 1 or not out.rstrip().endswith("warning: first")
                or "exit 128" in out):
            print(f"  FAIL  all-warning stderr must end the one FAIL line in its first warning, "
                  f"got exit {code}: {out.strip()[:300]}")
            failures += 1

        # A later line of a multi-line warning has no prefix of its own, so it is taken as the
        # reason (git_reason() says why); this pins that choice. The reason must be that line
        # alone, so a git_reason() that skipped it as part of the warning, quoted the fatal: line,
        # or quoted the warning with it fails here.
        code, out = fed_git_failure(b"warning: first\nsecond line of that warning\nfatal: real\n")
        run += 1
        if (code != 1 or len(out.splitlines()) != 1
                or not out.rstrip().endswith(": second line of that warning")
                or "fatal: real" in out or "warning: first" in out):
            print(f"  FAIL  a warning's unprefixed continuation line alone must end the one FAIL "
                  f"line, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # git's stderr is split at LF alone too: a character str.splitlines() breaks at, in a
        # path a warning names, must not cut the warning in two and leave its unprefixed tail to
        # be taken as the reason in place of the fatal: line.
        for char in SPLIT_AT:
            code, out = fed_git_failure(
                f"warning: unable to access '/x/a{char}tail/attributes': Permission denied\n"
                "fatal: not a git repository (or any of the parent directories): .git\n".encode())
            run += 1
            if (code != 1 or len(out.splitlines()) != 1 or "is not in a git checkout" not in out
                    or "fatal: not a git repository" not in out or "tail/attributes" in out):
                print(f"  FAIL  a warning naming a path that holds U+{ord(char):04X} must not "
                      f"split, so the one FAIL line quotes the fatal: line, got exit {code}: "
                      f"{out.strip()[:300]!r}")
                failures += 1

        # Empty or blank stderr gives git's exit status as the reason.
        for stderr in (b"", b"\n \t\n"):
            code, out = fed_git_failure(stderr)
            run += 1
            if code != 1 or len(out.splitlines()) != 1 or not out.rstrip().endswith(": exit 128"):
                print(f"  FAIL  stderr {stderr!r} must end the one FAIL line in exit 128, got exit "
                      f"{code}: {out.strip()[:300]}")
                failures += 1

        # In a bare repository `git rev-parse --is-inside-work-tree` prints false and exits 0,
        # and the gate must say so rather than go on to look for main.
        bare = Path(tmp) / "bare"
        install(bare, "# Changelog\n\n- A (#10).\n")
        git(bare, "init", "-q", "--bare")
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=bare,
                               capture_output=True, text=True, timeout=30)
        code, out = run_gate(bare, boundary=ns.BOUNDARY)
        run += 1
        lines = out.splitlines()
        if probe.returncode != 0 or probe.stdout.strip() != "false":
            print(f"  FAIL  git does not call {bare} outside a work tree, so the bare-repository "
                  f"case cannot run: exit {probe.returncode}, {probe.stdout.strip()!r}")
            failures += 1
        elif (code != 1 or len(lines) != 1 or not lines[0].startswith("  FAIL  ")
              or "is not in a git work tree" not in out):
            print(f"  FAIL  in a bare repository the gate must print one FAIL line saying it is "
                  f"not in a git work tree, and exit 1, got exit {code}: {out.strip()[:300]}")
            failures += 1

        # A commit subject that is not UTF-8 is read with U+FFFD in place of the bad byte, so its
        # (#N) still counts and the gate gives no traceback. The commit object is written whole
        # with hash-object, since git() is text mode and commit-tree re-encodes a non-UTF-8 message.
        latin = build(Path(tmp) / "latin", ["A (#10)"],
                      "# Changelog\n\n- A (#10).\n- B (#11).\n- C (#12).\n")
        people = [row for row in git(latin, "cat-file", "commit", "HEAD").split("\n\n")[0]
                  .splitlines() if row.startswith(("author ", "committer "))]
        raw = "\n".join([f"tree {git(latin, 'rev-parse', 'HEAD^{tree}')}",
                         f"parent {git(latin, 'rev-parse', 'HEAD')}", *people]).encode()
        made = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"],
                              cwd=latin, input=raw + b"\n\nCaf\xe9 (#11)\n", check=True,
                              capture_output=True, timeout=30)
        git(latin, "update-ref", "refs/heads/main", made.stdout.decode("ascii").strip())
        commit(latin, "C (#12)")
        subjects = subprocess.run(["git", "log", "--format=%s"], cwd=latin, check=True,
                                  capture_output=True, timeout=30).stdout
        code, out = run_gate(latin)
        run += 1
        try:
            subjects.decode("utf-8")
            print("  FAIL  git log gave the non-UTF-8 subject as UTF-8, so the case cannot run")
            failures += 1
        except UnicodeDecodeError:
            if (code != 0 or "Traceback" in out
                    or not out.startswith("  ok    all 3 merged pull requests are referenced")):
                print(f"  FAIL  a non-UTF-8 commit subject must be read and pass, got exit {code}: "
                      f"{out.strip()[-300:]}")
                failures += 1

        # A subject holding any character str.splitlines() breaks at (SPLIT_AT) keeps its (#N):
        # git's output is split at LF alone. Built as the case above. The last case is a Latin-1
        # commit with an encoding header, whose byte 0x85 git log gives as U+0085 in UTF-8.
        odd_cases = [(f"U+{ord(char):04X}", [], f"B{char}more (#11)".encode())
                     for char in SPLIT_AT]
        odd_cases.append(("Latin-1 0x85", [b"encoding ISO-8859-1"], b"B\x85more (#11)"))
        for index, (kind, headers, message) in enumerate(odd_cases):
            middle = message.decode("latin-1").encode() if headers else message
            odd = build(Path(tmp) / f"odd-{index}", ["A (#10)"],
                        "# Changelog\n\n- A (#10).\n- B (#11).\n- C (#12).\n")
            people = [row for row in git(odd, "cat-file", "commit", "HEAD").split("\n\n")[0]
                      .splitlines() if row.startswith(("author ", "committer "))]
            raw = b"\n".join([f"tree {git(odd, 'rev-parse', 'HEAD^{tree}')}".encode(),
                              f"parent {git(odd, 'rev-parse', 'HEAD')}".encode(),
                              *(row.encode() for row in people), *headers])
            made = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"],
                                  cwd=odd, input=raw + b"\n\n" + message + b"\n", check=True,
                                  capture_output=True, timeout=30)
            git(odd, "update-ref", "refs/heads/main", made.stdout.decode("ascii").strip())
            commit(odd, "C (#12)")
            subjects = subprocess.run(["git", "log", "--format=%s"], cwd=odd, check=True,
                                      capture_output=True, timeout=30).stdout
            code, out = run_gate(odd)
            run += 1
            if middle + b"\n" not in subjects:
                print(f"  FAIL  git log did not give the {kind} subject intact, so the case cannot "
                      f"run: {subjects!r}")
                failures += 1
            elif (code != 0 or "Traceback" in out
                    or not out.startswith("  ok    all 3 merged pull requests are referenced")):
                print(f"  FAIL  a commit subject holding a {kind} must keep its number and pass, "
                      f"got exit {code}: {out.strip()[-300:]}")
                failures += 1

        # The --require-pr N mode reads only CHANGELOG.md. NO_HISTORY shows that whether or not
        # TMPDIR is inside a checkout, so a TMPDIR inside one is counted once, above, not again.
        for problem in no_history_cases(tmp):
            print(f"  FAIL  {problem}")
            failures += 1
        run += NO_HISTORY
        for problem in required_cases(tmp):
            print(f"  FAIL  {problem}")
            failures += 1
        run += len(REQUIRED)
        for problem in required_exact_cases(tmp):
            print(f"  FAIL  {problem}")
            failures += 1
        run += len(REQUIRED_EXACT)

    if failures:
        print(f"  FAIL  {failures} of {run} recorded cases for the changelog-coverage gate")
        return 1
    print(f"  ok    {run} recorded cases for the changelog-coverage gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
