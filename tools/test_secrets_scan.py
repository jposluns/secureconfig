#!/usr/bin/env python3
"""Exercise the suite's actual secrets block against tracked, untracked and denied paths.

The block reads the tracked regular files `git ls-files -z -s` lists, each passed to grep as
./PATH. Each case builds a fresh git checkout (or a directory outside any checkout, or a copy with
no .git of its own nested inside another checkout) and runs the block with the suite's own
reporting functions. Untracked files, even unreadable ones, are never read; a tracked symlink or
submodule entry is skipped and named; a tracked regular file grep cannot read, or one missing from
the working tree, fails closed; outside a checkout, in a nested copy, when git ls-files fails and
when no tracked regular file is listed the block prints one FAIL line and no ok line. Every case
runs and each failing case is reported, so a run against an older suite names every case it fails.
"""
import os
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
# Any commit-shaped object name serves for a gitlink entry; git does not look the object up.
GITLINK = "1" * 40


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
            (ceiling / name).write_text(content, encoding="utf-8")
        for name, target in extra.get("symlinks", {}).items():
            os.symlink(target, root / name)
        if tracked:
            git(["add", "--", *tracked], root, env)
        for name in extra.get("gitlinks", ()):
            git(["update-index", "--add", "--cacheinfo", f"160000,{GITLINK},{name}"], root, env)
        if extra.get("corrupt_index"):
            (root / ".git/index").write_bytes(b"not an index\n")
        for name in removed:
            (root / name).unlink()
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
            for initial in (0, 1):
                result = subprocess.run(
                    ["bash", "-c", f"set -uo pipefail\nfail={initial}\n"
                     + reporting + block + '\nexit "$fail"\n'],
                    cwd=root, capture_output=True, text=True, timeout=30, env=env,
                )
                output = result.stdout + result.stderr
                assert result.returncode == int(fails or initial), (label, output)
                for needle in needles:
                    assert needle in output, (label, needle, output)
                for needle in extra.get("absent", ()):
                    assert needle not in output, (label, needle, output)
                assert ("  FAIL  " in output) == fails, (label, output)
                assert ("  ok    " in output) == (not fails), (label, output)
                assert (READ_ERROR in output) == read_error, (label, output)
                if fails:
                    assert output.count("  FAIL  ") == 1, (label, output)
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
    ]
    count = 0
    failures = []
    for case in cases:
        try:
            count += run_case(case, reporting, block)
        except (AssertionError, OSError, subprocess.SubprocessError) as exc:
            failures.append(f"{case[0]}: {exc!r}")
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
