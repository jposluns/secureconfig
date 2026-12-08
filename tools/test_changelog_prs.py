#!/usr/bin/env python3
"""Cases for check_changelog_prs.py.

Each case builds a throwaway git repository, so the gate is exercised against real
history rather than a stubbed one. A case earns its place by failing when the defect it
describes is restored: every case below is run in BOTH states where that is meaningful,
the broken one expecting a non-zero exit and the fixed one expecting zero.

The coverage cases read the private ledger tools/changelog_prs.tsv (changelog PR 3), not
CHANGELOG.md: each fixture stages its ledger bytes and writes a CHANGELOG.md with no `#N`
in it, so a gate that still read the changelog fails every case expecting a pass. The
ledger cases after them cover the indexed reader, the revision reader, the writer, the
`--require-pr` membership mode, the single-PR transition and the seed audit with its
independent landing index, as core.md's PR 3 acceptance table lists them.
"""

import contextlib
import importlib
import io
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

# `python3 -I` leaves the script's folder off sys.path, so put tools/ there for _walk.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _walk import isolated_git_environment  # noqa: E402

GATE = Path(__file__).resolve().parent / "check_changelog_prs.py"
LEDGER = "tools/changelog_prs.tsv"
# A changelog with no `#N` at all: coverage must not depend on it.
PLAIN_CHANGELOG = "# Changelog\n\n## 2026-01-01\n\n- Added `a.md`.\n"


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True, timeout=30
    ).stdout


def ledger_bytes(numbers):
    return b"".join(b"#%d\n" % n for n in numbers)


def init(repo, branch="main"):
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", branch)
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "t")
    (repo / "tools").mkdir(exist_ok=True)
    (repo / "tools" / GATE.name).write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
    # The gate starts Git only through release_records.run_git(), its hardened wrapper.
    shared = GATE.parent / "release_records.py"
    (repo / "tools" / shared.name).write_text(shared.read_text(encoding="utf-8"), encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(PLAIN_CHANGELOG, encoding="utf-8")


def build(repo, subjects, ledger):
    """A repository whose commit subjects are `subjects`, with `ledger` (bytes, or an
    iterable of numbers) staged and committed as tools/changelog_prs.tsv."""
    init(repo)
    data = ledger if isinstance(ledger, bytes) else ledger_bytes(ledger)
    (repo / LEDGER).write_bytes(data)
    for subject in subjects:
        commit(repo, subject)
    if not subjects:
        git(repo, "add", "-A")
    return repo


def commit(repo, subject, name="f.txt"):
    (repo / name).write_text(subject, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", subject)


def run_gate(repo, *args):
    r = subprocess.run(
        [sys.executable, str(repo / "tools" / GATE.name), *args],
        cwd=repo, capture_output=True, text=True, timeout=60,
    )
    return r.returncode, (r.stdout + r.stderr)


CASES = []


def case(name, subjects, ledger, expect_fail, expect_text=None):
    CASES.append((name, subjects, ledger, expect_fail, expect_text))


# The defect this gate exists for: a merged pull request with no row. Two merges, so
# the newest-exemption cannot account for the missing one.
case(
    "a merged pull request with no ledger row fails",
    ["Add a thing (#10)", "Add another (#11)"],
    [],
    True,
    "#10 merged but has no ledger row",
)
case(
    "the same history passes once the row exists",
    ["Add a thing (#10)", "Add another (#11)"],
    [10],
    False,
)

# The exemption, and its limit.
case(
    "the newest merged pull request may lack its row",
    ["Add a thing (#10)", "Add another (#11)"],
    [10],
    False,
    "#11 exempt as the newest",
)
case(
    "the exemption covers exactly one, not two",
    ["A (#10)", "B (#11)", "C (#12)"],
    [10],
    True,
    "#11 merged but has no ledger row",
)

# The exemption is the highest number, not the latest merge, and pull requests do merge
# out of number order (#299 merged after #302). Here #11 merges after #12: exempting the
# latest merge instead would demand a row for #12.
case(
    "the exemption follows the highest number, not the latest merge",
    ["A (#10)", "Merge pull request #12 from o/c", "Merge pull request #11 from o/b"],
    [10, 11],
    False,
)
# core.md PR 3: `#9` lands before `#8`; a ledger of only #8 passes, only #9 fails.
case(
    "#9 landing before #8: a ledger of only #8 passes",
    ["A (#9)", "B (#8)"],
    [8],
    False,
)
case(
    "#9 landing before #8: a ledger of only #9 fails",
    ["A (#9)", "B (#8)"],
    [9],
    True,
    "#8 merged but has no ledger row",
)
# core.md PR 3: a zero-byte ledger passes one recognized PR and fails two.
case(
    "a zero-byte ledger passes one recognized pull request",
    ["A (#10)"],
    b"",
    False,
)
case(
    "a zero-byte ledger fails two recognized pull requests",
    ["A (#10)", "B (#11)"],
    b"",
    True,
    "#10 merged but has no ledger row",
)
# A malformed ledger fails the coverage run however complete its numbers are.
case(
    "a malformed ledger fails coverage",
    ["A (#10)", "B (#11)"],
    b"#10\r\n#11\r\n",
    True,
    "row 1 is",
)

# A number in the middle of a subject is not a merge suffix. The revert shape is the
# one with teeth: an unanchored pattern reads the quoted (#10) as a second merge, so it
# demands a row for a pull request that merged long ago and may sit far from newest.
case(
    "a number mid-subject is not read as a merge",
    ["Mentions #99 in passing (#10)", "B (#11)"],
    [10],
    False,
)
case(
    "a revert subject quoting an older merge does not re-open it",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    [10, 25],
    False,
)
case(
    "the revert case discriminates: drop #10's row and it must fail",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    [25],
    True,
    "#10 merged but has no ledger row",
)
case(
    "a revert's own number is the merge, not the number it quotes",
    ["A (#10)", 'Revert "A (#10)" (#25)', "C (#26)"],
    [10, 26],
    True,
    "#25 merged but has no ledger row",
)

# Merge-commit subjects, as main held from #299 until the move to squash merges.
case(
    "a merge-commit pull request with no row fails",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b"],
    [],
    True,
    "#10 merged but has no ledger row",
)
case(
    "the same merge-commit history passes once the row exists",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b"],
    [10],
    False,
)
case(
    "a squash pull request is still checked alongside merge commits",
    ["A (#10)", "B (#11)", "Merge pull request #12 from o/c"],
    [11, 12],
    True,
    "#10 merged but has no ledger row",
)
case(
    "a merge-commit pull request is checked alongside squash merges",
    ["A (#10)", "Merge pull request #11 from o/b", "Merge pull request #12 from o/c"],
    [10, 12],
    True,
    "#11 merged but has no ledger row",
)
case(
    "a #N mid-subject is not read as a merge-commit pull request",
    [
        "Merge pull request #10 from o/a",
        "#11 r1 fix: mentions #3 in passing",
        'Revert "Merge pull request #4 from o/d"',
        "Merge pull request #11 from o/b",
    ],
    [10],
    False,
)
case(
    "a merge commit's own number wins over a suffix in its branch name",
    ["Merge pull request #10 from o/a", "Merge pull request #11 from o/b-(#3)",
     "Merge pull request #12 from o/c"],
    [10, 3, 12],
    True,
    "#11 merged but has no ledger row",
)
case(
    "only GitHub's merge-commit subject counts, not a subject that starts like it",
    ["Merge pull request #10 from o/a", "Merge pull request #5 was superseded",
     "Merge branch 'issue-#6' into o/b", "Merge pull request #11 from o/b"],
    [10],
    False,
)
case(
    "merging main into a branch is not a merged pull request",
    [
        "Merge pull request #10 from o/a",
        "Merge remote-tracking branch 'origin/main' into o/b",
        "Merge pull request #11 from o/b",
    ],
    [10],
    False,
)
case(
    "a history of only branch merges fails rather than reporting a pass",
    ["plain commit", "Merge remote-tracking branch 'origin/main' into o/b"],
    [],
    True,
    "no merged pull request was found",
)
case(
    "a history with no merges fails rather than reporting a pass",
    ["plain commit", "another plain commit"],
    [],
    True,
    "no merged pull request was found",
)


# Row 3.128, by the maintainer's ruling of 2026-11-23, "Infer from history": every
# first-parent commit of main after the newest `Merge pull request #N from ` commit is
# squash-landed and must end in `(#N)`. Each case below builds main from its subjects and
# then runs its shape, which may move HEAD off main or return a clone, and the gate runs in
# the clone when there is one. Each case expecting a pass has a partner of the same shape
# expecting failure, so the pair asserts that the check still runs in that shape.
SHAPED = []


def shaped(name, subjects, shape, ledger, expect_fail, expect_text):
    """`expect_text` is one string, or a tuple of strings that must all be in the output."""
    SHAPED.append((name, subjects, shape, ledger, expect_fail, expect_text))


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
    """CI's pull_request checkout with fetch-depth 0, cloned from `repo` as its origin."""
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
    """A clone with both refs/remotes/origin/main and refs/heads/main, local main one
    unpushed commit, `subject`, ahead."""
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


def orphan_head(repo):
    """HEAD on an orphan branch: main exists but shares no first-parent commit with HEAD."""
    git(repo, "checkout", "-q", "--orphan", "o/orphan")
    commit(repo, "Unrelated (#13)")


MERGED = [10, 11, 12]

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
shaped(
    "a temporary merge commit at HEAD is skipped",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    temporary_merge, MERGED, False,
    "is a temporary merge commit not on refs/heads/main, skipped",
)
shaped(
    "a bad squash subject on main fails under a temporary merge commit at HEAD",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    temporary_merge, MERGED, True,
    "its subject does not end in (#N): C landed without its number",
)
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
shaped(
    "a commit before the newest merge commit need not end in (#N)",
    ["an early commit with no number", "Merge pull request #11 from o/b", "C (#12)"],
    on_main, MERGED, False,
    "1 first-parent commit of refs/heads/main after 'Merge pull request #11 from o/b' ends in (#N)",
)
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
shaped(
    "with both refs, refs/remotes/origin/main is checked and an unpushed local commit skipped",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    local_main_ahead("D committed locally without its number"), MERGED, False,
    ("1 first-parent commit of refs/remotes/origin/main after 'Merge pull request #11 from o/b' "
     "ends in (#N)",
     "is not on refs/remotes/origin/main, so commits not on it are skipped"),
)
shaped(
    "with both refs, a bad squash subject on refs/remotes/origin/main fails, naming that ref",
    ["A (#10)", "Merge pull request #11 from o/b", "C landed without its number"],
    local_main_ahead("D (#13)"), MERGED, True,
    ("FAIL  refs/remotes/origin/main: ",
     "its subject does not end in (#N): C landed without its number"),
)
shaped(
    "neither refs/remotes/origin/main nor refs/heads/main fails rather than passing",
    ["A (#10)", "Merge pull request #11 from o/b", "C (#12)"],
    no_main_ref, MERGED, True,
    "neither refs/remotes/origin/main nor refs/heads/main names a commit, so the first-parent "
    "commits of main after its newest merge commit cannot be checked",
)
shaped(
    "a HEAD sharing no first-parent commit with main fails",
    ["A (#10)", "B (#11)", "C (#12)"],
    orphan_head, MERGED, True,
    "no first-parent commit of refs/heads/main is in HEAD's history",
)


class Results:
    def __init__(self):
        self.run = 0
        self.failures = 0

    def check(self, name, ok, detail=""):
        self.run += 1
        if not ok:
            self.failures += 1
            print(f"  FAIL  {name}{': ' + detail if detail else ''}")


def load_gate():
    """The gate module from this folder, imported fresh."""
    sys.modules.pop("check_changelog_prs", None)
    return importlib.import_module("check_changelog_prs")


def raises(fn, kind):
    """(raised kind, the exception or the value) for fn()."""
    try:
        value = fn()
    except kind as exc:
        return True, exc
    except Exception as exc:  # a crash is not the refusal the case asks for
        return False, exc
    return False, value


def staged_repo(path, data, *, commit_it=False, subjects=()):
    """A repository whose index holds `data` at the ledger path, mode 100644."""
    init(path)
    (path / LEDGER).write_bytes(data)
    git(path, "add", "-A")
    for subject in subjects:
        commit(path, subject)
    if commit_it and not subjects:
        git(path, "commit", "-q", "-m", "seed (#1)")
    return path


def index_blob(repo):
    out = git(repo, "ls-files", "--stage", "--", LEDGER).split()
    return (out[0], out[1]) if out else None


BAD_ROWS = (
    ("a zero row", b"#0\n"),
    ("a leading zero", b"#08\n"),
    ("a blank row", b"#8\n\n#9\n"),
    ("a lone blank row", b"\n"),
    ("a BOM", b"\xef\xbb\xbf#8\n"),
    ("CRLF", b"#8\r\n"),
    ("a missing final LF", b"#8\n#9"),
    ("no hash", b"8\n"),
    ("a leading space", b" #8\n"),
    ("a trailing tab", b"#8\t\n"),
    ("a non-ASCII digit", "#\u0668\n".encode("utf-8")),
    ("a bare hash", b"#\n"),
    ("a negative number", b"#-8\n"),
)


def reader_cases(gate, tmp, res):
    """read_ledger: grammar, index equality, file type and permissions."""
    repo = staged_repo(tmp / "reader", b"#9\n#8\n#8\n")
    ok, got = raises(lambda: gate.read_ledger(repo), gate.LedgerError)
    res.check("the indexed reader returns {8, 9} for #9 #8 #8", not ok and got == {8, 9},
              repr(got))
    res.check("an empty ledger decodes to the empty set",
              gate.parse_ledger(b"") == frozenset())
    for label, data in BAD_ROWS:
        ok, exc = raises(lambda: gate.parse_ledger(data), gate.LedgerError)
        res.check(f"the grammar refuses {label}", ok, repr(exc))
        bad = staged_repo(tmp / f"reader-bad-{len(label)}-{label[:3]}-{res.run}", data)
        ok, exc = raises(lambda: gate.read_ledger(bad), gate.LedgerError)
        res.check(f"the indexed reader refuses {label}", ok, repr(exc))
        ok, exc = raises(lambda: gate.read_ledger(bad, require_git_index=False), gate.LedgerError)
        res.check(f"the direct reader refuses {label}", ok, repr(exc))

    # Valid indexed bytes that differ from valid working-tree bytes, even as a reorder.
    differ = staged_repo(tmp / "differ", b"#8\n#9\n")
    (differ / LEDGER).write_bytes(b"#9\n#8\n")
    ok, exc = raises(lambda: gate.read_ledger(differ), gate.LedgerError)
    res.check("a reorder that keeps the set still fails until staged", ok, repr(exc))
    res.check("the direct reader accepts the reordered working tree",
              gate.read_ledger(differ, require_git_index=False) == {8, 9})
    git(differ, "add", "-A")
    res.check("once staged the indexed reader passes", gate.read_ledger(differ) == {8, 9})

    # A standalone directory with no Git: the direct reader passes.
    standalone = tmp / "standalone"
    (standalone / "tools").mkdir(parents=True)
    (standalone / LEDGER).write_bytes(b"#3\n")
    res.check("the direct reader passes a standalone ledger",
              gate.read_ledger(standalone, require_git_index=False) == {3})
    ok, exc = raises(lambda: gate.read_ledger(standalone), gate.LedgerError)
    res.check("the indexed reader refuses a standalone ledger", ok, repr(exc))

    def shape_case(label, mutate, *, direct_too=True):
        r = staged_repo(tmp / f"shape-{res.run}", b"#8\n")
        mutate(r)
        ok, exc = raises(lambda: gate.read_ledger(r), gate.LedgerError)
        res.check(f"the indexed reader refuses {label}", ok, repr(exc))
        if direct_too:
            ok, exc = raises(lambda: gate.read_ledger(r, require_git_index=False), gate.LedgerError)
            res.check(f"the direct reader refuses {label}", ok, repr(exc))
        return r

    shape_case("a missing file", lambda r: (r / LEDGER).unlink())

    def to_dir(r):
        (r / LEDGER).unlink()
        (r / LEDGER).mkdir()
    shape_case("a directory", to_dir)

    def to_symlink(r):
        (r / "real.tsv").write_bytes(b"#8\n")
        (r / LEDGER).unlink()
        os.symlink("../real.tsv", r / LEDGER)
    shape_case("a symlink", to_symlink)

    def to_fifo(r):
        (r / LEDGER).unlink()
        os.mkfifo(r / LEDGER)
    shape_case("a FIFO, without blocking", to_fifo)

    def to_exec(r):
        os.chmod(r / LEDGER, 0o755)
    shape_case("an executable file", to_exec)

    shape_case("a wrong index mode",
               lambda r: git(r, "update-index", "--chmod=+x", "--", LEDGER), direct_too=False)

    def untracked(r):
        git(r, "rm", "-q", "--cached", "--", LEDGER)
    shape_case("an untracked file", untracked, direct_too=False)

    # Unreadability as an unprivileged reader. Mode 0000 stays readable for a privileged
    # account, and this test does not drop privileges, so that one subcase is skipped then.
    r = staged_repo(tmp / "unreadable", b"#8\n")
    os.chmod(r / LEDGER, 0)
    try:
        still_readable = os.access(r / LEDGER, os.R_OK)
        if still_readable:
            print("  skip  an unreadable file: mode 0000 is still readable to this account")
        else:
            ok, exc = raises(lambda: gate.read_ledger(r), gate.LedgerError)
            res.check("the indexed reader refuses an unreadable file", ok, repr(exc))
            ok, exc = raises(lambda: gate.read_ledger(r, require_git_index=False), gate.LedgerError)
            res.check("the direct reader refuses an unreadable file", ok, repr(exc))
    finally:
        os.chmod(r / LEDGER, 0o644)


def revision_cases(gate, tmp, res):
    """read_ledger_at: the committed ledger through ls-tree and cat-file."""
    r = staged_repo(tmp / "rev", b"#9\n#8\n", subjects=["seed (#1)"])
    res.check("the revision reader returns {8, 9}", gate.read_ledger_at(r, "HEAD") == {8, 9})
    full = git(r, "rev-parse", "HEAD").strip()
    res.check("the revision reader takes a full commit id", gate.read_ledger_at(r, full) == {8, 9})

    def committed(label, mutate, absent=False):
        repo = staged_repo(tmp / f"rev-{res.run}", b"#9\n#8\n", subjects=["seed (#1)"])
        mutate(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"mutate {label}")
        ok, exc = raises(lambda: gate.read_ledger_at(repo, "HEAD"), gate.LedgerError)
        res.check(f"the revision reader refuses {label}", ok, repr(exc))
        is_absent = isinstance(exc, gate.LedgerPathAbsent)
        res.check(f"{label} {'is' if absent else 'is not'} reported as a confirmed absence",
                  is_absent == absent, repr(exc))
        res.check(f"{label} raises a ValueError", isinstance(exc, ValueError), repr(exc))
        # The previous commit still reads.
        res.check(f"the parent of {label} still reads",
                  gate.read_ledger_at(repo, "HEAD~1") == {8, 9})

    def symlink(repo):
        (repo / LEDGER).unlink()
        os.symlink("../CHANGELOG.md", repo / LEDGER)
    committed("a committed symlink", symlink)
    committed("a committed executable", lambda repo: os.chmod(repo / LEDGER, 0o755))

    def directory(repo):
        (repo / LEDGER).unlink()
        (repo / LEDGER).mkdir()
        (repo / LEDGER / "x").write_bytes(b"#1\n")
    committed("a committed directory", directory)
    committed("an absent path", lambda repo: (repo / LEDGER).unlink(), absent=True)
    committed("committed CRLF rows", lambda repo: (repo / LEDGER).write_bytes(b"#9\r\n#8\r\n"))

    ok, exc = raises(lambda: gate.read_ledger_at(r, "no-such-ref"), gate.LedgerError)
    res.check("an unknown revision fails", ok and not isinstance(exc, gate.LedgerPathAbsent),
              repr(exc))
    ok, exc = raises(lambda: gate.read_ledger_at(r, "--all"), gate.LedgerError)
    res.check("an option-shaped revision fails", ok, repr(exc))


def writer_cases(tmp, res):
    """--write-ledger: validation first, then an atomic sorted rewrite; never stages."""
    r = staged_repo(tmp / "writer", b"#9\n#8\n#8\n")
    before = index_blob(r)
    code, out = run_gate(r, "--write-ledger", "8")
    res.check("writing 8 into #9 #8 #8 exits 0", code == 0, out)
    res.check("writing 8 produces exactly #8 #9", (r / LEDGER).read_bytes() == b"#8\n#9\n",
              repr((r / LEDGER).read_bytes()))
    res.check("the writer leaves the index intact", index_blob(r) == before)
    res.check("the written file is mode 0644",
              stat.S_IMODE(os.stat(r / LEDGER).st_mode) == 0o644)
    code, out = run_gate(r, "--write-ledger", "11", "10")
    res.check("the writer runs a second time before staging", code == 0, out)
    res.check("the second write sorts numerically",
              (r / LEDGER).read_bytes() == b"#8\n#9\n#10\n#11\n", repr((r / LEDGER).read_bytes()))
    res.check("the index is still intact after two writes", index_blob(r) == before)
    leftovers = [p.name for p in (r / "tools").iterdir() if p.name.endswith(".tmp")]
    res.check("the writer leaves no temporary file", not leftovers, repr(leftovers))
    code, out = run_gate(r, "--require-pr", "10")
    res.check("an unstaged write does not satisfy the indexed check", code != 0, out)
    git(r, "add", "--", LEDGER)
    code, out = run_gate(r, "--require-pr", "10")
    res.check("after staging the indexed check passes", code == 0, out)

    seed = staged_repo(tmp / "writer-seed", b"")
    code, out = run_gate(seed, "--write-ledger", "3", "1", "2", "3")
    res.check("the seed starts from an empty staged file",
              code == 0 and (seed / LEDGER).read_bytes() == b"#1\n#2\n#3\n",
              out + repr((seed / LEDGER).read_bytes()))

    for args in (["0"], ["042"], [""], ["-1"], ["8x"], ["\u0668"], ["+8"], [" 8"], ["8", "08"], []):
        w = staged_repo(tmp / f"writer-arg-{res.run}", b"#9\n")
        code, out = run_gate(w, "--write-ledger", *args)
        res.check(f"the writer refuses arguments {args!r} and keeps the bytes",
                  code != 0 and (w / LEDGER).read_bytes() == b"#9\n", out)

    def bad_state(label, mutate, expect_bytes=None):
        w = staged_repo(tmp / f"writer-state-{res.run}", b"#9\n")
        data = mutate(w)
        code, out = run_gate(w, "--write-ledger", "5")
        target = w / LEDGER
        if expect_bytes is None:
            kept = True
        elif os.path.islink(target):
            kept = os.readlink(target) == expect_bytes
        else:
            kept = target.read_bytes() == expect_bytes
        res.check(f"the writer refuses {label} and keeps the bytes", code != 0 and kept,
                  out + repr(data))

    def malformed(w):
        (w / LEDGER).write_bytes(b"#09\n")
    bad_state("malformed working-tree rows", malformed, b"#09\n")
    bad_state("CRLF rows", lambda w: (w / LEDGER).write_bytes(b"#9\r\n"), b"#9\r\n")

    def executable(w):
        os.chmod(w / LEDGER, 0o755)
    bad_state("an executable file", executable, b"#9\n")

    def symlink(w):
        (w / "other.tsv").write_bytes(b"#9\n")
        (w / LEDGER).unlink()
        os.symlink("../other.tsv", w / LEDGER)
    bad_state("a symlink", symlink, "../other.tsv")
    bad_state("a wrong index mode",
              lambda w: git(w, "update-index", "--chmod=+x", "--", LEDGER), b"#9\n")
    bad_state("an untracked ledger",
              lambda w: git(w, "rm", "-q", "--cached", "--", LEDGER), b"#9\n")
    bad_state("a missing file", lambda w: (w / LEDGER).unlink())


def require_cases(tmp, res):
    """--require-pr: indexed membership only, no history, no exemption."""
    for label, data, expect_ok in (("its row absent", b"#5\n", False),
                                   ("its row replaced", b"#5\n#8\n", False),
                                   ("its row present", b"#5\n#7\n", True)):
        # An independently scoped change (TODO.md) on a branch with no main ref at all.
        r = staged_repo(tmp / f"require-{res.run}", data)
        (r / "TODO.md").write_text("x\n", encoding="utf-8")
        git(r, "add", "-A")
        code, out = run_gate(r, "--require-pr", "7")
        res.check(f"--require-pr with {label}", (code == 0) == expect_ok, out)
    r = staged_repo(tmp / "require-commits", b"#7\n", subjects=["A (#3)"])
    git(r, "branch", "-q", "-m", "main", "trunk")
    code, out = run_gate(r, "--require-pr", "7")
    res.check("--require-pr passes without a main ref and grants no exemption", code == 0, out)
    code, out = run_gate(r, "--require-pr", "3")
    res.check("--require-pr gives the newest recognized number no exemption", code != 0, out)
    for args in (["042"], ["7", "8"], [], ["0"], ["\u0667"]):
        code, out = run_gate(r, "--require-pr", *args)
        res.check(f"--require-pr refuses {args!r}", code != 0, out)
    git(r, "rm", "-q", "--cached", "--", LEDGER)
    code, out = run_gate(r, "--require-pr", "7")
    res.check("--require-pr refuses a missing index entry", code != 0, out)


def transition_cases(tmp, res):
    """--check-transition BASE_REF N: candidate equals base plus a fresh N."""
    base_bytes = b"#1612\n#1613\n"

    def repo_with_base(label, candidate):
        r = staged_repo(tmp / f"transition-{res.run}", base_bytes, subjects=["base (#1613)"])
        base = git(r, "rev-parse", "HEAD").strip()
        (r / LEDGER).write_bytes(candidate)
        git(r, "add", "-A")
        return r, base

    for label, candidate, number, expect_ok in (
            ("adds just #1620", b"#1612\n#1613\n#1620\n", "1620", True),
            ("drops exempt #1613", b"#1612\n#1620\n", "1620", False),
            ("omits #1620", b"#1612\n#1613\n", "1620", False),
            ("adds #9999 too", b"#1612\n#1613\n#1620\n#9999\n", "1620", False),
            ("assigns #1613", b"#1612\n#1613\n", "1613", False)):
        r, base = repo_with_base(label, candidate)
        code, out = run_gate(r, "--check-transition", base, number)
        res.check(f"a transition that {label}", (code == 0) == expect_ok, out)
        if label == "adds just #1620":
            code, out = run_gate(r, "--require-pr", number)
            res.check("the required step's membership half passes the exact union", code == 0, out)
            (r / LEDGER).write_bytes(b"#1620\n#1612\n#1613\n")
            code, out = run_gate(r, "--check-transition", base, number)
            res.check("an unstaged candidate fails the transition", code != 0, out)

    # Base path absent.
    for label, candidate, expect_ok in (("valid with N", b"#5\n#1620\n", True),
                                        ("invalid", b"#05\n#1620\n", False),
                                        ("without N", b"#5\n", False)):
        r = tmp / f"transition-absent-{res.run}"
        init(r)
        commit(r, "before the ledger (#5)")
        base = git(r, "rev-parse", "HEAD").strip()
        (r / LEDGER).write_bytes(candidate)
        git(r, "add", "-A")
        code, out = run_gate(r, "--check-transition", base, "1620")
        res.check(f"a base without the ledger and a candidate {label}",
                  (code == 0) == expect_ok and (("seed audit governs" in out) == expect_ok), out)

    # A malformed base ledger and an unknown base revision both fail.
    r = staged_repo(tmp / "transition-malformed", b"#1612\r\n", subjects=["base (#1612)"])
    base = git(r, "rev-parse", "HEAD").strip()
    (r / LEDGER).write_bytes(b"#1612\n#1620\n")
    git(r, "add", "-A")
    code, out = run_gate(r, "--check-transition", base, "1620")
    res.check("a malformed base ledger fails", code != 0 and "seed audit" not in out, out)
    code, out = run_gate(r, "--check-transition", "0" * 40, "1620")
    res.check("an unknown base revision fails", code != 0 and "seed audit" not in out, out)
    for args in ([base, "01620"], [base], [base, "1620", "x"]):
        code, out = run_gate(r, "--check-transition", *args)
        res.check(f"--check-transition refuses {args[1:]!r}", code != 0, out)


def seed_cases(gate, tmp, res):
    """audit_seed and the independent landing index, against a synthetic history."""
    r = tmp / "seed"
    init(r)
    (r / LEDGER).write_bytes(b"")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "start, records only")
    # A squash subject, a merge-commit subject whose branch name ends like a suffix (the
    # precedence conflict: GitHub's #12 wins over #3), a landing whose subject lost its
    # number (a confirmed subject miss, #7 by the merged-PR records), a prose-only #50 and
    # the highest recognized number #14.
    commit(r, "A (#10)")
    git(r, "checkout", "-q", "-b", "o/b")
    commit(r, "branch work", "b.txt")
    git(r, "checkout", "-q", "main")
    git(r, "merge", "-q", "--no-ff", "-m", "Merge pull request #12 from o/b-(#3)", "o/b")
    commit(r, "C landed without its number")
    commit(r, "D mentions #50 in prose only (#11)")
    commit(r, "E (#14)")
    base = git(r, "rev-parse", "HEAD").strip()
    landings = git(r, "rev-list", "--first-parent", "main").split()
    subjects = {o: git(r, "log", "-1", "--format=%s", o).strip() for o in landings}
    by_subject = {s: o for o, s in subjects.items()}
    branch_oid = git(r, "rev-parse", "o/b").strip()

    code, out = run_gate(r, "--recognized-at", base)
    res.check("--recognized-at prints the recognized numbers",
              code == 0 and out.split() == ["10", "11", "12", "14"], out)

    want = b"#7\n#10\n#11\n#12\n#14\n#20\n"

    def audit(data, reconciled=(7,), number=20):
        (r / LEDGER).write_bytes(data)
        git(r, "add", "-A")
        return gate.audit_seed(r, base_ref=base, pr_number=number, reconciled_prs=reconciled)

    res.check("the exact seed passes the seed audit", audit(want) == [], repr(audit(want)))
    code, out = run_gate(r, "--audit-seed", base, "20", "7")
    res.check("--audit-seed passes the exact seed", code == 0, out)
    # Confirmed misses given as a one-shot iterator: validating them must not exhaust them
    # before the expected set is built, or the exact seed is falsely held.
    found = audit(want, iter((7,)))
    res.check("the seed audit passes the exact seed with a one-shot iterator of misses",
              found == [], repr(found))
    found = audit(want, (n for n in (7, 0)))
    res.check("the seed audit still refuses a bad miss from a one-shot iterator",
              any("0 is not a positive pull request number" in f for f in found), repr(found))
    for label, data, reconciled, number in (
            ("a missing confirmed miss", b"#10\n#11\n#12\n#14\n#20\n", (7,), 20),
            ("the confirmed miss left unreported", want, (), 20),
            ("the branch-name number instead of the merge commit's",
             b"#3\n#7\n#10\n#11\n#14\n#20\n", (7,), 20),
            ("a prose-only number", b"#7\n#10\n#11\n#12\n#14\n#20\n#50\n", (7,), 20),
            ("the highest recognized number missing", b"#7\n#10\n#11\n#12\n#20\n", (7,), 20),
            ("PR 3's own row missing", b"#7\n#10\n#11\n#12\n#14\n", (7,), 20),
            ("a recognized number claimed as a miss", want, (7, 10), 20),
            ("an assigned number already recognized", b"#7\n#10\n#11\n#12\n#14\n", (7,), 14)):
        findings = audit(data, reconciled, number)
        res.check(f"the seed audit holds on {label}", bool(findings), repr(findings))
    audit(want)

    # The ledger is committed as the seed; PR 3's own row maps to that seed commit.
    git(r, "commit", "-q", "-m", "Seed the private ledger (#20)")
    seed = git(r, "rev-parse", "HEAD").strip()
    blob = git(r, "rev-parse", f"{seed}:{LEDGER}").strip()
    index = [(10, by_subject["A (#10)"]), (12, by_subject["Merge pull request #12 from o/b-(#3)"]),
             (7, by_subject["C landed without its number"]),
             (11, by_subject["D mentions #50 in prose only (#11)"]),
             (14, by_subject["E (#14)"]), (20, seed)]
    found = gate.audit_seed_index(r, seed_commit=seed, seed_ledger_blob=blob, entries=index)
    res.check("the independent index covers every seed row and pins its landing", found == [],
              repr(found))
    for label, entries, pin in (
            ("a missing attribution", index[:-1], blob),
            ("a duplicate pull request", index + [(14, by_subject["A (#10)"])], blob),
            ("a duplicate landing", index[:-1] + [(20, by_subject["E (#14)"])], blob),
            ("a landing off the first-parent chain", index[:-1] + [(20, branch_oid)], blob),
            ("an abbreviated landing", index[:-1] + [(20, seed[:12])], blob),
            ("an extra attribution", index + [(99, by_subject["start, records only"])], blob),
            ("a wrong ledger blob pin", index, "0" * 40)):
        found = gate.audit_seed_index(r, seed_commit=seed, seed_ledger_blob=pin, entries=entries)
        res.check(f"the independent index holds on {label}", bool(found), repr(found))


def in_process_main(gate, argv, root):
    """(exit code, or the exception main raised, and its printed output) for gate.main."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = gate.main(argv, root=root)
    except Exception as exc:  # a crash is not the refusal the case asks for
        return exc, out.getvalue()
    return code, out.getvalue()


def digit_limit_cases(gate, tmp, res):
    """A number that satisfies the grammar but exceeds Python's integer string conversion
    limit is refused with the normal LedgerError and exit, never an uncaught ValueError.
    In process, so the limit is this interpreter's own."""
    limit = getattr(sys, "get_int_max_str_digits", lambda: 0)()
    if not limit:
        print("  skip  the digit-limit cases: this Python has no integer conversion limit")
        return
    huge = "9" * (limit + 1)
    row = b"#" + huge.encode("ascii") + b"\n"
    ok, exc = raises(lambda: gate.parse_ledger(row), gate.LedgerError)
    res.check("the grammar refuses a row past the integer conversion limit", ok, repr(exc)[:300])
    ok, exc = raises(lambda: gate.parse_number(huge), gate.LedgerError)
    res.check("parse_number refuses an argument past the integer conversion limit", ok,
              repr(exc)[:300])
    r = staged_repo(tmp / "digit-limit", b"#7\n" + row)
    ok, exc = raises(lambda: gate.read_ledger(r), gate.LedgerError)
    res.check("the indexed reader refuses a row past the integer conversion limit", ok,
              repr(exc)[:300])
    code, out = in_process_main(gate, ["--require-pr", "7"], r)
    res.check("--require-pr fails a ledger row past the integer conversion limit with exit 1",
              code == 1 and "  FAIL  " in out, f"{code!r}: {out[:300]}")
    good = staged_repo(tmp / "digit-limit-arg", b"#7\n")
    code, out = in_process_main(gate, ["--require-pr", huge], good)
    res.check("--require-pr refuses an argument past the integer conversion limit with exit 2",
              code == 2 and "  FAIL  usage: " in out, f"{code!r}: {out[:300]}")


def history_cases(tmp, res):
    """Standalone, empty and shallow histories all fail the coverage run."""
    standalone = tmp / "cov-standalone"
    (standalone / "tools").mkdir(parents=True)
    for source in (GATE, GATE.parent / "release_records.py"):
        (standalone / "tools" / source.name).write_text(source.read_text(encoding="utf-8"),
                                                        encoding="utf-8")
    (standalone / LEDGER).write_bytes(b"#1\n")
    code, out = run_gate(standalone)
    res.check("coverage fails a standalone root", code != 0 and "  FAIL  " in out
              and "Traceback" not in out, out)

    empty = tmp / "cov-empty"
    init(empty)
    (empty / LEDGER).write_bytes(b"#1\n")
    git(empty, "add", "-A")
    code, out = run_gate(empty)
    res.check("coverage fails an empty history", code != 0 and "  FAIL  " in out
              and "Traceback" not in out, out)

    src = build(tmp / "deep", ["A (#10)", "B (#11)"], [10])
    shallow = tmp / "shallow"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{src}", str(shallow)],
        check=True, capture_output=True, text=True, timeout=60,
    )
    code, out = run_gate(shallow)
    res.check("a shallow clone must fail closed", code != 0 and "shallow clone" in out, out)

    # An unstaged ledger edit fails coverage until it is staged.
    r = build(tmp / "cov-unstaged", ["A (#10)", "B (#11)"], [10])
    (r / LEDGER).write_bytes(b"#10\n#11\n")
    code, out = run_gate(r)
    res.check("coverage fails while the ledger differs from the index", code != 0, out)
    git(r, "add", "-A")
    code, out = run_gate(r)
    res.check("coverage passes once the ledger is staged", code == 0, out)


@isolated_git_environment()
def main():
    res = Results()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for i, (name, subjects, ledger, expect_fail, expect_text) in enumerate(CASES):
            repo = build(tmp / f"case{i}", subjects, ledger)
            code, out = run_gate(repo)
            failed = code != 0
            ok = failed == expect_fail and (not expect_text or expect_text in out)
            res.check(name, ok, f"exit {code}: {out.strip()[:300]}")

        for i, (name, subjects, shape, ledger, expect_fail, expect_text) in enumerate(SHAPED):
            repo = build(tmp / f"shaped{i}", subjects, ledger)
            code, out = run_gate(shape(repo) or repo)
            texts = (expect_text,) if isinstance(expect_text, str) else expect_text
            ok = (code != 0) == expect_fail and all(t in out for t in texts)
            res.check(name, ok, f"exit {code}: {out.strip()[:300]}")

        try:
            gate = load_gate()
        except Exception as exc:
            res.check("the gate module imports", False, repr(exc))
            gate = None
        groups = [(history_cases, ()), (writer_cases, ()), (require_cases, ()),
                  (transition_cases, ())]
        if gate is not None:
            groups += [(reader_cases, (gate,)), (revision_cases, (gate,)), (seed_cases, (gate,)),
                       (digit_limit_cases, (gate,))]
        for fn, lead in groups:
            try:
                fn(*lead, tmp, res)
            except Exception as exc:  # a crash in a group is a failure, never a pass
                res.check(f"{fn.__name__} ran to completion", False, repr(exc))

    if res.failures:
        print(f"  FAIL  {res.failures} of {res.run} recorded cases for the changelog-coverage gate")
        return 1
    print(f"  ok    {res.run} recorded cases for the changelog-coverage gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
