"""Shared pieces of the ledger-based release checker and the cutover comparison.

tools/check_release.py and tools/check_changelog_prs.py both import this module, so the private
record rules, private-path location rules, Git commit field framing, subject decoding, pull
request recognition and the interval ledger set are written once.

Errors: Finding is an evaluated failure (the release modes exit 1), and Unavailable is a check
that could not be evaluated (exit 2). The cutover helper exits 2 for both. Standard library
only, deterministic and offline.

THE GIT WRAPPER: run_git() is the one way tools/check_release.py, tools/check_changelog_prs.py
and this module start Git, and git_environment() is the one environment every such call gets.
That environment drops every inherited GIT_ variable, so GIT_DIR, GIT_WORK_TREE,
GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES, GIT_CONFIG_PARAMETERS,
GIT_ALLOW_PROTOCOL and the like cannot redirect or reconfigure a read. It then sets
GIT_CONFIG_NOSYSTEM=1 and GIT_CONFIG_GLOBAL to the empty file os.devnull, so no system or user
configuration is read; GIT_NO_REPLACE_OBJECTS=1 (and --no-replace-objects), so a refs/replace/
ref cannot stand in for a pinned object; GIT_NO_LAZY_FETCH=1, so a missing object is an error
and never a fetch; no terminal prompt; the C locale and UTC. GIT_CONFIG_COUNT carries
GIT_CONFIG_SETTINGS at command scope, which outranks repository-local configuration:
protocol.allow and every named per-protocol key (protocol.file.allow, protocol.ext.allow and the
others in PROTOCOLS) set to never, so no transport opens even where the repository allows one;
core.hooksPath set to /dev/null and core.fsmonitor off, so no repository hook or monitor runs;
core.attributesFile set to /dev/null; and UTF-8 log output.

GIT_GRAFT_FILE is set to the empty file os.devnull, so a caller-side read never follows
$GIT_DIR/info/grafts, and core.commitGraph is off, so no commit-graph file supplies parents.
run_git() also sets GIT_ALLOW_PROTOCOL to the empty list, which outranks every protocol key of
any scope, so a repository-local protocol.<name>.allow cannot enable a remote helper that
PROTOCOLS does not name either.

THE FRESH REPOSITORY: environment and configuration cannot switch off every piece of
repository-local state ($GIT_DIR/info/attributes, local filter and end-of-line configuration,
a commit-graph file, a grafts file in an older Git), so no release, ledger or cutover read and
no archive runs in the caller's repository. FreshRepository creates a bare repository with
`git init --template=` in a private temporary directory made for the run. Every copy into it
is `git pack-objects` in the caller's repository and `git index-pack --stdin` in the fresh
one, both through run_git(), so no transport protocol is opened and index-pack recomputes
every object id from the bytes it receives. The fresh repository has no ref, no info/grafts,
no info/attributes, no hook, no commit-graph and only the configuration `git init` writes, so
none of the caller's local state can apply to a read there.

ONLY WHAT A CHECK READS IS COPIED: fetch() copies the commit objects of the pinned commits'
histories and no tree or blob, which is all a history, subject, date or parent read needs. It
walks the histories by reading each commit's raw object in the caller's repository with one
`git cat-file --batch` through run_git()'s environment, checks that the bytes hash to the OID,
takes the parents from the commit's own parent lines, and packs exactly those commits with
`git pack-objects` without --revs, so no tree is read, not even a commit's root tree, and an
annotated tag given as a pin is copied and peeled. A reader of a path at a commit
(blob_entry(), tree_blobs(), and the ledger and workflow readers of the two checkers) first
calls materialize(), which copies that commit's root tree and each tree on the path one object
at a time, reading every tree in the fresh repository, and then the blob at the path, or the
whole subtree for a folder. So an object no check reads, such as an obsolete ledger blob, an
unrelated blob or a root tree before the boundary, is never copied and cannot decide a result,
even when it is corrupt or missing. An object the caller lacks or cannot read is left out of
the copy and is just as unreadable in the fresh repository, so it fails the check that reads
it, as it fails in the caller; a missing or corrupt commit on a pinned history fails the copy
of the history. fetch(..., whole=True), for the target-tree suite only, copies every object
reachable from the pinned commits, since the suite's gates read history this module does not
enumerate; when one pack of them fails, it
copies every commit and tree and then each readable blob, and when that fails too, every
commit and then each tree and blob the caller can supply, so an unreadable blob or tree is
left out there too rather than stopping the suite before any gate reads it. The caller's
repository is read only for its refs (the tag inventory, a tag's peel, `--main`, HEAD), for
its shallow state, for the index and working tree of the release coverage run, and by the
copies themselves. A failure to create the temporary directory, such as ENOSPC, is Unavailable
at the check that needs it.

The detached target-tree suite tools/check_release.py runs starts with git_environment() too,
in a worktree of its own fresh repository, so every Git process it starts inherits the same
settings and reads no state of the caller's repository; tools/check_release.py builds the
release zips from blobs read by OID with tree_blobs() as well.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading

FULL_OID = re.compile(r"[0-9a-f]{40}", re.ASCII)
FINAL_TAG = re.compile(r"v1\.0\.([0-9]+)", re.ASCII)
PR_TOKEN = re.compile(r"[1-9][0-9]*", re.ASCII)
DATE = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", re.ASCII)
PATH = re.compile(r"[A-Za-z0-9._+@-]+\.md", re.ASCII)
MERGE_PREFIX = re.compile(r"Merge pull request #([1-9][0-9]*) from ", re.ASCII)
SQUASH_SUFFIX = re.compile(r"\(#([1-9][0-9]*)\)\Z", re.ASCII)
LEDGER = "tools/changelog_prs.tsv"
# The UTC epoch seconds of 0001-01-01T00:00:00 and of the first second of year 10000.
FIRST_SECOND = -62135596800
END_SECOND = 253402300800
GIT_ENV = {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "LC_ALL": "C", "TZ": "UTC",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_GRAFT_FILE": os.devnull, "GIT_TERMINAL_PROMPT": "0"}
# Every transport Git names a protocol.<name>.allow key for; each is set to never as well as
# protocol.allow, since a per-protocol key outranks protocol.allow.
PROTOCOLS = ("file", "ext", "git", "http", "https", "ssh", "ftp", "ftps")
GIT_CONFIG_SETTINGS = (
    ("protocol.allow", "never"),
    *((f"protocol.{name}.allow", "never") for name in PROTOCOLS),
    ("core.hooksPath", "/dev/null"), ("core.fsmonitor", "false"),
    ("core.attributesFile", "/dev/null"), ("i18n.logOutputEncoding", "UTF-8"),
    ("log.showSignature", "false"), ("core.quotePath", "false"),
    ("core.commitGraph", "false"), ("advice.graftFileDeprecated", "false"))
GIT_OPTIONS = ("--no-replace-objects",)
# Set on every run_git() call after git_environment(): an empty allow list refuses every
# transport, a remote helper's included, whatever any configuration scope allows.
RUN_GIT_ENV = {"GIT_ALLOW_PROTOCOL": ""}
# Inherited variables whose names start with this are all removed, among them GIT_DIR,
# GIT_WORK_TREE, GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES,
# GIT_CONFIG_PARAMETERS, GIT_CONFIG_COUNT and GIT_ALLOW_PROTOCOL.
GIT_ENV_DROPPED_PREFIX = "GIT_"
GIT_ENV_DROPPED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                   "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_CONFIG_PARAMETERS",
                   "GIT_CONFIG_COUNT", "GIT_ALLOW_PROTOCOL", "GIT_ATTR_SOURCE", "GIT_NAMESPACE")


class Finding(ValueError):
    """An evaluated failure."""


class Unavailable(Exception):
    """A required input could not be read or a Git step failed, so the check was not evaluated."""


class Absent(Finding):
    """A path is confirmably absent from a tree."""


# Records.

class IntToken(int):
    """A JSON integer token; the record rules accept PR numbers only in this form."""


class FloatToken(float):
    """A JSON fraction or exponent token, refused wherever a PR number is required."""


SCHEMAS = {
    "baseline": {"last_release_tag": "tag", "covered_ledger_row": "pr",
                 "seed_index": "?seed_index"},
    "seed_index": {"seed_commit": "oid", "seed_ledger_blob": "oid", "entries": "seed_entries"},
    "seed_entry": {"pr": "pr", "landing_oid": "oid"},
    "cutover": {"rewrite_pr": "pr", "rewrite_commit": "oid"},
    "mapping": {"rewrite_commit": "oid", "changelog_blob": "oid", "entries": "map_entries"},
    "map_entry": {"date": "date", "path": "path", "landing_oids": "oids"},
}


def _int_token(text):
    if not PR_TOKEN.fullmatch(text):
        return ("bad-int", text)
    return IntToken(int(text))


def _no_constant(name):
    raise Finding(f"the nonstandard number {name} is not JSON")


def _lone_surrogate(text):
    """Whether a decoded JSON string holds a lone surrogate, which a `\\uD800`-style escape
    yields and no strict UTF-8 text can."""
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _pairs(pairs):
    seen = {}
    for key, value in pairs:
        if _lone_surrogate(key):
            raise Finding(f"the key {ascii(key)} holds a lone surrogate escape, which is not a "
                          "Unicode scalar value")
        if isinstance(value, str) and _lone_surrogate(value):
            raise Finding(f"the value of the key {ascii(key)} holds a lone surrogate escape, "
                          "which is not a Unicode scalar value")
        if key in seen:
            raise Finding(f"the key {key!r} occurs twice in one object")
        seen[key] = value
    return seen


def read_private_file(path):
    """The bytes of a private record: opened without blocking and checked to be a regular file
    descriptor before it is read. Finding for absence or a nonregular entry, Unavailable for
    another read failure."""
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise Finding(f"{path} does not exist") from None
    except OSError as exc:
        raise Unavailable(f"{path} cannot be opened: {exc.strerror}") from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Finding(f"{path} is not a regular file")
        chunks = []
        while True:
            try:
                chunk = os.read(fd, 65536)
            except OSError as exc:
                raise Unavailable(f"{path} cannot be read: {exc.strerror}") from None
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
    finally:
        os.close(fd)


def parse_record(data, kind, what="record"):
    """Validate one strict UTF-8 JSON object of the given kind and return it as a dict.
    Finding names the first violation."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise Finding(f"{what} starts with a byte order mark")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Finding(f"{what} is not strict UTF-8") from None
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_int=_int_token,
                           parse_float=FloatToken, parse_constant=_no_constant)
    except Finding as exc:
        raise Finding(f"{what}: {exc}") from None
    except ValueError as exc:
        raise Finding(f"{what} is not one JSON value: {exc}") from None
    _check(value, kind, what)
    return value


def _check(value, kind, where):
    schema = SCHEMAS[kind]
    if not isinstance(value, dict):
        raise Finding(f"{where} is not a JSON object")
    for key in sorted(value, key=lambda k: k.encode("utf-8")):
        if key not in schema:
            raise Finding(f"{where} has the unknown key {key!r}")
    for key in sorted(schema, key=lambda k: k.encode("utf-8")):
        rule = schema[key]
        if key not in value:
            if rule.startswith("?"):
                continue
            raise Finding(f"{where} lacks the required key {key!r}")
        _member(value[key], rule.lstrip("?"), f"{where}.{key}")


def _member(value, rule, where):
    if value is None:
        raise Finding(f"{where} is null")
    if rule == "pr":
        if isinstance(value, tuple):
            raise Finding(f"{where} is the integer token {value[1]}, not [1-9][0-9]*")
        if not isinstance(value, IntToken):
            raise Finding(f"{where} is {type(value).__name__} {value!r}, not a JSON integer PR "
                          "number")
        return
    if rule in ("oid", "tag", "date", "path"):
        if not isinstance(value, str):
            raise Finding(f"{where} is not a string")
        pattern = {"oid": FULL_OID, "tag": FINAL_TAG, "date": DATE, "path": PATH}[rule]
        if not pattern.fullmatch(value):
            raise Finding(f"{where} {value!r} does not fully match the {rule} grammar")
        if rule == "date":
            try:
                datetime.date(*(int(part) for part in DATE.fullmatch(value).groups()))
            except ValueError:
                raise Finding(f"{where} {value!r} is not a valid date") from None
        return
    if rule == "seed_index":
        _check(value, "seed_index", where)
        return
    if rule == "oids":
        if not isinstance(value, list) or not value:
            raise Finding(f"{where} is not a nonempty array")
        for i, item in enumerate(value):
            _member(item, "oid", f"{where}[{i}]")
        return
    if rule in ("seed_entries", "map_entries"):
        if not isinstance(value, list):
            raise Finding(f"{where} is not an array")
        entry = "seed_entry" if rule == "seed_entries" else "map_entry"
        for i, item in enumerate(value):
            _check(item, entry, f"{where}[{i}]")
        keys = ([("pr", [e["pr"] for e in value]), ("landing_oid", [e["landing_oid"] for e in value])]
                if entry == "seed_entry"
                else [("(date, path)", [(e["date"], e["path"]) for e in value])])
        for name, items in keys:
            seen = set()
            for item in items:
                if item in seen:
                    raise Finding(f"{where} repeats the {name} {item!r}")
                seen.add(item)
        return
    raise AssertionError(rule)


def load_record(path, kind, what):
    return parse_record(read_private_file(path), kind, what)


# Private input locations.

def _inside(path, directory):
    path_parts = os.path.normpath(path).split(os.sep)
    dir_parts = os.path.normpath(directory).split(os.sep)
    return path_parts[:len(dir_parts)] == dir_parts


def location_findings(private_paths, worktree, outdir):
    """Findings for private input locations, in option order: each path's realpath and lexically
    normalized absolute forms must agree and lie outside both resolved directories."""
    findings = []
    roots = [os.path.realpath(worktree)]
    if outdir is not None:
        roots.append(os.path.realpath(outdir))
    for option, path in private_paths:
        if path is None:
            continue
        lexical = os.path.normpath(os.path.abspath(path))
        resolved = os.path.realpath(path)
        if lexical != resolved:
            findings.append(f"{option} {path}: it resolves to {resolved}, which differs from its "
                            f"lexical form {lexical}")
            continue
        for root in roots:
            if _inside(resolved, root):
                findings.append(f"{option} {path}: it lies inside {root}")
                break
    return findings


# Git.

def git_environment():
    """The one environment every Git call in these tools, and the target-tree suite, gets: the
    caller's environment without any inherited GIT_ variable, with GIT_ENV set and
    GIT_CONFIG_SETTINGS at command scope through GIT_CONFIG_COUNT."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(GIT_ENV_DROPPED_PREFIX)}
    env.update(GIT_ENV)
    env["GIT_CONFIG_COUNT"] = str(len(GIT_CONFIG_SETTINGS))
    for i, (key, value) in enumerate(GIT_CONFIG_SETTINGS):
        env[f"GIT_CONFIG_KEY_{i}"] = key
        env[f"GIT_CONFIG_VALUE_{i}"] = value
    return env


def run_git(root, args, timeout=600, *, input=None, stdin=None, stdout=None, stream=None):
    """The hardened Git call every reader in these tools uses: the CompletedProcess of
    `git <GIT_OPTIONS> <args>` in root with git_environment(), stdout and stderr as bytes.
    input (bytes) or stdin (an open file) feeds standard input, and stdout (an open file), when
    given, receives standard output instead of the result. With stream (an open file for
    standard error) it returns the running process instead, with standard input and output as
    pipes, for a `git cat-file --batch` the caller drives and then closes and waits for. The
    environment is git_environment() with RUN_GIT_ENV. An OSError or TimeoutExpired propagates
    to the caller; on a timeout the process is killed first."""
    env = git_environment()
    env.update(RUN_GIT_ENV)
    piped = stream is not None or input is not None
    proc = subprocess.Popen(["git", *GIT_OPTIONS, *args], cwd=root,
                            stdin=subprocess.PIPE if piped else stdin,
                            stdout=subprocess.PIPE if stdout is None else stdout,
                            stderr=subprocess.PIPE if stream is None else stream, env=env)
    if stream is not None:
        return proc
    with proc:
        try:
            out, err = proc.communicate(input, timeout=timeout)
        except BaseException:
            proc.kill()
            proc.wait()
            raise
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


def git(root, *args, quiet=False):
    """Standard output bytes of a hardened Git call, or Unavailable. With quiet=True any output
    on standard error, such as a warning that a broken ref was ignored, is Unavailable too, even
    when Git exits 0."""
    try:
        done = run_git(root, args)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"git {args[0]} could not run: {exc}") from None
    if done.returncode:
        detail = done.stderr.decode("utf-8", "replace").strip() or f"exit {done.returncode}"
        raise Unavailable(f"git {' '.join(args[:2])} failed: {detail}")
    if quiet and done.stderr.strip():
        detail = done.stderr.decode("utf-8", "replace").strip()
        raise Unavailable(f"git {' '.join(args[:2])} warned, so its output is not trusted: "
                          f"{detail}")
    return done.stdout


def require_full_history(root):
    """Unavailable unless root is a full checkout: not a shallow clone."""
    if git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise Unavailable("the repository is a shallow clone, so full history is missing; this "
                          "needs a full checkout")


class BatchReader:
    """One `git cat-file --batch` in root, started by run_git() with stream, that read() drives
    one object at a time. Its standard error goes to a private file in directory, which
    explain() adds to a problem once the process has ended. Use it as a context manager; a
    failure to start is Unavailable, and the process is killed after 600 seconds."""

    def __init__(self, root, directory):
        self.root = root
        self.directory = directory
        self.errors = self.err = self.proc = self.watchdog = None
        self.detail = ""

    def __enter__(self):
        try:
            fd, self.errors = tempfile.mkstemp(prefix="batch.", suffix=".err", dir=self.directory)
            self.err = os.fdopen(fd, "w+b")
            self.proc = run_git(self.root, ["cat-file", "--batch"], stream=self.err)
        except (OSError, subprocess.SubprocessError) as exc:
            self._remove()
            raise Unavailable(f"git cat-file --batch could not run in {self.root}: "
                              f"{exc}") from None
        self.watchdog = threading.Timer(600, self.proc.kill)
        self.watchdog.daemon = True
        self.watchdog.start()
        return self

    def read(self, oid):
        """(type, bytes) of the object oid, checked to hash to oid, or (None, the problem)."""
        try:
            self.proc.stdin.write(f"{oid}\n".encode("ascii"))
            self.proc.stdin.flush()
            fields = self.proc.stdout.readline().decode("ascii", "replace").split()
            if fields == [oid, "missing"]:
                return None, f"{oid} is missing"
            if len(fields) != 3 or fields[0] != oid or not fields[2].isdigit():
                return None, f"{oid} could not be read"
            kind, size = fields[1], int(fields[2])
            data = self.proc.stdout.read(size + 1)
        except (OSError, ValueError) as exc:
            return None, f"git cat-file --batch stopped at {oid}: {exc}"
        if len(data) != size + 1 or data[-1:] != b"\n":
            return None, f"the {kind} {oid} could not be read"
        body = data[:-1]
        if hashlib.sha1(b"%s %d\0" % (kind.encode("ascii"), size) + body).hexdigest() != oid:
            return None, f"the {kind} {oid} is corrupt: its bytes do not hash to its OID"
        return kind, body

    def __exit__(self, *exc):
        self.watchdog.cancel()
        for pipe in (self.proc.stdin, self.proc.stdout):
            try:
                pipe.close()
            except OSError:
                pass
        try:
            self.proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        try:
            self.err.seek(0)
            self.detail = self.err.read().decode("utf-8", "replace").strip()
        except OSError:
            self.detail = ""
        self._remove()
        return False

    def _remove(self):
        if self.err is not None:
            self.err.close()
        if self.errors is not None and os.path.lexists(self.errors):
            os.unlink(self.errors)

    def explain(self, problem):
        return f"{problem}: {self.detail}" if self.detail else problem


def _links(oid, kind, body, tag_ok):
    """([parent OIDs], None) for a commit's raw bytes, taken from the parent lines right after
    its tree line; ([the named object], None) for an annotated tag when tag_ok; otherwise
    ([], the problem)."""
    if kind != "commit" and not (kind == "tag" and tag_ok):
        return [], f"{oid} is a {kind}, not a commit"
    lines = body.split(b"\n")
    first = b"object " if kind == "tag" else b"tree "
    named = lines[0][len(first):].decode("ascii", "replace")
    if not (lines[0].startswith(first) and FULL_OID.fullmatch(named)):
        return [], f"the {kind} {oid} is corrupt: its first line is not {first.decode()}<oid>"
    if kind == "tag":
        return [named], None
    parents = []
    for line in lines[1:]:
        if not line.startswith(b"parent "):
            break
        parent = line[7:].decode("ascii", "replace")
        if not FULL_OID.fullmatch(parent):
            return [], f"the commit {oid} is corrupt: a parent line is malformed"
        parents.append(parent)
    return parents, None


def _tree_entries(body):
    """[(mode bytes, OID)] of a tree object's raw bytes; ValueError when they are malformed."""
    entries = []
    i = 0
    while i < len(body):
        space = body.index(b" ", i)
        nul = body.index(b"\0", space)
        raw = body[nul + 1:nul + 21]
        if len(raw) != 20:
            raise ValueError("a tree entry is truncated")
        entries.append((body[i:space], raw.hex()))
        i = nul + 21
    return entries


class PinnedPath(str):
    """The fresh repository's path as fetch() returns it: a plain path string that also
    carries its FreshRepository, so materialize() can copy what a reader is about to read."""

    fresh = None


class FreshRepository:
    """THE FRESH REPOSITORY in the module docstring: a bare repository in a private temporary
    directory made for one run, holding only the objects copied from the caller's repository
    that the run's checks read. Use it as a context manager. The directory is created by the
    first fetch(), so a failure to create it is Unavailable at the check that fetches; it is
    removed on exit, any worktree in it included."""

    def __init__(self):
        self.directory = None
        self.path = None
        self.caller = None
        self.active = False
        self.copied = set()
        self.paths = set()
        self.subtrees = set()

    def __enter__(self):
        self.active = True
        return self

    def __exit__(self, *exc):
        if self.directory is not None:
            shutil.rmtree(self.directory, ignore_errors=True)
        self.directory = self.path = self.caller = None
        self.active = False
        return False

    def _create(self):
        if self.directory is None:
            try:
                # mkdtemp makes the directory readable and writable by this account alone.
                self.directory = tempfile.mkdtemp(prefix="release-git.")
            except OSError as exc:
                raise Unavailable(f"the temporary repository for the pinned objects cannot be "
                                  f"created: {exc}") from None
        if self.path is None:
            path = os.path.join(self.directory, "pinned.git")
            git(self.directory, "init", "--quiet", "--bare", "--template=",
                "--object-format=sha1", "--initial-branch=pinned", path)
            self.path = path

    def fetch(self, caller, tips, whole=False):
        """The fresh repository's path, as a PinnedPath, after copying the commit objects of
        the history of each tip that is a full OID of a commit the caller holds, read without
        their trees (_history()); with whole=True, every object reachable from those tips. A
        tip that is not is skipped, so the reader's own check names it as unreadable.
        Unavailable when the temporary directory cannot be created or the copy fails."""
        if not self.active:
            raise Unavailable("the fresh repository was used outside its context")
        if self.caller is not None and self.caller != caller:
            raise Unavailable("one fresh repository copies from one caller repository")
        self._create()
        self.caller = caller
        wanted = [tip for tip in dict.fromkeys(tips)
                  if isinstance(tip, str) and FULL_OID.fullmatch(tip)
                  and git_ok(caller, "cat-file", "-e", f"{tip}^{{commit}}")]
        if wanted and not whole:
            commits, problem = self._history(wanted)
            if not problem:
                # Without --revs, pack-objects packs exactly the listed commit objects and
                # walks nothing, so no tree is read.
                problem = self._transfer([], commits)
            if problem:
                raise Unavailable(f"the commits of the history of {', '.join(wanted)} could not "
                                  f"be copied from {caller}: {problem}")
        elif wanted:
            options = ["--revs", "--missing=allow-any"]
            problem = self._transfer(options, wanted)
            if problem:
                # A blob the caller cannot read stops one whole pack; copy every commit and
                # tree, then each readable blob, so only the unreadable ones are left out.
                problem = self._transfer([*options, "--filter=blob:none"], wanted)
                if not problem:
                    self._complete(wanted)
                else:
                    # A tree the caller cannot read stops that pack too; copy every commit and
                    # each tree and blob the caller can supply.
                    problem = self._readable(wanted)
            if problem:
                raise Unavailable(f"the objects of {', '.join(wanted)} could not be copied from "
                                  f"{caller}: {problem}")
        pinned = PinnedPath(self.path)
        pinned.fresh = self
        return pinned

    def _history(self, tips):
        """([OID of every commit in the history of tips, and of each annotated tag tip], None),
        or ([], the problem): each object's raw bytes are read in the caller's repository with
        one `git cat-file --batch` (BatchReader) and checked to hash to its OID, and a commit's
        parents are taken from its own parent lines, so no tree, graft, replacement, shallow
        file or commit-graph is read. A commit that is missing, is another type, does not hash
        to its OID or has no tree line first is the problem. Unavailable when Git cannot
        run."""
        seen = set(tips)
        todo = list(reversed(tips))
        # A tip, or an object a tag tip names, may be an annotated tag, which is copied and
        # peeled.
        tags = set(tips)
        found = []
        problem = None
        with BatchReader(self.caller, self.directory) as batch:
            while todo:
                oid = todo.pop()
                kind, body = batch.read(oid)
                if kind is None:
                    problem = body
                    break
                named, problem = _links(oid, kind, body, oid in tags)
                if problem is not None:
                    break
                found.append(oid)
                if kind == "tag":
                    tags.update(named)
                for parent in named:
                    if parent not in seen:
                        seen.add(parent)
                        todo.append(parent)
        if problem is not None:
            return [], batch.explain(problem)
        return found, None

    def _readable(self, tips):
        """For the target-tree suite, when no pack of the whole history can be made: copy every
        commit (_history()), then level by level every tree and blob they reach that the caller
        can supply, each tree read in the fresh repository after its copy, so an unreadable
        tree or blob is left out, with whatever only it reaches, rather than stopping the
        suite. None, or the problem with the history."""
        commits, problem = self._history(tips)
        if problem is None:
            problem = self._transfer([], commits)
        if problem is not None:
            return problem
        self.copied.update(commits)
        level = []
        with BatchReader(self.path, self.directory) as batch:
            for oid in commits:
                kind, body = batch.read(oid)
                if kind == "commit" and body[:5] == b"tree ":
                    tree = body[5:45].decode("ascii", "replace")
                    if FULL_OID.fullmatch(tree):
                        level.append(tree)
        level = list(dict.fromkeys(level))
        seen = set(level)
        blobs = []
        while level:
            self._copy(level)
            later = []
            with BatchReader(self.path, self.directory) as batch:
                for tree in level:
                    if tree not in self.copied:
                        continue
                    kind, body = batch.read(tree)
                    try:
                        entries = _tree_entries(body) if kind == "tree" else []
                    except ValueError:
                        continue
                    for mode, oid in entries:
                        if mode == b"160000" or oid in seen:
                            continue
                        seen.add(oid)
                        (later if mode in (b"40000", b"040000") else blobs).append(oid)
            level = later
        self._copy(blobs)
        return None

    def _transfer(self, options, names):
        """Copy with `git pack-objects --stdout -q <options>` fed names, then index-pack in the
        fresh repository: None on success, else the failing step's message. Unavailable when
        either step cannot run or the pack cannot be written."""
        pack = os.path.join(self.directory, "copy.pack")
        try:
            with open(pack, "wb") as out:
                done = run_git(self.caller, ["pack-objects", "--stdout", "-q", *options],
                               input="".join(f"{name}\n" for name in names).encode("ascii"),
                               stdout=out)
            if done.returncode:
                detail = done.stderr.decode("utf-8", "replace").strip()
                return detail or f"pack-objects exit {done.returncode}"
            with open(pack, "rb") as source:
                done = run_git(self.path, ["index-pack", "--stdin"], stdin=source)
            if done.returncode:
                detail = done.stderr.decode("utf-8", "replace").strip()
                return f"the copy could not be indexed: {detail or f'exit {done.returncode}'}"
            return None
        except (OSError, subprocess.SubprocessError) as exc:
            raise Unavailable(f"objects could not be copied from {self.caller}: {exc}") from None
        finally:
            if os.path.lexists(pack):
                os.unlink(pack)

    def _copy(self, oids):
        """Copy each object not copied yet, leaving out each object the caller lacks or cannot
        read, so the reader's own check finds it unreadable."""
        self._split([oid for oid in dict.fromkeys(oids) if oid not in self.copied])

    def _split(self, todo):
        """Copy todo in one pack, or when that fails, each half on its own, down to single
        objects, so every object the caller can supply is copied."""
        if not todo:
            return
        if self._transfer([], todo) is None:
            self.copied.update(todo)
        elif len(todo) > 1:
            self._split(todo[:len(todo) // 2])
            self._split(todo[len(todo) // 2:])

    def _complete(self, names):
        """Once the commits and trees reachable from names are in the fresh repository, copy
        each blob they reach that is still missing there."""
        out = git_ok_output(self.path, "rev-list", "--objects", "--missing=print", *names, "--")
        if out is None:
            return
        self._copy([line[1:] for line in out.decode("ascii", "replace").splitlines()
                    if line.startswith("?") and FULL_OID.fullmatch(line[1:])])

    def _entry(self, tree, name):
        """(type, oid) of the one entry name in tree, read in the fresh repository, or None."""
        done = git_ok_output(self.path, "--literal-pathspecs", "ls-tree", "-z", "--full-tree",
                             tree, "--", name)
        if done is None:
            return None
        entries = [e for e in done.split(b"\0") if e]
        if len(entries) != 1:
            return None
        meta, _, got = entries[0].partition(b"\t")
        fields = meta.decode("ascii", "replace").split(" ")
        if got != name.encode("utf-8") or len(fields) != 3 or not FULL_OID.fullmatch(fields[2]):
            return None
        return fields[1], fields[2]

    def _subtree(self, tree):
        """Copy every object under tree: in one pack, or when that fails, its trees and then
        each readable blob, leaving out what the caller cannot supply."""
        if tree in self.subtrees:
            return
        self.subtrees.add(tree)
        if self._transfer(["--revs", "--missing=allow-any"], [tree]) is None:
            self.copied.add(tree)
        elif self._transfer(["--revs", "--missing=allow-any", "--filter=blob:none"],
                            [tree]) is None:
            self._complete([tree])

    def copy_path(self, commit, path):
        """Copy what reading path at commit needs: the commit's root tree, each tree on the
        path, and the blob at the path or every object under a folder. Each tree is read in the
        fresh repository after its copy. Whatever cannot be copied is left out, so the reader
        reports it; nothing is copied for a commit outside the fresh repository."""
        if self.path is None or (commit, path) in self.paths:
            return
        self.paths.add((commit, path))
        if not isinstance(commit, str) or not FULL_OID.fullmatch(commit):
            return
        data = git_ok_output(self.path, "cat-file", "commit", commit)
        if data is None or not data.startswith(b"tree "):
            return
        kind, oid = "tree", data[5:45].decode("ascii", "replace")
        if not FULL_OID.fullmatch(oid):
            return
        parts = [part for part in path.split("/") if part]
        for part in parts:
            if kind != "tree":
                return
            self._copy([oid])
            found = self._entry(oid, part)
            if found is None:
                return
            kind, oid = found
        if kind == "tree":
            self._subtree(oid)
        elif kind == "blob":
            self._copy([oid])


def materialize(root, commit, path):
    """Before a reader reads path at commit in root: when root is a fresh repository's
    PinnedPath, copy the objects that read needs (FreshRepository.copy_path); otherwise
    nothing, since every object is already there."""
    fresh = getattr(root, "fresh", None)
    if fresh is not None:
        fresh.copy_path(commit, path)


def git_ok_output(root, *args):
    """Standard output bytes of a hardened Git call that exits 0, or None when it exits
    nonzero; Unavailable when it cannot start."""
    try:
        done = run_git(root, args)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"git {args[0]} could not run: {exc}") from None
    return None if done.returncode else done.stdout


def tree_blobs(root, commit, folder):
    """[(path, mode, bytes or None)] for every entry under folder in commit's tree, read with
    ls-tree and then each blob by its OID, so no attribute, filter, end-of-line conversion or
    configuration changes a byte. The mode is Git's: 100644 or 100755 for a regular file,
    120000 for a symbolic link (its bytes are its target) and 160000 for a submodule (None)."""
    materialize(root, commit, folder)
    out = git(root, "ls-tree", "-r", "-z", "--full-tree", commit, "--", folder)
    found = []
    for entry in out.split(b"\0"):
        if not entry:
            continue
        meta, _, name = entry.partition(b"\t")
        fields = meta.decode("ascii", "replace").split(" ")
        if len(fields) != 3 or not name:
            raise Unavailable(f"{folder} at {commit}: unexpected tree entry {entry!r}")
        mode, kind, oid = fields
        try:
            path = name.decode("utf-8")
        except UnicodeDecodeError:
            raise Unavailable(f"{folder} at {commit}: the path {name!r} is not UTF-8") from None
        data = git(root, "cat-file", "blob", oid) if kind == "blob" else None
        found.append((path, mode, data))
    return found


def git_ok(root, *args):
    """Whether a hardened Git call exits 0; Unavailable when it cannot start."""
    try:
        return run_git(root, args).returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"git {args[0]} could not run: {exc}") from None


def require_commit(root, oid, what):
    if not isinstance(oid, str) or not FULL_OID.fullmatch(oid):
        raise Unavailable(f"{what} {oid!r} is not a full 40-character lowercase object id")
    if not git_ok(root, "cat-file", "-e", f"{oid}^{{commit}}"):
        raise Unavailable(f"{what} {oid} is not a readable commit")
    return oid


def tree_of(root, oid):
    """The tree OID a commit records, read from its `tree` header, so the tree object itself
    need not be present."""
    data = git(root, "cat-file", "commit", oid)
    tree = data[5:45].decode("ascii", "replace") if data.startswith(b"tree ") else ""
    if not FULL_OID.fullmatch(tree) or data[45:46] != b"\n":
        raise Unavailable(f"the tree of commit {oid} cannot be read from its header")
    return tree


def first_parent_chain(root, rev):
    """Full OIDs on rev's first-parent chain, oldest first, rev last."""
    out = git(root, "rev-list", "--first-parent", "--reverse", rev, "--").decode("ascii")
    return out.split()


def interval(root, boundary, target):
    """The first-parent interval: boundary excluded, target included, oldest first."""
    out = git(root, "rev-list", "--first-parent", "--reverse", f"{boundary}..{target}", "--")
    return out.decode("ascii").split()


def commit_fields(root, oid):
    """(parent OIDs, committer epoch seconds, raw subject bytes) for one commit, read with NUL
    field framing and UTF-8 output. `git log -1 --no-walk` reads the commit object alone,
    while `git show` would also read its tree, which a fresh repository holds only for the
    commits a check reads paths of."""
    out = git(root, "log", "-1", "--no-walk", "--no-notes", "--format=%P%x00%ct%x00%s%x00",
              oid, "--")
    parts = out.split(b"\0")
    if len(parts) != 4 or parts[3].strip(b"\n"):
        raise Unavailable(f"the fields of commit {oid} are not framed as expected")
    try:
        parents = parts[0].decode("ascii").split()
        seconds = int(parts[1].decode("ascii"))
    except (UnicodeDecodeError, ValueError):
        raise Unavailable(f"the parents or committer time of {oid} cannot be read") from None
    return parents, seconds, parts[2]


def committer_seconds(root, oid):
    """The committer epoch seconds of one commit, without reading its subject or its tree."""
    out = git(root, "log", "-1", "--no-walk", "--no-notes", "--format=%ct", oid, "--")
    try:
        return int(out.decode("ascii").strip())
    except (UnicodeDecodeError, ValueError):
        raise Unavailable(f"the committer time of {oid} cannot be read") from None


def raw_subject(root, oid):
    """The exact subject bytes of one commit, read from the commit object itself rather than
    from Git's %s, which re-encodes the text, strips trailing spaces and joins the lines of a
    multi-line subject. The subject is the message's first paragraph: its lines from the start
    of the message up to the first blank line (only spaces, tabs or a CR) after a nonblank one,
    joined by LF, with no byte stripped or re-encoded."""
    data = git(root, "cat-file", "commit", oid)
    if b"\n\n" not in data:
        return b""
    message = data.split(b"\n\n", 1)[1]
    kept = []
    for line in message.split(b"\n"):
        if not line.strip(b" \t\r") and any(x.strip(b" \t\r") for x in kept):
            break
        kept.append(line)
    while kept and not kept[-1].strip(b" \t\r"):
        kept.pop()
    return b"\n".join(kept)


def decode_subject(oid, raw):
    """The subject as strict UTF-8, or Finding naming the full commit OID."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Finding(f"the subject of {oid} is not strict UTF-8") from None


def recognized_pr(subject):
    """The PR a subject records: the merge prefix first, then a terminal `(#N)`, or None."""
    m = MERGE_PREFIX.match(subject) or SQUASH_SUFFIX.search(subject)
    return int(m.group(1)) if m else None


def utc_date(seconds):
    """`YYYY-MM-DD` for epoch seconds, or None outside years 0001 to 9999."""
    if not FIRST_SECOND <= seconds < END_SECOND:
        return None
    return (datetime.date(1970, 1, 1) + datetime.timedelta(days=seconds // 86400)).isoformat()


def blob_entry(root, commit, path):
    """(mode, type, oid) of path in commit's tree; Absent when confirmably absent."""
    materialize(root, commit, path)
    out = git(root, "ls-tree", "-z", "--full-tree", commit, "--", path)
    entries = [e for e in out.split(b"\0") if e]
    if not entries:
        raise Absent(f"{commit} has no {path}")
    meta, _, name = entries[0].partition(b"\t")
    fields = meta.decode("ascii", "replace").split(" ")
    if len(entries) != 1 or name != path.encode() or len(fields) != 3:
        raise Unavailable(f"{path} at {commit}: unexpected tree entries")
    return tuple(fields)


def regular_blob(root, commit, path):
    """(oid, bytes) of a regular 100644 blob at path, Finding for absence or a wrong type or
    mode, Unavailable for a read failure."""
    mode, kind, oid = blob_entry(root, commit, path)
    if kind != "blob" or mode != "100644":
        raise Finding(f"{path} at {commit} is a {kind} at mode {mode}, not a regular 100644 blob")
    return oid, git(root, "cat-file", "blob", oid)


# The interval ledger set.

def interval_set(root, *, boundary_ledger, endpoint_ledger, seed_index, interval_commits,
                 ledger_at, blob_oid_at):
    """The interval PR set and a note.

    boundary_ledger is the committed boundary ledger set, or None on confirmed absence.
    ledger_at(commit) returns a committed ledger set or raises Absent; blob_oid_at(commit)
    returns the ledger blob id. With a boundary ledger the endpoint must retain its rows and
    a seed index is refused; otherwise the first committed interval ledger is the seed, and the
    seed index adds seed rows indexed to interval landings through the seed.
    """
    if boundary_ledger is not None:
        if seed_index is not None:
            raise Finding("the baseline record has a seed_index, but the boundary has a committed "
                          "ledger")
        lost = sorted(boundary_ledger - endpoint_ledger)
        if lost:
            raise Finding(f"the endpoint ledger drops boundary rows {_numbers(lost)}")
        return endpoint_ledger - boundary_ledger, "boundary ledger subtracted"
    if seed_index is None:
        raise Finding("the boundary has no committed ledger, so the baseline record needs a "
                      "seed_index")
    seed_commit = None
    for commit in interval_commits:
        try:
            seed_set = ledger_at(commit)
        except Absent:
            continue
        seed_commit = commit
        break
    if seed_commit is None:
        raise Finding("no interval commit has a committed ledger to seed from")
    if seed_index["seed_commit"] != seed_commit:
        raise Finding(f"seed_index.seed_commit is {seed_index['seed_commit']}, but the first "
                      f"committed interval ledger is at {seed_commit}")
    if seed_index["seed_ledger_blob"] != blob_oid_at(seed_commit):
        raise Finding(f"seed_index.seed_ledger_blob does not match the ledger blob at "
                      f"{seed_commit}")
    indexed = {int(e["pr"]): e["landing_oid"] for e in seed_index["entries"]}
    if set(indexed) != set(seed_set):
        missing = sorted(set(seed_set) - set(indexed))
        extra = sorted(set(indexed) - set(seed_set))
        raise Finding(f"the seed index does not cover the seed rows exactly (missing "
                      f"{_numbers(missing)}, extra {_numbers(extra)})")
    through_seed = set(first_parent_chain(root, seed_commit))
    for pr in sorted(indexed):
        if indexed[pr] not in through_seed:
            raise Finding(f"seed index #{pr}: landing {indexed[pr]} is not on the first-parent "
                          f"chain through the seed {seed_commit}")
    lost = sorted(seed_set - endpoint_ledger)
    if lost:
        raise Finding(f"the endpoint ledger drops seed rows {_numbers(lost)}")
    landings = set(interval_commits[:interval_commits.index(seed_commit) + 1])
    added = {pr for pr, oid in indexed.items() if oid in landings}
    return (endpoint_ledger - seed_set) | added, f"seeded at {seed_commit}"


def squash_offenders(subjects):
    """Full OIDs of interval commits that break squash form: after the last subject beginning
    with the merge prefix, or throughout when there is none, each subject ends in `(#N)`.
    subjects is [(oid, decoded subject)], oldest first."""
    start = 0
    for i, (_, subject) in enumerate(subjects):
        if MERGE_PREFIX.match(subject):
            start = i + 1
    return [oid for oid, subject in subjects[start:] if not SQUASH_SUFFIX.search(subject)]


def _numbers(numbers):
    return ", ".join(f"#{n}" for n in numbers) or "none"
