#!/usr/bin/env python3
"""Cases for check_release.py.

Each case builds a throwaway git repository whose first-parent history is a run of pull
request merges with fixed UTC committer dates, each carrying VERSION, plugin/plugin.json,
site/llms-full.txt, CHANGELOG.md and a stub tools/run_all_checks.sh, so the check is exercised
against real history, real `git archive` output and a real `git worktree`, not a stubbed one.
The stub suite stands in for the gate suite and prints its pass line, a FAIL, a SKIP or
nothing, as each case needs.

A release is built with --build and then checked, as the procedure does. Each refusal has a
passing twin that differs only in its defect: the two clean releases below, a first one and a
later one, are the twins, and each finding case changes one thing about them. Every case runs
the shipped entry point under `python3 -I -B`.

Most fixtures land each pull request as one commit with a merge commit's subject. One fixture
lands #10 to #12 as real two-parent merges and #13 and #14 as squash commits whose subjects end
in `(#N)`, as main's history holds both shapes once the repository moves to squash merges.
Releases of a merge commit before the move, of a squash commit across it and of a squash commit
after it pass, and a target on main whose subject has neither shape is refused.

The zips are read from the clean later release, and two builds give byte-equal zips. The skill
zip holds exactly the files git records under `plugin/skills/secureconfig/` at the target, with
`SKILL.md` at its root, and the plugin zip exactly those under `plugin/`, in sorted order and
with equal bytes. Each entry has the mode 0644, or 0755 for the fixture's executable script,
the date 1980-01-01, create_system 3, no extra field and no directory entry. No asset name,
names() entry or SHA256SUMS line has a `-latest` or `.tar.gz` name. A publisher git config with
tar.umask 0777 changes no asset's bytes. A changed zip, a latest-named file or a `.tar.gz` file
among the assets, a SHA256SUMS line naming a latest zip and a target with no skill `SKILL.md`
are refused. So are a VERSION of 1.0.0 or with a leading zero (check 2, exit 1) and a skill
folder that breaks a chat skill upload limit: a second `SKILL.md`, a `.claude-plugin/` entry or
201 files; 200 files pass.

tools/_archives.py and names() are also called in-process. archive_name() refuses a latest name,
and names() refuses one itself when archive_name() lets it through; archive_name() also refuses
a version with a leading zero or another form. In the tar stream, a symbolic or hard link, an
absolute path, an empty, `.` or `..` component, a path given twice, and bytes that are not a tar
stream or are cut short are refused.
The chat limits are also called in-process, the file count at 200 and 201 files, and the plugin
zip is held to none of them. Entries given out of order come out sorted, and create_system is 3
even where ZipInfo's default is 0.
"""
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

GATE = Path(__file__).resolve().parent / "check_release.py"
sys.path.insert(0, str(GATE.parent))
import _archives  # noqa: E402
import check_release  # noqa: E402

# The clean later release's zips and the assets SHA256SUMS lists, in its order.
SKILL_ZIP = "secureconfig-1.0.13.zip"
PLUGIN_ZIP = "secureconfig-plugin-1.0.13.zip"
LATER_ASSETS = ("llms-full.txt", SKILL_ZIP, PLUGIN_ZIP, "RELEASE-NOTES-v1.0.13.md")
# The suffix of the plugin tarball, which the release does not ship; no asset name ends in it.
TARBALL = ".tar.gz"
SKILL_DIR = "plugin/skills/secureconfig/"
SCRIPT = SKILL_DIR + "scripts/update.sh"
OK = "  ok    "
RECORDED = "is recorded, not verified"
RUN = "4242"

# The shell-block gate's pass line, which names the shellcheck version that ran.
SHELL_OK = 'echo "  ok    3 bash blocks in 2 guides parse and pass shellcheck {} at /bin/sc"\n'
# The passing stub prints the shell-block pass line and the one accepted SKIP, and a line on
# stderr before its pass line, so a check that read stderr after stdout would see the wrong last
# line. The other-shellcheck stub differs from it only in the version, which is not compared.
PASSING_LINES = ('echo "  SKIP  .claude/settings.json absent; AIQT hooks are not activated"\n'
                 'echo "a note on stderr" >&2\necho\necho "All gates passed."\n')
PASSING_SUITE = '#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") + PASSING_LINES
OTHER_SHELLCHECK_SUITE = '#!/usr/bin/env bash\n' + SHELL_OK.format("0.10.0") + PASSING_LINES
UNLINTED_SUITE = '#!/usr/bin/env bash\necho "  ok    fixture"\n' + PASSING_LINES
FAILING_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  fixture"\necho\n'
                 'echo "One or more gates failed."\nexit 1\n')
SKIPPING_SUITE = ('#!/usr/bin/env bash\necho "  SKIP  shellcheck is not installed"\necho\n'
                  'echo "All gates passed."\n')
SILENT_SUITE = "#!/usr/bin/env bash\nexit 0\n"
STDERR_FAIL_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  on stderr" >&2\necho\n'
                     'echo "All gates passed."\n')
# The suite's advisory Python SKIP, in its exact wording, which a release accepts beside the
# settings one; the near miss drops its tail, and the unavailable line is a different SKIP.
PYTHON_SKIP = ("  SKIP  python3 3.14.4 differs from CI's pinned PYTHON_VERSION 3.14.7; "
               "html.parser behaviour may differ, so a local green predicts CI less well")
PYTHON_LINES = ('#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") +
                'echo "  SKIP  .claude/settings.json absent; AIQT hooks are not activated"\n'
                f'echo "{PYTHON_SKIP}"\n')
PYTHON_SUITE = PYTHON_LINES + 'echo\necho "All gates passed."\n'
PYTHON_AND_SHELLCHECK_SUITE = (PYTHON_LINES + 'echo "  SKIP  shellcheck is not installed"\n'
                               'echo\necho "All gates passed."\n')
NEAR_MISS_SUITE = ('#!/usr/bin/env bash\n'
                   'echo "  SKIP  python3 3.14.4 differs from CI\'s pinned PYTHON_VERSION 3.14.7"\n'
                   'echo\necho "All gates passed."\n')
UNAVAILABLE_SUITE = ('#!/usr/bin/env bash\n'
                     'echo "  SKIP  Python version comparison unavailable: python3 did not '
                     'complete"\necho\necho "All gates passed."\n')
PYTHON_NOTE = ("Local python3 3.14.4 differed from CI's pinned PYTHON_VERSION 3.14.7, so CI's "
               "pinned Python is covered by the online gates check on the target, which the "
               "procedure records.")

# The body's statement of the run every release dispatches, and of the targets that can have one.
SINCE_1194 = ("A release targets a commit at or after the merge of pull request #1194, the first "
              "merge on `main` whose `.github/workflows/checks.yml` has the `workflow_dispatch` "
              "trigger.")
DISPATCH_BODY = ("the publisher confirmed online that `gates` check run 4242 is from a run of the "
                 "whole suite whose event is `workflow_dispatch` and whose branch is "
                 "`release-check/v1.0.11`")
CONFIRMED = ("succeeded on exactly the target commit. These are the publisher's confirmations; "
             "the offline release check records the id and does not verify them.")

# The target's .github/workflows/checks.yml: a stub with the trigger as checks.yml writes it,
# and the variants below, each of which replaces only its `on:` block.
WORKFLOW_HEAD = "name: Checks\n\n# A release runs this on its target.\n"
WORKFLOW_ON = ('on:\n  pull_request:\n    types: [opened, synchronize]\n  schedule:\n'
               '    - cron: "0 6 * * 1"\n  workflow_dispatch: {}\n')
WORKFLOW_TAIL = ("\npermissions:\n  contents: read\n\njobs:\n  gates:\n"
                 "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
                 "          bash tools/run_all_checks.sh\n")
WORKFLOW = WORKFLOW_HEAD + WORKFLOW_ON + WORKFLOW_TAIL
SYMLINK = object()
DIRECTORY = object()
NEEDS_TRIGGER = ("a release needs the plain `workflow_dispatch:` key directly under the file's "
                 "top-level `on:` block mapping, as at the merge of #1194 and later")


def workflow(on):
    """The stub workflow with its `on:` block replaced."""
    return WORKFLOW_HEAD + on + WORKFLOW_TAIL


def valued(value):
    """The stub workflow with the trigger and, on line 6, `pull_request:` holding value."""
    return workflow("on:\n  workflow_dispatch: {}\n  pull_request: " + value + "\n")


# The start of a refusal of line 6 as a form the line model does not list, and the reason
# given for every flow collection other than the two forms read.
FORMS_6 = "line 6 is outside the forms this check reads ("
FLOW_REFUSED = ("a flow collection other than {} or a one-line [a, b] list of names made of "
                "letters, digits and _ . / -, which this check does not read")


# (pull request, UTC committer time, the date heading its entry sits under). #12 and #13 share
# 2026-10-03, so #13 is the last merge of that day and #12 is not.
HISTORY = [
    (10, "2026-10-01T12:00:00Z", "2026-10-01"),
    (11, "2026-10-02T09:00:00Z", "2026-10-02"),
    (12, "2026-10-03T10:00:00Z", "2026-10-03"),
    (13, "2026-10-03T23:30:00Z", "2026-10-03"),
    (14, "2026-10-04T08:00:00Z", "2026-10-04"),
]


def environment(root, when=None):
    """The caller's environment without Git selectors, with discovery stopped above root."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CEILING_DIRECTORIES=str(root.parent))
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    return env


def git(root, *args, when=None):
    done = subprocess.run(
        ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
        cwd=root, capture_output=True, text=True, env=environment(root, when), timeout=60)
    assert done.returncode == 0, (args, done.returncode, done.stdout + done.stderr)
    return done.stdout.strip()


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def changelog(entries, broken=False):
    """CHANGELOG.md for (pull request, heading date) entries, newest date first."""
    dates = sorted({date for _, date in entries}, reverse=True)
    parts = ["# Changelog\n\nFixture preamble.\n"]
    for date in dates:
        bullets = "".join(f"- Change {pr} (#{pr}).\n" for pr, d in entries if d == date)
        gap = "" if broken and date == dates[0] else "\n"
        parts.append(f"## {date}\n{gap}{bullets}")
    return "\n".join(parts)


def build(root, history=HISTORY, suite=PASSING_SUITE, omit=(), version=None, plugin=None,
          broken=None, checks=WORKFLOW, skill=True, extra=(), landing=None):
    """A repository whose main is `history`; returns each pull request's merge commit.

    `landing` maps a pull request to how it lands on main: "merge" for a real two-parent merge
    of a branch commit, with the subject GitHub writes, or "squash" for one commit whose subject
    ends in `(#N)`. Any other pull request lands as one commit with the merge commit's subject.
    `checks` is the text of .github/workflows/checks.yml, its bytes, None for no such file,
    SYMLINK for a symlink to a file holding the stub, or DIRECTORY for a directory holding it.
    The skill folder holds a guide, an executable script and, unless `skill` is false, SKILL.md.
    `extra` names more files under the skill folder, each committed from the start.
    """
    root.mkdir(parents=True)
    git(root, "init", "-q")
    write(root, "tools/run_all_checks.sh", suite)
    if checks is SYMLINK:
        write(root, ".github/workflows/real.yml", WORKFLOW)
        (root / ".github/workflows/checks.yml").symlink_to("real.yml")
    elif checks is DIRECTORY:
        write(root, ".github/workflows/checks.yml/checks.yml", WORKFLOW)
    elif isinstance(checks, bytes):
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/checks.yml").write_bytes(checks)
    elif checks is not None:
        write(root, ".github/workflows/checks.yml", checks)
    write(root, "VERSION", "1.0.9\n")
    write(root, "plugin/plugin.json", '{\n  "name": "fixture",\n  "version": "1.0.9"\n}\n')
    write(root, "plugin/always-on.md", "fixture snippet\n")
    if skill:
        write(root, SKILL_DIR + "SKILL.md", "fixture skill\n")
    write(root, SKILL_DIR + "references/guide.md", "fixture guide\n")
    write(root, SCRIPT, "#!/bin/sh\nexit 0\n")
    (root / SCRIPT).chmod(0o755)
    for relative in extra:
        write(root, SKILL_DIR + relative, f"fixture {relative}\n")
    write(root, "site/llms-full.txt", "bundle 9\n")
    write(root, "CHANGELOG.md", changelog([]) + "\n## 2026-09-30\n\n- Start (#9).\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Start (#9)", when="2026-09-30T12:00:00Z")
    entries = [(9, "2026-09-30")]
    commits = {}
    for pr, when, heading in history:
        if pr not in omit:
            entries.append((pr, heading))
        number = (version or {}).get(pr, pr)
        write(root, "VERSION", f"1.0.{number}\n")
        shown = (plugin or {}).get(pr, number)
        write(root, "plugin/plugin.json",
              f'{{\n  "name": "fixture",\n  "version": "1.0.{shown}"\n}}\n')
        write(root, "site/llms-full.txt", f"bundle {pr}\n")
        write(root, "CHANGELOG.md", changelog(entries, broken == pr))
        git(root, "add", "-A")
        shape = (landing or {}).get(pr)
        if shape == "squash":
            git(root, "commit", "-q", "-m", f"Change {pr} (#{pr})", when=when)
        elif shape == "merge":
            git(root, "checkout", "-q", "-b", f"b{pr}")
            git(root, "commit", "-q", "-m", f"Change {pr}", when=when)
            git(root, "checkout", "-q", "main")
            git(root, "merge", "-q", "--no-ff", "-m", f"Merge pull request #{pr} from o/b{pr}",
                f"b{pr}", when=when)
        else:
            git(root, "commit", "-q", "-m", f"Merge pull request #{pr} from o/b{pr}", when=when)
        commits[pr] = git(root, "rev-parse", "HEAD")
    return commits


def gate(root, target, tag, previous, out, *extra, config=None):
    """The check's result; `config`, when given, is the publisher's global git config file."""
    selector = ["--first"] if previous is None else ["--previous", previous]
    env = environment(root)
    if config is not None:
        env["GIT_CONFIG_GLOBAL"] = str(config)
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(GATE), "--repo", str(root), "--target", target,
         "--tag", tag, *selector, "--gates-check-run", RUN, "--dir", str(out), *extra],
        cwd=root, capture_output=True, text=True, env=env, timeout=600)
    return done.returncode, done.stdout + done.stderr


FAILURES = []
COUNT = [0]


def expect(name, result, code, *needles, absent=()):
    COUNT[0] += 1
    got, out = result
    problems = []
    if got != code:
        problems.append(f"expected exit {code}, got {got}")
    problems += [f"expected text {n!r} not in output" for n in needles if n not in out]
    problems += [f"unexpected text {n!r} in output" for n in absent if n in out]
    if problems:
        FAILURES.append(name)
        print(f"  FAIL  {name}: {'; '.join(problems)}")
        print(f"        output: {out.strip()[:400]}")


def release(root, target, tag, previous, out, *extra):
    """Build, then check, as the procedure does; the check's result."""
    built = gate(root, target, tag, previous, out, "--build", *extra)
    if built[0] != 0:
        return built
    return gate(root, target, tag, previous, out, *extra)


def tree_at(root, target, folder):
    """{path under folder: (mode, bytes)} for each file git records under folder at target."""
    found = {}
    for record in git(root, "ls-tree", "-r", "-z", target, "--", folder).split("\0"):
        if record:
            meta, path = record.split("\t", 1)
            mode, _, blob = meta.split()
            done = subprocess.run(["git", "cat-file", "blob", blob], cwd=root, capture_output=True,
                                  env=environment(root), timeout=60)
            assert done.returncode == 0, (blob, done.stderr)
            found[path[len(folder):]] = (int(mode, 8), done.stdout)
    return found


def zip_problems(data, folder):
    """{rule: [problem]} for a zip's bytes against folder, tree_at()'s result, on the rules
    tools/_archives.py states; an empty list for each rule it meets."""
    found = {"entries": [], "modes": [], "directories": [], "fixed": []}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        listed = [info.filename for info in infos]
        if listed != sorted(folder):
            found["entries"].append(f"entries {listed} are not the folder's {sorted(folder)}")
        if archive.comment:
            found["fixed"].append("the zip has a comment")
        for info in infos:
            name = info.filename
            if info.is_dir() or name.endswith("/"):
                found["directories"].append(f"{name} is a directory entry")
            if (info.date_time, info.create_system, info.compress_type, info.extra) != (
                    (1980, 1, 1, 0, 0, 0), 3, zipfile.ZIP_DEFLATED, b""):
                found["fixed"].append(f"{name} has {info.date_time}, system "
                                      f"{info.create_system}, method {info.compress_type}, "
                                      f"extra {info.extra!r}")
            if name in folder:
                mode, content = folder[name]
                if info.external_attr >> 16 != mode:
                    found["modes"].append(f"{name} has mode {oct(info.external_attr >> 16)}, not "
                                          f"{oct(mode)}")
                if archive.read(name) != content:
                    found["entries"].append(f"{name} differs from the folder's file")
    return found


def zip_cases(repo, target, later, again):
    """Check 8's zips in the clean later release at later, built again at again."""
    skill = tree_at(repo, target, SKILL_DIR)
    plugin = tree_at(repo, target, "plugin/")
    meaningful = ("SKILL.md" in skill and plugin.get(SCRIPT[len("plugin/"):], (0,))[0] == 0o100755
                  and any(mode == 0o100644 for mode, _ in plugin.values()))
    expect("the fixture holds SKILL.md, a 100644 file and a 100755 file, so zip cases can fail",
           (0 if meaningful else 1, f"{sorted(skill)}; {sorted(plugin)}"), 0)
    for name in (SKILL_ZIP, PLUGIN_ZIP):
        same = (later / "assets" / name).read_bytes() == (again / "assets" / name).read_bytes()
        expect(f"two builds of {name} are byte-equal", (0 if same else 1, name), 0)
    for name, folder, what in [(SKILL_ZIP, skill, "the skill folder, SKILL.md at its root"),
                               (PLUGIN_ZIP, plugin, "plugin/")]:
        found = zip_problems((later / "assets" / name).read_bytes(), folder)
        claims = [("entries", f"holds exactly the files of {what}, sorted"),
                  ("modes", "gives each entry mode 0644, or 0755 when git's is 100755"),
                  ("directories", "has no directory entries"),
                  ("fixed", "has fixed dates, Unix system, deflate, no extra and no comment")]
        for rule, claim in claims:
            problems = found[rule]
            expect(f"{name} {claim}", (1 if problems else 0, "; ".join(problems)), 0)
    with zipfile.ZipFile(later / "assets" / SKILL_ZIP) as archive:
        expect("SKILL.md is at the skill zip's root",
               (0 if "SKILL.md" in archive.namelist() else 1, str(archive.namelist())), 0)
    sums = (later / "assets" / "SHA256SUMS").read_text(encoding="ascii")
    listed = tuple(line.split("  ", 1)[1] for line in sums.splitlines())
    present = sorted(os.listdir(later / "assets"))
    clean = (listed == LATER_ASSETS and present == sorted((*LATER_ASSETS, "SHA256SUMS"))
             and not any(n.endswith("-latest.zip") for n in (*listed, *present)))
    expect("the assets and SHA256SUMS name both zips, in names() order, and no -latest name",
           (0 if clean else 1, f"{listed}; {present}"), 0)
    expect("names() gives the five asset names, both zips without a v",
           (0 if check_release.names("v1.0.13") == (*LATER_ASSETS, "SHA256SUMS") else 1,
            str(check_release.names("v1.0.13"))), 0)
    # The release ships no tarball: a `.tar.gz` name in names(), among the built assets or in
    # SHA256SUMS fails this case, whatever the other names are.
    tarballs = [n for n in (*check_release.names("v1.0.13"), *listed, *present)
                if n.lower().endswith(TARBALL)]
    expect("no .tar.gz name is in names(), the built assets or SHA256SUMS",
           (1 if tarballs else 0, str(tarballs)), 0)


def tar_of(members):
    """A tar stream of (path, bytes or None, tar type) members, in the order given; None writes
    a member with no data, such as a link, whose target is SKILL.md."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for path, data, kind in members:
            entry = tarfile.TarInfo(path)
            entry.type = kind
            if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                entry.linkname = SKILL_DIR + "SKILL.md"
            if data is None:
                tar.addfile(entry)
            else:
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
    return stream.getvalue()


def refused(name, call, *needles):
    """Expect call() to raise ArchiveError whose message holds every needle; any other
    exception is recorded as a failure of the case, not a crash of the run."""
    try:
        call()
        got = (0, f"{name}: accepted")
    except _archives.ArchiveError as exc:
        got = (1, str(exc))
    except Exception as exc:  # noqa: BLE001
        got = (2, f"{type(exc).__name__}: {exc}")
    expect(name, got, 1, *needles)


def accepted(name, call):
    """Expect call() to return without an exception."""
    try:
        call()
        got = (0, "")
    except Exception as exc:  # noqa: BLE001
        got = (1, f"{type(exc).__name__}: {exc}")
    expect(name, got, 0)


def skill_files(paths):
    """tree_files()-shaped {path: (mode, bytes)}: SKILL.md and the given paths, under the
    skill folder, each with mode 0644."""
    return {SKILL_DIR + p: (_archives.FILE_MODE, p.encode()) for p in ("SKILL.md", *paths)}


def chat_limit_cases():
    """The chat skill upload limits on the skill zip, in-process, each at its edge."""
    skill, plugin = _archives.ARCHIVES
    expect("the skill zip is held to the chat limits and the plugin zip is not",
           (0 if skill.chat_upload and not plugin.chat_upload else 1, str(_archives.ARCHIVES)), 0)
    fill = [f"references/g{i:03}.md" for i in range(199)]
    accepted("a skill zip of exactly 200 files is built",
             lambda: _archives.build(skill_files(fill), skill))
    refused("a skill zip of 201 files is refused",
            lambda: _archives.build(skill_files([*fill, "references/g999.md"]), skill),
            "the zip would hold 201 files; a chat skill upload refuses a zip with more than 200")
    for path in ("references/SKILL.md", "references/deep/skill.md", "Skill.MD"):
        refused(f"a second SKILL.md in the skill zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), skill),
                "the zip would hold 2 files named SKILL.md", path,
                "a chat skill upload takes exactly one, SKILL.md at the root")
    accepted("a file whose name only ends in SKILL.md is not counted as one",
             lambda: _archives.build(skill_files(["references/NOT-SKILL.md"]), skill))
    for path in (".claude-plugin/plugin.json", ".claude-plugin/other.json",
                 "references/.Claude-Plugin/plugin.json", ".claude-plugin"):
        refused(f"a .claude-plugin entry in the skill zip, {path}, is refused",
                lambda: _archives.build(skill_files([path]), skill),
                f"the zip would hold {path}; a chat skill upload refuses a zip with a "
                ".claude-plugin/ entry")
    # The plugin zip, which also holds the skill folder, may exceed every limit.
    big = {f"plugin/{p}": (_archives.FILE_MODE, b"x")
           for p in ("plugin.json", ".claude-plugin/plugin.json", "skills/a/SKILL.md",
                     *(f"skills/b/{i}.md" for i in range(200)))}
    accepted("a plugin zip of 203 files with a .claude-plugin entry and a nested SKILL.md is "
             "built", lambda: _archives.build(big, plugin))


def archive_unit_cases():
    """tools/_archives.py and names() in-process: latest names, the tar stream refusals, the
    sorted order, create_system and the chat limits."""
    latest = _archives.Kind("secureconfig-latest.zip", SKILL_DIR, "SKILL.md", "a latest name")
    try:
        _archives.archive_name(latest, "1.0.13")
        got = (0, "archive_name() returned a latest name")
    except _archives.ArchiveError as exc:
        got = (1, str(exc))
    expect("archive_name() refuses a latest name", got, 1,
           "secureconfig-latest.zip is a latest name")
    for version in ("1.0.0", "1.0.012", "1.0.12a", "v1.0.12"):
        try:
            got = (0, _archives.archive_name(_archives.ARCHIVES[0], version))
        except _archives.ArchiveError as exc:
            got = (1, str(exc))
        expect(f"archive_name() refuses the version {version!r}, which the zip names do not "
               "take", got, 1, "with ASCII digits and no leading zero")
    # names() passes on archive_name()'s refusal, and, with archive_name() replaced by one that
    # does not refuse, refuses the latest name itself.
    kept, kept_name = check_release.ARCHIVES, check_release.archive_name
    check_release.ARCHIVES = (*kept, latest)
    results = []
    try:
        for plain in (False, True):
            if plain:
                check_release.archive_name = lambda kind, version: kind.template.format(
                    version=version)
            try:
                results.append((0, str(check_release.names("v1.0.13"))))
            except check_release.CannotCheck as exc:
                results.append((2, str(exc)))
    finally:
        check_release.ARCHIVES, check_release.archive_name = kept, kept_name
    expect("names() reports archive_name()'s refusal of a latest name as cannot check",
           results[0], 2, "zip names cannot be formed",
           "secureconfig-latest.zip is a latest name")
    expect("names() itself refuses a latest name that archive_name() let through", results[1],
           2, "secureconfig-latest.zip would be a release asset, but a latest link is a 302")

    skill_md = (SKILL_DIR + "SKILL.md", b"skill\n", tarfile.REGTYPE)
    plugin_json = ("plugin/plugin.json", b"{}\n", tarfile.REGTYPE)
    for name, members, needle in [
        ("a symbolic link", [skill_md, (SKILL_DIR + "link.md", None, tarfile.SYMTYPE)],
         "link.md' is not a regular file (tar type"),
        ("a hard link", [skill_md, (SKILL_DIR + "hard.md", None, tarfile.LNKTYPE)],
         "hard.md' is not a regular file (tar type"),
        ("an absolute path", [skill_md, ("/plugin/x.md", b"x", tarfile.REGTYPE)],
         "the tar entry '/plugin/x.md' is not a plain relative path"),
        ("an empty component", [skill_md, ("plugin//x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin//x.md' is not a plain relative path"),
        ("a . component", [skill_md, ("plugin/./x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin/./x.md' is not a plain relative path"),
        ("a .. component", [skill_md, ("plugin/../x.md", b"x", tarfile.REGTYPE)],
         "the tar entry 'plugin/../x.md' is not a plain relative path"),
        ("a path given twice", [skill_md, plugin_json, skill_md],
         f"the tar entry '{SKILL_DIR}SKILL.md' appears twice"),
    ]:
        refused(f"{name} in the tar stream is refused",
                lambda: _archives.build_all(tar_of(members), "1.0.13"), needle)
    for name, data in [("bytes that are not a tar stream", b"not a tar stream\n" * 64),
                       ("the bytes of a tar stream cut short",
                        tar_of([skill_md, plugin_json])[:700])]:
        refused(f"{name} are refused", lambda: _archives.build_all(data, "1.0.13"),
                "the tar stream cannot be read")

    # Entries given out of order come out sorted, whatever order git writes them in.
    shuffled = [plugin_json, (SKILL_DIR + "z.md", b"z", tarfile.REGTYPE),
                (SKILL_DIR + "B.md", b"b", tarfile.REGTYPE), skill_md,
                (SKILL_DIR + "a/a.md", b"a", tarfile.REGTYPE)]
    built = dict(_archives.build_all(tar_of(shuffled), "1.0.13"))
    with zipfile.ZipFile(io.BytesIO(built["secureconfig-1.0.13.zip"])) as archive:
        listed = archive.namelist()
    expect("entries given out of order are sorted in the zip",
           (0 if listed == ["B.md", "SKILL.md", "a/a.md", "z.md"] else 1, str(listed)), 0)
    # ZipInfo defaults create_system to 0 where sys.platform is win32; the build sets 3.
    platform = sys.platform
    try:
        sys.platform = "win32"
        built = dict(_archives.build_all(tar_of(shuffled), "1.0.13"))
    finally:
        sys.platform = platform
    with zipfile.ZipFile(io.BytesIO(built["secureconfig-1.0.13.zip"])) as archive:
        systems = sorted({info.create_system for info in archive.infolist()})
    expect("create_system is 3 even where ZipInfo's default is 0",
           (0 if systems == [3] else 1, str(systems)), 0)
    chat_limit_cases()


STRICT_CUT = ("# Changelog\n\n## 2026-10-03\n\n- Added `beta.md`.\n\n"
              "## 2026-10-01\n\n- Added `alpha.md`.\n")
STRICT_LATER = ("# Changelog\n\n## 2026-10-04\n\n- Updated `alpha.md` for Tool `1.2`.\n\n"
                "## 2026-10-03\n\n- Added `beta.md`.\n\n## 2026-10-01\n\n- Added `alpha.md`.\n")
STRICT_NEXT = "# Changelog\n\n## 2026-10-06\n\n- Updated `beta.md`.\n\n" + STRICT_LATER[13:]
SEED_ROWS = "#9\n#10\n"


def commit(root, subject, when, merge=None):
    """Commit the staged tree on main; merge=side subject lands it as a real merge."""
    git(root, "add", "-A")
    if merge is None:
        git(root, "commit", "-q", "--allow-empty", "-m", subject, when=when)
    else:
        write(root, "side-marker.txt", subject + "\n")
        git(root, "add", "-A")
        git(root, "stash", "-q")
        git(root, "checkout", "-q", "-b", "side" + when[:13].replace(":", ""))
        git(root, "commit", "-q", "--allow-empty", "-m", merge, when=when)
        git(root, "checkout", "-q", "main")
        git(root, "merge", "-q", "--no-ff", "--no-commit", "side" + when[:13].replace(":", ""),
            when=when)
        git(root, "stash", "pop", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", subject, when=when)
    return git(root, "rev-parse", "HEAD")


def version(root, n):
    write(root, "VERSION", f"1.0.{n}\n")
    write(root, "plugin/plugin.json", f'{{\n  "name": "fixture",\n  "version": "1.0.{n}"\n}}\n')
    write(root, "site/llms-full.txt", f"bundle {n}\n")


def sequence(root, suite=PASSING_SUITE, tidy=False, rows13=None):
    """The staged landing sequence: a pre-seed tag v1.0.9, PR 3 (#10) seeding the ledger, PR 4
    (#11) as a real merge with a side-branch marker, the PR 2 rewrite (#12) and PR 1 (#13) as
    a squash landing, then a later same-day-free #14. Returns {pr: landing OID}."""
    root.mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "config", "gc.auto", "0")
    write(root, "tools/run_all_checks.sh", suite)
    write(root, ".github/workflows/checks.yml", WORKFLOW)
    write(root, "plugin/always-on.md", "fixture snippet\n")
    write(root, SKILL_DIR + "SKILL.md", "fixture skill\n")
    write(root, SKILL_DIR + "references/guide.md", "fixture guide\n")
    write(root, SCRIPT, "#!/bin/sh\nexit 0\n")
    (root / SCRIPT).chmod(0o755)
    write(root, "CHANGELOG.md", "# Changelog\n\n## 2026-10-01\n\n- Start (#9).\n")
    version(root, 9)
    c = {9: commit(root, "Start (#9)", "2026-10-01T12:00:00Z")}
    git(root, "tag", "v1.0.9", c[9])
    version(root, 10)
    write(root, "tools/changelog_prs.tsv", SEED_ROWS)
    c[10] = commit(root, "Merge pull request #10 from o/ledger", "2026-10-02T09:00:00Z")
    version(root, 11)
    write(root, "tools/changelog_prs.tsv", SEED_ROWS + "#11\n")
    c[11] = commit(root, "Merge pull request #11 from o/checker", "2026-10-03T10:00:00Z",
                   merge="Side work (#99)")
    version(root, 12)
    write(root, "tools/changelog_prs.tsv", SEED_ROWS + "#11\n#12\n")
    write(root, "CHANGELOG.md", STRICT_CUT)
    c[12] = commit(root, "Merge pull request #12 from o/rewrite", "2026-10-04T08:00:00Z")
    if tidy:
        c["tidy"] = commit(root, "Tidy without a suffix", "2026-10-04T09:00:00Z")
    version(root, 13)
    write(root, "tools/changelog_prs.tsv",
          SEED_ROWS + "#11\n#12\n#13\n" if rows13 is None else rows13)
    write(root, "CHANGELOG.md", STRICT_LATER)
    c[13] = commit(root, "Strict format gate (#13)", "2026-10-04T23:30:00+02:00")
    return c


def land_14(root, subject="Next change (#14)", rows="#9\n#10\n#11\n#12\n#13\n#14\n",
            when="2026-10-06T08:00:00Z", before=None):
    if before is not None:
        commit(root, before, "2026-10-05T08:00:00Z")
    version(root, 14)
    write(root, "tools/changelog_prs.tsv", rows)
    write(root, "CHANGELOG.md", STRICT_NEXT)
    return commit(root, subject, when)


def blob(root, rev, path):
    return git(root, "rev-parse", f"{rev}:{path}")


def drop_object(root, oid):
    """Make one loose object unreadable by removing it."""
    (root / ".git" / "objects" / oid[:2] / oid[2:]).unlink()


def records(tmp, root, c, *, baseline=None, cutover=None, mapping=None, name="rec"):
    """Write the private records outside the repository and return their option arguments."""
    folder = tmp / name
    folder.mkdir(exist_ok=True)
    if baseline is None:
        baseline = ('{"last_release_tag": "v1.0.9", "covered_ledger_row": 9, "seed_index": '
                    f'{{"seed_commit": "{c[10]}", "seed_ledger_blob": '
                    f'"{blob(root, c[10], "tools/changelog_prs.tsv")}", "entries": '
                    f'[{{"pr": 9, "landing_oid": "{c[9]}"}}, '
                    f'{{"pr": 10, "landing_oid": "{c[10]}"}}]}}}}')
    if cutover is None:
        cutover = f'{{"rewrite_pr": 12, "rewrite_commit": "{c[12]}"}}'
    if mapping is None:
        mapping = (f'{{"rewrite_commit": "{c[12]}", "changelog_blob": '
                   f'"{blob(root, c[12], "CHANGELOG.md")}", "entries": ['
                   f'{{"date": "2026-10-03", "path": "beta.md", "landing_oids": ["{c[11]}"]}}, '
                   f'{{"date": "2026-10-01", "path": "alpha.md", "landing_oids": ["{c[9]}"]}}]}}')
    args = []
    for option, text in (("--baseline-record", baseline), ("--cutover-record", cutover),
                         ("--cutover-mapping", mapping)):
        if text is False:
            continue
        path = folder / (option[2:] + ".json")
        path.write_text(text, encoding="utf-8")
        args += [option, str(path)]
    return args


def run_gate(root, *args, env=None):
    done = subprocess.run([sys.executable, "-I", "-B", str(GATE), "--repo", str(root), *args],
                          cwd=root, capture_output=True, text=True,
                          env=env or environment(root), timeout=600)
    return done.returncode, done.stdout + done.stderr


def migrated(root, target, tag, out, recs, *extra):
    return run_gate(root, "--target", target, "--tag", tag, "--gates-check-run", RUN,
                    "--dir", str(out), *recs, *extra)


def both(root, target, tag, out, recs):
    """Build, then full verification on the built directory."""
    built = migrated(root, target, tag, out, recs, "--build")
    if built[0]:
        return built, built
    return built, migrated(root, target, tag, out, recs)


def column_a(root, boundary, base, head, target, env=None):
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(GATE), "--print-git-pr-sets", "--repo", str(root),
         "--boundary", boundary, "--base", base, "--head", head, "--target", target],
        cwd=root, capture_output=True, env=env or environment(root), timeout=600)
    return done.returncode, done.stdout, done.stderr.decode("utf-8", "replace")


def column_b(root, rec, boundary, base, head, target, *extra):
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(GATE.parent / "check_changelog_prs.py"),
         "--print-cutover-pr-sets", "--repo", str(root), "--baseline-record", rec,
         "--boundary", boundary, "--base", base, "--head", head, "--target", target, *extra],
        cwd=root, capture_output=True, text=True, env=environment(root), timeout=600)
    return done.returncode, done.stdout + done.stderr


def comparison_cases(tmp):
    repo = tmp / "cmp"
    c = sequence(repo)
    git(repo, "tag", "v1.0.10", c[10])
    later = land_14(repo, when="2026-10-04T23:50:00Z")
    code, out, err = column_a(repo, c[10], c[12], c[13], c[13])
    lines = out.decode("ascii").splitlines()
    decoded = [json.loads(x) for x in lines]
    expect("column (a) lists PR 4, PR 2 and the squash landing in first-parent order",
           (code, err + repr(decoded)), 0,
           "'#11\\t2026-10-03\\tMerge pull request #11 from o/checker'",
           "'#12\\t2026-10-04\\tMerge pull request #12 from o/rewrite'",
           "'#13\\t2026-10-04\\tStrict format gate (#13)'",
           absent=("#99", "#14", "#10\\t"))
    expect("column (a) uses the UTC committer date across a midnight offset",
           (0 if decoded and decoded[-1].split("\t")[1] == "2026-10-04" else 1, repr(decoded)), 0)
    config = tmp / "display.gitconfig"
    config.write_text("[log]\n\tdate = local\n[format]\n\tpretty = oneline\n"
                      "[i18n]\n\tlogOutputEncoding = ISO-8859-1\n[core]\n\tquotePath = true\n")
    env = environment(repo)
    env.update(GIT_CONFIG_GLOBAL=str(config), TZ="Asia/Tokyo")
    again = column_a(repo, c[10], c[12], c[13], c[13], env=env)
    expect("column (a) is byte-identical with changed display settings and timezone",
           (0 if again[1] == out and again[0] == 0 else 1, repr(again)), 0)
    rec = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.10", '
                  '"covered_ledger_row": 10}', cutover=False, mapping=False, name="cmp-rec")
    expect("column (b) prints the pins and the ledger set for the same interval",
           column_b(repo, rec[1], c[10], c[12], c[13], c[13]), 0,
           f"boundary {c[10]}", f"target {c[13]}", "ledger-prs #11 #12 #13")
    expect("column (b) refuses a separate --seed-index and points to the record",
           column_b(repo, rec[1], c[10], c[12], c[13], c[13], "--seed-index", rec[1]), 2,
           "--baseline-record JSON object's seed_index")
    expect("column (b) refuses a ready head whose tree differs from the landing",
           column_b(repo, rec[1], c[10], c[12], c[12], c[13]), 2, "differs from the tree")
    code, out, err = column_a(repo, c[10], c[12], c[12], c[13])
    expect("column (a) exits 2 with no column when the landing tree differs from the head",
           (code, err + out.decode()), 2, "differs from the tree of the ready head",
           absent=("#11",))
    wrong = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.10", '
                    '"covered_ledger_row": 11}', cutover=False, mapping=False, name="cmp-wrong")
    expect("column (b) exits 2 for a wrong covered row",
           column_b(repo, wrong[1], c[10], c[12], c[13], c[13]), 2,
           "is not the PR recognized in the boundary subject", absent=("ledger-prs",))
    forbidden = records(tmp, repo, c, baseline=(
        '{"last_release_tag": "v1.0.10", "covered_ledger_row": 10, "seed_index": '
        f'{{"seed_commit": "{c[10]}", "seed_ledger_blob": "{c[10]}", "entries": []}}}}'),
        cutover=False, mapping=False, name="cmp-forbid")
    expect("column (b) exits 2 for an index with a committed boundary ledger",
           column_b(repo, forbidden[1], c[10], c[12], c[13], c[13]), 2, "seed_index")
    git(repo, "tag", "v1.0.11", c[11])
    expect("column (b) exits 2 for a stale published tag below a higher local tag",
           column_b(repo, rec[1], c[10], c[12], c[13], c[13]), 2,
           "is not the highest local final tag")
    git(repo, "tag", "-d", "v1.0.11")
    git(repo, "tag", "-d", "v1.0.10")
    pre = records(tmp, repo, c, cutover=False, mapping=False, name="cmp-pre")
    expect("column (b) includes the in-range indexed PR from a pre-seed boundary",
           column_b(repo, pre[1], c[9], c[12], c[13], c[13]), 0, "ledger-prs #10 #11 #12 #13")
    missing = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.9", '
                      '"covered_ledger_row": 9}', cutover=False, mapping=False, name="cmp-miss")
    expect("column (b) exits 2 for an omitted pre-seed index",
           column_b(repo, missing[1], c[9], c[12], c[13], c[13]), 2, "needs a seed_index")
    expect("a later same-day landing after the target is outside column (a)",
           (0 if lines and all(later not in x for x in lines) and len(lines) == 3 else 1,
            repr(lines)), 0)

    # Subjects with quotes, a backslash, a tab and U+2028, a duplicate number and a conflicting
    # prefix and suffix; an unmapped merge; a non-PR single-parent commit.
    odd = tmp / "odd"
    odd.mkdir()
    git(odd, "init", "-q")
    git(odd, "config", "gc.auto", "0")
    b = commit(odd, "Base (#1)", "2026-10-01T00:00:00Z")
    commit(odd, 'Say "hi" \\ and\ttab\u2028more (#5)', "2026-10-02T00:00:00Z")
    commit(odd, "Again (#5)", "2026-10-02T01:00:00Z")
    commit(odd, "Merge pull request #7 from o/x (#8)", "2026-10-02T02:00:00Z")
    commit(odd, "Plain commit", "2026-10-02T03:00:00Z")
    m = commit(odd, "Merged\tside\u2028work", "2026-10-02T04:00:00Z", merge="Side (#77)")
    code, out, err = column_a(odd, b, git(odd, "rev-parse", f"{m}^1"), m, m)
    lines = out.decode("ascii").splitlines()
    expect("column (a) escapes each subject on one ASCII line and keeps duplicates",
           (code, err + "\n".join(lines)), 0,
           '"#5\\t2026-10-02\\tSay \\"hi\\" \\\\ and\\ttab\\u2028more (#5)"',
           '"#5\\t2026-10-02\\tAgain (#5)"', '"#7\\t2026-10-02\\tMerge pull request #7 from o/x',
           f'"UNMAPPED {m}\\t2026-10-02\\tMerged\\tside\\u2028work"', absent=("Plain commit",))
    expect("column (a) prints four rows: two for #5, the prefix #7 and the unmapped merge",
           (len(lines), ""), 4)
    late = commit(odd, "Late (#9)", "@253402300800 +0000")
    code, out, err = column_a(odd, b, git(odd, "rev-parse", f"{late}^1"), late, late)
    expect("column (a) exits 2 for a committer date in year 10000 with no column",
           (code, err + out.decode()), 2, "committer timestamp outside YYYY-MM-DD range",
           late, "253402300800", absent=("#5",))
    drop_object(odd, git(odd, "rev-parse", f"{m}^2"))
    code, out, err = column_a(odd, b, git(odd, "rev-parse", f"{m}^1"), m, m)
    expect("column (a) exits 2 with no partial column when an object is unreadable",
           (code, err + out.decode()), 2, absent=('"#5',))


def release_cases(tmp):
    repo = tmp / "rel"
    c = sequence(repo)
    recs = records(tmp, repo, c)
    out = tmp / "out-pre"
    built, full = both(repo, c[13], "v1.0.13", out, recs)
    expect("build from a pre-seed, pre-cutover boundary passes", built, 0, "4 ledger pull")
    expect("full verification from that boundary passes", full, 0, OK, "is recorded, not verified")
    body = (out / "body.md").read_text() if (out / "body.md").is_file() else ""
    notes_path = out / "assets" / "RELEASE-NOTES-v1.0.13.md"
    notes = notes_path.read_text() if notes_path.is_file() else ""
    expect("the body lists exactly the ledger-derived interval PRs",
           (0, body), 0, "(4): #10, #11, #12, #13.", "record of guide additions and updates")
    expect("the notes keep the mapped interval line and the new target line only",
           (0, notes), 0, "## 2026-10-04\n\n- Updated `alpha.md` for Tool `1.2`.\n\n"
           "## 2026-10-03\n\n- Added `beta.md`.\n", absent=("2026-10-01",))
    expect("an occupied destination exits 2 and is preserved",
           migrated(repo, c[13], "v1.0.13", out, recs, "--build"), 2, "already exists")
    (out / "assets" / "llms-full.txt").write_bytes(b"changed\n")
    expect("modified output fails full verification",
           migrated(repo, c[13], "v1.0.13", out, recs), 1, "Release directory")
    expect("a short target OID exits 2 at CLI",
           migrated(repo, c[13][:12], "v1.0.13", tmp / "x1", recs, "--build"), 2, "CLI")
    expect("the retired --previous option exits 2",
           migrated(repo, c[13], "v1.0.13", tmp / "x2", recs, "--previous", "v1.0.9"), 2)
    inside = records(tmp, repo, c, name="rel-inside")
    (repo / "private.json").write_text(Path(inside[1]).read_text())
    expect("a private record inside the worktree exits 1 at location validation",
           migrated(repo, c[13], "v1.0.13", tmp / "x3",
                    ["--baseline-record", str(repo / "private.json"), *recs[2:]], "--build"),
           1, "Private input locations", "lies inside")
    (repo / "private.json").unlink()
    link_parent = tmp / "private"
    (tmp / "other" / "nested").mkdir(parents=True)
    link_parent.mkdir()
    (link_parent / "link").symlink_to(tmp / "other" / "nested")
    (tmp / "other" / "record").write_text(Path(recs[1]).read_text())
    expect("a divergent realpath exits 1 at location validation",
           migrated(repo, c[13], "v1.0.13", tmp / "x4",
                    ["--baseline-record", str(link_parent / "link" / ".." / "record"),
                     *recs[2:]], "--build"), 1, "Private input locations", "differs from")
    fifo = tmp / "baseline.fifo"
    os.mkfifo(fifo)
    expect("a FIFO baseline exits 1 at Baseline without blocking",
           migrated(repo, c[13], "v1.0.13", tmp / "x5",
                    ["--baseline-record", str(fifo), *recs[2:]], "--build"),
           1, "Baseline", "not a regular file")
    for token in ('"9"', "9.0", "9e0", "true"):
        bad = records(tmp, repo, c, baseline=Path(recs[1]).read_text().replace(
            '"covered_ledger_row": 9', f'"covered_ledger_row": {token}'), name="tok")
        built, full = both(repo, c[13], "v1.0.13", tmp / "x6", bad)
        expect(f"a baseline PR token {token} exits 1 at Baseline in build", built, 1, "Baseline")
    bad = records(tmp, repo, c, cutover=f'{{"rewrite_pr": "12", "rewrite_commit": "{c[12]}"}}',
                  name="rp")
    expect("a malformed rewrite_pr token exits 1 at Cutover and mapping",
           migrated(repo, c[13], "v1.0.13", tmp / "x7", bad, "--build"), 1,
           "Cutover and mapping")
    bad = records(tmp, repo, c, mapping=False, name="nomap")
    expect("a pre-cutover boundary without a mapping exits 1",
           migrated(repo, c[13], "v1.0.13", tmp / "x8", bad, "--build"), 1, "--cutover-mapping")
    bad = records(tmp, repo, c, cutover=f'{{"rewrite_pr": 11, "rewrite_commit": "{c[12]}"}}',
                  name="wrongpr")
    expect("a wrong rewrite PR exits 1", migrated(repo, c[13], "v1.0.13", tmp / "x9", bad,
                                                  "--build"), 1, "does not record #11")
    git(repo, "tag", "v1.0.13", c[13])
    expect("an occupied candidate tag exits 1 at Candidate tag",
           migrated(repo, c[13], "v1.0.13", tmp / "x10", recs, "--build"), 1, "Candidate tag")

    # A later strict baseline after cutover, with the rewrite-parent ledger unreadable.
    c[14] = land_14(repo)
    strict = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.13", '
                     '"covered_ledger_row": 13}', mapping=False, name="strict")
    drop_object(repo, blob(repo, c[11], "tools/changelog_prs.tsv"))
    out = tmp / "out-strict"
    built, full = both(repo, c[14], "v1.0.14", out, strict)
    expect("a later strict baseline passes build with an unreadable rewrite-parent ledger",
           built, 0, "1 ledger pull")
    expect("and passes full verification", full, 0, OK)
    notes_path = out / "assets" / "RELEASE-NOTES-v1.0.14.md"
    notes = notes_path.read_text() if notes_path.is_file() else ""
    expect("its notes hold only the byte-different target line",
           (0, notes), 0, "## 2026-10-06\n\n- Updated `beta.md`.\n", absent=("2026-10-04",))
    bad = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.13", '
                  '"covered_ledger_row": 13}', name="strictmap")
    expect("a mapping at or after cutover is refused",
           migrated(repo, c[14], "v1.0.14", tmp / "x11", bad, "--build"), 1, "refused at or after")
    git(repo, "tag", "-d", "v1.0.13")
    git(repo, "tag", "-d", "v1.0.9")
    expect("no local final tag exits 1 with the out-of-scope message",
           migrated(repo, c[14], "v1.0.14", tmp / "x12", strict, "--build"), 1,
           "The first release is out of scope.")

    # Squash form, coverage and the suite, each on its own sequence after cutover.
    for name, before, rows, code_build, code_full, needle in (
            ("missing row", None, "#9\n#10\n#11\n#12\n#13\n", 1, 1, "#14 ("),
            ("squash violation", "Tidy without a suffix", "#9\n#10\n#11\n#12\n#13\n#14\n", 0, 1,
             "Squash form")):
        r = tmp / ("seq-" + name.replace(" ", "-"))
        s = sequence(r)
        git(r, "tag", "v1.0.13", s[13])
        s[14] = land_14(r, rows=rows, before=before)
        rec = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.13", '
                      '"covered_ledger_row": 13}', mapping=False, name="seq" + name[:4])
        built = migrated(r, s[14], "v1.0.14", tmp / ("b-" + name[:4]), rec, "--build")
        full = migrated(r, s[14], "v1.0.14", tmp / ("b-" + name[:4]), rec)
        expect(f"{name}: build exit", built, code_build)
        expect(f"{name}: full verification exit", full, code_full, needle)
    for name, suite_text, code in (("failed summary", FAILING_SUITE, 1),
                                   ("missing summary", SILENT_SUITE, 2)):
        r = tmp / ("suite-" + name.replace(" ", "-"))
        s = sequence(r, suite=suite_text)
        git(r, "tag", "v1.0.13", s[13])
        s[14] = land_14(r)
        rec = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.13", '
                      '"covered_ledger_row": 13}', mapping=False, name="su" + name[:4])
        built, full = both(r, s[14], "v1.0.14", tmp / ("s-" + name[:4]), rec)
        expect(f"suite {name}: build skips the suite", built, 0)
        expect(f"suite {name}: full verification exit", full, code, "Target-tree suite")

    # Release coverage in the suite: checkout at the target, then a missing row.
    r = tmp / "cov"
    s = sequence(r)
    for name in ("check_changelog_prs.py", "release_records.py"):
        (r / "tools" / name).write_bytes((GATE.parent / name).read_bytes())
    script = str(r / "tools" / "check_changelog_prs.py")
    done = subprocess.run([sys.executable, "-I", "-B", script,
                           "--release-coverage", s[9], s[13]], cwd=r, capture_output=True,
                          text=True, env=environment(r), timeout=600)
    expect("release coverage passes at the target", (done.returncode, done.stdout), 0,
           "release coverage: 4 recognized")
    write(r, "tools/changelog_prs.tsv", SEED_ROWS + "#11\n#12\n")
    git(r, "add", "tools/changelog_prs.tsv")
    done = subprocess.run([sys.executable, "-I", "-B", script,
                           "--release-coverage", s[9], s[13]], cwd=r, capture_output=True,
                          text=True, env=environment(r), timeout=600)
    expect("release coverage fails a recognized interval PR without a row",
           (done.returncode, done.stdout), 1, "#13 (")


STRICT_RECORD = '{"last_release_tag": "v1.0.13", "covered_ledger_row": 13}'


def strict_sequence(tmp, name, **kwargs):
    """A sequence tagged v1.0.13 at #13, after cutover, with records for a release of #14."""
    r = tmp / name
    s = sequence(r, **{k: v for k, v in kwargs.items() if k in ("suite", "tidy", "rows13")})
    git(r, "tag", "v1.0.13", s[13])
    s[14] = land_14(r, **{k: v for k, v in kwargs.items()
                          if k in ("subject", "rows", "when", "before")})
    rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name=name + "-rec")
    return r, s, rec


def raw_commit(root, message, seconds):
    """Write a commit object of the staged tree whose message bytes are kept exactly, even
    when they are not UTF-8 (git commit would re-encode them), and move main to it."""
    git(root, "add", "-A")
    tree = git(root, "write-tree")
    parent = git(root, "rev-parse", "HEAD")
    who = f"fixture <fixture@example.invalid> {seconds} +0000"
    data = (f"tree {tree}\nparent {parent}\nauthor {who}\ncommitter {who}\n\n").encode() + message
    done = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=root,
                          input=data, capture_output=True, env=environment(root), timeout=60)
    assert done.returncode == 0, done.stderr
    oid = done.stdout.decode().strip()
    git(root, "update-ref", "refs/heads/main", oid)
    return oid


def more_release_cases(tmp):
    # Baseline: the tagged ledger lacks its covered row, then the tagged ledger is unreadable,
    # each alone and with a malformed rewrite_pr token.
    r = tmp / "omit"
    s = sequence(r)
    s[42] = commit(r, "Omitted row (#42)", "2026-10-05T08:00:00Z")
    git(r, "tag", "v1.0.13", s[42])
    s[14] = land_14(r, rows="#9\n#10\n#11\n#12\n#13\n#14\n#42\n")
    rec = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.13", "covered_ledger_row": 42}',
                  mapping=False, name="omit-rec")
    built, full = both(r, s[14], "v1.0.14", tmp / "omit-out", rec)
    expect("a covered row absent from the tagged ledger exits 1 at Baseline in build", built, 1,
           "Baseline", "#42 is not in the ledger")
    expect("and in full verification", migrated(r, s[14], "v1.0.14", tmp / "omit-o2", rec), 1,
           "Baseline")
    badcut = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.13", "covered_ledger_row": '
                     '42}', cutover=f'{{"rewrite_pr": 1.5, "rewrite_commit": "{s[12]}"}}',
                     mapping=False, name="omit-cut")
    drop_object(r, blob(r, s[42], "tools/changelog_prs.tsv"))
    expect("an unreadable tagged ledger exits 2 at Baseline",
           migrated(r, s[14], "v1.0.14", tmp / "omit-o3", rec, "--build"), 2, "Baseline")
    expect("an unreadable tagged ledger wins over a malformed rewrite_pr token",
           migrated(r, s[14], "v1.0.14", tmp / "omit-o4", badcut, "--build"), 2, "Baseline")

    # A malformed seed PR token wins over an unreadable rewrite-parent ledger.
    r = tmp / "seedtok"
    s = sequence(r)
    rec = records(tmp, r, s, name="seedtok-rec")
    text = Path(rec[1]).read_text().replace('{"pr": 10,', '{"pr": "10",')
    Path(rec[1]).write_text(text)
    drop_object(r, blob(r, s[11], "tools/changelog_prs.tsv"))
    expect("a malformed seed token exits 1 at Baseline before the unreadable parent ledger",
           migrated(r, s[13], "v1.0.13", tmp / "seedtok-o", rec, "--build"), 1, "Baseline",
           "seed_index.entries[1].pr")
    good = records(tmp, r, s, name="seedtok-good")
    expect("an unreadable rewrite-parent ledger with a pre-cutover boundary exits 2",
           migrated(r, s[13], "v1.0.13", tmp / "seedtok-o2", good, "--build"), 2,
           "Cutover and mapping")

    # Cutover and mapping refusals on a pre-cutover boundary.
    r = tmp / "map"
    s = sequence(r)
    side = git(r, "rev-parse", f"{s[11]}^2")
    for index, (name, kwargs, needle) in enumerate((
            ("an off-chain rewrite", {"cutover": f'{{"rewrite_pr": 12, "rewrite_commit": '
                                                 f'"{side}"}}'}, "not on the pinned"),
            ("a bad mapping pin", {"mapping": Path(records(tmp, r, s, name="map-pin")[5])
                                   .read_text().replace(blob(r, s[12], "CHANGELOG.md"), "b" * 40)},
             "changelog_blob"),
            ("a mapping key set that differs", {"mapping": (
                f'{{"rewrite_commit": "{s[12]}", "changelog_blob": '
                f'"{blob(r, s[12], "CHANGELOG.md")}", "entries": [{{"date": "2026-10-03", '
                f'"path": "beta.md", "landing_oids": ["{s[11]}"]}}]}}')}, "keys differ"),
            ("a mapping whose rewrite_commit differs", {"mapping": Path(records(
                tmp, r, s, name="map-rc")[5]).read_text().replace(
                f'"rewrite_commit": "{s[12]}"', f'"rewrite_commit": "{s[13]}"')},
             "differs from the cutover record"))):
        rec = records(tmp, r, s, name=f"map-{index}", **kwargs)
        built = migrated(r, s[13], "v1.0.13", tmp / f"map-o-{index}", rec, "--build")
        expect(f"{name} exits 1 in build", built, 1, needle)
        expect(f"{name} exits 1 in full verification",
               migrated(r, s[13], "v1.0.13", tmp / f"map-o2-{index}", rec), 1, needle)
    rec = records(tmp, r, s, name="map-before")
    expect("a target before the rewrite exits 1 at Cutover and mapping",
           migrated(r, s[11], "v1.0.11", tmp / "map-before-o", rec, "--build"), 1,
           "Cutover and mapping", "not on the pinned first-parent chain at or before")

    # The unreadable cutover changelog, alone, with a missing post-cutover row and with a squash
    # violation in the interval.
    r = tmp / "cutcl"
    s = sequence(r)
    rec = records(tmp, r, s, name="cutcl-rec")
    drop_object(r, blob(r, s[12], "CHANGELOG.md"))
    built, full = both(r, s[13], "v1.0.13", tmp / "cutcl-o", rec)
    expect("an unreadable cutover changelog exits 2 at Changelog and notes in build", built, 2,
           "Changelog and notes")
    expect("and in full verification",
           migrated(r, s[13], "v1.0.13", tmp / "cutcl-o2", rec), 2, "Changelog and notes")
    r = tmp / "cutcl-row"
    s = sequence(r, rows13=SEED_ROWS + "#11\n#12\n")
    rec = records(tmp, r, s, name="cutclr-rec")
    drop_object(r, blob(r, s[12], "CHANGELOG.md"))
    expect("a missing post-cutover row exits 1 at Ledger coverage before the unreadable blob",
           migrated(r, s[13], "v1.0.13", tmp / "cutclr-o", rec, "--build"), 1,
           "Ledger coverage", f"#13 ({s[13]})")
    r = tmp / "cutcl-sq"
    s = sequence(r, tidy=True)
    rec = records(tmp, r, s, name="cutcls-rec")
    drop_object(r, blob(r, s[12], "CHANGELOG.md"))
    expect("with a squash violation, build exits 2 at Changelog and notes",
           migrated(r, s[13], "v1.0.13", tmp / "cutcls-o", rec, "--build"), 2,
           "Changelog and notes")
    expect("and full verification exits 1 at Squash form",
           migrated(r, s[13], "v1.0.13", tmp / "cutcls-o2", rec), 1, "Squash form",
           s["tidy"])
    # The pre-boundary violation has no effect on a release from a later strict boundary.
    git(r, "tag", "v1.0.13", s[13])
    s[14] = land_14(r)
    rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="cutcls-later")
    built, full = both(r, s[14], "v1.0.14", tmp / "cutcls-o3", rec)
    expect("a squash violation strictly before the boundary has no effect", full, 0, OK)

    # Records-only target, same-day boundary and target, a separator before an intact suffix.
    r, s, rec = strict_sequence(tmp, "records-only")
    write(r, "CHANGELOG.md", STRICT_NEXT)
    version(r, 15)
    write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n#14\n#15\n")
    s[15] = commit(r, "Records only (#15)", "2026-10-07T08:00:00Z")
    git(r, "tag", "v1.0.14", s[14])
    rec = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.14", "covered_ledger_row": 14}',
                  mapping=False, name="records-only-2")
    out = tmp / "records-only-o"
    built, full = both(r, s[15], "v1.0.15", out, rec)
    expect("a records-only target passes both modes", full, 0, OK)
    notes = out / "assets" / "RELEASE-NOTES-v1.0.15.md"
    expect("its notes hold the fixed message and no dated line",
           (0, notes.read_text() if notes.is_file() else ""), 0,
           "No dated changelog lines qualify", absent=("## 2026",))
    r, s, rec = strict_sequence(tmp, "sameday", when="2026-10-04T23:00:00Z",
                                subject="Fix\u2028more (#14)")
    built, full = both(r, s[14], "v1.0.14", tmp / "sameday-o", rec)
    expect("a same-day boundary and target with a separator before the suffix pass", full, 0,
           OK)

    # A later recognized landing on the target's date.
    r = tmp / "late"
    s = sequence(r)
    rec = records(tmp, r, s, name="late-rec")
    commit(r, "Late landing (#14)", "2026-10-04T23:45:00+02:00")
    expect("a later same-day landing exits 1 at Last same-day landing",
           migrated(r, s[13], "v1.0.13", tmp / "late-o", rec, "--build"), 1,
           "Last same-day landing")

    # Malformed UTF-8: in range, and in range with an occupied candidate tag.
    r = tmp / "utf"
    s = sequence(r)
    git(r, "tag", "v1.0.13", s[13])
    bad = raw_commit(r, b"Broken \xff subject (#14)\n", 1791187200)
    s[14] = land_14(r, rows="#9\n#10\n#11\n#12\n#13\n#14\n#15\n", subject="Next change (#15)")
    version(r, 15)
    git(r, "commit", "-q", "-am", "Version (#15)", "--amend", when="2026-10-06T08:00:00Z")
    s[15] = git(r, "rev-parse", "HEAD")
    rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="utf-rec")
    expect("a malformed interval subject exits 1 with its OID",
           migrated(r, s[15], "v1.0.15", tmp / "utf-o", rec, "--build"), 1, "Ledger coverage",
           bad)
    git(r, "tag", "v1.0.15", s[15])
    expect("an occupied candidate tag takes precedence over malformed interval bytes",
           migrated(r, s[15], "v1.0.15", tmp / "utf-o2", rec, "--build"), 1, "Candidate tag")

    # The target ledger: executable, symlinked, missing and unreadable; invalid strict bytes.
    for name, change, code in (("an executable ledger", "exec", 1),
                               ("a symlinked ledger", "link", 1),
                               ("a missing ledger", "gone", 1),
                               ("invalid strict changelog bytes", "strict", 1)):
        r = tmp / ("tl-" + change)
        s = sequence(r)
        git(r, "tag", "v1.0.13", s[13])
        version(r, 14)
        write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n#14\n")
        write(r, "CHANGELOG.md", STRICT_NEXT)
        path = r / "tools" / "changelog_prs.tsv"
        if change == "exec":
            path.chmod(0o755)
        elif change == "link":
            write(r, "tools/rows.tsv", "#9\n#10\n#11\n#12\n#13\n#14\n")
            path.unlink()
            path.symlink_to("rows.tsv")
        elif change == "gone":
            path.unlink()
        else:
            write(r, "CHANGELOG.md", STRICT_NEXT + "\n")
        s[14] = commit(r, "Next change (#14)", "2026-10-06T08:00:00Z")
        rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="tl-" + change)
        built, full = both(r, s[14], "v1.0.14", tmp / ("tl-o-" + change), rec)
        expect(f"{name} at the target exits {code} in build", built, code)
        expect(f"{name} at the target exits {code} in full verification",
               migrated(r, s[14], "v1.0.14", tmp / ("tl-o2-" + change), rec), code)
    r, s, rec = strict_sequence(tmp, "tl-unread")
    drop_object(r, blob(r, s[14], "tools/changelog_prs.tsv"))
    expect("an unreadable target ledger blob exits 2",
           migrated(r, s[14], "v1.0.14", tmp / "tl-unread-o", rec, "--build"), 2)

    # A higher unpublished local tag, then naming it.
    r, s, rec = strict_sequence(tmp, "unpub")
    git(r, "tag", "v1.0.12", s[12])
    low = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.12", "covered_ledger_row": 12}',
                  mapping=False, name="unpub-low")
    expect("a higher local tag above the recorded tag exits 1 at Baseline",
           migrated(r, s[14], "v1.0.14", tmp / "unpub-o", low, "--build"), 1,
           "is not the highest local final tag")
    built, full = both(r, s[14], "v1.0.14", tmp / "unpub-o2", rec)
    expect("naming the highest local tag allows local exit 0", full, 0, OK)

    # Shallow history.
    r, s, rec = strict_sequence(tmp, "deep")
    shallow = tmp / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--no-local", str(r), str(shallow)],
                   check=True, capture_output=True, env=environment(r), timeout=120)
    expect("a shallow clone exits 2 at Source and target",
           run_gate(shallow, "--target", s[14], "--tag", "v1.0.14", "--gates-check-run", RUN,
                    "--dir", str(tmp / "shallow-o"), *rec, "--build"), 2, "Source and target")

    # The target-tree suite in-process: an unaccepted skip and a timeout.
    r, s, rec = strict_sequence(tmp, "skip", suite=SKIPPING_SUITE)
    got = check_release.suite(r, s[14], s[13])
    expect("an unaccepted SKIP exits 1", (got[0], str(got[1])), 1, "SKIP")
    r, s, rec = strict_sequence(tmp, "slow", suite="#!/usr/bin/env bash\nsleep 5\n")
    got = check_release.suite(r, s[14], s[13], timeout=1)
    expect("a suite timeout exits 2", (got[0], str(got[1])), 2, "did not complete")


def object_commit(root, tree, parent, seconds, message):
    """Write a commit object with exact message bytes without moving any ref."""
    who = f"fixture <fixture@example.invalid> {seconds} +0000"
    data = (f"tree {tree}\nparent {parent}\nauthor {who}\ncommitter {who}\n\n").encode() + message
    done = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=root,
                          input=data, capture_output=True, env=environment(root), timeout=60)
    assert done.returncode == 0, done.stderr
    return done.stdout.decode().strip()


def publisher_cases(tmp):
    """Acceptance row 8 at the checker's boundary, and column (a)'s malformed subjects."""
    r = tmp / "pub"
    s = sequence(r)
    tree = git(r, "rev-parse", f"{s[12]}^{{tree}}")
    seconds = int(git(r, "log", "-1", "--format=%ct", s[12]))
    changed = object_commit(r, tree, s[11], seconds,
                            b"Merge pull request #12 from o/rewrite-renamed\n")
    expect("the reviewed landing verifies against itself",
           run_gate(r, "--verify-landing", "--actual", s[12], "--reviewed", s[12]), 0, OK)
    expect("a landing whose subject bytes alone changed fails admission",
           run_gate(r, "--verify-landing", "--actual", changed, "--reviewed", s[12]), 1,
           "the subject bytes differ", "hold publication",
           absent=("first parent differs", "tree differs", "recognized pull request differs",
                   "UTC committer date differs"))
    write(r, "tools/release-baseline.json", '{"approved": 1}\n')
    first = commit(r, "Baseline record (#20)", "2026-10-08T08:00:00Z")
    expect("a baseline record blob equal at both commits passes",
           run_gate(r, "--compare-baseline-blob", "--rewrite", first, "--target", first), 0, OK)
    expect("a baseline record missing at the rewrite landing holds publication",
           run_gate(r, "--compare-baseline-blob", "--rewrite", s[12], "--target", first), 1,
           "is missing", "hold publication")
    write(r, "tools/release-baseline.json", '{"approved": 2}\n')
    second = commit(r, "Baseline drift (#21)", "2026-10-09T08:00:00Z")
    expect("a baseline record blob that differs holds publication",
           run_gate(r, "--compare-baseline-blob", "--rewrite", first, "--target", second), 1,
           "hold publication")
    drop_object(r, blob(r, second, "tools/release-baseline.json"))
    expect("an unreadable baseline record blob exits 2 and holds publication",
           run_gate(r, "--compare-baseline-blob", "--rewrite", first, "--target", second), 2,
           "hold publication")

    # Column (a): a malformed subject before the boundary has no effect; one in range exits 1.
    m = tmp / "malformed"
    m.mkdir()
    git(m, "init", "-q")
    git(m, "config", "gc.auto", "0")
    commit(m, "Root (#1)", "2026-10-01T00:00:00Z")
    raw_commit(m, b"Pre-boundary \xff bytes (#2)\n", 1791100800)
    b = commit(m, "Boundary (#3)", "2026-10-03T00:00:00Z")
    t = commit(m, "In range (#4)", "2026-10-04T00:00:00Z")
    code, out, err = column_a(m, b, b, t, t)
    expect("a malformed pre-boundary subject has no effect on column (a)",
           (code, err + out.decode()), 0, '"#4\\t2026-10-04\\tIn range (#4)"')
    bad = raw_commit(m, b"In range \xff bytes (#5)\n", 1791273600)
    t2 = commit(m, "Later (#6)", "2026-10-06T00:00:00Z")
    code, out, err = column_a(m, b, bad, t2, t2)
    expect("a malformed in-range subject exits 1 with its OID and no column",
           (code, err + out.decode()), 1, bad, "not strict UTF-8", absent=('"#4',))


def record_refused(name, call, needle):
    """Expect call() to raise release_records.Finding holding needle."""
    import release_records as rr
    try:
        call()
        got = (0, "accepted")
    except rr.Finding as exc:
        got = (1, str(exc))
    except Exception as exc:  # noqa: BLE001
        got = (2, f"{type(exc).__name__}: {exc}")
    expect(name, got, 1, needle)


def record_unit_cases():
    """The record parser in-process: tokens, duplicates, unknown keys, null and BOM."""
    import release_records as rr
    oid = "a" * 40
    good = f'{{"rewrite_pr": 12, "rewrite_commit": "{oid}"}}'
    accepted("a valid cutover record parses",
             lambda: rr.parse_record(good.encode(), "cutover"))
    for name, text in (
            ("a string PR", good.replace("12", '"12"')), ("a fraction", good.replace("12", "12.0")),
            ("an exponent", good.replace("12", "1e1")), ("a boolean", good.replace("12", "true")),
            ("a negative", good.replace("12", "-12")), ("a zero", good.replace("12", "0")),
            ("null", good.replace("12", "null")), ("NaN", good.replace("12", "NaN")),
            ("a duplicate key", good[:-1] + ', "rewrite_pr": 12}'),
            ("an unknown key", good[:-1] + ', "x": 1}'), ("a missing key", '{"rewrite_pr": 12}'),
            ("a short OID", good.replace(oid, oid[:39])), ("an array", "[]")):
        record_refused(f"{name} in a record is refused",
                       lambda t=text: rr.parse_record(t.encode(), "cutover"), "")
    record_refused("a BOM is refused",
                   lambda: rr.parse_record(b"\xef\xbb\xbf" + good.encode(), "cutover"),
                   "byte order mark")
    mapping = ('{"rewrite_commit": "%s", "changelog_blob": "%s", "entries": ['
               '{"date": "2026-01-02", "path": "a.md", "landing_oids": ["%s"]},'
               '{"date": "2026-01-02", "path": "a.md", "landing_oids": ["%s"]}]}'
               % (oid, oid, oid, oid))
    record_refused("a duplicate (date, path) mapping key is refused",
                   lambda: rr.parse_record(mapping.encode(), "mapping"), "repeats")


def cases(tmp):
    archive_unit_cases()
    record_unit_cases()
    comparison_cases(tmp)
    release_cases(tmp)
    more_release_cases(tmp)
    publisher_cases(tmp)


def main():
    with tempfile.TemporaryDirectory() as directory:
        cases(Path(directory))
    if FAILURES:
        print(f"  FAIL  {len(FAILURES)} of {COUNT[0]} recorded cases for the release check")
        return 1
    print(f"  ok    {COUNT[0]} recorded cases for the release check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
