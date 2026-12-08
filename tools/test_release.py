#!/usr/bin/env python3
"""Cases for the ledger-based tools/check_release.py and its shared tools/release_records.py.

Each release case builds a throwaway git repository with sequence(): a pre-seed tag v1.0.9, PR 3
(#10) seeding the private ledger, PR 4 (#11) as a real merge with a side-branch marker, the PR 2
changelog rewrite (#12), and #13 as a squash landing whose committer offset crosses midnight
UTC, each commit carrying VERSION, plugin/plugin.json, site/llms-full.txt, a strict CHANGELOG.md,
a stub tools/run_all_checks.sh and .github/workflows/checks.yml. The checker runs as the shipped
entry point under `python3 -I -B`, against real history, real blob reads and a real
`git worktree`. The private records are written outside the repository.

THE STUB SUITE: the release fixtures run a stub tools/run_all_checks.sh as the target-tree suite,
which prints a pass line, a FAIL, a SKIP or nothing, as each case needs, so the release modes'
reading of the suite's output is tested. The suite's own release section is not a stub: the
changelog-prs section of the shipped tools/run_all_checks.sh runs in a fixture with
RELEASE_BOUNDARY and RELEASE_TARGET set, with a squash violation before the boundary that the
default coverage run refuses, and must pass on pinned interval coverage alone. The release
dispatch block of the shipped .github/workflows/checks.yml runs in a fixture too, with a stub
suite: a release-check/ branch with blank or partial inputs, a checkout other than the target,
release inputs on another branch, a tag named release-check/, a complete release pair and an
ordinary manual run.

both() builds and then runs full verification on the built directory. When the build fails it
asserts that the build left no output, and full verification runs only on matching artifacts,
a copy of a clean build of the same target and tag, where refusing them at Release directory
fails the case, so a shared refusal is reported by the shared check in each mode on its own
run. No placeholder bytes are ever verified. Where the target has no clean build (its own
history or tree is what fails), the case runs full verification on its own and requires the
refusal at the shared check, before Release directory reads any directory.

THE CALLER'S LOCAL STATE (local_state_cases): a grafts file, an attributes file with
export-ignore, a filter and eol=crlf, and a local filter and core.autocrlf in the caller's
repository; each build, column (a), column (b) and the target-tree suite's checkout and
`git archive` give the same result as the same repository before the state was planted.

THE CALLER'S GIT ENVIRONMENT (hardening_cases): repository-local attributes and configuration,
inherited GIT_ variables, a per-protocol allow key, a shallow clone, a broken higher tag ref and
an interrupted install, each against the shipped entry points.

DEFERRED, with the reason for each (decisions.md call 3 tests a human or online step at the
checker's boundary with recorded inputs):

- The one-time owner comparison and its finding, the rehearsal and the approvals (the
  rehearsal row, and the substituted record in the pre-seed index row) are human steps under
  the binding owner ruling; the cases test both columns' output and exits, which are the
  inputs to that finding.
- The publisher's online checks (the published tag inventory, the run ID's successful dispatch,
  the actual cutover landing on GitHub) are online; --verify-landing and --compare-baseline-blob
  are tested at the checker's boundary on recorded commits.
- The sitemap `lastmod` comparison of correct and stale pre-boundary dates (the suite row) is
  the suite's sitemap gate, which needs the whole repository's site and is tested by
  tools/test_sitemap_lastmod.py; a release run reaches it only through the real target-tree
  suite, which these offline fixtures replace with the stub described above.
- An unreadable tag inventory combined with the malformed rewrite_pr row and the missing
  baseline row: local_final_tags is replaced in-process by one that raises Unavailable, and the
  checker's main() runs on otherwise valid inputs. The real Git case, a broken higher tag ref
  that Git warns about and skips, is in hardening_cases for otherwise valid inputs.
"""
import contextlib
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
import zipfile
from pathlib import Path

GATE = Path(__file__).resolve().parent / "check_release.py"
ROOT = GATE.parent.parent
sys.path.insert(0, str(GATE.parent))
import _archives  # noqa: E402
import check_release  # noqa: E402
import release_records  # noqa: E402

# The clean release's zips and the assets SHA256SUMS lists, in its order.
SKILL_ZIP = "secureconfig-1.0.13.zip"
PLUGIN_ZIP = "secureconfig-plugin-1.0.13.zip"
LATER_ASSETS = ("llms-full.txt", SKILL_ZIP, PLUGIN_ZIP, "RELEASE-NOTES-v1.0.13.md")
# The suffix of the plugin tarball, which the release does not ship; no asset name ends in it.
TARBALL = ".tar.gz"
SKILL_DIR = "plugin/skills/secureconfig/"
SCRIPT = SKILL_DIR + "scripts/update.sh"
OK = "  ok    "
RUN = "4242"

# The shell-block gate's pass line, which names the shellcheck version that ran.
SHELL_OK = 'echo "  ok    3 bash blocks in 2 guides parse and pass shellcheck {} at /bin/sc"\n'
# The passing stub prints the shell-block pass line and the one accepted SKIP, and a line on
# stderr before its pass line, so a check that read stderr after stdout would see the wrong last
# line.
PASSING_LINES = ('echo "  SKIP  .claude/settings.json absent; AIQT hooks are not activated"\n'
                 'echo "a note on stderr" >&2\necho\necho "All gates passed."\n')
PASSING_SUITE = '#!/usr/bin/env bash\n' + SHELL_OK.format("0.11.0") + PASSING_LINES
UNLINTED_SUITE = '#!/usr/bin/env bash\necho "  ok    fixture"\n' + PASSING_LINES
FAILING_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  fixture"\necho\n'
                 'echo "One or more gates failed."\nexit 1\n')
SKIPPING_SUITE = ('#!/usr/bin/env bash\necho "  SKIP  shellcheck is not installed"\necho\n'
                  'echo "All gates passed."\n')
SILENT_SUITE = "#!/usr/bin/env bash\nexit 0\n"
STDERR_FAIL_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  on stderr" >&2\necho\n'
                     'echo "All gates passed."\n')
# A suite killed by a signal after printing a failure summary: an interruption, not a result.
INTERRUPTED_SUITE = ('#!/usr/bin/env bash\necho "  FAIL  fixture"\necho\n'
                     'echo "One or more gates failed."\nkill -TERM "$$"\n')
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

# The target's .github/workflows/checks.yml: a stub with the trigger as checks.yml writes it,
# and the variants below, each of which replaces only its `on:` block.
WORKFLOW_HEAD = "name: Checks\n\n# A release runs this on its target.\n"
WORKFLOW_ON = ('on:\n  pull_request:\n    types: [opened, synchronize]\n  schedule:\n'
               '    - cron: "0 6 * * 1"\n  workflow_dispatch: {}\n')
WORKFLOW_TAIL = ("\npermissions:\n  contents: read\n\njobs:\n  gates:\n"
                 "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
                 "          bash tools/run_all_checks.sh\n")
WORKFLOW = WORKFLOW_HEAD + WORKFLOW_ON + WORKFLOW_TAIL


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
MISS_SEED_ROWS = "#7\n#8\n#9\n#10\n"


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


def sequence(root, suite=PASSING_SUITE, tidy=False, rows13=None, misses=False, rows11=None):
    """The staged landing sequence: a pre-seed tag v1.0.9, PR 3 (#10) seeding the ledger, PR 4
    (#11) as a real merge with a side-branch marker, the PR 2 rewrite (#12) and PR 1 (#13) as
    a squash landing, then a later same-day-free #14. Returns {pr: landing OID}.

    misses=True adds two single-parent subject misses the seed records: #7 landed as
    "Unmarked early work" before the boundary, and #8 as "Unmarked in-range work" after it and
    before #10's merge prefix, so the seed rows are MISS_SEED_ROWS. rows11 replaces the ledger
    committed at #11, the rewrite's first parent."""
    seed = MISS_SEED_ROWS if misses else SEED_ROWS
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
    c = {}
    if misses:
        c[7] = commit(root, "Unmarked early work", "2026-09-30T08:00:00Z")
    c[9] = commit(root, "Start (#9)", "2026-10-01T12:00:00Z")
    git(root, "tag", "v1.0.9", c[9])
    if misses:
        c[8] = commit(root, "Unmarked in-range work", "2026-10-01T18:00:00Z")
    version(root, 10)
    write(root, "tools/changelog_prs.tsv", seed)
    c[10] = commit(root, "Merge pull request #10 from o/ledger", "2026-10-02T09:00:00Z")
    version(root, 11)
    write(root, "tools/changelog_prs.tsv", seed + "#11\n" if rows11 is None else rows11)
    c[11] = commit(root, "Merge pull request #11 from o/checker", "2026-10-03T10:00:00Z",
                   merge="Side work (#99)")
    version(root, 12)
    write(root, "tools/changelog_prs.tsv", seed + "#11\n#12\n")
    write(root, "CHANGELOG.md", STRICT_CUT)
    c[12] = commit(root, "Merge pull request #12 from o/rewrite", "2026-10-04T08:00:00Z")
    if tidy:
        c["tidy"] = commit(root, "Tidy without a suffix", "2026-10-04T09:00:00Z")
    version(root, 13)
    write(root, "tools/changelog_prs.tsv",
          seed + "#11\n#12\n#13\n" if rows13 is None else rows13)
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


def corrupt_object(root, oid):
    """Make one loose object corrupt: its file stays, holding bytes that are not a zlib stream,
    so a copy that packs it fails, while a read of any other object does not."""
    path = root / ".git" / "objects" / oid[:2] / oid[2:]
    path.unlink()
    path.write_bytes(b"not a zlib stream\n")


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


def both(root, target, tag, out, recs, artifacts=None):
    """Build, then full verification, each its own run. A failed build must leave no output;
    one that leaves any is reported as exit 99. After a successful build full verification runs
    on that build's directory. After a failed build full verification runs only on matching
    artifacts: a copy of artifacts, which must be a clean build of the same target and tag. With
    no artifacts it does not run and full is None, so no placeholder bytes ever reach it; a
    case whose target has no clean build asserts full verification on its own, at the shared
    check, before any release directory is read."""
    built = migrated(root, target, tag, out, recs, "--build")
    if not built[0]:
        return built, migrated(root, target, tag, out, recs)
    if os.path.lexists(out):
        built = (99, f"the failed build left {out}: {built[1]}")
    if artifacts is None:
        return built, None
    matching = out.with_name(out.name + "-matching")
    shutil.copytree(artifacts, matching)
    full = migrated(root, target, tag, matching, recs)
    if "Release directory" in full[1]:
        full = (98, f"full verification refused the matching artifacts at Release directory, "
                    f"not at the shared check: {full[1]}")
    return built, full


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
    surrogate = records(tmp, repo, c, baseline='{"last_release_tag": "v1.0.10", '
                        '"covered_ledger_row": 10, "\\ud800": 1}', cutover=False, mapping=False,
                        name="cmp-surrogate")
    expect("column (b) exits 2 with a record diagnostic for a lone surrogate in a key",
           column_b(repo, surrogate[1], c[10], c[12], c[13], c[13]), 2,
           "cutover column (b) not computed: --baseline-record", "lone surrogate",
           absent=("ledger-prs", "Traceback", "UnicodeEncodeError"))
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
    # The zips: a second build gives byte-equal assets, and a publisher whose git config masks
    # every mode bit in `git archive` changes no asset, since the zips are read blob by blob
    # with no user configuration.
    again = tmp / "out-pre-again"
    migrated(repo, c[13], "v1.0.13", again, recs, "--build")
    if (out / "assets").is_dir() and (again / "assets").is_dir():
        zip_cases(repo, c[13], out, again)
    else:
        expect("both clean builds wrote their assets, so the zip cases can run", (1, ""), 0)
    masking = tmp / "masking.gitconfig"
    masking.write_text("[tar]\n\tumask = 0777\n", encoding="utf-8")
    env = environment(repo)
    env["GIT_CONFIG_GLOBAL"] = str(masking)
    masked = tmp / "out-masked"
    run_gate(repo, "--target", c[13], "--tag", "v1.0.13", "--gates-check-run", RUN, "--dir",
             str(masked), *recs, "--build", env=env)
    same = all((masked / "assets" / n).is_file() and (out / "assets" / n).is_file()
               and (out / "assets" / n).read_bytes() == (masked / "assets" / n).read_bytes()
               for n in (*LATER_ASSETS, "SHA256SUMS"))
    expect("a publisher's tar.umask of 0777 changes no asset, so the script keeps 0755",
           (0 if same else 1, str(sorted(os.listdir(masked / "assets")))
            if (masked / "assets").is_dir() else "no assets"), 0)
    worktrees = git(repo, "worktree", "list")
    expect("full verification leaves no worktree behind", (0, worktrees), 0,
           absent=("release-check.",))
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
    for index, token in enumerate(('"9"', "9.0", "9e0", "true")):
        bad = records(tmp, repo, c, baseline=Path(recs[1]).read_text().replace(
            '"covered_ledger_row": 9', f'"covered_ledger_row": {token}'), name="tok")
        x6 = tmp / f"x6-{index}"
        # The matching artifacts are the clean build of the same target and tag, which full
        # verification with the clean records accepts.
        built, full = both(repo, c[13], "v1.0.13", x6, bad, artifacts=again)
        expect(f"a baseline PR token {token} exits 1 at Baseline in build", built, 1, "Baseline")
        expect(f"a baseline PR token {token} exits 1 at Baseline in full verification of the "
               "matching artifacts", full, 1, "Baseline", absent=("Release directory",))
        expect(f"a baseline PR token {token}: full verification did not run on the failed "
               "build's absent output",
               (0 if not os.path.lexists(x6) and (tmp / f"x6-{index}-matching").is_dir() else 1,
                str(x6)), 0)
    expect("the matching artifacts pass full verification with the clean records",
           migrated(repo, c[13], "v1.0.13", tmp / "x6-0-matching", recs), 0, OK)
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

    # Cutover and mapping refusals on a pre-cutover boundary. The target has a clean build with
    # the clean records, so full verification runs on a copy of it: matching artifacts, never a
    # nonexistent directory, and each failed build must leave no output.
    r = tmp / "map"
    s = sequence(r)
    map_clean = tmp / "map-clean"
    expect("a clean build for the mapping refusals passes",
           migrated(r, s[13], "v1.0.13", map_clean, records(tmp, r, s, name="map-clean-rec"),
                    "--build"), 0, OK)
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
        out = tmp / f"map-o-{index}"
        built, full = both(r, s[13], "v1.0.13", out, rec, artifacts=map_clean)
        expect(f"{name} exits 1 in build", built, 1, needle)
        expect(f"{name}: the failed build leaves no output",
               (1 if os.path.lexists(out) else 0, str(out)), 0)
        expect(f"{name} exits 1 in full verification of the matching artifacts", full, 1,
               needle, absent=("Release directory",))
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
                               ("a ledger with a malformed row", "rows", 1),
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
        elif change == "rows":
            write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n#014\n#14\n")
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
    # Subjects Git's %s shows as the reviewed subject: one trailing space, and the subject
    # reflowed over two lines. Admission compares the commit objects' raw subject bytes.
    for name, message in (("one trailing space", b"Merge pull request #12 from o/rewrite \n"),
                          ("a reflowed subject", b"Merge pull request #12\nfrom o/rewrite\n")):
        spaced = object_commit(r, tree, s[11], seconds, message)
        shown = git(r, "log", "-1", "--format=%s", spaced) == git(r, "log", "-1", "--format=%s",
                                                                   s[12])
        expect(f"git's %s shows the landing with {name} as the reviewed subject",
               (0 if shown else 1, git(r, "log", "-1", "--format=%s", spaced)), 0)
        expect(f"a landing whose subject has {name} fails admission on the exact bytes",
               run_gate(r, "--verify-landing", "--actual", spaced, "--reviewed", s[12]), 1,
               "the subject bytes differ", "hold publication",
               absent=("first parent differs", "tree differs",
                       "recognized pull request differs", "UTC committer date differs"))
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
    # An escaped lone surrogate decodes to a string no strict UTF-8 text holds; in an unknown
    # key it once crashed the key sort with UnicodeEncodeError.
    for name, text in (("an unknown key", good[:-1] + ', "\\ud800": 1}'),
                       ("a known key's value", good.replace(oid, "\\udc00" + oid[1:])),
                       ("a nested key", '{"last_release_tag": "v1.0.9", "covered_ledger_row": 9,'
                        ' "seed_index": {"\\udfff": 1}}')):
        record_refused(f"a lone surrogate escape in {name} is refused",
                       lambda t=text: rr.parse_record(t.encode(),
                                                      "baseline" if "seed" in t else "cutover"),
                       "lone surrogate")


# Check 1's strict line model: the workflow texts it accepts and the ones it refuses, with the
# reason each refusal gives. dispatch_model_cases() runs them in-process.
DISPATCH_ACCEPTED = [
    ("a bare `workflow_dispatch:` with a comment",
     workflow("on:  # triggers\n  pull_request:\n  workflow_dispatch:  # on demand\n")),
    ("`workflow_dispatch:` with a nested block mapping",
     workflow("on:\n  workflow_dispatch:\n    inputs:\n      reason:\n"
              "        description: why\n  pull_request:\n")),
    ("CRLF line endings and a leading ---", "---\r\n" + WORKFLOW.replace("\n", "\r\n")),
    ("the word `uses` in a block scalar and a quoted `\"uses\"` key",
     WORKFLOW + "      - \"uses\": ./local\n      - run: |\n          echo uses\n"),
    ("block sequences at their key's own column and nested deeper",
     workflow("on:\n  schedule:\n  - cron: \"0 6 * * 1\"\n  pull_request:\n    types:\n"
              "    - opened\n    - - nested\n      - key: value\n        other: value\n"
              "  workflow_dispatch:\n    inputs:\n      kind:\n        options:\n"
              "        - quick\n")),
    ("a key of 1,024 characters",
     workflow("on:\n  workflow_dispatch: {}\n  " + "k" * 1024 + ": x\n")),
    ("a flow sequence of names using every character it reads",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n"
              "    types: [Opened_1, a.b/c-d, 9]  # c\n")),
]
DISPATCH_REFUSED = [
    ("no workflow_dispatch key",
     workflow("on:\n  pull_request:\n  schedule:\n    - cron: \"0 6 * * 1\"\n"),
     "the top-level `on:` has no `workflow_dispatch` key"),
    ("the key only nested under another trigger",
     workflow("on:\n  pull_request:\n    workflow_dispatch: {}\n"),
     "`workflow_dispatch` is a key only at line 6, which is not directly under"),
    ("the key only at the top level, beside `on:`",
     workflow("on:\n  pull_request:\nworkflow_dispatch: {}\n"),
     "`workflow_dispatch` is a key only at line 6, which is not directly under"),
    ("the key only in a comment",
     workflow("on:\n  pull_request:\n  # workflow_dispatch: {}\n"),
     "`workflow_dispatch` appears only in a comment or a scalar, first at line 6"),
    ("the key only in a string",
     workflow("on:\n  pull_request:\n    types: \"workflow_dispatch\"\n"),
     "`workflow_dispatch` appears only in a comment or a scalar, first at line 6"),
    ("`on:` as a plain string", workflow("on: workflow_dispatch\n"),
     "line 4: the top-level `on:` is a plain string, 'workflow_dispatch', not a block mapping"),
    ("`on:` as a quoted string", workflow("on: \"workflow_dispatch\"\n"),
     "the top-level `on:` is a quoted string"),
    ("`on:` as a flow sequence", workflow("on: [pull_request, workflow_dispatch]\n"),
     "the top-level `on:` is a flow sequence"),
    ("`on:` as a flow mapping", workflow("on: {}\n"),
     "line 4: the top-level `on:` is a flow mapping, '{}', not a block mapping"),
    ("`on:` as an indented block sequence",
     workflow("on:\n  - pull_request\n  - workflow_dispatch\n"),
     "line 5: the top-level `on:` holds a block sequence"),
    ("`on:` as a block sequence at column 0",
     workflow("on:\n- pull_request\n- workflow_dispatch\n"),
     "line 5: the top-level `on:` holds a block sequence"),
    ("`on:` as a block scalar", workflow("on: |\n  workflow_dispatch\n"),
     "the top-level `on:` is a block scalar"),
    ("`on:` with nothing beneath it", workflow("on:\n"),
     "line 4: the top-level `on:` has nothing beneath it"),
    ("`on:` with nothing beneath it before a second `on:`",
     workflow("on:\nname: x\non:\n  workflow_dispatch: {}\n"),
     "line 4: the top-level `on:` has nothing beneath it"),
    ("no top-level `on:`", workflow(""), "there is no top-level `on:` key"),
    ("a second top-level `on:`",
     workflow("on:\n  workflow_dispatch: {}\non:\n  pull_request:\n"),
     "line 6: a second top-level `on:` key; the first is at line 4"),
    ("a double-quoted `on` key", workflow("\"on\":\n  workflow_dispatch: {}\n"),
     "the top-level key is written '\"on\"'; only the plain key `on` is read"),
    ("an `on` key in another case", workflow("On:\n  workflow_dispatch: {}\n"),
     "the top-level key is written 'On'; only the plain key `on` is read"),
    ("a double-quoted `workflow_dispatch` key",
     workflow("on:\n  \"workflow_dispatch\": {}\n"),
     "the key under `on:` is written '\"workflow_dispatch\"'; only the plain key"),
    ("a single-quoted `workflow_dispatch` key",
     workflow("on:\n  'workflow_dispatch':\n"),
     "the key under `on:` is written \"'workflow_dispatch'\"; only the plain key"),
    ("a `workflow_dispatch` key in another case",
     workflow("on:\n  Workflow_Dispatch: {}\n"),
     "the key under `on:` is written 'Workflow_Dispatch'"),
    ("a second `workflow_dispatch` key",
     workflow("on:\n  workflow_dispatch:\n  workflow_dispatch: {}\n"),
     "line 6: a second `workflow_dispatch:` under `on:`; the first is at line 5"),
    ("`workflow_dispatch:` with a plain value", workflow("on:\n  workflow_dispatch: true\n"),
     "`workflow_dispatch:` under `on:` is a plain string, 'true'; only no value"),
    ("`workflow_dispatch:` with a flow sequence",
     workflow("on:\n  workflow_dispatch: [inputs]\n"),
     "`workflow_dispatch:` under `on:` is a flow sequence, '[inputs]'; only no value"),
    ("`workflow_dispatch:` holding a block sequence",
     workflow("on:\n  workflow_dispatch:\n    - inputs\n"),
     "line 6: `workflow_dispatch:` holds a block sequence"),
    ("an anchor on `on:`", workflow("on: &triggers\n  workflow_dispatch: {}\n"),
     "line 4 is outside the forms this check reads (an anchor"),
    ("a top level indented past column 0", "  on:\n    workflow_dispatch: {}\n",
     "line 1: the document's top level is not a block mapping at column 0"),
    ("a second document", WORKFLOW + "---\non:\n  pull_request:\n",
     "a YAML directive or document marker"),
    ("a lone CR", workflow("on:\n  workflow_dispatch: {}\r  pull_request:\n"),
     "line 5 has the character U+000D, which is outside the forms this check reads"),
    ("a key dedenting below `inputs:` to a column no mapping opened",
     workflow("on:\n  workflow_dispatch:\n      inputs:\n    bogus:\n"),
     "line 7 is outside the forms this check reads (its indentation, column 5, is not "
     "that of any block mapping or sequence still open there)"),
    ("a key dedenting below a flow `inputs:` to a column no mapping opened",
     workflow("on:\n  workflow_dispatch:\n      inputs: {}\n    foo: {}\n"),
     "line 6: `inputs:` under `workflow_dispatch:` is a flow mapping, '{}'; only a block "
     "mapping beneath it is read"),
    ("a key dedenting below a block `inputs:` to a column no mapping opened",
     workflow("on:\n  workflow_dispatch:\n      inputs:\n        a: {}\n    foo: {}\n"),
     "line 8 is outside the forms this check reads (its indentation, column 5, is not"),
    ("a key in a job dedenting to a column no mapping opened",
     WORKFLOW_HEAD + "on:\n  workflow_dispatch: {}\n\njobs:\n  gates:\n    a: 1\n   b: 2\n",
     "line 10 is outside the forms this check reads (its indentation, column 4, is not"),
    ("a key under `on:` less indented than the first",
     workflow("on:\n    workflow_dispatch: {}\n  pull_request:\n"),
     "line 6 is less indented than the first key under `on:`, at column 5"),
    ("a key under `on:` deeper than a key with a value",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request: x\n    types: [opened]\n"),
     "line 7: a scalar from an earlier line continues onto this more indented line"),
    ("a key after `on:` deeper than a key with a value",
     workflow("on:\n  workflow_dispatch: {}\nconcurrency: x\n  group: y\n"),
     "line 7: a scalar from an earlier line continues onto this more indented line"),
    ("a line that is neither a key nor a sequence entry",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    opened\n"),
     "line 7 is outside the forms this check reads (a line that is neither a key nor"),
    ("a sequence entry among the keys under `on:`",
     workflow("on:\n  workflow_dispatch: {}\n  - pull_request\n"),
     "line 6: a sequence entry among the keys of the top-level `on:`"),
    ("a sequence entry among a deeper mapping's keys",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: [opened]\n    - x\n"),
     "line 8 is outside the forms this check reads (a sequence entry among the keys of "
     "a block mapping)"),
    ("a key among a block sequence's entries",
     workflow("on:\n  workflow_dispatch: {}\n  schedule:\n    - cron: x\n    other: y\n"),
     "line 8 is outside the forms this check reads (a key among the entries of a block "
     "sequence)"),
    ("a sequence entry at the top level", WORKFLOW_HEAD + "- x\n" + WORKFLOW_ON,
     "line 4: the document's top level is not a block mapping"),
    ("`on:` with nothing beneath it at the end of the file", WORKFLOW_HEAD + "on:\n",
     "line 4: the top-level `on:` has nothing beneath it"),
    ("a block scalar line less indented than its content but more than its key",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: |\n        opened\n"
              "      closed\n"),
     "line 9 is outside the forms this check reads (a line less indented than its "
     "block scalar's content but more than the key or dash that opened it)"),
    ("a blank line before a block scalar's content holding more spaces than it",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    types: |\n          \n"
              "        opened\n"),
     "line 8 is outside the forms this check reads (a blank line at the start of a "
     "block scalar holding more spaces"),
    ("a block scalar header with an indentation indicator",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request: |2\n    x\n"),
     "line 6 is outside the forms this check reads (a block scalar header with an "
     "indentation indicator"),
    ("a key other than `inputs:` under `workflow_dispatch:`",
     workflow("on:\n  workflow_dispatch:\n    bogus: 1\n"),
     "line 6: the key under `workflow_dispatch:` is written 'bogus'; only the plain key "
     "`inputs` is read there"),
    ("a quoted `inputs` key under `workflow_dispatch:`",
     workflow("on:\n  workflow_dispatch:\n    \"inputs\": {}\n"),
     "line 6: the key under `workflow_dispatch:` is written '\"inputs\"'"),
    ("a second `inputs:` under `workflow_dispatch:`",
     workflow("on:\n  workflow_dispatch:\n    inputs:\n      a: {}\n    inputs:\n"),
     "line 8: a second `inputs:` under `workflow_dispatch:`; the first is at line 6"),
    ("`inputs:` with a plain value", workflow("on:\n  workflow_dispatch:\n    inputs: foo\n"),
     "line 6: `inputs:` under `workflow_dispatch:` is a plain string, 'foo'; only a block "
     "mapping beneath it is read"),
    ("`inputs:` with a block scalar",
     workflow("on:\n  workflow_dispatch:\n    inputs: |\n      a\n"),
     "line 6: `inputs:` under `workflow_dispatch:` is a block scalar"),
    ("`inputs:` with nothing beneath it before another key",
     workflow("on:\n  workflow_dispatch:\n    inputs:\n  pull_request:\n"),
     "line 6: `inputs:` under `workflow_dispatch:` has nothing beneath it"),
    ("`inputs:` with nothing beneath it at the end of the file",
     WORKFLOW_HEAD + "on:\n  workflow_dispatch:\n    inputs:\n  # end\n",
     "line 6: `inputs:` under `workflow_dispatch:` has nothing beneath it"),
    ("`inputs:` holding a block sequence",
     workflow("on:\n  workflow_dispatch:\n    inputs:\n      - a\n"),
     "line 7: `inputs:` under `workflow_dispatch:` holds a block sequence"),
    ("`inputs:` holding a block sequence at its own column",
     workflow("on:\n  workflow_dispatch:\n    inputs:\n    - a\n"),
     "line 7: `inputs:` under `workflow_dispatch:` holds a block sequence"),
    ("`workflow_dispatch:` holding a block sequence at its own column",
     workflow("on:\n  workflow_dispatch:\n  - inputs\n"),
     "line 6: `workflow_dispatch:` holds a block sequence"),
    ("a tab", workflow("on:\n  workflow_dispatch: {}\n  pull_request:\t{}\n"),
     "line 6 is outside the forms this check reads (a tab"),
    ("a quoted key that is not a plain name",
     workflow("on:\n  workflow_dispatch: {}\n  \"pull request\": {}\n"),
     "line 6 is outside the forms this check reads (a quoted key that is not a plain"),
    ("an alias", workflow("on:\n  workflow_dispatch: *trigger\n"),
     "line 5 is outside the forms this check reads (an alias (*)"),
    ("a tag", workflow("on:\n  workflow_dispatch: !!map {}\n"),
     "line 5 is outside the forms this check reads (a tag (!)"),
    ("a sequence entry on its key's line", valued("- opened"),
     FORMS_6 + "a value starting with '-'"),
    ("a quoted scalar running past its line", valued("\"opened"),
     FORMS_6 + "a quoted scalar that runs past"),
    ("text after a flow collection", workflow("on:\n  workflow_dispatch: {} x\n"),
     "line 5 is outside the forms this check reads (text follows a flow collection"),
    ("text after a quoted scalar", valued("\"opened\" x"),
     FORMS_6 + "text follows a quoted scalar"),
    ("a plain scalar holding ': '", valued("a: b"),
     FORMS_6 + "a plain scalar holding ': '"),
    ("a plain scalar ending in ':'", valued("value:"),
     FORMS_6 + "a plain scalar holding ': ' or ending in ':'"),
    ("a '#' in a plain scalar with no space before it", valued("a#b"),
     FORMS_6 + "a '#' in a plain scalar with no space before it"),
    ("a '#' right after a closed quoted scalar", valued("'x'#c"),
     FORMS_6 + "text follows a quoted scalar"),
    ("a '#' right after `{}`", workflow("on:\n  workflow_dispatch: {}#c\n"),
     "line 5 is outside the forms this check reads (text follows a flow collection"),
    ("a '#' right after a flow sequence", valued("[a]#c"),
     FORMS_6 + "text follows a flow collection"),
    ("a backslash in a double-quoted value", valued("\"\\q\""),
     FORMS_6 + "a backslash in a double-quoted scalar"),
    ("a backslash in a double-quoted sequence entry",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request:\n    - \"C:\\dir\"\n"),
     "line 7 is outside the forms this check reads (a backslash in a double-quoted scalar"),
    ("a backslash in a double-quoted key",
     workflow("on:\n  workflow_dispatch: {}\n  \"a\\b\": x\n"),
     FORMS_6 + "a backslash in a double-quoted scalar"),
    ("a plain key of 1,025 characters",
     workflow("on:\n  workflow_dispatch: {}\n  " + "k" * 1025 + ": x\n"),
     FORMS_6 + "a key spanning 1025 characters before its ':', more than the 1,024"),
    ("a quoted key spanning 1,025 characters with the spaces before its ':'",
     workflow("on:\n  workflow_dispatch: {}\n  \"" + "k" * 1020 + "\"   : x\n"),
     FORMS_6 + "a key spanning 1025 characters before its ':'"),
    *[(f"the character U+{c:04X}",
       workflow("on:\n  workflow_dispatch: {}\n  # a" + chr(c) + "b\n"),
       f"line 6 has the character U+{c:04X}, which is outside the forms this check reads")
      for c in (0x00, 0x7F, 0x85, 0x2028, 0x2029, 0xFEFF, 0xFFFE, 0xFFFF)],
    ("a directive", "%YAML 1.2\n---\n" + WORKFLOW,
     "line 1: a YAML directive or document marker"),
    ("a `...` marker", WORKFLOW + "...\n", "line 20: a YAML directive or document marker"),
    ("a `...` marker with a comment", WORKFLOW + "... # end\n",
     "line 20: a YAML directive or document marker"),
    ("a leading `---` with a comment", "--- # c\n" + WORKFLOW,
     "line 1: a YAML directive or document marker"),
    ("an indented leading `---`", "  ---\n" + WORKFLOW,
     "line 1: a YAML directive or document marker"),
    ("a second leading `---`", "---\n---\n" + WORKFLOW,
     "line 2: a YAML directive or document marker"),
    *[(f"a value starting with {start!r}", valued(start),
       FORMS_6 + f"a value starting with {start[0]!r}")
      for start in ("?x", "%x", "@x", "`x", ",x", "]x", "}x", "-", ": x", ":")],
    *[(f"the flow collection {flow!r}", valued(flow), FORMS_6 + FLOW_REFUSED)
      for flow in ("[a,,b]", "[a, , b]", "[, a]", "[a, ]", "[- a]", "[]", "[a,b]",
                   "[a,  b]", "[ a]", "[a ]", "[\"a\"]", "['a']", "[a #b]", "[a, [b]]",
                   "[a: b]", "[.a]", "[-a]", "[a b]", "[a, b", "[*opened]", "[\"opened]",
                   "{a: b: c}", "{\"a\" \"b\"}", "{: }", "{ }", "{a: [b,,c]}", "{a: b}",
                   "{]", "{")],
    ("a flow sequence over two lines",
     workflow("on:\n  workflow_dispatch: {}\n  pull_request: [a,\n    b]\n"),
     FORMS_6 + FLOW_REFUSED),
    ("`on:` as a non-empty flow mapping", workflow("on: {workflow_dispatch: {}}\n"),
     "line 4 is outside the forms this check reads (" + FLOW_REFUSED),
]


def epoch(text):
    """Epoch seconds of an ISO time ending in Z."""
    return int(datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


def hash_object(root, data):
    """Write data as a blob and return its OID."""
    done = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=root, input=data,
                          capture_output=True, env=environment(root), timeout=60)
    assert done.returncode == 0, done.stderr
    return done.stdout.decode().strip()


def seed_baseline(root, c, prs, tag="v1.0.9", covered=9):
    """A baseline record whose seed index maps each of prs to its landing in c, pinned to the
    ledger blob at #10's seed commit."""
    entries = ", ".join(f'{{"pr": {pr}, "landing_oid": "{c[pr]}"}}' for pr in prs)
    return (f'{{"last_release_tag": "{tag}", "covered_ledger_row": {covered}, "seed_index": '
            f'{{"seed_commit": "{c[10]}", "seed_ledger_blob": '
            f'"{blob(root, c[10], "tools/changelog_prs.tsv")}", "entries": [{entries}]}}}}')


def read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def seed_cases(tmp):
    """A pre-seed index with two single-parent subject misses, #7 before the boundary and #8 in
    range before #10's merge prefix; omitted, incomplete and forbidden indexes."""
    r = tmp / "miss"
    c = sequence(r, misses=True)
    rec = records(tmp, r, c, baseline=seed_baseline(r, c, (7, 8, 9, 10)), name="miss-rec")
    code, out, err = column_a(r, c[9], c[12], c[13], c[13])
    rows = out.decode("ascii").splitlines()
    expect("column (a) supplies no row for either unmarked single-parent commit",
           (code, err + "\n".join(rows)), 0, '"#10\\t', '"#13\\t',
           absent=("Unmarked", c[8], c[7]))
    expect("column (b) includes the in-range indexed #8 and not the pre-boundary #7",
           column_b(r, rec[1], c[9], c[12], c[13], c[13]), 0,
           "ledger-prs #8 #10 #11 #12 #13")
    out_dir = tmp / "miss-out"
    built, full = both(r, c[13], "v1.0.13", out_dir, rec)
    expect("a release over the in-range subject miss passes build", built, 0, "5 ledger pull")
    expect("and full verification", full, 0, OK)
    expect("its body lists the in-range indexed PR and not the pre-boundary one",
           (0, read(out_dir / "body.md")), 0, "(5): #8, #10, #11, #12, #13.", absent=("#7",))
    incomplete = seed_baseline(r, c, (7, 9, 10))
    for word, baseline, needles in (
            ("omitted", '{"last_release_tag": "v1.0.9", "covered_ledger_row": 9}',
             ("Baseline", "seed_index is required")),
            ("incomplete", incomplete,
             ("Ledger coverage", "does not cover the seed rows exactly", "missing #8"))):
        bad = records(tmp, r, c, baseline=baseline, name="miss-" + word)
        # The matching artifacts are out_dir, the clean build of the same target and tag.
        built, full = both(r, c[13], "v1.0.13", tmp / ("miss-o-" + word), bad, artifacts=out_dir)
        expect(f"an {word} seed index exits 1 in build", built, 1, *needles)
        expect(f"an {word} seed index exits 1 in full verification", full, 1, *needles)
    bad = records(tmp, r, c, baseline=incomplete, cutover=False, mapping=False,
                  name="miss-incomplete-b")
    expect("an incomplete seed index exits 2 in column (b)",
           column_b(r, bad[1], c[9], c[12], c[13], c[13]), 2, "does not cover the seed rows",
           absent=("ledger-prs",))
    git(r, "tag", "v1.0.10", c[10])
    forbid = records(tmp, r, c, baseline=seed_baseline(r, c, (7, 8, 9, 10), "v1.0.10", 10),
                     name="miss-forbid")
    built, full = both(r, c[13], "v1.0.13", tmp / "miss-o-forbid", forbid, artifacts=out_dir)
    expect("a seed index with a committed boundary ledger exits 1 at Baseline in build", built,
           1, "Baseline", "forbidden")
    expect("and in full verification", full, 1, "Baseline", "forbidden")


def boundary_cases(tmp):
    """A nonfresh rewrite row; releases from a later pre-cutover boundary and from the cutover."""
    r = tmp / "nonfresh"
    c = sequence(r, rows11=SEED_ROWS + "#11\n#12\n")
    rec = records(tmp, r, c, name="nonfresh-rec")
    built, full = both(r, c[13], "v1.0.13", tmp / "nonfresh-o", rec)
    expect("a nonfresh rewrite row exits 1 at Cutover and mapping in build", built, 1,
           "Cutover and mapping", "not a fresh row")
    expect("both() runs no full verification after a failed build without matching artifacts",
           (0 if full is None else 1, repr(full)), 0)
    # This target's own history fails, so it has no clean build; full verification runs on its
    # own and refuses at the shared check, before any release directory is read.
    expect("and in full verification",
           migrated(r, c[13], "v1.0.13", tmp / "nonfresh-o2", rec), 1, "Cutover and mapping",
           "not a fresh row", absent=("Release directory",))

    r = tmp / "bounds"
    c = sequence(r)
    git(r, "tag", "v1.0.11", c[11])
    mapping = (f'{{"rewrite_commit": "{c[12]}", "changelog_blob": '
               f'"{blob(r, c[12], "CHANGELOG.md")}", "entries": ['
               f'{{"date": "2026-10-03", "path": "beta.md", "landing_oids": '
               f'["{c[11]}", "{c[12]}"]}}, '
               f'{{"date": "2026-10-01", "path": "alpha.md", "landing_oids": ["{c[9]}"]}}]}}')
    rec = records(tmp, r, c, baseline='{"last_release_tag": "v1.0.11", "covered_ledger_row": 11}',
                  mapping=mapping, name="bounds-pre")
    out = tmp / "bounds-pre-o"
    built, full = both(r, c[13], "v1.0.13", out, rec)
    expect("a later pre-cutover boundary with contributors on both sides passes build", built, 0,
           "2 ledger pull")
    expect("and full verification", full, 0, OK)
    expect("its notes keep the mapped line with an interval contributor and the new line",
           (0, read(out / "assets" / "RELEASE-NOTES-v1.0.13.md")), 0,
           "## 2026-10-04\n\n- Updated `alpha.md` for Tool `1.2`.\n\n"
           "## 2026-10-03\n\n- Added `beta.md`.\n", absent=("## 2026-10-01",))
    expect("its body lists the interval PRs after the boundary", (0, read(out / "body.md")), 0,
           "(2): #12, #13.")
    git(r, "tag", "v1.0.12", c[12])
    rec = records(tmp, r, c, baseline='{"last_release_tag": "v1.0.12", "covered_ledger_row": 12}',
                  mapping=False, name="bounds-cut")
    out = tmp / "bounds-cut-o"
    built, full = both(r, c[13], "v1.0.13", out, rec)
    expect("a release from the cutover boundary passes build", built, 0, "1 ledger pull")
    expect("and full verification", full, 0, OK)
    expect("its notes hold only the line new since the cutover changelog",
           (0, read(out / "assets" / "RELEASE-NOTES-v1.0.13.md")), 0,
           "## 2026-10-04\n\n- Updated `alpha.md` for Tool `1.2`.\n", absent=("## 2026-10-03",))
    expect("its body lists only #13", (0, read(out / "body.md")), 0, "(1): #13.")


def target_cases(tmp):
    """Malformed UTF-8 at the target and on later landings, an absent VERSION and output write
    failures."""
    r = tmp / "utf-target"
    s = sequence(r)
    git(r, "tag", "v1.0.13", s[13])
    version(r, 14)
    write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n#14\n")
    write(r, "CHANGELOG.md", STRICT_NEXT)
    target = raw_commit(r, b"Broken \xff target (#14)\n", epoch("2026-10-06T08:00:00Z"))
    rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="utf-target-rec")
    built, _ = both(r, target, "v1.0.14", tmp / "utf-target-o", rec)
    expect("a malformed target subject exits 1 at Target identity with its OID in build", built,
           1, "Target identity", target, "not strict UTF-8")
    # The target itself fails, so it has no clean build; full verification runs on its own.
    expect("and in full verification",
           migrated(r, target, "v1.0.14", tmp / "utf-target-o2", rec), 1, "Target identity",
           target, absent=("Release directory",))

    r, s, rec = strict_sequence(tmp, "utf-later")
    # The clean build of the same target and tag, made before the later landings exist.
    clean = tmp / "utf-later-clean"
    expect("the target builds cleanly before the later same-day landings",
           migrated(r, s[14], "v1.0.14", clean, rec, "--build"), 0)
    late = commit(r, "Later landing (#15)", "2026-10-06T10:00:00Z")
    broken = raw_commit(r, b"Broken \xff later (#16)\n", epoch("2026-10-06T12:00:00Z"))
    built, full = both(r, s[14], "v1.0.14", tmp / "utf-later-o", rec, artifacts=clean)
    expect("a malformed later same-day subject after a recognized one exits 1 naming the "
           "malformed commit in build", built, 1, "Last same-day landing", broken,
           "not strict UTF-8", absent=(f"{late} lands",))
    expect("and in full verification", full, 1, "Last same-day landing", broken)

    r, s, rec = strict_sequence(tmp, "utf-nextday")
    raw_commit(r, b"Broken \xff next day (#16)\n", epoch("2026-10-07T12:00:00Z"))
    built, full = both(r, s[14], "v1.0.14", tmp / "utf-nextday-o", rec)
    expect("a malformed subject on a later date is not read, so build passes", built, 0)
    expect("and full verification passes", full, 0, OK)

    r = tmp / "nover"
    s = sequence(r)
    git(r, "tag", "v1.0.13", s[13])
    version(r, 14)
    write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n#14\n")
    write(r, "CHANGELOG.md", STRICT_NEXT)
    (r / "VERSION").unlink()
    s[14] = commit(r, "Next change (#14)", "2026-10-06T08:00:00Z")
    rec = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="nover-rec")
    built, _ = both(r, s[14], "v1.0.14", tmp / "nover-o", rec)
    expect("a VERSION confirmed absent at the target exits 1 in build", built, 1,
           "Workflow and versions", "VERSION")
    # The target's tree lacks VERSION, so it has no clean build; full verification runs alone.
    expect("and in full verification",
           migrated(r, s[14], "v1.0.14", tmp / "nover-o2", rec), 1, "Workflow and versions",
           "VERSION", absent=("Release directory",))

    r, s, rec = strict_sequence(tmp, "wfail")
    blocker = tmp / "blocker"
    blocker.write_text("a file, not a directory\n", encoding="utf-8")
    expect("an output directory that cannot be created exits 2 at Installation",
           migrated(r, s[14], "v1.0.14", blocker / "out", rec, "--build"), 2, "Installation")
    half = tmp / "half-written"
    try:
        check_release.install(half, {"files": [("sub/asset", b"x")], "body": b"body\n"})
        got = (0, "installed")
    except release_records.Unavailable as exc:
        got = (2, str(exc))
    expect("a write failure while staging exits 2 and leaves no output",
           (got[0] if not os.path.lexists(half) else 99, got[1]), 2, "could not be written")


def inventory_cases(tmp):
    """An unreadable tag inventory exits 2 at Candidate tag, ahead of a malformed rewrite_pr
    token or a missing baseline record. The module docstring says why the inventory read is
    replaced in-process."""
    r, s, rec = strict_sequence(tmp, "inventory")
    bad_cut = records(tmp, r, s, baseline=STRICT_RECORD, mapping=False, name="inventory-cut",
                      cutover=f'{{"rewrite_pr": "12", "rewrite_commit": "{s[12]}"}}')

    def unreadable(root):
        raise release_records.Unavailable("git for-each-ref failed: the inventory is unreadable")

    kept = check_release.local_final_tags
    check_release.local_final_tags = unreadable
    try:
        for name, recs in (("otherwise valid inputs", rec), ("a malformed rewrite_pr", bad_cut),
                           ("no baseline record", rec[2:])):
            for mode in (["--build"], []):
                stream = io.StringIO()
                with contextlib.redirect_stdout(stream):
                    code = check_release.main(
                        ["--repo", str(r), "--target", s[14], "--tag", "v1.0.14",
                         "--gates-check-run", RUN, "--dir", str(tmp / "inventory-o"), *recs,
                         *mode])
                expect(f"an unreadable inventory with {name} exits 2 at Candidate tag "
                       f"({'build' if mode else 'full verification'})",
                       (code, stream.getvalue()), 2, "Candidate tag", "inventory is unreadable")
    finally:
        check_release.local_final_tags = kept


def tiny_suite(tmp, name, text):
    """A one-commit repository holding only the suite text; (root, head)."""
    r = tmp / name
    r.mkdir()
    git(r, "init", "-q")
    write(r, "tools/run_all_checks.sh", text)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "Suite (#1)", when="2026-10-01T00:00:00Z")
    return r, git(r, "rev-parse", "HEAD")


def suite_cases(tmp):
    """The target-tree suite's output in-process: FAIL on stderr, SKIP lines, no shell-block
    pass line, an interruption after a printed failure, a launch failure and the accepted
    Python SKIP."""
    for index, (name, text, code, needle) in enumerate((
            ("a FAIL the suite prints on stderr", STDERR_FAIL_SUITE, 1, "FAIL  on stderr"),
            ("an accepted Python SKIP beside another SKIP", PYTHON_AND_SHELLCHECK_SUITE, 1,
             "SKIP  shellcheck is not installed"),
            ("a Python SKIP in other wording", NEAR_MISS_SUITE, 1,
             "SKIP  python3 3.14.4 differs from CI's pinned PYTHON_VERSION 3.14.7"),
            ("a Python comparison that could not run", UNAVAILABLE_SUITE, 1,
             "SKIP  Python version comparison unavailable"),
            ("no shell-block pass line", UNLINTED_SUITE, 1,
             "printed no shell-block pass line naming a shellcheck version"),
            ("an interruption after a printed failure summary", INTERRUPTED_SUITE, 2,
             "ended without its summary line (exit -15"))):
        r, head = tiny_suite(tmp, f"suite-{index}", text)
        got = check_release.suite(r, head, head)
        expect(f"the target-tree suite with {name} exits {code}", (got[0], str(got[1])), code,
               needle)
    r, head = tiny_suite(tmp, "suite-python", PYTHON_SUITE)
    got = check_release.suite(r, head, head)
    expect("the suite's advisory Python SKIP passes and is reported",
           (got[0], f"{got[2].group(1) if got[2] else None} {got[3]}"), 0, "3.14.4 0.11.0")
    r, head = tiny_suite(tmp, "suite-launch", PASSING_SUITE)

    def refuse(*args, **kwargs):
        raise FileNotFoundError(2, "No such file or directory", "bash")

    kept = check_release.subprocess
    check_release.subprocess = types.SimpleNamespace(
        run=refuse, PIPE=subprocess.PIPE, STDOUT=subprocess.STDOUT,
        SubprocessError=subprocess.SubprocessError)
    try:
        got = check_release.suite(r, head, head)
    finally:
        check_release.subprocess = kept
    expect("a suite that cannot be launched exits 2", (got[0], str(got[1])), 2,
           "did not complete")
    worktrees = git(r, "worktree", "list")
    expect("and its worktree is removed", (0, worktrees), 0, absent=("release-check.",))


NEEDS_TRIGGER = ("a release needs the plain `workflow_dispatch:` key directly under the file's "
                 "top-level `on:` block mapping, as at the merge of #1194 and later")


def dispatch_model_cases(tmp):
    """Check 1's strict line model in-process on workflow texts, and through
    dispatch_findings() for a path that is missing, a symlink, a directory or not UTF-8."""
    for name, text in DISPATCH_ACCEPTED:
        problem = check_release.dispatch_problem(text)
        expect(f"checks.yml with {name} has the trigger",
               (0 if problem is None else 1, str(problem)), 0)
    for name, text, needle in DISPATCH_REFUSED:
        problem = check_release.dispatch_problem(text)
        expect(f"checks.yml with {name} is refused", (1 if problem else 0, str(problem)), 1,
               needle)
    for index, (name, needle) in enumerate((
            ("no checks.yml", "it does not exist"),
            ("a symlinked checks.yml", "it is not a regular file (mode 120000, blob)"),
            ("a directory at the path of checks.yml",
             "it is not a regular file (mode 040000, tree)"),
            ("bytes that are not UTF-8", "it is not valid UTF-8"))):
        r = tmp / f"dispatch-entry-{index}"
        r.mkdir()
        git(r, "init", "-q")
        folder = r / ".github" / "workflows"
        folder.mkdir(parents=True)
        write(r, "README.md", "fixture\n")
        if index == 1:
            write(r, ".github/workflows/real.yml", WORKFLOW)
            (folder / "checks.yml").symlink_to("real.yml")
        elif index == 2:
            write(r, ".github/workflows/checks.yml/checks.yml", WORKFLOW)
        elif index == 3:
            (folder / "checks.yml").write_bytes(WORKFLOW.encode() + b"# \xff\n")
        git(r, "add", "-A")
        git(r, "commit", "-q", "-m", "Fixture (#1)", when="2026-10-01T00:00:00Z")
        findings = check_release.dispatch_findings(r, git(r, "rev-parse", "HEAD"))
        expect(f"a target with {name} is refused", (1 if findings else 0, " ".join(findings)), 1,
               needle, NEEDS_TRIGGER)


def workflow_block():
    """The run block of the shipped workflow's gate suite step, dedented."""
    lines = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8").split("\n")
    start = lines.index("      - name: Run the gate suite")
    run = next(i for i in range(start, len(lines)) if lines[i] == "        run: |")
    block = []
    for line in lines[run + 1:]:
        if line.strip() and not line.startswith(" " * 10):
            break
        block.append(line[10:])
    return "\n".join(block) + "\n"


def dispatch_block_cases(tmp):
    """The shipped workflow's release dispatch block with a stub suite that prints its pins."""
    script = tmp / "dispatch-block.sh"
    script.write_text(workflow_block(), encoding="utf-8")
    r = tmp / "dispatch-block"
    r.mkdir()
    git(r, "init", "-q")
    write(r, "tools/run_all_checks.sh", '#!/usr/bin/env bash\necho "SUITE boundary='
          '${RELEASE_BOUNDARY:-} target=${RELEASE_TARGET:-} args=$*"\n')
    (r / "tools" / "run_all_checks.sh").chmod(0o755)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "Base (#1)", when="2026-10-01T00:00:00Z")
    base = git(r, "rev-parse", "HEAD")
    git(r, "commit", "-q", "--allow-empty", "-m", "Target (#2)", when="2026-10-02T00:00:00Z")
    target = git(r, "rev-parse", "HEAD")
    branch = "release-check/v1.0.2"
    for name, ref, kind, boundary, pinned, code, needles, absent in (
            ("a release-check/ branch with both inputs blank", branch, "branch", "", "", 1,
             ("needs both release_boundary and release_target",), ("SUITE",)),
            ("a release-check/ branch with only the boundary", branch, "branch", base, "", 1,
             ("needs both",), ("SUITE",)),
            ("a release-check/ branch with only the target", branch, "branch", "", target, 1,
             ("needs both",), ("SUITE",)),
            ("a checkout that is not the release target", branch, "branch", base, base, 1,
             ("the checkout is not the release target",), ("SUITE",)),
            ("release inputs on another branch", "main", "branch", base, target, 1,
             ("only on a release-check/<tag> branch",), ("SUITE",)),
            ("a tag named release-check/ with a complete pair at the target", branch, "tag", base,
             target, 1, ("only on a release-check/<tag> branch",), ("SUITE",)),
            ("a tag named release-check/ with both inputs blank", branch, "tag", "", "", 1,
             ("needs both release_boundary and release_target",), ("SUITE",)),
            ("a release-check/ name with no ref type and a complete pair", branch, "", base,
             target, 1, ("only on a release-check/<tag> branch",), ("SUITE",)),
            ("a complete release pair at the target", branch, "branch", base, target, 0,
             (f"SUITE boundary={base} target={target} args=\n",), ()),
            ("an ordinary manual run with no inputs", "main", "branch", "", "", 0,
             ("SUITE boundary= target= args=\n",), ()),
            ("an ordinary manual run on another tag with no inputs", "v1.0.2", "tag", "", "", 0,
             ("SUITE boundary= target= args=\n",), ())):
        env = environment(r)
        env.update(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF_NAME=ref,
                   GITHUB_REF_TYPE=kind, RELEASE_BOUNDARY_INPUT=boundary,
                   RELEASE_TARGET_INPUT=pinned, BASE_SHA="")
        env.pop("RELEASE_BOUNDARY", None)
        env.pop("RELEASE_TARGET", None)
        done = subprocess.run(["bash", str(script)], cwd=r, capture_output=True, text=True,
                              env=env, timeout=60)
        expect(f"the release dispatch block: {name} exits {code}",
               (done.returncode, done.stdout + done.stderr), code, *needles, absent=absent)
    # An inherited GIT_DIR naming another repository whose HEAD is the target, while the
    # checkout itself is not: the block compares the checkout's own HEAD.
    other = tmp / "dispatch-other"
    subprocess.run(["git", "clone", "-q", str(r), str(other)], check=True, capture_output=True,
                   env=environment(r), timeout=60)
    git(r, "checkout", "-q", "--detach", base)
    env = environment(r)
    env.update(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF_NAME=branch,
               GITHUB_REF_TYPE="branch", RELEASE_BOUNDARY_INPUT=base,
               RELEASE_TARGET_INPUT=target, BASE_SHA="", GIT_DIR=str(other / ".git"))
    plain = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True,
                           env=env, timeout=60).stdout.strip()
    expect("plain git rev-parse follows the inherited GIT_DIR to the target, so the case can fail",
           (0 if plain == target else 1, plain), 0)
    done = subprocess.run(["bash", str(script)], cwd=r, capture_output=True, text=True, env=env,
                          timeout=60)
    expect("the release dispatch block reads the checkout's own HEAD, not an inherited GIT_DIR's",
           (done.returncode, done.stdout + done.stderr), 1,
           "the checkout is not the release target", absent=("SUITE",))


def suite_section():
    """The changelog-prs section of the shipped tools/run_all_checks.sh."""
    text = (GATE.parent / "run_all_checks.sh").read_text(encoding="utf-8")
    return text[text.index("# section: changelog-prs\n"):
                text.index("# section: changelog-prs-tests\n")]


def suite_section_cases(tmp):
    """The suite's changelog-prs section on a fixture with a squash violation before the
    boundary: the default run refuses it, and a release run with both pins runs pinned interval
    coverage instead and passes."""
    r = tmp / "section"
    s = sequence(r, tidy=True)
    git(r, "tag", "v1.0.13", s[13])
    s[14] = land_14(r)
    for name in ("check_changelog_prs.py", "release_records.py"):
        (r / "tools" / name).write_bytes((GATE.parent / name).read_bytes())
    script = tmp / "section.sh"
    script.write_text("fail=0\nbad() { printf '  FAIL  %s\\n' \"$1\"; fail=1; }\n"
                      + suite_section() + 'echo "fail=$fail"\n', encoding="utf-8")

    def section(**variables):
        env = environment(r)
        env.pop("RELEASE_BOUNDARY", None)
        env.pop("RELEASE_TARGET", None)
        env.update(variables)
        done = subprocess.run(["bash", str(script)], cwd=r, capture_output=True, text=True,
                              env=env, timeout=600)
        return done.returncode, done.stdout + done.stderr

    tidy = s["tidy"][:12]
    expect("the default coverage run refuses the pre-boundary squash violation",
           section(), 0, "fail=1", tidy)
    expect("a release run with both pins runs only pinned interval coverage and passes",
           section(RELEASE_BOUNDARY=s[13], RELEASE_TARGET=s[14]), 0,
           "release coverage: 1 recognized", "fail=0", absent=("FAIL", tidy))
    expect("a release run with one pin fails", section(RELEASE_BOUNDARY=s[13]), 0, "fail=1",
           "only one is set")
    write(r, "tools/changelog_prs.tsv", "#9\n#10\n#11\n#12\n#13\n")
    git(r, "add", "tools/changelog_prs.tsv")
    expect("a release run fails a recognized interval landing without a row",
           section(RELEASE_BOUNDARY=s[13], RELEASE_TARGET=s[14]), 0, "fail=1", f"#14 ({s[14]})")


def replace_cases(tmp):
    """refs/replace/ refs that would substitute the target's ledger and VERSION blobs."""
    import check_changelog_prs as cprs
    r = tmp / "replace"
    s = sequence(r)
    git(r, "tag", "v1.0.10", s[10])
    ledger = blob(r, s[13], "tools/changelog_prs.tsv")
    git(r, "replace", ledger, hash_object(r, b"#1\n"))
    plain = subprocess.run(["git", "cat-file", "blob", ledger], cwd=r, capture_output=True,
                           env=environment(r), timeout=60).stdout
    expect("an unhardened git read follows the refs/replace/ ref, so the cases can fail",
           (0 if plain == b"#1\n" else 1, repr(plain)), 0)
    got = sorted(cprs.committed_ledger(r, s[13]))
    expect("the committed ledger reader ignores refs/replace/",
           (0 if got == [9, 10, 11, 12, 13] else 1, repr(got)), 0)
    rec = records(tmp, r, s, baseline='{"last_release_tag": "v1.0.10", "covered_ledger_row": 10}',
                  cutover=False, mapping=False, name="replace-rec")
    expect("column (b) reads the real head ledger under a refs/replace/ ref",
           column_b(r, rec[1], s[10], s[12], s[13], s[13]), 0, "ledger-prs #11 #12 #13")
    for name in ("check_changelog_prs.py", "release_records.py"):
        (r / "tools" / name).write_bytes((GATE.parent / name).read_bytes())
    done = subprocess.run([sys.executable, "-I", "-B", str(r / "tools" / "check_changelog_prs.py"),
                           "--release-coverage", s[10], s[13]], cwd=r, capture_output=True,
                          text=True, env=environment(r), timeout=600)
    expect("release coverage reads the real indexed ledger blob under a refs/replace/ ref",
           (done.returncode, done.stdout + done.stderr), 0, "release coverage: 3 recognized")
    git(r, "replace", blob(r, s[13], "VERSION"), hash_object(r, b"1.0.99\n"))
    got = check_release.at_target(r, s[13], "VERSION")
    expect("the target's VERSION is read without refs/replace/",
           (0 if got == b"1.0.13\n" else 1, repr(got)), 0)


def wrapper_cases(tmp):
    """One hardened Git wrapper: no other process start in the three modules, its options and
    environment, no repository hook on a worktree checkout and no transport protocol."""
    starts = re.compile(r"subprocess\.(?:run|Popen|call|check_call|check_output)\(")
    calls = {}
    for name in ("check_release.py", "check_changelog_prs.py", "release_records.py"):
        text = (GATE.parent / name).read_text(encoding="utf-8")
        calls[name] = [text[m.end():m.end() + 22] for m in starts.finditer(text)]
    expect("check_changelog_prs.py starts no process except through the wrapper",
           (len(calls["check_changelog_prs.py"]), repr(calls)), 0)
    expect("check_release.py starts only bash for the target-tree suite itself",
           (0 if [x[:8] for x in calls["check_release.py"]] == ['["bash",'] else 1, repr(calls)), 0)
    expect("release_records.py starts git once, in run_git with GIT_OPTIONS",
           (0 if calls["release_records.py"] == ['["git", *GIT_OPTIONS, '] else 1, repr(calls)), 0)
    expect("the wrapper's options disable replacement objects",
           (0, " ".join(release_records.GIT_OPTIONS)), 0, "--no-replace-objects")
    planted = {name: "/planted" for name in release_records.GIT_ENV_DROPPED}
    planted.update(GIT_CONFIG_KEY_0="protocol.file.allow", GIT_CONFIG_VALUE_0="always",
                   GIT_CONFIG_COUNT="1", GIT_CONFIG_GLOBAL="/planted",
                   GIT_NO_REPLACE_OBJECTS="0")
    saved = {name: os.environ.get(name) for name in planted}
    os.environ.update(planted)
    try:
        env = release_records.git_environment()
    finally:
        for name, value in saved.items():
            if value is None:
                del os.environ[name]
            else:
                os.environ[name] = value
    configured = {env[f"GIT_CONFIG_KEY_{i}"]: env[f"GIT_CONFIG_VALUE_{i}"]
                  for i in range(int(env.get("GIT_CONFIG_COUNT", "0")))}
    wanted = {"protocol.allow": "never", "protocol.file.allow": "never",
              "protocol.ext.allow": "never", "protocol.git.allow": "never",
              "protocol.http.allow": "never", "protocol.https.allow": "never",
              "protocol.ssh.allow": "never", "core.hooksPath": "/dev/null",
              "core.fsmonitor": "false", "core.attributesFile": "/dev/null"}
    expect("the wrapper's environment sets every protocol key to never, and disables hooks, the "
           "file system monitor and the user attributes file",
           (0 if all(configured.get(k) == v for k, v in wanted.items()) else 1,
            repr(configured)), 0)
    inherited = sorted(k for k in planted if env.get(k) == planted[k])
    expect("the wrapper's environment drops every inherited GIT_ variable and sets no system or "
           "user configuration, no replacement objects and no lazy fetch",
           (0 if not inherited and (env.get("GIT_CONFIG_NOSYSTEM"), env.get("GIT_CONFIG_GLOBAL"),
                                    env.get("GIT_NO_REPLACE_OBJECTS"),
                                    env.get("GIT_NO_LAZY_FETCH")) == ("1", os.devnull, "1", "1")
            else 1, f"{inherited} {env!r}"), 0)
    expect("the global configuration file is empty", (os.path.getsize(os.devnull), ""), 0)
    r, head = tiny_suite(tmp, "hooks", PASSING_SUITE)
    marker = tmp / "hook-ran"
    hook = r / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
    hook.chmod(0o755)
    git(r, "worktree", "add", "--detach", "--quiet", str(tmp / "hooks-plain"), head)
    expect("a plain worktree checkout runs the repository hook, so the case can fail",
           (0 if marker.exists() else 1, str(marker)), 0)
    if marker.exists():
        marker.unlink()
    release_records.git(r, "worktree", "add", "--detach", "--quiet", str(tmp / "hooks-hard"),
                        head)
    expect("a worktree checkout through the wrapper runs no repository hook",
           (1 if marker.exists() else 0, str(marker)), 0)
    other, _ = tiny_suite(tmp, "hooks-remote", PASSING_SUITE)
    git(r, "ls-remote", f"file://{other}")
    try:
        release_records.git(r, "ls-remote", f"file://{other}")
        got = (0, "the wrapper read a remote")
    except release_records.Unavailable as exc:
        got = (1, str(exc))
    expect("the wrapper refuses a transport protocol that plain git allows", got, 1,
           "not allowed")
    # A repository-local per-protocol key outranks protocol.allow in plain Git.
    git(r, "config", "protocol.allow", "never")
    git(r, "config", "protocol.file.allow", "always")
    git(r, "ls-remote", f"file://{other}")
    try:
        release_records.git(r, "ls-remote", f"file://{other}")
        got = (0, "the wrapper read a remote")
    except release_records.Unavailable as exc:
        got = (1, str(exc))
    expect("the wrapper refuses file transport that the repository's protocol.file.allow=always "
           "enables", got, 1, "not allowed")
    # A remote helper PROTOCOLS does not name, enabled by a repository-local allow key: plain
    # Git runs it; the wrapper's empty GIT_ALLOW_PROTOCOL list refuses it before it starts.
    helpers = tmp / "helper-bin"
    helpers.mkdir()
    ran = tmp / "helper-ran"
    helper = helpers / "git-remote-zzhelper"
    helper.write_text(f"#!/bin/sh\ntouch '{ran}'\nexit 1\n", encoding="utf-8")
    helper.chmod(0o755)
    git(r, "config", "protocol.zzhelper.allow", "always")
    saved_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{helpers}{os.pathsep}{saved_path}"
    try:
        subprocess.run(["git", "ls-remote", "zzhelper::x"], cwd=r, capture_output=True,
                       env=environment(r), timeout=60)
        plain_ran = ran.exists()
        if plain_ran:
            ran.unlink()
        try:
            release_records.git(r, "ls-remote", "zzhelper::x")
            got = (0, "the wrapper read a remote")
        except release_records.Unavailable as exc:
            got = (1, str(exc))
    finally:
        os.environ["PATH"] = saved_path
    expect("plain git runs a remote helper a repository-local key allows, so the case can fail",
           (0 if plain_ran else 1, str(ran)), 0)
    expect("the wrapper starts no remote helper whatever a repository-local key allows",
           (got[0] if not ran.exists() else 2, got[1]), 1, "not allowed")


def assets_of(directory):
    """{name: bytes} of a release directory's assets, or {} when it has none."""
    folder = directory / "assets"
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())} if folder.is_dir() else {}


# Inherited variables that would redirect or reconfigure an unhardened Git read.
PLANTED_GIT = {"GIT_INDEX_FILE": "/nonexistent/index", "GIT_OBJECT_DIRECTORY": "/nonexistent",
               "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/nonexistent",
               "GIT_CONFIG_PARAMETERS": "'core.attributesfile'='/nonexistent'",
               "GIT_ALLOW_PROTOCOL": "file"}


def hardening_cases(tmp):
    """THE CALLER'S GIT ENVIRONMENT in the module docstring: the results do not depend on the
    caller's Git environment or the repository's local attributes and configuration."""
    r, s, rec = strict_sequence(tmp, "attrs")
    clean = tmp / "attrs-clean"
    expect("a clean build for the attribute cases passes",
           migrated(r, s[14], "v1.0.14", clean, rec, "--build"), 0)
    (r / ".git" / "info").mkdir(exist_ok=True)
    (r / ".git" / "info" / "attributes").write_text(
        f"{SKILL_DIR}references/guide.md export-ignore\nplugin/** export-subst text eol=crlf\n",
        encoding="utf-8")
    user_attributes = tmp / "attrs-user"
    user_attributes.write_text("plugin/always-on.md export-ignore\n", encoding="utf-8")
    git(r, "config", "core.attributesFile", str(user_attributes))
    git(r, "config", "core.autocrlf", "true")
    git(r, "config", "tar.umask", "0777")
    listed = subprocess.run(["git", "archive", "--format=tar", s[14], "plugin"], cwd=r,
                            capture_output=True, env=environment(r), timeout=60).stdout
    with tarfile.open(fileobj=io.BytesIO(listed)) as tar:
        names = tar.getnames()
    expect("plain git archive honours the planted export-ignore attributes, so the case can fail",
           (0 if SKILL_DIR + "references/guide.md" not in names
            and "plugin/always-on.md" not in names else 1, repr(names)), 0)
    planted = tmp / "attrs-planted"
    expect("a build with planted repository-local attributes and configuration passes",
           migrated(r, s[14], "v1.0.14", planted, rec, "--build"), 0)
    expect("identical pins give byte-identical assets despite a local export-ignore attribute, "
           "a user attributes file, core.autocrlf and tar.umask",
           (0 if assets_of(clean) and assets_of(clean) == assets_of(planted) else 1,
            f"{sorted(assets_of(clean))} {sorted(assets_of(planted))}"), 0)
    env = environment(r)
    env.update(PLANTED_GIT, GIT_DIR=str(tmp / "nonexistent.git"))
    redirected = tmp / "attrs-env"
    expect("a build with planted GIT_ variables passes",
           run_gate(r, "--target", s[14], "--tag", "v1.0.14", "--gates-check-run", RUN, "--dir",
                    str(redirected), *rec, "--build", env=env), 0)
    expect("planted GIT_ variables change no asset",
           (0 if assets_of(clean) == assets_of(redirected) else 1, ""), 0)

    # Both comparison columns, the ledger helper included, under planted GIT_ variables.
    r, s, rec = strict_sequence(tmp, "colenv")
    plain_a = column_a(r, s[13], s[13], s[14], s[14])
    planted_a = column_a(r, s[13], s[13], s[14], s[14], env=env)
    expect("column (a) is byte-identical under planted GIT_ variables",
           (0 if plain_a[0] == 0 and planted_a[:2] == plain_a[:2] else 1,
            repr((plain_a, planted_a))), 0)
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(GATE.parent / "check_changelog_prs.py"),
         "--print-cutover-pr-sets", "--repo", str(r), "--baseline-record", rec[1],
         "--boundary", s[13], "--base", s[13], "--head", s[14], "--target", s[14]],
        cwd=r, capture_output=True, text=True, env=env, timeout=600)
    expect("column (b) computes the same set under planted GIT_ variables",
           (done.returncode, done.stdout + done.stderr), 0, "ledger-prs #14")

    # Shallow checkouts: both columns refuse one, as the release modes do.
    shallow = tmp / "colenv-shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "3", "--no-local", str(r), str(shallow)],
                   check=True, capture_output=True, env=environment(r), timeout=120)
    code, out, err = column_a(shallow, s[13], s[13], s[14], s[14])
    expect("column (a) exits 2 with no column in a shallow clone holding the interval",
           (code, err + out.decode()), 2, "shallow clone", absent=("#14",))
    expect("column (b) exits 2 with no set in a shallow clone holding the interval",
           column_b(shallow, rec[1], s[13], s[13], s[14], s[14]), 2, "shallow clone",
           absent=("ledger-prs",))

    # A broken higher tag ref: Git warns, skips it and exits 0.
    r, s, rec = strict_sequence(tmp, "brokentag")
    (r / ".git" / "refs" / "tags").mkdir(parents=True, exist_ok=True)
    (r / ".git" / "refs" / "tags" / "v1.0.99").write_text("not an object id\n")
    listing = subprocess.run(["git", "for-each-ref", "refs/tags/"], cwd=r, capture_output=True,
                             text=True, env=environment(r), timeout=60)
    expect("plain git lists the tags with exit 0 and a warning, so the case can fail",
           (listing.returncode, listing.stderr), 0, "v1.0.99")
    for mode in (["--build"], []):
        expect(f"a broken higher tag ref exits 2 at Candidate tag ({mode or 'full'})",
               migrated(r, s[14], "v1.0.14", tmp / "brokentag-o", rec, *mode), 2,
               "Candidate tag", "v1.0.99")
    expect("a broken higher tag ref leaves no build output",
           (1 if os.path.lexists(tmp / "brokentag-o") else 0, ""), 0)
    expect("column (b) exits 2 for a broken higher tag ref",
           column_b(r, rec[1], s[13], s[13], s[14], s[14]), 2, "v1.0.99",
           absent=("ledger-prs",))

    # The target-tree suite starts with the hardened environment: a replacement object and an
    # inherited GIT_DIR do not reach its Git reads.
    replaced_suite = ('#!/usr/bin/env bash\n'
                      'if [ "$(git cat-file blob HEAD:VERSION)" = real ] && '
                      '[ -z "${GIT_DIR:-}" ] && [ -z "${GIT_INDEX_FILE:-}" ]; then\n'
                      + SHELL_OK.format("0.11.0") + PASSING_LINES +
                      'else\necho "  FAIL  the suite read a replaced or redirected object"\n'
                      'echo\necho "One or more gates failed."\nexit 1\nfi\n')
    r = tmp / "suite-env"
    r.mkdir()
    git(r, "init", "-q")
    write(r, "tools/run_all_checks.sh", replaced_suite)
    write(r, "VERSION", "real\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "Suite (#1)", when="2026-10-01T00:00:00Z")
    head = git(r, "rev-parse", "HEAD")
    git(r, "replace", blob(r, head, "VERSION"), hash_object(r, b"replaced\n"))
    plain = git(r, "cat-file", "blob", f"{head}:VERSION")
    expect("plain git follows the replacement, so the suite case can fail", (0, plain), 0,
           "replaced")
    saved = {name: os.environ.get(name) for name in (*PLANTED_GIT, "GIT_DIR")}
    os.environ.update(PLANTED_GIT, GIT_DIR=str(r / ".git"))
    try:
        got = check_release.suite(r, head, head)
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    expect("the target-tree suite reads the real object with no inherited GIT_ variable",
           (got[0], str(got[1])), 0)

    # Installation: staged beside the destination and published by one rename.
    release = {"files": [("one", b"1\n"), ("two", b"2\n")], "body": b"body\n"}
    kept = check_release.write_file
    for name, stop, expected in (("an interruption", KeyboardInterrupt, KeyboardInterrupt),
                                 ("a write failure", OSError(28, "No space left on device"),
                                  release_records.Unavailable)):
        dest = tmp / ("install-" + name.split()[-1])
        calls = []

        def failing(path, data, stop=stop, calls=calls):
            calls.append(path)
            if len(calls) == 2:
                raise stop
            kept(path, data)

        check_release.write_file = failing
        try:
            check_release.install(dest, release)
            got = (0, "installed")
        except expected as exc:
            got = (1, f"{type(exc).__name__} {exc}")
        finally:
            check_release.write_file = kept
        leftovers = [p.name for p in tmp.iterdir() if p.name.startswith(f".{dest.name}.")]
        expect(f"{name} during installation leaves no destination and no staging directory",
               (got[0] if not os.path.lexists(dest) and not leftovers else 2,
                f"{got[1]}; {leftovers}"), 1)
    for name, occupy in (("an empty directory", lambda p: p.mkdir()),
                         ("a symlink", lambda p: p.symlink_to(tmp / "nowhere"))):
        dest = tmp / ("install-race-" + name.split()[-1])

        def racing(path, data, dest=dest, occupy=occupy):
            kept(path, data)
            if path.name == "body.md":
                occupy(dest)

        check_release.write_file = racing
        try:
            check_release.install(dest, release)
            got = (0, "installed over it")
        except release_records.Unavailable as exc:
            got = (2, str(exc))
        finally:
            check_release.write_file = kept
        preserved = (dest.is_symlink() if name == "a symlink"
                     else dest.is_dir() and not any(dest.iterdir()))
        leftovers = [p.name for p in tmp.iterdir() if p.name.startswith(f".{dest.name}.")]
        expect(f"{name} created at the destination during installation exits 2 and is preserved",
               (got[0] if preserved and not leftovers else 3, f"{got[1]}; {leftovers}"), 2,
               "already exists")
    dest = tmp / "install-whole"
    check_release.install(dest, release)
    expect("a completed installation holds every asset and the body",
           (0 if assets_of(dest) == dict(release["files"])
            and (dest / "body.md").read_bytes() == b"body\n" else 1, str(assets_of(dest))), 0)


# A stub suite that passes only when its checkout of plugin/always-on.md holds the target's
# exact blob bytes and its own `git archive` of HEAD lists that file, as the generated-file gate's
# export does; a planted filter, eol=crlf or export-ignore would fail it.
CHECKOUT_SUITE = ('#!/usr/bin/env bash\n'
                  'want=$(git cat-file blob HEAD:plugin/always-on.md | od -An -tx1)\n'
                  'got=$(od -An -tx1 plugin/always-on.md)\n'
                  'listed=$(git archive --format=tar HEAD plugin | tar -tf - '
                  '| grep -c "^plugin/always-on.md$")\n'
                  'if [ "$want" = "$got" ] && [ "$listed" = 1 ]; then\n'
                  + SHELL_OK.format("0.11.0") + PASSING_LINES +
                  'else\necho "  FAIL  the checkout or archive differs from the target\'s blobs"\n'
                  'echo\necho "One or more gates failed."\nexit 1\nfi\n')


def plant_local_state(r, graft):
    """Plant, in r's own repository, a grafts file with the line graft, an attributes file with
    export-ignore, a filter and eol=crlf, a local smudge filter and core.autocrlf."""
    info = r / ".git" / "info"
    info.mkdir(exist_ok=True)
    (info / "grafts").write_text(graft + "\n", encoding="ascii")
    (info / "attributes").write_text(
        "plugin/** export-ignore\nplugin/always-on.md filter=planted text eol=crlf\n",
        encoding="ascii")
    git(r, "config", "filter.planted.smudge", "sed s/fixture/smudged/")
    git(r, "config", "filter.planted.clean", "cat")
    git(r, "config", "core.autocrlf", "true")


def local_state_cases(tmp):
    """THE CALLER'S LOCAL STATE in the module docstring: results with planted grafts, attributes
    and filter configuration equal the same repository's results before they were planted."""
    # A passing release whose suite checks its checkout and archive.
    r, s, rec = strict_sequence(tmp, "local", suite=CHECKOUT_SUITE)
    clean = tmp / "local-clean"
    expect("a clean build for the local state cases passes",
           migrated(r, s[14], "v1.0.14", clean, rec, "--build"), 0)
    clean_suite = check_release.suite(r, s[14], s[13])
    expect("the checkout suite passes in a clean repository",
           (clean_suite[0], str(clean_suite[1])), 0)
    plain_a = column_a(r, s[13], s[13], s[14], s[14])
    plain_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
    # The graft makes #14's only parent #12, so plain Git's first-parent chain skips the boundary.
    plant_local_state(r, f"{s[14]} {s[12]}")
    chain = git(r, "rev-list", "--first-parent", s[14]).split()
    expect("plain git follows the planted graft past the boundary, so the cases can fail",
           (0 if s[13] not in chain else 1, repr(chain)), 0)
    git(r, "worktree", "add", "--detach", "--quiet", str(tmp / "local-plain-tree"), s[14])
    smudged = (tmp / "local-plain-tree" / "plugin" / "always-on.md").read_bytes()
    expect("a plain worktree checkout runs the planted filter and eol, so the cases can fail",
           (0 if smudged == b"smudged snippet\r\n" else 1, repr(smudged)), 0)
    listed = subprocess.run(["git", "archive", "--format=tar", s[14], "plugin"], cwd=r,
                            capture_output=True, env=environment(r), timeout=60).stdout
    with tarfile.open(fileobj=io.BytesIO(listed)) as tar:
        names = tar.getnames()
    expect("plain git archive honours the planted export-ignore, so the cases can fail",
           (0 if "plugin/always-on.md" not in names else 1, repr(names)), 0)
    planted = tmp / "local-planted"
    expect("a build with planted grafts, attributes and filters passes",
           migrated(r, s[14], "v1.0.14", planted, rec, "--build"), 0)
    expect("and its body and assets are byte-identical to the clean build",
           (0 if assets_of(clean) and assets_of(clean) == assets_of(planted)
            and (clean / "body.md").read_bytes() == (planted / "body.md").read_bytes() else 1,
            f"{sorted(assets_of(clean))} {sorted(assets_of(planted))}"), 0)
    expect("full verification with the planted state passes, the checkout suite included",
           migrated(r, s[14], "v1.0.14", planted, rec), 0, OK)
    got = check_release.suite(r, s[14], s[13])
    expect("the suite's checkout and archive with the planted state equal the clean ones",
           (0 if got[:2] == clean_suite[:2] else 1, f"{got[:2]} {clean_suite[:2]}"), 0)
    again_a = column_a(r, s[13], s[13], s[14], s[14])
    expect("column (a) with the planted state is byte-identical to the clean column",
           (0 if plain_a[0] == 0 and again_a[:2] == plain_a[:2] else 1,
            repr((plain_a, again_a))), 0)
    again_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
    expect("column (b) with the planted state is identical to the clean column",
           (0 if plain_b[0] == 0 and again_b == plain_b else 1, repr((plain_b, again_b))), 0)
    with release_records.FreshRepository() as fresh:
        path = Path(fresh.fetch(r, [s[14]]))
        directory = fresh.directory
        entries = sorted(os.listdir(path))
        refs = [str(p) for p in (path / "refs").rglob("*") if p.is_file()]
        config = (path / "config").read_text(encoding="utf-8")
        copied = release_records.first_parent_chain(path, s[14])
    expect("the fresh repository holds no info, hooks, ref or filter, only git init's config",
           (0 if entries == ["HEAD", "config", "objects", "refs"] and not refs
            and "filter" not in config and "autocrlf" not in config else 1,
            f"{entries} {refs} {config!r}"), 0)
    expect("and the target's true first-parent chain, boundary included",
           (0 if s[13] in copied and copied[-1] == s[14] else 1, repr(copied)), 0)
    expect("and it is removed when its run ends",
           (1 if os.path.lexists(directory) else 0, str(directory)), 0)

    # A refusal: #50 lands without a ledger row. The planted graft drops #50's commit from the
    # chain, which turned this refusal into a pass in the caller's repository.
    r, s, rec = strict_sequence(tmp, "graft", before="Unrecorded work (#50)")
    unrecorded = git(r, "rev-parse", f"{s[14]}^1")
    clean_build = migrated(r, s[14], "v1.0.14", tmp / "graft-clean", rec, "--build")
    expect("a clean build refuses the unrecorded #50 at Ledger coverage", clean_build, 1,
           "Ledger coverage", f"#50 ({unrecorded})")
    clean_full = migrated(r, s[14], "v1.0.14", tmp / "graft-clean-full", rec)
    clean_a = column_a(r, s[13], unrecorded, s[14], s[14])
    expect("column (a) lists #50 and #14 in a clean repository",
           (clean_a[0], clean_a[1].decode("ascii")), 0, "#50\\t", "#14\\t")
    clean_b = column_b(r, rec[1], s[13], unrecorded, s[14], s[14])
    plant_local_state(r, f"{s[14]} {s[13]}")
    interval = git(r, "rev-list", "--first-parent", f"{s[13]}..{s[14]}").split()
    expect("plain git drops #50's commit under the planted graft, so the case can fail",
           (0 if interval == [s[14]] else 1, repr(interval)), 0)
    expect("the planted graft does not turn the build's refusal into a pass",
           migrated(r, s[14], "v1.0.14", tmp / "graft-planted", rec, "--build"),
           clean_build[0], clean_build[1])
    expect("nor full verification's",
           migrated(r, s[14], "v1.0.14", tmp / "graft-planted-full", rec), clean_full[0],
           clean_full[1])
    expect("a refused build with the planted graft leaves no output",
           (1 if os.path.lexists(tmp / "graft-planted") else 0, ""), 0)
    graft_a = column_a(r, s[13], unrecorded, s[14], s[14])
    expect("column (a) with the planted graft is byte-identical to the clean column",
           (0 if graft_a[:2] == clean_a[:2] else 1, repr((clean_a, graft_a))), 0)
    graft_b = column_b(r, rec[1], s[13], unrecorded, s[14], s[14])
    expect("column (b) with the planted graft is identical to the clean column",
           (0 if graft_b == clean_b else 1, repr((clean_b, graft_b))), 0)


def copy_scope_cases(tmp):
    """ONLY WHAT A CHECK READS IS COPIED (release_records' docstring): a corrupt blob or tree no
    check reads changes no result, and neither does a missing tree no check reads. A corrupt
    object stops a pack that includes it, and a missing tree stops a history walk that reads
    trees, so each shows an over-broad copy. A blob or tree a check does read still fails that
    check with exit 2, and so does a corrupt commit on the pinned history."""
    # The later strict baseline with a corrupt, obsolete rewrite-parent ledger: both release
    # modes still pass, and both columns are unchanged.
    r, s, rec = strict_sequence(tmp, "scope")
    plain_a = column_a(r, s[13], s[13], s[14], s[14])
    plain_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
    parent_ledger = blob(r, s[11], "tools/changelog_prs.tsv")
    corrupt_object(r, parent_ledger)
    read = subprocess.run(["git", "cat-file", "blob", parent_ledger], cwd=r, capture_output=True,
                          env=environment(r), timeout=60)
    packed = subprocess.run(["git", "pack-objects", "--revs", "--stdout", "-q"], cwd=r,
                            input=f"{s[14]}\n".encode("ascii"), capture_output=True,
                            env=environment(r), timeout=60)
    expect("the corrupt rewrite-parent ledger is unreadable and stops a whole-history pack, so "
           "the case can fail", (0 if read.returncode and packed.returncode else 1,
                                 f"{read.returncode} {packed.returncode}"), 0)
    out = tmp / "scope-o"
    built, full = both(r, s[14], "v1.0.14", out, rec)
    expect("a corrupt obsolete rewrite-parent ledger: a later strict baseline still builds",
           built, 0, "1 ledger pull", absent=("Source and target",))
    expect("and passes full verification, the target-tree suite included",
           full or (None, "full verification did not run, since the build failed"), 0, OK)
    again_a = column_a(r, s[13], s[13], s[14], s[14])
    expect("column (a) is byte-identical with the corrupt obsolete ledger",
           (0 if plain_a[0] == 0 and again_a[:2] == plain_a[:2] else 1,
            repr((plain_a, again_a))), 0)
    again_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
    expect("column (b) is identical with the corrupt obsolete ledger",
           (0 if plain_b[0] == 0 and again_b == plain_b else 1, repr((plain_b, again_b))), 0)

    # An unrelated corrupt blob before the boundary (the seed ledger at #10, in no later tree)
    # with an occupied candidate tag: both modes exit 1 at Candidate tag, and column (a) is
    # unchanged.
    r, s, rec = strict_sequence(tmp, "scope-tag")
    plain_a = column_a(r, s[13], s[13], s[14], s[14])
    clean = tmp / "scope-tag-clean"
    expect("a clean build for the occupied tag case passes",
           migrated(r, s[14], "v1.0.14", clean, rec, "--build"), 0, OK)
    seed_ledger = blob(r, s[10], "tools/changelog_prs.tsv")
    corrupt_object(r, seed_ledger)
    git(r, "tag", "v1.0.14", s[14])
    out = tmp / "scope-tag-o"
    built, full = both(r, s[14], "v1.0.14", out, rec, artifacts=clean)
    expect("an unrelated corrupt pre-boundary blob: an occupied candidate tag still exits 1 at "
           "Candidate tag in build", built, 1, "Candidate tag", absent=("Source and target",))
    expect("and in full verification of the matching artifacts", full, 1, "Candidate tag",
           absent=("Source and target", "Release directory"))
    expect("the refused build leaves no output", (1 if os.path.lexists(out) else 0, str(out)), 0)
    again_a = column_a(r, s[13], s[13], s[14], s[14])
    expect("column (a) is byte-identical with the unrelated corrupt pre-boundary blob",
           (0 if plain_a[0] == 0 and again_a[:2] == plain_a[:2] else 1,
            repr((plain_a, again_a))), 0)
    git(r, "tag", "-d", "v1.0.14")
    expect("without the tag, the build passes with the unrelated corrupt blob",
           migrated(r, s[14], "v1.0.14", tmp / "scope-tag-o2", rec, "--build"), 0, OK)

    # A pre-boundary root tree no check reads (#9's, in no later commit), corrupt and then
    # missing: both modes, both columns and --verify-landing are unchanged, and an occupied
    # candidate tag still exits 1 at Candidate tag.
    for how, spoil in (("corrupt", corrupt_object), ("missing", drop_object)):
        r, s, rec = strict_sequence(tmp, f"scope-root-{how}")
        plain_a = column_a(r, s[13], s[13], s[14], s[14])
        plain_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
        clean = tmp / f"scope-root-{how}-clean"
        expect(f"a clean build for the {how} root tree case passes",
               migrated(r, s[14], "v1.0.14", clean, rec, "--build"), 0, OK)
        root9 = git(r, "rev-parse", f"{s[9]}^{{tree}}")
        later = {git(r, "rev-parse", f"{s[n]}^{{tree}}") for n in (10, 11, 12, 13, 14)}
        spoil(r, root9)
        walked = subprocess.run(["git", "pack-objects", "--revs", "--filter=tree:0", "--stdout",
                                 "-q"], cwd=r, input=f"{s[14]}\n".encode("ascii"),
                                capture_output=True, env=environment(r), timeout=60)
        expect(f"the {how} #9 root tree is in no later commit and stops a commit-only pack that "
               "walks trees, so the case can fail",
               (0 if root9 not in later and walked.returncode else 1,
                f"{root9} {sorted(later)} {walked.returncode}"), 0)
        out = tmp / f"scope-root-{how}-o"
        built, full = both(r, s[14], "v1.0.14", out, rec)
        expect(f"a {how} pre-boundary root tree no check reads: the build passes", built, 0,
               "1 ledger pull", absent=("Source and target",))
        expect(f"and full verification passes with the {how} root tree, the suite included",
               full or (None, "full verification did not run, since the build failed"), 0, OK)
        again_a = column_a(r, s[13], s[13], s[14], s[14])
        expect(f"column (a) is byte-identical with the {how} pre-boundary root tree",
               (0 if plain_a[0] == 0 and again_a[:2] == plain_a[:2] else 1,
                repr((plain_a, again_a))), 0)
        again_b = column_b(r, rec[1], s[13], s[13], s[14], s[14])
        expect(f"column (b) is identical with the {how} pre-boundary root tree",
               (0 if plain_b[0] == 0 and again_b == plain_b else 1, repr((plain_b, again_b))), 0)
        expect(f"--verify-landing passes with the {how} pre-boundary root tree",
               run_gate(r, "--verify-landing", "--actual", s[14], "--reviewed", s[14]), 0, OK)
        git(r, "tag", "v1.0.14", s[14])
        out = tmp / f"scope-root-{how}-tag"
        built, full = both(r, s[14], "v1.0.14", out, rec, artifacts=clean)
        expect(f"a {how} pre-boundary root tree: an occupied candidate tag still exits 1 at "
               "Candidate tag in build", built, 1, "Candidate tag",
               absent=("Source and target",))
        expect("and in full verification of the matching artifacts", full, 1, "Candidate tag",
               absent=("Source and target", "Release directory"))
        git(r, "tag", "-d", "v1.0.14")

    # A tree a check does read still fails that check with exit 2: the target's root tree and
    # its plugin/ subtree, each corrupt alone.
    for name, rev in (("root tree", "{}^{{tree}}"), ("plugin/ subtree", "{}:plugin")):
        r, s, rec = strict_sequence(tmp, "scope-tree-" + name.split()[0].strip("/"))
        corrupt_object(r, git(r, "rev-parse", rev.format(s[14])))
        out = tmp / ("scope-tree-o-" + name.split()[0].strip("/"))
        built = migrated(r, s[14], "v1.0.14", out, rec, "--build")
        expect(f"a corrupt target {name}, which a check reads, exits 2 in build", built, 2)
        expect(f"and the refused build with the corrupt target {name} leaves no output",
               (1 if os.path.lexists(out) else 0, str(out)), 0)
        expect(f"and full verification with the corrupt target {name} exits 2",
               migrated(r, s[14], "v1.0.14", out, rec), 2, absent=("Release directory",))

    # A corrupt commit on the pinned history fails the copy of the history: column (a) and the
    # build exit 2.
    r, s, rec = strict_sequence(tmp, "scope-commit")
    corrupt_object(r, s[10])
    expect("a corrupt commit on the pinned history: column (a) exits 2",
           column_a(r, s[13], s[13], s[14], s[14])[::2], 2, "could not be copied")
    expect("and the build exits 2 at Source and target",
           migrated(r, s[14], "v1.0.14", tmp / "scope-commit-o", rec, "--build"), 2,
           "Source and target")

    # A blob a check does read still fails that check: the corrupt target ledger exits 2 at
    # Ledger coverage, not earlier.
    r, s, rec = strict_sequence(tmp, "scope-read")
    corrupt_object(r, blob(r, s[14], "tools/changelog_prs.tsv"))
    out = tmp / "scope-read-o"
    expect("a corrupt target ledger exits 2 at Ledger coverage in build",
           migrated(r, s[14], "v1.0.14", out, rec, "--build"), 2, "Ledger coverage")
    expect("and in full verification, before any release directory is read",
           migrated(r, s[14], "v1.0.14", out, rec), 2, "Ledger coverage",
           absent=("Release directory",))
    try:
        with release_records.FreshRepository() as fresh:
            path = fresh.fetch(r, [s[14]])
            tree = release_records.tree_of(path, s[14])
            before = release_records.git_ok(path, "cat-file", "-e", tree)
            release_records.blob_entry(path, s[14], "VERSION")
            after = release_records.git_ok(path, "cat-file", "-e", tree)
            ledger = release_records.git_ok(path, "cat-file", "-e",
                                            blob(r, s[14], "tools/changelog_prs.tsv"))
        got = (0 if (before, after, ledger) == (False, True, False) else 1,
               repr((before, after, ledger)))
    except release_records.Unavailable as exc:
        got = (2, str(exc))
    expect("fetch() copies commits and no tree; a path read copies the trees it walks only",
           got, 0)


def temp_failure_cases(tmp):
    """An OSError such as ENOSPC while creating the temporary repository is exit 2 with a
    diagnostic in every entry point that makes one, never an uncaught exception."""
    import check_changelog_prs
    r, s, rec = strict_sequence(tmp, "enospc")
    out = tmp / "enospc-o"
    kept = release_records.tempfile.mkdtemp

    def no_space(*args, **kwargs):
        raise OSError(28, "No space left on device")

    def run(call):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            try:
                code = call()
            except Exception as exc:  # noqa: BLE001
                code = f"uncaught {type(exc).__name__}: {exc}"
        return code, stream.getvalue()

    release_records.tempfile.mkdtemp = no_space
    try:
        results = [
            ("column (a)", run(lambda: check_release.main(
                ["--print-git-pr-sets", "--repo", str(r), "--boundary", s[13], "--base", s[13],
                 "--head", s[14], "--target", s[14]])), ("column (a) not computed",)),
            ("--verify-landing", run(lambda: check_release.main(
                ["--verify-landing", "--repo", str(r), "--actual", s[14], "--reviewed", s[14]])),
             ("cannot check", "hold publication")),
            ("--compare-baseline-blob", run(lambda: check_release.main(
                ["--compare-baseline-blob", "--repo", str(r), "--rewrite", s[14], "--target",
                 s[14]])), ("cannot check", "hold publication")),
            ("the build", run(lambda: check_release.main(
                ["--repo", str(r), "--target", s[14], "--tag", "v1.0.14", "--gates-check-run",
                 RUN, "--dir", str(out), *rec, "--build"])), ("Source and target",)),
            ("column (b)", run(lambda: check_changelog_prs.print_cutover_pr_sets(
                r, ["--repo", str(r), "--baseline-record", rec[1], "--boundary", s[13],
                    "--base", s[13], "--head", s[14], "--target", s[14]])),
             ("cutover column (b) not computed",))]
        try:
            check_changelog_prs.release_coverage(r, s[13], s[14])
            coverage = (0, "release coverage ran")
        except release_records.Unavailable as exc:
            coverage = (2, str(exc))
        except Exception as exc:  # noqa: BLE001
            coverage = (3, f"uncaught {type(exc).__name__}: {exc}")
        results.append(("release coverage", coverage, ()))
    finally:
        release_records.tempfile.mkdtemp = kept
    for name, result, needles in results:
        expect(f"ENOSPC creating the temporary repository: {name} exits 2 with a diagnostic",
               result, 2, *needles, "temporary repository", "No space left on device",
               absent=("uncaught", "Traceback"))
    expect("ENOSPC creating the temporary repository: the build leaves no output",
           (1 if os.path.lexists(out) else 0, str(out)), 0)
    expect("with the temporary directory available again, column (a) computes its rows",
           column_a(r, s[13], s[13], s[14], s[14])[:1] + ("",), 0)


def cases(tmp):
    archive_unit_cases()
    record_unit_cases()
    dispatch_model_cases(tmp)
    wrapper_cases(tmp)
    comparison_cases(tmp)
    release_cases(tmp)
    more_release_cases(tmp)
    publisher_cases(tmp)
    seed_cases(tmp)
    boundary_cases(tmp)
    target_cases(tmp)
    inventory_cases(tmp)
    suite_cases(tmp)
    dispatch_block_cases(tmp)
    suite_section_cases(tmp)
    replace_cases(tmp)
    hardening_cases(tmp)
    local_state_cases(tmp)
    copy_scope_cases(tmp)
    temp_failure_cases(tmp)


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
