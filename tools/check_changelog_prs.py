#!/usr/bin/env python3
"""Check that every merged pull request is recorded in the private ledger.

WHAT THIS CATCHES: a merged pull request whose work is never recorded, so the history
cannot be mapped back to the changes that produced it. Eight such pull requests had
accumulated before anyone noticed, and the gap was found by an audit rather than by a
gate. They were all records maintenance, which is why nobody missed them: the changelog
recorded every content change and omitted only its own upkeep.

It also catches a careless measurement of that gap. The first attempt matched a lone
`(#N)` and silently missed `(#38, #41)`, reporting a larger gap than existed. A gate does
not get to be approximately right.

THE PRIVATE LEDGER (changelog PR 3): pull request numbers are recorded in
`tools/changelog_prs.tsv`, not in CHANGELOG.md, so the public changelog no longer has to
carry `#N` references. The ledger is private: `deny<TAB>tools/**` in
export/private-paths.txt keeps it out of the public export. At a committed revision it is
a regular Git blob at mode 100644. It is zero bytes for an empty set; otherwise each row is
exactly ASCII `#[1-9][0-9]*` followed by LF, and the valid rows decode to a set of integers
whatever their order or repetition. Anything else (a blank row, a leading zero, `#0`, a BOM,
a CR, a missing final LF, any other byte) is malformed.

WHAT IT CHECKS by default: every merged pull request must be a row of the indexed ledger.
The ledger is read as `read_ledger` reads it: the working-tree file must be a readable
regular file without executable bits, opened without following a symlink, and its bytes
must equal the stage-0 blob at mode 100644 in the Git index. A commit subject records a
merged pull request in one of two shapes, and the gate reads both:

- a squash merge, whose subject ends in a `(#N)` suffix; the early history used these,
  and pull requests land this way again after the move to squash merges that the
  maintainer's ruling of 2026-11-21 in DECISIONS.md sets out;
- a merge commit, whose subject begins `Merge pull request #N from `; this repository
  merged that way from #299 until that move.

The history holds both shapes, and the gate reads every subject in it whatever its order.

Reading only the first shape left merge-commit pull requests unchecked while the gate
still reported a pass. It still caught #303 and #306, but only because a commit on each
one's branch, which reached main with the merge, ended in that pull request's `(#N)`.
A merge of one branch into another, such as
`Merge remote-tracking branch 'origin/main' into ...`, is neither shape and does not
count, nor does a `#N` anywhere else in a subject. So a squash commit whose subject does
not end in its `(#N)` records no pull request, and this gate does not count it.

SQUASH SUBJECTS AFTER THE LAST MERGE COMMIT: by the maintainer's ruling of 2026-11-23 in
DECISIONS.md, "Infer from history", every first-parent commit of `main` after the newest
one whose subject begins `Merge pull request #N from ` is treated as squash-landed, and its
subject must end in `(#N)`, or this gate fails naming it. Merge commits cannot land after
the move to squash merges, so that newest merge commit marks the switch and no file has to
record it. Commits at or before it are read exactly as above; none of them is required to
end in `(#N)`. If `main` holds no such merge commit, every first-parent commit is treated as
squash-landed.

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

THE ONE EXEMPTION: the highest-numbered merged pull request, even when a lower-numbered
one merged after it, may be missing from the ledger. The exemption covers exactly one: let
a second pull request merge without its row and this gate goes red. The required
`--require-pr` step in .github/workflows/checks.yml grants no exemption, so every ready
pull request carries its own row before it merges.

AFTER LANDING, this gate does not check that each first-parent landing adds exactly its
own row. The changelog plan's frozen core.md does not ask PR 3
for that check. Before merge, `--check-transition` holds a candidate to the base ledger
plus its own number (core.md line 92, in its PR 3 section). After landing, core.md assigns
the check to the merge procedure in its shared test section (core.md line 115), which
verifies each actual landing's first parent, recognized number and committed row before
the next one lands. The default mode stays a membership check with the one exemption
above (core.md line 93).

WHY IT FAILS ON A SHALLOW CLONE rather than skipping: `actions/checkout` fetches one
commit by default, and with one commit this gate would find nothing missing and report a
pass. A check whose failure is indistinguishable from its success is the defect this
repository keeps finding, so an unusable history is an error, not a skip. The workflow
sets `fetch-depth: 0` to make the history available. An empty history and a directory that
is not a Git checkout fail the same way.

OTHER MODES, each offline:

- `--require-pr N` validates exactly one positive ASCII decimal without a leading zero and
  requires N in the indexed ledger. It reads no history and no main ref, and grants no
  exemption.
- `--check-transition BASE_REF N` validates N and the indexed candidate ledger, requires N
  in it, then reads the ledger committed at BASE_REF and requires N absent from that base
  set and the candidate set equal to the base set plus N. When BASE_REF's tree has no
  ledger path it prints that the seed audit governs and exits 0; every other base read
  failure fails.
- `--write-ledger N [N ...]` validates the arguments, the stage-0 index entry's mode and the
  working-tree file's type, permissions and bytes, adds the numbers and atomically replaces
  the working-tree file with one row per distinct number in ascending numeric order. It
  never stages; the caller does. Invalid inputs leave the bytes intact.
- `--recognized-at REV` prints, one per line in ascending order, every number the subject
  logic above recognizes in the commits reachable from REV. It writes nothing.
- `--audit-seed BASE_REF N [M ...]` runs `audit_seed` for PR 3's assigned number N and the
  confirmed subject misses M.
- `--release-coverage BOUNDARY TARGET` is pinned interval coverage for a release: with full
  OIDs, full history and the checkout at TARGET, every recognized landing after BOUNDARY up
  to TARGET must be a row of the indexed ledger, then the interval keeps squash form. Commits
  at or before BOUNDARY are not read. tools/run_all_checks.sh runs it in place of the default
  run when RELEASE_BOUNDARY and RELEASE_TARGET are set. Exit 2 when it cannot be evaluated.
- `--print-cutover-pr-sets` prints column (b) of the one-time cutover comparison;
  CONTRIBUTING.md's "Releasing" section gives its options. Exit 2 on any failure.

Every Git call goes through release_records.run_git(), whose module docstring lists its
hardening; the gate needs tools/release_records.py beside it. --print-cutover-pr-sets and
--release-coverage read history only in a fresh repository holding the pinned commits'
objects (THE FRESH REPOSITORY in that docstring), so no grafts file or other local state of
--repo or the checkout changes a first-parent chain.

Exit 0 on a pass, 1 on a finding, 2 on an unusable argument list.
"""

import os
import re
import stat
import subprocess
import sys
from pathlib import Path

# Every Git call below goes through release_records.run_git(), the one hardened wrapper this
# gate shares with tools/check_release.py: replacement objects and lazy fetching off, no
# protocol, no repository hooks.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_records as rr  # noqa: E402

CHANGELOG = "CHANGELOG.md"
LEDGER = "tools/changelog_prs.tsv"

# A squash merge puts the pull request number in the subject, as a parenthesised
# suffix. Anchored at end of line so a number mentioned mid-subject is not a merge.
MERGE_SUFFIX = re.compile(r"\(#(\d+)\)$")

# A merge commit puts it at the start, in the subject GitHub writes. Anchored at start
# of line for the same reason, and requiring ` from ` so a subject that merely begins
# with the phrase is not read as one.
MERGE_COMMIT = re.compile(r"^Merge pull request #(\d+) from ")

# The refs that name `main`, in the order they are tried. CI's checkout with fetch-depth 0
# has the remote-tracking ref; a fresh local repository may have only the branch.
MAIN_REFS = ("refs/remotes/origin/main", "refs/heads/main")

# One ledger row, without its LF, and one pull request number argument. Bytes and an
# explicit ASCII class, so no other Unicode digit can pass.
LEDGER_ROW = re.compile(rb"#[1-9][0-9]*")
NUMBER_ARG = re.compile(r"[1-9][0-9]*")

# The only index mode and Git object type a committed ledger may have.
LEDGER_MODE = "100644"


class LedgerError(ValueError):
    """The ledger cannot be read, or its bytes break the shared format."""


class LedgerPathAbsent(LedgerError):
    """The revision's tree confirmably has no entry at the ledger path."""


class LedgerUnreadable(LedgerError):
    """The revision's tree or the ledger blob could not be read, so nothing was evaluated."""


def run(args, root):
    """The standard output text of one hardened Git call; CalledProcessError on a nonzero
    exit, as a checked subprocess call raises it."""
    if args[:1] != ["git"]:
        raise ValueError(f"run() starts only git, not {args[:1]!r}")
    r = rr.run_git(root, args[1:], timeout=30)
    if r.returncode:
        raise subprocess.CalledProcessError(r.returncode, args,
                                            r.stdout.decode("utf-8", "replace"),
                                            r.stderr.decode("utf-8", "replace"))
    return r.stdout.decode("utf-8")


def git_bytes(root, *args):
    """Run hardened git in root and return (returncode, stdout bytes, stderr text)."""
    r = rr.run_git(root, ["--literal-pathspecs", *args], timeout=30)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace").strip()


def parse_ledger(data):
    """The set of numbers in ledger bytes, or LedgerError naming the first bad row."""
    if not isinstance(data, bytes):
        raise LedgerError("ledger bytes must be bytes")
    if data == b"":
        return frozenset()
    if not data.endswith(b"\n"):
        raise LedgerError(f"{LEDGER}: the last row does not end in LF")
    numbers = set()
    for index, row in enumerate(data[:-1].split(b"\n"), start=1):
        if not LEDGER_ROW.fullmatch(row):
            raise LedgerError(
                f"{LEDGER}: row {index} is {row!r}, not ASCII #N with N a positive decimal "
                "without a leading zero"
            )
        try:
            numbers.add(int(row[1:]))
        except ValueError:
            # Python's integer string conversion limit, not the grammar, refuses this row.
            raise LedgerError(
                f"{LEDGER}: row {index} has {len(row) - 1} digits, more than this Python "
                "converts to an integer"
            ) from None
    return frozenset(numbers)


def format_ledger(numbers):
    """The ledger bytes for a set of numbers: one row per number, ascending."""
    return b"".join(b"#%d\n" % n for n in sorted(set(numbers)))


def parse_number(text):
    """A pull request number from one argument, or LedgerError."""
    if not isinstance(text, str) or not text.isascii() or not NUMBER_ARG.fullmatch(text):
        raise LedgerError(
            f"{text!r} is not a positive ASCII decimal without a leading zero"
        )
    try:
        return int(text)
    except ValueError:
        # Python's integer string conversion limit, not the grammar, refuses this argument.
        raise LedgerError(
            f"a {len(text)}-digit argument is more than this Python converts to an integer"
        ) from None


def _read_working_file(root):
    """The working-tree ledger's bytes: a readable regular file without executable bits,
    opened without following a symlink and without blocking on a FIFO."""
    root = Path(root)
    tools = root / "tools"
    try:
        tools_stat = os.lstat(tools)
    except OSError as exc:
        raise LedgerError(f"{LEDGER}: cannot stat tools/: {exc.strerror}") from None
    if not stat.S_ISDIR(tools_stat.st_mode):
        raise LedgerError(f"{LEDGER}: tools/ is not a directory (a symlink is refused)")
    path = root / LEDGER
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise LedgerError(f"{LEDGER} is missing from the working tree") from None
    except OSError as exc:
        if os.path.islink(path):
            raise LedgerError(f"{LEDGER} is a symlink, not a regular file") from None
        raise LedgerError(f"{LEDGER} cannot be opened: {exc.strerror}") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise LedgerError(f"{LEDGER} is not a regular file")
        if st.st_mode & 0o111:
            raise LedgerError(f"{LEDGER} has an executable bit set (mode {st.st_mode & 0o7777:o})")
        chunks = []
        while True:
            try:
                chunk = os.read(fd, 65536)
            except OSError as exc:
                raise LedgerError(f"{LEDGER} cannot be read: {exc.strerror}") from None
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def index_entry(root):
    """(mode, object id) of the ledger's one stage-0 index entry, or LedgerError."""
    code, out, err = git_bytes(root, "ls-files", "--stage", "-z", "--", LEDGER)
    if code != 0:
        raise LedgerError(f"{LEDGER}: the Git index cannot be read: {err}")
    entries = [e for e in out.split(b"\0") if e]
    if not entries:
        raise LedgerError(f"{LEDGER} has no entry in the Git index (untracked or absent)")
    parsed = []
    for entry in entries:
        meta, _, name = entry.partition(b"\t")
        fields = meta.decode("ascii", "replace").split(" ")
        if name != LEDGER.encode() or len(fields) != 3:
            raise LedgerError(f"{LEDGER}: unexpected index entry {entry!r}")
        parsed.append(fields)
    if len(parsed) != 1 or parsed[0][2] != "0":
        raise LedgerError(f"{LEDGER} is unmerged in the Git index; resolve it to one stage-0 entry")
    mode, oid, _ = parsed[0]
    if mode != LEDGER_MODE:
        raise LedgerError(f"{LEDGER} is at index mode {mode}, not {LEDGER_MODE}")
    return mode, oid


def _blob(root, oid, what):
    code, out, err = git_bytes(root, "cat-file", "blob", oid)
    if code != 0:
        raise LedgerUnreadable(f"{what}: the blob {oid} cannot be read: {err}")
    return out


def read_ledger(root, *, require_git_index=True):
    """The ledger's number set from the working tree.

    By default the stage-0 index entry must be a blob at mode 100644 whose bytes equal the
    working-tree file's. `require_git_index=False` is for direct reader fixtures only.
    """
    data = _read_working_file(root)
    numbers = parse_ledger(data)
    if require_git_index:
        _, oid = index_entry(root)
        if _blob(root, oid, f"{LEDGER} in the index") != data:
            raise LedgerError(
                f"{LEDGER}: the working-tree bytes differ from the indexed blob; stage the file "
                "or restore it"
            )
    return numbers


def resolve_commit(root, rev):
    """The full commit id rev names, or LedgerError."""
    if not isinstance(rev, str) or not rev or rev.startswith("-") or "\0" in rev:
        raise LedgerError(f"{rev!r} is not a usable revision")
    code, out, err = git_bytes(root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if code != 0:
        raise LedgerError(f"{rev!r} does not name a commit{': ' + err if err else ''}")
    return out.decode("ascii").strip()


def ledger_entry_at(root, commit):
    """(mode, type, object id) of the ledger path in commit's tree, or LedgerPathAbsent. In a
    fresh repository this first copies the trees on the path and the ledger blob."""
    rr.materialize(root, commit, LEDGER)
    code, out, err = git_bytes(root, "ls-tree", "-z", "--full-tree", commit, "--", LEDGER)
    if code != 0:
        raise LedgerUnreadable(f"{LEDGER} at {commit[:12]}: the tree cannot be read: {err}")
    entries = [e for e in out.split(b"\0") if e]
    if not entries:
        raise LedgerPathAbsent(f"{commit[:12]} has no {LEDGER} in its tree")
    if len(entries) != 1:
        raise LedgerError(f"{LEDGER} at {commit[:12]}: unexpected tree entries {entries!r}")
    meta, _, name = entries[0].partition(b"\t")
    fields = meta.decode("ascii", "replace").split(" ")
    if name != LEDGER.encode() or len(fields) != 3:
        raise LedgerError(f"{LEDGER} at {commit[:12]}: unexpected tree entry {entries[0]!r}")
    return tuple(fields)


def read_ledger_at(root, rev):
    """The number set of the ledger committed at rev, read through ls-tree and cat-file.

    Raises LedgerError (a ValueError) for an invalid revision, a wrong entry type or mode, an
    unreadable object or malformed rows, and its subtype LedgerPathAbsent when the tree
    confirmably has no ledger path.
    """
    commit = resolve_commit(root, rev)
    mode, kind, oid = ledger_entry_at(root, commit)
    if kind != "blob" or mode != LEDGER_MODE:
        raise LedgerError(
            f"{LEDGER} at {commit[:12]} is a {kind} at mode {mode}, not a blob at {LEDGER_MODE}"
        )
    return parse_ledger(_blob(root, oid, f"{LEDGER} at {commit[:12]}"))


def transition_findings(base, candidate, pr_number):
    """The shared single-PR transition predicate: findings, empty when it holds."""
    findings = []
    if not isinstance(pr_number, int) or isinstance(pr_number, bool) or pr_number < 1:
        return [f"{pr_number!r} is not a positive pull request number"]
    if pr_number in base:
        findings.append(f"#{pr_number} is already in the base ledger, so it is not a fresh row")
    want = set(base) | {pr_number}
    for n in sorted(want - set(candidate)):
        findings.append(f"#{n} is in the base ledger plus #{pr_number} but not in the candidate")
    for n in sorted(set(candidate) - want):
        findings.append(f"#{n} is in the candidate but not in the base ledger plus #{pr_number}")
    return findings


def audit_transition(root, *, base_ref, pr_number):
    """(findings, note) for the single-PR transition from base_ref to the indexed ledger.

    The number and the indexed candidate ledger, with its membership, are checked before
    the base ledger is opened. A base tree with no ledger path returns no findings and a
    note that the seed audit governs; every other base read failure is a finding.
    """
    if not isinstance(pr_number, int) or isinstance(pr_number, bool) or pr_number < 1:
        return [f"{pr_number!r} is not a positive pull request number"], ""
    try:
        candidate = read_ledger(root)
    except LedgerError as exc:
        return [str(exc)], ""
    if pr_number not in candidate:
        return [f"#{pr_number} is not a row of the indexed {LEDGER}"], ""
    try:
        base = read_ledger_at(root, base_ref)
    except LedgerPathAbsent as exc:
        return [], f"{exc}, so the seed audit governs this transition"
    except LedgerError as exc:
        return [f"base {base_ref}: {exc}"], ""
    findings = transition_findings(base, candidate, pr_number)
    note = (f"the indexed {LEDGER} is the base {base_ref[:12]} ledger plus #{pr_number} "
            f"({len(candidate)} rows)")
    return findings, note


def squash_subjects(root, ref):
    """Check the first-parent commits of `main` after its newest merge commit.

    Returns (findings, note). Each finding names a commit treated as squash-landed whose
    subject does not end in `(#N)`. The note says what was checked and, when HEAD is not
    on `main`, that HEAD was skipped.
    """
    in_head = set(run(["git", "rev-list", "HEAD"], root).split())
    on_main = []
    for row in run(["git", "log", "--first-parent", "--format=%H %s", ref], root).splitlines():
        sha, _, subject = row.partition(" ")
        if sha in in_head:
            on_main.append((sha, subject.strip()))
    if not on_main:
        return [f"no first-parent commit of {ref} is in HEAD's history"], ""

    after = on_main
    boundary = None
    for index, (sha, subject) in enumerate(on_main):
        if MERGE_COMMIT.match(subject):
            after, boundary = on_main[:index], subject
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
    if head != on_main[0][0]:
        parents = len(run(["git", "rev-list", "--parents", "-n", "1", "HEAD"], root).split()) - 1
        if parents > 1:
            note += f"; HEAD {head[:12]} is a temporary merge commit not on {ref}, skipped"
        else:
            note += f"; HEAD {head[:12]} is not on {ref}, so commits not on it are skipped"
    return findings, note


def merged_number(subject):
    """The pull request a commit subject records as merged, or None.

    A merge-commit prefix is read first: its number is the one GitHub wrote, whatever
    the branch name after it happens to end with.
    """
    m = MERGE_COMMIT.match(subject) or MERGE_SUFFIX.search(subject)
    return int(m.group(1)) if m else None


def merged_pull_requests(root, rev="HEAD"):
    """Every pull request number a commit subject reachable from rev records as merged,
    with its subject."""
    out = run(["git", "log", "--format=%s", rev, "--"], root)
    found = {}
    for line in out.splitlines():
        number = merged_number(line.strip())
        if number is not None:
            found.setdefault(number, line.strip())
    return found


def recognized_at(root, rev):
    """The set of numbers the subject logic recognizes in the commits reachable from rev."""
    commit = resolve_commit(root, rev)
    try:
        return frozenset(merged_pull_requests(root, commit))
    except subprocess.CalledProcessError as exc:
        raise LedgerError(f"the history of {rev!r} cannot be read: {exc.stderr.strip()}") from None


def audit_seed(root, *, base_ref, pr_number, reconciled_prs=()):
    """Findings for PR 3's seed: the indexed ledger must equal exactly the numbers the
    subject logic recognizes through base_ref, the confirmed subject misses in
    reconciled_prs and PR 3's assigned pr_number. Empty when the seed is exact.

    A confirmed miss the subject logic already recognizes, or an assigned number already
    recognized at the base, is a recognition conflict and a finding, not a pass.
    """
    # Materialised once, so a one-shot iterator is not exhausted by the validation below
    # before the expected set is built from it.
    reconciled_prs = tuple(reconciled_prs)
    findings = []
    for n in (pr_number, *reconciled_prs):
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            findings.append(f"{n!r} is not a positive pull request number")
    if findings:
        return findings
    misses = list(reconciled_prs)
    if len(set(misses)) != len(misses):
        findings.append(f"the confirmed subject misses repeat a number: {sorted(misses)!r}")
    try:
        recognized = recognized_at(root, base_ref)
        ledger = read_ledger(root)
    except LedgerError as exc:
        return [str(exc)]
    if not recognized:
        findings.append(f"no merged pull request is recognized through {base_ref}")
    if pr_number in recognized:
        findings.append(f"the assigned #{pr_number} is already recognized at {base_ref}")
    for n in sorted(set(misses) & recognized):
        findings.append(f"#{n} is recognized from a subject at {base_ref}, so it is not a "
                        "confirmed subject miss")
    if pr_number in misses:
        findings.append(f"the assigned #{pr_number} is also listed as a confirmed subject miss")
    want = set(recognized) | set(misses) | {pr_number}
    for n in sorted(want - ledger):
        findings.append(f"#{n} belongs in the seed but is not a row of the indexed {LEDGER}")
    for n in sorted(ledger - want):
        findings.append(f"#{n} is a row of the indexed {LEDGER} that the seed rule does not admit")
    return findings


# THE INDEX FOR #1 TO #356, by the owner ruling of 2026-12-07 recorded in DECISIONS.md: the
# reviewed index maps each of these numbers to its landing commit on main's first-parent line,
# not to the merge commit id GitHub records for it. The reason the two differ is the
# maintainer-directed trailer-removal rewrite of main on 2026-09-26, recorded in a private
# record of that date. #356 merged just before the rewrite, so main's history through #356's
# landing took new commit ids, and GitHub's merge commit ids for #1 to #356 name the commits
# from before the rewrite, which main's first-parent line does not hold. #67 never merged, so
# 355 numbers are affected. For #356, GitHub records cf0c83f24b68, while main's first-parent
# landing is 1f155c90ca94, with the same committer time. From #357 on, GitHub's merge commit id
# is the landing itself. The stale ids are evidence of the rewrite, not landings: the
# merged-PR records keep them in seed-evidence/merged-prs.txt, and seed-evidence/oid-pair-356.txt
# pairs #356's stale id with its landing. Each entry for #1 to #356 passed to this function
# therefore carries the first-parent landing, which it checks like every other entry.
def audit_seed_index(root, *, seed_commit, seed_ledger_blob, entries):
    """Findings for the reviewed private index of every seed number to its landing OID.

    entries is an iterable of (pr, landing_oid) taken from the merged-PR records,
    independently of subject recognition. The ledger committed at seed_commit must be the
    blob seed_ledger_blob, the index must map exactly its numbers one to one, and each
    landing OID must be a distinct full commit id on seed_commit's first-parent chain (the
    seed commit included).
    """
    findings = []
    try:
        commit = resolve_commit(root, seed_commit)
        mode, kind, oid = ledger_entry_at(root, commit)
        committed = read_ledger_at(root, commit)
    except LedgerError as exc:
        return [str(exc)]
    if oid != seed_ledger_blob:
        findings.append(f"the ledger blob at {commit[:12]} is {oid}, not {seed_ledger_blob}")
    chain = set(run(["git", "rev-list", "--first-parent", commit, "--"], root).split())
    prs, oids = [], []
    for entry in entries:
        try:
            pr, landing = entry
        except (TypeError, ValueError):
            findings.append(f"index entry {entry!r} is not a (pr, landing_oid) pair")
            continue
        if not isinstance(pr, int) or isinstance(pr, bool) or pr < 1:
            findings.append(f"index entry {entry!r} has no positive pull request number")
            continue
        prs.append(pr)
        oids.append(landing)
        if not isinstance(landing, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", landing):
            findings.append(f"#{pr}: landing {landing!r} is not a full lowercase object id")
        elif landing not in chain:
            findings.append(f"#{pr}: landing {landing[:12]} is not on the first-parent chain at "
                            f"or before {commit[:12]}")
    for n in sorted({p for p in prs if prs.count(p) > 1}):
        findings.append(f"#{n} is attributed to more than one landing")
    for o in sorted({o for o in oids if oids.count(o) > 1 and isinstance(o, str)}):
        findings.append(f"landing {o[:12]} is attributed to more than one pull request")
    for n in sorted(committed - set(prs)):
        findings.append(f"#{n} is a committed seed row with no attributed landing")
    for n in sorted(set(prs) - committed):
        findings.append(f"#{n} is attributed but is not a committed seed row")
    return findings


def write_ledger(root, numbers):
    """Add numbers to the working-tree ledger and replace it atomically; return the new set.

    Validates the stage-0 index entry's mode and the working-tree file's type, permissions
    and bytes first, so a failure leaves the bytes intact. Never touches the index.
    """
    numbers = [parse_number(n) if isinstance(n, str) else n for n in numbers]
    if not numbers:
        raise LedgerError("--write-ledger needs at least one number")
    for n in numbers:
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            raise LedgerError(f"{n!r} is not a positive pull request number")
    index_entry(root)
    current = parse_ledger(_read_working_file(root))
    updated = set(current) | set(numbers)
    data = format_ledger(updated)
    path = Path(root) / LEDGER
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        try:
            os.fchmod(fd, 0o644)
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    return frozenset(updated)


# Membership only, with the one exemption. This does not check that each first-parent
# landing added exactly its own row: core.md assigns that post-landing check to the
# merge procedure in its shared test section (core.md line 115), not to this gate.
def coverage(root):
    """The default offline coverage check: (findings, notes)."""
    try:
        inside = run(["git", "rev-parse", "--is-inside-work-tree"], root).strip()
    except (subprocess.CalledProcessError, OSError):
        inside = ""
    if inside != "true":
        return [f"{root} is not a Git checkout, so the merge history cannot be read"], []

    shallow = run(["git", "rev-parse", "--is-shallow-repository"], root).strip()
    if shallow == "true":
        return [
            "the repository is a shallow clone, so the merge history cannot be read; "
            "check out with fetch-depth: 0"
        ], []

    try:
        ledger = read_ledger(root)
    except LedgerError as exc:
        return [str(exc)], []

    try:
        merged = merged_pull_requests(root)
    except subprocess.CalledProcessError:
        merged = {}
    if not merged:
        return [
            "no merged pull request was found in the history; either the history "
            "is unavailable or the merge convention changed"
        ], []

    findings = []
    newest = max(merged)
    for number in sorted(set(merged) - ledger):
        if number == newest:
            continue
        findings.append(f"{LEDGER}: #{number} merged but has no ledger row: {merged[number]}")

    ref = main_ref(root)
    if ref is None:
        findings.append(
            f"neither {' nor '.join(MAIN_REFS)} names a commit, so the first-parent commits "
            "of main after its newest merge commit cannot be checked"
        )
        squash_note = ""
    else:
        squash_findings, squash_note = squash_subjects(root, ref)
        findings.extend(squash_findings)

    exempt = "" if newest in ledger else f", #{newest} exempt as the newest"
    notes = [f"all {len(merged)} merged pull requests have a row in {LEDGER}{exempt}"]
    if squash_note:
        notes.append(squash_note)
    return findings, notes


def main_ref(root):
    """The first ref in MAIN_REFS that names a commit, or None."""
    for ref in MAIN_REFS:
        probe = rr.run_git(root, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                           timeout=30)
        if probe.returncode == 0:
            return ref
    return None


def committed_ledger(root, commit):
    """The committed ledger set at a full commit OID for the release paths: release_records'
    Absent on confirmed path absence, its Finding for a wrong type, mode or malformed rows and
    Unavailable for a tree or blob read failure."""
    try:
        return read_ledger_at(root, commit)
    except LedgerPathAbsent as exc:
        raise rr.Absent(str(exc)) from None
    except LedgerUnreadable as exc:
        raise rr.Unavailable(str(exc)) from None
    except LedgerError as exc:
        raise rr.Finding(str(exc)) from None


def ledger_blob_at(root, commit):
    return ledger_entry_at(root, commit)[2]


def local_final_tags(root):
    """{tag: patch} for every local final tag, or release_records.Unavailable. Any warning on
    the listing, such as Git ignoring a broken tag ref, makes the inventory unreadable, since an
    ignored ref may be a higher final tag."""
    out = rr.git(root, "for-each-ref", "--format=%(refname:strip=2)", "refs/tags/", quiet=True)
    found = {}
    for name in out.decode("utf-8", "replace").splitlines():
        match = rr.FINAL_TAG.fullmatch(name)
        if match:
            found[name] = int(match.group(1))
    return found


def cutover_pr_sets(root, *, baseline_record, boundary, base, head, target, outdir=None):
    """Column (b): (pin lines, the numerically sorted interval PR set). Every invalid input or
    failed computation raises release_records.Finding or Unavailable."""
    problems = rr.location_findings([("--baseline-record", baseline_record)], root, outdir)
    if problems:
        raise rr.Finding(problems[0])
    rr.require_full_history(root)
    record = rr.load_record(baseline_record, "baseline", "--baseline-record")
    with rr.FreshRepository() as fresh:
        return _cutover_pr_sets(root, fresh.fetch(root, [boundary, base, head, target]), record,
                                boundary=boundary, base=base, head=head, target=target)


def _cutover_pr_sets(caller, root, record, *, boundary, base, head, target):
    """Column (b) after the record is read: caller is read only for its tag inventory and the
    recorded tag's peel, and root is the fresh repository holding the pins' objects."""
    for what, oid in (("--boundary", boundary), ("--base", base), ("--head", head),
                      ("--target", target)):
        rr.require_commit(root, oid, what)
    tags = local_final_tags(caller)
    tag = record["last_release_tag"]
    if tag not in tags:
        raise rr.Finding(f"the recorded tag {tag} is not a local final tag")
    highest = max(tags, key=tags.get)
    if tags[highest] != tags[tag]:
        raise rr.Finding(f"the recorded tag {tag} is not the highest local final tag; {highest} is")
    peeled = rr.git(caller, "rev-parse", "--verify",
                    f"refs/tags/{tag}^{{commit}}").decode().strip()
    if peeled != boundary:
        raise rr.Finding(f"{tag} peels to {peeled}, not to --boundary {boundary}")
    parents, _, _ = rr.commit_fields(root, target)
    if not parents or parents[0] != base:
        raise rr.Finding(f"--base {base} is not the first parent of --target {target}")
    if rr.tree_of(root, target) != rr.tree_of(root, head):
        raise rr.Finding(f"the tree of --target {target} differs from the tree of --head {head}")
    chain = rr.first_parent_chain(root, target)
    if boundary not in chain[:-1]:
        raise rr.Finding(f"--boundary {boundary} is not a strict first-parent predecessor of "
                         f"--target {target}")
    _, _, raw = rr.commit_fields(root, boundary)
    boundary_pr = rr.recognized_pr(rr.decode_subject(boundary, raw))
    if boundary_pr != int(record["covered_ledger_row"]):
        raise rr.Finding(f"covered_ledger_row #{record['covered_ledger_row']} is not the PR "
                         f"recognized in the boundary subject ({boundary_pr})")
    try:
        boundary_ledger = committed_ledger(root, boundary)
    except rr.Absent:
        boundary_ledger = None
    if boundary_ledger is not None and int(record["covered_ledger_row"]) not in boundary_ledger:
        raise rr.Finding(f"covered_ledger_row #{record['covered_ledger_row']} is not in the "
                         "committed boundary ledger")
    endpoint = committed_ledger(root, head)
    commits = rr.interval(root, boundary, target)
    prs, _ = rr.interval_set(
        root, boundary_ledger=boundary_ledger, endpoint_ledger=endpoint,
        seed_index=record.get("seed_index"), interval_commits=commits,
        ledger_at=lambda c: committed_ledger(root, c),
        blob_oid_at=lambda c: ledger_blob_at(root, c))
    pins = [f"boundary {boundary}", f"base {base}", f"head {head}", f"target {target}"]
    return pins, sorted(prs)


def release_coverage(root, boundary, target):
    """(findings, notes) for the suite's release coverage: recognized interval PRs in the
    indexed ledger, then interval squash form. Raises release_records.Unavailable when the
    inputs cannot be evaluated."""
    with rr.FreshRepository() as fresh:
        return _release_coverage(root, fresh.fetch(root, [boundary, target]), boundary, target)


def _release_coverage(root, pinned, boundary, target):
    """release_coverage() with every history read in pinned, the fresh repository holding the
    boundary's and target's objects; root, the checkout, is read for its shallow state, HEAD
    and the indexed ledger."""
    for what, oid in (("boundary", boundary), ("target", target)):
        rr.require_commit(pinned, oid, what)
    rr.require_full_history(root)
    head = rr.git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if head != target:
        raise rr.Unavailable(f"the checkout {head} is not the release target {target}")
    if boundary not in rr.first_parent_chain(pinned, target)[:-1]:
        raise rr.Unavailable(f"the boundary {boundary} is not a strict first-parent predecessor "
                             "of the target")
    try:
        ledger = read_ledger(root)
    except LedgerError as exc:
        return [str(exc)], []
    subjects = []
    for oid in rr.interval(pinned, boundary, target):
        _, _, raw = rr.commit_fields(pinned, oid)
        try:
            subjects.append((oid, rr.decode_subject(oid, raw)))
        except rr.Finding as exc:
            return [str(exc)], []
    findings = []
    recognized = [(oid, rr.recognized_pr(s)) for oid, s in subjects]
    for oid, pr in recognized:
        if pr is not None and pr not in ledger:
            findings.append(f"#{pr} ({oid}) landed in the release interval but has no row in "
                            f"the indexed {LEDGER}")
    if findings:
        return findings, []
    findings = [f"{oid} breaks the interval squash form: its subject does not end in (#N)"
                for oid in rr.squash_offenders(subjects)]
    count = sum(1 for _, pr in recognized if pr is not None)
    return findings, [f"release coverage: {count} recognized interval landings from "
                      f"{boundary[:12]} to {target[:12]} have ledger rows and keep squash form"]


def print_cutover_pr_sets(root, args):
    """The --print-cutover-pr-sets CLI: exit 0 with the pins and set, else 2."""
    import argparse
    parser = argparse.ArgumentParser(prog="check_changelog_prs.py --print-cutover-pr-sets")
    for name in ("--repo", "--baseline-record", "--boundary", "--base", "--head", "--target"):
        parser.add_argument(name)
    parser.add_argument("--dir")
    parser.add_argument("--seed-index")
    try:
        opts = parser.parse_args(args)
    except SystemExit:
        return 2
    if opts.seed_index is not None:
        return usage("--seed-index is not accepted; the seed index is read from the "
                     "--baseline-record JSON object's seed_index member")
    missing = [n for n in ("repo", "baseline_record", "boundary", "base", "head", "target")
               if getattr(opts, n) is None]
    if missing:
        return usage("--print-cutover-pr-sets needs " +
                     ", ".join("--" + n.replace("_", "-") for n in missing))
    repo = Path(opts.repo).resolve()
    try:
        pins, prs = cutover_pr_sets(repo, baseline_record=opts.baseline_record,
                                    boundary=opts.boundary, base=opts.base, head=opts.head,
                                    target=opts.target, outdir=opts.dir)
    except (rr.Finding, rr.Unavailable, LedgerError, OSError) as exc:
        print(f"  FAIL  cutover column (b) not computed: {exc}")
        return 2
    for line in pins:
        print(line)
    print("ledger-prs " + (" ".join(f"#{n}" for n in prs) if prs else "none (empty set)"))
    return 0


def report(findings, notes):
    for f in findings:
        print(f"  FAIL  {f}")
    if findings:
        return 1
    for n in notes:
        print(f"  ok    {n}")
    return 0


def usage(message):
    print(f"  FAIL  usage: {message}")
    return 2


def main(argv=None, root=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    root = Path(__file__).resolve().parent.parent if root is None else Path(root)

    if not argv:
        return report(*coverage(root))

    mode, args = argv[0], argv[1:]
    if mode == "--require-pr":
        if len(args) != 1:
            return usage("--require-pr takes exactly one number")
        try:
            n = parse_number(args[0])
        except LedgerError as exc:
            return usage(str(exc))
        try:
            ledger = read_ledger(root)
        except LedgerError as exc:
            return report([str(exc)], [])
        if n not in ledger:
            return report([f"#{n} is not a row of the indexed {LEDGER}"], [])
        return report([], [f"#{n} is a row of the indexed {LEDGER}"])

    if mode == "--check-transition":
        if len(args) != 2:
            return usage("--check-transition takes BASE_REF and one number")
        try:
            n = parse_number(args[1])
        except LedgerError as exc:
            return usage(str(exc))
        findings, note = audit_transition(root, base_ref=args[0], pr_number=n)
        return report(findings, [note] if note else [])

    if mode == "--write-ledger":
        if not args:
            return usage("--write-ledger takes one or more numbers")
        try:
            numbers = [parse_number(a) for a in args]
        except LedgerError as exc:
            return usage(str(exc))
        try:
            updated = write_ledger(root, numbers)
        except (LedgerError, OSError) as exc:
            return report([str(exc)], [])
        return report([], [f"wrote {len(updated)} rows to {LEDGER}; stage it with git add"])

    if mode == "--recognized-at":
        if len(args) != 1:
            return usage("--recognized-at takes exactly one revision")
        try:
            numbers = recognized_at(root, args[0])
        except LedgerError as exc:
            return report([str(exc)], [])
        for n in sorted(numbers):
            print(n)
        return 0

    if mode == "--audit-seed":
        if len(args) < 2:
            return usage("--audit-seed takes BASE_REF, the assigned number and any "
                         "confirmed misses")
        try:
            numbers = [parse_number(a) for a in args[1:]]
        except LedgerError as exc:
            return usage(str(exc))
        findings = audit_seed(root, base_ref=args[0], pr_number=numbers[0],
                              reconciled_prs=tuple(numbers[1:]))
        return report(findings, [f"the indexed {LEDGER} is exactly the seed through {args[0]}"])

    if mode == "--print-cutover-pr-sets":
        return print_cutover_pr_sets(root, args)

    if mode == "--release-coverage":
        if len(args) != 2:
            return usage("--release-coverage takes the full boundary and target OIDs")
        try:
            findings, notes = release_coverage(root, args[0], args[1])
        except rr.Unavailable as exc:
            print(f"  FAIL  release coverage cannot be checked: {exc}")
            return 2
        return report(findings, notes)

    return usage(f"unknown argument {mode!r}")


if __name__ == "__main__":
    sys.exit(main())
