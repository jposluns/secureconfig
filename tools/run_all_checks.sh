#!/usr/bin/env bash
# Whole-corpus gate suite for secureconfig.
#
# Every gate here is deterministic and offline: no gate reaches the network, so no
# vendor outage or rate limit can change a gate's answer. The CI job that runs this
# suite is not offline: .github/workflows/checks.yml fetches its pinned actions,
# Python, shellcheck, and playwright with its Chromium before the suite starts, and
# an outage there can fail the job. External link rot is caught separately by the weekly lychee sweep, which
# stays advisory so that a site being down cannot block a merge.
#
# Usage: tools/run_all_checks.sh [--sections NAME[,NAME...]]   (runs from any directory)
#
# With no argument every section runs. That is the whole-corpus run, which CI makes on every pull
# request, weekly and on demand, which also runs at every release and whenever the selector falls
# back, and is to run nightly on the project's development host once that job is set up; only it
# ends with "All gates passed.".
# With --sections, the named sections and their prerequisites run, in this file's order;
# tools/select_gates.py names them from a pull request's changed paths (advisory until the selector
# and a sharded runner are built and reviewed: CI prints its list and runs the whole suite), and
# names every section when the pull request changes any path other than the
# root project records CHANGELOG.md, TODO.md, DONE.md, DECISIONS.md and PENDING-DECISIONS.md and
# the files under site/ or site-src/ whose names end, in any case, in .html, .css, .json, .svg,
# .png, .jpg, .jpeg, .webp, .ico, .woff2, .txt or .xml and are not _headers, _redirects or a
# requirements file. A section that relies on others has a `# depends: NAME: NEED...` line below,
# which tools/select_gates.py reads too: when the list names it, --sections adds each NEED the list
# lacks, in this file's order, and says so, so a selection that holds generated-committed always
# runs llms-full and plugin, whose rebuilds it relies on, and instructions, whose in-place
# comparison it relies on the same way. A section is everything from its
# `# section: NAME` line to the next such line or to `# end of sections`. What comes before the
# first section (the helpers, run_gate and the parser preflight) and the summary after the last
# one run either way. A name holding anything but letters, digits and hyphens (a newline
# included), or that is not a section here, is refused with status 2 before any gate runs, and so
# is a `# depends:` line not shaped `NAME: NEED...` or, for a named section, needing a name that
# is not a section here. The named sections are cut out of this file's text, not wrapped in a
# condition, so each section's heading and body are the same in both runs and the tests that cut
# a block out of this file still find it.
#
# generated-committed skips its own rebuild on a clean tree because the llms-full and plugin
# sections before it already rebuilt HEAD and the instructions section compared its chat
# fallback file in place.
#
# Parallel mode (opt-in for a local run; CI sets it). SECURECONFIG_SUITE_JOBS=N, a whole number
# from 1 to 64, runs up to N sections at once. Unset or 1 is the serial run below, which stays
# the reference, and which the serial run's supervisor below runs as a child of this shell, so
# that a HUP, INT or TERM sent to this shell is passed on to every process below it (row 3.49).
# Any other
# value is refused with status 2 before any gate runs, and so is an empty one. Each section runs in
# its own bash process and its own process group with its standard output and standard error
# merged into one buffer, and the buffers print in this file's order as each section and every
# one before it have finished, so the output holds the same lines in the same order as the serial
# run, with a section's text never split. The status equals the serial run's: 1 when any section
# set fail=1, else 0, and the summary is this file's own. A section that exits without finishing
# (plugin exits 1 when a restore fails; an unbound variable ends a section with 1, or
# with 127 under --sections, and a syntax error ends it with 2 in both modes and both run shapes)
# or is killed by a signal ends the run the way it ends the serial one: its output is the last
# printed, no later section's output and no summary follow, and the status is its exit status,
# or its signal: re-raised on this
# shell for the whole run, 128 plus the signal under --sections. In a whole run, in either mode,
# a status from 129 to 192 is re-raised as the signal of that number minus 128 only when that
# signal ends a process by default (suite_fatal_status), so a section's `exit 143` ends the run by
# TERM, and its `exit 147` gives exit 147 and never leaves the run stopped.
# HUP, INT and TERM sent to this
# shell stop every section's process group and are re-raised. The parser preflight runs first, in
# the foreground, in both modes; in parallel mode such a signal that arrives while it runs is held
# until it has ended and then re-raised (row 3.123).
# A section that rewrites the working tree in place is named by an
# `# exclusive:` line, runs alone, and runs before the others; a `# depends:` line also orders
# its subject after its needs. SECURECONFIG_SUITE_TIMES, when it names a file, gets one
# `<section> <start> <end> <status>` row per section (epoch seconds) in parallel mode only, and
# the output does not change.
# Two departures follow from that order and those groups. plugin, being exclusive, runs before
# the sections above it in this file; when it exits without finishing, as when its restore fails,
# those sections then start on the tree it left, where the serial run ran them before it. A KILL,
# which cannot be trapped, or a QUIT, which is not trapped, sent to this shell's process group
# does not reach the parallel run's sections, which have process groups of their own and go on
# running, where the serial run's sections are in this shell's group; after a KILL the sections'
# temporary folder is left too, since the KILL also ends the keeper that would remove it (see
# par_cleanup), until the next parallel run removes it (see par_sweep). When this shell alone
# ends by any signal it does not trap, or by a failed fork, the keeper removes the folder, or,
# when the per-user process limit is still exhausted as the keeper forks rm, the next parallel
# run does; row 3.117 records the cases that still leave it.
# Output identity between the two modes means the same lines in the same order and the same
# status, with 3 fields rewritten to placeholders before the comparison: the elapsed time and the
# sampling counts in the credential scanner's one "credential scan: ..." line, and the elapsed
# time in unittest's "Ran N tests in N.NNNs" lines. tools/test_parallel_suite.py --differential
# compares them. On 2 failing paths the modes also differ in lines. When a section is killed by a
# signal under --sections, the serial run's parent shell prints bash's job notice for its child
# shell ("Terminated   bash -c ..." for TERM, and for KILL, HUP and other signals the same notice
# after this file's name, a line number and a PID; none for INT, and none for PIPE as bash 5.3.9
# behaved in the #1312 review), and the parallel run prints none; the comparison leaves that line
# out and the status is the same. And a diagnostic that bash itself prints from inside a section
# (an unbound variable, a command not found) names another file or line: this file's name and line
# in a whole serial run and "/dev/fd/3" with the line in the serial run's cut copy, not this file's
# line, under --sections, but the section's temporary script in a whole parallel run and
# "/dev/fd/3" with another line under --sections; that line is not left out.
#
# Gates reference. CLAUDE.md and AGENTS.md keep a short summary of this suite and point here for the
# detail below, moved from their Gates section.
#
# Until the section selector (`tools/select_gates.py`) and a sharded runner are built and
# reviewed, every non-draft pull request runs the whole suite before it merges: CI runs it with no
# argument on every run, and prints the sections the selector names from the paths changed since
# the base commit only as advisory data for the selector's own review. What the selector would
# choose follows. Only content is scoped, through an allowlist that fails closed. A file under
# `site/` or
# `site-src/` whose name ends, in any case, in `.html`, `.css`, `.json`, `.svg`, `.png`, `.jpg`,
# `.jpeg`, `.webp`, `.ico`, `.woff2`, `.txt` or `.xml` and is not `_headers`, `_redirects` or a
# requirements file selects its mapped sections. The root project records `CHANGELOG.md`,
# `TODO.md`, `DONE.md`, `DECISIONS.md` and `PENDING-DECISIONS.md` select their mapped sections
# too. A requirements file is a file whose name contains `requirements`, or any file in a
# directory named `requirements`, in any case. A
# `CHANGELOG.md` change also selects `version-basis`, `llms-full`, `plugin` and
# `generated-committed`, and `tools/run_all_checks.sh --sections` adds `llms-full`, `plugin` and
# `instructions` to any list that names `generated-committed`, as its `# depends:` line says. Every
# other file under `site/` or `site-src/` (`_headers`, which holds the CSP, `_redirects`,
# requirements files, scripts, Markdown, YAML such as `action.yml`, unknown types and files without
# a suffix) selects every section. So does any other changed path: every guide, `README.md`,
# `controls-reference.md`, `plugin/`, every file under `tools/`, `scripts/`, `.baseline/`, `.aiqt/`
# and `.github/`, any requirements file, `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`,
# `NOTICE.md`, `LICENSE`, `VERSION` and any path the map does not name; so does an empty change. The
# whole suite also runs at every release and whenever the selector falls back, and is to run
# nightly on the project's development host once that job is set up. CI also runs it on demand
# (`workflow_dispatch`) and weekly, never on a push to `main`; the weekly GitHub schedule stays
# only until the nightly host run is proven, and
# is then removed. A release requires a successful `workflow_dispatch` run of it on the target, so
# a release targets the merge of PR 1194 or a later one. A local run can do either: with no
# argument the suite runs every section, and with `--sections NAME[,NAME...]` the named ones and
# their prerequisites, refusing an unknown name or one holding anything but letters, digits and
# hyphens.
#
# `SECURECONFIG_SUITE_JOBS=N` takes a whole number from 1 to 64, in either run. Unset or `1` is the
# serial run, which stays the reference for output identity, and 2 to 64 run the suite in parallel
# mode with up to N sections at once; CI sets it, and the nightly host run is to set it once that
# job is set up. Kept serial, with reasons: the parser preflight runs first because every section
# needs its parser; `plugin` runs alone because it rewrites the working tree;
# `generated-committed` waits for the sections it depends on; and `tools/test_gate_runners.py`
# pins `1` because it tests the serial reference, while `tools/test_parallel_suite.py` tests the
# parallel mode itself. The suite's own shell runs the serial run as a supervised child
# in its process group, and a HUP, INT or TERM sent only to the suite's PID is passed on to every
# process below it and is re-raised; a process that ignores the signal goes on running, as a gate's
# own background children do with an INT (row 3.49). When the suite's shell ends without waiting
# for the child, as by a KILL or a signal it does not trap such as USR1, a watcher stops the child
# and every process below it, with TERM and then KILL after 10 seconds. `BASH_ENV` is read by both
# shells, so anything it prints appears twice.
#
# At N above 1 each section runs in its own bash process and process group, with its standard output
# and standard error merged into one buffer. The buffers print in the file's order as each section
# and every one before it finish, so the output holds the same lines in the same order and the
# status is the same. The summary is the same code. `plugin`, which rewrites the working tree in
# place, runs first and alone (the `# exclusive:` line of the script); `llms-full` builds into a
# temporary file through `scripts/build-llms-full.sh --check` and never writes `site/llms-full.txt`.
# `generated-committed` runs after `llms-full`, `plugin` and `instructions` (its `# depends:` line).
# A section that exits early or dies by a signal ends the run as in the serial one, and HUP, INT and
# TERM stop every section's process group and are re-raised. Any other `SECURECONFIG_SUITE_JOBS`
# value, an empty one included, is refused with status 2 before any gate runs. Output identity sets aside 4 fields that vary
# between any 2 runs: the credential scanner's elapsed time and sampling counts, unittest's elapsed
# times, and the PID in bash's job notice. On 2 failing paths the lines differ too. Under
# `--sections`, a section killed by a signal other than INT or PIPE (PIPE as bash 5.3.9 behaved in
# the #1312 review) makes the serial run print bash's job notice for its child shell, which the
# parallel run does not print. And a diagnostic that bash itself prints from inside a section, such
# as an unbound variable or a command not found, names another file or line.
#
# In either mode, a whole run that ends with a status from 129 to 192 that no signal caused, such as
# a section's `exit 143`, sends itself the signal of that number minus 128 only when that signal
# ends a process by default by the Linux default actions in signal(7). So `exit 143` dies by TERM
# and `exit 160` by signal 32, since every real-time signal, 32 to 64, ends a process by default.
# The serial run's supervisor matches the parallel driver here, by the rulings of 2026-11-20 and
# 2026-11-21. Any other status is the exit status: 145, 146, 151 and 156, whose CHLD,
# CONT, URG and WINCH by default do not end a process, and 147 to 150, whose STOP, TSTP, TTIN and
# TTOU would stop the run, so the run is never left stopped (row 3.121). Under `--sections` such a
# status stays the exit status.
#
# The `gates` job that runs the suite is not offline. Before the suite starts,
# `.github/workflows/checks.yml` fetches its pinned actions, Python, a SHA-256-verified shellcheck,
# and playwright 1.64.1, locked by npm integrity hash, with its Chromium, whose download is not
# checked against a digest. `npx playwright install --with-deps chromium` also installs Chromium's
# system libraries as apt packages, so an outage at GitHub or in any of those downloads can fail the
# check with no change in this repository.
#
# A local run lints with whatever shellcheck is on PATH and skips the lint, without failing, when
# none is installed; CI installs the pinned version and asserts it before the suite runs, so a local
# green predicts CI only when the shell-block gate's pass line names that version.
#
# The `overflow` section serves `site/` on 127.0.0.1 and runs the template's
# `.baseline/check_overflow.js` on every generated page that answers 200, failing a page that
# scrolls sideways at 320, 360, 390 or 1512 px in either scheme. The check's request routing refuses
# every HTTP request a page makes to another origin, and the `site-draft` section holds the site to
# being self-contained, so the check reaches no network. A listed page with no generated file fails
# before the server starts, and so does any other `.html` or `.htm` file under `site/` but
# `404.html` and the files under `assets/`. It needs node and playwright with its Chromium: set
# `NODE_PATH` to the `node_modules` folder holding playwright and `PLAYWRIGHT_BROWSERS_PATH` to the
# folder holding its Chromium. A local run where node is not on PATH, cannot load playwright, or
# finds no file at the path of the headless Chromium shell that the check's headless launch runs
# (which `npx playwright install chromium` installs beside the full Chromium) prints a SKIP, never a
# failure. CI installs the pinned playwright and sets `SECURECONFIG_REQUIRE_OVERFLOW=1`, under which
# any of those fails.
#
# The suite also compares local Python with CI's pinned `PYTHON_VERSION`: a mismatch or unavailable
# comparison prints an advisory SKIP, never a failure, because `html.parser` behaviour can differ
# between releases. A matching release prints an ok line.
#
# Before any other gate, the suite checks that its `python3`, run as `python3 -I -B`, imports the
# markdown-it-py version that `tools/requirements-gates.txt` pins and has the installed version that
# lock pins for every package in it, markdown-it-py and mdurl, and a match prints an ok line. A
# mismatch, a missing or broken package, or an unreadable or unparsable pin prints one FAIL line
# naming the interpreter, what it found and the pin, and the suite stops with status 2 before any
# other gate runs.
# depends: generated-committed: llms-full plugin instructions
# exclusive: plugin
set -uo pipefail

# The serial run's supervisor (row 3.49). With SECURECONFIG_SUITE_JOBS unset or 1, this shell runs
# this file again as a background child, with the same bash, the same name as $0 and the same
# arguments, in the same process group and with the same standard input, and that child is the
# serial run; Ctrl-C, Ctrl-Z, `stty tostop` and a KILL to the process group reach it as before. A
# HUP, INT or TERM sent to this shell's PID is then passed on to every process below it, and a
# process that ignores it goes on running, as a gate's own background children do with an INT.
# This shell stops the child and each process under it with STOP, parents first, reading a
# process's children from /proc only once it has stopped, so none can fork unseen; it then sends
# each of them the same signal and CONT. It waits for the child, and up to 5 seconds for the rest,
# and sends no KILL. It then dies by that signal when the child died by it; otherwise, in a whole
# run, a status from 129 to 192 whose signal ends a process by default is re-raised as par_flush
# re-raises it (suite_fatal_status, row 3.121), and any other status is its exit status. A signal
# that arrives before the child's PID is recorded is held and acted on once it is. When this
# shell ends without waiting for the child, as by a KILL or a signal it does not trap such as
# USR1, a watcher (see sup_watcher) stops the child and each process under it, with TERM and then
# KILL. This shell prints nothing, and its standard error goes to /dev/null once the child has
# started, so the output is the serial run's own. Compared with a run of this file with this block
# skipped, the run differs in the PID in bash's job notice, which varies between any 2 runs, and
# in a whole run's status from 129 to 192 whose signal ends a process by default (row 3.121). What
# BASH_ENV prints appears twice, since both shells read it, and options given to bash, such as -x, reach
# only this shell, so the serial run prints no -x trace. After a signal sent only to this shell's
# PID, the output ends where the run was stopped, where without this block the running gate went
# on, and under --sections or after an INT the rest of the run did too. Compared with this file
# before row 3.49, the line number in that job notice differs too, as it does after any edit above
# the line it names. The child skips this block because SECURECONFIG_SUITE_CHILD names its parent,
# and unsets that variable at once, so a nested suite is supervised; the --sections cut copy skips
# it because it is sourced; parallel mode is never supervised. It is best-effort on Linux with bash
# 5.1 or later and /proc (DECISIONS.md, 2026-11-19 and 2026-11-20), and row 3.122 records the cases
# it leaves.
# Whether a whole run that ends with status $1 sends itself the signal of that number minus 128,
# in either mode (row 3.121; DECISIONS.md, 2026-11-21): only a status from 129 to 192 whose signal
# ends a process by default. By the Linux default actions in signal(7), with the signal numbers of
# x86, ARM and most other architectures, those are every signal from 1 to 64 but CHLD (17), CONT
# (18), STOP (19), TSTP (20), TTIN (21), TTOU (22), URG (23) and WINCH (28), whose default is to
# ignore the signal, to continue or to stop. Every real-time signal, 32 to 64, ends a process by
# default. Alpha, SPARC, MIPS and PA-RISC number some of these signals otherwise, and this list
# does not follow them. Any other status, as from 145 to 150, 151 or 156, is the exit status, so
# a stop signal never leaves the run stopped.
suite_fatal_status() {
  [ "$1" -gt 128 ] && [ "$1" -lt 193 ] || return 1
  case $(($1 - 128)) in
    17|18|19|20|21|22|23|28) return 1 ;;
  esac
}
if [ "${SECURECONFIG_SUITE_JOBS-1}" = 1 ] && [ "${SECURECONFIG_SUITE_CHILD-}" != "$PPID" ] &&
   [ "${BASH_SOURCE[0]}" = "$0" ] && [ -f "$0" ]; then
  sup_pid=""
  sup_sig=""
  sup_num=""
  sup_starting=1
  sup_whole=""
  sup_seen=""
  sup_rc=""
  sup_state=""
  sup_start=""
  sup_child_start=""
  sup_done=""
  sup_pids=()
  sup_starts=()
  [ "$#" -gt 0 ] || sup_whole=1
  # The state and start time of process $1, from /proc/$1/stat.
  sup_stat() {
    local line fields
    { IFS= read -r line < "/proc/$1/stat"; } 2>/dev/null || return 1
    read -r -a fields <<< "${line##*) }"
    sup_state=${fields[0]}
    sup_start=${fields[19]}
  }
  # STOP $1 and every process below it, parents first, each process's children read once it has
  # stopped; each stopped process and its start time are recorded.
  sup_freeze() {
    local queue=("$1") i=0 pid _ file kids
    while [ "$i" -lt "${#queue[@]}" ]; do
      pid=${queue[i]}
      i=$((i + 1))
      kill -s STOP "$pid" 2>/dev/null || continue
      for _ in {1..100}; do
        sup_stat "$pid" || break
        case $sup_state in T|t|Z|X) break ;; esac
        sleep 0.01
      done
      sup_stat "$pid" || continue
      sup_pids+=("$pid")
      sup_starts+=("$sup_start")
      for file in /proc/"$pid"/task/*/children; do
        kids=()
        read -r -d '' -a kids < "$file" 2>/dev/null
        queue+=("${kids[@]}")
      done
    done
  }
  # Whether the process recorded at index $1 still runs: the same start time and not a zombie.
  sup_alive() {
    sup_stat "${sup_pids[$1]}" && [ "$sup_start" = "${sup_starts[$1]}" ] && [ "$sup_state" != Z ]
  }
  # Whether the child still runs: its PID has the start time read when it was forked and is not a
  # zombie. Once the child has been reaped its PID can be reused, and then the start time differs.
  sup_child() {
    [ -n "$sup_child_start" ] && sup_stat "$sup_pid" && [ "$sup_start" = "$sup_child_start" ] &&
      [ "$sup_state" != Z ]
  }
  sup_stop() {
    trap '' HUP INT TERM
    sup_child || return 0
    sup_freeze "$sup_pid"
    if [ "${#sup_pids[@]}" -gt 0 ]; then
      kill -s "$sup_sig" "${sup_pids[@]}" 2>/dev/null
      kill -s CONT "${sup_pids[@]}" 2>/dev/null
    fi
  }
  # shellcheck disable=SC2329  # only the HUP, INT and TERM trap strings below call it, unseen by shellcheck
  sup_trap() {
    if [ -z "$sup_sig" ]; then
      sup_sig=$1
      sup_num=$2
      [ -n "$sup_starting" ] || [ -n "$sup_done" ] || sup_stop
    fi
  }
  # The watcher, a coprocess of this shell. It reads its input, whose only write end this shell
  # holds, until the input ends, which happens when this shell ends, however it ends. When the
  # child still runs then, this shell ended without waiting for it, as by a KILL or a signal it
  # does not trap, so the watcher stops the child and each process under it as sup_stop does, with
  # TERM, waits up to 10 seconds for them to end, and then sends KILL to each one still running,
  # with each process under it. 10 seconds is twice the 5 that the overflow section gives its own
  # server to end on TERM before it sends KILL.
  sup_watcher() {
    local _ i n
    trap '' HUP INT QUIT PIPE TERM USR1 USR2 ALRM
    while IFS= read -r _; do :; done
    sup_child || return 0
    sup_freeze "$sup_pid"
    [ "${#sup_pids[@]}" -gt 0 ] || return 0
    if [ "${sup_starts[0]}" != "$sup_child_start" ]; then
      kill -s CONT "${sup_pids[@]}"
      return 0
    fi
    kill -s TERM "${sup_pids[@]}"
    kill -s CONT "${sup_pids[@]}"
    for _ in {1..100}; do
      sup_seen=""
      for i in "${!sup_pids[@]}"; do
        sup_alive "$i" && sup_seen=1
      done
      [ -n "$sup_seen" ] || return 0
      sleep 0.1
    done
    n=${#sup_pids[@]}
    for ((i = 0; i < n; i++)); do
      ! sup_alive "$i" || sup_freeze "${sup_pids[i]}"
    done
    for i in "${!sup_pids[@]}"; do
      ! sup_alive "$i" || kill -s KILL "${sup_pids[i]}"
    done
  }
  trap 'sup_trap HUP 1' HUP
  trap 'sup_trap INT 2' INT
  trap 'sup_trap TERM 15' TERM
  # bash makes a background command ignore INT and QUIT; the subshell gives them back, and <&0
  # keeps standard input, which a background command would otherwise read from /dev/null.
  ( trap - HUP INT QUIT TERM; SECURECONFIG_SUITE_CHILD=$$ exec "$BASH" "$0" "$@" ) <&0 &
  sup_pid=$!
  exec 2>/dev/null
  ! sup_stat "$sup_pid" || sup_child_start=$sup_start
  # bash makes a coprocess's descriptors close on exec and closes them in a subshell or a background
  # command, so the child, forked before it, and every process the child starts lack the write end.
  # shellcheck disable=SC2034  # this shell only holds the coprocess's descriptors, never uses them by name
  coproc sup_watch { sup_watcher; }
  sup_starting=""
  [ -z "$sup_sig" ] || sup_stop
  # A trap interrupts wait; wait again, which gives the child's status once it has ended. Once
  # wait has given that status, a late HUP, INT or TERM stops nothing (sup_done).
  while :; do
    sup_seen=$sup_sig
    wait "$sup_pid"
    sup_rc=$?
    [ "$sup_sig" != "$sup_seen" ] || break
  done
  sup_done=1
  for _ in {1..50}; do
    sup_seen=""
    for i in "${!sup_pids[@]}"; do
      sup_alive "$i" && sup_seen=1
    done
    [ -n "$sup_seen" ] || break
    sleep 0.1
  done
  if [ -n "$sup_sig" ] && [ "$sup_rc" -eq "$((128 + sup_num))" ]; then
    trap - "$sup_sig"
    kill -s "$sup_sig" "$BASHPID"
  elif [ -n "$sup_whole" ] && suite_fatal_status "$sup_rc"; then
    trap - HUP INT TERM
    kill -s "$((sup_rc - 128))" "$BASHPID"
  fi
  exit "$sup_rc"
fi
unset SECURECONFIG_SUITE_CHILD

cd "$(dirname "$0")/.." || exit 2

suite_jobs=${SECURECONFIG_SUITE_JOBS-1}
suite_jobs_ok=""
case $suite_jobs in
  ''|*[!0-9]*|0*) ;;
  *) if [ "${#suite_jobs}" -le 2 ] && [ "$suite_jobs" -le 64 ]; then suite_jobs_ok=1; fi ;;
esac
if [ -z "$suite_jobs_ok" ]; then
  printf "  FAIL  SECURECONFIG_SUITE_JOBS is '%s', not a whole number from 1 to 64; no gate ran\n" "$suite_jobs"
  exit 2
fi

# The parallel scheduler. It runs only for SECURECONFIG_SUITE_JOBS above 1, and then replaces the
# serial run below from the point where that run would start. It reads this file's own text for
# the helpers, the parser preflight, the sections and the summary, so each is the serial code.
par_dir=""
par_keep=""
par_keep_pid=""
par_starting=""
par_signal=""
par_selected=""
par_abort=-1
par_next=0
par_n=0
par_names=()
par_state=()
par_pid=()
par_rc=()
par_t0=()
par_t1=()
par_excl=()
par_need=()
declare -A par_idx=()

# The sections' temporary folder belongs to a keeper, a coprocess that par_run starts and that
# makes the folder with mktemp -d, prints its name, reads its input to the end and then removes
# that folder, and nothing else. This shell holds the write end of that input. Bash closes it in
# a subshell or a background command and on exec, so no section holds it; only a command
# substitution of this shell does, until it runs a program or ends. The input ends when this
# shell closes it here or exits, however it exits: by a signal it does not trap such as USR1, by
# a failed fork, or by a KILL sent to it alone.
# No trap removes anything and no EXIT trap is set, so a shell forked from this one that runs a
# trap before it starts its command, as one ran the EXIT trap in row 3.101, removes nothing
# (rows 3.103 and 3.113). The keeper ignores HUP, INT, QUIT, PIPE, TERM, USR1, USR2 and ALRM,
# which mktemp and rm inherit, so such a signal sent to this shell's process group does not end
# it; a KILL or another signal that ends a process by default, sent to that group, ends it too
# and leaves the folder, and so does a KILL sent to the keeper alone, after which the run goes on
# as before, and the next parallel run then removes that folder (par_sweep, row 3.117). Here this
# shell closes its write end and waits for the keeper, so the folder is gone before the run goes
# on or dies.
par_cleanup() {
  local fd=$par_keep
  par_keep=""
  par_dir=""
  if [ -n "$fd" ]; then
    exec {fd}>&-
    wait "$par_keep_pid" 2>/dev/null
  fi
}

# No process can remove the folder once a KILL has ended the keeper, so the next parallel run does
# (row 3.117). The keeper names its folder secureconfig-suite.BOOT.NS.PID.START.PID.START.XXXXXXXXXX:
# the kernel's boot ID, the inode number of the keeper's PID namespace, and the PID and start time
# of this shell and of the keeper, read from /proc, so the name records the folder's owners when
# mktemp -d makes it. Before it makes its own folder, the keeper removes each entry of the same
# TMPDIR whose name has exactly that shape, with no leading zero in a PID or start time, this boot
# ID and this namespace, that is a folder, not a symbolic link, owned by this user, and whose 2
# recorded processes have both ended. A recorded process has ended when /proc has no entry for its
# PID, or when that PID runs with another start time or as a zombie. When /proc has an entry for
# the PID but its stat cannot be read, the process counts as running and the folder is kept, so
# the check fails closed. The sweep trusts the name: it removes a folder of this user named in
# exactly that shape for ended processes whatever made it, and nothing else in this repository
# makes such a name. A folder of a run still going, of another boot, namespace or host sharing
# TMPDIR, or with any other name is kept, and a section of the earlier run that is still running,
# in its own process group, finds its folder gone. rm's messages are discarded and its failure does
# not end the keeper, so a folder that rm cannot remove in full stays, and each later parallel run
# tries again without printing anything. Between these checks and rm, a process that can rename
# entries in TMPDIR (this user, root, TMPDIR's owner, a group member when TMPDIR is group writable
# and not sticky, or any user when it is writable by others and not sticky) can put another entry
# under the name, and so can a process that can rename a parent folder of TMPDIR, since rm resolves
# the full path again. rm then removes a symbolic link without following it, but removes a
# different folder with its contents. Where /proc does not give the boot ID, the
# namespace and both start times, or /proc/self is not the keeper's own entry, as in a PID
# namespace that uses its parent's /proc, the keeper names its folder
# secureconfig-suite.XXXXXXXXXX, which only its own keeper removes, and removes nothing else.
par_boot=""
par_ns=""
par_tag=""
# The start time of process $1 in par_start, from /proc/$1/stat. Status 0 when the process runs,
# 1 when it has ended (/proc has no entry for $1, or it is a zombie), and 2 when /proc has an entry
# for $1 whose stat cannot be read or gives no start time.
par_start_of() {
  local line fields
  if ! { IFS= read -r line < "/proc/$1/stat"; } 2>/dev/null; then
    [ -e "/proc/$1" ] && return 2
    return 1
  fi
  read -r -a fields <<< "${line##*) }"
  case ${fields[0]-} in Z|X) return 1 ;; esac
  [[ ${fields[19]-} =~ ^[0-9]+$ ]] || return 2
  par_start=${fields[19]}
}
# Status 0 when process $1 has ended or runs with a start time other than $2, and 1 when it runs
# with start time $2 or /proc cannot tell (see par_start_of).
par_ended() {
  local par_start rc=0
  par_start_of "$1" || rc=$?
  case $rc in
    0) [ "$par_start" != "$2" ] ;;
    1) return 0 ;;
    *) return 1 ;;
  esac
}
# The part of the name that records processes $1 and $2, in par_tag, with par_boot and par_ns set;
# status 1, and par_tag empty, when /proc does not give it or /proc/self is not /proc/$2, the
# keeper's own entry.
par_tag_of() {
  local par_start first ns
  par_tag=""
  { IFS= read -r par_boot < /proc/sys/kernel/random/boot_id; } 2>/dev/null || return 1
  ns=$(readlink /proc/self/ns/pid 2>/dev/null) || return 1
  par_ns=${ns//[!0-9]/}
  [[ $par_boot =~ ^[0-9a-f-]{36}$ ]] && [ -n "$par_ns" ] && [ /proc/self -ef "/proc/$2" ] &&
    par_start_of "$1" || return 1
  first=$1.$par_start
  par_start_of "$2" || return 1
  par_tag=$par_boot.$par_ns.$first.$2.$par_start.
}
# Remove the folders that earlier parallel runs left (see above); par_tag_of has set par_boot and
# par_ns.
par_sweep() {
  local dir m=() pid='([1-9][0-9]*)' start='(0|[1-9][0-9]*)'
  for dir in "${TMPDIR:-/tmp}"/secureconfig-suite.*; do
    [[ ${dir##*/} =~ ^secureconfig-suite\.([0-9a-f-]{36})\.$pid\.$pid\.$start\.$pid\.$start\.[A-Za-z0-9]+$ ]] ||
      continue
    m=("${BASH_REMATCH[@]}")
    [ "${m[1]}" = "$par_boot" ] && [ "${m[2]}" = "$par_ns" ] && [ -d "$dir" ] && [ ! -L "$dir" ] &&
      [ -O "$dir" ] || continue
    if par_ended "${m[3]}" "${m[4]}" && par_ended "${m[5]}" "${m[6]}"; then
      rm -rf -- "$dir" 2>/dev/null || true
    fi
  done
}

# Stop every running section above index $1 (-1: all): TERM to its process group, up to 5 seconds
# for the group to end, then KILL for a group still there, and reap it.
par_stop_from() {
  local i _ gone stopping=()
  for ((i = 0; i < par_n; i++)); do
    if [ "$i" -gt "$1" ] && [ "${par_state[i]}" = run ]; then
      kill -s TERM -- "-${par_pid[i]}" 2>/dev/null
      stopping+=("$i")
    fi
  done
  for i in "${stopping[@]}"; do
    gone=""
    for _ in $(seq 50); do
      kill -0 -- "-${par_pid[i]}" 2>/dev/null || { gone=1; break; }
      sleep 0.1
    done
    # KILL only a group that was still there when the wait ran out, never a group already gone.
    [ -n "$gone" ] || kill -s KILL -- "-${par_pid[i]}" 2>/dev/null
    wait "${par_pid[i]}" 2>/dev/null
    par_state[i]=killed
  done
}

par_die() {
  trap - HUP INT TERM
  par_cleanup
  kill -s "$1" "$BASHPID"
}

# A signal that arrives while a launch is under way, before its PID is recorded, is held in
# par_signal and acted on once the PID is recorded, as the overflow section does.
# shellcheck disable=SC2329  # only the HUP, INT and TERM trap strings below call it, unseen by shellcheck
par_trap() {
  par_signal=$1
  if [ -z "$par_starting" ]; then
    par_stop_from -1
    par_die "$1"
  fi
}

par_started() {
  par_starting=""
  if [ -n "$par_signal" ]; then
    par_stop_from -1
    par_die "$par_signal"
  fi
}

par_launch() {
  local i=$1 name=${par_names[$1]}
  par_starting=1
  # Job control puts the section in a process group of its own, which bash sets in the parent as
  # well as the child, so the group exists when the PID is recorded and a signal can reach it.
  # Under --sections the serial run sources its cut copy from a fresh bash, so each section is
  # sourced the same way here: a fatal shell error (an unbound variable under set -u) then ends
  # it with the same status, 127, as it ends that copy. The whole run's sections run as scripts,
  # as the whole serial run does, and such an error ends them with 1 in both.
  # A shell forked here that a stop's TERM ends before it starts the section's bash runs no EXIT
  # trap, since none is set, and removes nothing (rows 3.101 and 3.103); a HUP, INT or TERM
  # meanwhile is held as above. A failed fork ends this shell, and the keeper then removes the
  # folder (see par_cleanup), or, when the per-user process limit is still exhausted as the
  # keeper forks rm, the next parallel run does (par_sweep, row 3.117).
  set -m
  if [ -n "$par_selected" ]; then
    bash -c '. /dev/fd/3' "$PWD/tools/run_all_checks.sh" 3< "$par_dir/$name.sh" > "$par_dir/$name.out" 2>&1 < /dev/null &
  else
    bash "$par_dir/$name.sh" > "$par_dir/$name.out" 2>&1 < /dev/null &
  fi
  par_pid[i]=$!
  set +m
  par_state[i]=run
  par_t0[i]=$EPOCHREALTIME
  par_started
}

par_ready() {
  local need
  for need in ${par_need[$1]}; do
    [ "${par_state[${par_idx[$need]}]}" = finished ] || return 1
  done
}

# Start what may start. An exclusive section starts only with nothing running, and while one is
# ready no other section starts, so the exclusive sections run first and each runs alone. Then
# the others start in this file's order up to the job limit.
# Nothing above an aborting section starts.
par_schedule() {
  local i running=0
  for ((i = 0; i < par_n; i++)); do
    if [ "${par_state[i]}" = run ]; then
      running=$((running + 1))
    fi
  done
  for ((i = 0; i < par_n; i++)); do
    [ "${par_excl[i]}" = 1 ] && [ "${par_state[i]}" = pending ] || continue
    if [ "$par_abort" -ge 0 ] && [ "$i" -gt "$par_abort" ]; then continue; fi
    par_ready "$i" || continue
    if [ "$running" -eq 0 ]; then
      par_launch "$i"
    fi
    return
  done
  for ((i = 0; i < par_n; i++)); do
    [ "${par_excl[i]}" = 1 ] && [ "${par_state[i]}" = run ] && return
  done
  for ((i = 0; i < par_n && running < suite_jobs; i++)); do
    [ "${par_excl[i]}" = 0 ] && [ "${par_state[i]}" = pending ] || continue
    if [ "$par_abort" -ge 0 ] && [ "$i" -gt "$par_abort" ]; then continue; fi
    par_ready "$i" || continue
    par_launch "$i"
    running=$((running + 1))
  done
}

par_running() {
  local i
  for ((i = 0; i < par_n; i++)); do
    [ "${par_state[i]}" = run ] && return 0
  done
  return 1
}

# Wait for one section to end and record how. A section that ended without writing its status
# file did not finish: it ran `exit N` or a signal killed it.
par_reap() {
  local pid="" rc i found=""
  wait -n -p pid 2>/dev/null
  rc=$?
  [ -n "$pid" ] || return 0
  for ((i = 0; i < par_n; i++)); do
    if [ "${par_pid[i]:-}" = "$pid" ] && [ "${par_state[i]}" = run ]; then
      found=$i
    fi
  done
  [ -n "$found" ] || return 0
  par_state[found]=finished
  par_rc[found]=$rc
  par_t1[found]=$EPOCHREALTIME
  if [ ! -f "$par_dir/${par_names[found]}.status" ]; then
    if [ "$par_abort" -lt 0 ] || [ "$found" -lt "$par_abort" ]; then
      par_abort=$found
      par_stop_from "$found"
    fi
  fi
}

# Print finished sections in this file's order. A section that did not finish ends the run, the
# way it ends the serial one.
par_flush() {
  local i name status
  while [ "$par_next" -lt "$par_n" ] && [ "${par_state[par_next]}" = finished ]; do
    i=$par_next
    name=${par_names[i]}
    cat "$par_dir/$name.out"
    if [ -n "${SECURECONFIG_SUITE_TIMES:-}" ]; then
      printf '%s %s %s %s\n' "$name" "${par_t0[i]}" "${par_t1[i]}" "${par_rc[i]}" >> "$SECURECONFIG_SUITE_TIMES"
    fi
    if [ ! -f "$par_dir/$name.status" ]; then
      par_stop_from -1
      trap - HUP INT TERM
      par_cleanup
      status=${par_rc[i]}
      # A whole serial run is one shell, which a signal kills; --sections runs the sections in a
      # child shell, and the parent exits with its status, 128 plus the signal. Same here. In a
      # whole run a status whose signal does not end a process by default, as a section's
      # `exit 147`, is the exit status, as in the serial run (suite_fatal_status).
      if [ -z "$par_selected" ] && suite_fatal_status "$status"; then
        kill -s "$((status - 128))" "$BASHPID"
      fi
      exit "$status"
    fi
    read -r status < "$par_dir/$name.status"
    if [ "$status" != 0 ]; then
      fail=1
    fi
    par_next=$((par_next + 1))
  done
}

# par_run LIST SELECTED: run the sections of the comma list LIST (this file's sections, in this
# file's order, once the front end chose them) with up to suite_jobs at a time. SELECTED is
# the list --sections named, for the summary, and empty for the whole run.
par_run() {
  local list=$1 known need subject line name i n ordered cycle progress preflight_text preflight_status helper_text keeper_out
  if [ "${BASH_VERSINFO[0]}" -lt 5 ] || { [ "${BASH_VERSINFO[0]}" -eq 5 ] && [ "${BASH_VERSINFO[1]}" -lt 1 ]; }; then
    printf '  FAIL  SECURECONFIG_SUITE_JOBS above 1 needs bash 5.1 or later (wait -n -p); no gate ran\n'
    exit 2
  fi
  # Not written as the helpers' own line: tools/test_secrets_scan.py takes the helpers from the first such line.
  fail=$((0))
  par_selected=$2
  known=$(sed -n 's/^# section: \([a-z0-9-]*\)$/\1/p' tools/run_all_checks.sh)
  par_names=()
  while read -r name; do
    case ",$list," in *",$name,"*) par_names+=("$name") ;; esac
  done <<< "$known"
  par_n=${#par_names[@]}
  for ((i = 0; i < par_n; i++)); do
    par_idx[${par_names[i]}]=$i
    par_state[i]=pending
    par_excl[i]=0
    par_need[i]=""
  done
  # The `# exclusive:` and `# depends:` lines, read as fail-closed as the front end reads them.
  while read -r line; do
    case $line in
      [a-z0-9]*) ;;
      *)
        printf "  FAIL  the '# exclusive: %s' line of tools/run_all_checks.sh is not 'NAME...'; no gate ran\n" "$line"
        exit 2 ;;
    esac
    for name in $line; do
      case $name in *[!a-z0-9-]*) name="" ;; esac
      if [ -z "$name" ] || ! grep -qxF -- "$name" <<< "$known"; then
        printf "  FAIL  an '# exclusive:' line of tools/run_all_checks.sh names '%s', which is not a section of it; no gate ran\n" "$name"
        exit 2
      fi
      if [ -n "${par_idx[$name]:-}" ]; then
        par_excl[${par_idx[$name]}]=1
      fi
    done
  done < <(sed -n 's/^# exclusive: //p' tools/run_all_checks.sh)
  while read -r line; do
    case $line in
      [a-z0-9]*': '[a-z0-9]*) ;;
      *)
        printf "  FAIL  the '# depends: %s' line of tools/run_all_checks.sh is not 'NAME: NEED...'; no gate ran\n" "$line"
        exit 2 ;;
    esac
    subject=${line%%: *}
    for need in ${line#*: }; do
      if ! grep -qxF -- "$need" <<< "$known"; then
        printf "  FAIL  a '# depends:' line of tools/run_all_checks.sh needs '%s', which is not a section of it; no gate ran\n" "$need"
        exit 2
      fi
      if [ -n "${par_idx[$subject]:-}" ]; then
        if [ -z "${par_idx[$need]:-}" ]; then
          printf "  FAIL  a '# depends:' line of tools/run_all_checks.sh needs '%s', which is not selected; no gate ran\n" "$need"
          exit 2
        fi
        par_need[${par_idx[$subject]}]+=" $need"
      fi
    done
  done < <(sed -n 's/^# depends: //p' tools/run_all_checks.sh)
  # A cycle among the needs would leave a section that never starts.
  cycle=" "
  progress=1
  while [ "$progress" = 1 ]; do
    progress=""
    for ((i = 0; i < par_n; i++)); do
      case $cycle in *" $i "*) continue ;; esac
      ordered=1
      for need in ${par_need[i]}; do
        case $cycle in *" ${par_idx[$need]} "*) ;; *) ordered="" ;; esac
      done
      if [ -n "$ordered" ]; then
        cycle+="$i "
        progress=1
      fi
    done
  done
  n=0
  for i in $cycle; do n=$((n + 1)); done
  if [ "$n" -ne "$par_n" ]; then
    printf '  FAIL  the "# depends:" lines of tools/run_all_checks.sh hold a cycle; no gate ran\n'
    exit 2
  fi
  # The preflight is the serial text, run first in the foreground; its exit 2 ends the run here.
  # An empty preflight or helper block would run the sections without them, so it is refused.
  preflight_text=$(awk '/^# preflight$/ { p = 1; next } /^# section: / { exit } p' tools/run_all_checks.sh)
  helper_text=$(awk '/^fail=0$/ { p = 1 } /^# preflight$/ { p = 0 } p' tools/run_all_checks.sh)
  if ! grep -q '^echo "== gate parser preflight' <<< "$preflight_text" || ! grep -q '^bad()' <<< "$helper_text"; then
    printf '  FAIL  tools/run_all_checks.sh has no "# preflight" line above the parser preflight or no helper block before it; no gate ran\n'
    exit 2
  fi
  # It runs in a subshell, which these traps do not reach, so a HUP, INT or TERM sent to this
  # shell alone while tools/check_parser_pin.py runs is held until the preflight has ended and
  # then re-raised, and this shell never ends while that check runs on (row 3.123). The subshell
  # traps HUP and TERM itself and then exits with 129 or 143 once its running command has ended,
  # so it is not killed by a HUP or TERM sent to the whole process group, and this shell prints no
  # job notice for it, unless the signal comes before the subshell has set its traps; bash prints
  # none for INT. The check still gets each signal's default action.
  trap 'par_signal=HUP' HUP
  trap 'par_signal=INT' INT
  trap 'par_signal=TERM' TERM
  ( trap 'exit 129' HUP; trap 'exit 143' TERM; eval "$preflight_text" )
  preflight_status=$?
  trap - HUP INT TERM
  [ -z "$par_signal" ] || par_die "$par_signal"
  [ "$preflight_status" -eq 0 ] || exit "$preflight_status"
  # The keeper (see par_cleanup). A signal that ends this shell once the keeper is forked, before
  # the traps below are set, ends it by that signal as before, and, unless it is a KILL or another
  # signal the keeper does not ignore sent to the process group, which ends the keeper too, or the
  # per-user process limit is still exhausted when the keeper forks rm (row 3.117), the keeper
  # then removes the
  # folder, even one that mktemp makes after this shell has ended (row 3.113); in the cases this
  # excepts, the next parallel run removes it (par_sweep). mktemp's own
  # message, when it cannot make the folder, still comes before the FAIL line. The keeper ends
  # the name with a NUL, which no path holds, and this shell reads up to it, so a name holding a
  # newline, as under a TMPDIR holding one, is read whole (row 3.118). The keeper prints the NUL
  # and reads its input to the end even when mktemp fails, since bash closes a coprocess's
  # descriptors once it has reaped it, and a read from a closed one would print an error.
  coproc par_keeper {
    trap '' HUP INT QUIT PIPE TERM USR1 USR2 ALRM
    ! par_tag_of "$$" "$BASHPID" || par_sweep
    par_keep_dir=$(mktemp -d -- "${TMPDIR:-/tmp}/secureconfig-suite.${par_tag}XXXXXXXXXX")
    printf '%s\0' "$par_keep_dir" 2>/dev/null
    while IFS= read -r _; do :; done
    [ -z "$par_keep_dir" ] || rm -rf -- "$par_keep_dir"
  }
  par_keep_pid=$!
  par_keep=${par_keeper[1]}
  keeper_out=${par_keeper[0]}
  IFS= read -r -d '' par_dir <&"$keeper_out"
  exec {keeper_out}<&-
  if [ -z "$par_dir" ]; then
    printf '  FAIL  mktemp could not create a folder for the sections; no gate ran\n'
    par_cleanup
    exit 2
  fi
  trap 'par_trap HUP' HUP
  trap 'par_trap INT' INT
  trap 'par_trap TERM' TERM
  # awk reads the folder's name from its environment, not from -v, which would turn a backslash
  # sequence in it, as under a TMPDIR ending in \n, into another character (row 3.125). A
  # non-zero exit of awk, or a selected section without its body, ends the run here with a FAIL
  # line, since each section's script would otherwise run without its body, and the run could
  # pass with no section run (row 3.125).
  if ! par_awk_dir=$par_dir awk -v want=",$list," '
    /^# section: / { keep = index(want, "," substr($0, 12) ",") > 0; if (out != "") close(out); out = ENVIRON["par_awk_dir"] "/" substr($0, 12) ".body" }
    /^# end of sections$/ { keep = 0 }
    keep { print > out }
  ' tools/run_all_checks.sh; then
    printf '  FAIL  awk could not cut the sections out of tools/run_all_checks.sh; no gate ran\n'
    par_cleanup
    exit 2
  fi
  for name in "${par_names[@]}"; do
    if [ ! -f "$par_dir/$name.body" ]; then
      printf "  FAIL  awk wrote no body for section '%s' of tools/run_all_checks.sh; no gate ran\n" "$name"
      par_cleanup
      exit 2
    fi
    # Each step of the section's script must succeed, and the line that writes its status comes
    # last, so a failed write or read ends the run here with a FAIL line, never a script that runs
    # part of the section and passes (row 3.126). The redirection is on an inner group, since bash
    # ignores the ! of a group whose own redirection fails, so a script file that cannot be opened
    # ends the run here with that FAIL line too.
    # shellcheck disable=SC2016  # the section's own shell expands $fail, not this one
    if ! { {
      printf 'set -uo pipefail\ncd %q || exit 2\nunset SECURECONFIG_SUITE_JOBS\n' "$PWD" &&
        printf '%s\n' "$helper_text" && cat "$par_dir/$name.body" &&
        printf 'printf "%%s\\n" "$fail" > %q\n' "$par_dir/$name.status"
    } > "$par_dir/$name.sh"; }; then
      printf "  FAIL  could not build the script of section '%s' of tools/run_all_checks.sh; no gate ran\n" "$name"
      par_cleanup
      exit 2
    fi
  done
  while [ "$par_next" -lt "$par_n" ]; do
    par_schedule
    par_flush
    [ "$par_next" -lt "$par_n" ] || break
    if ! par_running; then
      printf '  FAIL  the parallel scheduler has a section it cannot start; this is a bug in tools/run_all_checks.sh\n'
      par_stop_from -1
      par_cleanup
      exit 2
    fi
    par_reap
  done
  par_cleanup
  selected_sections=$par_selected
  eval "$(awk '/^# end of sections$/ { p = 1; next } p' tools/run_all_checks.sh)"
}

selected_sections=""
if [ "$#" -gt 0 ]; then
  if [ "$#" -ne 2 ] || [ "$1" != --sections ]; then
    printf 'usage: tools/run_all_checks.sh [--sections NAME[,NAME...]]\n' >&2
    exit 2
  fi
  known=$(sed -n 's/^# section: \([a-z0-9-]*\)$/\1/p' tools/run_all_checks.sh)
  rest="$2,"
  while [ -n "$rest" ]; do
    name=${rest%%,*}
    rest=${rest#*,}
    # grep reads a newline in its pattern as a second pattern, so only these characters pass.
    case $name in
      *[!A-Za-z0-9-]*)
        printf "  FAIL  --sections names '%s', which holds a character other than a letter, a digit or a hyphen; no gate ran\n" "$name"
        exit 2 ;;
    esac
    if [ -z "$name" ] || ! grep -qxF -- "$name" <<< "$known"; then
      printf "  FAIL  --sections names '%s', which is not a section of tools/run_all_checks.sh; no gate ran\n" "$name"
      exit 2
    fi
  done
  # What a named section relies on, from the `# depends:` lines above, added in this file's order.
  needed=" "
  while read -r line; do
    case $line in
      [a-z0-9]*': '[a-z0-9]*) ;;
      *)
        printf "  FAIL  the '# depends: %s' line of tools/run_all_checks.sh is not 'NAME: NEED...'; no gate ran\n" "$line"
        exit 2 ;;
    esac
    case ",$2," in
      *",${line%%: *},"*) needed+="${line#*: } " ;;
    esac
  done < <(sed -n 's/^# depends: //p' tools/run_all_checks.sh)
  while read -r need; do
    if [ -n "$need" ] && ! grep -qxF -- "$need" <<< "$known"; then
      printf "  FAIL  a '# depends:' line of tools/run_all_checks.sh needs '%s', which is not a section of it; no gate ran\n" "$need"
      exit 2
    fi
  done < <(tr ' ' '\n' <<< "$needed")
  added=""
  while read -r name; do
    case $needed in *" $name "*) ;; *) continue ;; esac
    case ",$2," in *",$name,"*) continue ;; esac
    added+=",$name"
  done <<< "$known"
  list=$2$added
  # This file with only the selected sections (the named ones and their prerequisites), and
  # selected_sections set for the summary.
  if ! script=$(awk -v want=",$list," -v list="$list" '
      /^# section: / {
        if (!started) { print "selected_sections=" list; started = 1 }
        inside = 1; keep = index(want, "," substr($0, 12) ",") > 0
      }
      /^# end of sections$/ { inside = 0 }
      !inside || keep
    ' tools/run_all_checks.sh) || ! grep -qx '# end of sections' <<< "$script"; then
    printf '  FAIL  could not cut the named sections out of tools/run_all_checks.sh; no gate ran\n'
    exit 2
  fi
  if [ -n "$added" ]; then
    printf 'Sections added: %s, which a named section depends on\n' "${added#,}"
  fi
  printf 'Sections selected: %s\n' "$list"
  if [ "$suite_jobs" -gt 1 ]; then
    par_run "$list" "$list"
  fi
  # A fresh bash sources the cut copy with this file as its $0 and no arguments, so the cd above
  # lands in the same tree and the copy runs straight through.
  bash -c '. /dev/fd/3' "$PWD/tools/run_all_checks.sh" 3<<< "$script"
  exit $?
fi
if [ "$suite_jobs" -gt 1 ]; then
  par_run "$(sed -n 's/^# section: \([a-z0-9-]*\)$/\1/p' tools/run_all_checks.sh | tr '\n' ',')" ""
fi

fail=0
ok()  { printf '  ok    %s\n' "$1"; }
bad() { printf '  FAIL  %s\n' "$1"; fail=1; }

# Root-level Markdown that is not a single service's guide, so the guide-shape and guide-index
# requirements do not apply to it. Most of these document the repository or govern the assistants
# working in it, and are deliberately absent from llms-full.txt and llms.txt. The exception is
# controls-reference.md: the cross-service reference an assistant needs when a service has no guide.
# It has no per-service Verify or dated Sources, so it is not a guide for shape and index purposes,
# but it IS carried in scripts/build-llms-full.sh and site/llms.txt so an assistant actually
# receives it. README.sources.md holds the citations for the README verification checklist, kept out
# of the README so the front page stays readable, and is therefore NOT carried in llms-full.txt.
not_a_guide() {
  case "$1" in
    CONTRIBUTING.md|SECURITY.md|QUALITY.md|CLAUDE.md|AGENTS.md|CHANGELOG.md|README.sources.md|TODO.md|DONE.md|DECISIONS.md|PENDING-DECISIONS.md|controls-reference.md|NOTICE.md) return 0 ;;
    *) return 1 ;;
  esac
}

# The runner of the site gates further down. Each gate runs after its self-test, so a gate that
# stopped catching its cases cannot report a pass. A gate that exits 0 while printing a FAIL line
# or without printing an ok line, or that crashes, is a failure. It is defined here, before the
# first section, so a --sections run that skips the sections around it still has it.
# tools/test_gate_runners.py reads this function out of this file and runs it on stand-in gates.
run_gate() {
  local label=$1 out
  shift
  if out=$("$@" 2>&1); then
    printf '%s\n' "$out"
    if grep -q '^  FAIL  ' <<< "$out"; then
      bad "$label printed findings but exited 0"
    elif ! grep -q '^  ok    ' <<< "$out"; then
      bad "$label exited 0 without an ok line"
    fi
  elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$out"; then
    bad "$label crashed"
    printf '%s\n' "$out" | sed 's/^/          /'
  elif grep -q '^  FAIL  ' <<< "$out"; then
    printf '%s\n' "$out"
    fail=1
  else
    bad "$label exited non-zero without reporting a result"
    printf '%s\n' "$out" | sed 's/^/          /'
  fi
}

# preflight
echo "== gate parser preflight: this python3 has the pinned markdown-it-py =="
# Several gates below need the markdown-it-py that tools/requirements-gates.txt pins. On a host
# whose python3 has another release, each of them printed its own FAIL line and traceback, which
# read like code findings. tools/check_parser_pin.py runs first, in the python3 -I -B form the
# parser gates use, and prints one line. Anything but its ok line stops the suite here with
# status 2, before any other gate runs, so a host problem never reads as a red tree. CI installs
# the pin before the suite starts. The Python-version advisory further down is unchanged.
if preflight=$(python3 -I -B tools/check_parser_pin.py 2>&1); then
  printf '%s\n' "$preflight"
  if grep -q '^  FAIL  ' <<< "$preflight" ||
     ! grep -q '^  ok    gate parser preflight: ' <<< "$preflight"; then
    printf '  FAIL  gate parser preflight exited 0 without its ok line; the suite ran no other gate\n'
    exit 2
  fi
else
  preflight_rc=$?
  printf '%s\n' "$preflight"
  if [ "$preflight_rc" -ne 2 ]; then
    printf '  FAIL  gate parser preflight did not complete (exit %s); the suite ran no other gate\n' "$preflight_rc"
  fi
  exit 2
fi

# section: parser-pin-tests
echo "== the gate parser preflight still refuses what it should =="
if preflight_tests=$(python3 -I -B tools/test_parser_pin.py 2>&1); then
  printf '%s\n' "$preflight_tests"
  if grep -q '^  FAIL  ' <<< "$preflight_tests" ||
     ! grep -qE '^  ok    [0-9]+ recorded tests for the gate parser preflight$' <<< "$preflight_tests"; then
    bad "test_parser_pin.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$preflight_tests"
  bad "test_parser_pin.py failed"
fi

# section: credential-scanner
echo "== credential scanner regressions and shell lint =="
python3 tools/test_scan_credential.py || bad "credential scanner self-test"
if command -v shellcheck >/dev/null 2>&1; then
  shellcheck --norc tools/scan_credential.sh || bad "credential scanner shellcheck"
  shellcheck --norc tools/run_all_checks.sh || bad "gate suite shellcheck"
else
  printf '  SKIP  shellcheck is not installed; shell lint not run\n'
fi

# section: version-basis
echo "== version basis =="
python3 tools/test_version_basis.py || bad "version-basis self-test"
python3 tools/version_basis.py --check || bad "version-basis metadata or summary"

# section: claim-lengths
echo "== claim text stays within the 400-character baseline =="
# Maintainer Prime's ruling 2026-10-23 (DECISIONS.md): a claim's text over 400 characters
# fails unless tools/claim_length_baseline.txt lists it at its exact current
# length, and stale entries fail too. A baseline addition or raise is a reviewed
# edit the tree-only gate cannot refuse; the self-test records that limit. The
# self-test runs first, so what runs against the corpus is the shipped gate.
for claim_check in test_claim_lengths.py check_claim_lengths.py; do
  if claim_lengths=$(python3 -I -B "tools/$claim_check" 2>&1); then
    printf '%s\n' "$claim_lengths"
    if grep -q '^  FAIL  ' <<< "$claim_lengths" || ! grep -q '^  ok    ' <<< "$claim_lengths"; then
      bad "$claim_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$claim_lengths"
    bad "$claim_check failed"
  fi
done

# section: sentence-split
echo "== the shared sentence splitter still splits as recorded =="
# Row 3.47: one implementation measures the 400-character rules for guide prose
# (DONE 1.385) and for generated claim-summary sentences (row 1.383). Only its
# self-test runs here; under Maintainer Prime's ruling of 2026-10-26 (DECISIONS.md)
# there is no prose-length gate, and this adds none.
if sentence_tests=$(python3 -I -B tools/test_sentence_split.py 2>&1); then
  printf '%s\n' "$sentence_tests"
  if grep -q '^  FAIL  ' <<< "$sentence_tests" ||
     ! grep -qE '^  ok    [0-9]+ recorded tests for the sentence splitter$' <<< "$sentence_tests"; then
    bad "test_sentence_split.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$sentence_tests"
  bad "test_sentence_split.py failed"
fi

# section: llms-full
echo "== llms-full.txt is current =="
# --check builds the bundle into a temporary file that the build script removes on exit and
# compares it with the committed site/llms-full.txt, so this section never writes that file and
# sets no trap to restore it (TODO row 3.105).
if llms_check=$(bash scripts/build-llms-full.sh --check 2>&1); then
  ok "matches a fresh build"
else
  bad "site/llms-full.txt is stale or failed to build; run scripts/build-llms-full.sh and commit the result"
  printf '%s\n' "$llms_check" | sed 's/^/          /'
fi

# section: llms-full-links
echo "== llms-full.txt links are absolute and name repository paths =="
# site/llms-full.txt is served from https://secureconfig.ai/, where a relative link such as
# (mfa.md) names a page that does not exist, so scripts/build-llms-full.sh rewrites each one to
# https://github.com/jposluns/secureconfig/blob/main/<path> (tree/main/ for a directory). The
# freshness gate above proves the committed file is the build's output. This one runs the
# build's link check, through scripts/build-llms-full.sh --check-links, on the committed file,
# so the build and this gate apply one rule. The check parses the file with the pinned
# markdown-it-py and each piece of raw HTML in it with Python's html.parser. It fails closed on
# any link, image, link reference definition or listed HTML URL attribute whose target is not
# an in-page anchor or a URL with a scheme, and on any link into this repository's main branch
# that names no file or directory in this checkout. The build script's comment above the check
# lists the attributes and the CSS and srcset forms it refuses. Code spans, fenced code and
# indented code are code to the parser and are not checked. Its self-test of mutations and
# clean cases runs first, so what checks the bundle is the shipped rule, and it reads only the
# working tree, so it stays offline. Heading anchors are not checked here; the local-links gate
# below checks them in the guides the bundle is built from.
if llms_links=$(bash scripts/build-llms-full.sh --check-links 2>&1); then
  ok "site/llms-full.txt has no link target the gate cannot certify, and all $llms_links of its links into this repository's main branch name a path in this checkout"
else
  bad "site/llms-full.txt has a link target the gate cannot certify, or a link into this repository that names no path here, or the gate's self-test failed"
  printf '%s\n' "$llms_links" | sed 's/^/          /'
fi

# section: plugin
echo "== the plugin bundle is current =="
# plugin/ is generated from the guides by scripts/build-plugin.sh, the same way
# site/llms-full.txt is, and for the same reason: a bundle that has drifted from the guides ships
# a reader stale configuration while the repository looks correct. The build is byte-deterministic
# (a copy per file), so rebuilding and comparing is the whole check.
# The build rewrites plugin/ in place, so plugin/ is saved to a private folder first and put back
# from it afterwards (TODO row 3.108). The HUP, INT and TERM traps only record the first such
# signal in plugin_sig, so a shell forked from this one that runs a trap changes nothing but its
# own copy of that variable. Every removal and the restore are lines of this shell's own run, not
# of a trap: after each step this shell reads plugin_sig, and once a signal is recorded it skips
# the save, the build and the comparison that have not started, puts plugin/ back if the build has
# started, removes the folder, resets the three traps and dies by that signal. A signal that
# arrives after this shell last reads plugin_sig before the build, and before the build's shell
# has reset HUP, INT and TERM to their defaults, does not stop the build part way: the build
# either does not start or runs to its end, and plugin/ is put back either way (row 3.110). A
# signal that reaches this shell and not the command it waits for takes effect when that command
# ends. The folder is the one mktemp -d creates and names: besides plugin/, only a folder that
# this shell has confirmed is the one mktemp -d made is ever saved into, restored from or removed,
# so no temporary path that another process created is. mktemp -d runs in a subshell that ignores
# HUP, INT and TERM, so such a signal cannot end it between making the folder and printing its
# name. That subshell takes the name through a command substitution, which drops only the newline
# that ends it, since a name mktemp -d makes ends in its template's characters, puts $PWD/ before
# a relative name, and prints the name's length in characters and then the name, each followed by
# a NUL, which no path holds. This shell reads up to each NUL with plugin_read, so under a TMPDIR
# holding a newline the name is kept whole (row 3.124). It reads with read from a process
# substitution, not from a command substitution, while it waits for which an INT can go
# unrecorded (row 3.110). In bash's default mode a trapped HUP, INT or TERM does not interrupt
# read. In POSIX mode it does, and plugin_read then runs read again, which loses what the
# interrupted read had taken. The subshell prints nothing until mktemp -d has exited, so a signal
# while mktemp -d runs loses nothing. But bash writes a name that holds a newline in 2 writes,
# split after that newline, so a signal between them leaves read only the rest of the name, which
# is shorter and can be relative (row 3.124). The length goes out in the first write, before any
# newline, so it is read whole. This shell therefore uses the name only when its read ended at the
# NUL, it is absolute, it is a folder and not a symbolic link, and its length is the one printed
# before it; otherwise it prints a FAIL line naming what it read, even after a signal, and saves
# into, builds and removes nothing, so that folder is left.
# plugin_build gives the build the write end of a pipe as its fd 3, which each process the build
# starts inherits, and returns only when cat, which reads the other end, sees the end of the
# pipe, that is once every process that held that fd has exited or closed it. cat and the
# subshell that waits for it ignore HUP, INT and TERM, so a child of the build that is still
# running when the build's own shell dies cannot write into plugin/ once the restore has started,
# unless it closed its fd 3. plugin_shielded runs the restore and the removal in a subshell that
# ignores the same 3 signals, which the commands it starts inherit, so a signal sent to the
# process group then cannot stop them part way, and it runs that subshell again when such a
# signal ends it before it ignores them. A KILL runs no trap: once mktemp -d has made the folder
# it can leave the folder, and once the build has started it can also leave plugin/ deleted or
# partly rebuilt, as can the KILL that par_stop_from sends to a section still running 5 seconds
# after its TERM, such as one still waiting for a process of the build (row 3.110). No later run
# removes that folder, as later runs remove the parallel driver's and the llms-full build's, since
# after a KILL during the build or the restore it can hold the only copy of plugin/ as it was.
plugin_sig=""
plugin_tmp=""
plugin_rc=""
plugin_got=""
plugin_len=""
plugin_unknown=""
plugin_built=""
plugin_lost=""
plugin_shielded() {
  local rc
  while :; do
    ( trap '' HUP INT TERM; "$@" )
    rc=$?
    case $rc in 129|130|143) ;; *) return "$rc" ;; esac
  done
}
# shellcheck disable=SC2329  # only plugin_shielded calls it, by name, unseen by shellcheck
plugin_put_back() {
  rm -rf plugin || return
  cp -a "$plugin_tmp" plugin
}
# The build's exit status, returned only once every process that held the write end of the pipe
# on its fd 3, the build and each process it starts, has exited or closed it (see above).
plugin_build() {
  (
    trap '' HUP INT TERM
    { trap - HUP INT TERM; exec bash scripts/build-plugin.sh; } 3>&1 >/dev/null 2>&1 | exec cat >/dev/null
    exit "${PIPESTATUS[0]}"
  )
}
# Reads one NUL-ended field into plugin_got, and runs read again when a trapped signal interrupted
# it (see above); returns read's status.
plugin_read() {
  while :; do
    IFS= read -r -d '' plugin_got
    plugin_rc=$?
    [ "$plugin_rc" -gt 128 ] || return "$plugin_rc"
  done
}
trap 'plugin_sig=${plugin_sig:-HUP}' HUP
trap 'plugin_sig=${plugin_sig:-INT}' INT
trap 'plugin_sig=${plugin_sig:-TERM}' TERM
{ plugin_read && plugin_len=$plugin_got && plugin_read; } < <( (trap '' HUP INT TERM
  plugin_new=$(mktemp -d) && { [ "${plugin_new#/}" != "$plugin_new" ] || plugin_new=$PWD/$plugin_new; } \
    && printf '%s\0%s\0' "${#plugin_new}" "$plugin_new") )
# The name is used only when the read ended at its NUL and it is absolute, a folder, not a
# symbolic link, and as long as the length printed before it (see above).
if [ "$plugin_rc" -eq 0 ] && [ -n "$plugin_len" ] && [ "${#plugin_got}" = "$plugin_len" ] \
    && [ "${plugin_got#/}" != "$plugin_got" ] && [ -d "$plugin_got" ] && [ ! -L "$plugin_got" ]; then
  plugin_tmp=$plugin_got
elif [ -n "$plugin_len$plugin_got" ]; then
  plugin_unknown=1
fi
if [ -n "$plugin_unknown" ]; then
  bad "mktemp -d made a folder in ${TMPDIR:-/tmp} whose name could not be confirmed, so plugin/ was not rebuilt and that folder was not removed; the name read was $plugin_got"
elif [ -z "$plugin_tmp" ]; then
  [ -n "$plugin_sig" ] || bad "could not create a folder to save plugin/ in; plugin/ was not rebuilt"
elif [ -z "$plugin_sig" ] && ! cp -a plugin/. "$plugin_tmp/"; then
  [ -n "$plugin_sig" ] || bad "could not save plugin/ to $plugin_tmp; plugin/ was not rebuilt"
elif [ -z "$plugin_sig" ]; then
  plugin_built=1
  if ! plugin_build; then
    [ -n "$plugin_sig" ] || bad "scripts/build-plugin.sh exited non-zero"
  elif [ -z "$plugin_sig" ]; then
    if diff -rq "$plugin_tmp" plugin >/dev/null 2>&1; then
      [ -n "$plugin_sig" ] || ok "plugin/ matches a fresh build"
    else
      [ -n "$plugin_sig" ] || bad "plugin/ is stale; run scripts/build-plugin.sh and commit the result"
    fi
  fi
fi
if [ -n "$plugin_built" ] && ! plugin_shielded plugin_put_back; then
  bad "could not restore plugin/ from $plugin_tmp"
  plugin_tmp=""
  plugin_lost=1
fi
if [ -n "$plugin_tmp" ]; then
  plugin_shielded rm -rf -- "$plugin_tmp"
fi
plugin_tmp=""
trap - HUP INT TERM
if [ -n "$plugin_sig" ]; then
  kill -s "$plugin_sig" "$BASHPID"
fi
[ -z "$plugin_lost" ] || exit 1

# section: instructions
echo "== the chat fallback file is current =="
# site/secureconfig-instructions.md is generated from the 4 SKILL.md sections the build reads
# (the rules among them), plugin/always-on.md's closing paragraph and README.md's guide index
# by scripts/build-instructions.sh, for the same reason the two
# bundles above are gated: a fallback file that has drifted from those sources hands a chat
# reader stale rules while the repository looks correct. The fixture tests run first, so what
# runs is the shipped build; then --check builds the file in memory and compares it with the
# committed one, so this section rewrites nothing in the working tree.
if instructions_tests=$(python3 -I -B tools/test_build_instructions.py 2>&1); then
  printf '%s\n' "$instructions_tests"
  if grep -q '^  FAIL  ' <<< "$instructions_tests" || ! grep -q '^  ok    ' <<< "$instructions_tests"; then
    bad "test_build_instructions.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$instructions_tests"
  bad "test_build_instructions.py failed"
fi
if instructions_check=$(bash scripts/build-instructions.sh --check 2>&1); then
  printf '%s\n' "$instructions_check"
  if grep -q '^  FAIL  ' <<< "$instructions_check" || ! grep -q '^  ok    ' <<< "$instructions_check"; then
    bad "build-instructions.sh --check exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$instructions_check"
  bad "site/secureconfig-instructions.md failed its freshness check; run bash scripts/build-instructions.sh and commit the result"
fi

# section: generated-committed
echo "== the committed generated files match a fresh build of the commit =="
# The llms-full, plugin and instructions sections above check the working tree, so they pass when
# the working tree is right and the commit is not: a bundle rebuilt but only partly staged
# (F-PLUGIN-MANIFEST-PARTIAL-STAGE), or a VERSION bump committed without its plugin/plugin.json
# (F-VERSION-BUMP-NO-REGEN). This gate exports HEAD with git archive on every run and checks the
# committed plugin.json version against the committed VERSION. Unless git status shows the working
# tree is HEAD with no change, in which case those 3 sections already checked HEAD, it also runs
# their 3 builds in the export and compares; that skip relies on those 3 sections, which
# --sections adds whenever it names this one (the `# depends:` line at the top). The self-test
# runs first, so what runs is the shipped gate.
for generated_check in test_generated_committed.py check_generated_committed.py; do
  if generated_committed=$(python3 -I -B "tools/$generated_check" 2>&1); then
    printf '%s\n' "$generated_committed"
    if grep -q '^  FAIL  ' <<< "$generated_committed" || ! grep -q '^  ok    ' <<< "$generated_committed"; then
      bad "$generated_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$generated_committed"
    bad "$generated_check failed"
  fi
done

# section: gensrc
echo "== the generated-file record matches how they are generated =="
# CLAUDE.md names .aiqt/gensrc.json as the record of which sources produce site/llms-full.txt.
# Adding a guide touches five wiring surfaces and four of them were gated; this was the fifth,
# so a guide added to the build script and forgotten in the manifest left the record wrong and
# nothing said so. The check above proves the bundle is current. This one proves the manifest
# still agrees with what the build script reports as its inputs.
if gensrc=$(python3 tools/check_gensrc.py 2>&1); then
  printf '%s\n' "$gensrc"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$gensrc"; then
    bad "check_gensrc.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$gensrc"; then
  bad "check_gensrc.py crashed; the generated-file record is unverified"
  printf '%s\n' "$gensrc" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$gensrc"; then
  printf '%s\n' "$gensrc"
  fail=1
else
  bad "check_gensrc.py exited non-zero without reporting a gate result"
  printf '%s\n' "$gensrc" | sed 's/^/          /'
fi

# section: gensrc-tests
echo "== the generated-file record gate still catches what review found =="
# The first version of the gate above was naive in both directions, and the two are not
# equally bad: missing a source is a silent pass, while inventing one is a fabricated
# finding against a correct repository, which teaches a maintainer to distrust the suite.
# Each case here is a fixture a reviewer ran against it. They build throwaway repositories
# and invoke the real gate, so what is under test is the shipped entry point.
if gensrc_tests=$(python3 tools/test_gensrc_gate.py 2>&1); then
  printf '%s\n' "$gensrc_tests"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$gensrc_tests"; then
    bad "test_gensrc_gate.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$gensrc_tests"; then
  bad "test_gensrc_gate.py crashed; the record gate is unverified"
  printf '%s\n' "$gensrc_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$gensrc_tests"; then
  printf '%s\n' "$gensrc_tests"
  fail=1
else
  bad "test_gensrc_gate.py exited non-zero without reporting a result"
  printf '%s\n' "$gensrc_tests" | sed 's/^/          /'
fi

# section: bare-urls
echo "== bare double-underscore URLs in tracked root Markdown =="
if bare_urls=$(python3 tools/check_bare_urls.py 2>&1); then
  printf '%s\n' "$bare_urls"
  if grep -q '^  FAIL  ' <<< "$bare_urls"; then
    bad "check_bare_urls.py printed findings but exited 0"
  elif ! grep -qE '^  ok    tracked root Markdown has no bare double-underscore URLs \((pinned parser|lexical fallback)\)$' <<< "$bare_urls"; then
    bad "check_bare_urls.py exited 0 without its expected ok line"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$bare_urls"; then
  bad "check_bare_urls.py crashed; bare URLs are unverified"
  printf '%s\n' "$bare_urls" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$bare_urls"; then
  printf '%s\n' "$bare_urls"
  fail=1
else
  bad "check_bare_urls.py exited non-zero without reporting a gate result"
  printf '%s\n' "$bare_urls" | sed 's/^/          /'
fi

# section: bare-urls-tests
echo "== bare URL gate fixtures =="
if bare_urls_tests=$(python3 tools/test_bare_urls_gate.py 2>&1); then
  printf '%s\n' "$bare_urls_tests"
  if grep -q '^  FAIL  ' <<< "$bare_urls_tests"; then
    bad "test_bare_urls_gate.py printed findings but exited 0"
  elif ! grep -qE '^  ok    bare URL gate: [0-9]+ failures, [0-9]+ exemptions, and bare, href and code-span mutation proofs$|^  SKIP  bare URL parser fixtures: ' <<< "$bare_urls_tests"; then
    bad "test_bare_urls_gate.py exited 0 without its expected ok line"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$bare_urls_tests"; then
  bad "test_bare_urls_gate.py crashed; bare URL fixtures are unverified"
  printf '%s\n' "$bare_urls_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$bare_urls_tests"; then
  printf '%s\n' "$bare_urls_tests"
  fail=1
else
  bad "test_bare_urls_gate.py exited non-zero without reporting a result"
  printf '%s\n' "$bare_urls_tests" | sed 's/^/          /'
fi

# section: guide-wiring
echo "== every guide is wired into the site =="
# README.md's HTML comment blocks are blanked as the guide-counts gate below blanks them, so a
# commented-out row is not wired and a "<!--" in code hides nothing; other raw HTML fails.
# The self-test, tools/test_guide_index.py, runs this section and guide-categories on fixtures.
if index_st=$(python3 -I -B tools/test_guide_index.py 2>&1); then
  printf '%s\n' "$index_st"
  if grep -qE '^  (FAIL|skip)  ' <<< "$index_st" ||
     ! grep -qE '^  ok    [0-9]+ recorded cases for the guide-wiring and guide-categories gates$' <<< "$index_st"; then
    bad "test_guide_index.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$index_st"
  bad "test_guide_index.py failed"
fi
wired=1
readme_ok=1
readme_stripped=$(python3 - <<'PY'
import sys
sys.path.insert(0, "tools")
text = open("README.md", encoding="utf-8").read()
try:
    from check_verify_marking import gate_parser
    from _verify_sections import blank_comment_blocks
    print("\n".join(blank_comment_blocks(text, gate_parser(required=True), "README.md")))
except Exception as exc:  # noqa: BLE001  any failure fails the gate in one line
    print("README.md cannot be read for its guide rows: "
          + " ".join(f"{type(exc).__name__}: {exc}".split()))
    sys.exit(1)
PY
) || { bad "$readme_stripped"; wired=0; readme_ok=0; }
for f in *.md; do
  not_a_guide "$f" && continue
  grep -qF " $f" scripts/build-llms-full.sh || { bad "$f is not listed in scripts/build-llms-full.sh"; wired=0; }
  grep -qF "main/$f" site/llms.txt || { bad "$f is not linked from site/llms.txt"; wired=0; }
  [ "$f" = README.md ] || [ "$readme_ok" = 0 ] || grep -qE "^\| \[$f\]\($f\) \|" <<< "$readme_stripped" || { bad "$f is not indexed in README.md"; wired=0; }
  # The generated Guides page (scripts/build-site.py) links each guide as a GitHub blob URL; since
  # promotion it is the site's guide index, replacing the old site/index.html menu check.
  grep -qE "<a href=\"https://github.com/jposluns/secureconfig/blob/main/$f\"" site/details/index.html \
    || { bad "$f is not linked from site/details/index.html"; wired=0; }
done
[ "$wired" = 1 ] && ok "every guide is listed in the build script, linked from llms.txt, indexed in README.md, and on the generated Guides page"

# section: guide-categories
echo "== README guide-index categories match the generated Guides page and site/llms.txt =="
# The README's "## Guide index" section and site/llms.txt are two hand-maintained copies of the
# same category list, and the generated Guides page is built from the README's; nothing else in
# this suite catches them drifting apart. They had drifted: llms.txt carried ten sections of its
# own against the README's twelve, and three independent reviews raised it before anything
# compared them.
# llms.txt is checked on its guide MEMBERSHIP too, not just its headings, because a guide
# filed under a different category in one file than the other is the same defect one level
# down. Its "Start here" and "Optional" sections are the llms.txt format's own and are exempt.
# README.md and site/llms.txt are both hand-written Markdown, not generated, so their sections
# and headings come from the pinned CommonMark parser that the count gate below uses (gate_parser,
# locked in tools/requirements-gates.txt): a "##" section ends at the next level-one or level-two
# heading in any form (ATX with spaces or tabs, indented up to three spaces, or setext), a "###"
# category ends at the next heading of level one, two or three, and a heading-shaped line inside
# a code block is not a heading. The gate fails if the pinned parser is unavailable.
# Both files' HTML comment blocks are blanked with blank_comment_blocks(), as in the count
# gate, so a "<!--" in code hides nothing; any other raw HTML fails the gate. The self-test,
# tools/test_guide_index.py, which the guide-wiring section above runs, runs this section's text
# from the line below on fixtures.
if cat_diff=$(python3 - <<'PY'
import re, sys

sys.path.insert(0, "tools")
from check_verify_marking import ParserUnavailable, gate_parser

# A lock that cannot be read or parsed, or a markdown_it package without the installed version
# metadata of markdown-it-py or mdurl, makes gate_parser() raise something other than
# ParserUnavailable; the gate fails on each in one line naming the cause, never a traceback.
try:
    parser = gate_parser(required=True)
except ParserUnavailable as exc:
    print(f"README.md's and site/llms.txt's sections need the pinned Markdown parser: {exc}")
    sys.exit(1)
except Exception as exc:  # noqa: BLE001  any failure to load the parser fails the gate
    cause = " ".join(f"{type(exc).__name__}: {exc}".split())
    print("README.md's and site/llms.txt's sections need the pinned Markdown parser, which "
          "cannot be loaded from tools/requirements-gates.txt and the installed markdown-it-py "
          f"and mdurl: {cause}")
    sys.exit(1)


def headings(text):
    # The text's lines, and its headings as (tag, nesting level, line map, heading text).
    tokens = parser.parse(text)
    lines = re.sub(r"\r\n?", "\n", text).split("\n")
    return lines, [(t.tag, t.level, t.map, tokens[i + 1].content.strip())
                   for i, t in enumerate(tokens) if t.type == "heading_open"]


def sections(heads, tag, lo, hi, top=False):
    # (heading text, first line under it, end line) for each heading of this tag, ATX or setext,
    # that starts at or after line lo and before line hi; with top, only headings outside any
    # container count. A section ends at the next heading of the same or a higher level in any
    # form, or at hi.
    rank = int(tag[1])
    found = []
    for i, (t, level, (first, start), name) in enumerate(heads):
        if t != tag or not lo <= first < hi or (top and level != 0):
            continue
        stops = [m[0] for u, _, m, _ in heads[i + 1:] if int(u[1]) <= rank and m[0] < hi]
        found.append((name, start, stops[0] if stops else hi))
    return found


def rows(lines, start, end, pattern):
    return re.findall(pattern, "\n".join(lines[start:end]), re.M)


readme = open("README.md", encoding="utf-8").read()
from _verify_sections import RawHtml, blank_comment_blocks
try:
    readme = "\n".join(blank_comment_blocks(readme, parser, "README.md"))
except RawHtml as exc:
    print(f"README.md: {exc}")
    sys.exit(1)
readme_lines, readme_heads = headings(readme)
index = [s for s in sections(readme_heads, "h2", 0, len(readme_lines), top=True)
         if s[0] == "Guide index"]
if not index:
    print("README.md has no '## Guide index' section")
    sys.exit(1)
readme_sections = sections(readme_heads, "h3", index[0][1], index[0][2])
readme_cats = [name for name, _, _ in readme_sections]

llms = open("site/llms.txt", encoding="utf-8").read()
try:
    llms = "\n".join(blank_comment_blocks(llms, parser, "site/llms.txt"))
except RawHtml as exc:
    print(f"site/llms.txt: {exc}")
    sys.exit(1)
exempt = {"Start here", "Optional"}
llms_lines, llms_heads = headings(llms)
llms_cats, llms_members = [], {}
for name, start, end in sections(llms_heads, "h2", 0, len(llms_lines), top=True):
    if name in exempt:
        continue
    llms_cats.append(name)
    llms_members[name] = rows(llms_lines, start, end, r"^- \[([a-z0-9.-]+)\]\(")

readme_members = {}
for name, start, end in readme_sections:
    readme_members[name] = [g[:-3] for g in
                            rows(readme_lines, start, end, r"^\|\s*\[([^\]]+\.md)\]\(")]

# The generated Guides page (scripts/build-site.py): its category headings are <h2 id="cat-N">,
# and each category's guides are the GitHub blob links up to the next heading. Since promotion it
# is the site's guide index, so it replaced the old site/index.html menu here.
import html as html_lib
guides_page = open("site/details/index.html", encoding="utf-8").read()
guides_parts = re.split(r'<h2 id="cat-\d+">([^<]*)</h2>', guides_page)
guides_cats = [html_lib.unescape(c) for c in guides_parts[1::2]]
guides_members = {}
for name, body in zip(guides_cats, guides_parts[2::2]):
    body = body.split("<h2", 1)[0]
    guides_members[name] = re.findall(
        r'<a href="https://github\.com/jposluns/secureconfig/blob/main/([a-z0-9.-]+)\.md"', body)

problems = []
if readme_cats != llms_cats:
    problems.append(("site/llms.txt", llms_cats))
if readme_cats != guides_cats:
    problems.append(("site/details/index.html", guides_cats))

if not problems:
    for name in readme_cats:
        for label, members in (("site/llms.txt", llms_members),
                               ("site/details/index.html", guides_members)):
            if readme_members.get(name) != members.get(name):
                print(f"category {name!r} lists different guides in README.md and {label}")
                print("  README:    " + repr(readme_members.get(name)))
                print(f"  {label}:  " + repr(members.get(name)))
                sys.exit(1)
    sys.exit(0)

print("README guide-index categories: " + repr(readme_cats))
for label, other in problems:
    print(f"{label} categories: " + repr(other))
    for i, (a, b) in enumerate(zip(readme_cats, other)):
        if a != b:
            print(f"  first difference at position {i}: README={a!r} {label}={b!r}")
            break
    else:
        print(f"  one list is a prefix of the other; lengths differ "
              f"({len(readme_cats)} vs {len(other)})")
sys.exit(1)
PY
); then
  ok "README guide-index, site/llms.txt and the generated Guides page carry the same categories"
else
  bad "README guide-index categories do not match site/llms.txt or the generated Guides page"
  printf '%s\n' "$cat_diff" | sed 's/^/          /'
fi

# section: llms-txt
echo "== every line of site/llms.txt is a heading or a well-formed entry, and it lists every live page =="
# A combined apply turned the Licence entry into the bare text 'site/llms.txt' (#1549 QA HIGH-1),
# and the two sections above passed: guide-wiring only greps for each guide's link, and
# guide-categories only reads the '- [guide](' rows. tools/check_llms_txt.py holds every other line
# to a heading or a '- [Title](URL)' entry with an optional ': description', each URL a
# secureconfig.ai page or file or a link into the repository on main, requires one entry for
# each indexable live page that tools/check_sitemap.py finds, the home page excepted, and
# refuses any URL listed twice. The self-test runs first, so what runs against the file is the
# shipped gate.
for llms_txt_check in test_llms_txt.py check_llms_txt.py; do
  if llms_txt=$(python3 -I -B "tools/$llms_txt_check" 2>&1); then
    printf '%s\n' "$llms_txt"
    if grep -q '^  FAIL  ' <<< "$llms_txt" || ! grep -q '^  ok    ' <<< "$llms_txt"; then
      bad "$llms_txt_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$llms_txt"
    bad "$llms_txt_check failed"
  fi
done

# section: guide-counts
echo "== README's stated guide and category counts match the corpus =="
# README.md's "## What this is" section states the corpus size in prose ("that is N guides across
# the M categories indexed below"), and the gates above check category lists and membership but not
# those numerals. The count sentence is matched in any letter case, with any whitespace between
# words, after HTML comment blocks are removed. README.md is read as SKILL.md is, through
# blank_comment_blocks() in tools/_verify_sections.py and the pinned parser below: it may hold
# HTML only as HTML blocks outside any list item or block quote, each one whole HTML comment,
# and each is removed by blanking exactly the lines the parser maps it to once they are confirmed
# to equal its text. Any other raw HTML, an inline comment or a "<!--" in a tag's attribute
# included, fails the gate in one line naming the first line of the block, or the table row,
# that holds it, since raw HTML is not read and so could hide or show text unseen. A "<!--" the
# parser does not read as HTML (in code, a link destination or title, a reference definition, or
# after a backslash) is kept as text, so it hides nothing; a code-blind strip once removed a
# count sentence lying between such a "<!--" and a later "-->". The self-test,
# tools/test_guide_counts.py, runs this section on fixture READMEs first.
# The "## What this is" section must hold exactly one
# match, and any match elsewhere in README.md fails, so a stale copy can neither mask a wrong count
# nor drift unchecked. The guide count is checked against the root guides that
# `python3 tools/_verify_sections.py` lists (counted_guides(): every root regular file *.md
# whose name does not start with ".", outside not_a_guide, less README.md itself).
# scripts/build-plugin.sh and tools/check_generated_committed.py count SKILL.md's guides with
# that same function, so a dot-named file or a directory named *.md cannot make the counts
# differ. The README guide
# index must list exactly that set, once each, so the two definitions of the guide count cannot
# drift apart. The category count is checked against the "###" headings of "## Guide index".
# Both sections and the "###" headings come from the pinned CommonMark parser that the
# Verify-marking gate uses (gate_parser, locked in tools/requirements-gates.txt): a section ends
# at the next level-one or level-two heading in any form (ATX with spaces or tabs, indented up to
# three spaces, or setext), and a heading-shaped line inside a code block is not a heading. The
# gate fails if the pinned parser is unavailable. A reworded, missing or misplaced count sentence
# fails closed rather than passing unchecked.
# The self-test runs this section's text from guide_files=() on, so it never runs itself. The
# parser preflight above has already required the pin, so a skip line here is a failure.
if counts_st=$(python3 -I -B tools/test_guide_counts.py 2>&1); then
  printf '%s\n' "$counts_st"
  if grep -qE '^  (FAIL|skip)  ' <<< "$counts_st" ||
     ! grep -qE '^  ok    [0-9]+ recorded cases for the guide-counts gate$' <<< "$counts_st"; then
    bad "test_guide_counts.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$counts_st"
  bad "test_guide_counts.py failed"
fi
guide_files=()
guide_list=$(python3 tools/_verify_sections.py) || bad "tools/_verify_sections.py could not list the root guides"
[ -z "$guide_list" ] || mapfile -t guide_files <<< "$guide_list"
if count_diff=$(python3 - "${guide_files[@]}" <<'PY'
import re, sys

sys.path.insert(0, "tools")
from check_verify_marking import ParserUnavailable, gate_parser
from _verify_sections import RawHtml, blank_comment_blocks

guides = sys.argv[1:]
raw = open("README.md", encoding="utf-8").read()
form = "that is N guides across the M categories indexed below"
count_re = re.compile(
    r"\bthat\s+is\s+(\d+)\s+guides\s+across\s+the\s+(\d+)\s+categories\s+indexed\s+below\b",
    re.I)
# As in the category gate, a parser that cannot be loaded at all fails the gate in one line
# naming the cause, never a traceback.
try:
    parser = gate_parser(required=True)
except ParserUnavailable as exc:
    print(f"README.md's sections need the pinned Markdown parser: {exc}")
    sys.exit(1)
except Exception as exc:  # noqa: BLE001  any failure to load the parser fails the gate
    cause = " ".join(f"{type(exc).__name__}: {exc}".split())
    print("README.md's sections need the pinned Markdown parser, which cannot be loaded from "
          "tools/requirements-gates.txt and the installed markdown-it-py and mdurl: "
          f"{cause}")
    sys.exit(1)
# The whole HTML comment blocks blanked, as SKILL.md's are; any other raw HTML fails in one line.
try:
    lines = blank_comment_blocks(raw, parser, "README.md")
except RawHtml as exc:
    print(f"README.md: {exc}")
    sys.exit(1)
readme = "\n".join(lines)
tokens = parser.parse(readme)
heads = [(t.tag, t.level, t.map, tokens[i + 1].content.strip())
         for i, t in enumerate(tokens) if t.type == "heading_open"]


def section_of(heading):
    # Line range under a top-level "## heading", ATX or setext, up to the next heading of level 1
    # or 2 in any CommonMark form; a "## " line inside a code block is not a heading.
    for i, (tag, level, (_, start), text) in enumerate(heads):
        if tag == "h2" and level == 0 and text == heading:
            ends = [m[0] for t, _, m, _ in heads[i + 1:] if t in ("h1", "h2")]
            return start, ends[0] if ends else len(lines)
    return None


span = section_of("What this is")
if span is None:
    print("README.md has no '## What this is' section")
    sys.exit(1)
intro = "\n".join(lines[span[0]:span[1]])
stated = count_re.findall(intro)
if len(stated) != 1:
    print(f"README.md's '## What this is' section must state its counts exactly once as "
          f"'{form}' (found {len(stated)}); restore that wording or update this gate")
    sys.exit(1)
elsewhere = len(count_re.findall(readme)) - 1
if elsewhere:
    print(f"README.md states its counts as '{form}' {elsewhere} more time(s) outside "
          f"'## What this is'; remove the stale copy or update this gate")
    sys.exit(1)
stated_guides, stated_cats = (int(n) for n in stated[0])

span = section_of("Guide index")
if span is None:
    print("README.md has no '## Guide index' section")
    sys.exit(1)
section = "\n".join(lines[span[0]:span[1]])
cats = [h for h in heads if h[0] == "h3" and span[0] <= h[2][0] < span[1]]
rows = re.findall(r"^\|\s*\[([^\]]+\.md)\]\(", section, re.M)

problems = []
if len(rows) != len(set(rows)) or set(rows) != set(guides):
    extra = sorted(set(rows) - set(guides))
    missing = sorted(set(guides) - set(rows))
    twice = sorted({r for r in rows if rows.count(r) > 1})
    problems.append(f"README guide index lists {len(rows)} rows but the root has "
                    f"{len(guides)} guides outside not_a_guide; not root guides: {extra!r}; "
                    f"not indexed: {missing!r}; listed more than once: {twice!r}")
if stated_guides != len(guides):
    problems.append(f"README.md states {stated_guides} guides but the root has "
                    f"{len(guides)} guides (counted_guides() in tools/_verify_sections.py)")
if stated_cats != len(cats):
    problems.append(f"README.md states {stated_cats} categories but its '## Guide index' "
                    f"section has {len(cats)} '###' category headings")
if problems:
    print("\n".join(problems))
    sys.exit(1)
print(f"{len(guides)} guides across {len(cats)} categories")
PY
); then
  ok "README.md's stated counts match the corpus: $count_diff"
else
  bad "README.md's stated guide or category count does not match the corpus"
  printf '%s\n' "$count_diff" | sed 's/^/          /'
fi

# section: guide-shape
echo "== every guide has a Verify section and dated Sources =="
# The structural half of the CONTRIBUTING rule that a guide must hand the reader runnable checks and
# dated, cited sources. What a reader copies from here faces the internet, so a guide that ships with
# no Verify step at all is a defect, not an omission. The gate deliberately does NOT claim to prove
# that a Verify step DISCRIMINATES (fails while the service is still exposed) or that a config line
# appears on the page it cites; both stay authoring obligations enforced by review.
if guide_shape=$(python3 tools/check_guide_shape.py 2>&1); then
  printf '%s\n' "$guide_shape"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  # Aligned with the two gates below; not new behaviour for this gate.
  if grep -q '^  FAIL  ' <<< "$guide_shape"; then
    bad "check_guide_shape.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$guide_shape"; then
  # A crash, INCLUDING one that printed some FAIL lines before dying. The gate did not
  # finish, so its findings are incomplete and must never read as a complete verdict.
  bad "check_guide_shape.py crashed; its findings are incomplete"
  printf '%s\n' "$guide_shape" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$guide_shape"; then
  # The gate reported its own findings, already in this suite's FAIL format.
  printf '%s\n' "$guide_shape"
  fail=1
else
  # Exited non-zero saying nothing useful: a kill, or an empty failure.
  bad "check_guide_shape.py exited non-zero without reporting a gate result"
  printf '%s\n' "$guide_shape" | sed 's/^/          /'
fi

# section: verify-tls
echo "== no code block disables TLS verification =="
# Three Verify blocks passed curl -k before anything checked, while three other files in this corpus
# told the reader not to. A probe that skips certificate verification is satisfied by a substituted
# certificate as readily as by the right one, so the TLS half of such a check certifies nothing. This
# gate reads only fenced code blocks, never prose, so a guide may still NAME the flag in a sentence to
# warn against it.
if verify_safety=$(python3 tools/check_verify_safety.py 2>&1); then
  printf '%s\n' "$verify_safety"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$verify_safety"; then
    bad "check_verify_safety.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$verify_safety"; then
  bad "check_verify_safety.py crashed; its findings are incomplete"
  printf '%s\n' "$verify_safety" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$verify_safety"; then
  printf '%s\n' "$verify_safety"
  fail=1
else
  bad "check_verify_safety.py exited non-zero without reporting a gate result"
  printf '%s\n' "$verify_safety" | sed 's/^/          /'
fi

# section: guard-conventions
echo "== the curl guard conventions: -q leads every probe, and a glob URL carries -g =="
st_out="$(python3 -I -B tools/check_guard_conventions.py --self-test 2>&1)"
st_status=$?
printf '%s\n' "$st_out"
case "$st_out" in
  *"GATE guard-conventions-selftest: PASS"*)
    if [ "$st_status" -ne 0 ]; then
      bad "guard-conventions self-test printed PASS but exited $st_status"
    fi
    ;;
  *"GATE guard-conventions-selftest: FAIL"*)
    fail=1
    ;;
  *)
    bad "guard-conventions self-test crashed or exited without a gate result (exit $st_status)"
    ;;
esac

gc_out="$(python3 -I -B tools/check_guard_conventions.py --min-curls 176 . 2>&1)"
gc_status=$?
printf '%s\n' "$gc_out"
case "$gc_out" in
  *"GATE guard-conventions: PASS"*)
    if [ "$gc_status" -ne 0 ]; then
      bad "guard-conventions printed PASS but exited $gc_status"
    fi
    case "$gc_out" in
      *": [C1-"*|*": [C2-"*|*": [C3-"*|*": [C4-"*|*": [C5-"*)
        bad "guard-conventions printed findings alongside a PASS result" ;;
    esac
    case "$gc_out" in
      *"; C5-NON-ASCII-TARGET on"*) ;;
      *) bad "guard-conventions passed without running C5-NON-ASCII-TARGET" ;;
    esac
    ;;
  *"GATE guard-conventions: FAIL"*)
    fail=1
    if [ "$gc_status" -eq 0 ]; then
      bad "guard-conventions reported FAIL but exited 0"
    fi
    ;;
  *)
    bad "guard-conventions crashed or exited without a gate result (exit $gc_status)"
    ;;
esac

# section: unfiltered-ss
echo "== ss listener probes are unfiltered (no ss | grep) =="
ss_st_out="$(python3 -I -B tools/check_unfiltered_ss.py --self-test 2>&1)"
ss_st_status=$?
printf '%s\n' "$ss_st_out"
case "$ss_st_out" in
  *"GATE unfiltered-ss-selftest: PASS"*)
    if [ "$ss_st_status" -ne 0 ]; then
      bad "unfiltered-ss self-test printed PASS but exited $ss_st_status"
    fi
    ;;
  *"GATE unfiltered-ss-selftest: FAIL"*)
    fail=1
    ;;
  *)
    bad "unfiltered-ss self-test crashed or exited without a gate result (exit $ss_st_status)"
    ;;
esac

ss_out="$(python3 -I -B tools/check_unfiltered_ss.py . 2>&1)"
ss_status=$?
printf '%s\n' "$ss_out"
case "$ss_out" in
  *"GATE unfiltered-ss: PASS"*)
    if [ "$ss_status" -ne 0 ]; then
      bad "unfiltered-ss printed PASS but exited $ss_status"
    fi
    case "$ss_out" in
      *": [SS-GREP-FILTER]"*)
        bad "unfiltered-ss printed findings alongside a PASS result" ;;
    esac
    ;;
  *"GATE unfiltered-ss: FAIL"*)
    fail=1
    if [ "$ss_status" -eq 0 ]; then
      bad "unfiltered-ss reported FAIL but exited 0"
    fi
    ;;
  *)
    bad "unfiltered-ss crashed or exited without a gate result (exit $ss_status)"
    ;;
esac

# section: listener-scheme
echo "== each Verify probe speaks the scheme of the listener its guide configures =="
# OF:802. An http:// probe at a TLS-only listener, or an https:// or s_client probe at a plain
# one, fails for the wrong reason or tests something the guide never configured. Ambiguous
# pairings print as notes; --min-probes keeps a scope regression from passing vacuously.
ls_st_out="$(python3 -I -B tools/check_listener_scheme.py --self-test 2>&1)"
ls_st_status=$?
printf '%s\n' "$ls_st_out"
case "$ls_st_out" in
  *"GATE listener-scheme-selftest: PASS"*)
    if [ "$ls_st_status" -ne 0 ]; then
      bad "listener-scheme self-test printed PASS but exited $ls_st_status"
    fi
    ;;
  *"GATE listener-scheme-selftest: FAIL"*)
    fail=1
    ;;
  *)
    bad "listener-scheme self-test crashed or exited without a gate result (exit $ls_st_status)"
    ;;
esac

ls_out="$(python3 -I -B tools/check_listener_scheme.py --min-probes 218 . 2>&1)"
ls_status=$?
printf '%s\n' "$ls_out"
case "$ls_out" in
  *"GATE listener-scheme: PASS"*)
    if [ "$ls_status" -ne 0 ]; then
      bad "listener-scheme printed PASS but exited $ls_status"
    fi
    case "$ls_out" in
      *": [SCHEME-MISMATCH]"*|*": [STALE-BASELINE]"*)
        bad "listener-scheme printed findings alongside a PASS result" ;;
    esac
    ;;
  *"GATE listener-scheme: FAIL"*)
    fail=1
    if [ "$ls_status" -eq 0 ]; then
      bad "listener-scheme reported FAIL but exited 0"
    fi
    ;;
  *)
    bad "listener-scheme crashed or exited without a gate result (exit $ls_status)"
    ;;
esac

# section: changelog-prs
echo "== every merged pull request is recorded in the changelog =="
if changelog_prs=$(python3 tools/check_changelog_prs.py 2>&1); then
  printf '%s\n' "$changelog_prs"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$changelog_prs"; then
    bad "check_changelog_prs.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$changelog_prs"; then
  bad "check_changelog_prs.py crashed; the changelog coverage is unverified"
  printf '%s\n' "$changelog_prs" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$changelog_prs"; then
  printf '%s\n' "$changelog_prs"
  fail=1
else
  bad "check_changelog_prs.py exited non-zero without reporting a gate result"
  printf '%s\n' "$changelog_prs" | sed 's/^/          /'
fi

# section: changelog-prs-tests
echo "== the changelog-coverage gate still catches what it claims =="
if changelog_tests=$(python3 tools/test_changelog_prs.py 2>&1); then
  printf '%s\n' "$changelog_tests"
  if grep -q '^  FAIL  ' <<< "$changelog_tests"; then
    bad "test_changelog_prs.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$changelog_tests"; then
  bad "test_changelog_prs.py crashed; the changelog-coverage gate is unverified"
  printf '%s\n' "$changelog_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$changelog_tests"; then
  printf '%s\n' "$changelog_tests"
  fail=1
else
  bad "test_changelog_prs.py exited non-zero without reporting a result"
  printf '%s\n' "$changelog_tests" | sed 's/^/          /'
fi

# section: changelog-format
echo "== CHANGELOG dated headings: a blank line after each, newest first, one per date =="
# Row 3.45: a dated heading without the blank line after it slipped through on 2026-10-23,
# and six older ones lacked it. The gate reads CHANGELOG.md only, not the git history, so a
# history error in the coverage gate above cannot hide a format finding. The self-test runs
# first, so what runs against the changelog is the shipped gate.
for changelog_check in test_changelog_format.py check_changelog_format.py; do
  if changelog_format=$(python3 -I -B "tools/$changelog_check" 2>&1); then
    printf '%s\n' "$changelog_format"
    if grep -q '^  FAIL  ' <<< "$changelog_format" || ! grep -q '^  ok    ' <<< "$changelog_format"; then
      bad "$changelog_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$changelog_format"
    bad "$changelog_check failed"
  fi
done

# section: changelog-bullets
echo "== CHANGELOG bullets: at most 3 sentences, each at most 25 words =="
# Maintainer Prime's 2026-11-27 ruling and a D-1096 vote of 2026-11-27, confirmed by
# Maintainer Prime on 2026-11-28 (DECISIONS.md). New and changed bullets must comply; the older ones
# listed by hash in tools/changelog_bullets_legacy.txt are exempt until their batch rewrites them.
# The self-test runs first, so what runs against the changelog is the shipped gate.
for bullets_check in test_changelog_bullets.py check_changelog_bullets.py; do
  if changelog_bullets=$(python3 -I -B "tools/$bullets_check" 2>&1); then
    printf '%s\n' "$changelog_bullets"
    if grep -q '^  FAIL  ' <<< "$changelog_bullets" || ! grep -q '^  ok    ' <<< "$changelog_bullets"; then
      bad "$bullets_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$changelog_bullets"
    bad "$bullets_check failed"
  fi
done

# section: release-tests
echo "== the release check still refuses what it claims =="
# tools/check_release.py runs in Maintainer Prime's release process (CONTRIBUTING.md "Releasing"),
# not here: it needs a built release directory and runs this suite in a worktree of the target. Its
# self-test runs here so the shipped rule is tested on every pull request that changes it and on
# every whole-suite run. The self-test builds
# throwaway repositories with fixed commit dates and stays offline; the fixtures sit in
# October 2026 and in 2099, a date that has not ended, which a release may now target.
if release_tests=$(python3 -I -B tools/test_release.py 2>&1); then
  printf '%s\n' "$release_tests"
  if grep -q '^  FAIL  ' <<< "$release_tests" ||
     ! grep -qE '^  ok    [0-9]+ recorded cases for the release check$' <<< "$release_tests"; then
    bad "test_release.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$release_tests"
  bad "test_release.py failed"
fi

# section: plugin-distribution
echo "== the hosted catalog and the latest links match the release record =="
# tools/check_hosted.py holds site/marketplace.json and site/_redirects to what
# tools/gen_hosted.py writes from the cumulative release record releases/SHA256SUMS, which gains
# each release's lines newest first. It checks that each recorded zip is staged in
# site/downloads/ with its recorded SHA-256 or redirected to its own release asset by a
# tools/redirects_allowlist.txt entry, and compares the staged plugin zip's manifest version
# with its record. With no record it requires only that no generated file claims one, so a tree
# with no release record passes. The self-test runs first, on fixtures under TMPDIR, so what
# runs against the checkout is the shipped check.
run_gate test_hosted.py python3 -I -B tools/test_hosted.py
run_gate check_hosted.py python3 -I -B tools/check_hosted.py

# section: todo-rows
echo "== TODO.md: one backlog row per line =="
# Finding F-TODO-ROW-CONCATENATION: a lost line break joins two banded-table rows onto one line,
# and Markdown renders the second inside the first row's last cell. #71 committed one, joining
# rows 1.13 and 1.19. The self-test runs first, so what runs against TODO.md is the shipped gate.
for todo_check in test_todo_rows.py check_todo_rows.py; do
  if todo_rows=$(python3 -I -B "tools/$todo_check" 2>&1); then
    printf '%s\n' "$todo_rows"
    if grep -q '^  FAIL  ' <<< "$todo_rows" || ! grep -q '^  ok    ' <<< "$todo_rows"; then
      bad "$todo_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$todo_rows"
    bad "$todo_check failed"
  fi
done

# section: prose-conventions
echo "== prose conventions: Oxford -ize and house placeholders =="
# A corpus-wide -ize conversion missed a word because its word list was incomplete, and the same word
# was written into a new guide hours later. A placeholder outside the house set reached the corpus and
# stayed. Both are closed lists, so this catches what it names and nothing else. Quoted and backticked
# spans are exempt from the SPELLING check only, so a changelog entry can quote the old spelling.
if prose_conv=$(python3 tools/check_prose_conventions.py 2>&1); then
  printf '%s\n' "$prose_conv"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$prose_conv"; then
    bad "check_prose_conventions.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$prose_conv"; then
  bad "check_prose_conventions.py crashed; its findings are incomplete"
  printf '%s\n' "$prose_conv" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$prose_conv"; then
  printf '%s\n' "$prose_conv"
  fail=1
else
  bad "check_prose_conventions.py exited non-zero without reporting a gate result"
  printf '%s\n' "$prose_conv" | sed 's/^/          /'
fi

# section: shell-blocks
echo "== every fenced bash block is shell =="
# Nothing in this suite checked whether the shell in a Verify block parses, and a reader
# pastes these into a terminal. What it catches is five real defects this corpus was
# carrying. What it does NOT catch is stated in its own docstring and in CONTRIBUTING rule 6:
# `head -c 11m`, and an angle-bracket placeholder, whose check was deleted after five rules
# for it were each beaten by legal shell. It now also proves shellcheck actually ran, rather
# than trusting an exit code that a silenced binary also returns.
if shellblocks=$(python3 tools/check_shell_blocks.py 2>&1); then
  printf '%s\n' "$shellblocks"
  # A gate that exits 0 while printing findings would otherwise read as a pass. A SKIP line
  # is not a finding: shellcheck may not be installed locally, which the gate says plainly.
  # CI installs and asserts the pinned shellcheck before this runs, so it never skips there.
  if grep -q '^  FAIL  ' <<< "$shellblocks"; then
    bad "check_shell_blocks.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$shellblocks"; then
  bad "check_shell_blocks.py crashed; the bash blocks are unchecked"
  printf '%s\n' "$shellblocks" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$shellblocks"; then
  printf '%s\n' "$shellblocks"
  fail=1
else
  bad "check_shell_blocks.py exited non-zero without reporting a gate result"
  printf '%s\n' "$shellblocks" | sed 's/^/          /'
fi

# section: python-version
echo "== local Python release matches CI =="
# Advisory like the shellcheck SKIP above: html.parser can change between releases.
# Never set fail here, including when the workflow or the interpreter cannot be read.
if ! python3 - <<'PY'
import re
import sys
from pathlib import Path

def notice(message):
    print(f"  SKIP  {message}")

workflow = Path(".github/workflows/checks.yml")
try:
    lines = workflow.read_text(encoding="utf-8").splitlines()
except (OSError, UnicodeError) as exc:
    notice(f"Python version comparison unavailable: cannot read {workflow}: {exc}")
else:
    pattern = r'[ \t]*PYTHON_VERSION: "([0-9]+\.[0-9]+\.[0-9]+)"[ \t]*'
    # Threat model (Maintainer Prime's ruling, 2026-09-26, after #360's ruling (B)): this advisory
    # notice guards against ACCIDENTAL edits to checks.yml, not adversarial YAML. It is a stdlib
    # text scan, not a YAML parser, so a pin-looking line inside a block scalar with no real pin, a
    # \u-escaped key, aliases or a multi-document file can still mislead it. Such states are out of
    # scope; a real missing pin also breaks setup-python's `${{ env.PYTHON_VERSION }}` reference
    # loudly in CI.
    # Count every PYTHON_VERSION token except references (env.PYTHON_VERSION, $PYTHON_VERSION,
    # ${PYTHON_VERSION}), so a second pin in any YAML form (quoted, spaced, flow mapping) is seen.
    keys = re.findall(r'(?<![.$\w])(?<!\$\{)PYTHON_VERSION(?!\w)', "\n".join(lines))
    pins = [line for line in lines if re.fullmatch(r'[ \t]*PYTHON_VERSION: "([0-9]+\.[0-9]+\.[0-9]+)"[ \t]*', line)]
    match = re.fullmatch(pattern, pins[0]) if len(keys) == 1 and len(pins) == 1 else None
    if match is None:
        notice('Python version comparison unavailable: expected exactly one '
               'PYTHON_VERSION: "X.Y.Z" line in .github/workflows/checks.yml '
               f'(found {len(keys)} PYTHON_VERSION keys and {len(pins)} pin lines)')
    else:
        pinned = match.group(1)
        running = sys.version.split()[0]
        if running == pinned:
            print(f"  ok    python3 {running} matches CI's pinned PYTHON_VERSION")
        else:
            notice(f"python3 {running} differs from CI's pinned PYTHON_VERSION {pinned}; "
                   "html.parser behaviour may differ, so a local green predicts CI less well")
PY
then
  printf '  SKIP  Python version comparison unavailable: python3 did not complete\n'
fi

# section: python-version-tests
echo "== the Python-version notice still reports without failing =="
if python_notice_tests=$(python3 tools/test_python_version_notice.py 2>&1); then
  printf '%s\n' "$python_notice_tests"
  if grep -q '^  FAIL  ' <<< "$python_notice_tests" ||
     ! grep -qE '^  ok    [0-9]+ recorded cases for the Python-version notice$' <<< "$python_notice_tests"; then
    bad "test_python_version_notice.py did not report a clean self-test"
  fi
else
  bad "test_python_version_notice.py failed"
  printf '%s\n' "$python_notice_tests"
fi

# section: shell-blocks-tests
echo "== the shell-block gate still catches what it claims =="
# Two of these cases assert what the gate does NOT catch, which are the very defects that
# prompted it. They are recorded so the file cannot quietly start claiming that coverage.
if shellblock_tests=$(python3 tools/test_shell_blocks.py 2>&1); then
  printf '%s\n' "$shellblock_tests"
  if grep -q '^  FAIL  ' <<< "$shellblock_tests"; then
    bad "test_shell_blocks.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$shellblock_tests"; then
  bad "test_shell_blocks.py crashed; the shell-block gate is unverified"
  printf '%s\n' "$shellblock_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$shellblock_tests"; then
  printf '%s\n' "$shellblock_tests"
  fail=1
else
  bad "test_shell_blocks.py exited non-zero without reporting a result"
  printf '%s\n' "$shellblock_tests" | sed 's/^/          /'
fi

# section: bracket-ranges
echo "== no bracket range in a fenced bash block works as a validator =="
# Outside the C locale GNU grep, GNU sed and bash [[ =~ ]] let a range such as [A-Za-z] or
# [0-9a-f] match non-ASCII letters and digits, so a guard written with one accepts values it
# claims to refuse; bash case is ASCII only while globasciiranges is on. The #356 review found
# it and the row 3.25 sweep found 87 more. Every range needs a spelled-out set or a
# tools/bracket_ranges_allow.txt entry for a non-validator. Quote-affected regions run to the
# last close in a conservative joined reading and may span physical lines; the docstring lists
# this over-flagging and the remaining misses. The locale-dependent development fuzzer is
# deliberately not part of these deterministic offline gates.
if bracket_ranges=$(python3 tools/check_bracket_ranges.py 2>&1); then
  printf '%s\n' "$bracket_ranges"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$bracket_ranges"; then
    bad "check_bracket_ranges.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$bracket_ranges"; then
  bad "check_bracket_ranges.py crashed; the bracket ranges are unchecked"
  printf '%s\n' "$bracket_ranges" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$bracket_ranges"; then
  printf '%s\n' "$bracket_ranges"
  fail=1
else
  bad "check_bracket_ranges.py exited non-zero without reporting a gate result"
  printf '%s\n' "$bracket_ranges" | sed 's/^/          /'
fi

# section: bracket-ranges-tests
echo "== the bracket-range gate still catches what it claims =="
# Eight of these cases assert what the gate does NOT catch, so the file cannot quietly start
# claiming that coverage.
if bracket_range_tests=$(python3 tools/test_bracket_ranges.py 2>&1); then
  printf '%s\n' "$bracket_range_tests"
  if grep -q '^  FAIL  ' <<< "$bracket_range_tests"; then
    bad "test_bracket_ranges.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$bracket_range_tests"; then
  bad "test_bracket_ranges.py crashed; the bracket-range gate is unverified"
  printf '%s\n' "$bracket_range_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$bracket_range_tests"; then
  printf '%s\n' "$bracket_range_tests"
  fail=1
else
  bad "test_bracket_ranges.py exited non-zero without reporting a result"
  printf '%s\n' "$bracket_range_tests" | sed 's/^/          /'
fi

# section: quote-guards
echo "== literal quote guards preserve diagnostics and status =="
python3 tools/test_quote_guards.py || fail=1

# section: convention-gates-tests
echo "== the convention gates still catch what review found =="
# The two gates above were broken repeatedly across rounds of cross-family review, and
# several of those rounds broke something an earlier round had fixed. Each case in this
# file is an input a reviewer actually ran, recorded so that a future change lands on a
# named prior finding instead of silently reopening it. It checks the gates, not the corpus.
if gate_tests=$(python3 tools/test_convention_gates.py 2>&1); then
  printf '%s\n' "$gate_tests"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$gate_tests"; then
    bad "test_convention_gates.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$gate_tests"; then
  bad "test_convention_gates.py crashed; the gates are unverified"
  printf '%s\n' "$gate_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$gate_tests"; then
  printf '%s\n' "$gate_tests"
  fail=1
else
  bad "test_convention_gates.py exited non-zero without reporting a result"
  printf '%s\n' "$gate_tests" | sed 's/^/          /'
fi

# section: local-links
echo "== local links resolve =="
# Heading slugs of a Markdown file, using the GitHub transformation: lowercase, drop everything but
# letters, digits, spaces and hyphens, then spaces to hyphens.
heading_slugs() {
  # Skip HTML blocks and fenced code blocks so a "# heading-looking" line inside a ```code```
  # fence (or a commented-out heading) is never mistaken for a real Markdown heading. HTML is read
  # by the pinned parser through blank_comment_blocks(keep=True) in tools/_verify_sections.py, so
  # this gate sees what the parser renders. Every HTML block, whether a whole comment, a comment
  # with text after its "-->", an unclosed "<!--" or other raw HTML, is blanked whole, since the
  # parser reads no heading in one; the guide-counts gate refuses all but the first, and these
  # files hold HTML anchors, so this mode accepts files that gate refuses. A whole inline comment
  # in an ATX heading, image labels included, is cut where the parser found it, and a "<!--" the
  # parser reads as code or text hides nothing. Fence state comes from the shared
  # tools/_markdown.py Fences (backtick and tilde runs of any length, CommonMark close rule).
  python3 - "$1" <<'PY'
import re, sys

text = open(sys.argv[1], encoding="utf-8").read()
sys.path.insert(0, "tools")
from version_basis import PROMPT_ANCHOR, mask_top
from _markdown import Fences
try:
    if mask_top(text, sys.argv[1]) != text:
        print(PROMPT_ANCHOR)
except (ValueError, TypeError, KeyError):
    pass  # Invalid generated content cannot supply the prompt anchor.


from check_verify_marking import gate_parser
from markdown_it.rules_inline import html_inline, image
from _verify_sections import blank_comment_blocks, whole_comment


def record_comment(state, silent):
    """The parser's own inline HTML rule, noting where each whole comment it reads stands."""
    start = state.pos
    matched = html_inline(state, silent)
    if matched and not silent and whole_comment(state.src[start:state.pos]):
        offset = state.env["comment_offset"]
        state.env["comment_ranges"].add((offset + start, offset + state.pos))
    return matched


def record_image(state, silent):
    """The parser's own image rule, which parses the label as a source of its own; positions
    found in it are moved by where the label starts, so they stand in the heading line."""
    offset = state.env["comment_offset"]
    state.env["comment_offset"] = offset + state.pos + 2
    try:
        return image(state, silent)
    finally:
        state.env["comment_offset"] = offset


parser = gate_parser(required=True)
lines = blank_comment_blocks(text, parser, sys.argv[1], keep=True)
# A whole inline comment in an ATX heading is cut at the place the parser read it, so the same
# text in a code span earlier on that line stays. The renderer drops a comment from an image's
# alt text, so one in an image label is cut too, at its place in the line.
parser.inline.ruler.at("html_inline", record_comment)
parser.inline.ruler.at("image", record_image)
for number, line in enumerate(lines):
    if not re.match(r"#{1,}[ \t]+", line):
        continue
    env = {"comment_ranges": set(), "comment_offset": 0}
    parser.parseInline(line, env)
    for start, end in sorted(env["comment_ranges"], reverse=True):
        line = line[:start] + line[end:]
    lines[number] = line


fences = Fences()
for raw in lines:
    if fences.inside:
        fences.feed(raw)  # a closing marker, or code: either way not a heading
        continue
    if fences.feed(raw):
        continue  # an opening marker
    line = raw
    m = re.match(r"#{1,}[ \t]+(.*)$", line)
    if not m:
        continue
    slug = m.group(1).lower()
    slug = re.sub(r"[^a-z0-9 -]", "", slug)
    slug = slug.replace(" ", "-")
    print(slug)
PY
}
links=1
while IFS= read -r target; do
  [ -n "$target" ] || continue
  path=${target%%#*}
  [ -n "$path" ] || continue
  if [ ! -e "$path" ]; then
    bad "broken link target: $target"
    links=0
    continue
  fi
  case "$target" in
    *"#"*)
      anchor=${target#*#}
      if [ -n "$anchor" ] && [ "${path##*.}" = "md" ]; then
        if ! heading_slugs "$path" | grep -qx -- "$anchor"; then
          bad "missing anchor #$anchor in $path"
          links=0
        fi
      fi
      ;;
  esac
done < <(grep -hoE '\]\([^)]+\)' ./*.md \
         | sed 's/^](//; s/)$//' \
         | grep -vE '^(https?:|mailto:|#)' \
         | sort -u)

# Same-document anchors: ](#heading) must name a heading in the file that contains it.
for f in *.md; do
  while IFS= read -r anchor; do
    [ -n "$anchor" ] || continue
    if ! heading_slugs "$f" | grep -qx -- "$anchor"; then
      bad "missing anchor #$anchor in $f"
      links=0
    fi
  done < <(grep -oE '\]\(#[^)]+\)' "$f" | sed 's/^](#//; s/)$//' | sort -u)
done

while IFS= read -r ref; do
  [ -n "$ref" ] || continue
  case "$ref" in
    /*) target="site$ref" ;;
    *)  target="site/$ref" ;;
  esac
  if [ ! -e "${target%%#*}" ]; then
    bad "site/index.html references a missing file: $ref"
    links=0
  fi
done < <(grep -oE '(href|src)="[^"]*"' site/index.html \
         | sed 's/^[a-z]*="//; s/"$//' \
         | grep -vE '^(https?:|mailto:|#|data:)' \
         | sort -u)

# Non-root sanctioned Markdown (requests/*.md): resolve each target relative to the file's OWN
# directory, so a same-directory link like ](TEMPLATE.md) and a parent link like ](../foo.md) both
# check the right path. The root loop above resolves relative to the repo root and would mis-resolve
# these. requests/*.md (added in #82) is the first sanctioned non-root Markdown.
for f in requests/*.md; do
  [ -e "$f" ] || continue
  dir=$(dirname "$f")
  while IFS= read -r target; do
    [ -n "$target" ] || continue
    path=${target%%#*}
    [ -n "$path" ] || continue
    case "$path" in
      /*)
        # A leading slash would resolve against requests/ (dir/$path collapses the double slash),
        # silently passing against the wrong file. requests/ links are repo-relative by convention.
        bad "absolute link target in $f: $target (use a repo-relative path)"
        links=0
        continue
        ;;
    esac
    if [ ! -e "$dir/$path" ]; then
      bad "broken link target in $f: $target"
      links=0
      continue
    fi
    case "$target" in
      *"#"*)
        anchor=${target#*#}
        if [ -n "$anchor" ] && [ "${path##*.}" = "md" ]; then
          if ! heading_slugs "$dir/$path" | grep -qx -- "$anchor"; then
            bad "missing anchor #$anchor in $dir/$path"
            links=0
          fi
        fi
        ;;
    esac
  done < <(grep -hoE '\]\([^)]+\)' "$f" \
           | sed 's/^](//; s/)$//' \
           | grep -vE '^(https?:|mailto:|#)' \
           | sort -u)
  while IFS= read -r anchor; do
    [ -n "$anchor" ] || continue
    if ! heading_slugs "$f" | grep -qx -- "$anchor"; then
      bad "missing anchor #$anchor in $f"
      links=0
    fi
  done < <(grep -oE '\]\(#[^)]+\)' "$f" | sed 's/^](#//; s/)$//' | sort -u)
done

[ "$links" = 1 ] && ok "every local link target and heading anchor resolves"

# section: copy-buttons
echo "== site copy buttons =="
# Every copy button names the <pre> it copies from; a dangling data-copy is a silently dead button.
# Every .html page under site/ is read, the 404 included; each finding names its page.
if missing_copy=$(python3 - <<'PY'
import re, sys
from pathlib import Path
missing = []
for page in sorted(Path("site").rglob("*.html")):
    html = page.read_text(encoding="utf-8")
    # Strip HTML comments first so a <pre id="..."> inside a comment cannot satisfy the check.
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    pre_ids = set()
    for attrs in re.findall(r'<pre\b([^>]*)>', html):
        # Require a preceding boundary so this matches a real id="..." attribute, not data-id="...".
        m = re.search(r'(?:^|\s)id="([^"]+)"', attrs)
        if m:
            pre_ids.add(m.group(1))
    missing += [f"{page}:{c}" for c in re.findall(r'\bdata-copy="([^"]+)"', html) if c not in pre_ids]
for c in missing:
    print(c)
sys.exit(1 if missing else 0)
PY
); then
  ok "every data-copy button in the site's pages targets a <pre id> that exists"
elif [ -n "$missing_copy" ]; then
  for entry in $missing_copy; do
    bad "${entry%%:*} has data-copy=\"${entry#*:}\" but no matching <pre id>"
  done
else
  bad "the site copy-button check itself failed to run"
fi


# section: pinned-citations
echo "== source citations are pinned, not mutable branch refs =="
# tools/check_pinned_citations.py flags raw.githubusercontent/github-blob citations whose REF segment
# is main or master (a main/master inside a file path is not flagged). Advisory: it fails only when a
# NEW mutable citation pushes the count above its recorded baseline, while the corpus-wide pinning
# sweep proceeds (see the sweep note in CHANGELOG.md). Self-test first, so what runs is the shipped entry point.
if pc_st="$(python3 -I -B tools/check_pinned_citations.py --self-test 2>&1)" &&
   printf '%s\n' "$pc_st" | grep -q '^PASS'; then
  ok "pinned-citation self-test"
else
  bad "pinned-citation self-test failed: $(printf '%s' "$pc_st" | tail -1)"
fi
pc="$(python3 -I -B tools/check_pinned_citations.py 2>&1)"
pc_rc=$?
if [ "$pc_rc" -eq 0 ]; then
  ok "$(printf '%s\n' "$pc" | tail -1)"
elif [ "$pc_rc" -eq 1 ]; then
  bad "a new mutable GitHub citation was added; pin it to a commit SHA or version tag:"
  printf '%s\n' "$pc" | sed 's/^/          /'
else
  bad "the pinned-citation gate could not complete (exit $pc_rc); failing closed:"
  printf '%s\n' "$pc" | sed 's/^/          /'
fi
# section: verify-marking
echo "== Verify fences, list items, table rows and prose declare demonstration or reasoning =="
# Keep retained exemptions visible; a baseline pass is not full corpus compliance.
# Run on its own, an absent/mismatched parser emits one SKIP and fence checks still run, but
# each guide whose intro recognition needs the parser is then a finding, so it exits 1; in
# this suite, the parser preflight at the top stops before this gate is reached.
# CI requires the pin even when this suite is invoked outside the workflow.
vm_args=(--strict)
if [ -n "${CI:-}" ]; then vm_args+=(--require-parser); fi
if vm_st=$(python3 -I -B tools/test_verify_marking.py 2>&1); then
  printf '%s\n' "$vm_st"
  if grep -q '^  FAIL  ' <<< "$vm_st" || ! grep -qE '^  ok    [0-9]+ Verify-marking fixture cases$' <<< "$vm_st"; then
    bad "Verify-marking self-test exited 0 without a clean result"
  elif vm=$(python3 -I -B tools/check_verify_marking.py "${vm_args[@]}" 2>&1); then
    printf '%s\n' "$vm"
    if grep -q '^  FAIL  ' <<< "$vm" || ! grep -q '^  ok    Verify marking:' <<< "$vm"; then
      bad "Verify-marking gate exited 0 without a clean result"
    fi
  else
    printf '%s\n' "$vm"
    bad "Verify-marking gate failed"
  fi
else
  printf '%s\n' "$vm_st"
  bad "Verify-marking self-test failed"
fi
# section: exposure-index
echo "== every port a guide names is mapped by the exposure index =="
# tools/check_exposure_index.py: a guide that documents a listener exposure-index.md never maps leaves a
# reader holding a scan result with nothing to search on. A fixed set of port shapes (listed in the
# checker's docstring), code blocks included; tools/exposure_index_allowlist.txt excuses non-listener
# matches with a reason, and a stale or redundant entry fails. A row citing a guide that names none of its ports also fails (STALE CITATIONS in the checker's docstring). Self-test first so what runs is the shipped checker; a failing self-test fails closed.
if ei_st="$(python3 -I -B tools/test_exposure_index.py 2>&1)" &&
   ! printf '%s\n' "$ei_st" | grep -q '^  FAIL  '; then
  ok "exposure-index self-test"
  ei="$(python3 -I -B tools/check_exposure_index.py 2>&1)"
  ei_rc=$?
  if [ "$ei_rc" -eq 0 ]; then
    ok "$(printf '%s\n' "$ei" | tail -1)"
  else
    bad "exposure-index gaps (exit $ei_rc):"
    printf '%s\n' "$ei" | sed 's/^/          /'
  fi
else
  bad "exposure-index self-test failed: $(printf '%s' "$ei_st" | tail -1)"
fi

# section: guide-quality
echo "== every guide has a well-formed guide-quality row with a computed verdict =="
# tools/check_guide_quality.py holds tools/guide_quality.tsv (the GQS 1.0 compliance matrix,
# QUALITY.md) well-formed: a known header, exactly one row per enrolled guide, valid types with K
# reserved for the two index guides, each group cell in the QUALITY.md 3.2 grammar, the verdict
# column equal to the 3.3 rule computation (a `?` cell counts as PARTIAL and blocks EXEMPLARY), and
# each row's body digest matching the guide's recorded body_sha256 (or the K file's whole-file
# sha256) unless the row is marked stale. Deterministic, offline, tree-only. The findings ledger
# (tools/guide_quality_ledger.tsv) is advisory in GQS 1.0 and is not checked here. Self-test first
# so what runs is the shipped checker; a failing self-test fails closed.
if gq_st="$(python3 -I -B tools/test_guide_quality.py 2>&1)" &&
   ! printf '%s\n' "$gq_st" | grep -q '^  FAIL  '; then
  ok "guide-quality self-test"
  gq="$(python3 -I -B tools/check_guide_quality.py 2>&1)"
  gq_rc=$?
  if [ "$gq_rc" -eq 0 ]; then
    ok "$(printf '%s\n' "$gq" | tail -1)"
  else
    bad "guide-quality findings (exit $gq_rc):"
    printf '%s\n' "$gq" | sed 's/^/          /'
  fi
else
  bad "guide-quality self-test failed: $(printf '%s' "$gq_st" | tail -1)"
fi

# section: walker
echo "== shared walker scans tracked files only =="
if walker=$(python3 -B tools/test_walk.py 2>&1); then
  printf '%s\n' "$walker"
  if grep -q '^  FAIL  ' <<< "$walker" || ! grep -q '^  ok    ' <<< "$walker"; then
    bad "test_walk.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$walker"
  bad "test_walk.py failed"
fi

# section: placeholders
echo "== no leftover authoring placeholders =="
# The self-test exercises failing fixtures and clean inputs through the real gate.
# The corpus run then checks tracked Markdown and VERSION, including TODO and DONE.
for placeholder_check in test_no_placeholders.py check_no_placeholders.py; do
  if placeholders=$(python3 -I -B "tools/$placeholder_check" 2>&1); then
    printf '%s\n' "$placeholders"
    if grep -q '^  FAIL  ' <<< "$placeholders" || ! grep -q '^  ok    ' <<< "$placeholders"; then
      bad "$placeholder_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$placeholders"
    bad "$placeholder_check failed"
  fi
done

# section: secrets
echo "== no committed secrets =="
# Deliberately narrow: only material that is a credential wherever it appears.
# A guide that must show sample key output will trip this; allowlist it here
# rather than widening the guides' exposure.
secret_re='BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,}|xox[baprs]-[A-Za-z0-9-]{10,}'
# The scan reads the tracked regular files, as `git ls-files -z -s -t` lists them, passing each to
# grep as ./PATH so a file named - or -e is read as a file. Untracked and ignored files are
# deliberately not scanned, so a file another section creates, renames or removes while it runs
# (such as a .pyc under __pycache__) cannot fail it. grep reads each listed path's working copy.
# A tracked symlink (mode 120000) or submodule entry (mode 160000) is skipped and named: a symlink's
# blob is only a target name, following it could read outside the checkout, and a submodule is its
# own repository. A tracked regular file grep cannot read, or one missing from disk, fails closed
# unless it is a skip-worktree entry (tag S, as a sparse checkout leaves) that is truly absent:
# lstat of it fails with ENOENT, or with ENOTDIR because a leading component is not a directory.
# Such an entry is skipped and named. bash's tests cannot tell ENOENT from EACCES, so one python3
# call lstats each skip-worktree entry bash cannot find; any other result, such as EACCES under an
# unsearchable directory, or a python3 that is missing or fails, sends the entry to grep, so its
# read error fails the scan. A skip-worktree entry present on disk is scanned.
# A tracked regular file that is a symlink on disk, lies beyond a symlinked directory or is not a
# regular file on disk (such as a FIFO or a directory) fails closed and is named. When any such
# entry is found, grep runs on no file at all, so a credential in another file goes unreported
# until that entry is fixed.
# These checks run before grep opens the file, so a symlink swapped in between the check and grep
# is still followed: a race that needs something writing to the checkout during the run.
# grep runs in batches whose paths count at most secret_batch_max (64 KiB) bytes, at 4 bytes per
# character plus 16 for the pointer and terminator, unless one path alone is longer. That is half
# of Linux's 128 KiB minimum exec limit, which also counts the environment and grep's other
# arguments, so an environment over about 64 KiB can still make a batch fail closed (exit 126).
# The scan also fails when git is missing, when the suite root is not the top level of its own work
# tree (a copy without its own .git inside another checkout lists nothing), when the listing fails
# (with git's message) and when no tracked regular file is left to read. git's message and exit
# status follow the listing as two final NUL-terminated entries, so a failed listing is not
# mistaken for an empty one.
secret_entries=()
secret_files=()
secret_skipped=()
secret_sparse=()
secret_unsafe=()
secret_maybe=()
secret_rc=""
if ! command -v git > /dev/null 2>&1; then
  bad "cannot complete secrets scan: git is not installed, so there are no tracked files to read"
elif ! secret_git=$(git rev-parse --show-toplevel 2>&1); then
  bad "cannot complete secrets scan: not inside a git checkout, so there are no tracked files to read:"
  printf '%s\n' "$secret_git" | sed '/^[[:space:]]*$/d; s/^/          /'
elif [ "$secret_git" != "$(pwd -P)" ]; then
  bad "cannot complete secrets scan: the suite root is not the top level of its own git checkout:"
  printf '          suite root:    %s\n          git top level: %s\n' "$(pwd -P)" "$secret_git"
else
  mapfile -d '' -t secret_entries < <(
    { secret_ls_err=$(git ls-files -z -s -t 2>&1 >&3 3>&-); secret_ls_status=$?
      printf '%s\0%s\0' "$secret_ls_err" "$secret_ls_status"; } 3>&1)
  secret_ls_rc=missing
  secret_ls_err=""
  secret_n=${#secret_entries[@]}
  if [ "$secret_n" -ge 2 ]; then
    secret_ls_rc=${secret_entries[secret_n-1]}
    secret_ls_err=${secret_entries[secret_n-2]}
    secret_entries=("${secret_entries[@]:0:secret_n-2}")
  fi
  if [ "$secret_ls_rc" != 0 ]; then
    bad "cannot complete secrets scan: git ls-files exited $secret_ls_rc:"
    printf '%s\n' "$secret_ls_err" | sed '/^[[:space:]]*$/d; s/^/          /'
  else
    # Each entry is "TAG MODE OBJECT STAGE<TAB>PATH"; tag S marks a skip-worktree entry.
    for secret_entry in "${secret_entries[@]}"; do
      secret_path=${secret_entry#*$'\t'}
      secret_meta=${secret_entry%%$'\t'*}
      secret_tag=${secret_meta%% *}
      secret_mode=${secret_meta#* }
      secret_mode=${secret_mode%% *}
      case "$secret_mode" in
        120000) secret_skipped+=("symlink $secret_path"); continue ;;
        160000) secret_skipped+=("submodule $secret_path"); continue ;;
      esac
      # Test each leading component and the path itself with lstat, never following a link.
      secret_rest=$secret_path
      secret_at=.
      secret_link=""
      while :; do
        secret_at+="/${secret_rest%%/*}"
        if [ -L "$secret_at" ]; then secret_link=$secret_at; break; fi
        case "$secret_rest" in */*) secret_rest=${secret_rest#*/} ;; *) break ;; esac
      done
      if [ -n "$secret_link" ]; then
        secret_unsafe+=("./$secret_path (symlink on disk: $secret_link)")
      elif [ "$secret_tag" = S ] && ! [ -e "./$secret_path" ]; then
        # Read like any tracked file unless the lstat below finds it truly absent.
        secret_maybe+=("${#secret_files[@]}")
        secret_files+=("./$secret_path")
      elif [ -e "./$secret_path" ] && ! [ -f "./$secret_path" ]; then
        secret_unsafe+=("./$secret_path (not a regular file on disk)")
      else
        secret_files+=("./$secret_path")
      fi
    done
    if [ "${#secret_maybe[@]}" -gt 0 ]; then
      # One letter per path, in order: A when lstat fails with ENOENT or ENOTDIR, else -. A path
      # with no letter (python3 missing or failed) stays in the list grep reads.
      secret_lstat=$(for secret_i in "${secret_maybe[@]}"; do
          printf '%s\0' "${secret_files[secret_i]}"
        done | python3 -I -B -c '
import errno, os, sys
for path in sys.stdin.buffer.read().split(b"\0")[:-1]:
    try:
        os.lstat(path)
        sys.stdout.write("-")
    except OSError as exc:
        sys.stdout.write("A" if exc.errno in (errno.ENOENT, errno.ENOTDIR) else "-")
')
      secret_j=0
      for secret_i in "${secret_maybe[@]}"; do
        if [ "${secret_lstat:secret_j:1}" = A ]; then
          secret_sparse+=("${secret_files[secret_i]#./}")
          unset 'secret_files[secret_i]'
        fi
        secret_j=$((secret_j + 1))
      done
      secret_files=("${secret_files[@]}")
    fi
    if [ "${#secret_skipped[@]}" -gt 0 ]; then
      printf '          skipped tracked %s (not a regular file)\n' "${secret_skipped[@]}"
    fi
    if [ "${#secret_sparse[@]}" -gt 0 ]; then
      printf '          skipped tracked %s (skip-worktree, not on disk)\n' "${secret_sparse[@]}"
    fi
    if [ "${#secret_unsafe[@]}" -gt 0 ]; then
      bad "cannot complete secrets scan: a tracked regular file is not a regular file on disk, so it is not read:"
      printf '          %s\n' "${secret_unsafe[@]}"
    elif [ "${#secret_files[@]}" -eq 0 ]; then
      bad "cannot complete secrets scan: git ls-files lists no tracked regular file to read"
    else
      # Each batch's paths count at most secret_batch_max, at 4 bytes per character plus 16; a
      # longer path is a batch of its own. The exec limit also counts the environment (see the
      # comment above). Any exit of 2 or more wins (the first seen), else 0 if any batch matched,
      # else 1.
      secret_batch_max=65536
      secret_rc=1
      hits=""
      secret_i=0
      while [ "$secret_i" -lt "${#secret_files[@]}" ]; do
        secret_batch=()
        secret_size=0
        while [ "$secret_i" -lt "${#secret_files[@]}" ]; do
          secret_cost=$((4 * ${#secret_files[secret_i]} + 16))
          if [ "${#secret_batch[@]}" -gt 0 ] && [ $((secret_size + secret_cost)) -gt "$secret_batch_max" ]; then
            break
          fi
          secret_batch+=("${secret_files[secret_i]}")
          secret_size=$((secret_size + secret_cost))
          secret_i=$((secret_i + 1))
        done
        # -H names the file even when a batch holds one path.
        secret_out=$(grep -HnIE "$secret_re" -- "${secret_batch[@]}" < /dev/null 2>&1)
        secret_batch_rc=$?
        if [ -n "$secret_out" ]; then hits+="${hits:+$'\n'}$secret_out"; fi
        if [ "$secret_batch_rc" -ge 2 ]; then
          if [ "$secret_rc" -le 1 ]; then secret_rc=$secret_batch_rc; fi
        elif [ "$secret_batch_rc" -eq 0 ] && [ "$secret_rc" -eq 1 ]; then
          secret_rc=0
        fi
      done
    fi
  fi
fi
case "$secret_rc" in
  "")
    ;;
  0)
    bad "possible credential material in a tracked file:"
    printf '%s\n' "$hits" | sed 's/^/          /'
    ;;
  1)
    ok "no private keys or provider tokens found"
    ;;
  *)
    bad "cannot complete secrets scan (grep exit $secret_rc):"
    printf '%s\n' "$hits" | sed '/^[[:space:]]*$/d; s/^/          /'
    ;;
esac

# section: secrets-tests
echo "== secrets scan fails closed on read errors =="
if secret_tests=$(python3 -I -B tools/test_secrets_scan.py 2>&1); then
  printf '%s\n' "$secret_tests"
  if grep -q '^  FAIL  ' <<< "$secret_tests" || ! grep -q '^  ok    ' <<< "$secret_tests"; then
    bad "test_secrets_scan.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$secret_tests"
  bad "test_secrets_scan.py failed"
fi

# The generated site under site/ (baseline SPECIFICATION section 4.1 item 5, promoted). The site
# gates below run through run_gate, defined before the first section, and the pages are checked
# fresh before the CSP gate reads them.
# section: gate-runners
echo "== run_gate still fails closed =="
# tools/test_gate_runners.py runs run_gate, read out of this file, on stand-in gates; its
# docstring lists the cases. It runs no real gate. It is checked here directly rather than
# through run_gate, so a broken run_gate cannot pass its own test.
if gate_runners=$(python3 -I -B tools/test_gate_runners.py 2>&1); then
  printf '%s\n' "$gate_runners"
  if grep -q '^  FAIL  ' <<< "$gate_runners" ||
     ! grep -qE '^  ok    [0-9]+ run_gate cases, the palette gate in the suite, ' <<< "$gate_runners"; then
    bad "test_gate_runners.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$gate_runners"
  bad "test_gate_runners.py failed"
fi
# tools/test_parallel_suite.py runs the parallel mode of this file (SECURECONFIG_SUITE_JOBS above
# 1) on stand-in sections; its docstring lists the cases. It runs no real gate. The differential
# run of the real suite in both modes is its --differential option, which no gate runs.
if parallel_tests=$(python3 -I -B tools/test_parallel_suite.py 2>&1); then
  printf '%s\n' "$parallel_tests"
  if grep -q '^  FAIL  ' <<< "$parallel_tests" ||
     ! grep -qE '^  ok    [0-9]+ groups of cases of the parallel mode of run_all_checks\.sh ' <<< "$parallel_tests"; then
    bad "test_parallel_suite.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$parallel_tests"
  bad "test_parallel_suite.py failed"
fi

# section: select-gates-tests
echo "== the pull-request gate selector maps paths to sections and fails safe =="
# tools/select_gates.py names the sections a pull request runs. Its cases cover each scoped kind of
# content, each kind of path that selects every section, an unmapped path and an empty list, and
# hold its map to the section names in this file and to the files in the checkout. It reads no git
# history and no network.
if select_tests=$(python3 -I -B tools/test_select_gates.py 2>&1); then
  printf '%s\n' "$select_tests"
  if grep -q '^  FAIL  ' <<< "$select_tests" ||
     ! grep -qE '^  ok    [0-9]+ recorded cases for the gate selector$' <<< "$select_tests"; then
    bad "test_select_gates.py exited 0 without a clean ok result"
  fi
else
  printf '%s\n' "$select_tests"
  bad "test_select_gates.py failed"
fi

# section: export-lists
echo "== the export allowlist and the private paths account for every tracked path =="
# export/public-allowlist.txt names every path the public repository may carry, and
# export/private-paths.txt every tracked path that stays here. tools/export_lists.py --check fails
# a tracked path that neither names or that both name, a path two allowlist lines publish or two
# deny lines keep private, a published path that is not a regular file or whose name leaves the
# path characters, a required line that matches no tracked path, a copy or render line that can
# match a denied path, a tracked guide without its own exact copy line, a publishable marker that
# does not compile, draws a compiler warning or can match an empty string, and a public exception
# whose line has changed or lost its hit. It reads git's list of tracked paths and writes nothing.
# The private lists are not read here: they never enter a checkout. The self-test runs first, on
# fixtures under TMPDIR, so what runs against the checkout is the shipped check.
run_gate test_export_lists.py python3 -I -B tools/test_export_lists.py
run_gate "export_lists.py --check" python3 -I -B tools/export_lists.py --check

# section: export-gate-tests
echo "== the export gate refuses every mutation and prints no protected term =="
# tools/export_gate.py judges a staged export tree and fails closed: checks G1 to G8 cover the
# allowlist, file hygiene, the publishable markers, the protected terms and private markers, the
# private references, drift against a fresh render, completeness and the binary scans. The gate
# itself runs only during an export, so this section runs its cases: tools/test_export_gate.py
# builds synthetic trees, lists and a throwaway git repository under TMPDIR, never reading the
# real private lists, and holds every mutation to a refusal and every finding to printing no
# term, no private-list line and no private path.
run_gate test_export_gate.py python3 -I -B tools/test_export_gate.py

# section: export-site-tests
echo "== the site export copies a clean commit of main's site/ byte for byte, or refuses =="
# scripts/export-site.py copies the site/ tree of one commit on main, clean and checked out, into a
# new folder with an EXPORTED_FROM record of that commit beside site/, for an export pull request.
# It runs only when an export is made, so this section runs its cases: tools/test_export_site.py
# builds throwaway git repositories under TMPDIR, never this checkout's site/ or history, and holds
# the export to the commit's file list and bytes and every refusal to writing nothing.
run_gate test_export_site.py python3 -I -B tools/test_export_site.py

# section: check-updates-tests
echo "== the skill's version-currency check and guide updater, tested offline =="
# tools/test_check_updates.py runs plugin/skills/secureconfig/scripts/check-updates.py on fixture
# guides and on stub answers for the GitHub API. It refuses every real connection, so this section
# stays offline like the rest of the suite; the script's own --check-online run is never tested here.
run_gate test_check_updates.py python3 -I -B tools/test_check_updates.py
# tools/test_update_guides.py runs plugin/skills/secureconfig/scripts/update-guides.sh in a temporary
# plugin tree with a curl shim first on PATH that serves fixture files; no socket or listener opens.
run_gate test_update_guides.py python3 -I -B tools/test_update_guides.py

# section: baseline-pin
echo "== the copied site template files match their pin =="
run_gate test_baseline_pin.py python3 -I -B tools/test_baseline_pin.py
run_gate test_copy_baseline.py python3 -I -B tools/test_copy_baseline.py
# scripts/copy-baseline.py also refuses a baseline whose hashes.txt row is missing, carries another
# digest or reads as withdrawn; its cases run on fixture registers under TMPDIR, offline.
run_gate test_copy_baseline_withdrawal.py python3 -I -B tools/test_copy_baseline_withdrawal.py
# Fail-closed Python floor, kept from the retired Pages build script: the site gates need tomllib.
if python3 -I -B -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  ok "Python is 3.11 or later, as the site gates need (tomllib)"
else
  bad "the site gates need Python 3.11 or later (tomllib)"
fi
run_gate check_baseline_pin.py python3 -I -B tools/check_baseline_pin.py

# section: palette
echo "== the site palette passes the template's contrast gate =="
# From baseline 1.6.0 the palette gate is mandatory on every site (SPECIFICATION section 4 item 3).
# .baseline/check_palette.py is the template's own file, copied and pinned (the gate above holds it
# to its pin), so it prints its contrast tables and a RESULT line rather than an ok line, and
# run_gate's ok-line rule does not fit it. Its contract is its exit code (baseline 1.6.1 README):
# 0 pass, 1 fail or unreadable input, 2 usage error. This decides by the exit code only, never by
# the wording of the printed lines, and prints the gate's output in every case; any code other than
# 0 fails, a crash (1) or a signal included. Only the message reads the output: an exit 1 whose
# output holds a `Traceback (most recent call last):` line says the gate crashed, since Python exits
# 1 on an uncaught exception. secureconfig.ai has no site-palette.css.
if palette=$(python3 -I -B .baseline/check_palette.py --site secureconfig --palettes site/assets/baseline/palettes.css 2>&1); then
  printf '%s\n' "$palette"
  ok "check_palette.py: the secureconfig palette passes in both schemes"
else
  palette_rc=$?
  printf '%s\n' "$palette"
  case "$palette_rc" in
    1)
      if grep -qxF 'Traceback (most recent call last):' <<< "$palette"; then
        bad "check_palette.py exited 1 with a Python traceback: the gate crashed; the palette is unverified"
      else
        bad "check_palette.py exited 1: a palette check failed or its input could not be read"
      fi
      ;;
    2) bad "check_palette.py exited 2, a usage error; the palette is unverified" ;;
    *) bad "check_palette.py exited $palette_rc, an unexpected error; the palette is unverified" ;;
  esac
fi

# section: overflow
echo "== no site page scrolls sideways at the template's widths =="
# Baseline 1.8.0's overflow check (SPECIFICATION section 4 item 3, recommended there), a gate here
# by Maintainer Prime's ruling of 2026-11-04. .baseline/check_overflow.js is the template's own
# file, copied and pinned like the palette gate, and its contract is its exit code: 0 pass, 1 a
# failing case or a page it could not load, 2 a usage error; this decides by the exit code only, as
# the palette block does, and any other code fails. It loads each page in headless Chromium at its
# default widths (320, 360, 390 and 1512 px) in both schemes and refuses every request to an origin
# other than --base. That routing covers the HTTP requests a page makes, so with site/ served on
# 127.0.0.1, and the site self-contained (the site-draft section), it reaches no network. It needs
# node and the playwright package with its Chromium, installed before the suite: put playwright's
# node_modules folder on NODE_PATH and its browsers folder on PLAYWRIGHT_BROWSERS_PATH. When node is
# not on PATH, cannot load playwright, or finds no file at the path of the headless Chromium shell
# that a headless launch runs (asked through node, without launching it), a local run prints a SKIP
# and passes; CI installs the pinned playwright from tools/overflow/ and sets
# SECURECONFIG_REQUIRE_OVERFLOW=1, under which that is a failure. tools/test_gate_runners.py runs
# this section on stand-ins for node and the check.
# The pages, the one place they are listed: every generated page that answers 200; 404.html is the
# not-found page and is not listed, and the live site carries no /draft/ page (baseline
# SPECIFICATION section 4.1 item 0: drafts are built on the `draft` branch), so a page under
# site/draft/ is unlisted and fails here as well as in the site-draft section, whatever
# tools/check_draft.py's BASE holds. The unlisted advisory
# page /advisories/n8n-2026-11-07-jposluns.html is a real generated page that answers 200, so it IS
# listed and checked; it is the one non-folder path in the list, named by its own file rather than
# an index.html. Its plain-text copy (.txt) is not a page, so this list neither names nor reads it. A
# listed folder page whose index.html is missing fails before the server starts, since http.server
# would answer its path with a directory listing. Every other .html or .htm file under site/ (in any
# case, at any depth, outside assets/, whose files scripts/build-site.py does not write) that is not
# a listed page fails, so a new page cannot go unchecked.
overflow_pages=(/ /about/ /advisories/n8n-2026-11-07-jposluns.html /checklist/ /details/ /disclosure/ /for-ai/ /install/ /license/ /quality/ /use/)
overflow_missing=""
for overflow_path in "${overflow_pages[@]}"; do
  # A folder path (ending with /) names its index.html; the one non-folder page, the unlisted
  # /advisories/n8n-2026-11-07-jposluns.html, names its own file. Either way a missing file is
  # reported, by exact path.
  case $overflow_path in
    */) overflow_file="site${overflow_path}index.html" ;;
    *)  overflow_file="site${overflow_path}" ;;
  esac
  if [ ! -f "$overflow_file" ]; then
    overflow_missing+=" $overflow_file"
  fi
done
overflow_unlisted=""
while IFS= read -r -d '' overflow_page; do
  overflow_path=${overflow_page#site}
  case $overflow_path in
    */index.html) overflow_path=${overflow_path%index.html} ;;
  esac
  case " ${overflow_pages[*]} " in
    *" $overflow_path "*) ;;
    *) overflow_unlisted+=" $overflow_page" ;;
  esac
done < <(find site -path site/assets -prune -o -type f \( -iname '*.html' -o -iname '*.htm' \) ! -path site/404.html -print0 | sort -z)
if [ -n "$overflow_unlisted" ]; then
  bad "the overflow check's page list does not name the generated page(s)$overflow_unlisted"
fi
# The server and the check run in the background of this shell, which waits for them, so its HUP,
# INT and TERM traps run at once and stop both by the PIDs started here (kill, then wait). The
# traps then reset themselves and send this shell the same signal, so it dies by that signal, as
# a shell running any other section does, and in parallel mode the driver still removes the
# sections' temporary folder. A signal that
# arrives while a launch is under way, before its PID is recorded, is held in overflow_signal and
# acted on once the PID is. A Ctrl-C reaches this shell, since the INT goes to the whole foreground
# group. Under --sections this shell is the cut copy, a child of the serial run's shell, and a HUP,
# INT or TERM sent only to the suite's PID reaches it through the serial run's supervisor (see the
# top of this file), which passes it on to this shell in a whole run too.
overflow_pid=""
overflow_check_pid=""
overflow_dir=""
overflow_starting=""
overflow_signal=""
# shellcheck disable=SC2329  # only the HUP, INT and TERM trap strings below call it, unseen by shellcheck
overflow_trap() {
  overflow_signal=$1
  if [ -z "$overflow_starting" ]; then
    overflow_stop
    overflow_die "$1"
  fi
}
overflow_started() {
  overflow_starting=""
  if [ -n "$overflow_signal" ]; then
    overflow_stop
    overflow_die "$overflow_signal"
  fi
}
overflow_die() {
  trap - HUP INT TERM
  kill -s "$1" "$BASHPID"
}
# Stop the background process $1: TERM, repeated every tenth of a second for up to 5 seconds while it
# runs, then KILL if it still runs, then reap it. One TERM is not enough: a process forked a moment ago, before it
# has replaced the signal handlers it inherited from this shell, takes the TERM into its inherited
# handler and carries on, so a stop right after a launch would wait for a server that never ends.
overflow_kill() {
  local _ gone=""
  for _ in $(seq 50); do
    kill "$1" 2>/dev/null || { gone=1; break; }
    sleep 0.1
    kill -0 "$1" 2>/dev/null || { gone=1; break; }
  done
  # KILL only a process that was still there when the wait ran out, never one already gone.
  [ -n "$gone" ] || kill -s KILL "$1" 2>/dev/null
  wait "$1" 2>/dev/null
}
overflow_stop() {
  if [ -n "$overflow_check_pid" ]; then
    overflow_kill "$overflow_check_pid"
    overflow_check_pid=""
  fi
  if [ -n "$overflow_pid" ]; then
    overflow_kill "$overflow_pid"
    overflow_pid=""
  fi
  if [ -n "$overflow_dir" ]; then
    rm -f "$overflow_dir/server.log" "$overflow_dir/check.out"
    rmdir "$overflow_dir" 2>/dev/null
    overflow_dir=""
  fi
}
# Exit 0 when the executable a headless chromium.launch() runs exists: playwright 1.64.1 launches
# its chromium-headless-shell there, not the full Chromium that chromium.executablePath() reports,
# so this asks the registry of the playwright-core that playwright loads for that executable's path.
# It loads playwright and launches nothing.
overflow_browser='require("playwright"); const core = require(require.resolve("playwright-core/lib/coreBundle", { paths: [require.resolve("playwright")] })); process.exit(require("fs").existsSync(core.registry.registry.findExecutable("chromium-headless-shell").executablePath()) ? 0 : 1)'
if [ -n "$overflow_missing" ]; then
  bad "the overflow check's page list names page(s) with no generated file:$overflow_missing; run python3 -I -B scripts/build-site.py; the pages are unverified"
elif ! command -v node >/dev/null 2>&1 || ! node -e "$overflow_browser" >/dev/null 2>&1; then
  if [ "${SECURECONFIG_REQUIRE_OVERFLOW:-}" = 1 ]; then
    bad "check_overflow.js needs node, the playwright package and its headless Chromium shell, and one of them was not found while SECURECONFIG_REQUIRE_OVERFLOW=1; the pages are unverified"
  else
    printf '  SKIP  node, the playwright package or its headless Chromium shell was not found; overflow check not run. To run it, set NODE_PATH to the node_modules folder holding playwright and PLAYWRIGHT_BROWSERS_PATH to the folder holding its Chromium\n'
  fi
elif ! overflow_dir=$(mktemp -d); then
  overflow_dir=""
  bad "check_overflow.js did not start: mktemp could not create a folder for the server log; the pages are unverified"
else
  trap 'overflow_trap HUP' HUP
  trap 'overflow_trap INT' INT
  trap 'overflow_trap TERM' TERM
  # Port 0 lets the kernel pick a free port, which -u makes http.server print at once; the loop
  # waits until the server answers.
  overflow_starting=1
  python3 -I -B -u -m http.server 0 --bind 127.0.0.1 --directory site > "$overflow_dir/server.log" 2>&1 &
  overflow_pid=$!
  overflow_started
  overflow_port=""
  overflow_status=""
  for _ in $(seq 100); do
    if ! kill -0 "$overflow_pid" 2>/dev/null; then
      break
    fi
    if [ -z "$overflow_port" ]; then
      overflow_port=$(sed -n 's/^Serving HTTP on 127\.0\.0\.1 port \([0-9][0-9]*\) .*/\1/p' "$overflow_dir/server.log")
    fi
    if [ -n "$overflow_port" ] &&
       { printf 'HEAD / HTTP/1.0\r\n\r\n' >&9 && IFS= read -r -t 5 overflow_status <&9; } 2>/dev/null 9<> "/dev/tcp/127.0.0.1/$overflow_port"; then
      case $overflow_status in
        'HTTP/1.'?' 200 '*) break ;;
      esac
    fi
    overflow_status=""
    sleep 0.1
  done
  if [ -z "$overflow_status" ]; then
    printf 'overflow: the local server for site/ did not answer in time; the end of its output:\n'
    tail -n 20 "$overflow_dir/server.log" | sed 's/^/          /'
    bad "check_overflow.js did not start, as the lines above say; the pages are unverified"
  else
    overflow_starting=1
    node .baseline/check_overflow.js --base "http://127.0.0.1:$overflow_port" "${overflow_pages[@]}" > "$overflow_dir/check.out" 2>&1 &
    overflow_check_pid=$!
    overflow_started
    wait "$overflow_check_pid"
    overflow_rc=$?
    overflow_check_pid=""
    cat "$overflow_dir/check.out"
    case "$overflow_rc" in
      0) ok "check_overflow.js: the ${#overflow_pages[@]} site pages pass at every default width in both schemes" ;;
      1) bad "check_overflow.js exited 1: a page scrolls sideways, has a table box past the window edge, throws a script error or answers with an HTTP error, or the check could not load a page or run" ;;
      2) bad "check_overflow.js exited 2, a usage error; the pages are unverified" ;;
      *) bad "check_overflow.js exited $overflow_rc, an unexpected error; the pages are unverified" ;;
    esac
  fi
  overflow_stop
  trap - HUP INT TERM
fi

# section: site-build
echo "== the site pages are a fresh build of their sources =="
run_gate test_build_site.py python3 -I -B tools/test_build_site.py
# Since promotion main carries no staged draft and the root check has no draft switch, so any
# BASE in tools/check_draft.py other than "/" is a FAIL line and no gate runs. A failed or empty
# read of BASE fails closed the same way.
if ! site_build_base=$(python3 -I -B -c 'import sys; sys.path.insert(0, "tools"); import check_draft; print(check_draft.BASE)') || [ -z "$site_build_base" ]; then
  bad "the read of check_draft.BASE from tools/check_draft.py failed or printed nothing; the site-build gates did not run"
elif [ "$site_build_base" = "/" ]; then
  run_gate "build-site.py --check" python3 -I -B scripts/build-site.py --check
else
  bad "tools/check_draft.py sets BASE to $site_build_base, but main carries no staged draft; the site-build gates have no draft switch since promotion"
fi

# section: install-blocks
echo "== the site build reads README.md's install section as the pinned parser does =="
# scripts/build-site.py reads the install commands with a small standard-library fence reader,
# because it runs with Python alone and installs nothing (the site reaches Pages by export).
# This gate, CI only, reads the same section with the pinned parser and fails unless it finds
# exactly the blocks the build read, with the same content, so an HTML comment or an indented
# block cannot change what the page shows unnoticed. The self-test runs first, so what runs
# against README.md is the shipped gate.
run_gate test_install_blocks.py python3 -I -B tools/test_install_blocks.py
run_gate check_install_blocks.py python3 -I -B tools/check_install_blocks.py

# section: site-draft
echo "== the site is self-contained, only the 404 is noindex, and there is no /draft/ =="
run_gate test_draft.py python3 -I -B tools/test_draft.py
run_gate check_draft.py python3 -I -B tools/check_draft.py

# section: site-csp
echo "== every site page fits the template page model and the CSP is the shared policy =="
# Since promotion tools/check_csp_hashes.py holds every page under site/ to the template page
# model: no inline <style> or <script> at all (a page's scripts are the generator's same-origin
# baseline forms: deferred files, and from baseline 1.6.0 the 1 scheme.js head script), no style=
# attribute, no on* handler, only the template's elements; and it
# requires site/_headers to carry exactly the shared template policy of baseline SPECIFICATION
# section 9, under /* alone, with no second policy, no detach and no X-Robots-Tag. The same gate
# refuses XHTML, compressed SVG and symbolic links under site/, and fails any SVG carrying a
# <script>, an on* handler, a javascript: URL or inline style (rows 3.18 and P5). The hash model
# it enforced on the old hand-written pages, and #1181's temporary 'unsafe-inline' acceptance,
# left with those pages: there is no inline block anywhere to pin or permit.
if csp=$(python3 -I -B tools/check_csp_hashes.py 2>&1); then
  printf '%s\n' "$csp"
  # A gate that exits 0 while printing findings, or with no ok line, would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$csp"; then
    bad "check_csp_hashes.py printed findings but exited 0"
  elif ! grep -q '^  ok    ' <<< "$csp"; then
    bad "check_csp_hashes.py exited 0 without reporting an ok line"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$csp"; then
  bad "check_csp_hashes.py crashed; the CSP hashes are unverified"
  printf '%s\n' "$csp" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$csp"; then
  printf '%s\n' "$csp"
  fail=1
else
  bad "check_csp_hashes.py exited non-zero without reporting a gate result"
  printf '%s\n' "$csp" | sed 's/^/          /'
fi

# section: site-csp-tests
echo "== the CSP page-model gate still catches what review found =="
# Five review rounds (#352) taught the gate's page model where html.parser and a browser part
# company, and the test file keeps every one of those refusals, retargeted to the generated
# pages; its docstring records which hash-model case groups retired at promotion and why.
if csp_tests=$(python3 tools/test_csp_hashes.py 2>&1); then
  printf '%s\n' "$csp_tests"
  if grep -q '^  FAIL  ' <<< "$csp_tests"; then
    bad "test_csp_hashes.py printed findings but exited 0"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$csp_tests"; then
  bad "test_csp_hashes.py crashed; the CSP hash gate is unverified"
  printf '%s\n' "$csp_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$csp_tests"; then
  printf '%s\n' "$csp_tests"
  fail=1
else
  bad "test_csp_hashes.py exited non-zero without reporting a result"
  printf '%s\n' "$csp_tests" | sed 's/^/          /'
fi

# section: security-txt
echo "== site/.well-known/security.txt carries Maintainer Prime's six fields =="
# W3 (Maintainer Prime's decision of 2026-11-03): the repository serves security.txt and
# Cloudflare's own security.txt feature is off, so a wrong contact or policy URL would ship with
# nothing to say so. tools/check_security_txt.py compares the file with the six fields and values it
# records. It reads no network and no clock, so whether the live domain serves the file, and whether
# Expires has passed, are not checked here. The self-test runs first, so what runs against the file
# is the shipped gate.
for security_txt_check in test_security_txt.py check_security_txt.py; do
  if security_txt=$(python3 -I -B "tools/$security_txt_check" 2>&1); then
    printf '%s\n' "$security_txt"
    if grep -q '^  FAIL  ' <<< "$security_txt" || ! grep -q '^  ok    ' <<< "$security_txt"; then
      bad "$security_txt_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$security_txt"
    bad "$security_txt_check failed"
  fi
done

# section: sitemap
echo "== site/sitemap.xml lists the live pages dated by their last change, and robots.txt names it =="
# W4 (Maintainer Prime's decision A6 of 2026-11-03): sitemap.xml lists every indexable live page
# with a lastmod and no /draft/ page (the live site carries none), and robots.txt carries one
# Sitemap line. tools/check_sitemap.py parses the sitemap with expat and maps each loc to its page
# under site/, reading no git history.
# tools/check_sitemap_lastmod.py then requires each lastmod to equal the date of the last commit
# that changed its page (git log -1 --format=%cs), or today's UTC date for a listed page with
# uncommitted or staged changes, and fails closed in a shallow clone or a tree without its
# history, so this suite needs the full history that CI's checkout fetches. Each self-test runs
# before its gate, so what runs against the files is the shipped gate.
for sitemap_check in test_sitemap.py check_sitemap.py test_sitemap_lastmod.py check_sitemap_lastmod.py; do
  if sitemap=$(python3 -I -B "tools/$sitemap_check" 2>&1); then
    printf '%s\n' "$sitemap"
    if grep -q '^  FAIL  ' <<< "$sitemap" || ! grep -q '^  ok    ' <<< "$sitemap"; then
      bad "$sitemap_check exited 0 without a clean ok result"
    fi
  else
    printf '%s\n' "$sitemap"
    bad "$sitemap_check failed"
  fi
done

# section: workflow-pins
echo "== workflow actions are pinned to full commit SHAs =="
# Row 3.17 (#348) pinned every workflow `uses:` to a full commit SHA with a `# vX.Y.Z` comment naming
# the release, and nothing held it there: the next `@v4` would have merged green. This fails a tag, a
# branch, a short or uppercase SHA, a missing or malformed release comment, and a Docker action not
# pinned by digest, in the workflows and in every action.yml. It reads the files line by line and
# refuses any YAML construct it does not model rather than guess; its docstring says why that is sound.
if workflow_pins=$(python3 tools/check_workflow_pins.py 2>&1); then
  printf '%s\n' "$workflow_pins"
  # A gate that exits 0 while printing findings would otherwise read as a pass.
  if grep -q '^  FAIL  ' <<< "$workflow_pins"; then
    bad "check_workflow_pins.py printed findings but exited 0"
  elif ! grep -qE '^  ok    [0-9]+ uses: lines across [0-9]+ files ' <<< "$workflow_pins"; then
    # An exit 0 counts only with the gate's ok line, which it prints only after checking something.
    bad "check_workflow_pins.py exited 0 without printing its ok line"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$workflow_pins"; then
  bad "check_workflow_pins.py crashed; the workflow pins are unverified"
  printf '%s\n' "$workflow_pins" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$workflow_pins"; then
  printf '%s\n' "$workflow_pins"
  fail=1
else
  bad "check_workflow_pins.py exited non-zero without reporting a gate result"
  printf '%s\n' "$workflow_pins" | sed 's/^/          /'
fi

# section: workflow-pins-tests
echo "== the workflow-pin gate still catches what it claims =="
# Every check in the gate has a case here that fails when the check is removed. Some cases assert a
# PASS instead, because a gate that alarms on them would be switched off: a `run: |` block of shell
# punctuation, a commented-out step, and the word `uses` in a step name among them.
if workflow_pin_tests=$(python3 tools/test_workflow_pins.py 2>&1); then
  printf '%s\n' "$workflow_pin_tests"
  if grep -q '^  FAIL  ' <<< "$workflow_pin_tests"; then
    bad "test_workflow_pins.py printed findings but exited 0"
  elif ! grep -qE '^  ok    [0-9]+ recorded cases for the workflow-pin gate' <<< "$workflow_pin_tests"; then
    bad "test_workflow_pins.py exited 0 without printing its ok line"
  fi
elif grep -qE '^Traceback \(most recent call last\):|^[A-Za-z_.]+Error: ' <<< "$workflow_pin_tests"; then
  bad "test_workflow_pins.py crashed; the workflow-pin gate is unverified"
  printf '%s\n' "$workflow_pin_tests" | sed 's/^/          /'
elif grep -q '^  FAIL  ' <<< "$workflow_pin_tests"; then
  printf '%s\n' "$workflow_pin_tests"
  fail=1
else
  bad "test_workflow_pins.py exited non-zero without reporting a result"
  printf '%s\n' "$workflow_pin_tests" | sed 's/^/          /'
fi

# section: lychee-tests
echo "== weekly link reports fail closed on incomplete sweeps =="
if lychee_tests=$(python3 -I -B tools/test_lychee_report.py 2>&1); then
  printf '%s\n' "$lychee_tests"
  if ! grep -qE '^  ok    [0-9]+ lychee fixture cases$' <<< "$lychee_tests"; then
    bad "lychee report fixtures exited 0 without a result"
  fi
else
  printf '%s\n' "$lychee_tests"
  bad "lychee report fixtures failed"
fi

# section: citation-sweep-import
echo "== the advisory citation sweep still imports =="
# NOT a gate on the citations themselves: report_citation_drift.py reaches the network and can
# never run in this suite. But it imports SOURCES_RE, headings and section_body from
# check_guide_shape.py, and renaming or reshaping any of those would leave every gate green and
# break the weekly run with a traceback nobody sees until Monday. Importing the module is
# offline, costs nothing, and is the cheapest thing that keeps the two in step.
# Calling sources_text exercises the borrowed signatures too: importing a name proves it still
# exists, and a reviewer showed that reshaping one of them keeps the import green and fails at
# the call, which is the same Monday-morning traceback one level down.
if imp=$(cd tools && python3 -c 'import report_citation_drift as r; r.sources_text("")' 2>&1); then
  ok "report_citation_drift.py still imports what it borrows from check_guide_shape.py"
else
  bad "report_citation_drift.py no longer imports; the weekly citation sweep would fail: $imp"
fi

# section: aiqt-baseline
echo "== AIQT baseline =="
# The vendored gates derive the repo root from their own location, so they operate on this tree.
# AIQT_SITE_HOST retargets the upstream helpers from their aiqt.ai default; AIQT_NEWTAB_ROOTS limits the
# new-tab gate to this repository's site/ (a local patch; upstream also requires opf/site/). See .aiqt/PIN.
export AIQT_SITE_HOST=secureconfig.ai
export AIQT_NEWTAB_ROOTS=site
for gate in check_site check_no_dashes check_newtab; do
  if out=$(python3 "tools/${gate}.py" 2>&1); then
    ok "${gate}"
  else
    bad "${gate}"
    printf '%s\n' "$out" | sed 's/^/          /'
  fi
done
if cmp -s CLAUDE.md AGENTS.md; then
  ok "CLAUDE.md and AGENTS.md are identical"
else
  bad "CLAUDE.md and AGENTS.md have diverged; they are one adapter in two files"
fi
python3 tools/gen_aiqt_settings.py --check || fail=1

# end of sections
echo
if [ "$fail" = 0 ] && [ -n "$selected_sections" ]; then
  echo "All selected gates passed ($selected_sections); the other sections did not run."
elif [ "$fail" = 0 ]; then
  echo "All gates passed."
else
  echo "One or more gates failed."
fi
exit "$fail"
