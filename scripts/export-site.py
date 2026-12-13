#!/usr/bin/env python3
"""Export the site/ tree of one commit on main, with a record of that commit, as the content of a
planned export pull request, which is reviewed and merged before the site is deployed.

Usage: python3 -I -B scripts/export-site.py --source-commit <full commit hash> --out <new folder>
       [--remote <name>]

The site is built and gated in this repository, where tools/run_all_checks.sh runs. This script
copies what a commit holds under site/, byte for byte, to <out>/site/, and writes
<out>/EXPORTED_FROM, outside site/, holding one line: the full hash of that commit. Only site/ is
meant to be served, so the record stays outside what is served.

This script cannot prove that the whole suite (tools/run_all_checks.sh, every section) passed on
the commit it exports, so whoever exports must first confirm that it did; only such a commit on
this repository's main may be exported. Of history it checks only that the commit is on the
first-parent history of refs/remotes/<remote>/main and that local main is not ahead of or
diverged from that ref, reading both refs as they stand when it runs. It does not check what
last wrote refs/remotes/<remote>/main (normally a fetch) or which repository the remote is, so
whoever exports must first fetch main from this repository. The list below gives the conditions
for an export, not every refusal: the script also refuses, for example, a path under site/ with
an empty, `.` or `..` segment, and an --out parent folder that cannot be opened or that changes
while it is checked.

A --remote value is a usage error (exit 2, no FAIL line) unless it is one or more segments of
ASCII letters, ASCII digits, `_` and `-` joined by single dots, beginning with an ASCII letter
or digit and not ending in `.lock`. Otherwise the script refuses, printing one FAIL line and
writing nothing, unless all of these hold:
  - the repository's object format is SHA-1 or SHA-256, and --source-commit is a full commit
    hash in lowercase hexadecimal, 40 characters in a SHA-1 repository or 64 in a SHA-256 one;
  - the repository's HEAD is that commit;
  - the remote (--remote, origin by default) is a name that `git remote` lists. Git runs without
    the system and user configuration (see below), so `git remote` lists only remotes set in
    the repository's own configuration or in a file that configuration includes;
  - the remote-tracking ref refs/remotes/<remote>/main exists under exactly that full name, is
    not a symbolic ref, and that commit is on its first-parent history: its tip, its first
    parent, that commit's first parent and so on. A commit reached only through a merge's second
    parent, a local commit never pushed, a branch whose name merely begins with that ref, or a
    branch named like it in another namespace does not count;
  - if the local branch refs/heads/main exists (under exactly that name), it is not ahead of or
    diverged from refs/remotes/<remote>/main: its commit is that ref's commit or an ancestor of
    it;
  - the working tree is clean: `git status --porcelain` lists no change, staged or not, and no
    untracked file (ignored files are not listed and never exported);
  - the commit's site/ holds at least one file, and every entry is a regular file (mode 100644 or
    100755): a symbolic link or a submodule is refused, since the served copy would not be its
    bytes;
  - no entry lies in a draft tree: its first segment under site/, in any case, is `draft`, as
    tools/check_draft.py's in_draft() reads it (the live site carries no /draft/ tree);
  - each file under site/ in the working tree is a regular file, not reached through a symbolic
    link, whose git blob hash equals the commit's, so what is copied is exactly what the commit
    holds whatever attributes or filters the checkout applied. A FIFO, device or other special
    file is refused without waiting on it: the file's type is checked before it is opened, and it
    is opened without blocking;
  - --out names a new folder, its parent folder exists, and the folder does not exist yet and
    lies outside this repository's working tree. argparse reads --out as a path, which drops
    each `.` segment and a trailing `/`, so `new/.` names `new`; the script then refuses a last
    segment that is empty (`--out .`, `--out /` or an empty value) or `..`. The parent is
    resolved first, following symbolic links before any `..` segment as the system does, and is
    opened once, when it is checked; the folder is then created and written through that open
    handle, so a path component swapped later cannot redirect the export.

The files are read from the working tree only after those checks, and each is hashed again as it
is copied. The export folder is created in one step that fails if anything already holds its name
(it is never replaced, and that is refused too); if a step fails after that, the script removes
the folder it created and exits 1. Files are written mode 0644, or 0755 for a
commit entry of mode 100755. Every file the commit holds under site/ is copied, `_headers` and
`_redirects` included, and nothing else is.

Git runs without inherited GIT_ variables, without the system and user configuration, attributes
and global excludes files, with hooks and replace refs off, without optional locks and in the C
locale. Standard library only. No network. Exit 0 on an export, 1 on a refusal, 2 on a usage
error. tools/test_export_site.py runs the export and a case for each refusal in the list above.
It exercises the special-file refusal with a FIFO and a Unix-domain socket, not a device file,
since making one needs privileges, and it reaches the object-format refusal through a stubbed
git, since git reports only SHA-1 or SHA-256.
"""
import argparse
import hashlib
import os
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_draft import in_draft  # noqa: E402  (the one rule for a draft tree under site/)

SITE = "site"
RECORD = "EXPORTED_FROM"
LOCAL_MAIN = "refs/heads/main"
DEFAULT_REMOTE = "origin"
# A remote name: letters, digits, `_` and `-`, in segments joined by single dots.
REMOTE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")
# The commit-entry modes that are regular files, and the file mode each is written with.
FILE_MODES = {"100644": 0o644, "100755": 0o755}
HASH_LENGTHS = {"sha1": 40, "sha256": 64}
FULL_HASH = re.compile(r"[0-9a-f]+")
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}
GIT_OPTIONS = ("--no-replace-objects", "--no-optional-locks", "-c", f"core.hooksPath={os.devnull}",
               "-c", "core.fsmonitor=false", "-c", f"core.attributesFile={os.devnull}",
               "-c", f"core.excludesFile={os.devnull}")
CHUNK = 1 << 20


class Refused(Exception):
    """The export is refused; the message says why, on one line."""


def run_git(root, *args):
    """The finished git process for args, run in root; Refused when git cannot run."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    try:
        return subprocess.run(["git", *GIT_OPTIONS, *args], cwd=root, env=env,
                              capture_output=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Refused(f"git {args[0]} could not run: {exc}") from exc


def first_error(done):
    said = done.stderr.decode("utf-8", "replace").strip().splitlines()
    return said[0] if said else "no message"


def git(root, *args):
    """git's standard output bytes for args, run in root; Refused when git fails."""
    done = run_git(root, *args)
    if done.returncode:
        raise Refused(f"git {args[0]} failed: {first_error(done)}")
    return done.stdout


def exact_ref(root, name, symbolic_ok=True):
    """The commit that the ref with exactly this full name points to, or None when no ref has
    exactly this name. for-each-ref also lists refs below name/, and git's short-name lookup
    would also try names such as refs/heads/<name>, so neither is trusted to match exactly.
    Unless symbolic_ok, a symbolic ref of that name is refused rather than followed."""
    out = git(root, "for-each-ref", "--format=%(objectname) %(symref) %(refname)", name)
    for line in out.splitlines():
        oid, _, rest = line.partition(b" ")
        target, _, refname = rest.partition(b" ")
        if refname == name.encode("ascii"):
            if target and not symbolic_ok:
                shown = target.decode("ascii", "replace")
                raise Refused(f"{name} is a symbolic ref (to {shown!a}), not a remote-tracking "
                              f"ref as a fetch writes it")
            peeled = git(root, "rev-parse", "--verify", "--end-of-options",
                         oid.decode("ascii") + "^{commit}")
            return peeled.decode("ascii").strip()
    return None


def is_ancestor(root, commit, other):
    """True when commit is other or an ancestor of it (both full object ids)."""
    done = run_git(root, "merge-base", "--is-ancestor", commit, other)
    if done.returncode not in (0, 1):
        raise Refused(f"git merge-base failed: {first_error(done)}")
    return done.returncode == 0


def on_first_parent(root, commit, tip):
    """True when commit is tip, tip's first parent, that commit's first parent, and so on."""
    listed = git(root, "rev-list", "--first-parent", tip, "--")
    return commit.encode("ascii") in listed.split()


def blob_hash(algorithm, data):
    """The git blob object id of data in a repository of the given object format."""
    digest = hashlib.new(algorithm)
    digest.update(b"blob %d\0" % len(data))
    digest.update(data)
    return digest.hexdigest()


def site_entries(root, commit):
    """(mode, object id, path under site/) for every entry of the commit's site/ tree."""
    out = git(root, "ls-tree", "-r", "-z", "--full-tree", commit, "--", f"{SITE}/")
    entries = []
    for record in out.split(b"\0"):
        if not record:
            continue
        meta, _, name = record.partition(b"\t")
        mode, kind, oid = meta.decode("ascii").split(" ")
        path = name.decode("utf-8", "surrogateescape")
        rel = PurePosixPath(path).relative_to(SITE)
        if mode not in FILE_MODES or kind != "blob":
            raise Refused(f"{path!a} is not a regular file in the commit (mode {mode}); a "
                          f"symbolic link or a submodule is not exported")
        if in_draft(rel):
            raise Refused(f"{path!a} lies in a draft tree; the live site carries no /draft/ "
                          f"tree (tools/check_draft.py)")
        if any(part in ("", ".", "..") for part in rel.parts):
            raise Refused(f"{path!a} has an empty, `.` or `..` segment")
        entries.append((mode, oid, rel))
    if not entries:
        raise Refused(f"the commit holds no file under {SITE}/")
    return entries


def read_regular(root, rel):
    """The bytes of root/site/rel, refusing a symbolic link anywhere on the way and anything but
    a regular file at the end. The type is checked before the open, and the open never blocks,
    so a FIFO or other special file is refused rather than waited on."""
    shown = (SITE / rel).as_posix()
    path = root
    for part in (SITE, *rel.parts):
        path = path / part
        if path.is_symlink():
            raise Refused(f"{shown!a} is reached through a symbolic link in the working tree")
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode):
        raise Refused(f"{shown!a} is not a regular file in the working tree")
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
             | getattr(os, "O_NOCTTY", 0))
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        if (not stat.S_ISREG(opened.st_mode)
                or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)):
            raise Refused(f"{shown!a} is not a regular file in the working tree")
        chunks = []
        while True:
            chunk = os.read(fd, CHUNK)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks)


def check_source(root, commit, remote=DEFAULT_REMOTE):
    """The (algorithm, entries) to export; Refused unless every rule in the docstring holds."""
    algorithm = git(root, "rev-parse", "--show-object-format").decode("ascii").strip()
    if algorithm not in HASH_LENGTHS:
        raise Refused(f"the repository's object format {algorithm!a} is not supported")
    if len(commit) != HASH_LENGTHS[algorithm] or not FULL_HASH.fullmatch(commit):
        raise Refused(f"--source-commit must be a full {algorithm} commit hash in lowercase "
                      f"hexadecimal ({HASH_LENGTHS[algorithm]} characters)")
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if head != commit:
        raise Refused(f"HEAD is {head}, not the given commit {commit}")
    if remote.encode("ascii") not in git(root, "remote").splitlines():
        raise Refused(f"--remote {remote!a} is not a remote configured in this repository "
                      f"(git remote does not list it)")
    remote_ref = f"refs/remotes/{remote}/main"
    remote_main = exact_ref(root, remote_ref, symbolic_ok=False)
    if remote_main is None:
        raise Refused(f"{remote_ref} does not exist, so the commit cannot be shown to be on main")
    if not on_first_parent(root, commit, remote_main):
        raise Refused(f"the commit {commit} is not on the first-parent history of {remote_ref}")
    local_main = exact_ref(root, LOCAL_MAIN)
    if local_main is not None and not is_ancestor(root, local_main, remote_main):
        raise Refused(f"{LOCAL_MAIN} is ahead of or diverged from {remote_ref}; push or reset "
                      f"it first")
    if git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise Refused("the working tree is not clean: commit, stash or remove every change and "
                      "untracked file first")
    entries = site_entries(root, commit)
    for _, oid, rel in entries:
        if blob_hash(algorithm, read_regular(root, rel)) != oid:
            raise Refused(f"{(SITE / rel).as_posix()!a} in the working tree differs from the "
                          f"commit's copy")
    return algorithm, entries


DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)


class OutFolder:
    """The checked --out: its parent folder, held open from the check on, and the name of the
    new folder to create in it. path is the folder as checked, for messages."""

    def __init__(self, parent_fd, name, path):
        self.parent_fd, self.name, self.path = parent_fd, name, path

    def close(self):
        if self.parent_fd is not None:
            os.close(self.parent_fd)
            self.parent_fd = None


def remove_tree(dir_fd, name):
    """Remove name, a folder this script created in dir_fd, without following symbolic links."""
    fd = os.open(name, DIR_FLAGS, dir_fd=dir_fd)
    try:
        with os.scandir(fd) as found:
            entries = [(entry.name, entry.is_dir(follow_symlinks=False)) for entry in found]
        for entry, is_dir in entries:
            if is_dir:
                remove_tree(fd, entry)
            else:
                os.unlink(entry, dir_fd=fd)
    finally:
        os.close(fd)
    os.rmdir(name, dir_fd=dir_fd)


def write_new(dir_fd, name, data, mode):
    """Create name in dir_fd as a new file holding data, with the given mode."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(name, flags, mode, dir_fd=dir_fd)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        os.fchmod(handle.fileno(), mode)


def export(root, algorithm, commit, entries, out):
    """Write the export into out (an OutFolder), creating its folder in the parent folder held
    open since the check: one mkdir, refused if anything already holds the name."""
    try:
        os.mkdir(out.name, 0o755, dir_fd=out.parent_fd)
    except FileExistsError:
        raise Refused(f"--out {str(out.path)!a} already exists; the export never replaces "
                      f"anything") from None
    try:
        out_fd = os.open(out.name, DIR_FLAGS, dir_fd=out.parent_fd)
        try:
            for mode, oid, rel in entries:
                data = read_regular(root, rel)
                if blob_hash(algorithm, data) != oid:
                    raise Refused(f"{(SITE / rel).as_posix()!a} changed while it was exported")
                fds = [out_fd]
                try:
                    for part in (SITE, *rel.parts[:-1]):
                        try:
                            os.mkdir(part, 0o755, dir_fd=fds[-1])
                        except FileExistsError:
                            pass
                        fds.append(os.open(part, DIR_FLAGS, dir_fd=fds[-1]))
                    write_new(fds[-1], rel.parts[-1], data, FILE_MODES[mode])
                finally:
                    for fd in fds[1:]:
                        os.close(fd)
            write_new(out_fd, RECORD, commit.encode("ascii") + b"\n", 0o644)
        finally:
            os.close(out_fd)
    except BaseException:
        try:
            remove_tree(out.parent_fd, out.name)
        except OSError:
            pass
        raise


def resolve_out(raw, root):
    """The OutFolder for --out raw: its parent resolved as the system resolves it (symbolic
    links before `..`) and opened, with its last segment; Refused unless it is new and outside
    root. The caller closes it."""
    if raw.name in ("", ".", ".."):
        raise Refused(f"--out {str(raw)!a} does not name a new folder")
    parent = raw.parent if raw.is_absolute() else Path.cwd() / raw.parent
    try:
        real_parent = parent.resolve(strict=True)
    except (OSError, RuntimeError):
        real_parent = None
    if real_parent is None or not real_parent.is_dir():
        raise Refused(f"the parent folder of --out {str(raw)!a} does not exist")
    out = real_parent / raw.name
    if out == root or root in out.parents:
        raise Refused(f"--out {str(raw)!a} lies inside the repository's working tree")
    try:
        parent_fd = os.open(real_parent, DIR_FLAGS)
    except OSError as exc:
        raise Refused(f"the parent folder of --out {str(raw)!a} cannot be opened: "
                      f"{exc.strerror}") from None
    try:
        # The handle must be the folder that was resolved and checked, not one swapped in since.
        try:
            same = os.path.samestat(os.fstat(parent_fd), os.stat(real_parent))
        except OSError:
            same = False
        if not same:
            raise Refused(f"the parent folder of --out {str(raw)!a} changed while it was checked")
        try:
            os.lstat(raw.name, dir_fd=parent_fd)
        except FileNotFoundError:
            return OutFolder(parent_fd, raw.name, out)
        raise Refused(f"--out {str(raw)!a} already exists; the export never replaces anything")
    except BaseException:
        os.close(parent_fd)
        raise


def remote_name(value):
    if not REMOTE_NAME.fullmatch(value) or value.endswith(".lock"):
        raise argparse.ArgumentTypeError(f"{value!a} is not a plain remote name")
    return value


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    ap.add_argument("--source-commit", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--remote", type=remote_name, default=DEFAULT_REMOTE)
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    root = args.root.resolve()
    out = None
    try:
        out = resolve_out(args.out, root)
        algorithm, entries = check_source(root, args.source_commit, args.remote)
        export(root, algorithm, args.source_commit, entries, out)
    except Refused as exc:
        print(f"  FAIL  export-site: {exc}")
        return 1
    except OSError as exc:
        print(f"  FAIL  export-site: {exc}")
        return 1
    finally:
        if out is not None:
            out.close()
    print(f"  ok    exported {len(entries)} files of {SITE}/ at {args.source_commit} to "
          f"{str(out.path / SITE)!a}, with {RECORD} beside it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
