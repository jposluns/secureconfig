#!/usr/bin/env python3
"""Cases for the opt-in parallel mode of tools/run_all_checks.sh (SECURECONFIG_SUITE_JOBS above 1).

HOW IT RUNS. The suite's own text is cut at its first `# section:` line and its `# end of sections`
line, and stand-in sections (shell bodies that record events, sleep, fail, exit or kill
themselves) are put between them. So the scheduler, the preflight, the helpers and the summary
under test are the committed code, and only the sections are stand-ins. The `# depends:` and
`# exclusive:` lines are replaced per case. python3 is a stand-in first on PATH that prints the
parser preflight's ok line, or its refusal for the preflight cases, and runs nothing else. Every
child's environment pins SECURECONFIG_SUITE_JOBS itself, never inheriting it. The 3 duplicated
cuts that only the real tree can answer (every section's body runs as its own bash process) are
the differential run below. Each case compares the parallel run with the serial run of the same
tree where the claim is "the same as serial".

THE CASES (numbered as in the implementation plan, which is not in this repository):
  T1  output order: a slow first section does not move the output; jobs=4 and jobs=1 give the same
      bytes, in the file's order.
  T2  concurrency: with jobs=4 two sections overlap; unset and 1 never.
  T3  exit status: all pass is 0 and "All gates passed."; each position failing is 1 and "One or
      more gates failed."; --sections gives the selected-pass line; every output equals serial's.
  T4  a preflight refusal: status 2, only the preflight's lines, no section started, both modes.
  T5  SECURECONFIG_SUITE_JOBS refusals (0, -1, abc, empty, 1.5, 65, a newline, a leading space or
      zero, a sign) are status 2 before any heading; 1, 2 and 64 are accepted.
  T6  dependencies: generated-committed starts after llms-full and plugin ended; an unknown need,
      a malformed line, a cycle, and a bad or unknown `# exclusive:` name are refused with 2.
  T7  exclusivity: nothing starts while an exclusive section runs; one that depends on a running
      section waits for every running section, and nothing new starts meanwhile.
  T8  an early abort (a section running `exit 1`) and a signal death of a section end the run as
      the serial run ends: output through that section only, no summary, the same status; later
      sections are killed; an earlier slow section is still printed first. Under --sections a
      death by TERM, KILL or HUP is 128 plus the signal in both modes, and an unbound variable in a
      section is 1 in a whole run and 127 under --sections in both modes.
  T9  HUP, INT and TERM sent to the driver kill every section's process group, remove its temp
      folder and are re-raised, including a TERM sent between a section's launch and the record
      of its PID, judged only after a bounded wait for the files an unstopped section writes; and
      the driver's own death by an untrapped USR1 just after a launch, by a TERM before its traps
      are set, or by a failed fork leaves no temp folder (rows 3.103 and 3.113). The failed fork
      case runs only where ulimit -u 1 makes a fork fail with EAGAIN; where a probe's fork
      succeeds, as for root, it prints a SKIP line saying why, and any other outcome of the probe
      is a failure (row 3.119).
  T10 a section that writes to stdout and stderr in turn prints them in the same order as serial.
  T11 (the part that needs no real suite) the normaliser of the differential run rewrites or drops
      only the fields and lines it names (the job notice in its TERM, KILL, HUP, ABRT, "I/O
      possible" and "Real-time signal N" forms);
      the differential itself is below.
  T12 the file's shape: 1 `# preflight` line before the first section, 1 `fail=0` before it, the
      `# exclusive:` lines name sections, `# depends:` stays the only line tools/select_gates.py
      reads, and a driver without its markers refuses instead of skipping the preflight.
  T13 tools/select_gates.py reads the `# depends:` lines only (the `# exclusive:` line is not one).
  T16 SECURECONFIG_SUITE_TIMES gets one row per section in parallel mode and none in serial mode,
      changes no output, and a caller's setting never reaches these stand-in runs.
  T17 (serial mode, not the parallel one, with its own ok line, and alone with --terminal) the
      serial run of one stand-in section, whose foreground gate sleeps and then writes to the
      terminal, on a pseudo-terminal. A job-control shell (JOBCTL) starts the driver in a process
      group of its own and makes it the terminal's foreground group. Under --sections: Ctrl-C ends
      the run by INT with the section's shell and the gate gone; Ctrl-Z stops the driver, the
      section's shell and the gate, and fg resumes them to a run that ends with 0; under `stty
      tostop` the run ends with 0 and no stop. A TERM sent only to the driver's PID, under
      --sections and in a whole run, ends the driver by TERM with nothing printed after the
      section's heading, and within max(10 x SCALE, 6) seconds the section's shell and its gate are
      gone and the gate wrote nothing late (row 3.49, which the serial run's supervisor fixed). A
      KILL and a USR1 sent only to the driver's PID in a whole run of 2 sections end the driver by
      that signal, and no output follows the exit: within max(15 x SCALE, 2) seconds the section's
      shell, its gate and the rest of the driver's process group are gone, the gate wrote nothing
      late and the second section never started (the supervisor's watcher). Without a
      pseudo-terminal the group prints a SKIP line saying why.
  T18 a TMPDIR holding a newline, beside a folder named as its first line that holds a file: the
      real plugin section and 2 stand-in sections end with 0 and serial's output in both modes,
      that folder keeps its file, with the same bytes, and nothing else, TMPDIR is left empty and
      plugin/ holds its one file with the same bytes and nothing else (rows 3.118 and 3.124).
  T19 a TMPDIR whose name ends in a backslash, n and d: 2 stand-in sections both run, in any
      order of ending, and end with 0 and serial's output in both modes, and TMPDIR is left empty
      (row 3.125).
  T20 a stand-in awk that fails, or leaves a selected section without its body, only for the call
      that cuts the sections: the parallel run ends with 2 and a FAIL line, no section starts, no
      summary prints and TMPDIR is left empty (row 3.125).
  T21 a section's script that cannot be built: a stand-in cat that writes part of b's body and
      then fails, a b.sh that is a link to /dev/full, so each write to it fails, and a b.sh that
      is a folder, so it cannot be opened: the parallel run ends with 2 and a FAIL line, no
      section starts, no summary prints and TMPDIR is left empty (row 3.126).
  T22 a HUP, INT or TERM sent to the driver alone while a stand-in preflight runs: the driver ends
      by that signal only once the preflight has ended, with the preflight's lines and nothing
      else printed, no section started and TMPDIR left empty (row 3.123). The same signals sent
      to the driver's whole process group end it by that signal with only the preflight's heading
      printed, and no job notice, no section started and TMPDIR left empty.
  T24 a section's `exit N` with N from 129 to 192, in both modes, in a process group that is not
      orphaned: in a whole run, an N whose signal, N minus 128, ends a process by default (129,
      138, 143, 160 and 192) ends the run by that signal, and any other (145 to 151 and 156)
      is the exit status, with the run never left stopped. Under --sections, 143 and 147 are the
      exit status. The output stops after the section's heading and equals serial's (row 3.121).

  T23 a KILL sent to the keeper alone leaves the sections' folder, under a name that records its
      boot ID, PID namespace, driver and keeper, and the run exits 0 with its output unchanged; the
      next parallel run, with the same output, removes that folder and keeps every other entry of
      TMPDIR, each with its file and bytes: folders named for a live driver or keeper, another
      boot ID, another namespace, with another name, or for this live process with a leading zero
      in its PIDs or start times, and a symbolic link and a file named as the stale folder is; a
      stale folder that a stand-in rm cannot remove stays, and nothing of rm's message is printed;
      a later parallel run, once the real rm can remove it, tries again and removes it, and keeps
      every other entry (row 3.117).
  T25 the sweep's functions and the keeper's 2 lines that call them, cut from the suite with /proc
      changed to a stand-in folder: a recorded PID whose /proc entry exists but whose stat cannot
      be read or gives no start time counts as running, so its folder is kept in either position
      (the check fails closed); a PID with no entry, a zombie or another start time has ended;
      when /proc/self is not the keeper's entry, par_tag_of returns 1 with par_tag empty, and the
      keeper sweeps nothing and names its folder secureconfig-suite.XXXXXXXXXX (row 3.117).
  T26 a run stopped at its bound: the committed bound before SCALE is at least 120 s, and SCALE
      raises the bound but never lowers it; the exit is a TimedOut that prints as "timed out after
      Ns" and equals nothing, the run is recorded in TIMED_OUT with a process snapshot, and its
      whole process group, a child included, is gone; a snapshot that raises still lets the group
      be killed and the run be recorded; each run writes one JSON row to the durations file, and a
      row that cannot be written is a failure; main fails with the timed-out FAIL line when the
      case's own check passes, when the case then raises, is interrupted or calls sys.exit(0), and
      a SCALE that is 0, negative, inf or nan stops the import (each of those run in a subprocess,
      with -B, and none leaves bytecode next to this file).

NOT HERE (run by hand, see main's --differential and --inject, because each runs the real suite
and so doubles its cost, which no gate pays): T11, the output identity of the real suite in both
modes, with the output normalised as DIFFERENTIAL_NORMALISE says and nothing else, and with a
failure injected into a section of each class; T14 and T15 are evidence in the pull request.

Nothing here runs a real gate. Exit 0 ok, 1 on a finding.
"""
import json
import math
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import termios
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# SECURECONFIG_SUITE_UNDER_TEST names another copy of the suite, which the mutation runs of this test use.
SUITE = Path(os.environ.get("SECURECONFIG_SUITE_UNDER_TEST") or ROOT / "tools" / "run_all_checks.sh")
# Every wait is multiplied by this, so a loaded host can be given longer without a retry.
SCALE = float(os.environ.get("SECURECONFIG_TEST_LOAD_SCALE", "1"))
if not (math.isfinite(SCALE) and SCALE > 0):
    sys.exit(f"SECURECONFIG_TEST_LOAD_SCALE is {SCALE!r}; it must be a finite number above 0")
# The bound on one stand-in run (Tree.run) is RUN_BOUND_SECONDS x max(SCALE, 1) seconds: SCALE can
# raise it but never lower it. The T3 and T5 failures of 2026-11-28 each printed a None exit,
# which Tree.run gave only for a run past 120 x SCALE s; the CI SCALE is unknown. RUN_BOUND_SECONDS
# is never below BOUND_FLOOR, 120; only T26 lowers both, for its own runs. MEASURED_BOUND is 120,
# the bound before this change; a later pull request may measure run times and raise it to 3 x the
# longest completed run it measured, rounded up to 10 s. It can only raise the bound.
BOUND_FLOOR = 120
MEASURED_BOUND = 120
RUN_BOUND_SECONDS = max(BOUND_FLOOR, MEASURED_BOUND)
# Each run stopped at its bound, as a line for the report. main fails when any is here, whatever
# the case's own check made of the status, so a timeout never passes.
TIMED_OUT = []
# The case main is running, for TIMED_OUT and the durations file.
CURRENT = {"case": None}
# SECURECONFIG_TEST_DURATIONS names a file that gets one JSON line per Tree.run: seconds, status
# (the exit, or "timeout"), case, jobs, args and the 1-minute load at the end. A row that cannot
# be written is a line in DURATIONS_UNWRITTEN, and main fails on it.
DURATIONS = os.environ.get("SECURECONFIG_TEST_DURATIONS")
DURATIONS_UNWRITTEN = []
PREFLIGHT_OK = "  ok    gate parser preflight: stand-in"
PREFLIGHT_REFUSED = "  FAIL  gate parser preflight: stand-in refusal"
STANDIN_PYTHON = f"""#!/usr/bin/env bash
if [ "${{STANDIN_PREFLIGHT:-}}" = refuse ]; then
  printf '{PREFLIGHT_REFUSED}\\n'
  exit 2
fi
printf '{PREFLIGHT_OK}\\n'
"""
# The real mktemp is the first one on PATH after the tree's bin, which Tree.env puts first.
STANDIN_MKTEMP = """#!/usr/bin/env bash
made=$(PATH=${PATH#*:} mktemp "$@") || exit
printf '%s\\n' "$made"
kill -TERM 0
"""
# The lines whose text differs from run to run, and what they are normalised to. Nothing else is
# left out of the differential comparison.
DIFFERENTIAL_NORMALISE = (
    # The credential scanner's elapsed time and its /proc sampling counts.
    (re.compile(r"^(  ok    credential scan: .*?; )[0-9.]+s(;.*?; sampling reads: ).*$"),
     r"\1<elapsed>s\2<counts>"),
    # unittest's elapsed time; the test count stays compared.
    (re.compile(r"^(Ran [0-9]+ tests? in )[0-9.]+s$"), r"\1<elapsed>s"),
    # The job notice bash prints, only for the serial `--sections` run, when the shell running the
    # cut copy dies by a signal: a line dropped, not rewritten. For TERM it is the bare notice
    # ("Terminated   bash -c '. /dev/fd/3' ..."); for KILL, HUP, ABRT and the others bash puts the
    # script's name, a line number and the PID before it ("<script>: line 485: 1234567 Killed   ..."),
    # and ABRT adds "(core dumped)"; INT prints none, and PIPE printed none with bash 5.3.9 in the
    # #1312 review. A 4-digit PID follows two spaces, as in "line 485:  7200 Killed" (row 3.88).
    # The description is bash's text for the signal, so it may hold "/" or "-" ("I/O possible",
    # "Real-time signal 3"). Only TERM's notice is bare, and only a notice for this exact command
    # line is dropped. The parallel run prints none, and the exit status is the same.
    (re.compile(r"^(?:\S.*: line [0-9]+: +[0-9]+ [A-Z][A-Za-z0-9 /-]*?|Terminated) +(?:\(core dumped\) )?"
                r"bash -c '\. /dev/fd/3' \"\$PWD/tools/run_all_checks\.sh\" 3<<< \"\$script\"$"), None),
)


def section(name, sleep="", extra="", pid_file=True):
    """A stand-in section: its heading, an event row at start and end, and one line of output."""
    lines = [f"# section: {name}", f'echo "== {name} =="',
             f'printf "%s start {name}\\n" "$EPOCHREALTIME" >> "$STANDIN_EVENTS"']
    if pid_file:
        lines.append(f'printf "%s\\n" "$$" > "$STANDIN_DIR/{name}.pid"')
    if sleep:
        lines.append(f"sleep {sleep}")
    if extra:
        lines.append(extra)
    lines += [f'echo "line from {name}"', f'printf "%s end {name}\\n" "$EPOCHREALTIME" >> "$STANDIN_EVENTS"', ""]
    return "\n".join(lines)


def synthetic(sections, depends="", exclusive="", drop=()):
    """The suite's text with stand-in sections, its `# depends:` and `# exclusive:` lines replaced
    (a line per entry), and any text in drop removed."""
    text = SUITE.read_text(encoding="utf-8")
    head = text[:text.index("\n# section: ") + 1]
    tail = text[text.index("# end of sections\n"):]
    head = re.sub(r"^# depends: .*\n", "".join(f"# depends: {d}\n" for d in depends), head, flags=re.M)
    head = re.sub(r"^# exclusive: .*\n", "".join(f"# exclusive: {e}\n" for e in exclusive), head,
                  flags=re.M)
    for part in drop:
        head = head.replace(part, "", 1)
    return head + "".join(sections) + tail


class TimedOut:
    """The exit of a run stopped at its bound. It equals nothing, itself included, so no check that
    compares an exit with == passes on it, and it prints as what it is, never as None. A check
    written with != or on its truth value would pass on it (both are True): TIMED_OUT is the
    backstop for those."""
    __hash__ = None

    def __init__(self, seconds):
        self.seconds = seconds

    def __eq__(self, other):
        return False

    def __ne__(self, other):
        return True

    def __repr__(self):
        return f"timed out after {self.seconds:g}s"

    __str__ = __repr__


def load1():
    """The 1-minute load average as text, or "unknown"."""
    try:
        return Path("/proc/loadavg").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        return "unknown"


def group_sample(sid):
    """{PID: (state, CPU ticks, wchan, name)} for each process of session sid, zombies too."""
    procs = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            stat = Path(f"/proc/{entry}/stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        try:
            wchan = Path(f"/proc/{entry}/wchan").read_text(encoding="utf-8", errors="replace") or "0"
        except OSError:
            wchan = "unknown"
        fields = stat.rpartition(") ")[2].split()
        if len(fields) > 12 and fields[3] == str(sid):
            name = stat[stat.find("(") + 1:stat.rfind(")")]
            procs[entry] = (fields[0], int(fields[11]) + int(fields[12]), wchan, name)
    return procs


def group_snapshot(sid, tmp):
    """Taken at a timeout, before the KILL: each process of session sid as
    PID:state:CPU ticks at 2 samples 1 s apart:wchan:name, every path under tmp, and the 1-minute
    load, so the report can tell a spinning run (state R, ticks rising) from a blocked one."""
    first = group_sample(sid)
    time.sleep(1)
    second = group_sample(sid)
    procs = [f"{pid}:{s}:{first.get(pid, (0, '-'))[1]}->{t}:{w}:{n}" for pid, (s, t, w, n) in second.items()]
    try:
        files = sorted(str(x.relative_to(tmp)) for x in tmp.rglob("*"))
    except OSError as e:
        files = [f"unreadable: {e}"]
    return f"processes {sorted(procs)!r}, under TMPDIR {files!r}, load {load1()}"


class Tree:
    """A scratch tree holding a suite text, the stand-in python3, and the event log."""

    def __init__(self, text):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "tools").mkdir()
        (self.d / "bin").mkdir()
        (self.d / "tmp").mkdir()
        (self.d / "tools" / "run_all_checks.sh").write_text(text, encoding="utf-8")
        (self.d / "bin" / "python3").write_text(STANDIN_PYTHON, encoding="utf-8")
        (self.d / "bin" / "python3").chmod(0o755)
        (self.d / "events").write_text("", encoding="utf-8")

    def env(self, jobs, extra=None):
        env = dict(os.environ, PATH=f"{self.d / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                   STANDIN_EVENTS=str(self.d / "events"), STANDIN_DIR=str(self.d),
                   TMPDIR=str(self.d / "tmp"))
        env.pop("SECURECONFIG_SUITE_JOBS", None)
        # A caller's timing file is the caller's: these stand-in runs never add rows to it.
        env.pop("SECURECONFIG_SUITE_TIMES", None)
        if jobs is not None:
            env["SECURECONFIG_SUITE_JOBS"] = jobs
        env.update(extra or {})
        return env

    def start(self, args=(), jobs=None, extra=None):
        return subprocess.Popen(["bash", str(self.d / "tools" / "run_all_checks.sh"), *args],
                                cwd=self.d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, env=self.env(jobs, extra), start_new_session=True)

    def run(self, args=(), jobs=None, extra=None):
        """(exit, merged output) of one run. At RUN_BOUND_SECONDS times max(SCALE, 1) seconds the
        whole group is stopped, the exit is a TimedOut and the run is recorded in TIMED_OUT, so it
        fails."""
        bound = RUN_BOUND_SECONDS * max(SCALE, 1)
        t0 = time.monotonic()
        p = self.start(args, jobs, extra)
        try:
            out, _ = p.communicate(timeout=bound)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            try:
                snapshot = group_snapshot(p.pid, self.d / "tmp")
            except Exception as e:  # the KILL and the record below never depend on the snapshot
                snapshot = f"snapshot failed: {type(e).__name__}: {e}"
            finally:
                os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            rc = TimedOut(bound)
            TIMED_OUT.append(f"{CURRENT['case']}: a run {rc} (jobs={jobs!r}, args={args!r}); {snapshot}; "
                             f"output {out!r}")
        if DURATIONS:
            row = {"seconds": round(time.monotonic() - t0, 3),
                   "status": "timeout" if isinstance(rc, TimedOut) else rc, "case": CURRENT["case"],
                   "jobs": jobs, "args": list(args), "load1": load1()}
            try:
                with open(DURATIONS, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
            except OSError as e:
                DURATIONS_UNWRITTEN.append(f"{CURRENT['case']}: a durations row was not written: {e}")
        return rc, out

    def events(self):
        rows = []
        for line in (self.d / "events").read_text(encoding="utf-8").splitlines():
            t, kind, name = line.split()
            rows.append((float(t), kind, name))
        return sorted(rows)

    def when(self, kind, name):
        for t, k, n in self.events():
            if (k, n) == (kind, name):
                return t
        return None

    def leftovers(self):
        """Names of the recorded stand-in processes (section shells and their children) still running."""
        found = []
        for p in sorted(self.d.glob("*.pid")) + sorted(self.d.glob("*.child")):
            if alive(p):
                found.append(p.name)
        return found

    def close(self):
        launched = self.d / "launched.pid"
        if launched.exists():
            try:
                os.killpg(int(launched.read_text(encoding="utf-8")), signal.SIGKILL)
            except (OSError, ValueError):
                pass
        for p in sorted(self.d.glob("*.pid")) + sorted(self.d.glob("*.child")):
            pid = alive(p)
            if pid:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        shutil.rmtree(self.d, ignore_errors=True)


def alive(pid_file):
    """The PID recorded in pid_file when that process still runs and is not a zombie, else 0."""
    try:
        pid = int(pid_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return 0
    return 0 if stat.rpartition(") ")[2].startswith("Z") else pid


def wait_for(predicate, seconds):
    deadline = time.monotonic() + seconds * SCALE
    while not predicate() and time.monotonic() < deadline:
        time.sleep(0.05)
    return predicate()


def check(failures, label, ok, detail=""):
    if not ok:
        failures.append(f"{label}: {detail}")


def both(text, names=("a", "b"), args=(), jobs="4", extra=None):
    """Run one suite text serially (unset) and in parallel: ((rc, out), (rc, out), events by mode)."""
    results = []
    for j in (None, jobs):
        t = Tree(text)
        try:
            results.append((*t.run(args, j, extra), t.events()))
        finally:
            t.close()
    return results


def t1_order():
    failures = []
    names = ["a", "b", "c", "d"]
    text = synthetic([section("a", sleep="1.5"), *(section(n) for n in names[1:])], [], [])
    (src, sout, _), (prc, pout, _) = both(text)
    want = "".join(f"== {n} ==\nline from {n}\n" for n in names)
    check(failures, "T1 serial order", src == 0 and want in sout, repr(sout))
    check(failures, "T1 jobs=4 equals jobs unset byte for byte", (prc, pout) == (src, sout),
          f"{prc} {pout!r} vs {src} {sout!r}")
    return failures


def t2_concurrency():
    failures = []
    text = synthetic([section("a", sleep="0.8"), section("b", sleep="0.8"), section("c")], [], [])

    def overlap(events):
        spans = {}
        for t, kind, name in events:
            spans.setdefault(name, {})[kind] = t
        a, b = spans["a"], spans["b"]
        return a["start"] < b["end"] and b["start"] < a["end"]

    for jobs, want in ((None, False), ("1", False), ("4", True)):
        t = Tree(text)
        try:
            rc, out = t.run((), jobs)
            check(failures, f"T2 jobs={jobs} runs", rc == 0, repr(out))
            check(failures, f"T2 jobs={jobs} overlap is {want}", rc == 0 and overlap(t.events()) is want,
                  repr(t.events()))
        finally:
            t.close()
    return failures


def t3_status():
    failures = []
    names = ["s1", "s2", "s3", "s4"]
    plain = [section(n) for n in names]
    t = Tree(synthetic(plain, [], []))
    try:
        for jobs in (None, "4"):
            rc, out = t.run((), jobs)
            check(failures, f"T3 all pass, jobs={jobs}", rc == 0 and out.endswith("\nAll gates passed.\n")
                  and "FAIL" not in out, repr(out))
            rc, out = t.run(("--sections", "s2,s4"), jobs)
            check(failures, f"T3 selected pass, jobs={jobs}", rc == 0 and out.endswith(
                "All selected gates passed (s2,s4); the other sections did not run.\n")
                  and "Sections selected: s2,s4\n" in out, repr(out))
    finally:
        t.close()
    for i, bad_one in enumerate(names):
        text = synthetic([section(n, extra=f'bad "{n} failed"' if n == bad_one else "")
                          for n in names], [], [])
        (src, sout, _), (prc, pout, _) = both(text)
        check(failures, f"T3 {bad_one} failing", src == 1 and prc == 1 and sout == pout
              and sout.endswith("\nOne or more gates failed.\n") and f"  FAIL  {bad_one} failed" in pout,
              f"serial {src} {sout!r}, parallel {prc} {pout!r}")
        (src, sout, _), (prc, pout, _) = both(text, args=("--sections", f"{names[0]},{bad_one}"))
        check(failures, f"T3 --sections with {bad_one} failing", src == 1 and prc == 1 and sout == pout,
              f"serial {src} {sout!r}, parallel {prc} {pout!r}")
    return failures


def t4_preflight():
    failures = []
    text = synthetic([section("a"), section("b")], [], [])
    for jobs in (None, "4"):
        t = Tree(text)
        try:
            rc, out = t.run((), jobs, {"STANDIN_PREFLIGHT": "refuse"})
            started = t.events()
            check(failures, f"T4 preflight refusal, jobs={jobs}", rc == 2 and not started
                  and out == f"== gate parser preflight: this python3 has the pinned markdown-it-py ==\n{PREFLIGHT_REFUSED}\n",
                  f"{rc} {out!r} {started!r}")
        finally:
            t.close()
    return failures


def t5_refusals():
    failures = []
    text = synthetic([section("a"), section("b")], [], [])
    for value in ("0", "-1", "abc", "", "1.5", "65", "4\n", " 4", "01", "+2", "4 ", "999", "1e1"):
        for args in ((), ("--sections", "a")):
            t = Tree(text)
            try:
                rc, out = t.run(args, value)
                check(failures, f"T5 SECURECONFIG_SUITE_JOBS={value!r} {args}", rc == 2
                      and out.startswith("  FAIL  SECURECONFIG_SUITE_JOBS is '") and "== " not in out
                      and not t.events(), f"{rc} {out!r}")
            finally:
                t.close()
    for value in ("1", "2", "64"):
        t = Tree(text)
        try:
            rc, out = t.run((), value)
            check(failures, f"T5 SECURECONFIG_SUITE_JOBS={value} accepted", rc == 0
                  and out.endswith("All gates passed.\n"), f"{rc} {out!r}")
        finally:
            t.close()
    return failures


def t6_dependencies():
    failures = []
    base = [section("a"), section("llms-full", sleep="0.4"), section("plugin", sleep="0.8"),
            section("generated-committed"), section("z")]
    t = Tree(synthetic(base, ["generated-committed: llms-full plugin"], ["llms-full plugin"]))
    try:
        rc, out = t.run((), "4")
        start = t.when("start", "generated-committed")
        check(failures, "T6 generated-committed after llms-full and plugin", rc == 0
              and start is not None and start >= t.when("end", "llms-full")
              and start >= t.when("end", "plugin"), repr(t.events()))
    finally:
        t.close()
    # Without the exclusive line the edge alone still orders it: its needs end first.
    t = Tree(synthetic(base, ["generated-committed: llms-full plugin"], []))
    try:
        rc, out = t.run((), "4")
        start = t.when("start", "generated-committed")
        check(failures, "T6 the depends line alone orders it", rc == 0 and start is not None
              and start >= t.when("end", "llms-full") and start >= t.when("end", "plugin"),
              repr(t.events()))
    finally:
        t.close()
    refused = (
        ("an unknown need", ["a: nosuch"], [], "needs 'nosuch', which is not a section"),
        ("a malformed depends line", ["a z"], [], "is not 'NAME: NEED...'"),
        ("a cycle", ["a: z", "z: a"], [], "hold a cycle"),
        ("a self cycle", ["a: a"], [], "hold a cycle"),
        ("an unknown exclusive name", [], ["a nosuch"], "names 'nosuch', which is not a section"),
        ("a bad exclusive name", [], ["a B!"], "names ''"),
    )
    for label, depends, exclusive, text_needed in refused:
        t = Tree(synthetic(base, depends, exclusive))
        try:
            rc, out = t.run((), "4")
            check(failures, f"T6 {label} refused", rc == 2 and text_needed in out and "== " not in out
                  and not t.events(), f"{rc} {out!r}")
        finally:
            t.close()
    return failures


def t7_exclusive():
    failures = []
    secs = [section("p1", sleep="0.3"), section("p2", sleep="1.5"), section("p3", sleep="0.3"),
            section("x", sleep="0.6")]
    t = Tree(synthetic(secs, ["x: p1"], ["x"]))
    try:
        rc, out = t.run((), "2")
        ev = {(k, n): tm for tm, k, n in t.events()}
        check(failures, "T7 runs", rc == 0, repr(out))
        if rc == 0:
            check(failures, "T7 an exclusive section waits for every running section",
                  ev[("start", "x")] >= ev[("end", "p1")] and ev[("start", "x")] >= ev[("end", "p2")],
                  repr(t.events()))
            check(failures, "T7 nothing starts while it runs or while it is ready",
                  ev[("start", "p3")] >= ev[("end", "x")], repr(t.events()))
    finally:
        t.close()
    # With no dependency the exclusive section runs first and alone.
    secs = [section("p1", sleep="0.3"), section("p2", sleep="0.3"), section("x", sleep="0.6")]
    t = Tree(synthetic(secs, [], ["x"]))
    try:
        rc, out = t.run((), "4")
        ev = {(k, n): tm for tm, k, n in t.events()}
        check(failures, "T7 an exclusive section runs first, alone", rc == 0
              and ev[("end", "x")] <= ev[("start", "p1")] and ev[("end", "x")] <= ev[("start", "p2")],
              repr(t.events()))
        check(failures, "T7 and prints in the file's order", rc == 0 and out.index("== p1 ==")
              < out.index("== p2 ==") < out.index("== x =="), repr(out))
    finally:
        t.close()
    return failures


def t8_abort():
    failures = []
    # The run ends at s2 for exit 1 and for a signal death; s1 is slower and still prints first.
    for label, extra, want_rc in (("exit 1", "exit 1", 1), ("KILL", 'kill -KILL "$$"', -9),
                                  ("TERM", 'kill -TERM "$$"', -15)):
        secs = [section("s1", sleep="1.5"), section("s2", extra=extra),
                section("s3", extra='sleep 60 & printf "%s\\n" "$!" > "$STANDIN_DIR/s3.child"; wait'),
                section("s4")]
        results = []
        for jobs in (None, "4"):
            t = Tree(synthetic(secs, [], []))
            try:
                rc, out = t.run((), jobs)
                left = t.leftovers()
                results.append((rc, out))
                check(failures, f"T8 {label}, jobs={jobs}", rc == want_rc and "== s1 ==\nline from s1\n" in out
                      and "== s2 ==" in out and "== s3 ==" not in out and "== s4 ==" not in out
                      and "All gates passed" not in out and "One or more gates failed" not in out
                      and not left, f"{rc} {out!r} still running {left!r}")
            finally:
                t.close()
        # No bash "Killed" or "Terminated" job notice for the dead section: byte for byte as serial.
        check(failures, f"T8 {label}: the same output as serial", results[0][1] == results[1][1],
              f"{results[0][1]!r} vs {results[1][1]!r}")
    # Under --sections the serial run's parent shell exits with 128 plus the signal, and so does
    # this; the outputs differ only in the job notice the normaliser drops.
    for sig, want in (("TERM", 143), ("KILL", 137), ("HUP", 129)):
        secs = [section("s1"), section("s2", extra=f'kill -{sig} "$$"'), section("s3")]
        (src, sout, _), (prc, pout, _) = both(synthetic(secs, [], []), args=("--sections", "s1,s2,s3"))
        check(failures, f"T8 a section killed by {sig} under --sections", src == prc == want
              and normalise(sout) == normalise(pout) and "== s3 ==" not in pout,
              f"serial {src} {sout!r}, parallel {prc} {pout!r}")
    # A fatal shell error in a section (an unbound variable under set -u) ends a whole run with 1
    # and a --sections run with 127, the status of the sourced cut copy, in both modes. Only bash's
    # own diagnostic line differs (the header says how), so the rest is compared without it.
    secs = [section("s1"), section("s2", extra='echo "$no_such_variable_here"'), section("s3")]
    for args, want in (((), 1), (("--sections", "s1,s2,s3"), 127)):
        (src, sout, _), (prc, pout, _) = both(synthetic(secs, [], []), args=args)

        def rest(out):
            return [x for x in out.splitlines() if not x.endswith(": no_such_variable_here: unbound variable")]

        check(failures, f"T8 an unbound variable in a section, args {args}", src == prc == want
              and rest(sout) == rest(pout) and "== s3 ==" not in pout
              and "no_such_variable_here: unbound variable" in pout,
              f"serial {src} {sout!r}, parallel {prc} {pout!r}")
    return failures


def sleepers(n):
    return [section(f"s{i}", extra='sleep 60 & printf "%s\\n" "$!" > "$STANDIN_DIR/' + f's{i}.child"; wait')
            for i in range(1, n + 1)]


class SignalRunNotStarted(Exception):
    """signal_run's sections did not all record a child while the driver still ran, so the case's
    signal was not sent. The cleanup sent the driver a TERM if it still ran, then a KILL to its
    process group unless the driver ended and its output closed in time; the message names the
    signals sent, for the case's own failure line."""


def signal_run(text, sig, injected=None, wait_names=("s1", "s2", "s3"), late=(), extra_bin=None):
    """Run the parallel suite, send sig to the driver once every wait_names child runs (at once when
    injected), and return (exit, output, leftovers, temp entries left). The wait for those children
    is max(60 x SCALE, 2) seconds; when it ends with one missing and the driver still running, sig
    is not sent: a cleanup TERM goes to the driver if it still runs, then a KILL to its process
    group unless the driver ends and its output closes within max(60 x SCALE, 30) seconds, and
    SignalRunNotStarted is raised. With late, once the driver is gone, first wait up to
    max(3 x SCALE, 2) seconds for those files under the tree, which a section forked just before
    the signal writes when it is not stopped; launched.pid among them also counts every live
    process of that PID's process group as left over. extra_bin maps a name to the text of a
    stand-in command put first on PATH."""
    t = Tree(injected or text)
    for name, body in (extra_bin or {}).items():
        (t.d / "bin" / name).write_text(body, encoding="utf-8")
        (t.d / "bin" / name).chmod(0o755)
    try:
        p = t.start((), "4")
        if injected is None:
            # The wait for every child covers a driver's start-up, its stand-in preflight and the
            # launch of each section up to its sleep 60 &, so like T17's start-up wait it is
            # 60 x SCALE but never below 2 seconds (60 x SCALE alone is 0.6 seconds at SCALE 0.01).
            # It ends as soon as every child is recorded, so it lengthens no run. A signal sent
            # before the sections run would let a driver that leaves them running pass, so a wait
            # that runs out while the driver still runs fails the case on its own line instead.
            # The TERM sent then only cleans up, letting the driver stop what it started, and a KILL
            # to the driver's process group follows unless the driver ends and its output closes
            # within max(60 x SCALE, 30) seconds, the timeout of the communicate call below, not
            # start_wait. wait_for scales its seconds, hence the division.
            start_wait = max(60 * SCALE, 2)

            def not_recorded():
                return [n for n in wait_names if not (t.d / f"{n}.child").exists()]

            wait_for(lambda: not not_recorded() or p.poll() is not None, start_wait / SCALE)
            # One read of the .child files decides both whether the case fails and which sections
            # its message names, so a file written between two reads cannot leave the list empty.
            # One poll of the driver, taken after that read, is its only state the decision uses:
            # a driver seen running then was running during the read, so "while the driver ran"
            # holds even when it exits just after.
            missing = not_recorded()
            if missing and p.poll() is None:
                # terminate() sends nothing once the driver is reaped, hence "if it still ran".
                cleanup = "only a SIGTERM to the driver, if it still ran"
                p.terminate()
                try:
                    out, _ = p.communicate(timeout=max(60 * SCALE, 30))
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    cleanup = ("a SIGTERM to the driver, if it still ran, then a SIGKILL to its "
                               "process group")
                    out, _ = p.communicate()
                raise SignalRunNotStarted(
                    f"the children of {missing!r} were not all recorded within {start_wait:g} "
                    f"seconds while the driver ran, so {sig.name} was not sent as the case's "
                    f"signal, and the cleanup sent {cleanup}: {out!r}")
            if p.poll() is None:
                p.send_signal(sig)
        # The bound is 60 x SCALE but never below 30, so that it covers T9's failed fork. Measured
        # on bash 5.3.9, not read from its source, a fork failing with EAGAIN printed retries at
        # about 0, 1, 3 and 7 seconds and the driver ended with 254 at about 15 seconds, that is
        # sleeps of 1, 2, 4 and 8 seconds, unscaled; 15 and 1.2 seconds (SCALE 0.25, 0.02) did not.
        try:
            out, _ = p.communicate(timeout=max(60 * SCALE, 30))
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            return None, out, ["the driver"], []
        # The wait for the late files, which runs once the driver is gone, is 3 x SCALE but never
        # below 2 seconds, the floor of T17's start-up wait, since a section forked just before the
        # signal may still have its start-up to run (by inference, 0.03 seconds at SCALE 0.01 can
        # be shorter than a bash's start-up on a loaded host). It ends once every file exists.
        # wait_for scales its seconds, hence the division.
        if late:
            wait_for(lambda: all((t.d / n).exists() for n in late), max(3 * SCALE, 2) / SCALE)

        def left():
            found = t.leftovers()
            launched = t.d / "launched.pid"
            if launched.exists():
                try:
                    found += [f"group {launched.read_text(encoding='utf-8').strip()} member {pid}"
                              for pid in group_alive(int(launched.read_text(encoding="utf-8")))]
                except ValueError:
                    found.append("launched.pid unreadable")
            return found

        # What the group's sections left is given a moment to end after the driver is gone: 5 x
        # SCALE but never below 1 second (0.05 seconds at SCALE 0.01). The floor cannot hide a
        # failure: every caller's sections are sleepers, each running an unscaled sleep 60 and
        # waiting for it, so a section left running still runs long after this wait. The wait ends
        # once nothing is left, so the floor lengthens only a run that leaves something running,
        # such as the USR1 case's, whose sections run on by design, and by at most that second.
        # wait_for scales its seconds, hence the division.
        wait_for(lambda: not left(), max(5 * SCALE, 1) / SCALE)
        return p.returncode, out, left(), sorted(x.name for x in (t.d / "tmp").iterdir())
    finally:
        t.close()


def t9_signals():
    failures = []
    text = synthetic(sleepers(3), [], [])
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        try:
            rc, out, left, tmp = signal_run(text, sig)
        except SignalRunNotStarted as exc:
            failures.append(f"T9 {sig.name} to the driver: {exc}")
            continue
        check(failures, f"T9 {sig.name} to the driver", rc == -sig and not left and not tmp,
              f"exit {rc}, still running {left!r}, temp left {tmp!r}: {out!r}")
    # A TERM sent just before the record of a launch's PID is held and acted on once it is.
    # The driver itself writes the launched section's PID (its process group) to launched.pid, then
    # waits, bounded, until the section runs (its own .pid file exists), and only then sends the
    # TERM, still before the record of the PID. Without that wait a driver that does not hold the
    # signal removes its temp folder before the section's bash has opened its script, the section
    # ends by itself, and the broken hold goes unseen (6 of 10 runs of that mutant). Once the
    # driver is gone the case waits, bounded, for s1.pid and s1.child, and then judges what is left,
    # counting every live process of the launched group. The driver's wait for the section is
    # hold tries of an unscaled 0.01-second sleep, 1000 x SCALE but never below 200, so at least 2
    # seconds, like T17's start-up wait. Without the floor, 1000 x SCALE alone is 10 tries at
    # SCALE 0.01, about 0.1 seconds of sleeps. The floor is a precaution: by inference, a section's
    # start-up on a loaded host can outlast 0.1 seconds, and then the TERM would come before the
    # section runs. The wait ends once the section's .pid file exists, so the floor lengthens no
    # run whose section starts.
    line = "  par_pid[i]=$!\n"
    src = synthetic(sleepers(3), [], [])
    if src.count(line) != 1:
        failures.append(f"T9 the record of a section's PID, {line!r}, is not in the driver once")
    else:
        hold = max(200, int(1000 * SCALE))
        injected = src.replace(line, '  printf "%s\\n" "$!" > "$STANDIN_DIR/launched.pid"\n'
                                     f'  for _ in $(seq {hold}); do [ -e "$STANDIN_DIR/$name.pid" ] && break; '
                                     'sleep 0.01; done\n'
                                     f'  kill -TERM "$BASHPID"\n{line}')
        rc, out, left, tmp = signal_run(text, signal.SIGTERM, injected=injected,
                                        late=("launched.pid", "s1.pid", "s1.child"))
        check(failures, "T9 a TERM between a launch and the record of its PID", rc == -signal.SIGTERM
              and not left and not tmp, f"exit {rc}, still running {left!r}, temp left {tmp!r}: {out!r}")
        # Rows 3.103 and 3.113: the driver's own death, however it comes, leaves no temp folder.
        # A USR1, which the driver does not trap, just after a launch's PID is recorded (row 3.103's
        # window, where no EXIT trap was set), and a TERM once the folder exists and before the
        # driver's traps are set (row 3.113). The USR1 does not stop the sections, which run on in
        # their own process groups, so only the exit and the temp folder are judged; Tree.close
        # stops the sections.
        usr1 = src.replace(line, f'{line}  kill -USR1 "$BASHPID"\n')
        rc, out, left, tmp = signal_run(text, signal.SIGUSR1, injected=usr1)
        check(failures, "T9 a USR1 just after the record of a launch's PID", rc == -signal.SIGUSR1
              and not tmp, f"exit {rc}, temp left {tmp!r}: {out!r}")
    # A stand-in mktemp, first on PATH, makes the folder with the real one, prints its name and
    # sends a TERM to the driver's process group, so the TERM arrives once the folder exists and
    # before the driver can set its traps, wherever in the driver mktemp runs.
    rc, out, left, tmp = signal_run(text, None, injected=text, extra_bin={"mktemp": STANDIN_MKTEMP})
    check(failures, "T9 a TERM once the temp folder exists, before the driver's traps are set",
          rc == -signal.SIGTERM and not left and not tmp,
          f"exit {rc}, still running {left!r}, temp left {tmp!r}: {out!r}")
    return failures


# The fork probe's exits: its fork failed with EAGAIN, or its fork succeeded. Any other outcome,
# such as a traceback's exit 1 or a fork that failed with another errno, is neither.
FORK_FAILED = 10
FORK_SUCCEEDED = 11


def fork_probe():
    """(exit, stderr) of a process of this user that sets RLIMIT_NPROC to 1, as `ulimit -u 1`
    sets it, and forks: FORK_FAILED when that fork fails with EAGAIN, FORK_SUCCEEDED when it
    succeeds, as it does for root, which is not held to that limit, and anything else otherwise."""
    probe = ("import errno, os, resource\n"
             "resource.setrlimit(resource.RLIMIT_NPROC, (1, 1))\n"
             "try:\n    pid = os.fork()\nexcept OSError as error:\n"
             f"    if error.errno == errno.EAGAIN:\n        raise SystemExit({FORK_FAILED})\n"
             "    raise\n"
             "if pid == 0:\n    os._exit(0)\nos.waitpid(pid, 0)\n"
             f"raise SystemExit({FORK_SUCCEEDED})\n")
    p = subprocess.run([sys.executable, "-I", "-c", probe], stderr=subprocess.PIPE, text=True)
    return p.returncode, p.stderr


def t9_failed_fork(notes):
    """T9's failed fork of a launch, which needs a fork that ulimit -u 1 makes fail; where the
    probe's fork succeeds, as for root, the case is skipped and notes says why, and any other
    outcome of the probe is a failure (row 3.119)."""
    failures = []
    text = synthetic(sleepers(3), [], [])
    # A failed fork ends the driver with 254 (bash 5.3.9). ulimit -u 1 fails every fork of the
    # driver from the second launch on and changes no other process's limit; root is not held to it.
    fork = "  set -m\n"
    probe_rc, probe_err = fork_probe()
    if probe_rc == FORK_SUCCEEDED:
        notes.append("  SKIP  T9, a failed fork of a launch: a process with ulimit -u 1 still forks "
                     "here, as it does for root, so no failed fork can be made")
    elif probe_rc != FORK_FAILED:
        failures.append(f"T9 the fork probe ended with {probe_rc}, neither {FORK_FAILED} (its fork "
                        f"failed with EAGAIN) nor {FORK_SUCCEEDED} (its fork succeeded): "
                        f"{probe_err!r}")
    elif text.count(fork) != 1:
        failures.append(f"T9 the launch's {fork!r} is not in the driver once")
    else:
        failed = text.replace(fork, f'  [ "$i" -lt 1 ] || ulimit -u 1\n{fork}')
        rc, out, left, tmp = signal_run(text, None, injected=failed)
        check(failures, "T9 a failed fork of a launch", rc == 254 and "fork: Resource temporarily "
              "unavailable" in out and not tmp, f"exit {rc}, temp left {tmp!r}: {out!r}")
    return failures


def group_alive(pgid):
    """The PIDs of live (not zombie) processes in process group pgid."""
    found = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = stat.read_text(encoding="utf-8").rpartition(") ")[2].split()
        except OSError:
            continue
        if len(fields) > 2 and fields[2] == str(pgid) and not fields[0].startswith("Z"):
            found.append(stat.parent.name)
    return found


def t10_merged():
    failures = []
    mix = section("mix", extra="echo o1; echo e1 >&2; echo o2; echo e2 >&2; echo o3; echo e3 >&2")
    text = synthetic([mix, section("b")], [], [])
    (src, sout, _), (prc, pout, _) = both(text)
    check(failures, "T10 stdout and stderr keep their order", src == 0 and (prc, pout) == (src, sout)
          and "o1\ne1\no2\ne2\no3\ne3\n" in pout, f"{sout!r} vs {pout!r}")
    return failures


def t16_times():
    """SECURECONFIG_SUITE_TIMES: one row per section in parallel mode, none in serial mode, the
    output unchanged, and a caller's setting never reaches the stand-in runs."""
    failures = []
    names = ["a", "b", "c"]
    text = synthetic([section(n) for n in names], [], [])
    t = Tree(text)
    outer = t.d / "outer-times"
    saved = os.environ.get("SECURECONFIG_SUITE_TIMES")
    os.environ["SECURECONFIG_SUITE_TIMES"] = str(outer)
    try:
        check(failures, "T16 the harness's child environment drops a caller's SECURECONFIG_SUITE_TIMES",
              "SECURECONFIG_SUITE_TIMES" not in t.env("4"), "")
        rc, plain = t.run((), "4")
        check(failures, "T16 a caller's SECURECONFIG_SUITE_TIMES gets no row from a stand-in run",
              rc == 0 and not outer.exists(), f"{rc} {outer.read_text(encoding='utf-8') if outer.exists() else ''!r}")
    finally:
        if saved is None:
            os.environ.pop("SECURECONFIG_SUITE_TIMES", None)
        else:
            os.environ["SECURECONFIG_SUITE_TIMES"] = saved
    try:
        for jobs, label in ((None, "serial"), ("4", "parallel")):
            times = t.d / f"times-{label}"
            rc, out = t.run((), jobs, {"SECURECONFIG_SUITE_TIMES": str(times)})
            check(failures, f"T16 {label} output is unchanged by SECURECONFIG_SUITE_TIMES",
                  rc == 0 and out == plain, f"{rc} {out!r} vs {plain!r}")
            if jobs is None:
                check(failures, "T16 a serial run writes no row", not times.exists(), "")
                continue
            rows = times.read_text(encoding="utf-8").splitlines() if times.exists() else []
            good = [r.split() for r in rows]
            check(failures, "T16 a parallel run writes `<section> <start> <end> <status>` per section in "
                  "the file's order", [r[0] for r in good if len(r) == 4] == names
                  and all(len(r) == 4 and float(r[1]) <= float(r[2]) and r[3] == "0" for r in good),
                  repr(rows))
    finally:
        t.close()
    return failures


def t12_shape():
    failures = []
    text = SUITE.read_text(encoding="utf-8")
    lines = text.split("\n")
    first = next(i for i, line in enumerate(lines) if line.startswith("# section: "))
    marks = [i for i, line in enumerate(lines) if line == "# preflight"]
    check(failures, "T12 one `# preflight` line, before the first section and right above the "
          "preflight heading", len(marks) == 1 and marks[0] < first
          and lines[marks[0] + 1].startswith('echo "== gate parser preflight'), repr(marks))
    zeros = [i for i, line in enumerate(lines) if line == "fail=0"]
    check(failures, "T12 one `fail=0` line, before the preflight", len(zeros) == 1 and marks
          and zeros[0] < marks[0], repr(zeros))
    sections = re.findall(r"^# section: ([a-z0-9-]+)$", text, re.M)
    for line in re.findall(r"^# exclusive:.*$", text, re.M):
        m = re.fullmatch(r"# exclusive: ([a-z0-9-]+(?: [a-z0-9-]+)*)", line)
        check(failures, f"T12 {line!r} is `# exclusive: NAME...` naming sections",
              m is not None and all(n in sections for n in m[1].split()), "")
    # A driver whose markers are gone must refuse, never run without its preflight.
    for label, drop in (("no `# preflight` line", "# preflight\n"), ("no `fail=0` line", "\nfail=0\n")):
        src = synthetic([section("a")], [], [])
        if drop not in src:
            failures.append(f"T12 {label}: the text to drop, {drop!r}, is not in the suite")
            continue
        t = Tree(src.replace(drop, "\n" if drop.startswith("\n") else "", 1))
        try:
            rc, out = t.run((), "4")
            check(failures, f"T12 a driver with {label} refuses", rc == 2 and "no gate ran" in out
                  and PREFLIGHT_OK not in out and not t.events(), f"{rc} {out!r}")
        finally:
            t.close()
    return failures


def t13_select_gates():
    failures = []
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import select_gates
    finally:
        sys.path.pop(0)
    depends = select_gates.suite_depends(SUITE.read_text(encoding="utf-8"))
    check(failures, "T13 select_gates reads the `# depends:` line and not `# exclusive:`",
          depends == {"generated-committed": ["llms-full", "plugin", "instructions"]}
          or depends == {"generated-committed": ("llms-full", "plugin", "instructions")},
          repr(depends))
    return failures


def t11_normaliser():
    """The line classes DIFFERENTIAL_NORMALISE leaves out, and nothing else, on recorded lines."""
    failures = []
    scan = ("  ok    credential scan: 315 cases; 0 skips; {t}s; {{'CHECK': 19, 'FOUND': 164}}; "
            "sampling reads: {c} cmdline, 5 environ, 1 denied")
    same = (normalise(scan.format(t="36.30", c="50948")) == normalise(scan.format(t="35.57", c="1"))
            and "36.30" not in normalise(scan.format(t="36.30", c="50948"))
            and "'FOUND': 164" in normalise(scan.format(t="36.30", c="50948")))
    check(failures, "T11 the scanner's elapsed time and sampling counts are left out, its case counts "
          "are not", same, normalise(scan.format(t="36.30", c="50948")))
    check(failures, "T11 unittest's elapsed time is left out and its test count is not",
          normalise("Ran 118 tests in 288.973s") == normalise("Ran 118 tests in 279.186s")
          and normalise("Ran 118 tests in 288.973s") != normalise("Ran 117 tests in 288.973s"),
          normalise("Ran 118 tests in 288.973s"))
    command = "bash -c '. /dev/fd/3' \"$PWD/tools/run_all_checks.sh\" 3<<< \"$script\""
    # TERM, KILL, HUP and ABRT are the forms bash 5 printed for the serial --sections run in the
    # stand-in harness, with the line number since updated from 466 to 485; IO and RTMIN were
    # written by hand from bash's "I/O possible" and "Real-time signal N" descriptions, padded to
    # 27 columns as bash 5.3.9 padded them in the #1312 review. The 4-digit KILL and HUP PIDs,
    # each after two spaces, are from the suite log that row 3.88 quotes.
    notices = (
        ("TERM", f"Terminated                 {command}"),
        ("KILL", f"/var/tmp/tmpfoankz4g/tools/run_all_checks.sh: line 485: 1546593 Killed                     {command}"),
        ("HUP", f"/var/tmp/tmpr4bf6bbz/tools/run_all_checks.sh: line 485: 1547209 Hangup                     {command}"),
        ("KILL with a 4-digit PID", f"/var/tmp/tmpfoankz4g/tools/run_all_checks.sh: line 485:  7200 Killed                     {command}"),
        ("HUP with a 4-digit PID", f"/var/tmp/tmpr4bf6bbz/tools/run_all_checks.sh: line 485:  7439 Hangup                     {command}"),
        ("ABRT", f"/var/tmp/tmp75kjtsgn/tools/run_all_checks.sh: line 485: 1548285 Aborted                    (core dumped) {command}"),
        ("IO", f"/var/tmp/tmpq3x9d1aa/tools/run_all_checks.sh: line 485: 1549001 I/O possible               {command}"),
        ("RTMIN", f"/var/tmp/tmpq3x9d1bb/tools/run_all_checks.sh: line 485: 1549102 Real-time signal 3         {command}"),
    )
    for sig, notice in notices:
        check(failures, f"T11 the serial job notice for a cut copy killed by {sig} is dropped",
              normalise(f"== a ==\n{notice}\n== b ==") == "== a ==\n== b ==", normalise(notice))
        padded = re.match(r"^(?:\S.*: line [0-9]+: +[0-9]+ )?(.*?)(?:\(core dumped\) )?" + re.escape(command) + "$",
                          notice)
        check(failures, f"T11 the {sig} sample pads its description to 27 columns",
              padded is not None and len(padded.group(1)) == 27, padded and padded.group(1))
    for line in ("  ok    commit 4d110e793449: x", "  FAIL  walker failed", "Ran 118 tests",
                 "Terminated by the user", "  ok    credential scan: 315 cases",
                 f"Terminated                 {command} extra",
                 f"  FAIL  Killed {command}", f"FAIL Something {command}", f"Killed {command}",
                 "/dev/fd/3: line 552: no_such_variable_here: unbound variable"):
        check(failures, f"T11 {line!r} is compared as is", normalise(line) == line, normalise(line))
    return failures


# T17's job-control shell. It runs in a session of its own with the pseudo-terminal as its
# controlling terminal, starts the driver in a process group of its own, gives that group the
# terminal, and reports on the pipe named by its second argument: "pid N", "stopped SIG",
# "continued" and "exit N" (the negative signal number for a death by a signal). On a stop it takes
# the terminal back and waits for a line on the pipe named by its first argument: "fg" gives the
# group the terminal again and sends it SIGCONT, as an interactive shell's fg does. Once the driver
# has ended it holds the session until that pipe gives it a line or closes, so that its exit cannot
# hang up what the driver left in the foreground before the case has looked.
JOBCTL = r"""
import fcntl, os, signal, sys, termios
ctl = os.fdopen(int(sys.argv[1]), "r")
rep = int(sys.argv[2])
argv = sys.argv[3:]
def say(text):
    os.write(rep, (text + "\n").encode())
fcntl.ioctl(0, termios.TIOCSCTTY, 0)
held = (signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGTTIN, signal.SIGTTOU)
for sig in held:
    signal.signal(sig, signal.SIG_IGN)
pid = os.fork()
if pid == 0:
    os.setpgid(0, 0)
    os.tcsetpgrp(0, os.getpgrp())
    for sig in held:
        signal.signal(sig, signal.SIG_DFL)
    os.close(rep)
    ctl.close()
    os.execvp(argv[0], argv)
try:
    os.setpgid(pid, pid)
except OSError:
    pass
os.tcsetpgrp(0, pid)
say(f"pid {pid}")
while True:
    _, status = os.waitpid(pid, os.WUNTRACED)
    if os.WIFSTOPPED(status):
        os.tcsetpgrp(0, os.getpgrp())
        say(f"stopped {os.WSTOPSIG(status)}")
        if ctl.readline().strip() != "fg":
            sys.exit(0)
        os.tcsetpgrp(0, pid)
        os.killpg(pid, signal.SIGCONT)
        say("continued")
        continue
    say(f"exit {os.waitstatus_to_exitcode(status)}")
    break
ctl.readline()
"""


class Terminal:
    """One run of a tree's driver under a pseudo-terminal, started by JOBCTL. out is every byte the
    terminal printed so far, and reports the lines JOBCTL wrote."""

    def __init__(self, tree, args, tostop=False):
        self.out = b""
        self.reports = []
        self.tree = tree
        # Every fd is opened inside the try, so a failure at any step, from openpty() on, closes
        # each fd already opened: no Terminal exists for the caller to close.
        opened = []
        try:
            self.master, slave = pty.openpty()
            opened += [self.master, slave]
            ctl_r, self.ctl = os.pipe()
            opened += [ctl_r, self.ctl]
            self.rep, rep_w = os.pipe()
            opened += [self.rep, rep_w]
            attrs = termios.tcgetattr(slave)
            attrs[3] = (attrs[3] | termios.TOSTOP) if tostop else (attrs[3] & ~termios.TOSTOP)
            termios.tcsetattr(slave, termios.TCSANOW, attrs)
            self.tostop = bool(termios.tcgetattr(self.master)[3] & termios.TOSTOP)
            self.p = subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", JOBCTL, str(ctl_r), str(rep_w), "bash",
                 str(tree.d / "tools" / "run_all_checks.sh"), *args],
                stdin=slave, stdout=slave, stderr=slave, cwd=tree.d, env=tree.env(None),
                start_new_session=True, pass_fds=(ctl_r, rep_w))
        except BaseException:
            for fd in opened:
                os.close(fd)
            raise
        # JOBCTL holds its own copies of the slave, ctl_r and rep_w.
        for fd in (slave, ctl_r, rep_w):
            os.close(fd)
        self.open = [self.master, self.rep]

    def pump(self, predicate, seconds):
        """Read the terminal and the reports until predicate() holds or seconds (scaled) pass."""
        deadline = time.monotonic() + seconds * SCALE
        while not predicate() and time.monotonic() < deadline and self.open:
            ready, _, _ = select.select(self.open, [], [], 0.05)
            for fd in ready:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    data = b""
                if not data:
                    self.open.remove(fd)
                elif fd == self.master:
                    self.out += data
                else:
                    self.reports += data.decode("ascii").splitlines()
        return predicate()

    def report(self, prefix):
        """The value of the first report starting with prefix, or None."""
        for line in self.reports:
            if line.startswith(prefix + " "):
                return line[len(prefix) + 1:]
        return None

    def ended(self):
        return self.report("exit") is not None

    def send(self, command):
        try:
            os.write(self.ctl, command.encode("ascii") + b"\n")
        except OSError:
            pass

    def observed(self):
        """What was seen of the run, for a case whose gate never started: how the driver stopped or
        ended by JOBCTL's reports, whether the section's shell recorded its PID, and each stopped
        process of the run, with whether its process group had the terminal."""
        seen = []
        stop, end = self.report("stopped"), self.report("exit")
        if stop is not None:
            seen.append(f"the driver stopped by {signal.Signals(int(stop)).name}")
        if end is not None:
            seen.append(f"the driver ended with exit {end}")
        if stop is None and end is None:
            seen.append("the driver neither stopped nor ended")
        section = alive(self.tree.d / "g.pid")
        if not (self.tree.d / "g.pid").exists():
            seen.append("the section's shell recorded no PID")
        elif not section:
            seen.append("the section's shell had ended")
        try:
            foreground = os.tcgetpgrp(self.master)
        except OSError:
            foreground = None
        held = [(pid, pgrp, name) for pid, pgrp, state, name in session_processes(self.p.pid)
                if state == "T" and pid != self.p.pid]
        for pid, pgrp, name in held:
            who = "the section's shell" if pid == section else name
            where = "the" if pgrp == foreground else "not the"
            seen.append(f"{who} (PID {pid}) was stopped in process group {pgrp}, {where} "
                        "terminal's foreground group")
        if not held and stop is None and end is None:
            seen.append("no process of the run was stopped")
        return "; ".join(seen)

    def kill_run(self):
        """SIGKILL the driver's process group once JOBCTL has reported its PID, the process group
        of every process in JOBCTL's session (which holds the driver before that report and a
        section that moved to a group of its own), and the group of each running process that a
        pid file of the tree records when that process is in JOBCTL's session; never JOBCTL's own
        group or this test's."""
        groups = {pgrp for _, pgrp, _, _ in session_processes(self.p.pid)}
        pid = self.report("pid")
        if pid:
            groups.add(int(pid))
        # A recorded process that has ended could have its PID reused by an unrelated process, so
        # its group is taken only when one read of its stat gives JOBCTL's session as its session.
        # This test has not reaped JOBCTL yet, and Linux reuses no PID that a process, even a
        # zombie, still has as its PID, group or session, so no other session can have that ID.
        for pid_file in sorted(self.tree.d.glob("*.pid")) + sorted(self.tree.d.glob("*.child")):
            recorded = alive(pid_file)
            if recorded:
                try:
                    stat = Path(f"/proc/{recorded}/stat").read_text(encoding="utf-8",
                                                                    errors="replace")
                except OSError:
                    continue
                fields = stat.rpartition(") ")[2].split()
                if len(fields) > 3 and fields[3] == str(self.p.pid):
                    groups.add(int(fields[2]))
        for group in groups - {self.p.pid, os.getpgrp()}:
            if group > 1:
                try:
                    os.killpg(group, signal.SIGKILL)
                except OSError:
                    pass

    def close(self):
        """End the run and everything it started, whether or not JOBCTL reported the driver's PID,
        so that no process group is left for the kernel to clean up, then close the pipes and the
        terminal. It takes about 5 seconds at most. Its timed waits end at a deadline 5 seconds
        after it starts; past that deadline it finishes the step it is in, which may be a pause of
        0.05 seconds or, once it has sent JOBCTL SIGKILL, a wait with no time limit for JOBCTL to
        end, then makes at most one more pass over JOBCTL's session, killing what it finds."""
        deadline = time.monotonic() + 5
        self.kill_run()
        self.send("quit")
        os.close(self.ctl)
        try:
            self.p.wait(timeout=max(deadline - time.monotonic(), 0))
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        # JOBCTL has ended. Whatever is still in its session, such as a child it forked and had
        # not yet moved to the driver's group, is killed until nothing is left or the 5 seconds
        # have passed.
        while True:
            left = session_processes(self.p.pid)
            for pid, _, _, _ in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            if not left or time.monotonic() >= deadline:
                break
            time.sleep(0.05)
        for fd in (self.master, self.rep):
            os.close(fd)


def session_processes(sid):
    """(PID, process group, state, name) of each process in session sid that is not a zombie."""
    found = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            stat = Path(f"/proc/{entry}/stat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        name = stat[stat.find("(") + 1:stat.rfind(")")]
        fields = stat.rpartition(") ")[2].split()
        if len(fields) > 3 and fields[3] == str(sid) and fields[0] != "Z":
            found.append((int(entry), int(fields[2]), fields[0], name))
    return found


def terminal_text(text):
    """text as the terminal prints it, with a CR before each LF (the ONLCR output mode)."""
    return text.replace("\n", "\r\n").encode("ascii")


def stopped(pid_file):
    """Whether the process recorded in pid_file is stopped (state T)."""
    pid = alive(pid_file)
    if not pid:
        return False
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(") ")[2].startswith("T")
    except OSError:
        return False


# The gate of T17's section: a foreground child shell that records its PID, sleeps, writes a line
# to the terminal and then a file. A late file means it ran to its end.
TERMINAL_GATE = ("bash -c 'printf \"%s\\n\" \"$$\" > \"$STANDIN_DIR/gate.pid\"; sleep {sleep}; "
                 "echo \"gate wrote this\"; : > \"$STANDIN_DIR/gate.late\"'")
TERMINAL_WHOLE_HEAD = ("== gate parser preflight: this python3 has the pinned markdown-it-py ==\n"
                       f"{PREFLIGHT_OK}\n== g ==\n")
TERMINAL_HEAD = "Sections selected: g\n" + TERMINAL_WHOLE_HEAD
TERMINAL_TAIL = ("gate wrote this\nline from g\n\n"
                 "All selected gates passed (g); the other sections did not run.\n")


def t17_terminal(notes):
    """The serial run on a pseudo-terminal, in 7 cases. Under --sections g, of a tree with one
    section g: Ctrl-C, a TERM sent only to the driver's PID, Ctrl-Z then fg, and `stty tostop`
    with a section whose gate writes to the terminal. In a whole run: a TERM sent only to the
    driver's PID, in the same one-section tree, and a KILL and a USR1 sent only to the driver's
    PID while g's gate sleeps, in a tree of sections g and h. Without a pseudo-terminal the group
    is skipped and notes says why."""
    failures = []
    try:
        for fd in pty.openpty():
            os.close(fd)
    except OSError as exc:
        notes.append(f"  SKIP  T17, the serial run on a pseudo-terminal: no pseudo-terminal "
                     f"is available ({exc})")
        return failures

    # The wait for the run to start, until the section's shell and its gate have both recorded a
    # running PID, is 5 x SCALE but never below 2 seconds, so that it covers a driver's start-up
    # (JOBCTL, bash, the driver and the section's shell) with margin: 0.05 seconds at SCALE 0.01
    # did not. It ends as soon as both are recorded, before the gate's sleep has run for more than
    # a select, so it lengthens no gate sleep and gives a gate no time to end before the signal.
    # The wait before a KILL or a USR1 for the output head the driver printed before the section
    # started, start_output, is SCALE but never below 0.5 seconds, under that case's 1-second
    # floor on its gate's sleep, so a head that never comes still leaves the gate running.
    start_bound = max(5 * SCALE, 2)
    start_output = max(SCALE, 0.5)
    # The time limits of a case's waits add up to at most max(27 x SCALE + 5, 14 x SCALE + 13,
    # 9 x SCALE + 15, 6 x SCALE + 16) seconds, 32 at SCALE 1, where SCALE is
    # SECURECONFIG_TEST_LOAD_SCALE. A KILL or a USR1 to the driver's PID gives 27 x SCALE + 5 from
    # SCALE 0.5 (start_bound, start_output, 5 for the end, 15 for what is left and 1 for late
    # output, each scaled, and 5 for Terminal.close). Below SCALE 1, Ctrl-Z then fg gives
    # 14 x SCALE + 13 from SCALE 0.4, 9 x SCALE + 15 from SCALE 1/3 and 6 x SCALE + 16 below it
    # (start_bound, then 5 for the stop, 3 for the stopped processes, floored at 1 second, and 1
    # for the output, each scaled, 8 for the end, end_bound's floor, and 5 for Terminal.close). The
    # KILL and USR1 sum is the largest above SCALE 8/13 and Ctrl-Z's below it. Below SCALE 0.5 the
    # floors of start_output (0.5 seconds) and gone_bound (2 seconds) make the KILL and USR1 sum
    # 26 x SCALE + 5.5 from SCALE 0.4, 21 x SCALE + 7.5 from SCALE 2/15 and 6 x SCALE + 9.5 below
    # it, each under Ctrl-Z's; the other floors, stop_bound's and the stty tostop case's
    # end_bound's, give their cases less. A wait can run a little past its limit, which is checked
    # between steps, and Terminal.close's wait for JOBCTL after a SIGKILL has no limit.
    def run(label, sleep, act, tostop=False, args=("--sections", "g"), more=()):
        """Start the run, wait for the section's shell and its gate, then act(term, tree); every
        case ends its run. more holds sections after g."""
        tree = Tree(synthetic([section("g", extra=TERMINAL_GATE.format(sleep=sleep)), *more]))
        term = None
        try:
            term = Terminal(tree, args, tostop)
            # pump scales its seconds, hence the division.
            if term.pump(lambda: alive(tree.d / "g.pid") and alive(tree.d / "gate.pid"),
                         start_bound / SCALE):
                act(term, tree)
            else:
                failures.append(f"T17 {label}: the section's shell and its gate did not both record "
                                f"a running PID in {start_bound:g} seconds; "
                                f"{term.observed()}; TOSTOP set {term.tostop}, reports "
                                f"{term.reports!r}, output {term.out!r}")
        finally:
            if term is not None:
                term.close()
            tree.close()

    def settled(term, want, seconds=SCALE):
        """Whether the terminal printed exactly want, once it printed as many bytes within seconds
        (unscaled), since an echo can reach the terminal's reader after the report it caused."""
        term.pump(lambda: len(term.out) >= len(want), seconds / SCALE)
        return term.out == want

    # The bound, in seconds, within which the Ctrl-C and TERM cases judge, and their gate's sleep.
    # The bound is 10 x SCALE but never below 6, so that it covers the supervisor's unscaled wait
    # of up to 5 seconds for what it stopped; the sleep exceeds it by 2 x SCALE but never by less
    # than 1, well above pump's 0.05-second select, so that a gate that survives still runs then.
    stop_bound = max(10 * SCALE, 6)
    stop_sleep = stop_bound + max(2 * SCALE, 1)
    # The Ctrl-Z and stty tostop cases' gates sleep for fixed, unscaled times, fg_sleep and
    # tostop_sleep. Each case waits for the run's end 8 x SCALE seconds but never less than its
    # gate's sleep plus 6, so that the wait covers that sleep at any SCALE (0.16 seconds at SCALE
    # 0.02 did not); at SCALE 1 the waits are 8 seconds, as before.
    fg_sleep, tostop_sleep = 2, 0.5

    def end_bound(sleep):
        return max(8 * SCALE, sleep + 6)

    def ctrl_c(term, tree):
        os.write(term.master, b"\x03")
        # The supervisor ends the driver only after its child and, for up to 5 seconds, every
        # process it stopped have ended, so the exit report can come well after the gate and the
        # section's shell are gone. Keep reading the reports until both hold, within stop_bound,
        # and judge both at the same moment. A recorded process that outlives the signal but ends
        # without a trace inside that window would pass; the cases are sound only because the
        # gate's sleep, stop_sleep, is longer than stop_bound, so a surviving gate is still
        # running, and recorded, when they judge. pump scales its seconds, hence the division.
        term.pump(lambda: term.ended() and not tree.leftovers(), stop_bound / SCALE)
        gone = not tree.leftovers()
        check(failures, "T17 Ctrl-C ends the run by INT, with the gate and the section's shell gone, "
              "and the terminal shows ^C after the section's heading",
              term.reports[1:] == ["exit -2"] and gone and not (tree.d / "gate.late").exists()
              and settled(term, terminal_text(TERMINAL_HEAD) + b"^C"),
              f"reports {term.reports!r}, still running {tree.leftovers()!r}, output {term.out!r}")

    def term_to_driver(head, shape):
        """A TERM sent only to the driver's PID, judged against the output head of the run."""
        def act(term, tree):
            os.kill(int(term.report("pid")), signal.SIGTERM)
            # As in ctrl_c, the exit report can come well after the section's shell and its gate
            # are gone. Keep reading the reports until both hold, within stop_bound, shorter than
            # the gate's sleep, and judge both at the same moment.
            term.pump(lambda: term.ended() and not tree.leftovers(), stop_bound / SCALE)
            gone = not tree.leftovers()
            reports = list(term.reports)
            check(failures, f"T17 a TERM to the driver's PID {shape} ends it by TERM, with nothing "
                  "printed after the section's heading", reports[1:] == ["exit -15"]
                  and settled(term, terminal_text(head)),
                  f"reports {reports!r}, still running {tree.leftovers()!r}, output {term.out!r}")
            check(failures, f"T17 a TERM to the driver's PID {shape} stops the section's shell and "
                  f"its gate within {stop_bound:g} seconds, and the gate writes nothing late "
                  "(row 3.49)", gone and not (tree.d / "gate.late").exists(),
                  f"reports {reports!r}, still running {tree.leftovers()!r}, the gate wrote late "
                  f"{(tree.d / 'gate.late').exists()}, output {term.out!r}")
        return act

    def untrapped_to_driver(sig):
        """sig, which the driver cannot trap (KILL) or does not trap (USR1), sent only to the
        driver's PID in a whole run of sections g and h while g's gate runs."""
        def act(term, tree):
            pid = int(term.report("pid"))
            head = terminal_text(TERMINAL_WHOLE_HEAD)
            # The head was printed before the gate started; start_output is its floored wait.
            settled(term, head, start_output)
            os.kill(pid, sig)
            term.pump(term.ended, 5)
            at_exit = term.out
            # The supervisor's watcher (sup_watcher in tools/run_all_checks.sh) acts only once it
            # reads the end of its input, when the driver has ended. It then freezes the driver's
            # child (as read from the script, a second run of the driver) and each process under
            # it, such as the section's shell, the gate and the gate's sleep, with sup_freeze,
            # which waits until each one has stopped, up to 100 polls each; each poll that finds
            # the process neither stopped nor gone is followed by an external sleep 0.01. It sends
            # TERM and CONT, then polls what it stopped up to 100 times; each poll that finds one
            # still running is followed by an unscaled sleep 0.1, and it exits once a poll finds
            # none running. The script enables no sleep builtin, so each poll that sleeps forks an
            # external sleep process, and 100 polls that each find one running take at least 10
            # seconds. If any still runs after the 100th poll, it freezes each one still running
            # with sup_freeze again, sends KILL to each process it has recorded that still runs,
            # and exits. By inference from the script, the watcher, a coprocess, is in the driver's
            # process group, so this wait, which also counts that group, covers the watcher's own
            # exit too. The wait is 15 x SCALE but never below 2 seconds, the floor of the start-up
            # waits, for that chain of forks on a loaded host (below SCALE 2/15, 15 x SCALE alone
            # is shorter). It ends once nothing is left, so the floor lengthens no passing run.
            # Below SCALE 2/3 this wait is shorter than the watcher's 10 seconds of polls. At SCALE 1
            # it leaves 5 seconds for all the rest of the chain's work that falls in this wait: the
            # sup_freeze polls before the TERM and, when any process outlasts the 100th poll, again
            # before the KILL, the /proc reads of every poll, the fork of each external sleep, the
            # KILL step, and the exit of each process it signals and of the watcher itself. So a
            # run that needs most of the polls can fail the case; it then fails loudly rather than
            # hiding a failure, and this wait does not cover that path. wait_for scales its
            # seconds, hence the division.
            gone_bound = max(15 * SCALE, 2)
            gone = wait_for(lambda: not tree.leftovers() and not group_alive(pid), gone_bound / SCALE)
            term.pump(lambda: False, 1)
            check(failures, f"T17 a {sig.name} to the driver's PID in a whole run ends it by "
                  f"{sig.name}, and no section output appears after the exit: within "
                  f"{gone_bound:g} seconds the section's shell, its gate and the rest of the "
                  "driver's process group are gone, the gate wrote nothing late and section h "
                  "never started (M1 of #1377's QA)",
                  term.reports[1:] == [f"exit {-sig}"] and at_exit == head and term.out == at_exit
                  and gone and not (tree.d / "gate.late").exists() and not (tree.d / "h.pid").exists(),
                  f"reports {term.reports!r}, output at the exit {at_exit!r}, output now "
                  f"{term.out!r}, still running {tree.leftovers()!r}, group {group_alive(pid)!r}, "
                  f"the gate wrote late {(tree.d / 'gate.late').exists()}")
        return act

    def ctrl_z(term, tree):
        os.write(term.master, b"\x1a")
        term.pump(lambda: term.report("stopped") is not None or term.ended(), 5)
        # The wait for the section's shell and its gate to be stopped is 3 x SCALE but never below
        # 1 second (0.03 seconds at SCALE 0.01). The floor cannot hide a failure: the wait passes
        # only once both are seen stopped at the same poll, a process that is never stopped is
        # never seen stopped however long the wait, and the check also needs the stopped report
        # read before it. It ends once both are stopped, so it lengthens no passing run. wait_for
        # scales its seconds, hence the division.
        all_stopped = wait_for(lambda: stopped(tree.d / "g.pid") and stopped(tree.d / "gate.pid"),
                               max(3 * SCALE, 1) / SCALE)
        check(failures, "T17 Ctrl-Z stops the driver by TSTP, and the section's shell and its gate "
              "with it", term.reports[1:] == [f"stopped {int(signal.SIGTSTP)}"] and all_stopped,
              f"reports {term.reports!r}, output {term.out!r}")
        term.send("fg")
        # pump scales its seconds, hence the division.
        term.pump(term.ended, end_bound(fg_sleep) / SCALE)
        check(failures, "T17 after Ctrl-Z, fg resumes the run, which ends with 0 and its whole output",
              term.reports[1:] == [f"stopped {int(signal.SIGTSTP)}", "continued", "exit 0"]
              and (tree.d / "gate.late").exists()
              and settled(term, terminal_text(TERMINAL_HEAD) + b"^Z" + terminal_text(TERMINAL_TAIL)),
              f"reports {term.reports!r}, output {term.out!r}")

    def tostop(term, tree):
        term.pump(term.ended, end_bound(tostop_sleep) / SCALE)
        check(failures, "T17 under `stty tostop` the section and its gate write to the terminal, and "
              "the run ends with 0 and no stop", term.tostop and term.reports[1:] == ["exit 0"]
              and (tree.d / "gate.late").exists()
              and settled(term, terminal_text(TERMINAL_HEAD + TERMINAL_TAIL)),
              f"TOSTOP set {term.tostop}, reports {term.reports!r}, output {term.out!r}")

    run("Ctrl-C", stop_sleep, ctrl_c)
    # The gate's sleep, stop_sleep, is longer than the bound, stop_bound, within which the TERM
    # cases judge, so that a gate that survives is still running when they judge.
    run("TERM to the driver's PID", stop_sleep, term_to_driver(TERMINAL_HEAD, "under --sections"))
    run("TERM to the driver's PID in a whole run", stop_sleep,
        term_to_driver(TERMINAL_WHOLE_HEAD, "in a whole run"), args=())
    # The gate sleeps for 4 seconds, scaled, but never below 1 second. As with stop_sleep, the
    # floor keeps the sleep above the waits that can pass before the signal is sent once the gate
    # records its PID, pump's unscaled 0.05-second selects and at most start_output, SCALE but
    # never below 0.5 (4 x SCALE alone is shorter at small SCALE), so the gate cannot end first and
    # write gate.late. start_bound ends when the gate records its PID, before its sleep, so that
    # floor lengthens no sleep. A gate process that survives the driver's death fails the case at
    # any SCALE: still running when the wait for nothing left ends, it is left over; ended before
    # then, it has printed its line and written gate.late, each of which fails it. Which of the
    # two happens also depends on the time before that wait starts (the head, the signal and the
    # exit report), so no exact SCALE separates them. That covers the gate process, not its
    # children: a gate's sleep left running after the gate itself was stopped writes nothing and
    # ends by itself within max(4 x SCALE, 1) seconds of its start, so at any SCALE it ends before
    # the wait for nothing left, max(15 x SCALE, 2) seconds, runs out, and the case passes.
    for sig in (signal.SIGKILL, signal.SIGUSR1):
        run(f"{sig.name} to the driver's PID in a whole run", max(4 * SCALE, 1),
            untrapped_to_driver(sig), args=(), more=(section("h"),))
    run("Ctrl-Z then fg", fg_sleep, ctrl_z)
    run("stty tostop", tostop_sleep, tostop, tostop=True)
    if not failures:
        notes.append("  ok    T17, 7 cases of the serial run on a pseudo-terminal (under --sections "
                     "Ctrl-C, a TERM to the driver's PID, Ctrl-Z then fg and stty tostop, and in a "
                     "whole run a TERM, a KILL and a USR1 to the driver's PID), each signal to the "
                     "driver's PID stopping the section's shell and its gate (row 3.49)")
    return failures


def contents(folder):
    """Each entry of folder by name, with its bytes when it is a regular file and None otherwise;
    None when folder is not a folder."""
    if not folder.is_dir() or folder.is_symlink():
        return None
    return {x.name: x.read_bytes() if x.is_file() and not x.is_symlink() else None
            for x in sorted(folder.iterdir())}


def t18_tmpdir_newline():
    """T18: a TMPDIR holding a newline, <T>/tmp/a, a newline and b, beside a folder <T>/tmp/a that
    holds a file. Before rows 3.118 and 3.124 the parallel driver wrote its sections' files into
    <T>/tmp/a, and the plugin section, in both modes, saved plugin/ into it, put plugin/ back from
    it and removed it."""
    failures = []
    text = SUITE.read_text(encoding="utf-8")
    start = text.find("# section: plugin\n")
    end = text.find("\n# section: ", start + 1)
    if start < 0 or end < 0:
        return ["T18 the suite holds no `# section: plugin` with another section after it"]
    suite = synthetic([text[start:end + 1], section("a"), section("b")], [], [])
    results = []
    for jobs in (None, "4"):
        t = Tree(suite)
        try:
            (t.d / "scripts").mkdir()
            (t.d / "scripts" / "build-plugin.sh").write_text("exit 0\n", encoding="utf-8")
            (t.d / "plugin").mkdir()
            (t.d / "plugin" / "bundle.txt").write_text("bundle\n", encoding="utf-8")
            taken = t.d / "tmp" / "a"
            tmpdir = t.d / "tmp" / "a\nb"
            taken.mkdir()
            tmpdir.mkdir()
            (taken / "keep.txt").write_text("not the suite's\n", encoding="utf-8")
            rc, out = t.run((), jobs, extra={"TMPDIR": str(tmpdir)})
            results.append((rc, out))
            kept = contents(taken)
            left = sorted(x.name for x in tmpdir.iterdir())
            bundle = contents(t.d / "plugin")
            check(failures, f"T18 a TMPDIR holding a newline, jobs={jobs}", rc == 0
                  and kept == {"keep.txt": b"not the suite's\n"} and not left
                  and bundle == {"bundle.txt": b"bundle\n"}
                  and "  ok    plugin/ matches a fresh build\n" in out,
                  f"exit {rc}, tmp/a holds {kept!r}, TMPDIR holds {left!r}, plugin/ holds "
                  f"{bundle!r}: {out!r}")
        finally:
            t.close()
    check(failures, "T18 the same output and exit as serial", results[0] == results[1],
          f"{results[0]!r} vs {results[1]!r}")
    return failures


def t19_tmpdir_backslash():
    """T19: a TMPDIR whose name ends in a backslash, n and d. Before row 3.125 awk -v read the
    driver's folder with its backslash escapes interpreted, so it wrote no section body there, and
    the parallel run ran no section yet printed the summary of a pass and exited 0."""
    failures = []
    suite = synthetic([section("a"), section("b")], [], [])
    results = []
    for jobs in (None, "4"):
        t = Tree(suite)
        try:
            tmpdir = t.d / "tmp" / "c\\nd"
            tmpdir.mkdir()
            rc, out = t.run((), jobs, extra={"TMPDIR": str(tmpdir)})
            results.append((rc, out))
            left = sorted(x.name for x in tmpdir.iterdir())
            ran = [n for t_, k, n in t.events() if k == "end"]
            check(failures, f"T19 a TMPDIR holding a backslash escape, jobs={jobs}", rc == 0
                  and sorted(ran) == ["a", "b"] and "line from a\n" in out and "line from b\n" in out
                  and not left, f"exit {rc}, sections ended {ran!r}, TMPDIR holds {left!r}: {out!r}")
        finally:
            t.close()
    check(failures, "T19 the same output and exit as serial", results[0] == results[1],
          f"{results[0]!r} vs {results[1]!r}")
    return failures


# Stand-ins for awk, first on PATH in T20. Each runs the real awk, the first one on PATH after the
# tree's bin, for every call but the one that cuts the sections, which alone has par_awk_dir in its
# environment. For that call the first fails before writing anything, and the second writes every
# body and then removes b's.
STANDIN_AWK_FAILS = """#!/usr/bin/env bash
if [ -n "${par_awk_dir+set}" ]; then
  printf 'awk: stand-in failure\\n' >&2
  exit 2
fi
PATH=${PATH#*:} exec awk "$@"
"""
STANDIN_AWK_DROPS_B = """#!/usr/bin/env bash
if [ -z "${par_awk_dir+set}" ]; then
  PATH=${PATH#*:} exec awk "$@"
fi
PATH=${PATH#*:} awk "$@" || exit
rm -f -- "$par_awk_dir/b.body"
"""


def t20_awk_fails():
    """T20: the awk call that cuts the sections fails, or leaves a selected section without its
    body. Before this check the driver ignored awk's exit and accepted a missing body, so the
    parallel run ran no section, or not every one, yet printed the summary of a pass and exited 0."""
    failures = []
    suite = synthetic([section("a"), section("b")], [], [])
    for label, awk, line in (
            ("exits 2", STANDIN_AWK_FAILS,
             "  FAIL  awk could not cut the sections out of tools/run_all_checks.sh; no gate ran\n"),
            ("leaves section b without its body", STANDIN_AWK_DROPS_B,
             "  FAIL  awk wrote no body for section 'b' of tools/run_all_checks.sh; no gate ran\n")):
        t = Tree(suite)
        try:
            (t.d / "bin" / "awk").write_text(awk, encoding="utf-8")
            (t.d / "bin" / "awk").chmod(0o755)
            rc, out = t.run((), "4")
            ran = [n for t_, k, n in t.events() if k == "start"]
            left = sorted(x.name for x in (t.d / "tmp").iterdir())
            check(failures, f"T20 the awk that cuts the sections {label}", rc == 2 and line in out
                  and "All gates passed." not in out and not ran and not left,
                  f"exit {rc}, sections started {ran!r}, TMPDIR holds {left!r}: {out!r}")
        finally:
            t.close()
    return failures


# Stand-ins for T21, first on PATH. The cat runs the real cat, the first one on PATH after the
# tree's bin, on each argument in turn, and for b's body writes its first 2 lines and then fails
# as a read error would. The awks run the real awk and, for the call that cuts the sections,
# then make b.sh a link to /dev/full, or a folder, which bash cannot open for writing.
STANDIN_CAT_CUTS_B = """#!/usr/bin/env bash
[ "$#" -gt 0 ] || PATH=${PATH#*:} exec cat
for arg in "$@"; do
  case $arg in
    */b.body)
      PATH=${PATH#*:} head -n 2 -- "$arg"
      printf 'cat: %s: Input/output error\\n' "$arg" >&2
      exit 1 ;;
  esac
  PATH=${PATH#*:} cat -- "$arg" || exit
done
"""
STANDIN_AWK_FULL_B = """#!/usr/bin/env bash
if [ -z "${par_awk_dir+set}" ]; then
  PATH=${PATH#*:} exec awk "$@"
fi
PATH=${PATH#*:} awk "$@" || exit
ln -s /dev/full "$par_awk_dir/b.sh"
"""
STANDIN_AWK_DIR_B = """#!/usr/bin/env bash
if [ -z "${par_awk_dir+set}" ]; then
  PATH=${PATH#*:} exec awk "$@"
fi
PATH=${PATH#*:} awk "$@" || exit
mkdir "$par_awk_dir/b.sh"
"""


def t21_build_fails():
    """T21: a section's script that cannot be built. Before row 3.126 the driver did not check the
    build, so a read of b's body that failed part way still got the status line, and the run ran
    the part of b that was read and printed the summary of a pass. Before the inner group of that
    check, a b.sh that could not be opened was not caught, and the run started its sections."""
    failures = []
    suite = synthetic([section("a"), section("b")], [], [])
    line = "  FAIL  could not build the script of section 'b' of tools/run_all_checks.sh; no gate ran\n"
    for label, name, stand_in in (("b's body cannot be read to its end", "cat", STANDIN_CAT_CUTS_B),
                                  ("b's script cannot be written", "awk", STANDIN_AWK_FULL_B),
                                  ("b's script cannot be opened", "awk", STANDIN_AWK_DIR_B)):
        t = Tree(suite)
        try:
            (t.d / "bin" / name).write_text(stand_in, encoding="utf-8")
            (t.d / "bin" / name).chmod(0o755)
            rc, out = t.run((), "4")
            ran = [n for t_, k, n in t.events() if k == "start"]
            left = sorted(x.name for x in (t.d / "tmp").iterdir())
            check(failures, f"T21 {label}", rc == 2 and line in out and "== b ==" not in out
                  and "All gates passed." not in out and not ran and not left,
                  f"exit {rc}, sections started {ran!r}, TMPDIR holds {left!r}: {out!r}")
        finally:
            t.close()
    return failures


def t22_preflight_signal():
    """T22: a HUP, INT or TERM sent to the driver alone while the parser preflight runs. Before row
    3.123 the driver had no trap set then, so it ended at once while the preflight's check ran on.
    The same signals sent to the driver's whole process group end the driver by that signal with
    only the preflight's heading printed; before the subshell trapped HUP and TERM itself, the
    driver printed bash's job notice for it after that heading."""
    failures = []
    suite = synthetic([section("a"), section("b")], [], [])
    # The stand-in preflight's sleep is the window in which the signal must arrive. It is 2 x SCALE
    # but never below 1 second, well above wait_for's unscaled 0.05-second poll: at SCALE 0.02 a
    # 0.04-second sleep can end before a poll sees its PID, and then no signal is sent and the run
    # ends with 0, as it did there. The wait for preflight.pid covers a driver's start-up (bash,
    # the driver and the preflight's shell), so like T17's start-up wait it is 60 x SCALE but never
    # below 2 seconds (60 x SCALE alone is 0.6 seconds at SCALE 0.01); it ends as soon as the PID
    # is recorded, so it lengthens no run. The wait for the driver's end and the read of its output
    # are each end_wait, that sleep plus the same max(60 x SCALE, 2), so at least 2 seconds remain
    # for the driver's trap handling and exit after the sleep. Each wait ends as soon as the driver
    # has ended or its output is closed, so the floor lengthens no passing run; a driver that ends
    # while the preflight runs still leaves it running when judged, and a driver that never ends,
    # or output held open past end_wait, still fails.
    pre_sleep = max(2 * SCALE, 1)
    pre_start = max(60 * SCALE, 2)
    end_wait = pre_sleep + max(60 * SCALE, 2)
    slow = ('#!/usr/bin/env bash\nprintf "%s\\n" "$$" > "$STANDIN_DIR/preflight.pid"\n'
            f"sleep {pre_sleep:g}\nprintf '{PREFLIGHT_OK}\\n'\n")
    heading = "== gate parser preflight: this python3 has the pinned markdown-it-py ==\n"
    for target, sig in [(target, sig) for target in ("the driver", "the driver's process group")
                        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)]:
        want = heading + (f"{PREFLIGHT_OK}\n" if target == "the driver" else "")
        t = Tree(suite)
        try:
            (t.d / "bin" / "python3").write_text(slow, encoding="utf-8")
            p = t.start((), "4")
            # wait_for scales its seconds, hence the division.
            wait_for(lambda: alive(t.d / "preflight.pid") or p.poll() is not None, pre_start / SCALE)
            if p.poll() is None:
                if target == "the driver":
                    p.send_signal(sig)
                else:
                    os.killpg(p.pid, sig)
            try:
                p.wait(timeout=end_wait)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
            # Judged as soon as the driver has ended, before its output is read, since a shell of
            # the preflight's command substitution holds that output open until it ends.
            left = t.leftovers()
            # Output still held open past that wait fails this case on its own line.
            held = False
            try:
                out, _ = p.communicate(timeout=end_wait)
            except subprocess.TimeoutExpired:
                held = True
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                out, _ = p.communicate()
            ran = [n for t_, k, n in t.events() if k == "start"]
            tmp = sorted(x.name for x in (t.d / "tmp").iterdir())
            check(failures, f"T22 {sig.name} to {target} while the preflight runs",
                  p.returncode == -sig and out == want and not left and not ran and not tmp
                  and not held,
                  f"exit {p.returncode}, output held open past {end_wait:g} seconds "
                  f"{held}, still running {left!r}, sections started {ran!r}, temp left {tmp!r}: "
                  f"{out!r}")
        finally:
            t.close()
    return failures


# T24's statuses (row 3.121): a section's `exit N` whose signal, N minus 128, ends a process by
# default, so a whole run dies by it (HUP, USR1, TERM and the real-time signals 32 and 64), and
# one whose signal does not (CHLD, CONT, STOP, TSTP, TTIN, TTOU, URG and WINCH), so a whole run
# exits with N.
STATUS_RERAISED = (129, 138, 143, 160, 192)
STATUS_KEPT = (145, 146, 147, 148, 149, 150, 151, 156)


def proc_state(pid):
    """The state letter of process pid from /proc, or "" when it cannot be read."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(") ")[2][:1]
    except OSError:
        return ""


def status_run(text, args, jobs):
    """(exit, output, stopped) of one run of text. The driver runs in a process group of its own
    whose parent, this process, is in the same session, so the group is not orphaned and TSTP,
    TTIN and TTOU stop it as STOP does. A driver found stopped is killed with its group, and its
    exit is then None and stopped True."""
    t = Tree(text)
    try:
        p = subprocess.Popen(["bash", str(t.d / "tools" / "run_all_checks.sh"), *args], cwd=t.d,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, env=t.env(jobs), process_group=0)
        stopped = False
        deadline = time.monotonic() + 60 * SCALE
        while p.poll() is None and time.monotonic() < deadline:
            if proc_state(p.pid) in ("T", "t"):
                stopped = True
                break
            time.sleep(0.02)
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            return None, out, stopped
        out, _ = p.communicate()
        return p.returncode, out, stopped
    finally:
        t.close()


def t24_status():
    """T24: a section's `exit N` with N from 129 to 192 (row 3.121). In a whole run, in both modes,
    the run dies by signal N minus 128 only when that signal ends a process by default, and
    otherwise exits with N and is never left stopped; under --sections it exits with N. Before
    this check both modes sent themselves that signal for every such N, so 147 stopped the run
    and, in a process group that is not orphaned, so did 148 to 150."""
    failures = []
    cases = [((), n, -(n - 128)) for n in STATUS_RERAISED] + [((), n, n) for n in STATUS_KEPT]
    cases += [(("--sections", "s1,s2,s3"), n, n) for n in (143, 147)]
    for args, n, want in cases:
        secs = [section("s1"), section("s2", extra=f"exit {n}"), section("s3")]
        text = synthetic(secs, [], [])
        results = []
        for jobs in (None, "4"):
            rc, out, stopped = status_run(text, args, jobs)
            results.append(out)
            check(failures, f"T24 a section's exit {n}, args {args}, jobs={jobs}", rc == want
                  and not stopped and "== s1 ==\nline from s1\n== s2 ==\n" in out
                  and "line from s2" not in out and "== s3 ==" not in out
                  and "gates passed" not in out and "One or more gates failed" not in out,
                  f"exit {rc} (want {want}), left stopped {stopped}: {out!r}")
        check(failures, f"T24 a section's exit {n}, args {args}: the same output as serial",
              results[0] == results[1], f"{results[0]!r} vs {results[1]!r}")
    return failures


CASES = (t1_order, t2_concurrency, t3_status, t4_preflight, t5_refusals, t6_dependencies,
         t7_exclusive, t8_abort, t9_signals, t10_merged, t11_normaliser, t12_shape, t13_select_gates,
         t16_times, t18_tmpdir_newline, t19_tmpdir_backslash, t20_awk_fails, t21_build_fails,
         t22_preflight_signal, t24_status)


def start_time(pid):
    """The start time of process pid, field 22 of /proc/PID/stat, or None when it has ended."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(") ")[2].split()[19]
    except (OSError, IndexError):
        return None


def keeper_of(driver):
    """The PID of the driver's keeper, its bash child in the driver's own process group, or 0."""
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            text = stat.read_text(encoding="utf-8")
        except OSError:
            continue
        fields = text.rpartition(") ")[2].split()
        if (text[text.find("(") + 1:text.rfind(")")] == "bash" and len(fields) > 2
                and fields[1] == fields[2] == str(driver) and not fields[0].startswith("Z")):
            return int(stat.parent.name)
    return 0


STALE_NAME = re.compile(r"secureconfig-suite\.([0-9a-f-]{36})\.([0-9]+)\.([0-9]+)\.([0-9]+)\.([0-9]+)"
                        r"\.([0-9]+)\.[A-Za-z0-9]+")
# A stand-in rm first on PATH that fails, with a message as rm's own, for an entry named *.Stuck00001
# and runs the real rm, the first one on PATH after the tree's bin, for anything else.
STANDIN_RM = """#!/usr/bin/env bash
for arg; do
  case $arg in
    *.Stuck00001) printf "rm: cannot remove '%s/kept': Permission denied\\n" "$arg" >&2; exit 1 ;;
  esac
done
PATH=${PATH#*:} exec rm "$@"
"""


def t23_stale_folder():
    """T23 (row 3.117): a KILL sent to the keeper alone leaves the sections' folder, and the run
    goes on to exit 0 with its output unchanged. The next parallel run removes that folder and
    keeps every other entry of TMPDIR, each with its bytes, whose file must still exist: a folder
    named for a run whose driver or keeper still runs, for another boot ID or another PID
    namespace, with another name, or for this live process with a leading zero in its PIDs or in
    its start times, and a symbolic link and a file named as the stale folder is. A stale folder
    that a stand-in rm cannot remove stays, and that run's output is still unchanged, with nothing
    of rm's message. Before row 3.117's fix the folder had no name the suite alone makes and no
    run removed it."""
    failures = []
    suite = synthetic([section("a", sleep="1"), section("b")], [], [])
    t = Tree(suite)
    tmp = t.d / "tmp"
    try:
        rc, plain = t.run((), "4")
        check(failures, "T23 an ordinary parallel run", rc == 0 and not list(tmp.iterdir()),
              f"exit {rc}, TMPDIR holds {sorted(x.name for x in tmp.iterdir())!r}: {plain!r}")
        (t.d / "a.pid").unlink(missing_ok=True)
        p = t.start((), "4")
        keeper = 0
        # The wait for a.pid covers a driver's start-up (bash, the driver, its keeper and section
        # a's shell), so like T17's start-up wait it is 60 x SCALE but never below 2 seconds (60 x
        # SCALE alone is 0.6 seconds at SCALE 0.01). It ends as soon as a.pid exists, before section
        # a's sleep has run for more than a poll. wait_for scales its seconds, hence the division.
        if (wait_for(lambda: (t.d / "a.pid").exists() or p.poll() is not None, max(60 * SCALE, 2) / SCALE)
                and p.poll() is None):
            keeper = keeper_of(p.pid)
            if keeper:
                os.kill(keeper, signal.SIGKILL)
        # The healthy driver still runs section a's unscaled 1-second sleep, so its wait is 60 x
        # SCALE but never below 6 seconds, 5 past that sleep (below SCALE 1/60, 60 x SCALE would
        # be shorter). Besides these two floored waits, T23's waits need no floor: t.run's are
        # RUN_BOUND_SECONDS times max(SCALE, 1), never below that bound, and the read after a KILL
        # has no limit.
        try:
            out, _ = p.communicate(timeout=max(60 * SCALE, 6))
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
        left = sorted(tmp.iterdir())
        check(failures, "T23 a KILL to the keeper alone leaves its folder and the run unchanged",
              keeper and p.returncode == 0 and out == plain and len(left) == 1,
              f"keeper {keeper}, exit {p.returncode}, TMPDIR holds {[x.name for x in left]!r}: {out!r}")
        if len(left) != 1:
            return failures
        stale = left[0]
        match = STALE_NAME.fullmatch(stale.name)
        check(failures, "T23 the folder's name records its boot ID, namespace and owners", match,
              repr(stale.name))
        kept = {}
        if match:
            boot, ns, dpid, dstart, kpid, kstart = match.groups()
            me, mine = str(os.getpid()), start_time(os.getpid())
            other_boot = boot[:-1] + ("0" if boot[-1] != "0" else "1")
            for name in (f"secureconfig-suite.{boot}.{ns}.{me}.{mine}.{kpid}.{kstart}.Driver0001",
                         f"secureconfig-suite.{boot}.{ns}.{dpid}.{dstart}.{me}.{mine}.Keeper0001",
                         f"secureconfig-suite.{other_boot}.{ns}.{dpid}.{dstart}.{kpid}.{kstart}.Boot000001",
                         f"secureconfig-suite.{boot}.{int(ns) + 1}.{dpid}.{dstart}.{kpid}.{kstart}.Ns00000001",
                         f"secureconfig-suite.{boot}.{ns}.0{me}.{mine}.0{me}.{mine}.Zero000001",
                         f"secureconfig-suite.{boot}.{ns}.{me}.0{mine}.{me}.0{mine}.Zero000002",
                         f"secureconfig-suite.{boot}.{ns}.{dpid}.{dstart}.{kpid}.{kstart}.Stuck00001",
                         "secureconfig-suite.leftover"):
                (tmp / name).mkdir()
                (tmp / name / "kept").write_text(f"{name}\n", encoding="utf-8")
                kept[name] = f"{name}\n"
            (t.d / "bin" / "rm").write_text(STANDIN_RM, encoding="utf-8")
            (t.d / "bin" / "rm").chmod(0o755)
            outside = t.d / "outside"
            outside.mkdir()
            (outside / "kept").write_text("outside\n", encoding="utf-8")
            link = f"secureconfig-suite.{boot}.{ns}.{dpid}.{dstart}.{kpid}.{kstart}.Link000001"
            (tmp / link).symlink_to(outside)
            kept[link] = "outside\n"
            plain_file = f"secureconfig-suite.{boot}.{ns}.{dpid}.{dstart}.{kpid}.{kstart}.File000001"
            (tmp / plain_file).write_text("a file\n", encoding="utf-8")
        rc, out = t.run((), "4")
        after = sorted(x.name for x in tmp.iterdir())
        intact = all((tmp / name / "kept").exists()
                     and (tmp / name / "kept").read_text(encoding="utf-8") == body
                     for name, body in kept.items())
        want = sorted(kept) + ([plain_file] if match else [])
        check(failures, "T23 the next parallel run removes the stale folder and keeps every other entry",
              rc == 0 and out == plain and after == sorted(want) and intact
              and (not match or (tmp / plain_file).read_text(encoding="utf-8") == "a file\n"),
              f"exit {rc}, TMPDIR holds {after!r}, wanted {sorted(want)!r}, contents intact {intact}: {out!r}")
        if match:
            # The stand-in rm goes, so the real rm can now remove the folder it could not; a later
            # parallel run must try again and remove it, and keep every other entry as before.
            (t.d / "bin" / "rm").unlink()
            del kept[f"secureconfig-suite.{boot}.{ns}.{dpid}.{dstart}.{kpid}.{kstart}.Stuck00001"]
            rc, out = t.run((), "4")
            after = sorted(x.name for x in tmp.iterdir())
            intact = all((tmp / name / "kept").exists()
                         and (tmp / name / "kept").read_text(encoding="utf-8") == body
                         for name, body in kept.items())
            want = sorted([*kept, plain_file])
            check(failures, "T23 a later parallel run tries rm again and removes the folder rm could not",
                  rc == 0 and out == plain and after == want and intact
                  and (tmp / plain_file).read_text(encoding="utf-8") == "a file\n",
                  f"exit {rc}, TMPDIR holds {after!r}, wanted {want!r}, contents intact {intact}: {out!r}")
    finally:
        t.close()
    return failures


CASES += (t23_stale_folder,)

# The sweep's functions, cut from the suite's text: from par_start_of to the end of par_sweep.
SWEEP_FUNCTIONS = re.compile(r"(?ms)^par_start_of\(\) \{\n.*?^par_sweep\(\) \{\n.*?^\}\n")
# The keeper's 2 lines that sweep and make its folder.
KEEPER_LINES = re.compile(r'(?m)^ *! par_tag_of "\$\$" "\$BASHPID" \|\| par_sweep\n *par_keep_dir=\$\(mktemp [^\n]*\)\n')
FAKE_BOOT = "0123abcd-0000-4000-8000-0123456789ab"
FAKE_NS = "4026531836"


def fake_stat(pid, state, start):
    """A /proc/PID/stat line whose state is state and whose field 22, the start time, is start."""
    return f"{pid} (bash) {state} " + " ".join(["1"] * 18) + f" {start} 0 0\n"


def t25_sweep_proc():
    """T25 (row 3.117): the committed sweep functions (par_start_of to par_sweep) and the keeper's
    2 lines that call them, cut from the suite's text with every /proc in them changed to a
    stand-in /proc folder, sourced in bash under set -uo pipefail and run against that folder.
    The checks are these. A recorded PID whose /proc entry exists but whose stat is missing, is a
    dangling link, gives a start time that is not a number or gives too few fields makes
    par_start_of return 2 and par_ended return 1, so par_sweep keeps a folder that records it in
    either position, the branch that fails closed. A PID with no entry, a zombie (Z or X) or
    another start time has ended, so a folder whose 2 processes have both ended goes, and one
    that records a running process stays. par_tag_of returns 0 with the full tag when /proc/self is
    /proc/$2, and returns 1 with par_tag empty when /proc/self is another live process's entry,
    with the boot ID and namespace still readable. The keeper's lines, with $$ and $BASHPID
    changed to 2 stand-in PIDs, then sweep a stale folder and name their own with the tag when
    /proc/self is the keeper's entry, and otherwise keep it and name their own
    secureconfig-suite.XXXXXXXXXX. This proves what the committed code does with a /proc that
    shows these states; it does not prove that a real /proc shows them, which T23 checks for the
    states a real run gives."""
    failures = []
    text = SUITE.read_text(encoding="utf-8")
    funcs = SWEEP_FUNCTIONS.search(text)
    keeper = KEEPER_LINES.search(text)
    if not funcs or not keeper:
        return [f"T25 the suite's sweep functions or keeper lines were not found in {SUITE}"]
    d = Path(tempfile.mkdtemp())
    try:
        proc = d / "proc"
        (proc / "sys" / "kernel" / "random").mkdir(parents=True)
        (proc / "sys" / "kernel" / "random" / "boot_id").write_text(f"{FAKE_BOOT}\n", encoding="utf-8")
        # 100 and 200: the stand-in driver and keeper, both running, each with a PID namespace.
        # 300: no entry, ended. 400 to 403: an entry whose stat cannot tell. 404 and 407: a zombie
        # and a dead process. 405: running with another start time. 406: running.
        for pid, state, start in ((100, "S", 5000), (200, "S", 6000), (402, "S", "abc"),
                                  (404, "Z", 7000), (405, "S", 7100), (406, "S", 7200),
                                  (407, "X", 7300)):
            (proc / str(pid)).mkdir()
            (proc / str(pid) / "stat").write_text(fake_stat(pid, state, start), encoding="utf-8")
        for pid in (100, 200):
            (proc / str(pid) / "ns").mkdir()
            (proc / str(pid) / "ns" / "pid").symlink_to(f"pid:[{FAKE_NS}]")
        (proc / "400").mkdir()
        (proc / "401").mkdir()
        (proc / "401" / "stat").symlink_to(d / "nowhere")
        (proc / "403").mkdir()
        (proc / "403" / "stat").write_text("403 (bash) S 1 1\n", encoding="utf-8")
        (proc / "self").symlink_to("200")
        # Each case's script sources sweep.sh, the functions with /proc changed; the keeper cases
        # then source keeper.sh, the keeper's lines with $$ and $BASHPID changed.
        uses = len(re.findall(r'/proc/(?:\$1/stat|\$1"|sys/kernel/random/boot_id|self/ns/pid|self -ef|\$2")',
                              funcs.group(0)))
        check(failures, "T25 the cut functions read the 6 /proc paths this case changes", uses == 6,
              f"{uses} found in {funcs.group(0)!r}")
        (d / "sweep.sh").write_text(funcs.group(0).replace("/proc", str(proc)), encoding="utf-8")
        (d / "keeper.sh").write_text(keeper.group(0).replace('"$$" "$BASHPID"', '"$STANDIN_DRIVER" "$STANDIN_KEEPER"'),
                                     encoding="utf-8")

        def shell(body, tmp):
            env = dict(os.environ, TMPDIR=str(tmp), STANDIN_DRIVER="100", STANDIN_KEEPER="200")
            p = subprocess.run(["bash", "-c", f'set -uo pipefail\n. "$0"\n{body}', str(d / "sweep.sh")],
                               env=env, capture_output=True, text=True, timeout=30 * SCALE)
            return p.returncode, p.stdout, p.stderr

        def folder(tmp, tag, a, sa, b, sb):
            name = f"secureconfig-suite.{FAKE_BOOT}.{FAKE_NS}.{a}.{sa}.{b}.{sb}.{tag}"
            (tmp / name).mkdir()
            (tmp / name / "kept").write_text(f"{name}\n", encoding="utf-8")
            return name

        pids = ("400 1", "401 1", "402 1", "403 1", "300 10", "404 7000", "405 7101", "406 7200", "407 1")
        body = "".join(f'par_start_of {p.split()[0]}; a=$?; par_ended {p}; printf "%s %s\\n" "$a" "$?"\n'
                       for p in pids)
        rc, out, err = shell(body, d)
        want = "2 1\n2 1\n2 1\n2 1\n1 0\n1 0\n0 0\n0 1\n1 0\n"
        check(failures, "T25 par_start_of and par_ended for each stand-in /proc entry",
              rc == 0 and out == want and not err, f"exit {rc}, statuses {out!r}, wanted {want!r}: {err!r}")

        tmp = d / "tmp-sweep"
        tmp.mkdir()
        stay = []
        for tag, a, sa, b, sb, removed in (("Gone000001", 300, 10, 300, 11, True),
                                          ("Zombie0001", 300, 10, 404, 7000, True),
                                          ("Dead000001", 407, 1, 300, 10, True),
                                          ("Reused0001", 300, 10, 405, 7101, True),
                                          ("Running001", 300, 10, 406, 7200, False),
                                          ("NoStat0001", 300, 10, 400, 1, False),
                                          ("NoStat0002", 400, 1, 300, 10, False),
                                          ("BadLink001", 300, 10, 401, 1, False),
                                          ("NotNum0001", 300, 10, 402, 1, False),
                                          ("Short00001", 300, 10, 403, 1, False)):
            name = folder(tmp, tag, a, sa, b, sb)
            if not removed:
                stay.append(name)
        rc, out, err = shell(f'par_boot={FAKE_BOOT}\npar_ns={FAKE_NS}\npar_sweep\n', tmp)
        after = sorted(x.name for x in tmp.iterdir())
        intact = all((tmp / name / "kept").exists()
                     and (tmp / name / "kept").read_text(encoding="utf-8") == f"{name}\n" for name in stay)
        check(failures, "T25 par_sweep removes the folders of ended processes and keeps those /proc cannot tell",
              rc == 0 and not out and not err and after == sorted(stay) and intact,
              f"exit {rc}, TMPDIR holds {after!r}, wanted {sorted(stay)!r}, intact {intact}: {out!r} {err!r}")

        tag_body = 'par_tag_of 100 200; printf "%s %s\\n" "$?" "$par_tag"\n'
        keeper_body = f'. "{d / "keeper.sh"}"\nprintf "%s\\n" "$par_keep_dir"\n'
        for self_pid, ok in (("200", True), ("100", False)):
            (proc / "self").unlink()
            (proc / "self").symlink_to(self_pid)
            rc, out, err = shell(tag_body, d)
            want = f"0 {FAKE_BOOT}.{FAKE_NS}.100.5000.200.6000.\n" if ok else "1 \n"
            check(failures, f"T25 par_tag_of with /proc/self the entry of {self_pid}",
                  rc == 0 and out == want and not err, f"exit {rc}, {out!r}, wanted {want!r}: {err!r}")
            tmp = d / f"tmp-keeper-{self_pid}"
            tmp.mkdir()
            stale = folder(tmp, "Stale00001", 300, 10, 300, 11)
            rc, out, err = shell(keeper_body, tmp)
            made = Path(out.rstrip("\n"))
            shape = (rf"secureconfig-suite\.{re.escape(FAKE_BOOT)}\.{FAKE_NS}\.100\.5000\.200\.6000\.[A-Za-z0-9]{{10}}"
                     if ok else r"secureconfig-suite\.[A-Za-z0-9]{10}")
            after = sorted(x.name for x in tmp.iterdir())
            want = sorted([made.name] + ([] if ok else [stale]))
            check(failures, f"T25 the keeper's lines with /proc/self the entry of {self_pid}",
                  rc == 0 and not err and made.parent == tmp and re.fullmatch(shape, made.name)
                  and after == want and (ok or (tmp / stale / "kept").read_text(encoding="utf-8") == f"{stale}\n"),
                  f"exit {rc}, made {out!r}, TMPDIR holds {after!r}, wanted {want!r}: {err!r}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return failures


CASES += (t25_sweep_proc,)

# A suite text that records its own PID and a child's, then runs until it is killed. The child's
# output goes to /dev/null, so a KILL of the leader alone ends the run but leaves the child for
# group_alive to find.
SLEEPER = ('printf "%s\\n" "$$" > "$STANDIN_DIR/run.pid"\n'
           '(while :; do sleep 1; done) > /dev/null 2>&1 &\n'
           'printf "%s\\n" "$!" > "$STANDIN_DIR/run.child"\nwait\n')
# A child that runs main with one case, named by argv[2], that has a run time out. Its own check
# ignores the timeout; "raises_after_timeout" then raises, "interrupted_after_timeout" raises
# KeyboardInterrupt and "exits_0_after_timeout" calls sys.exit(0): main must fail with the timed-out
# FAIL line each way. Run with a bad SECURECONFIG_TEST_LOAD_SCALE, it stops at the import.
BACKSTOP_CHILD = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("suite_test", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
def case():
    t = m.Tree(m.SLEEPER)
    try:
        t.run()
    finally:
        t.close()
    if sys.argv[2] == "raises_after_timeout":
        raise KeyError("stand-in")
    if sys.argv[2] == "interrupted_after_timeout":
        raise KeyboardInterrupt
    if sys.argv[2] == "exits_0_after_timeout":
        sys.exit(0)
    return []
case.__name__ = sys.argv[2]
m.CASES = (case,)
m.t9_failed_fork = m.t17_terminal = lambda notes: []
m.BOUND_FLOOR = m.RUN_BOUND_SECONDS = 1
sys.exit(m.main())
"""


def t26_timeout_report():
    global BOUND_FLOOR, RUN_BOUND_SECONDS, DURATIONS, group_snapshot, SCALE
    failures = []
    saved = (BOUND_FLOOR, RUN_BOUND_SECONDS, DURATIONS, group_snapshot, CURRENT["case"], SCALE)
    before = len(TIMED_OUT)
    d = Path(tempfile.mkdtemp())
    try:
        CURRENT["case"] = "t26_timeout_report"
        check(failures, "T26 the committed bound before SCALE is at least the 120 s the failures exceeded",
              saved[0] >= 120 and saved[1] >= max(saved[0], MEASURED_BOUND), repr(saved[:2]))
        # A bound of 2 s, not 120, so the runs are short; 2 s leaves the run time to record its PIDs.
        BOUND_FLOOR = RUN_BOUND_SECONDS = 2
        bound = 2 * max(1, SCALE)
        DURATIONS = str(d / "durations")
        for label, broken in (("a snapshot", False), ("a snapshot that raises", True)):
            if broken:
                def group_snapshot(sid, tmp):
                    raise OSError("stand-in snapshot failure")
            t = Tree(SLEEPER)
            try:
                t0 = time.monotonic()
                rc, out = t.run((), "4")
                took = time.monotonic() - t0
                pid = (t.d / "run.pid").read_text(encoding="utf-8").strip() if (t.d / "run.pid").exists() else ""
                # wait_for multiplies by SCALE, so this waits 5 x max(1, SCALE) s at any SCALE.
                gone = bool(pid) and wait_for(lambda: not group_alive(pid), 5 * max(1, 1 / SCALE))
                check(failures, f"T26 {label}: the exit is a TimedOut of the bound, within 10 s of it",
                      isinstance(rc, TimedOut) and rc.seconds == bound
                      and str(rc) == f"timed out after {bound:g}s" and took < bound + 10 * max(SCALE, 1),
                      f"{rc!r} after {took:.1f}s")
                check(failures, f"T26 {label}: the run recorded its PID and its child's, and its group is gone",
                      pid and (t.d / "run.child").exists() and gone,
                      f"{pid!r} {(group_alive(pid) if pid else [])!r}")
            finally:
                t.close()
            new = TIMED_OUT[before:]
            want = "snapshot failed: OSError: stand-in snapshot failure" if broken else "processes ["
            check(failures, f"T26 {label}: one TIMED_OUT line naming the case",
                  len(new) == 1 and new[0].startswith("t26_timeout_report: a run timed out after ")
                  and want in new[0], repr(new))
            TIMED_OUT[before:] = [x for x in new if not x.startswith("t26_timeout_report: ")]
            group_snapshot = saved[3]
        t = Tree("exit 3\n")
        try:
            rc, _ = t.run(("--x",), "2")
            check(failures, "T26 a run within its bound keeps its exit", rc == 3, repr(rc))
        finally:
            t.close()
        a, b = TimedOut(1), TimedOut(1)
        check(failures, "T26 a TimedOut equals no exit, None or TimedOut",
              not any(a == x for x in (0, 1, 2, -9, None, a, b)) and (a, "") != (b, ""), "")
        rows = [json.loads(x) for x in (d / "durations").read_text(encoding="utf-8").splitlines()]
        want = [("timeout", "4", []), ("timeout", "4", []), (3, "2", ["--x"])]
        check(failures, "T26 one JSON row per run",
              [(r["status"], r["jobs"], r["args"]) for r in rows] == want
              and all(set(r) == {"seconds", "status", "case", "jobs", "args", "load1"}
                      and r["case"] == "t26_timeout_report" for r in rows), repr(rows))
        # SCALE below 1 leaves the bound as it is, and SCALE above 1 raises it.
        BOUND_FLOOR = RUN_BOUND_SECONDS = 1
        for scale in (0.5, 2):
            SCALE = scale
            t = Tree("exec sleep 600\n")
            try:
                rc, _ = t.run()
            finally:
                SCALE = saved[5]
                t.close()
            check(failures, f"T26 at SCALE {scale:g} the bound is {max(scale, 1):g} s",
                  isinstance(rc, TimedOut) and rc.seconds == max(scale, 1), repr(rc))
        DURATIONS = str(d)  # a folder, so the row cannot be written
        unwritten = len(DURATIONS_UNWRITTEN)
        t = Tree("exit 0\n")
        try:
            rc, _ = t.run()
        finally:
            t.close()
        new = DURATIONS_UNWRITTEN[unwritten:]
        del DURATIONS_UNWRITTEN[unwritten:]
        check(failures, "T26 a durations row that cannot be written is a failure, not a crash",
              rc == 0 and len(new) == 1 and new[0].startswith("t26_timeout_report: a durations row "),
              f"{rc!r} {new!r}")
        # The child's deliberate timeouts are not rows of the caller's durations file. The children
        # run with -B, so they write no bytecode next to this file. Only this file's own entries in
        # __pycache__ are compared, by name, size and mtime: in parallel mode a gate that runs
        # Python without -B can write other modules' bytecode there while this case runs.
        env = dict(os.environ)
        env.pop("SECURECONFIG_TEST_DURATIONS", None)
        cache = Path(__file__).parent / "__pycache__"

        def own_cache():
            if not cache.is_dir():
                return []
            return sorted((x.name, x.stat().st_size, x.stat().st_mtime_ns) for x in cache.iterdir()
                          if x.name.startswith(Path(__file__).stem + "."))

        cached = own_cache()
        for name, label, also, codes in (
                ("ignores_timeout", "main fails through TIMED_OUT alone", "", (1,)),
                ("raises_after_timeout", "main keeps the timed-out FAIL line when the case then raises",
                 "  FAIL  raises_after_timeout raised KeyError: ", (1,)),
                # Python ends on an uncaught KeyboardInterrupt with SIGINT, -2 here, or with 130.
                ("interrupted_after_timeout", "main keeps the timed-out FAIL line on a KeyboardInterrupt",
                 "", (-signal.SIGINT, 128 + signal.SIGINT)),
                ("exits_0_after_timeout", "main exits 1, not 0, on a sys.exit(0) after a timeout", "", (1,))):
            try:
                p = subprocess.run([sys.executable, "-I", "-B", "-c", BACKSTOP_CHILD, __file__, name],
                                   capture_output=True, text=True, env=env, timeout=60 * max(SCALE, 1))
                got = (p.returncode, p.stdout, p.stderr)
            except subprocess.TimeoutExpired as e:
                got = ("no exit in time", e.stdout, e.stderr)
            check(failures, f"T26 {label}", got[0] in codes and f"  FAIL  {name}: a run timed out after " in got[1]
                  and also in got[1] and "  ok  " not in got[1], repr(got))
        for bad in ("0", "-1", "inf", "nan"):
            try:
                p = subprocess.run([sys.executable, "-I", "-B", "-c", BACKSTOP_CHILD, __file__, "refused"],
                                   capture_output=True, text=True, timeout=60 * max(SCALE, 1),
                                   env=dict(env, SECURECONFIG_TEST_LOAD_SCALE=bad))
                got = (p.returncode, p.stdout, p.stderr)
            except subprocess.TimeoutExpired as e:
                got = ("no exit in time", e.stdout, e.stderr)
            check(failures, f"T26 SECURECONFIG_TEST_LOAD_SCALE={bad} stops the import with exit 1",
                  got[0] == 1 and "it must be a finite number above 0" in got[2] and not got[1], repr(got))
        now = own_cache()
        check(failures, "T26 the children write no bytecode of this file", now == cached, repr(now))
    finally:
        BOUND_FLOOR, RUN_BOUND_SECONDS, DURATIONS, group_snapshot, CURRENT["case"], SCALE = saved
        # Only this case's deliberate timeouts are dropped; any other stays and fails the run.
        TIMED_OUT[before:] = [x for x in TIMED_OUT[before:] if not x.startswith("t26_timeout_report: ")]
        shutil.rmtree(d, ignore_errors=True)
    return failures


CASES += (t26_timeout_report,)


def normalise(output):
    """output with each DIFFERENTIAL_NORMALISE substitution applied line by line."""
    lines = []
    for line in output.split("\n"):
        for pattern, repl in DIFFERENTIAL_NORMALISE:
            if repl is None:
                if pattern.match(line):
                    line = None
                    break
            else:
                line = pattern.sub(repl, line)
        if line is not None:
            lines.append(line)
    return "\n".join(lines)


def run_real(root, jobs, args=(), env_extra=None):
    """The real suite of the tree at root: (exit, merged output, seconds)."""
    env = dict(os.environ, **(env_extra or {}))
    env.pop("SECURECONFIG_SUITE_JOBS", None)
    if jobs:
        env["SECURECONFIG_SUITE_JOBS"] = str(jobs)
    t0 = time.monotonic()
    p = subprocess.run([str(root / "tools" / "run_all_checks.sh"), *args], cwd=root,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    return p.returncode, p.stdout, time.monotonic() - t0


def differential(jobs="8"):
    """T11: the real suite on this tree, serial and parallel, compared after normalise()."""
    def tree_state():
        """git status and the hash of every tracked and untracked file, ignoring ignored ones."""
        files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                               stdout=subprocess.PIPE, check=True).stdout.split(b"\0")
        hashed = subprocess.run(["git", "hash-object", "--stdin-paths"], cwd=ROOT, check=True,
                                input=b"\n".join(f for f in files if f), stdout=subprocess.PIPE).stdout
        return hashed

    before = tree_state()
    src, sout, st = run_real(ROOT, None)
    middle = tree_state()
    prc, pout, pt = run_real(ROOT, jobs)
    after = tree_state()
    print(f"serial {st:.0f} s exit {src}; parallel (JOBS={jobs}) {pt:.0f} s exit {prc}; load "
          f"{open('/proc/loadavg').read().split()[0]} at the end")
    if not (before == middle == after):
        print("  FAIL  the tracked and untracked files differ after a run: "
              f"before/serial {before == middle}, serial/parallel {middle == after}")
        return 1
    print("  ok    every tracked and untracked file hashes the same before, after the serial run and "
          "after the parallel run (the write audit)")
    a, b = normalise(sout).split("\n"), normalise(pout).split("\n")
    diff = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if src != prc or len(a) != len(b) or diff:
        print(f"  FAIL  serial and parallel differ: exits {src}/{prc}, lines {len(a)}/{len(b)}, "
              f"first differences {diff[:5]!r}")
        return 1
    print(f"  ok    {len(a)} lines identical after normalising {len(DIFFERENTIAL_NORMALISE)} line "
          f"classes; exit {src} in both")
    return 0


# T11's injected failures: (label, section, line put right after the section's heading, sections run).
INJECTIONS = (
    ("a class P section fails", "walker", 'bad "injected failure"', "walker,secrets-tests"),
    ("plugin fails", "plugin", 'bad "injected failure"', "plugin,walker"),
    ("generated-committed fails", "generated-committed", 'bad "injected failure"',
     "generated-committed,walker"),
    ("a class P section exits 1", "walker", "exit 1", "walker,secrets-tests"),
    ("a section kills itself with TERM", "secrets-tests", 'kill -TERM "$$"', "walker,secrets-tests"),
)


def inject(jobs="8"):
    """T11, with a failure injected into a section of a clone of HEAD: for each of INJECTIONS the
    suite runs serial and parallel on --sections, and the exit status (or signal) and the
    normalised output must be equal."""
    scratch = Path(tempfile.mkdtemp(prefix="parallel-inject."))
    tree = scratch / "tree"
    code = 0
    try:
        subprocess.run(["git", "clone", "-q", "--local", str(ROOT), str(tree)], check=True)
        original = (tree / "tools" / "run_all_checks.sh").read_text(encoding="utf-8")
        for label, name, line, sections in INJECTIONS:
            text, n = re.subn(rf'(^# section: {re.escape(name)}\necho "[^\n]*"\n)', rf"\g<1>{line}\n",
                              original, flags=re.M)
            if n != 1:
                print(f"  FAIL  {label}: section {name} not found once")
                code = 1
                continue
            (tree / "tools" / "run_all_checks.sh").write_text(text, encoding="utf-8")
            src, sout, st = run_real(tree, None, ("--sections", sections))
            prc, pout, pt = run_real(tree, jobs, ("--sections", sections))
            same = src == prc and normalise(sout) == normalise(pout)
            print(f"  {'ok  ' if same else 'FAIL'}  {label}: serial exit {src} in {st:.0f} s, parallel "
                  f"exit {prc} in {pt:.0f} s, {len(sout.splitlines())} lines")
            if not same:
                code = 1
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return code


def run_case(case, *args):
    """case(*args), with CURRENT naming it. An exception is a failure line, with its traceback on
    stderr, so main still reports every run in TIMED_OUT."""
    CURRENT["case"] = case.__name__
    try:
        return case(*args)
    except Exception as e:
        traceback.print_exc()
        return [f"{case.__name__} raised {type(e).__name__}: {e}"]


def main():
    if "--inject" in sys.argv:
        return inject()
    if "--differential" in sys.argv:
        return differential(sys.argv[sys.argv.index("--differential") + 1]
                            if len(sys.argv) > sys.argv.index("--differential") + 1 else "8")
    failures = []
    notes = []
    terminal_only = "--terminal" in sys.argv
    try:
        if not terminal_only:
            for case in CASES:
                failures += run_case(case)
            failures += run_case(t9_failed_fork, notes)
        failures += run_case(t17_terminal, notes)
    except BaseException as e:
        # Only an exception that is not an Exception gets here: its timeouts still print, and a
        # SystemExit that would report success after one exits 1 instead.
        for f in TIMED_OUT + DURATIONS_UNWRITTEN:
            print(f"  FAIL  {f}")
        if isinstance(e, SystemExit) and not e.code and (TIMED_OUT or DURATIONS_UNWRITTEN):
            raise SystemExit(1) from e
        raise
    failures += TIMED_OUT + DURATIONS_UNWRITTEN
    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        return 1
    if not terminal_only:
        print(f"  ok    {len(CASES)} groups of cases of the parallel mode of run_all_checks.sh (output "
              f"order and bytes equal to serial, real concurrency, exit status, preflight and "
              f"SECURECONFIG_SUITE_JOBS refusals, dependencies and cycles, exclusive sections, early "
              f"abort and signal death of a section, HUP, INT and TERM to the driver including between "
              f"a launch and the record of its PID, no temp folder after the driver's death by USR1, "
              f"an early TERM or, unless a SKIP line says otherwise, a failed fork, the folder a "
              f"killed keeper left removed by the next run, or by a later one once rm can remove it, "
              f"the sweep's liveness and /proc/self checks against a stand-in /proc, merged streams, "
              f"the file's shape, SECURECONFIG_SUITE_TIMES, a TMPDIR holding a newline or a "
              f"backslash escape, a failed or incomplete cut of the sections, a section's script "
              f"that cannot be built, a HUP, INT or TERM to the driver or its process group during "
              f"the preflight). They include a section's exit status from 129 to 192 in a whole "
              f"run and under --sections.")
    for note in notes:
        print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
