#!/usr/bin/env python3
"""Cases for scripts/export-site.py, the export of the site/ tree of a commit on main.

Each case builds a throwaway git repository under TMPDIR, with a small site/ that holds pages, a
stylesheet, an executable file, `_headers` and `_redirects`, commits it on `main`, configures a
remote origin (a local path never fetched), points the remote-tracking ref
refs/remotes/origin/main at it as a fetch would, and runs the shipped script
on it with `python3 -I -B` and its hidden --root option. Nothing here reads this repository's own
site/, its git history or the network. Every run of the script has a time limit, so a script that
waits forever is reported as a failure rather than hanging the suite.

EXPORT: a clean tree at the head of main exports exactly the commit's site/ files under
<out>/site/ (the same file list, and the same SHA-256 for every file, as `git ls-tree` and
`git cat-file` give), `_headers` and `_redirects` among them, an executable entry with mode 0755
and the others 0644, and <out>/EXPORTED_FROM outside site/, holding the full commit hash and LF
alone; <out> holds nothing else, not even an extra folder. An older commit on main's first-parent
history, checked out, exports too, and so do a SHA-256 repository, a commit on the main of a
remote named by --remote, a local main behind the remote one, and a repository with a branch
refs/heads/main/<name> but no local main.

REFUSED, each with exit 1, one FAIL line and no <out> created: a modified tracked file, a staged
change, an untracked file (outside site/ too), a commit that is not HEAD, a short or uppercase
hash, a HEAD commit that is not on main, a repository with no remote-tracking main ref, a local
commit on main never pushed, a local main ahead of or diverged from the remote one, a commit
reached only through a merge's second parent, a ref that only begins with the remote main's name
while a branch is named like it, a branch named refs/heads/main while the remote main lacks the
commit, a --remote whose main ref is missing, a --remote that is not a configured remote though
a hand-written refs/remotes/<name>/main holds the commit, a symbolic refs/remotes/origin/main, an
entry named `draft` or `Draft` (a folder or a file) at the top of site/, a symbolic link or a
submodule committed under site/, a file whose working copy differs from the commit, is a
symbolic link, is a FIFO, is a Unix-domain socket or is reached through a folder that is a
symbolic link while git status is told to ignore it, an existing --out (an empty folder
included, also when named with a trailing `/.`, which argparse's path drops), an --out whose
last segment is `..` or empty (`.`, `/` or an empty value), an --out whose parent is missing, an
--out inside the repository (also when named through a symbolic link and `..`), and a commit
with no file under site/. An object format other than SHA-1 or SHA-256 is refused the same way;
git reports no other, so the script's git is stubbed in process to report one. A failure part-way
through the copy removes the folder it created. Between the check of --out and the export, a
parent folder swapped for a symbolic link does not redirect the export, and an entry created at
--out is refused and left as it was. A usage error (no argument, an abbreviated option, a
--remote that is not a plain name) exits 2.

The helpers here are checked too: an extra folder in an export, a folder left after a refusal
(whatever the case is called) and an inherited GIT_DIR are each caught or ignored as they should.

Exit 0 ok, 1 on a finding.
"""
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "export-site.py"
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C",
           "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
           "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
           "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
SITE_FILES = {
    "site/index.html": b"<!doctype html><title>Home</title>\n",
    "site/about/index.html": b"<!doctype html><title>About</title>\n",
    "site/assets/site.css": b":root { --sw: 1 }\n",
    "site/_headers": b"/*\n  X-Content-Type-Options: nosniff\n",
    "site/_redirects": b"/old /new/ 301\n",
    "site/drafts.txt": b"a name that only begins like the draft tree\n",
    "site/bin/tool.sh": b"#!/bin/sh\necho hi\n",
}
EXECUTABLE = "site/bin/tool.sh"
REMOTE_MAIN = "refs/remotes/origin/main"
TIME_LIMIT = 60


def git_env():
    """The environment for git: no inherited GIT_ variable, then the fixed ones above."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    return env


def git_bytes(repo, *args, check=True):
    done = subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", *args], cwd=repo,
                          env=git_env(), capture_output=True)
    if check and done.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.decode(errors='replace')}")
    return done.stdout


def git(repo, *args, check=True):
    return git_bytes(repo, *args, check=check).decode("utf-8", "replace").strip()


def write(repo, files):
    for rel, data in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def add_remote(repo, name="origin"):
    """Configure a remote, as a clone does; its URL is a local path that is never fetched."""
    git(repo, "remote", "add", name, str(repo.parent / f"{name}.git"))


def publish(repo, ref=REMOTE_MAIN, commit="HEAD"):
    """Point a remote-tracking ref at commit, as a fetch of the remote's main would."""
    git(repo, "update-ref", ref, commit)


def make_repo(base, files=SITE_FILES, object_format=None):
    """A repository on main with README.md and files committed, and refs/remotes/origin/main at
    that commit; (repo, head commit)."""
    repo = base / "repo"
    repo.mkdir()
    git(repo, "init", "-q", *([f"--object-format={object_format}"] if object_format else []))
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    add_remote(repo)
    write(repo, {"README.md": b"readme\n", **files})
    if EXECUTABLE in files:
        os.chmod(repo / EXECUTABLE, 0o755)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "site")
    publish(repo)
    return repo, git(repo, "rev-parse", "HEAD")


def commit_readme(repo, text):
    write(repo, {"README.md": text.encode() + b"\n"})
    git(repo, "commit", "-q", "-am", text)
    return git(repo, "rev-parse", "HEAD")


def run(repo, commit, out, *extra, limit=TIME_LIMIT):
    """(exit code, output) of the script; exit None when it ran past the time limit."""
    argv = [sys.executable, "-I", "-B", str(SCRIPT)]
    if commit is not None:
        argv += ["--source-commit", commit]
    if out is not None:
        argv += ["--out", str(out)]
    argv += ["--root", str(repo), *extra]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return None, f"still running after {limit} seconds, so it was stopped"
    return done.returncode, done.stdout + done.stderr


def tree_digests(repo, commit):
    """{path: sha256} of every file the commit holds under site/."""
    names = git(repo, "ls-tree", "-r", "--name-only", commit, "--", "site/").split("\n")
    return {name: hashlib.sha256(git_bytes(repo, "cat-file", "blob", f"{commit}:{name}"))
            .hexdigest() for name in names}


def export_digests(out):
    """({path relative to out: sha256} of every file under out, the set of folders under out,
    the set of entries that are neither)."""
    files, dirs, other = {}, set(), set()
    for path in sorted(out.rglob("*")):
        rel = path.relative_to(out).as_posix()
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            other.add(rel)
        elif path.is_file():
            files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            dirs.add(rel)
    return files, dirs, other


def export_problem(out, want_files):
    """None when out holds exactly want_files and the folders they need; else what differs."""
    files, dirs, other = export_digests(out)
    want_dirs = {parent.as_posix() for rel in want_files
                 for parent in PurePosixPath(rel).parents if parent.as_posix() != "."}
    if files == want_files and dirs == want_dirs and not other:
        return None
    return (f"extra or missing files: {sorted(set(files) ^ set(want_files))}, differing: "
            f"{sorted(k for k in files if files[k] != want_files.get(k))}, extra or missing "
            f"folders: {sorted(dirs ^ want_dirs)}, not files or folders: {sorted(other)}")


def export_cases(failures):
    count = 0
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        out = base / "export"
        code, said = run(repo, head, out)
        count += 1
        if code != 0 or "  ok    " not in said:
            failures.append(f"a clean export at main's head should pass, not exit {code}: {said!r}")
            return count
        want = tree_digests(repo, head)
        want_files = {**want, "EXPORTED_FROM": hashlib.sha256(head.encode() + b"\n").hexdigest()}
        count += 1
        problem = export_problem(out, want_files)
        if problem:
            failures.append(f"the export should hold exactly the commit's site/ files and "
                            f"EXPORTED_FROM, byte for byte; {problem}")
        count += 1
        if (out / "EXPORTED_FROM").read_bytes() != head.encode() + b"\n":
            failures.append("EXPORTED_FROM should hold the full commit hash and LF alone")
        count += 1
        if (out / "site" / "EXPORTED_FROM").exists() or not (out / "EXPORTED_FROM").is_file():
            failures.append("EXPORTED_FROM should sit at the export's root, outside site/")
        count += 1
        for name in ("_headers", "_redirects"):
            if (out / "site" / name).read_bytes() != SITE_FILES[f"site/{name}"]:
                failures.append(f"site/{name} should be carried byte for byte")
        count += 1
        modes = {rel: stat.S_IMODE((out / rel).stat().st_mode) for rel in want}
        bad_modes = {rel: oct(m) for rel, m in modes.items()
                     if m != (0o755 if rel == EXECUTABLE else 0o644)}
        if bad_modes:
            failures.append(f"exported modes should be 0755 for a 100755 entry and 0644 "
                            f"otherwise: {bad_modes}")
        # An older commit on main's first-parent history, checked out, exports its own tree.
        write(repo, {"site/index.html": b"<!doctype html><title>Home 2</title>\n"})
        git(repo, "commit", "-q", "-am", "second")
        publish(repo)
        git(repo, "checkout", "-q", "--detach", head)
        older = base / "older"
        code, said = run(repo, head, older)
        count += 1
        problem = None if code != 0 else export_problem(older, want_files)
        if code != 0 or problem:
            failures.append(f"an older commit of main, checked out clean, should export exactly "
                            f"its own tree, not exit {code}: {said!r} {problem or ''}")

    # A SHA-256 repository exports, and its EXPORTED_FROM holds the 64-character hash.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base, object_format="sha256")
        out = base / "export"
        code, said = run(repo, head, out)
        count += 1
        if (code != 0 or len(head) != 64
                or (out / "EXPORTED_FROM").read_bytes() != head.encode() + b"\n"
                or export_problem(out, {**tree_digests(repo, head), "EXPORTED_FROM":
                                        hashlib.sha256(head.encode() + b"\n").hexdigest()})):
            failures.append(f"a SHA-256 repository should export with a 64-character "
                            f"EXPORTED_FROM, not exit {code}: {said!r}")
        count += refused(failures, "a 40-character hash in a SHA-256 repository",
                         "full sha256 commit hash", repo, head[:40], base / "export2")

    # The main of the remote named by --remote counts, and origin's is then not needed.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        git(repo, "update-ref", "-d", REMOTE_MAIN)
        add_remote(repo, "upstream")
        publish(repo, "refs/remotes/upstream/main")
        code, said = run(repo, head, base / "export", "--remote", "upstream")
        count += 1
        if code != 0:
            failures.append(f"a commit on refs/remotes/upstream/main should export with "
                            f"--remote upstream, not exit {code}: {said!r}")
        count += refused(failures, "the default remote when only upstream's main exists",
                         "refs/remotes/origin/main does not exist", repo, head, base / "export2")

    # A local main behind the remote one is fine: the commit is on the remote's main.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        commit_readme(repo, "fetched")
        publish(repo)
        git(repo, "reset", "-q", "--hard", head)
        code, said = run(repo, head, base / "export")
        count += 1
        if code != 0:
            failures.append(f"a local main behind refs/remotes/origin/main should export, not "
                            f"exit {code}: {said!r}")

    # A branch refs/heads/main/<name> and no local main: the remote's main alone decides.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        git(repo, "branch", "-q", "-m", "main", "main/topic")
        code, said = run(repo, head, base / "export")
        count += 1
        if code != 0:
            failures.append(f"a branch refs/heads/main/topic should not stand for a missing "
                            f"local main; the commit on refs/remotes/origin/main should export, "
                            f"not exit {code}: {said!r}")
    return count


def refused(failures, label, why, repo, commit, out, *extra, code=1, may_exist=False, limit=None):
    """One refusal case: exit code, and for exit 1 one FAIL line holding why; no out left unless
    may_exist says out existed before the case ran."""
    got, said = run(repo, commit, out, *extra, limit=limit or TIME_LIMIT)
    fail_lines = [line for line in said.splitlines() if line.startswith("  FAIL  ")]
    if got != code or (code == 1 and (len(fail_lines) != 1 or why not in fail_lines[0])):
        failures.append(f"{label}: should be refused with exit {code} and one FAIL line saying "
                        f"{why!r}, not exit {got}: {said!r}")
    elif out is not None and os.path.lexists(out) and not may_exist:
        failures.append(f"{label}: was refused but left {out}")
    return 1


def refusal_cases(failures):
    count = 0
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        out = base / "export"

        # A modified tracked file, a staged change, an untracked file inside and outside site/.
        page = repo / "site" / "index.html"
        page.write_bytes(b"changed\n")
        count += refused(failures, "a modified tracked file", "not clean", repo, head, out)
        git(repo, "add", "site/index.html")
        count += refused(failures, "a staged change", "not clean", repo, head, out)
        git(repo, "reset", "-q", "--hard")
        (repo / "site" / "new.html").write_bytes(b"new\n")
        count += refused(failures, "an untracked file under site/", "not clean", repo, head, out)
        (repo / "site" / "new.html").unlink()
        (repo / "notes.txt").write_bytes(b"x\n")
        count += refused(failures, "an untracked file outside site/", "not clean", repo, head, out)
        (repo / "notes.txt").unlink()

        # The wrong commit: not HEAD, short, uppercase.
        new_head = commit_readme(repo, "second")
        publish(repo)
        count += refused(failures, "a commit that is not HEAD", "not the given commit", repo,
                         head, out)
        count += refused(failures, "a short hash", "full sha1 commit hash", repo,
                         new_head[:12], out)
        count += refused(failures, "an uppercase hash", "full sha1 commit hash", repo,
                         new_head.upper(), out)

        # A HEAD commit that is not on main.
        git(repo, "checkout", "-q", "-b", "feature")
        feature = commit_readme(repo, "feature")
        count += refused(failures, "a HEAD commit that is not on main", "is not on the "
                         "first-parent history", repo, feature, out)
        git(repo, "checkout", "-q", "main")

        # The working copy differs from the commit, is a symbolic link, a FIFO or a Unix-domain
        # socket, while git status is told to ignore it.
        git(repo, "update-index", "--assume-unchanged", "site/index.html")
        page.write_bytes(b"hidden change\n")
        count += refused(failures, "a working copy that differs while git status ignores it",
                         "differs from the commit", repo, new_head, out)
        (base / "same.html").write_bytes(SITE_FILES["site/index.html"])
        page.unlink()
        os.symlink(base / "same.html", page)
        count += refused(failures, "a working copy that is a symbolic link while git status "
                         "ignores it", "reached through a symbolic link", repo, new_head, out)
        page.unlink()
        os.mkfifo(page)
        count += refused(failures, "a working copy that is a FIFO while git status ignores it",
                         "not a regular file in the working tree", repo, new_head, out, limit=20)
        page.unlink()
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            # A socket path is limited to about 108 bytes and TMPDIR can be long, so bind a short
            # relative name from inside the page's folder and change back at once.
            previous = os.getcwd()
            os.chdir(page.parent)
            try:
                sock.bind(page.name)
            finally:
                os.chdir(previous)
            count += refused(failures, "a working copy that is a Unix-domain socket while git "
                             "status ignores it", "not a regular file in the working tree", repo,
                             new_head, out, limit=20)
        page.unlink()
        git(repo, "update-index", "--no-assume-unchanged", "site/index.html")
        git(repo, "checkout", "-q", "--", "site/index.html")
        # A folder on the way to a file is a symbolic link to a copy with the same bytes, while
        # git status is told to ignore the file and the link.
        git(repo, "update-index", "--assume-unchanged", "site/about/index.html")
        (repo / "site" / "about").rename(base / "about-copy")
        os.symlink(base / "about-copy", repo / "site" / "about")
        exclude = repo / ".git" / "info" / "exclude"
        saved_exclude = exclude.read_bytes() if exclude.exists() else None
        write(repo, {".git/info/exclude": (saved_exclude or b"") + b"/site/about\n"})
        count += refused(failures, "a folder on the way to a file that is a symbolic link while "
                         "git status ignores it", "reached through a symbolic link", repo,
                         new_head, out)
        if os.path.isdir(out) and not os.path.islink(out):
            shutil.rmtree(out)  # left only by a script that failed the case above
        (repo / "site" / "about").unlink()
        (base / "about-copy").rename(repo / "site" / "about")
        if saved_exclude is None:
            exclude.unlink()
        else:
            exclude.write_bytes(saved_exclude)
        git(repo, "update-index", "--no-assume-unchanged", "site/about/index.html")

        # The output folder: existing (an empty folder too), a missing parent, inside the repo,
        # inside the repo through a symbolic link followed by `..`.
        out.mkdir()
        count += refused(failures, "an existing empty --out", "already exists", repo, new_head, out,
                         may_exist=True)
        out.rmdir()
        count += refused(failures, "an --out whose parent is missing", "does not exist", repo,
                         new_head, base / "missing" / "export")
        (base / "fresh").mkdir()
        count += refused(failures, "an --out whose last segment is `..`",
                         "does not name a new folder", repo, new_head, f"{base}/fresh/..",
                         may_exist=True)
        # argparse's path drops a trailing `/.`, so this names the existing folder fresh.
        count += refused(failures, "an existing --out named with a trailing `/.`",
                         "already exists", repo, new_head, f"{base}/fresh/.", may_exist=True)
        (base / "fresh").rmdir()
        # An empty last segment: `.`, `/` and an empty value (which argparse's path reads as `.`).
        count += refused(failures, "an --out of `.`", "does not name a new folder", repo,
                         new_head, ".", may_exist=True)
        count += refused(failures, "an --out of `/`", "does not name a new folder", repo,
                         new_head, "/", may_exist=True)
        count += refused(failures, "an empty --out", "does not name a new folder", repo,
                         new_head, "")
        count += refused(failures, "an --out inside the repository", "inside the repository",
                         repo, new_head, repo / "export")
        (base / "outside").mkdir()
        os.symlink(repo / "site", base / "outside" / "link")
        count += refused(failures, "an --out inside the repository through a symbolic link and "
                         "`..`", "inside the repository", repo, new_head,
                         f"{base}/outside/link/../export")
        if os.path.lexists(repo / "export") or os.path.lexists(base / "outside" / "export"):
            failures.append("an --out through a symbolic link and `..` was refused but left a "
                            "folder")
        count += refused(failures, "no arguments", "", repo, None, None, code=2)
        count += refused(failures, "an abbreviated option", "", repo, None, out,
                         "--source", new_head, code=2)
        count += refused(failures, "a --remote that is not a plain name", "", repo, new_head, out,
                         "--remote", "../x", code=2)
        # The checks above refused without touching the tree, so the same state now exports.
        code, said = run(repo, new_head, out)
        count += 1
        if code != 0:
            failures.append(f"after the refusals, the clean tree should export, not exit {code}: "
                            f"{said!r}")

    # A repository with no remote-tracking main ref, though it has a local main.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        git(repo, "update-ref", "-d", REMOTE_MAIN)
        count += refused(failures, "a repository with no remote-tracking main ref",
                         "does not exist, so the commit", repo, head, base / "export")
        add_remote(repo, "upstream")
        count += refused(failures, "a --remote whose main ref is missing",
                         "refs/remotes/upstream/main does not exist", repo, head,
                         base / "export2", "--remote", "upstream")

    # A --remote that git does not list as a configured remote, though a hand-written
    # refs/remotes/<name>/main holds the commit; and a symbolic remote-tracking main.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        publish(repo, "refs/remotes/anything/main", head)
        count += refused(failures, "a --remote that is not a configured remote",
                         "is not a remote configured", repo, head, base / "export",
                         "--remote", "anything")
        git(repo, "checkout", "-q", "-b", "feature")
        feature = commit_readme(repo, "feature only")
        git(repo, "symbolic-ref", REMOTE_MAIN, "refs/heads/feature")
        count += refused(failures, "a symbolic refs/remotes/origin/main pointing at a branch",
                         "is a symbolic ref", repo, feature, base / "export2")

    # A local commit on main, never pushed, with refs/remotes/origin/main present.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        local = commit_readme(repo, "local only")
        count += refused(failures, "a local commit on main never pushed",
                         "not on the first-parent history", repo, local, base / "export")
        # The remote's head checked out while the local main is ahead of it.
        git(repo, "checkout", "-q", "--detach", head)
        count += refused(failures, "a local main ahead of the remote one",
                         "ahead of or diverged", repo, head, base / "export2")
        # The local main diverged: it and the remote's main each have a commit the other lacks.
        git(repo, "checkout", "-q", "-b", "fetched")
        publish(repo, REMOTE_MAIN, commit_readme(repo, "fetched"))
        git(repo, "checkout", "-q", "--detach", head)
        count += refused(failures, "a local main diverged from the remote one",
                         "ahead of or diverged", repo, head, base / "export3")

    # A commit reached only through a merge's second parent.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, _ = make_repo(base)
        git(repo, "checkout", "-q", "-b", "feat")
        write(repo, {"site/index.html": b"ungated intermediate\n"})
        git(repo, "commit", "-q", "-am", "wip")
        wip = git(repo, "rev-parse", "HEAD")
        write(repo, {"site/index.html": b"fixed\n"})
        git(repo, "commit", "-q", "-am", "fix")
        git(repo, "checkout", "-q", "main")
        git(repo, "merge", "-q", "--no-ff", "-m", "merge feat", "feat")
        publish(repo)
        git(repo, "checkout", "-q", "--detach", wip)
        count += refused(failures, "a commit reached only through a merge's second parent",
                         "not on the first-parent history", repo, wip, base / "export")

    # A branch named refs/heads/main, local main renamed to main/x: only the remote counts.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, _ = make_repo(base)
        git(repo, "branch", "-q", "-m", "main", "main/x")
        git(repo, "checkout", "-q", "-b", "feature")
        feature = commit_readme(repo, "feature only")
        git(repo, "update-ref", "refs/heads/refs/heads/main", feature)
        count += refused(failures, "a branch named refs/heads/main holding a commit off the "
                         "remote main", "not on the first-parent history", repo, feature,
                         base / "export")

    # Only refs/remotes/origin/main/x exists, and a branch is named refs/remotes/origin/main.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        git(repo, "update-ref", "-d", REMOTE_MAIN)
        publish(repo, REMOTE_MAIN + "/x", head)
        git(repo, "branch", "-q", "-m", "main", "trunk")
        git(repo, "checkout", "-q", "-b", "feature")
        feature = commit_readme(repo, "feature only")
        git(repo, "update-ref", "refs/heads/" + REMOTE_MAIN, feature)
        count += refused(failures, "a ref that only begins with the remote main's name, and a "
                         "branch named like it", "refs/remotes/origin/main does not exist", repo,
                         feature, base / "export")

    # A draft tree at the top of site/, as a folder or a file, in any case.
    for name in ("site/draft/index.html", "site/Draft"):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            repo, head = make_repo(base, {**SITE_FILES, name: b"draft\n"})
            count += refused(failures, f"a committed {name}", "draft tree", repo, head,
                             base / "export")

    # A symbolic link committed under site/.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo = base / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
        add_remote(repo)
        write(repo, SITE_FILES)
        os.symlink("index.html", repo / "site" / "link.html")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "link")
        publish(repo)
        count += refused(failures, "a symbolic link under site/",
                         "not a regular file in the commit", repo,
                         git(repo, "rev-parse", "HEAD"), base / "export")

    # A submodule committed under site/ (its folder present and empty, as when not checked out).
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head},site/sub")
        git(repo, "commit", "-q", "-m", "submodule")
        publish(repo)
        (repo / "site" / "sub").mkdir()
        count += refused(failures, "a submodule under site/", "not a regular file in the commit",
                         repo, git(repo, "rev-parse", "HEAD"), base / "export")

    # A commit with no file under site/.
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base, {})
        count += refused(failures, "a commit with no file under site/",
                         "holds no file under site/", repo, head, base / "export")
    return count


def load_script():
    spec = importlib.util.spec_from_file_location("export_site", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def close_out(out):
    """Close the checked --out the script returned, when it holds anything to close."""
    if hasattr(out, "close"):
        out.close()


def cleanup_cases(failures):
    """A failure part-way through the copy removes the folder the export created."""
    module = load_script()
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        algorithm, entries = module.check_source(repo, head)
        # The last entry's object id is wrong, so the copy fails after earlier files are written.
        broken = [*entries[:-1], (entries[-1][0], "0" * len(head), entries[-1][2])]
        out = base / "export"
        checked = module.resolve_out(out, repo)
        try:
            module.export(repo, algorithm, head, broken, checked)
            failures.append("an export whose copy fails part-way should raise, not finish")
        except module.Refused as exc:
            if "changed while it was exported" not in str(exc):
                failures.append(f"a copy failing part-way should say the file changed: {exc}")
        finally:
            close_out(checked)
        if os.path.lexists(out):
            failures.append("an export failing part-way should remove the folder it created")
    return 1


def object_format_cases(failures):
    """An object format other than SHA-1 or SHA-256 is refused with one FAIL line, writing
    nothing. Git reports no other format, so the loaded script's git is stubbed to report one."""
    module = load_script()
    real_git = module.git

    def stub_git(root, *args):
        if args == ("rev-parse", "--show-object-format"):
            return b"sha512\n"
        return real_git(root, *args)

    module.git = stub_git
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        out = base / "export"
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = module.main(["--source-commit", head, "--out", str(out), "--root", str(repo)])
        why = "object format 'sha512' is not supported"
        fail_lines = [line for line in said.getvalue().splitlines() if line.startswith("  FAIL  ")]
        if code != 1 or len(fail_lines) != 1 or why not in fail_lines[0]:
            failures.append(f"an unsupported object format: should be refused with exit 1 and "
                            f"one FAIL line saying {why!r}, not exit {code}: {said.getvalue()!r}")
        elif os.path.lexists(out):
            failures.append(f"an unsupported object format: was refused but left {out}")
    return 1


def race_cases(failures):
    """Between the check of --out and the export, a swapped parent folder does not redirect
    the export, and an entry created at --out is refused and left alone."""
    count = 0
    module = load_script()
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        repo, head = make_repo(base)
        algorithm, entries = module.check_source(repo, head)
        # The parent is renamed and a symbolic link to another folder takes its name.
        (base / "parent").mkdir()
        (base / "elsewhere").mkdir()
        checked = module.resolve_out(base / "parent" / "export", repo)
        try:
            (base / "parent").rename(base / "moved")
            os.symlink(base / "elsewhere", base / "parent")
            module.export(repo, algorithm, head, entries, checked)
        except (module.Refused, OSError) as exc:
            failures.append(f"an export whose checked parent was moved should still write to "
                            f"that folder, not fail: {exc!r}")
        finally:
            close_out(checked)
        count += 1
        if os.path.lexists(base / "elsewhere" / "export"):
            failures.append("a parent folder swapped for a symbolic link after the check "
                            "redirected the export away from the folder that was checked")
        elif not (base / "moved" / "export" / "EXPORTED_FROM").is_file():
            failures.append("the export should be written into the parent folder that was "
                            "checked, wherever it has moved")
        # Something takes the --out name after the check: refused, and not replaced.
        out = base / "taken"
        checked = module.resolve_out(out, repo)
        try:
            out.mkdir()
            (out / "keep").write_bytes(b"keep\n")
            module.export(repo, algorithm, head, entries, checked)
            failures.append("an --out created after the check should be refused, not used")
        except module.Refused as exc:
            if "already exists" not in str(exc):
                failures.append(f"an --out created after the check should be refused as "
                                f"existing: {exc}")
        except OSError as exc:
            failures.append(f"an --out created after the check should be refused with a "
                            f"reason, not raise {exc!r}")
        finally:
            close_out(checked)
        count += 1
        if sorted(p.name for p in out.iterdir()) != ["keep"]:
            failures.append("an --out created after the check should be left as it was")
    return count


def helper_cases(failures):
    """The helpers above catch what they are meant to catch."""
    count = 0
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        # export_problem: an extra empty folder in an export is a difference.
        out = base / "export"
        (out / "site").mkdir(parents=True)
        (out / "site" / "a.txt").write_bytes(b"a\n")
        (out / "site" / "empty").mkdir()
        count += 1
        if export_problem(out, {"site/a.txt": hashlib.sha256(b"a\n").hexdigest()}) is None:
            failures.append("the export comparison should report an extra empty folder")
        # refused: a folder left after a refusal is reported whatever the case is called.
        repo, head = make_repo(base)
        seen = []
        refused(seen, "a non-existing parent (helper check)", "already exists", repo, head, out)
        count += 1
        if not any("was refused but left" in line for line in seen):
            failures.append("the refusal helper should report a folder left behind unless the "
                            "case says the folder existed before, whatever its label says")
        # tree_digests: an inherited GIT_DIR does not redirect it to another repository.
        saved = os.environ.get("GIT_DIR")
        os.environ["GIT_DIR"] = str(base / "no-such-repository")
        try:
            digests = tree_digests(repo, head)
        except (RuntimeError, subprocess.SubprocessError) as exc:
            digests = exc
        finally:
            if saved is None:
                del os.environ["GIT_DIR"]
            else:
                os.environ["GIT_DIR"] = saved
        count += 1
        if not isinstance(digests, dict) or "site/index.html" not in digests:
            failures.append(f"tree_digests should ignore an inherited GIT_DIR: {digests!r}")
    return count


def main():
    failures = []
    try:
        count = (helper_cases(failures) + export_cases(failures) + refusal_cases(failures)
                 + object_format_cases(failures) + cleanup_cases(failures)
                 + race_cases(failures))
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"  FAIL  export-site cases could not run: {exc!r}")
        return 1
    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {count} export-site cases: a clean commit on the first-parent history of "
          f"the remote's main exports its site/ byte for byte with EXPORTED_FROM beside it, and "
          f"every refusal case writes nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
