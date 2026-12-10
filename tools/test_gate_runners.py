#!/usr/bin/env python3
"""Cases for the 2 shell runners of the site gates: run_gate in tools/run_all_checks.sh, and
scripts/pages-build.sh, the Cloudflare Pages build command.

RUN_GATE: the function and the ok and bad helpers it calls are read out of tools/run_all_checks.sh
(a missing or reshaped definition is a finding) and run with bash on stand-in gates. Each case
checks what it prints and whether it set fail=1:
  - an exit 0 with an ok line passes and prints the gate's output, ok on standard error too;
  - an exit 0 without an ok line fails ("exited 0 without an ok line");
  - an exit 0 with a FAIL line fails ("printed findings but exited 0"), an ok line beside it or not;
  - a non-zero exit with a traceback or an `...Error: ` line fails as a crash;
  - a non-zero exit with a FAIL line fails and prints the gate's own lines;
  - a non-zero exit with no FAIL line fails ("exited non-zero without reporting a result"), an ok
    line or not.

PAGES-BUILD.SH: the script is copied into a scratch tree and run with bash, with a stand-in python3
first on PATH that records each call and runs no gate. It runs the script's own `-c` version check
with this interpreter and sys.version_info set to the version it reports (3.10.12 or 3.11.5), so
an inverted or wrong comparison fails the cases below. The gates are read from the script (every
`python3 -I -B <file>.py` call on a line whose first non-blank character is not `#`, wherever it
sits on that line, a trailing comment included), so the cases hold when the script's gate list
changes. The script reads BASE from tools/check_draft.py (BASE_READ) and branches on it in 1
`if [ "$base" = "/" ]; then ... else ... fi` block (a missing or reshaped block is a finding): the
stand-in answers that read with "/" for the root form, whose gates are every gate but the else
branch's, and with "/draft/" for the staged form on the `draft` branch, whose gates are every gate
but the then branch's, with "$base" read as "/draft/". The cases:
  - a python3 that reports 3.10: exit 1, the message naming Python 3.11 on standard error, and no
    gate run (only the version check and `python3 --version` are called);
  - the read of BASE failing: a non-zero exit before any gate, without the passed line;
  - for each form, a python3 that reports 3.11: the version check, the read of BASE, then every
    gate of that form in the script's order, each once, then exit 0 and "Pages build check
    passed.";
  - for each form, each gate in turn exiting 1: the build exits non-zero at that gate, runs no
    later gate, and does not print the passed line.

THE PALETTE GATE (mandatory on every site from baseline 1.6.0): both runners must carry the exact call
PALETTE_CALL outside a comment, pages-build.sh right after the pin gate that holds the copied gate
to its pin, so that the cases above run it in order and a failure there stops the deploy; a
pages-build.sh in which the call is not read as a gate is a finding too.

THE PALETTE BLOCK of tools/run_all_checks.sh, which holds the palette gate to its exit code (the
baseline 1.6.1 README: 0 pass, 1 fail or unreadable input, 2 usage error; never the wording of
its RESULT line) rather than through run_gate: the block (from `if palette=$(` to its `fi`) and
the ok and bad helpers are read out of the file and run with bash, with python3 replaced by a
stand-in that records its arguments and runs a stand-in gate body. Each case checks the call it
made, that the gate's output is printed, and whether it set fail=1:
  - an exit 0 passes with the block's ok line whatever it prints: a clean or malformed RESULT
    line, a FAIL in the tables, a `RESULT: fail ` line, a traceback or no output at all;
  - an exit 1 fails whatever it prints. With a line that is exactly `Traceback (most recent call
    last):`, printed by a stand-in or raised by a real interpreter, the message says the gate
    crashed ("exited 1 with a Python traceback: the gate crashed"); otherwise, for a
    `RESULT: fail ` line, a malformed one, a pass line, an error line with no traceback or an
    indented traceback line, it says "exited 1: a palette check failed or its input could not be
    read";
  - an exit 2 fails as a usage error ("exited 2, a usage error"), a pass line or a traceback
    beside it or not;
  - any other code fails as an unexpected error ("exited N, an unexpected error"): an exit 3, and
    a gate killed by a signal (137).

THE OVERFLOW SECTION of tools/run_all_checks.sh (from `# section: overflow` to the next section)
and the ok and bad helpers are read out of the file and run with bash in a scratch tree holding a
copy of tools/check_draft.py and the tools modules it imports (OVERFLOW_TOOLS), from which the
section reads BASE as it does in the repository, and a generated file for each page of the
section's list, the staged site/draft/ pages and site/draft/404.html included when the committed
BASE is not "/", after an EXIT trap that prints a line. node is
a stand-in first on PATH that records its arguments, answers the Chromium check (`node -e`, which
must ask playwright-core's registry for the headless shell's path) with the case's status, and
otherwise runs a stand-in check body; python3 is a function that records the server's PID and
runs this interpreter's real http.server on 127.0.0.1. Each case runs in a process group the
harness creates, which a timeout stops, and whatever recorded its PID is stopped by that PID
before the scratch tree is removed. Each case checks what
it prints, whether it set fail=1, the node calls, that the server and the check are no longer
running afterwards, that the HUP, INT and TERM traps are reset, and that the EXIT trap still ran:
  - node not on PATH, or its Chromium check failing: a SKIP and no failure, or with
    SECURECONFIG_REQUIRE_OVERFLOW=1 a FAIL, and neither the server nor the check started;
  - a check exit 0 passes with the section's ok line and prints the check's output; 1 fails, 2
    fails as a usage error, and any other code (3, and a check killed by signal 9) fails as an
    unexpected error;
  - a listed page with no generated file (the home page or a section page) fails naming that file
    before the Chromium check, the server or the check runs;
  - an HTML page outside the list fails naming it, at the top, nested or as .HTM, and the check
    still runs; 404.html and HTML files under assets/ are not pages;
  - while BASE is "/", a page under site/draft/ is unlisted; otherwise a missing staged page fails
    before the check runs, a site/draft/ page outside the staged list fails, and
    site/draft/404.html and files under site/draft/assets/ are not pages;
  - a TERM sent to the shell running the section, while the check runs, stops the check and the
    server, and the shell dies by that TERM after the EXIT trap; an INT to the process group of a
    copy of the suite run with `--sections overflow`, which reaches the shell running the section,
    stops both too, and the suite dies by that INT;
  - a TERM sent only to the PID of that copy of the suite, which reaches the shell running the
    section through the serial run's supervisor (row 3.49), stops both too, and the suite dies
    by that TERM;
  - a TERM the section's shell sends itself between the launch of the server, or of the check,
    and the record of its PID (a `kill` written into the section just before that record) still
    stops what was launched, and the shell dies by that TERM after the EXIT trap, within
    STOP_SECONDS (a process forked just before the TERM can take it into the handler it inherited
    and carry on, so the section's overflow_kill repeats the TERM and then sends KILL).
THE PLUGIN SECTION of tools/run_all_checks.sh (from `# section: plugin` to the next section) and
the ok and bad helpers are read out of the file and run with bash in a scratch tree whose plugin/
holds nested folders, an executable file, a file with a carriage return and a symbolic link, with
TMPDIR set to an empty folder and a stand-in scripts/build-plugin.sh, in a process group the
harness creates (TODO row 3.108). Each case requires plugin/ to hold afterwards the same paths
with the same types, modes, bytes and link targets, and TMPDIR to be empty, but for the taken
folder of the taken-name case, which must hold what it held before, and the split-name case below:
  - with no signal, the stand-in build changes nothing, the section prints its ok line, leaves
    fail=0 and resets the HUP, INT and TERM traps, and the shell exits 0;
  - a TERM sent to the section's shell, or to the process group, just after the restore's
    `rm -rf plugin || return` line (a `kill` written into the section there) ends the shell by
    that TERM;
  - a stand-in build that removes a folder of plugin/, rewrites a file and adds one, then sends a
    TERM, an INT or a HUP to its process group, ends the shell by that signal;
  - the same build with a TERM, after it has started a child whose TERM trap adds a file to
    plugin/ half a second later, ends the shell by that TERM, and plugin/ is read once the child
    is done;
  - with stand-ins for mktemp and mkdir first on PATH, mktemp -u prints the name of a folder in
    TMPDIR that already holds a file, any other mktemp call sends a TERM to the process group and
    fails, and mkdir given that name fails and then sends one; the shell dies by that TERM and the
    folder is kept;
  - under bash --posix, with a stand-in for mktemp first on PATH that makes the folder, prints its
    name and sends a TERM to the process group before it exits, the shell dies by that TERM and
    TMPDIR is empty (row 3.124);
  - under bash --posix, with TMPDIR set to a folder whose name holds a newline and a stand-in
    printf, defined before the section, that writes the folder's name in 2 writes, split after
    that newline, and between them makes a folder holding a file at the relative rest of the
    name and sends a TERM to the process group, the shell dies by that TERM, the folder mktemp -d
    made is left empty and named on a FAIL line, and the folder at the relative rest is kept
    with its file (row 3.124).
Every child's environment pins SECURECONFIG_SUITE_JOBS=1, so a setting inherited from the caller
never turns a `--sections` case parallel, and every wait is multiplied by
SECURECONFIG_TEST_LOAD_SCALE (default 1) for a loaded host.

--SECTIONS: tools/run_all_checks.sh is copied into a scratch tree and run with bash, with a stand-in
python3 first on PATH that records each call, prints an ok line (the parser preflight's included)
and runs no gate, unless the call is the 1 it is told to fail. Each case checks the exit status,
what the output holds and lacks, and the stand-in's calls:
  - one name runs the parser preflight and that section only, and ends with the selected-pass
    line, never "All gates passed.";
  - two names given out of order run in the file's order;
  - a selected gate that fails exits 1 with "One or more gates failed.";
  - generated-committed alone also runs llms-full, plugin and instructions, which its
    `# depends:` line names, says it added them, and runs both bundle builds and the chat
    fallback check (stand-ins that record their call) before its own calls; with plugin named,
    llms-full and instructions are added; llms-full alone adds nothing;
  - an unknown name, alone, beside a known one or in another letter case, an empty name (a
    trailing comma or an empty list), a missing list, a misspelled option and an extra argument
    are each refused with status 2 before any heading prints or the stand-in is called;
  - a name holding anything but letters, digits and hyphens (a known name with a newline after
    it or between it and another, a space, a dot, a glob character) is refused with status 2
    the same way, as a character the list may not hold.
The file is also held to its section shape: every heading after the parser preflight sits right
under a `# section: NAME` line, so a heading cannot escape --sections, and 1 `# end of sections`
line comes before the summary.

BUILD-LLMS-FULL.SH (row 3.110): the script is copied into a scratch tree with its guide list cut to
README.md and run with --check, with a stand-in python3 first on PATH that records its last
argument and prints nothing, and TMPDIR set to a folder holding a folder named as the build names
its own, for a process that has ended. Beside it are folders named for this live process, for
another boot ID, for another PID namespace, with another name, and for this live process with a
leading zero in its PID or start time, each holding a file, a symbolic link and a file named as
the stale folder is, and a second stale folder that a stand-in rm first on PATH cannot remove.
The build must remove the stale folder only, keep every other entry with its file and bytes,
print nothing of rm's message, name its own folder with this boot ID and namespace, remove it,
and exit 1, since the tree has no site/llms-full.txt. Without /proc's boot ID and PID namespace
the case prints a SKIP line saying why.

Nothing here runs a real gate; tools/run_all_checks.sh runs those. Exit 0 ok, 1 on a finding.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "tools" / "run_all_checks.sh"
BUILD = ROOT / "scripts" / "pages-build.sh"
# Every wait below is multiplied by this, so a host under heavy load (the parallel suite makes that
# the normal case) is given longer by setting SECURECONFIG_TEST_LOAD_SCALE, never by running a
# failed case again. The default is 1.
SCALE = float(os.environ.get("SECURECONFIG_TEST_LOAD_SCALE", "1"))
# A shell given a TERM between a launch and the record of its PID stops what it launched within
# a few seconds; this many seconds (before SCALE) is the most a case may take, which a stop that
# waited for a process that took the TERM and carried on (60 s for the stand-in check) exceeds.
STOP_SECONDS = 30
HELPER = re.compile(r"^(?:ok|bad)\(\)\s+\{.*\}$", re.M)
RUN_GATE = re.compile(r"^run_gate\(\) \{\n.*?^\}$", re.M | re.S)
# A gate call: `python3 -I -B`, a .py file and its arguments, up to a shell operator or line end.
GATE = re.compile(r"python3 -I -B ([\w./-]+\.py(?: [^\s;&|)]+)*)")
PASSED = "Pages build check passed."
# The read of tools/check_draft.py's BASE (the one staged-draft switch) that pages-build.sh and the
# overflow section make, as the stand-in records it, and the block of pages-build.sh that branches
# on it: the root gates when BASE is "/", the staged-draft gates otherwise. STAGED_BASE is the
# value the draft branch sets, which the staged gates are run with.
BASE_CODE = 'import sys; sys.path.insert(0, "tools"); import check_draft; print(check_draft.BASE)'
BASE_READ = f"-I -B -c {BASE_CODE}"
BASE_BRANCH = re.compile(r'^if \[ "\$base" = "/" \]; then\n(.*?)^else\n(.*?)^fi$', re.M | re.S)
STAGED_BASE = "/draft/"
# The palette gate's call in both runners (secureconfig.ai has no site-palette.css), and the gate
# that pages-build.sh runs just before it.
PALETTE_CALL = ("python3 -I -B .baseline/check_palette.py --site secureconfig "
                "--palettes site/assets/baseline/palettes.css")
PIN_GATE = "-I -B tools/check_baseline_pin.py"
# The palette block of tools/run_all_checks.sh, from its call to its `fi`.
PALETTE_BLOCK = re.compile(r"^if palette=\$\(python3 .*?^fi$", re.M | re.S)
PALETTE_OK = "  ok    check_palette.py: the secureconfig palette passes in both schemes"
PALETTE_PASS = "RESULT: pass (1 site, 0 failing checks)"
PALETTE_FAILED = "  FAIL  check_palette.py exited 1: a palette check failed or its input could not be read"
PALETTE_CRASHED = ("  FAIL  check_palette.py exited 1 with a Python traceback: the gate crashed; "
                   "the palette is unverified")
PALETTE_USAGE = "  FAIL  check_palette.py exited 2, a usage error; the palette is unverified"
PALETTE_ANY_FAIL = "  FAIL  check_palette.py exited"
TRACEBACK = "Traceback (most recent call last):"
# (stand-in gate body, fail=1 expected, texts the output must hold, texts it must not hold). The
# block decides by the exit code only, so an exit 0 passes whatever it prints and a non-zero exit
# fails whatever it prints; only the message of an exit 1 reads the output, for a traceback line.
# Every case also holds the block to printing the gate's output.
PALETTE_CASES = (
    (f"printf '  site  4.60:1  needs 4.5\\n{PALETTE_PASS}\\n'", False,
     [PALETTE_OK, "  site  4.60:1  needs 4.5", PALETTE_PASS], [PALETTE_ANY_FAIL]),
    (f"printf '  site  4.10:1  needs 4.5  FAIL\\n{PALETTE_PASS}\\n'", False,
     [PALETTE_OK, "  site  4.10:1  needs 4.5  FAIL"], [PALETTE_ANY_FAIL]),
    ("printf '  site  4.60:1  needs 4.5\\n'", False, [PALETTE_OK, "  site  4.60:1  needs 4.5"],
     [PALETTE_ANY_FAIL]),
    ("true", False, [PALETTE_OK], [PALETTE_ANY_FAIL]),
    ("printf 'RESULT: pass\\n'", False, [PALETTE_OK, "RESULT: pass"], [PALETTE_ANY_FAIL]),
    ("printf 'RESULT: pass (2 sites, 0 failing checks)\\n'", False,
     [PALETTE_OK, "RESULT: pass (2 sites"], [PALETTE_ANY_FAIL]),
    (f"printf '{PALETTE_PASS} \\n'", False, [PALETTE_OK, f"{PALETTE_PASS} "], [PALETTE_ANY_FAIL]),
    (f"printf '  {PALETTE_PASS}\\n'", False, [PALETTE_OK, f"  {PALETTE_PASS}"], [PALETTE_ANY_FAIL]),
    ("printf 'RESULT: fail (1 site, 1 failing check)\\n'", False,
     [PALETTE_OK, "RESULT: fail (1 site, 1 failing check)"], [PALETTE_ANY_FAIL]),
    (f"printf '{TRACEBACK}\\nKeyError: 1\\n'", False, [PALETTE_OK, TRACEBACK], [PALETTE_ANY_FAIL]),
    ("printf '  site  4.10:1  needs 4.5  FAIL\\nRESULT: fail (1 site, 1 failing check)\\n'; exit 1",
     True, ["  site  4.10:1  needs 4.5  FAIL", PALETTE_FAILED],
     [PALETTE_OK, PALETTE_USAGE, PALETTE_CRASHED]),
    ("printf 'RESULT: fail (the input could not be checked)\\n'; exit 1", True,
     ["RESULT: fail (the input could not be checked)", PALETTE_FAILED],
     [PALETTE_OK, PALETTE_CRASHED]),
    # A traceback line on an exit 1 is a crash, wherever it sits in the output; an error line
    # without one, or a traceback line that is indented or carries more text, is not.
    (f"printf '{TRACEBACK}\\n  File \"x\", line 1\\nKeyError: 1\\n'; exit 1",
     True, ["KeyError: 1", PALETTE_CRASHED], [PALETTE_OK, PALETTE_FAILED]),
    (f"printf '  site  4.60:1  needs 4.5\\n{TRACEBACK}\\nValueError: bad\\n'; exit 1", True,
     ["  site  4.60:1  needs 4.5", PALETTE_CRASHED], [PALETTE_OK, PALETTE_FAILED]),
    ("printf 'RESULT: fail (1 site, 1 failing check)\\nValueError: bad\\n'; exit 1", True,
     ["ValueError: bad", PALETTE_FAILED], [PALETTE_OK, PALETTE_CRASHED]),
    (f"printf '  {TRACEBACK}\\nKeyError: 1\\n'; exit 1", True,
     [f"  {TRACEBACK}", PALETTE_FAILED], [PALETTE_OK, PALETTE_CRASHED]),
    (f"printf '{TRACEBACK} x\\nKeyError: 1\\n'; exit 1", True,
     [f"{TRACEBACK} x", PALETTE_FAILED], [PALETTE_OK, PALETTE_CRASHED]),
    ("printf 'RESULT:fail (1 site, 1 failing check)\\n'; exit 1", True,
     ["RESULT:fail", PALETTE_FAILED], [PALETTE_OK]),
    ("printf 'RESULT: failed\\n'; exit 1", True, ["RESULT: failed", PALETTE_FAILED], [PALETTE_OK]),
    ("printf '  RESULT: fail (1 site, 1 failing check)\\n'; exit 1", True,
     ["  RESULT: fail", PALETTE_FAILED], [PALETTE_OK]),
    (f"printf '{PALETTE_PASS}\\n'; exit 1", True, [PALETTE_PASS, PALETTE_FAILED], [PALETTE_OK]),
    ("exit 2", True, [PALETTE_USAGE], [PALETTE_OK, PALETTE_FAILED, PALETTE_CRASHED]),
    # Any other code fails too: a usage error that prints a pass line or a traceback, an unknown
    # code, a crash in a real interpreter (exit 1) and a gate killed by a signal (128 + 9).
    (f"printf 'usage: check_palette.py\\n{PALETTE_PASS}\\n'; exit 2", True,
     ["usage: check_palette.py", PALETTE_USAGE], [PALETTE_OK]),
    (f"printf '{TRACEBACK}\\nKeyError: 1\\n'; exit 2", True, [TRACEBACK, PALETTE_USAGE],
     [PALETTE_OK, PALETTE_CRASHED]),
    ("printf 'palette-exit-3-output\\n'; exit 3", True,
     ["palette-exit-3-output",
      "  FAIL  check_palette.py exited 3, an unexpected error; the palette is unverified"],
     [PALETTE_OK]),
    ("python3 -I -c 'raise KeyError(1)'", True, [TRACEBACK, PALETTE_CRASHED],
     [PALETTE_OK, PALETTE_FAILED]),
    ("kill -KILL $$", True,
     ["  FAIL  check_palette.py exited 137, an unexpected error; the palette is unverified"],
     [PALETTE_OK]),
)
# The overflow section of tools/run_all_checks.sh, to the next section, and its page list.
OVERFLOW_SECTION = re.compile(r"^# section: overflow\n.*?(?=^# section: )", re.M | re.S)
OVERFLOW_LIST = re.compile(r"^overflow_pages=\(([^)\n]*)\)$", re.M)
# The staged pages the section adds to the list when BASE is not "/" (the `draft` branch).
OVERFLOW_STAGED_LIST = re.compile(r"^  overflow_pages\+=\(([^)\n]*)\)$", re.M)
# The tools/ files the scratch tree copies so that the section's read of BASE imports the
# committed tools/check_draft.py: it and the tools modules it imports.
OVERFLOW_TOOLS = ("check_draft.py", "check_csp_hashes.py", "_reason.py")
# The section's ok line, for the number of pages its list holds; OVERFLOW_OK in a case stands for it.
OVERFLOW_OK_LINE = ("  ok    check_overflow.js: the {} site pages pass at every default width in both "
                    "schemes")
OVERFLOW_OK = OVERFLOW_OK_LINE.format("N")
OVERFLOW_SKIP = ("  SKIP  node, the playwright package or its headless Chromium shell was not found; "
                 "overflow check not run.")
OVERFLOW_REQUIRED = ("  FAIL  check_overflow.js needs node, the playwright package and its headless "
                     "Chromium shell, and one of them was not found while "
                     "SECURECONFIG_REQUIRE_OVERFLOW=1")
# The files the stand-ins record their PIDs in: the server and the check.
PID_FILES = ("server.pid", "check.pid")
# What the Chromium check asks playwright-core's registry for: the executable a headless launch runs.
HEADLESS_SHELL = 'findExecutable("chromium-headless-shell").executablePath()'
OVERFLOW_FAILED = "  FAIL  check_overflow.js exited 1: a page scrolls sideways"
OVERFLOW_USAGE = "  FAIL  check_overflow.js exited 2, a usage error; the pages are unverified"
OVERFLOW_MISSING = "  FAIL  the overflow check's page list names page(s) with no generated file:"
OVERFLOW_UNLISTED = "  FAIL  the overflow check's page list does not name the generated page(s)"
OVERFLOW_ANY_FAIL = "  FAIL  "
OVERFLOW_PASS = "RESULT: pass (10 pages, 80 cases, 0 failing)"
EXIT_TRAP = "the EXIT trap set before the section ran"
# The stand-in node: it records its arguments, answers the Chromium check with STANDIN_BROWSER, and
# otherwise records its PID and becomes the stand-in check body.
NODE_STANDIN = """#!/usr/bin/env bash
printf 'node %s\\n' "$*" >> "$STANDIN_LOG"
if [ "$1" = -e ]; then
  exit "$STANDIN_BROWSER"
fi
printf '%s\\n' "$$" > "$STANDIN_CHECK_PID"
exec bash -c "$STANDIN_GATE"
"""
# The stand-in python3 for the overflow section: it records the server's PID and runs this
# interpreter's http.server; the section's read of BASE runs with this interpreter too, on the
# tools/check_draft.py the scratch tree copies, and records no PID.
OVERFLOW_PYTHON = ('python3() { case "$*" in "-I -B -u -m http.server "*) '
                   'printf \'%s\\n\' "$BASHPID" > "$STANDIN_SERVER_PID" ;; esac; '
                   'exec "$STANDIN_PYTHON" "$@"; }\n')
# (case, stand-in check body, Chromium check status, node on PATH, SECURECONFIG_REQUIRE_OVERFLOW,
# files to remove, files to add, fail=1 expected, check started, texts the output must hold, texts
# it must not hold)
OVERFLOW_CASES = (
    ("Chromium check fails", "exit 0", 1, True, "", [], [], False, False,
     [OVERFLOW_SKIP], [OVERFLOW_ANY_FAIL, OVERFLOW_OK]),
    ("Chromium check fails, required", "exit 0", 1, True, "1", [], [], True, False,
     [OVERFLOW_REQUIRED], [OVERFLOW_SKIP, OVERFLOW_OK]),
    ("no node", "exit 0", 0, False, "", [], [], False, False,
     [OVERFLOW_SKIP], [OVERFLOW_ANY_FAIL, OVERFLOW_OK]),
    ("no node, required", "exit 0", 0, False, "1", [], [], True, False,
     [OVERFLOW_REQUIRED], [OVERFLOW_SKIP, OVERFLOW_OK]),
    ("exit 0", f"printf '{OVERFLOW_PASS}\\n'", 0, True, "", [], [], False, True,
     [OVERFLOW_PASS, OVERFLOW_OK], [OVERFLOW_ANY_FAIL, OVERFLOW_SKIP]),
    ("exit 0, required", "true", 0, True, "1", [], [], False, True, [OVERFLOW_OK],
     [OVERFLOW_ANY_FAIL]),
    ("exit 1", "printf 'FAIL / 320 px light: page 400 px wide in a 320 px window\\n'; exit 1", 0,
     True, "", [], [], True, True,
     ["FAIL / 320 px light: page 400 px wide", OVERFLOW_FAILED], [OVERFLOW_OK, OVERFLOW_USAGE]),
    ("exit 2", "printf 'usage: node check_overflow.js\\n'; exit 2", 0, True, "", [], [], True,
     True, ["usage: node check_overflow.js", OVERFLOW_USAGE], [OVERFLOW_OK, OVERFLOW_FAILED]),
    ("exit 3", "printf 'overflow-exit-3-output\\n'; exit 3", 0, True, "", [], [], True, True,
     ["overflow-exit-3-output",
      "  FAIL  check_overflow.js exited 3, an unexpected error; the pages are unverified"],
     [OVERFLOW_OK]),
    ("killed by signal 9", "kill -KILL $$", 0, True, "", [], [], True, True,
     ["  FAIL  check_overflow.js exited 137, an unexpected error; the pages are unverified"],
     [OVERFLOW_OK]),
    ("no home page file", "exit 0", 0, True, "", ["site/index.html"], [], True, False,
     [f"{OVERFLOW_MISSING} site/index.html;"], [OVERFLOW_OK, OVERFLOW_SKIP]),
    ("no section page file", "exit 0", 0, True, "1", ["site/license/index.html"], [], True, False,
     [f"{OVERFLOW_MISSING} site/license/index.html;"], [OVERFLOW_OK, OVERFLOW_REQUIRED]),
    # The list's one non-folder page, /advisories/n8n-2026-11-07-jposluns.html, names its own file
    # (the `*)` branch).
    ("no advisory page file, the non-folder page", "exit 0", 0, True, "",
     ["site/advisories/n8n-2026-11-07-jposluns.html"], [], True, False,
     [f"{OVERFLOW_MISSING} site/advisories/n8n-2026-11-07-jposluns.html;"],
     [OVERFLOW_OK, OVERFLOW_SKIP]),
    # The advisory moved to a dated name, so a page left at its old path is unlisted.
    ("a page left at the advisory's old path", "exit 0", 0, True, "", [],
     ["site/advisories/n8n.html"], True, True,
     [f"{OVERFLOW_UNLISTED} site/advisories/n8n.html", OVERFLOW_OK], [OVERFLOW_MISSING]),
    # The advisory's build-written plain-text copy is not a page, so the list need not name it.
    ("the advisory's plain-text copy, which is not a page", "exit 0", 0, True, "", [],
     ["site/advisories/n8n-2026-11-07-jposluns.txt"], False, True, [OVERFLOW_OK],
     [OVERFLOW_ANY_FAIL]),
    ("an unlisted section page", "exit 0", 0, True, "", [], ["site/extra/index.html"], True, True,
     [f"{OVERFLOW_UNLISTED} site/extra/index.html", OVERFLOW_OK], [OVERFLOW_MISSING]),
    ("unlisted nested and top-level pages", "exit 0", 0, True, "", [],
     ["site/guides/aws/index.html", "site/notes.HTM"], True, True,
     [f"{OVERFLOW_UNLISTED} site/guides/aws/index.html site/notes.HTM", OVERFLOW_OK],
     [OVERFLOW_MISSING]),
    ("404.html and files under assets/", "exit 0", 0, True, "", [],
     ["site/assets/baseline/demo.html", "site/assets/x/index.html"], False, True, [OVERFLOW_OK],
     [OVERFLOW_ANY_FAIL]),
)
# The cases that depend on the committed BASE. While it is "/", the live site carries no /draft/
# page (baseline SPECIFICATION 4.1 item 0), so the list does not name one and a page under
# site/draft/ is unlisted. On the `draft` branch the staged pages are listed and checked: a missing
# staged page fails before the check runs, a staged page outside the list fails, and the staged
# 404.html (which the scratch tree writes) and files under site/draft/assets/ are not pages.
OVERFLOW_ROOT_CASES = (
    ("a site/draft/ page, which the list does not name", "exit 0", 0, True, "", [],
     ["site/draft/index.html"], True, True,
     [f"{OVERFLOW_UNLISTED} site/draft/index.html", OVERFLOW_OK], [OVERFLOW_MISSING]),
)
OVERFLOW_STAGED_CASES = (
    ("no staged home page file", "exit 0", 0, True, "", ["site/draft/index.html"], [], True,
     False, [f"{OVERFLOW_MISSING} site/draft/index.html;"], [OVERFLOW_OK, OVERFLOW_SKIP]),
    ("no staged advisory page file, the non-folder page", "exit 0", 0, True, "1",
     ["site/draft/advisories/n8n-2026-11-07-jposluns.html"], [], True, False,
     [f"{OVERFLOW_MISSING} site/draft/advisories/n8n-2026-11-07-jposluns.html;"],
     [OVERFLOW_OK, OVERFLOW_REQUIRED]),
    ("a site/draft/ page, which the staged list does not name", "exit 0", 0, True, "", [],
     ["site/draft/extra/index.html"], True, True,
     [f"{OVERFLOW_UNLISTED} site/draft/extra/index.html", OVERFLOW_OK], [OVERFLOW_MISSING]),
    ("the staged 404.html and files under site/draft/assets/", "exit 0", 0, True, "", [],
     ["site/draft/assets/baseline/demo.html", "site/draft/assets/x/index.html"], False, True,
     [OVERFLOW_OK], [OVERFLOW_ANY_FAIL]),
)
# The stand-in python3 for `--sections overflow`: it runs this interpreter's http.server for the
# overflow section, recording its PID, runs the section's read of BASE with this interpreter on the
# copied tools/check_draft.py, and prints an ok line for every other call.
OVERFLOW_SECTIONS_PYTHON = """#!/usr/bin/env bash
case "$*" in
  "-I -B -u -m http.server "*)
    printf '%s\\n' "$$" > "$STANDIN_SERVER_PID"
    exec "$STANDIN_PYTHON" "$@" ;;
  "$STANDIN_BASE_READ")
    exec "$STANDIN_PYTHON" "$@" ;;
esac
printf '  ok    gate parser preflight: stand-in\\n'
"""
# The stand-in python3: it records its arguments, runs the script's `-c` version check with this
# interpreter and sys.version_info set to STANDIN_VERSION, answers --version from STANDIN_VERSION,
# fails the 1 call named by STANDIN_FAIL, and answers the script's read of tools/check_draft.py's
# BASE (BASE_READ) with STANDIN_BASE.
STANDIN = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$STANDIN_LOG"
case "$1" in
  -c) exec "$STANDIN_PYTHON" -I -B -c 'import sys; sys.version_info = tuple(map(int, sys.argv[1].split("."))); exec(sys.argv[2])' "$STANDIN_VERSION" "$2" ;;
  --version) printf 'Python %s\\n' "$STANDIN_VERSION"; exit 0 ;;
esac
if [ "$*" = "$STANDIN_FAIL" ]; then
  printf '  FAIL  stand-in finding\\n'
  exit 1
fi
if [ "$*" = "$STANDIN_BASE_READ" ]; then
  printf '%s\\n' "$STANDIN_BASE"
  exit 0
fi
printf '  ok    stand-in\\n'
"""

# (stand-in gate body, fail=1 expected, texts the output must hold, texts it must not hold)
RUN_GATE_CASES = (
    ("printf '  ok    gate passed\\n'", False, ["  ok    gate passed"], ["FAIL"]),
    ("printf '  ok    gate passed\\n' >&2", False, ["  ok    gate passed"], ["FAIL"]),
    ("printf 'all good\\n'", True, ["  FAIL  stand-in exited 0 without an ok line"], []),
    ("true", True, ["  FAIL  stand-in exited 0 without an ok line"], []),
    ("printf '  ok    x\\n  FAIL  y\\n'", True, ["  FAIL  stand-in printed findings but exited 0"], []),
    ("printf '  FAIL  y\\n'", True, ["  FAIL  stand-in printed findings but exited 0"], []),
    ("printf 'Traceback (most recent call last):\\n  FAIL  z\\n'; exit 1", True,
     ["  FAIL  stand-in crashed"], []),
    ("printf 'ValueError: bad\\n'; exit 1", True, ["  FAIL  stand-in crashed"], []),
    ("printf '  FAIL  a finding\\n'; exit 1", True, ["  FAIL  a finding"],
     ["crashed", "without reporting"]),
    ("exit 2", True, ["  FAIL  stand-in exited non-zero without reporting a result"], []),
    ("printf '  ok    x\\n'; exit 1", True,
     ["  FAIL  stand-in exited non-zero without reporting a result"], []),
)


# The --sections stand-in python3: it records its arguments, fails the 1 call named by
# STANDIN_FAIL, and otherwise prints an ok line that also satisfies the parser preflight.
SECTIONS_STANDIN = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$STANDIN_LOG"
if [ "$*" = "$STANDIN_FAIL" ]; then
  printf '  FAIL  stand-in finding\\n'
  exit 1
fi
printf '  ok    gate parser preflight: stand-in\\n'
"""
# The stand-in bundle builds record their call in the same log. The plugin and instructions
# stand-ins change nothing, and the llms-full stand-in changes nothing when called with --check,
# so the llms-full and plugin sections pass on the stand-in tree's files; the instructions
# stand-in also prints the ok line its section requires of the real `--check`. The llms-full
# stand-in records its arguments, fails its call named by STANDIN_FAIL with a line on standard
# error, and rewrites site/llms-full.txt when called without --check, as the real build does, so
# a section that ran that build would leave the file changed (TODO 3.105).
LLMS_STANDIN = """printf 'build-llms-full.sh %s\\n' "$*" >> "$STANDIN_LOG"
if [ "build-llms-full.sh $*" = "$STANDIN_FAIL" ]; then
  printf 'stand-in: site/llms-full.txt does not match\\n' >&2
  exit 1
fi
if [ "$*" != --check ]; then
  printf 'rebuilt\\n' > site/llms-full.txt
fi
"""
BUNDLE = "bundle\n"
LLMS_CHECK_CALL = "build-llms-full.sh --check"
BUILD_STANDINS = {"build-llms-full.sh": LLMS_STANDIN,
                  "build-plugin.sh": "printf 'build-plugin.sh\\n' >> \"$STANDIN_LOG\"\n",
                  "build-instructions.sh": "printf 'build-instructions.sh\\n' >> \"$STANDIN_LOG\"\n"
                                           "printf '  ok    stand-in\\n'\n"}
WALKER = "== shared walker scans tracked files only =="
SECRETS_TESTS = "== secrets scan fails closed on read errors =="
LLMS_FULL = "== llms-full.txt is current =="
PLUGIN = "== the plugin bundle is current =="
GENERATED = "== the committed generated files match a fresh build of the commit =="
LLMS_LINKS = "== llms-full.txt links are absolute"
PREFLIGHT_CALL = "-I -B tools/check_parser_pin.py"
WALKER_CALL = "-B tools/test_walk.py"
SECRETS_CALL = "-I -B tools/test_secrets_scan.py"
# generated-committed's self-test and gate, after the llms-full and plugin builds and the chat
# fallback check its clean-tree skip relies on.
GENERATED_CALLS = [LLMS_CHECK_CALL, "build-plugin.sh",
                   "-I -B tools/test_build_instructions.py", "build-instructions.sh",
                   "-I -B tools/test_generated_committed.py",
                   "-I -B tools/check_generated_committed.py"]
ADDED = "Sections added: "
USAGE = "usage: tools/run_all_checks.sh [--sections NAME[,NAME...]]"
REFUSED = "which is not a section of tools/run_all_checks.sh; no gate ran"
CHARACTER = "which holds a character other than a letter, a digit or a hyphen; no gate ran"
# (arguments, exit status, texts the output must hold, texts it must not hold, the stand-in's
# calls, the call to fail)
SECTIONS_CASES = (
    (["--sections", "walker"], 0,
     [WALKER, "All selected gates passed (walker); the other sections did not run."],
     [SECRETS_TESTS, "All gates passed.", "  FAIL  "], [PREFLIGHT_CALL, WALKER_CALL], ""),
    (["--sections", "secrets-tests,walker"], 0,
     [WALKER, SECRETS_TESTS, "All selected gates passed (secrets-tests,walker)"],
     ["All gates passed.", "  FAIL  "], [PREFLIGHT_CALL, WALKER_CALL, SECRETS_CALL], ""),
    (["--sections", "walker"], 1, [WALKER, "  FAIL  test_walk.py failed", "One or more gates failed."],
     ["All selected gates passed"], [PREFLIGHT_CALL, WALKER_CALL], WALKER_CALL),
    # generated-committed's `# depends:` line adds llms-full, plugin and instructions, in the
    # file's order.
    (["--sections", "generated-committed"], 0,
     [f"{ADDED}llms-full,plugin,instructions, which a named section depends on", LLMS_FULL,
      PLUGIN, GENERATED,
      "All selected gates passed (generated-committed,llms-full,plugin,instructions); the other "
      "sections did not run."],
     ["All gates passed.", "  FAIL  ", LLMS_LINKS], [PREFLIGHT_CALL, *GENERATED_CALLS], ""),
    (["--sections", "plugin,generated-committed"], 0,
     [f"{ADDED}llms-full,instructions, which", LLMS_FULL, PLUGIN, GENERATED,
      "All selected gates passed (plugin,generated-committed,llms-full,instructions)"],
     ["All gates passed.", "  FAIL  ", LLMS_LINKS], [PREFLIGHT_CALL, *GENERATED_CALLS], ""),
    # llms-full runs the build's --check, which never writes site/llms-full.txt, and reports its
    # failure with the build's own line.
    (["--sections", "llms-full"], 0,
     [LLMS_FULL, "  ok    matches a fresh build", "All selected gates passed (llms-full)"],
     [ADDED, PLUGIN, GENERATED, "  FAIL  "], [PREFLIGHT_CALL, LLMS_CHECK_CALL], ""),
    (["--sections", "llms-full"], 1,
     [LLMS_FULL, "  FAIL  site/llms-full.txt is stale or failed to build; run "
      "scripts/build-llms-full.sh and commit the result",
      "          stand-in: site/llms-full.txt does not match", "One or more gates failed."],
     ["All selected gates passed", "  ok    matches a fresh build"],
     [PREFLIGHT_CALL, LLMS_CHECK_CALL], LLMS_CHECK_CALL),
    (["--sections", "no-such-section"], 2, [f"  FAIL  --sections names 'no-such-section', {REFUSED}"],
     ["== "], [], ""),
    (["--sections", "walker,no-such-section"], 2, [f"names 'no-such-section', {REFUSED}"],
     ["== "], [], ""),
    (["--sections", "Walker"], 2, [f"names 'Walker', {REFUSED}"], ["== "], [], ""),
    (["--sections", "walker,"], 2, [f"names '', {REFUSED}"], ["== "], [], ""),
    (["--sections", ""], 2, [f"names '', {REFUSED}"], ["== "], [], ""),
    (["--sections", "walker\n"], 2, [f"names 'walker\n', {CHARACTER}"], ["== "], [], ""),
    (["--sections", "walker\nsecrets"], 2, [f"names 'walker\nsecrets', {CHARACTER}"], ["== "],
     [], ""),
    (["--sections", "secrets,\nwalker"], 2, [f"names '\nwalker', {CHARACTER}"], ["== "], [], ""),
    (["--sections", "walker x"], 2, [f"names 'walker x', {CHARACTER}"], ["== "], [], ""),
    (["--sections", "walker.sh"], 2, [f"names 'walker.sh', {CHARACTER}"], ["== "], [], ""),
    (["--sections", "walk*"], 2, [f"names 'walk*', {CHARACTER}"], ["== "], [], ""),
    (["--sections"], 2, [USAGE], ["== "], [], ""),
    (["--section", "walker"], 2, [USAGE], ["== "], [], ""),
    (["--sections", "walker", "secrets"], 2, [USAGE], ["== "], [], ""),
)


def sections_failures():
    """Run a copy of tools/run_all_checks.sh with --sections on each of SECTIONS_CASES."""
    failures = []
    text = SUITE.read_text(encoding="utf-8")
    lines = text.split("\n")
    heads = [i for i, line in enumerate(lines) if line.startswith('echo "== ')]
    loose = [lines[i] for i in heads[1:] if not lines[i - 1].startswith("# section: ")]
    if not heads or "preflight" not in lines[heads[0]] or loose:
        failures.append(f"tools/run_all_checks.sh: a heading after the parser preflight is not "
                        f"right under a `# section: NAME` line: {loose!r}")
    end = [i for i, line in enumerate(lines) if line == "# end of sections"]
    if len(end) != 1 or end[0] < heads[-1]:
        failures.append(f"tools/run_all_checks.sh needs 1 `# end of sections` line after the last "
                        f"section, found {len(end)}")
    d = Path(tempfile.mkdtemp())
    try:
        for sub in ("tools", "bin", "scripts", "site", "plugin"):
            (d / sub).mkdir()
        (d / "tools" / "run_all_checks.sh").write_text(text, encoding="utf-8")
        for name, body in BUILD_STANDINS.items():
            (d / "scripts" / name).write_text(body, encoding="utf-8")
        (d / "site" / "llms-full.txt").write_text(BUNDLE, encoding="utf-8")
        (d / "plugin" / "plugin.json").write_text("{}\n", encoding="utf-8")
        standin = d / "bin" / "python3"
        standin.write_text(SECTIONS_STANDIN, encoding="utf-8")
        standin.chmod(0o755)
        log = d / "calls.log"
        for args, want_rc, needs, refuses, want_calls, fail in SECTIONS_CASES:
            log.write_text("", encoding="utf-8")
            env = dict(os.environ, SECURECONFIG_SUITE_JOBS="1", PATH=f"{d / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                       STANDIN_LOG=str(log), STANDIN_FAIL=fail)
            r = subprocess.run(["bash", str(d / "tools" / "run_all_checks.sh"), *args],
                               capture_output=True, text=True, timeout=60, env=env)
            out = r.stdout + r.stderr
            calls = log.read_text(encoding="utf-8").splitlines()
            missing = [n for n in needs if n not in out]
            present = [n for n in refuses if n in out]
            bundle = (d / "site" / "llms-full.txt").read_text(encoding="utf-8")
            if r.returncode != want_rc or missing or present or calls != want_calls:
                failures.append(f"--sections {args!r}: expected exit {want_rc} and calls "
                                f"{want_calls!r}; got exit {r.returncode}, calls {calls!r}, the "
                                f"output lacking {missing!r} or holding {present!r}: {out!r}")
            if bundle != BUNDLE:
                failures.append(f"--sections {args!r} left site/llms-full.txt as {bundle!r}, not "
                                f"{BUNDLE!r}")
                (d / "site" / "llms-full.txt").write_text(BUNDLE, encoding="utf-8")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures


def run_gate_source():
    """The ok and bad helpers and run_gate, read out of tools/run_all_checks.sh."""
    text = SUITE.read_text(encoding="utf-8")
    helpers = HELPER.findall(text)
    body = RUN_GATE.search(text)
    if len(helpers) != 2 or body is None:
        raise LookupError(f"tools/run_all_checks.sh no longer defines ok, bad and run_gate in the "
                          f"shape this test reads ({len(helpers)} helpers, run_gate "
                          f"{'found' if body else 'missing'})")
    return "\n".join(helpers) + "\n" + body.group(0) + "\n"


def run_gate_failures():
    failures = []
    try:
        source = run_gate_source()
    except (OSError, LookupError) as exc:
        return [f"run_gate: {exc}"]
    script = "fail=0\n" + source + 'run_gate stand-in bash -c "$STANDIN_GATE"\nprintf "fail=%s\\n" "$fail"\n'
    for gate, want_fail, needs, refuses in RUN_GATE_CASES:
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, SECURECONFIG_SUITE_JOBS="1", STANDIN_GATE=gate))
        out = r.stdout + r.stderr
        lines = out.rstrip("\n").split("\n")
        got_fail = lines[-1] == "fail=1"
        if r.returncode or lines[-1] not in ("fail=0", "fail=1"):
            failures.append(f"run_gate on {gate!r}: the harness exited {r.returncode}: {out!r}")
        elif got_fail is not want_fail:
            failures.append(f"run_gate on {gate!r}: expected fail={int(want_fail)}: {out!r}")
        missing = [n for n in needs if n not in out]
        present = [n for n in refuses if n in out]
        if missing or present:
            failures.append(f"run_gate on {gate!r}: the output lacks {missing!r} or holds "
                            f"{present!r}: {out!r}")
    return failures


def build(script_text, version, fail="", base="/"):
    """Run a copy of pages-build.sh with the stand-in python3, which answers the read of BASE with
    base: (exit, stdout, stderr, calls)."""
    d = Path(tempfile.mkdtemp())
    try:
        (d / "scripts").mkdir()
        (d / "bin").mkdir()
        (d / "scripts" / "pages-build.sh").write_text(script_text, encoding="utf-8")
        standin = d / "bin" / "python3"
        standin.write_text(STANDIN, encoding="utf-8")
        standin.chmod(0o755)
        log = d / "calls.log"
        log.write_text("", encoding="utf-8")
        env = dict(os.environ, SECURECONFIG_SUITE_JOBS="1", PATH=f"{d / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                   STANDIN_LOG=str(log), STANDIN_VERSION=version, STANDIN_PYTHON=sys.executable,
                   STANDIN_FAIL=fail, STANDIN_BASE_READ=BASE_READ, STANDIN_BASE=base)
        r = subprocess.run(["bash", str(d / "scripts" / "pages-build.sh")], capture_output=True,
                           text=True, timeout=60, env=env)
        return r.returncode, r.stdout, r.stderr, log.read_text(encoding="utf-8").splitlines()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def gates_of(text):
    """The stand-in's record of each gate call in a pages-build.sh text, on every line whose first
    non-blank character is not `#` (a call in a trailing comment included)."""
    return ["-I -B " + g for line in text.splitlines() if not line.lstrip().startswith("#")
            for g in GATE.findall(line)]


def version_check(calls):
    """True when the first call is the script's Python 3.11 check."""
    return bool(calls) and calls[0].startswith("-c ") and "(3, 11)" in calls[0]


def base_forms(text):
    """The gates of a pages-build.sh text for each value of BASE, from the 1 BASE_BRANCH block:
    {"/": root gates, STAGED_BASE: staged gates}, each in the script's order. Raises LookupError
    when the script does not hold the block in that shape, or a branch holds no gate."""
    blocks = BASE_BRANCH.findall(text)
    if len(blocks) != 1:
        raise LookupError(f"{len(blocks)} `if [ \"$base\" = \"/\" ]; then ... else ... fi` blocks, "
                          f"not 1")
    root_only, staged_only = gates_of(blocks[0][0]), gates_of(blocks[0][1])
    if not root_only or not staged_only:
        raise LookupError(f"a branch of the BASE block runs no gate: root {root_only!r}, staged "
                          f"{staged_only!r}")
    gates = gates_of(text)
    return {"/": [g for g in gates if g not in staged_only],
            STAGED_BASE: [g.replace('"$base"', STAGED_BASE) for g in gates if g not in root_only]}


# The suite's site-build block that reads BASE and branches on it, and its cases: (what the
# stand-in read of BASE does, its exit, the gates run, whether a FAIL line is printed). A failed
# or empty read fails closed: a FAIL line and no gate, as set -e stops pages-build.sh.
SUITE_BASE_BLOCK = re.compile(r"^if ! site_build_base=\$\(.*?^fi$", re.M | re.S)
SUITE_BASE_CASES = (
    ("/", 0, ["build-site.py --check"], False),
    (STAGED_BASE, 0, ["build-site.py --check --staged-draft",
                      f"build-site.py --check --base {STAGED_BASE} --out site/draft"], False),
    ("/", 1, [], True),
    ("", 0, [], True),
)


def suite_base_failures():
    """Run the suite's site-build BASE block with stand-in python3 and run_gate for each case."""
    text = SUITE.read_text(encoding="utf-8")
    blocks = SUITE_BASE_BLOCK.findall(text)
    helpers = HELPER.findall(text)
    if len(blocks) != 1 or len(helpers) != 2:
        return [f"run_all_checks.sh: {len(blocks)} site-build BASE blocks and {len(helpers)} "
                f"helpers, not 1 and 2"], 0
    script = ("fail=0\n" + "\n".join(helpers) + "\n"
              'python3() { [ -n "$STANDIN_OUT" ] && printf "%s\\n" "$STANDIN_OUT"; '
              'return "$STANDIN_RC"; }\n'
              'run_gate() { printf "GATE %s\\n" "$1"; }\n'
              + blocks[0] + '\nprintf "fail=%s\\n" "$fail"\n')
    failures = []
    for out, rc, gates, want_fail in SUITE_BASE_CASES:
        r = subprocess.run(["bash", "-uo", "pipefail", "-c", script], capture_output=True,
                           text=True, timeout=60,
                           env=dict(os.environ, STANDIN_OUT=out, STANDIN_RC=str(rc)))
        lines = r.stdout.rstrip("\n").split("\n")
        got = [line[5:] for line in lines if line.startswith("GATE ")]
        has_fail = any(line.startswith("  FAIL  ") for line in lines)
        if (r.returncode or got != gates or has_fail is not want_fail
                or lines[-1] != f"fail={int(want_fail)}"):
            failures.append(f"run_all_checks.sh site-build, BASE read printing {out!r} with exit "
                            f"{rc}: want gates {gates!r} and fail={int(want_fail)}; got exit "
                            f"{r.returncode}, {r.stdout!r}, {r.stderr!r}")
    return failures, len(SUITE_BASE_CASES)


def pages_build_failures():
    failures, count = [], 0
    committed = BUILD.read_text(encoding="utf-8")
    forms = {"the committed script": committed}
    for name, text in forms.items():
        if not gates_of(text):
            failures.append(f"pages-build.sh, {name}: no `python3 -I -B` gate call was found")
            continue
        try:
            by_base = base_forms(text)
        except LookupError as exc:
            failures.append(f"pages-build.sh, {name}: {exc}")
            continue
        rc, out, err, calls = build(text, "3.10.12")
        count += 1
        if (rc != 1 or "python3 is Python 3.10.12" not in err or "Python 3.11 or later" not in err
                or not version_check(calls) or calls[1:] != ["--version"] or PASSED in out):
            failures.append(f"pages-build.sh, {name}, with a python3 that reports 3.10 should stop "
                            f"before any gate: exit {rc}, calls {calls!r}, stdout {out!r}, "
                            f"stderr {err!r}")
        # The read of BASE failing stops the build before any gate (set -e on the assignment).
        rc, out, err, calls = build(text, "3.11.5", fail=BASE_READ)
        count += 1
        if rc == 0 or not version_check(calls) or calls[1:] != [BASE_READ] or PASSED in out:
            failures.append(f"pages-build.sh, {name}, with the read of BASE failing should stop "
                            f"before any gate: exit {rc}, calls {calls!r}, stdout {out!r}")
        for base, gates in by_base.items():
            form = f"{name}, BASE {base!r}"
            rc, out, err, calls = build(text, "3.11.5", base=base)
            count += 1
            if (rc != 0 or not version_check(calls) or calls[1:] != [BASE_READ] + gates
                    or out.rstrip("\n").split("\n")[-1] != PASSED):
                failures.append(f"pages-build.sh, {form}, with Python 3.11 should run the version "
                                f"check, the read of BASE and then the gates {gates!r} in order: "
                                f"exit {rc}, calls {calls!r}, stdout {out!r}, stderr {err!r}")
            for i, gate in enumerate(gates):
                rc, out, err, calls = build(text, "3.11.5", fail=gate, base=base)
                count += 1
                if (rc == 0 or not version_check(calls) or calls[1:] != [BASE_READ] + gates[:i + 1]
                        or PASSED in out):
                    failures.append(f"pages-build.sh, {form}, with {gate!r} failing should stop "
                                    f"there without passing: exit {rc}, calls {calls!r}, stdout "
                                    f"{out!r}")
    return failures, count, list(forms)


def palette_gate_failures():
    """Both runners carry PALETTE_CALL outside a comment; pages-build.sh right after the pin gate."""
    failures = []
    for path in (BUILD, SUITE):
        lines = [line for line in path.read_text(encoding="utf-8").splitlines()
                 if not line.lstrip().startswith("#")]
        if not any(PALETTE_CALL in line for line in lines):
            failures.append(f"{path.relative_to(ROOT)} does not run the palette gate as "
                            f"{PALETTE_CALL!r}")
    gates = gates_of(BUILD.read_text(encoding="utf-8"))
    want = PALETTE_CALL[len("python3 "):]
    if want not in gates:
        failures.append(f"scripts/pages-build.sh: the palette call is not read as a gate, so the "
                        f"cases above do not run it: {gates!r}")
    elif PIN_GATE not in gates or gates.index(want) != gates.index(PIN_GATE) + 1:
        failures.append(f"scripts/pages-build.sh runs the palette gate, but not right after "
                        f"{PIN_GATE}, the gate that holds it to its pin: {gates!r}")
    return failures


def palette_block_source():
    """The ok and bad helpers and the palette block, read out of tools/run_all_checks.sh."""
    text = SUITE.read_text(encoding="utf-8")
    helpers = HELPER.findall(text)
    blocks = PALETTE_BLOCK.findall(text)
    if len(helpers) != 2 or len(blocks) != 1 or PALETTE_CALL not in blocks[0]:
        raise LookupError(f"tools/run_all_checks.sh no longer holds the ok and bad helpers and 1 "
                          f"palette block running {PALETTE_CALL!r} in the shape this test reads "
                          f"({len(helpers)} helpers, {len(blocks)} palette blocks)")
    return "\n".join(helpers) + "\n" + blocks[0] + "\n"


def palette_block_failures():
    """Run the palette block of tools/run_all_checks.sh on each of PALETTE_CASES."""
    try:
        source = palette_block_source()
    except (OSError, LookupError) as exc:
        return [f"palette block: {exc}"]
    standin = 'python3() { printf \'%s\\n\' "$*" >> "$STANDIN_LOG"; bash -c "$STANDIN_GATE"; }\n'
    script = "fail=0\n" + standin + source + 'printf "fail=%s\\n" "$fail"\n'
    want_call = [PALETTE_CALL[len("python3 "):]]
    failures = []
    d = Path(tempfile.mkdtemp())
    try:
        log = d / "calls.log"
        for gate, want_fail, needs, refuses in PALETTE_CASES:
            log.write_text("", encoding="utf-8")
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60,
                               env=dict(os.environ, SECURECONFIG_SUITE_JOBS="1", STANDIN_GATE=gate, STANDIN_LOG=str(log)))
            out = r.stdout + r.stderr
            lines = out.rstrip("\n").split("\n")
            calls = log.read_text(encoding="utf-8").splitlines()
            if r.returncode or lines[-1] not in ("fail=0", "fail=1"):
                failures.append(f"palette block on {gate!r}: the harness exited {r.returncode}: "
                                f"{out!r}")
            elif (lines[-1] == "fail=1") is not want_fail:
                failures.append(f"palette block on {gate!r}: expected fail={int(want_fail)}: "
                                f"{out!r}")
            if calls != want_call:
                failures.append(f"palette block on {gate!r}: expected the 1 call {want_call!r}, "
                                f"got {calls!r}")
            missing = [n for n in needs if n not in out]
            present = [n for n in refuses if n in out]
            if missing or present:
                failures.append(f"palette block on {gate!r}: the output lacks {missing!r} or holds "
                                f"{present!r}: {out!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures


def committed_base():
    """BASE of the committed tools/check_draft.py, read as the section reads it."""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", BASE_CODE], cwd=ROOT,
                       capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        raise LookupError(f"the read of BASE from tools/check_draft.py exited {r.returncode}: "
                          f"{r.stdout + r.stderr!r}")
    return r.stdout.strip()


def overflow_source():
    """The ok and bad helpers and the overflow section, its page list (with the staged pages when
    the committed BASE is not "/"), and that BASE, read out of the suite."""
    text = SUITE.read_text(encoding="utf-8")
    helpers = HELPER.findall(text)
    sections = OVERFLOW_SECTION.findall(text)
    lists = OVERFLOW_LIST.findall(sections[0]) if len(sections) == 1 else []
    staged = OVERFLOW_STAGED_LIST.findall(sections[0]) if len(sections) == 1 else []
    if len(helpers) != 2 or len(lists) != 1 or len(staged) != 1:
        raise LookupError(f"tools/run_all_checks.sh no longer holds the ok and bad helpers and 1 "
                          f"overflow section with 1 overflow_pages list and 1 staged list in the "
                          f"shape this test reads ({len(helpers)} helpers, {len(sections)} "
                          f"sections, {len(lists)} lists, {len(staged)} staged lists)")
    base = committed_base()
    pages = lists[0].split() + (staged[0].split() if base != "/" else [])
    return "\n".join(helpers) + "\n" + sections[0], pages, base


def overflow_tree(d, pages, remove=(), add=()):
    """A scratch tree under d with the committed tools/check_draft.py and the tools modules it
    imports (OVERFLOW_TOOLS), so the section reads the committed BASE, a generated file for each
    page, 404.html (and site/draft/404.html when the list holds staged pages), and the changes. A
    folder path (ending with /) gets its index.html; a non-folder page, such as the unlisted
    /advisories/n8n-2026-11-07-jposluns.html, gets its own file."""
    (d / "tools").mkdir(exist_ok=True)
    for name in OVERFLOW_TOOLS:
        shutil.copyfile(ROOT / "tools" / name, d / "tools" / name)
    if any(page.startswith("/draft/") for page in pages):
        (d / "site" / "draft").mkdir(parents=True, exist_ok=True)
        (d / "site" / "draft" / "404.html").write_text("<!doctype html><title>404</title>\n",
                                                        encoding="utf-8")
    for page in pages:
        if page.endswith("/"):
            target = d / f"site{page}index.html"
        else:
            target = d / f"site{page}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("<!doctype html><title>page</title>\n", encoding="utf-8")
    (d / "site" / "404.html").write_text("<!doctype html><title>404</title>\n", encoding="utf-8")
    for name in remove:
        (d / name).unlink()
    for name in add:
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text("<!doctype html><title>extra</title>\n", encoding="utf-8")


def running(pid_file):
    """The PID recorded in pid_file when that process still runs, else None."""
    try:
        pid = int(pid_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    # A process that ended but is not reaped yet (an orphan waits for its new parent) answers the
    # kill too; on Linux its state in /proc says so.
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return pid
    return None if stat.rpartition(") ")[2].startswith("Z") else pid


def survivors(d, stop=True):
    """The stand-ins started under d (the server and the check) that still run, each stopped by
    its PID unless stop is false."""
    found = []
    for name in PID_FILES:
        pid = running(d / name)
        if pid is not None:
            found.append(name)
            if stop:
                os.kill(pid, signal.SIGTERM)
    return found


def run_in_group(argv, d, env):
    """Run argv in d in a process group the harness creates: (exit, stdout, stderr). On a timeout
    the group is stopped before argv is reaped, and the exit is None."""
    p = subprocess.Popen(argv, cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         env=env, start_new_session=True)
    try:
        stdout, stderr = p.communicate(timeout=120 * SCALE)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        stdout, stderr = p.communicate()
        return None, stdout, stderr
    return p.returncode, stdout, stderr


def started_late(d, names):
    """Wait up to 2 seconds for each of names under d, which a process forked just before a signal
    writes when it is not stopped first; then the stand-ins under d that still run."""
    deadline = time.monotonic() + 2 * SCALE
    while not all((d / n).exists() for n in names) and time.monotonic() < deadline:
        time.sleep(0.05)
    return survivors(d, stop=False)


def overflow_env(d, browser, gate, require):
    return dict(os.environ, SECURECONFIG_SUITE_JOBS="1", PATH=f"{d / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                STANDIN_LOG=str(d / "calls.log"), STANDIN_BROWSER=str(browser),
                STANDIN_GATE=gate, STANDIN_PYTHON=sys.executable,
                STANDIN_SERVER_PID=str(d / "server.pid"), STANDIN_CHECK_PID=str(d / "check.pid"),
                STANDIN_BASE_READ=BASE_READ, SECURECONFIG_REQUIRE_OVERFLOW=require)


def overflow_bin(d, python=None):
    """d/bin with the stand-in node, and the stand-in python3 when one is given."""
    (d / "bin").mkdir()
    for name, body in (("node", NODE_STANDIN), ("python3", python)):
        if body is not None:
            (d / "bin" / name).write_text(body, encoding="utf-8")
            (d / "bin" / name).chmod(0o755)


def overflow_failures():
    """Run the overflow section of tools/run_all_checks.sh on each of OVERFLOW_CASES."""
    try:
        source, pages, base = overflow_source()
    except (OSError, LookupError, subprocess.SubprocessError) as exc:
        return [f"overflow section: {exc}"], 0
    ok_line = OVERFLOW_OK_LINE.format(len(pages))
    cases = OVERFLOW_CASES + (OVERFLOW_ROOT_CASES if base == "/" else OVERFLOW_STAGED_CASES)
    script = (f"trap 'printf \"{EXIT_TRAP}\\n\"' EXIT\nfail=0\n" + OVERFLOW_PYTHON + source
              + 'printf "fail=%s\\n" "$fail"\nprintf "signal traps=%s\\n" "$(trap -p HUP INT TERM)"\n')
    bash = shutil.which("bash")
    check = re.compile(r"node \.baseline/check_overflow\.js --base http://127\.0\.0\.1:[0-9]+ "
                       + re.escape(" ".join(pages)))
    failures = []
    for (case, gate, browser, has_node, require, remove, add, want_fail, started, needs,
         refuses) in cases:
        needs = [ok_line if n == OVERFLOW_OK else n for n in needs]
        refuses = [ok_line if n == OVERFLOW_OK else n for n in refuses]
        d = Path(tempfile.mkdtemp())
        try:
            overflow_tree(d, pages, remove, add)
            overflow_bin(d)
            env = overflow_env(d, browser, gate, require)
            if not has_node:
                # Only what the section runs before it looks for node: find and sort.
                (d / "nonode").mkdir()
                for tool in ("find", "sort"):
                    (d / "nonode" / tool).symlink_to(shutil.which(tool))
                env["PATH"] = str(d / "nonode")
            (d / "calls.log").write_text("", encoding="utf-8")
            rc, stdout, stderr = run_in_group([bash, "-c", script], d, env)
            out = stdout + stderr
            calls = (d / "calls.log").read_text(encoding="utf-8").splitlines()
            left = survivors(d)
            fails = re.findall(r"^fail=([01])$", out, re.M)
            if rc or fails not in (["0"], ["1"]):
                failures.append(f"overflow section, {case}: the harness exited {rc}: {out!r}")
            elif (fails == ["1"]) is not want_fail:
                failures.append(f"overflow section, {case}: expected fail={int(want_fail)}: {out!r}")
            if ("\nsignal traps=\n" not in stdout
                    or not stdout.rstrip("\n").endswith(EXIT_TRAP)):
                failures.append(f"overflow section, {case}: the HUP, INT and TERM traps are not "
                                f"reset, or the EXIT trap did not run last: {out!r}")
            browser_calls = [c for c in calls if c.startswith("node -e ")]
            check_calls = [c for c in calls if not c.startswith("node -e ")]
            want_browser = 1 if has_node and not remove else 0
            if (len(browser_calls) != want_browser
                    or any(HEADLESS_SHELL not in c or "existsSync" not in c
                           or "launch" in c for c in browser_calls)):
                failures.append(f"overflow section, {case}: expected {want_browser} Chromium "
                                f"check asking playwright for its headless shell's path, got "
                                f"{browser_calls!r}")
            if len(check_calls) != int(started) or not all(check.fullmatch(c) for c in check_calls):
                failures.append(f"overflow section, {case}: expected {int(started)} check call "
                                f"on the {len(pages)} listed pages, got {check_calls!r}")
            if (d / "server.pid").exists() is not started:
                failures.append(f"overflow section, {case}: the server "
                                f"{'did not start' if started else 'started'}")
            if left:
                failures.append(f"overflow section, {case}: {left!r} still ran after the section")
            missing = [n for n in needs if n not in out]
            present = [n for n in refuses if n in out]
            if missing or present:
                failures.append(f"overflow section, {case}: the output lacks {missing!r} or holds "
                                f"{present!r}: {out!r}")
        finally:
            survivors(d)
            shutil.rmtree(d, ignore_errors=True)
    signal_failures, signal_cases = overflow_signal_failures(script, pages)
    return failures + signal_failures, len(cases) + signal_cases


def interrupt(d, argv, env, ready, group_int=False):
    """Start argv in d in a process group the harness creates and, once the stand-in that records
    its PID in d/ready runs, send an INT to that group or a TERM to argv's own PID: (exit, output,
    the stand-ins still running when argv exited). Those are given up to 5 seconds to end, so what
    they write afterwards lands, and are then stopped by their PIDs; the group is stopped too if
    argv was never reaped."""
    p = subprocess.Popen(argv, cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=env, start_new_session=True)
    try:
        deadline = time.monotonic() + 60 * SCALE
        while running(d / ready) is None and p.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        if p.poll() is None:
            if group_int:
                os.killpg(p.pid, signal.SIGINT)
            else:
                p.send_signal(signal.SIGTERM)
        # What still runs once the suite's own PID has exited, before its output is read to the
        # end (a shell it left behind would hold that output open).
        try:
            p.wait(timeout=60 * SCALE)
            left = survivors(d, stop=False)
        except subprocess.TimeoutExpired:
            left = survivors(d, stop=False) + ["the suite"]
            os.killpg(p.pid, signal.SIGKILL)
        deadline = time.monotonic() + 5 * SCALE
        while survivors(d, stop=False) and time.monotonic() < deadline:
            time.sleep(0.1)
        survivors(d)
        out, _ = p.communicate(timeout=120 * SCALE)
        return p.returncode, out, left
    finally:
        survivors(d)
        if p.returncode is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()


def window(text, line):
    """text with a TERM sent to the running shell just before line, the record of a launch's PID,
    so the signal lands between the launch and that record; None when line is not in text."""
    if text.count(line) != 1:
        return None
    indent = line[:len(line) - len(line.lstrip(" "))]
    return text.replace(line, f'{indent}kill -TERM "$BASHPID"\n{line}')


def overflow_signal_failures(script, pages):
    """A TERM to the shell running the overflow section, an INT to the process group of the suite
    run with --sections overflow, a TERM to the suite's own PID in that run, and a TERM between the
    launch of the server, or of the check, and the record of its PID. Each shell is to die by the
    signal it got, as a Popen exit of minus that signal's number."""
    failures = []
    bash = shutil.which("bash")
    d = Path(tempfile.mkdtemp())
    try:
        overflow_tree(d, pages)
        overflow_bin(d)
        rc, out, left = interrupt(d, [bash, "-c", script], overflow_env(d, 0, "sleep 60", ""),
                                  "check.pid")
        if (rc != -signal.SIGTERM or left or not (d / "check.pid").exists()
                or EXIT_TRAP not in out):
            failures.append(f"overflow section, a TERM while the check runs: expected death by "
                            f"TERM after the EXIT trap and nothing left running; got exit {rc}, "
                            f"{left!r} still running: {out!r}")
    finally:
        survivors(d)
        shutil.rmtree(d, ignore_errors=True)
    d = Path(tempfile.mkdtemp())
    try:
        overflow_tree(d, pages)
        overflow_bin(d, OVERFLOW_SECTIONS_PYTHON)
        (d / "tools").mkdir(exist_ok=True)
        (d / "tools" / "run_all_checks.sh").write_text(SUITE.read_text(encoding="utf-8"),
                                                       encoding="utf-8")
        rc, out, left = interrupt(d, [bash, str(d / "tools" / "run_all_checks.sh"), "--sections",
                                      "overflow"], overflow_env(d, 0, "sleep 60", ""), "check.pid",
                                  group_int=True)
        if (rc != -signal.SIGINT or left or not (d / "check.pid").exists()
                or "Sections selected: overflow" not in out):
            failures.append(f"--sections overflow, an INT to the process group while the check "
                            f"runs: expected death by INT and nothing left running; got exit {rc}, "
                            f"{left!r} still running: {out!r}")
    finally:
        survivors(d)
        shutil.rmtree(d, ignore_errors=True)
    # Row 3.49: a TERM sent only to the suite's own PID reaches the section's shell, a child of
    # the serial run, through the serial run's supervisor.
    d = Path(tempfile.mkdtemp())
    try:
        overflow_tree(d, pages)
        overflow_bin(d, OVERFLOW_SECTIONS_PYTHON)
        (d / "tools").mkdir(exist_ok=True)
        (d / "tools" / "run_all_checks.sh").write_text(SUITE.read_text(encoding="utf-8"),
                                                       encoding="utf-8")
        rc, out, left = interrupt(d, [bash, str(d / "tools" / "run_all_checks.sh"), "--sections",
                                      "overflow"], overflow_env(d, 0, "sleep 60", ""), "check.pid")
        if (rc != -signal.SIGTERM or left or not (d / "check.pid").exists()
                or "Sections selected: overflow" not in out):
            failures.append(f"--sections overflow, a TERM to the suite's own PID while the check "
                            f"runs: expected death by TERM and nothing left running; got exit "
                            f"{rc}, {left!r} still running: {out!r}")
    finally:
        survivors(d)
        shutil.rmtree(d, ignore_errors=True)
    for launch, line, names in (("the server", "  overflow_pid=$!\n", ["server.pid"]),
                                ("the check", "    overflow_check_pid=$!\n",
                                 ["server.pid", "check.pid"])):
        injected = window(script, line)
        if injected is None:
            failures.append(f"overflow section: the record of {launch}'s PID, {line!r}, is not "
                            f"in the section once, so a TERM cannot be sent just before it")
            continue
        d = Path(tempfile.mkdtemp())
        try:
            overflow_tree(d, pages)
            overflow_bin(d)
            started = time.monotonic()
            rc, stdout, stderr = run_in_group([bash, "-c", injected], d,
                                              overflow_env(d, 0, "sleep 60", ""))
            took = time.monotonic() - started
            left = started_late(d, names)
            if (rc != -signal.SIGTERM or left or EXIT_TRAP not in stdout
                    or took > STOP_SECONDS * SCALE):
                failures.append(f"overflow section, a TERM between the launch of {launch} and "
                                f"the record of its PID: expected death by TERM after the EXIT "
                                f"trap, nothing left running and no more than "
                                f"{STOP_SECONDS * SCALE:g} s; got exit {rc} after {took:.1f} s, "
                                f"{left!r} still running, files {sorted(p.name for p in d.iterdir())!r}: "
                                f"{stdout + stderr!r}")
        finally:
            survivors(d)
            shutil.rmtree(d, ignore_errors=True)
    return failures, 5


PLUGIN_SECTION = re.compile(r"^# section: plugin\n.*?(?=^# section: )", re.M | re.S)
# The stand-in plugin build changes nothing, unless STANDIN_SIGNAL names a signal: then it removes
# a folder of plugin/, rewrites a file of it and adds one, as an interrupted build could leave it,
# and sends that signal to its process group, which holds the shell running the section. When
# STANDIN_LATE names a file, it first starts a child whose TERM trap waits half a second, adds a
# file to plugin/ and then creates that file, so the child writes into plugin/ after the build's
# own shell has died.
PLUGIN_STANDIN = """if [ -n "${STANDIN_LATE:-}" ]; then
  ( trap 'sleep 0.5; printf "late\\\\n" > plugin/late.md; : > "$STANDIN_LATE"; exit 0' TERM
    : > "$STANDIN_LATE.ready"
    for _ in $(seq 600); do sleep 0.05; done ) &
  until [ -e "$STANDIN_LATE.ready" ]; do sleep 0.01; done
fi
if [ -n "${STANDIN_SIGNAL:-}" ]; then
  rm -rf plugin/skills
  printf 'partial\\n' > plugin/plugin.json
  printf 'new\\n' > plugin/added.md
  kill -s "$STANDIN_SIGNAL" 0
  sleep 30
fi
"""
# Stand-ins for mktemp and mkdir, first on PATH in the taken-name case. mktemp -u prints the name
# of a folder that already holds a file, as if another process had created that path first; any
# other mktemp call creates nothing, sends a TERM to its process group and fails as mktemp does
# when it cannot create a folder. mkdir runs the real mkdir and, when an argument is that name,
# then sends a TERM to its process group, before it returns to the section's shell.
PLUGIN_TAKEN_STANDINS = {
    "mktemp": ('case " $* " in *" -u "*) printf \'%s\\n\' "$STANDIN_TAKEN"; exit 0 ;; esac\n'
               'printf \'mktemp: failed to create directory\\n\' >&2\n'
               'kill -TERM 0\n'
               'exit 1\n'),
    "mkdir": ('{real} "$@"\n'
              'rc=$?\n'
              'for arg in "$@"; do\n'
              '  if [ "$arg" = "$STANDIN_TAKEN" ]; then kill -TERM 0; fi\n'
              'done\n'
              'exit "$rc"\n'),
}
# A stand-in for mktemp, first on PATH in the late-exit case: it makes the folder with the real
# mktemp and prints its name, then waits, sends a TERM to its process group and waits again before
# it exits, so the TERM lands after mktemp -d printed the name and before it exited. Under bash
# --posix a trapped TERM interrupts read, and a section that read up to the end of mktemp's output
# lost the name it had read and left the folder (row 3.124).
PLUGIN_LATE_EXIT_STANDINS = {
    "mktemp": ('made=$({real} "$@") || exit\n'
               'printf \'%s\\n\' "$made"\n'
               'sleep {pause}\n'
               'kill -TERM 0\n'
               'sleep {pause}\n'),
}
PLUGIN_STANDIN_SETS = {"taken": PLUGIN_TAKEN_STANDINS, "late exit": PLUGIN_LATE_EXIT_STANDINS}
# A stand-in for bash's printf, defined before the section in the split-name case, where TMPDIR
# holds a newline. A call whose output holds a NUL and a newline, as the subshell's print of the
# name mktemp -d made then does, writes that output in 2 writes, split after its first newline,
# as bash's own printf was seen to do under strace in #1380's round-2 QA. Between them it makes a
# folder holding a file at the relative rest of the name up to its NUL, sends a TERM to its
# process group and waits. Under bash --posix that TERM interrupts the read that has taken the
# first part, so the read after it gets only the relative rest (row 3.124). Any other call runs
# bash's printf as it is.
PLUGIN_SPLIT_PRINTF = r"""printf() {
  builtin printf "$@" > "$STANDIN_SPLIT" || return
  if [ "$(tr -d '\000' < "$STANDIN_SPLIT" | wc -c)" = "$(wc -c < "$STANDIN_SPLIT")" ] \
      || [ "$(wc -l < "$STANDIN_SPLIT")" -eq 0 ]; then
    cat "$STANDIN_SPLIT"
    return
  fi
  head -n 1 "$STANDIN_SPLIT"
  standin_rest=$(tail -n +2 "$STANDIN_SPLIT" | tr -d '\000')
  mkdir -p -- "$standin_rest"
  builtin printf 'not the section'"'"'s\n' > "$standin_rest/other.txt"
  kill -TERM 0
  sleep {pause}
  tail -n +2 "$STANDIN_SPLIT"
}
"""
# (case, the signal the stand-in build sends to its process group or "", the command written in
# just after the `rm -rf plugin || return` line of plugin_put_back or "", the stand-ins: a key of
# PLUGIN_STANDIN_SETS for those first on PATH, "split" for PLUGIN_SPLIT_PRINTF with a TMPDIR that
# holds a newline, or "", whether the stand-in build starts the child that writes
# late, whether the section runs under bash --posix, the expected exit). `$$` in that command
# names the section's shell, not the subshell that runs the restore.
PLUGIN_CASES = (
    ("no signal", "", "", "", False, False, 0),
    ("a TERM to the section's shell just after rm -rf plugin", "", 'kill -TERM "$$"', "",
     False, False, -signal.SIGTERM),
    ("a TERM to the process group just after rm -rf plugin", "", "kill -TERM 0", "", False,
     False, -signal.SIGTERM),
    ("a TERM to the process group during the build", "TERM", "", "", False, False,
     -signal.SIGTERM),
    ("an INT to the process group during the build", "INT", "", "", False, False,
     -signal.SIGINT),
    ("a HUP to the process group during the build", "HUP", "", "", False, False,
     -signal.SIGHUP),
    ("a TERM to the process group as the folder's name meets a path another process made", "",
     "", "taken", False, False, -signal.SIGTERM),
    ("a TERM to the process group during the build, with a child of the build that writes into "
     "plugin/ half a second after it", "TERM", "", "", True, False, -signal.SIGTERM),
    ("a TERM to the process group after mktemp -d printed the folder's name and before it "
     "exited, under bash --posix", "", "", "late exit", False, True, -signal.SIGTERM),
    ("a TERM to the process group between the 2 writes of a folder's name that holds a newline, "
     "under bash --posix", "", "", "split", False, True, -signal.SIGTERM),
)


def plugin_tree(d):
    """A plugin/ under d with nested folders, an executable file and a symbolic link."""
    (d / "plugin" / "skills" / "secureconfig" / "references").mkdir(parents=True)
    (d / "plugin" / "plugin.json").write_text('{\n  "version": "1.0.1"\n}\n', encoding="utf-8")
    (d / "plugin" / "skills" / "secureconfig" / "SKILL.md").write_text("# Skill\n",
                                                                       encoding="utf-8")
    (d / "plugin" / "skills" / "secureconfig" / "references" / "a.md").write_bytes(b"a\r\nb\n")
    script = d / "plugin" / "skills" / "secureconfig" / "run.sh"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    script.chmod(0o755)
    (d / "plugin" / "skills" / "link.md").symlink_to("secureconfig/SKILL.md")


def plugin_state(root):
    """Each path under root with its type, mode and bytes or link target."""
    found = {}
    for path in sorted(root.rglob("*")):
        st = path.lstat()
        if path.is_symlink():
            found[str(path.relative_to(root))] = ("link", os.readlink(path))
        elif path.is_dir():
            found[str(path.relative_to(root))] = ("dir", st.st_mode)
        else:
            found[str(path.relative_to(root))] = ("file", st.st_mode, path.read_bytes())
    return found


def plugin_failures():
    """Run the plugin section of tools/run_all_checks.sh, with the ok and bad helpers, on each of
    PLUGIN_CASES in a scratch tree, and require plugin/ to be as it was, byte for byte, with no
    folder left in TMPDIR but the taken one, which must keep its file, and the shell to exit 0 or
    die by the signal."""
    text = SUITE.read_text(encoding="utf-8")
    helpers = HELPER.findall(text)
    sections = PLUGIN_SECTION.findall(text)
    if len(helpers) != 2 or len(sections) != 1:
        return [f"plugin section: tools/run_all_checks.sh no longer holds the ok and bad helpers "
                f"and 1 plugin section in the shape this test reads ({len(helpers)} helpers, "
                f"{len(sections)} sections)"], 0
    lines = sections[0].split("\n")
    # The restore's own removal, the one its `cp -a "$plugin_tmp" plugin` follows.
    removes = [i for i, line in enumerate(lines[:-1]) if line.strip() == "rm -rf plugin || return"
               and lines[i + 1].strip().startswith('cp -a "$plugin_tmp" plugin')]
    bash = shutil.which("bash")
    failures = []
    for case, sent, inject, standins, late, posix, want_rc in PLUGIN_CASES:
        section = sections[0]
        if inject:
            if len(removes) != 1:
                failures.append(f"plugin section, {case}: the section holds {len(removes)} "
                                f"`rm -rf plugin || return` lines right above its restore's copy, "
                                f"not 1, so a TERM cannot be sent after it")
                continue
            line = lines[removes[0]]
            indent = line[:len(line) - len(line.lstrip(" "))]
            section = "\n".join(lines[:removes[0] + 1] + [f"{indent}{inject}"]
                                + lines[removes[0] + 1:])
        split = standins == "split"
        prefix = PLUGIN_SPLIT_PRINTF.replace("{pause}", f"{0.5 * SCALE:g}") if split else ""
        script = (prefix + "\n".join(helpers) + "\nfail=0\n" + section
                  + 'printf "fail=%s\\n" "$fail"\n'
                  + 'printf "signal traps=%s\\n" "$(trap -p HUP INT TERM)"\n')
        d = Path(tempfile.mkdtemp())
        try:
            (d / "scripts").mkdir()
            (d / "scripts" / "build-plugin.sh").write_text(PLUGIN_STANDIN, encoding="utf-8")
            tmp = d / "tmp" / "a\nb" if split else d / "tmp"
            tmp.mkdir(parents=True)
            plugin_tree(d)
            before = plugin_state(d / "plugin")
            env = dict(os.environ, SECURECONFIG_SUITE_JOBS="1", TMPDIR=str(tmp),
                       STANDIN_SIGNAL=sent)
            if split:
                env["STANDIN_SPLIT"] = str(d / "split.out")
            keep = {}
            if standins == "taken":
                (d / "tmp" / "taken").mkdir()
                (d / "tmp" / "taken" / "other.txt").write_text("not the section's\n",
                                                               encoding="utf-8")
                keep = {"taken": plugin_state(d / "tmp" / "taken")}
                env["STANDIN_TAKEN"] = str(d / "tmp" / "taken")
            if standins in PLUGIN_STANDIN_SETS:
                (d / "bin").mkdir()
                for name, body in PLUGIN_STANDIN_SETS[standins].items():
                    real = shutil.which(name)
                    body = body.replace("{real}", real).replace("{pause}", f"{0.5 * SCALE:g}")
                    (d / "bin" / name).write_text("#!/bin/sh\n" + body, encoding="utf-8")
                    (d / "bin" / name).chmod(0o755)
                env["PATH"] = f"{d / 'bin'}{os.pathsep}{env.get('PATH', '')}"
            if late:
                env["STANDIN_LATE"] = str(d / "late.done")
            argv = [bash, "--posix", "-c", script] if posix else [bash, "-c", script]
            rc, stdout, stderr = run_in_group(argv, d, env)
            out = stdout + stderr
            if late:
                # The child's write lands after the section's shell has exited unless the section
                # waited for it, so plugin/ is read only once the child is done.
                deadline = time.monotonic() + 10 * SCALE
                while not (d / "late.done").exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                if not (d / "late.done").exists():
                    failures.append(f"plugin section, {case}: the stand-in build's child never "
                                    f"wrote into plugin/: {out!r}")
                    continue
            left = {p.name: plugin_state(p) for p in tmp.iterdir()}
            after = plugin_state(d / "plugin") if (d / "plugin").is_dir() else {}
            changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            if split:
                # The section cannot confirm the name it read, so it must remove nothing: the
                # folder mktemp -d made stays, empty, and a FAIL line names it, and the folder at
                # the relative rest of its name keeps its file.
                made = sorted(left)
                rest = d / "b"
                decoys = sorted(p.name for p in rest.iterdir()) if rest.is_dir() else []
                kept = (len(made) == 1 and decoys == made
                        and (rest / made[0] / "other.txt").is_file()
                        and (rest / made[0] / "other.txt").read_text(encoding="utf-8")
                        == "not the section's\n")
                # The FAIL line names TMPDIR, which holds a newline, so it is read to the end.
                named = (len(made) == 1 and "  FAIL  " in out
                         and made[0] in out[out.index("  FAIL  "):])
                if (rc != want_rc or after != before or len(made) != 1 or left[made[0]] != {}
                        or not kept or not named):
                    failures.append(f"plugin section, {case}: expected exit {want_rc}, plugin/ as "
                                    f"it was, in TMPDIR only the folder mktemp -d made, empty and "
                                    f"named on a FAIL line, and the folder at the relative rest "
                                    f"of its name kept with its file; got exit {rc}, {changed!r} "
                                    f"changed, {left!r} left, {decoys!r} at the relative rest: "
                                    f"{out!r}")
                continue
            if rc != want_rc or left != keep or after != before:
                failures.append(f"plugin section, {case}: expected exit {want_rc}, plugin/ as it "
                                f"was and in TMPDIR only {sorted(keep)!r}, as it was; got exit "
                                f"{rc}, {changed!r} changed, {left!r} left: {out!r}")
            elif want_rc == 0 and ("  ok    plugin/ matches a fresh build" not in out
                                   or "\nfail=0\n" not in stdout
                                   or "\nsignal traps=\n" not in stdout):
                failures.append(f"plugin section, {case}: expected the ok line, fail=0 and the "
                                f"HUP, INT and TERM traps reset: {out!r}")
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return failures, len(PLUGIN_CASES)


LLMS = ROOT / "scripts" / "build-llms-full.sh"
LLMS_NAME = re.compile(r"secureconfig-llms\.([0-9a-f-]{36})\.([0-9]+)\.([0-9]+)\.([0-9]+)\.[A-Za-z0-9]+")
# A stand-in rm first on PATH that fails, with a message as rm's own, for an entry named *.Stuck00001
# and runs the real rm, the first one on PATH after the scratch tree's bin, for anything else.
STANDIN_RM = """#!/usr/bin/env bash
for arg; do
  case $arg in
    *.Stuck00001) printf "rm: cannot remove '%s/kept': Permission denied\\n" "$arg" >&2; exit 1 ;;
  esac
done
PATH=${PATH#*:} exec rm "$@"
"""


def proc_start(pid):
    """The start time of process pid, field 22 of /proc/PID/stat, or None when it has ended."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(") ")[2].split()[19]
    except (OSError, IndexError):
        return None


def llms_failures():
    """scripts/build-llms-full.sh --check, copied into a scratch tree with its guide list cut to
    README.md and a stand-in python3 first on PATH that records its arguments and prints nothing,
    with TMPDIR set to a folder holding a folder named as the build names its own for a process that
    has ended, beside a folder named for this live process, for another boot ID, for another PID
    namespace, with another name, and for this live process with a leading zero in its PID or
    start time, each holding a file, a symbolic link and a file named as the stale folder is, and a
    second stale folder that a stand-in rm cannot remove (row 3.110). The build must remove the
    stale folder only, keep every other entry with its file and bytes, print nothing of rm's
    message, name its own folder with this boot ID and namespace, remove it and exit 1, since the
    tree has no site/llms-full.txt. Returns (failures, whether the case ran): without /proc's boot
    ID and PID namespace it does not run."""
    failures = []
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="utf-8").strip()
        ns = re.sub(r"[^0-9]", "", os.readlink("/proc/self/ns/pid"))
    except OSError:
        return failures, False
    d = Path(tempfile.mkdtemp())
    try:
        text = LLMS.read_text(encoding="utf-8")
        cut, count = re.subn(r"(?ms)^files=\(\n.*?^\)\n", "files=(\n  README.md\n)\n", text)
        if count != 1:
            return [f"build-llms-full.sh: no `files=(` list to cut in {LLMS}"], True
        for sub in ("scripts", "site", "bin", "tmp", "outside"):
            (d / sub).mkdir()
        (d / "scripts" / "build-llms-full.sh").write_text(cut, encoding="utf-8")
        (d / "README.md").write_text("# Read me\n", encoding="utf-8")
        (d / "bin" / "python3").write_text('#!/usr/bin/env bash\nprintf \'%s\\n\' "${@: -1}" >> "$STANDIN_LOG"\n',
                                           encoding="utf-8")
        (d / "bin" / "python3").chmod(0o755)
        (d / "bin" / "rm").write_text(STANDIN_RM, encoding="utf-8")
        (d / "bin" / "rm").chmod(0o755)
        tmp = d / "tmp"
        ended = subprocess.Popen(["sleep", "60"])
        ended_start = proc_start(ended.pid)
        ended.kill()
        ended.wait()
        me, mine = os.getpid(), proc_start(os.getpid())
        other_boot = boot[:-1] + ("0" if boot[-1] != "0" else "1")
        stale = f"secureconfig-llms.{boot}.{ns}.{ended.pid}.{ended_start}.Stale00001"
        kept = {}
        for name in (stale, f"secureconfig-llms.{boot}.{ns}.{me}.{mine}.Live000001",
                     f"secureconfig-llms.{other_boot}.{ns}.{ended.pid}.{ended_start}.Boot000001",
                     f"secureconfig-llms.{boot}.{int(ns) + 1}.{ended.pid}.{ended_start}.Ns00000001",
                     f"secureconfig-llms.{boot}.{ns}.0{me}.{mine}.Zero000001",
                     f"secureconfig-llms.{boot}.{ns}.{me}.0{mine}.Zero000002",
                     f"secureconfig-llms.{boot}.{ns}.{ended.pid}.{ended_start}.Stuck00001",
                     "secureconfig-llms.leftover"):
            (tmp / name).mkdir()
            (tmp / name / "kept").write_text(f"{name}\n", encoding="utf-8")
            kept[name] = f"{name}\n"
        del kept[stale]
        (d / "outside" / "kept").write_text("outside\n", encoding="utf-8")
        link = f"secureconfig-llms.{boot}.{ns}.{ended.pid}.{ended_start}.Link000001"
        (tmp / link).symlink_to(d / "outside")
        kept[link] = "outside\n"
        plain = f"secureconfig-llms.{boot}.{ns}.{ended.pid}.{ended_start}.File000001"
        (tmp / plain).write_text("a file\n", encoding="utf-8")
        env = dict(os.environ, PATH=f"{d / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                   TMPDIR=str(tmp), STANDIN_LOG=str(d / "log"))
        p = subprocess.run(["bash", "scripts/build-llms-full.sh", "--check"], cwd=d, env=env,
                           capture_output=True, text=True, timeout=60 * SCALE)
        after = sorted(x.name for x in tmp.iterdir())
        want = sorted([*kept, plain])
        intact = all((tmp / name / "kept").exists()
                     and (tmp / name / "kept").read_text(encoding="utf-8") == body
                     for name, body in kept.items()) and (tmp / plain).read_text(encoding="utf-8") == "a file\n"
        log = (d / "log").read_text(encoding="utf-8").splitlines() if (d / "log").exists() else []
        built = Path(log[-1]) if log else None
        match = LLMS_NAME.fullmatch(built.parent.name) if built else None
        if p.returncode != 1 or after != want or not intact or "Stuck00001" in p.stdout + p.stderr:
            failures.append(f"build-llms-full.sh beside a folder an ended run left: exit {p.returncode} "
                            f"(wanted 1), TMPDIR holds {after!r}, wanted {want!r}, the others intact "
                            f"{intact}, wanted nothing of rm's message: {p.stdout!r} {p.stderr!r}")
        if not (match and match.group(1) == boot and match.group(2) == ns):
            failures.append(f"build-llms-full.sh named its folder {built.parent.name if built else None!r}, "
                            f"not secureconfig-llms.{boot}.{ns}.PID.START.XXXXXXXXXX")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures, True


def main():
    failures = run_gate_failures()
    build_failures, build_cases, forms = pages_build_failures()
    failures += build_failures
    suite_base_cases_failures, suite_base_cases = suite_base_failures()
    failures += suite_base_cases_failures
    if not suite_base_cases_failures:
        print(f"  ok    {suite_base_cases} cases of run_all_checks.sh's site-build BASE read (a "
              f"failed or empty read a FAIL line and no gate; / and /draft/ each their gates)")
    failures += palette_gate_failures()
    failures += palette_block_failures()
    overflow_cases_failures, overflow_cases = overflow_failures()
    failures += overflow_cases_failures
    plugin_cases_failures, plugin_cases = plugin_failures()
    failures += plugin_cases_failures
    failures += sections_failures()
    llms_cases_failures, llms_ran = llms_failures()
    failures += llms_cases_failures
    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {len(RUN_GATE_CASES)} run_gate cases and {build_cases} pages-build.sh cases "
          f"(Python 3.10 refused before any gate; with 3.11, every gate in order, and each gate's "
          f"failure stopping the build, in {' and '.join(forms)}), the palette gate in both "
          f"runners, {len(PALETTE_CASES)} cases of run_all_checks.sh's palette block (decided "
          f"by the exit code only: 0 passes, 1, 2, any other code and a crash fail, and an "
          f"exit 1 with a traceback line is reported as a crash), {overflow_cases} cases of its "
          f"overflow section (a SKIP or, when required, a FAIL without node or Chromium; 0 "
          f"passes and any other code fails; a missing or unlisted page fails; nothing left "
          f"running, and death by the signal, after a TERM, an INT to the process group of "
          f"--sections overflow, a TERM to the suite's own PID under --sections overflow, or a "
          f"TERM between a launch and the record of its PID), "
          f"{plugin_cases} cases of its plugin section (plugin/ as it was, byte for byte, and no "
          f"folder left, with no signal or after a TERM just after the restore's rm -rf plugin, a "
          f"TERM, INT or HUP to the process group during the build, a TERM during the build with "
          f"a child of the build that writes into plugin/ after it, a TERM as the folder's "
          f"name meets a path another process made, which is kept, or a TERM after mktemp -d "
          f"printed the folder's name and before it exited, under bash --posix, and death by "
          f"that signal; and after a TERM between the 2 writes of a folder's name that holds a "
          f"newline, under bash --posix, that folder kept and named on a FAIL line, nothing "
          f"removed and death by that TERM), and "
          f"{len(SECTIONS_CASES)} cases of run_all_checks.sh --sections (only the named sections "
          f"and those they depend on after the preflight, in the file's order; an unknown or "
          f"empty name, or one holding "
          f"anything but letters, digits and hyphens, refused before any gate)"
          f"{'; and 1 case of build-llms-full.sh (only the folder an ended run left removed)' if llms_ran else ''}")
    if not llms_ran:
        print("  SKIP  build-llms-full.sh beside a folder an ended run left: /proc gives no boot ID "
              "or PID namespace here, so the build names no folder for its process")
    return 0


if __name__ == "__main__":
    sys.exit(main())
