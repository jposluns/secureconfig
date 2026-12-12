#!/usr/bin/env python3
"""Exercise the suite's actual secrets block against tracked, untracked and denied paths.

The block reads the tracked regular files `git ls-files -z -s -t` lists, each passed to grep as
./PATH. Each case builds a fresh git checkout (or a directory outside any checkout, or a copy with
no .git of its own nested inside another checkout) and runs the block with the suite's own
reporting functions. Untracked files, even unreadable ones, are never read; a tracked symlink or
submodule entry is skipped and named; a tracked regular file grep cannot read, or one missing from
the working tree, fails closed; a tracked regular file that is a symlink on disk, lies beyond a
symlinked directory or is not a regular file on disk (a FIFO or a directory) fails closed without
being read; a skip-worktree entry is skipped and named only when lstat fails with ENOENT or ENOTDIR,
so one under a mode-000 directory (EACCES) or one python3 cannot check is read and fails closed,
and one present on disk is scanned; grep runs in batches (the batch cases lower the batch limit to
1 byte and count grep's calls and paths through a grep shim, and one case at the shipped limit
expects a single call, and a Linux-only case passes a file list past a 128 KiB exec limit); outside
a checkout, in a nested copy, without git, when git ls-files fails or its status trailer is
missing, and when no tracked regular file is listed the block prints one FAIL line and no ok line.
Shim cases define bash functions before the block that shadow printf, python3 or grep, to truncate
the listing, to make the lstat check fail, or to change files after the listing and before grep
reads them. The grep-counting shim refuses re-entry and records it in a file the test checks first,
so a case whose prelude grep calls plain grep fails on that check, even when it expects grep's exit
2 or the prelude discards that call's error and status. Cases that do not count grep calls get no
shim and no guard: there the test renames no grep, so a prelude grep that calls plain grep calls
itself, a fault of that prelude alone. Every case runs and each failing case is reported, so a run
against an older suite names every case it fails. When the test runs as root, only the case for a
skip-worktree entry under a mode-000 directory is skipped, with a line saying so; the other cases
that set a fixture to mode 000 still run, and fail, because that mode does not stop root.
"""
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START = 'echo "== no committed secrets =="'
END = 'echo "== secrets scan fails closed on read errors =="'
READ_ERROR = "cannot complete secrets scan (grep exit 2)"
NO_CHECKOUT = "cannot complete secrets scan: not inside a git checkout"
NOT_TOP = ("cannot complete secrets scan: the suite root is not the top level of its own git"
           " checkout:")
EMPTY = "cannot complete secrets scan: git ls-files lists no tracked regular file to read"
LS_FAILED = "cannot complete secrets scan: git ls-files exited 128:"
LS_TRUNCATED = "cannot complete secrets scan: git ls-files exited missing:"
NO_GIT = "cannot complete secrets scan: git is not installed"
UNSAFE = ("cannot complete secrets scan: a tracked regular file is not a regular file on disk, so"
          " it is not read:")
BATCH_MAX = "secret_batch_max=65536"
# Drop the status trailer the block appends to the listing, as a truncated listing would.
TRUNCATE = ("printf() { if [ \"$1\" = '%s\\0%s\\0' ]; then return 0; fi;"
            " builtin printf \"$@\"; }\n")
# Any commit-shaped object name serves for a gitlink entry; git does not look the object up.
GITLINK = "1" * 40
REENTERED = "grep shim re-entered: a case prelude grep must call command grep"


class GrepShimReentry(AssertionError):
    """A case prelude's grep called plain grep and so re-entered the grep-counting shim."""


def check_reentry(label, reentry_log, output):
    """Fail the case if the shim recorded a re-entry, whatever exit or output the case expects."""
    if reentry_log.exists():
        raise GrepShimReentry((label, REENTERED, output))


def git_env(ceiling):
    """The environment without inherited GIT_ variables or user and system configuration."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CEILING_DIRECTORIES": str(ceiling)})
    return env


def git(args, cwd, env):
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, timeout=30)


def run_case(case, reporting, block):
    """Run one case with fail=0 and fail=1; return the number of runs. Raises AssertionError."""
    (label, files, tracked, removed, blocked, layout, fails, needles, read_error) = case[:9]
    extra = case[9] if len(case) > 9 else {}
    if "batch_max" in extra:
        assert block.count(BATCH_MAX) == 1, (label, f"{BATCH_MAX} is not in the block once")
        block = block.replace(BATCH_MAX, f"secret_batch_max={extra['batch_max']}")
    runs = 0
    with tempfile.TemporaryDirectory() as directory:
        ceiling = Path(directory)
        env = git_env(ceiling)
        if layout == "nested":
            # GIT_CEILING_DIRECTORIES stops discovery before the ceiling itself, so the enclosing
            # checkout sits one level below it.
            outer = ceiling / "outer"
            outer.mkdir()
            git(["init", "-q", "."], outer, env)
            root = outer / "tree"
        else:
            root = ceiling / "tree"
        root.mkdir()
        if layout == "checkout":
            git(["init", "-q", "."], root, env)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        for name, content in extra.get("outside", {}).items():
            (ceiling / name).parent.mkdir(parents=True, exist_ok=True)
            (ceiling / name).write_text(content, encoding="utf-8")
        for name, target in extra.get("symlinks", {}).items():
            os.symlink(target, root / name)
        if tracked:
            git(["add", "--", *tracked], root, env)
        for name in extra.get("gitlinks", ()):
            git(["update-index", "--add", "--cacheinfo", f"160000,{GITLINK},{name}"], root, env)
        for name in extra.get("skip_worktree", ()):
            git(["update-index", "--skip-worktree", "--", name], root, env)
        if extra.get("corrupt_index"):
            (root / ".git/index").write_bytes(b"not an index\n")
        for name in removed:
            (root / name).unlink()
        # Change what is on disk after tracking: an unstaged type change.
        for name, (kind, *target) in extra.get("replace", {}).items():
            path = root / name
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
            if kind == "symlink":
                os.symlink(target[0], path)
            elif kind == "fifo":
                os.mkfifo(path)
            elif kind == "dir":
                path.mkdir()
            elif kind == "file":
                path.write_text("clean\n", encoding="utf-8")
            else:
                raise AssertionError((label, f"unknown replace kind {kind}"))
        modes = []
        try:
            for name in blocked:
                path = root / name
                modes.append((path, path.stat().st_mode))
                path.chmod(0)
                try:
                    if path.is_dir():
                        list(path.iterdir())
                    else:
                        path.read_bytes()
                except PermissionError:
                    pass
                else:
                    raise AssertionError(f"fixture is still readable: {name}")
            prelude = extra.get("prelude", "")
            calls_log = ceiling / "grep-calls.log"
            reentry_log = ceiling / "grep-reentry.log"
            if "grep_calls" in extra:
                # Log each grep call's path count: its arguments after the first --, whatever
                # options come before it, or no-separator when there is no --. Defined after the
                # case's prelude, it wraps a grep function the prelude defined, renamed, rather
                # than being replaced by it. A re-entry is also recorded in a file, which
                # check_reentry() reads, since its message and exit 2 alone can be discarded or
                # match what the case expects. The flag is unset first, so an inherited value
                # cannot trip the guard.
                prelude += (f"secret_test_log={shlex.quote(str(calls_log))}\n"
                            f"secret_test_reentry={shlex.quote(str(reentry_log))}\n"
                            "if declare -F grep > /dev/null; then\n"
                            '  eval "secret_test_$(declare -f grep)"\n'
                            "else\n"
                            '  secret_test_grep() { command grep "$@"; }\n'
                            "fi\n"
                            "unset -v secret_test_in_grep\n"
                            "grep() {\n"
                            '  if [ -n "${secret_test_in_grep-}" ]; then\n'
                            "    builtin printf '%s\\n' re-entered >> \"$secret_test_reentry\"\n"
                            f"    builtin printf '%s\\n' '{REENTERED}' >&2\n"
                            "    return 2\n"
                            "  fi\n"
                            "  local secret_test_in_grep=1\n"
                            "  local secret_test_arg secret_test_paths=no-separator\n"
                            '  for secret_test_arg in "$@"; do\n'
                            '    if [ "$secret_test_paths" != no-separator ]; then\n'
                            "      secret_test_paths=$((secret_test_paths + 1))\n"
                            '    elif [ "$secret_test_arg" = -- ]; then\n'
                            "      secret_test_paths=0\n"
                            "    fi\n"
                            "  done\n"
                            "  builtin printf '%s\\n' \"$secret_test_paths\" >> \"$secret_test_log\"\n"
                            '  secret_test_grep "$@"\n'
                            "}\n")
            run_env = dict(env)
            run_env.update(extra.get("env", {}))
            bash = "bash"
            if extra.get("no_git"):
                # Builtins only: no command, git included, is on PATH.
                bash = shutil.which("bash")
                empty = ceiling / "empty-path"
                empty.mkdir()
                run_env["PATH"] = str(empty)
            for initial in (0, 1):
                script = (f"set -uo pipefail\n{extra.get('ulimit', '')}fail={initial}\n"
                          + reporting + prelude + block + '\nexit "$fail"\n')
                # A new session, so a timeout kills grep too, even one blocked opening a FIFO.
                with subprocess.Popen([bash, "-c", script], cwd=root, env=run_env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                      start_new_session=True) as proc:
                    try:
                        stdout, stderr = proc.communicate(timeout=extra.get("timeout", 30))
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        stdout, stderr = proc.communicate()
                        check_reentry(label, reentry_log, stdout + stderr)
                        raise
                output = stdout + stderr
                check_reentry(label, reentry_log, output)
                assert proc.returncode == int(fails or initial), (label, output)
                for needle in needles:
                    assert needle in output, (label, needle, output)
                for needle in extra.get("absent", ()):
                    assert needle not in output, (label, needle, output)
                assert ("  FAIL  " in output) == fails, (label, output)
                assert ("  ok    " in output) == (not fails), (label, output)
                assert (READ_ERROR in output) == read_error, (label, output)
                if fails:
                    assert output.count("  FAIL  ") == 1, (label, output)
                if "grep_calls" in extra:
                    calls = calls_log.read_text(encoding="utf-8").splitlines()
                    calls_log.unlink()
                    assert calls == list(extra["grep_calls"]), (label, "grep calls", calls)
                runs += 1
        finally:
            for path, mode in reversed(modes):
                path.chmod(mode)
    return runs


def main():
    suite = (ROOT / "tools/run_all_checks.sh").read_text(encoding="utf-8")
    assert suite.count(START) == suite.count(END) == 1, "cannot locate secrets block"
    block = suite.split(START, 1)[1].split(END, 1)[0]
    # Reuse the shipped reporting functions and fail flag as well as the scan.
    reporting = suite.split("fail=0\n", 1)[1].split("\n# Root-level", 1)[0]
    token = "ghp_" + "A" * 36
    # (label, files, tracked, removed after tracking, made unreadable, layout, fails,
    # texts the output must hold, read error expected[, extra fixtures and absent texts])
    cases = [
        ("clean", {"clean.txt": "clean\n"}, ("clean.txt",), (), (), "checkout", False,
         ("no private keys",), False),
        ("empty tracked list", {"local.txt": token}, (), (), (), "checkout", True,
         (EMPTY,), False),
        ("git excluded", {"clean.txt": "clean\n", ".git/hidden": token}, ("clean.txt",), (), (),
         "checkout", False, ("no private keys",), False),
        ("tracked secret", {"key.txt": token}, ("key.txt",), (), (), "checkout", True,
         ("./key.txt:1:",), False),
        ("tracked secrets", {"site/key": token, "plugin/key": token, "clean.txt": "clean\n"},
         ("site/key", "plugin/key", "clean.txt"), (), (), "checkout", True,
         ("./plugin/key:1:", "./site/key:1:"), False),
        ("dash-led name", {"-e": token}, ("-e",), (), (), "checkout", True, ("./-e:1:",), False),
        ("option-shaped name", {"--help": token}, ("--help",), (), (), "checkout", True,
         ("./--help:1:",), False),
        ("tracked file named -", {"-": token}, ("-",), (), (), "checkout", True, ("./-:1:",),
         False),
        ("unreadable tracked file named -", {"-": "clean\n"}, ("-",), (), ("-",), "checkout",
         True, ("./-: Permission denied",), True),
        ("name with spaces", {"a b c.txt": token}, ("a b c.txt",), (), (), "checkout", True,
         ("./a b c.txt:1:",), False),
        ("name with a newline", {"a\nb.txt": token, "a": "clean\n", "b.txt": "clean\n"},
         ("a\nb.txt", "a", "b.txt"), (), (), "checkout", True,
         ("./a\n          b.txt:1:" + token,), False, {"absent": ("./b.txt:", "./a:")}),
        ("untracked secret", {"clean.txt": "clean\n", "local.txt": token}, ("clean.txt",), (),
         (), "checkout", False, ("no private keys",), False),
        ("ignored secret", {".gitignore": "ignored/\n", "ignored/key": token}, (".gitignore",),
         (), (), "checkout", False, ("no private keys",), False),
        ("unreadable untracked file", {"clean.txt": "clean\n", "locked.txt": "clean\n"},
         ("clean.txt",), (), ("locked.txt",), "checkout", False, ("no private keys",), False),
        ("unreadable untracked directory", {"clean.txt": "clean\n", "locked/hidden": "clean\n"},
         ("clean.txt",), (), ("locked",), "checkout", False, ("no private keys",), False),
        ("unreadable tracked file", {"locked.txt": "clean\n"}, ("locked.txt",), (),
         ("locked.txt",), "checkout", True, ("./locked.txt: Permission denied",), True),
        ("unreadable tracked directory", {"locked/hidden": "clean\n"}, ("locked/hidden",), (),
         ("locked",), "checkout", True, ("./locked/hidden: Permission denied",), True),
        ("hits and read error", {"key.txt": token, "locked/hidden": "clean\n"},
         ("key.txt", "locked/hidden"), (), ("locked",), "checkout", True,
         ("./locked/hidden: Permission denied",), True),
        ("tracked file missing", {"gone.txt": "clean\n", "clean.txt": "clean\n"},
         ("gone.txt", "clean.txt"), ("gone.txt",), (), "checkout", True,
         ("./gone.txt: No such file or directory",), True),
        ("tracked symlinks skipped", {"clean.txt": "clean\n", "dir/inner.txt": "clean\n"},
         ("clean.txt", "dir/inner.txt", "to-dir", "dangling", "outside"), (), (), "checkout",
         False, ("no private keys", "skipped tracked symlink to-dir (not a regular file)",
                 "skipped tracked symlink dangling", "skipped tracked symlink outside"), False,
         {"symlinks": {"to-dir": "dir", "dangling": "nowhere", "outside": "../outside.txt"},
          "outside": {"outside.txt": token}, "absent": ("outside:1:", "ghp_")}),
        ("tracked secret beside a symlink", {"key.txt": token}, ("key.txt", "link"), (), (),
         "checkout", True, ("./key.txt:1:", "skipped tracked symlink link"), False,
         {"symlinks": {"link": "key.txt"}}),
        ("submodule entry skipped", {"clean.txt": "clean\n"}, ("clean.txt",), (), (),
         "checkout", False, ("no private keys", "skipped tracked submodule sub"), False,
         {"gitlinks": ("sub",)}),
        ("only symlinks tracked", {"target.txt": token}, ("link",), (), (), "checkout", True,
         (EMPTY, "skipped tracked symlink link"), False, {"symlinks": {"link": "target.txt"}}),
        ("git ls-files fails", {"key.txt": token}, ("key.txt",), (), (), "checkout", True,
         (LS_FAILED + "\n          fatal: .git/index: ",), False, {"corrupt_index": True}),
        ("not a checkout", {"key.txt": token}, (), (), (), "none", True, (NO_CHECKOUT,), False),
        ("nested copy inside another checkout", {"key.txt": token}, (), (), (), "nested", True,
         (NOT_TOP, "git top level:"), False),
        ("tracked file replaced by a symlink", {"a.txt": "clean\n"}, ("a.txt",), (), (),
         "checkout", True, (UNSAFE, "\n          ./a.txt (symlink on disk: ./a.txt)\n"), False,
         {"replace": {"a.txt": ("symlink", "../outside.txt")},
          "outside": {"outside.txt": token}, "absent": ("ghp_",)}),
        ("tracked file beyond a symlinked directory", {"dir/f.txt": "clean\n"}, ("dir/f.txt",),
         (), (), "checkout", True, (UNSAFE, "./dir/f.txt (symlink on disk: ./dir)"), False,
         {"replace": {"dir": ("symlink", "../outdir")}, "outside": {"outdir/f.txt": token},
          "absent": ("ghp_",)}),
        ("tracked file replaced by a FIFO", {"a.txt": "clean\n", "b.txt": "clean\n"},
         ("a.txt", "b.txt"), (), (), "checkout", True,
         (UNSAFE, "./a.txt (not a regular file on disk)"), False,
         {"replace": {"a.txt": ("fifo",)}}),
        ("sparse entry absent", {"a.txt": "clean\n", "far/f.txt": "clean\n"},
         ("a.txt", "far/f.txt"), ("far/f.txt",), (), "checkout", False,
         ("no private keys", "skipped tracked far/f.txt (skip-worktree, not on disk)"), False,
         {"skip_worktree": ("far/f.txt",)}),
        ("skip-worktree entry present is scanned", {"key.txt": token}, ("key.txt",), (), (),
         "checkout", True, ("./key.txt:1:",), False,
         {"skip_worktree": ("key.txt",), "absent": ("skip-worktree",)}),
        ("skip-worktree entry under a mode-000 directory is read",
         {"a.txt": "clean\n", "locked/key": token}, ("a.txt", "locked/key"), (), ("locked",),
         "checkout", True, ("./locked/key: Permission denied",), True,
         {"skip_worktree": ("locked/key",), "absent": ("skip-worktree",), "not_root": True}),
        ("skip-worktree entry under a file is absent", {"a.txt": "clean\n", "far/f.txt": "clean\n"},
         ("a.txt", "far/f.txt"), (), (), "checkout", False,
         ("no private keys", "skipped tracked far/f.txt (skip-worktree, not on disk)"), False,
         {"skip_worktree": ("far/f.txt",), "replace": {"far": ("file",)}}),
        ("absent skip-worktree entry is read when python3 fails",
         {"a.txt": "clean\n", "far/f.txt": "clean\n"}, ("a.txt", "far/f.txt"), ("far/f.txt",), (),
         "checkout", True, ("./far/f.txt: No such file or directory",), True,
         {"skip_worktree": ("far/f.txt",), "prelude": "python3() { return 127; }\n",
          "absent": ("skip-worktree",)}),
        ("git missing", {"key.txt": token}, ("key.txt",), (), (), "checkout", True, (NO_GIT,),
         False, {"no_git": True}),
        ("truncated listing", {"key.txt": token}, ("key.txt",), (), (), "checkout", True,
         (LS_TRUNCATED,), False, {"prelude": TRUNCATE}),
        ("untracked files change after the listing, before grep",
         {"clean.txt": "clean\n", "__pycache__/x.pyc": "clean\n"}, ("clean.txt",), (), (),
         "checkout", False, ("no private keys",), False,
         {"prelude": "grep() { rm -f __pycache__/x.pyc; : > __pycache__/y.pyc;"
                     ' command grep "$@"; }\n'}),
        ("tracked file removed after the listing, before grep", {"clean.txt": "clean\n", "gone.txt": "clean\n"},
         ("clean.txt", "gone.txt"), (), (), "checkout", True,
         ("./gone.txt: No such file or directory",), True,
         {"prelude": 'grep() { rm -f gone.txt; command grep "$@"; }\n'}),
        ("batched hits", {"a": token, "b": token}, ("a", "b"), (), (), "checkout", True,
         ("./a:1:", "./b:1:"), False, {"batch_max": 1, "grep_calls": ("1", "1")}),
        # git ls-files sorts gone.txt before key.txt, so the read error comes first here.
        ("batched read error then hit", {"key.txt": token, "gone.txt": "clean\n"},
         ("key.txt", "gone.txt"), ("gone.txt",), (), "checkout", True,
         ("./key.txt:1:", "./gone.txt: No such file or directory"), True,
         {"batch_max": 1, "grep_calls": ("1", "1")}),
        ("batched hit then read error", {"a.txt": token, "b.txt": "clean\n"},
         ("a.txt", "b.txt"), ("b.txt",), (), "checkout", True,
         ("./a.txt:1:", "./b.txt: No such file or directory"), True,
         {"batch_max": 1, "grep_calls": ("1", "1")}),
        # The prelude's own grep and the counting shim together: both must run on every call.
        ("batched, tracked file removed before the second batch's grep",
         {"clean.txt": "clean\n", "gone.txt": "clean\n"}, ("clean.txt", "gone.txt"), (), (),
         "checkout", True, ("./gone.txt: No such file or directory",), True,
         {"prelude": 'grep() { rm -f gone.txt; command grep "$@"; }\n', "batch_max": 1,
          "grep_calls": ("1", "1")}),
        ("tracked file replaced by a directory", {"a.txt": "clean\n", "b.txt": "clean\n"},
         ("a.txt", "b.txt"), (), (), "checkout", True,
         (UNSAFE, "./a.txt (not a regular file on disk)"), False,
         {"replace": {"a.txt": ("dir",)}}),
        ("batched clean", {"a": "clean\n", "b": "clean\n", "c": "clean\n"}, ("a", "b", "c"), (),
         (), "checkout", False, ("no private keys",), False,
         {"batch_max": 1, "grep_calls": ("1", "1", "1")}),
        ("unbatched clean at the default limit", {"a": "clean\n", "b": "clean\n", "c": "clean\n"},
         ("a", "b", "c"), (), (), "checkout", False, ("no private keys",), False,
         {"grep_calls": ("3",)}),
        ("shim re-entry flag inherited from the environment", {"a": "clean\n"}, ("a",), (), (),
         "checkout", False, ("no private keys",), False,
         {"grep_calls": ("1",), "env": {"secret_test_in_grep": "1"}}),
    ]
    if sys.platform.startswith("linux"):
        # A 512 KiB stack limit sets the exec limit to Linux's 128 KiB floor; about 170 KB of
        # names exceeds it in one grep, so only a batched scan passes.
        many = {f"{index:03d}" + "n" * 237: "clean\n" for index in range(700)}
        many["key.txt"] = token
        cases.append(("argv past the exec limit", many, tuple(many), (), (), "checkout", True,
                      ("./key.txt:1:",), False, {"ulimit": "ulimit -s 512\n"}))
    count = 0
    failures = []
    as_root = hasattr(os, "geteuid") and os.geteuid() == 0
    for case in cases:
        if as_root and len(case) > 9 and case[9].get("not_root"):
            print(f"  skip  secrets scan case {case[0]}: running as root, which a mode-000"
                  " directory does not stop")
            continue
        try:
            count += run_case(case, reporting, block)
        except (AssertionError, OSError, subprocess.SubprocessError) as exc:
            failures.append(f"{case[0]}: {exc!r}")
    # Self-checks of the counting shim: a prelude grep that calls plain grep must fail the case on
    # the re-entry check itself, rather than recurse until bash crashes or the timeout fires, or
    # pass because the re-entered call's exit 2 or silence matches what the case expects.
    plain = {"prelude": 'grep() { grep "$@"; }\n', "grep_calls": ("1",)}
    masked = 'grep() { grep -q x a 2> /dev/null || true; command grep "$@"; }\n'
    reentries = [
        ("grep shim re-entry", {"a": "clean\n"}, ("a",), (), (), "checkout", False,
         ("no private keys",), False, plain),
        ("grep shim re-entry where grep exit 2 is expected", {"a": "clean\n"}, ("a",), (), (),
         "checkout", True, (READ_ERROR,), True, plain),
        ("grep shim re-entry with its message and status discarded", {"a": "clean\n"}, ("a",),
         (), (), "checkout", False, ("no private keys",), False,
         {"prelude": masked, "grep_calls": ("1",)}),
        ("grep shim re-entry before a timeout", {"a": "clean\n"}, ("a",), (), (), "checkout",
         False, ("no private keys",), False,
         {"prelude": masked.replace("|| true;", "|| true; sleep 10;"), "grep_calls": ("1",),
          "timeout": 2}),
    ]
    for reentry in reentries:
        try:
            run_case(reentry, reporting, block)
        except GrepShimReentry:
            pass
        except (AssertionError, OSError, subprocess.SubprocessError) as exc:
            failures.append(f"{reentry[0]}: a check other than re-entry fired: {exc!r}")
        else:
            failures.append(f"{reentry[0]}: the case passed, so the shim did not refuse re-entry")
    if failures:
        for failure in failures:
            print(f"  FAIL  secrets scan case {failure}")
        return 1
    print(f"  ok    {count} recorded cases for the secrets scan")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, OSError, subprocess.SubprocessError) as exc:
        print(f"  FAIL  secrets scan self-test: {exc}")
        sys.exit(1)
