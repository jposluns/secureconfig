#!/usr/bin/env python3
"""Exercise recorded CHANGELOG bullet cases through the shipped gate on throwaway trees.

Apart from the fail-closed cases and the legacy-list cases, each failing fixture has a
passing twin that differs only in the defect, so a case fails when its rule is removed
rather than passing for another reason. Fixture cases call the gate's main() with
legacy_max set to the fixture list's length; the LEGACY_MAX cases at the end run the
gate unchanged on a copy of the real CHANGELOG.md. The base-copy cases build throwaway
git repositories with local git only. Every run drops BASE_SHA, GITHUB_ACTIONS and the
GIT_ variables it inherits, so a CI run sees the same fixtures as a local one. The last
cases record limits the gate does NOT model, so this file cannot quietly start claiming
them.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
GATE = TOOLS / "check_changelog_bullets.py"
OK = "  ok    CHANGELOG.md: "
LEGACY = "tools/changelog_bullets_legacy.txt"
VERSION_FILES = "`VERSION`, `plugin/plugin.json` and `plugin/skills/secureconfig/SKILL.md`"
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.com",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.com"}


def words(n, last="."):
    """A sentence of n words: a capital first word, then n - 1 short words."""
    return " ".join(["Word"] + ["w"] * (n - 1)) + last


def bullet(*sentences, ref=" (#1)"):
    return "- " + " ".join(sentences) + ref


def log(*bullets, date="2026-11-27"):
    """A changelog whose preamble has 4 long sentences, then one dated section."""
    return ("# Changelog\n\n" + " ".join([words(30)] * 4) + "\n\n## " + date + "\n\n"
            + "".join(b + "\n" for b in bullets))


def entry(text, date="2026-11-27", ref="#1"):
    return f"{hashlib.sha256(text[2:].encode('utf-8')).hexdigest()} {date} {ref}"


def listed(legacy):
    """The number of distinct hashes in a fixture list."""
    if isinstance(legacy, bytes):
        return 0
    return len({line.split(" ")[0] for line in legacy.split("\n")
                if re.match(r"[0-9a-f]{64} ", line)})


def clean_env(extra=None):
    """The inherited environment without BASE_SHA, GITHUB_ACTIONS or GIT_*, plus extra."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("BASE_SHA", "GITHUB_ACTIONS") and not k.startswith("GIT_")}
    env.update(extra or {})
    return env


def run(root, *extra, legacy_max=None, env=None):
    """Run the gate on root: unchanged, or through main() with legacy_max."""
    if legacy_max is None:
        command = [sys.executable, "-I", "-B", str(GATE), str(root), *extra]
    else:
        code = (f"import sys; sys.path.insert(0, {str(TOOLS)!r}); "
                "import check_changelog_bullets as gate; "
                f"sys.exit(gate.main({[str(root), *extra]!r}, legacy_max={legacy_max}))")
        command = [sys.executable, "-I", "-B", "-c", code]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120,
                            env=clean_env(env))
    return result.returncode, result.stdout + result.stderr


def verify(code, output, expected, needle, also, absent):
    assert code == expected, (code, expected, output)
    for text in (needle, *also):
        assert text in output, (text, output)
    for text in absent:
        assert text not in output, (text, output)
    if expected == 0:
        assert "  FAIL  " not in output, output
    return 1


def write(root, files):
    (root / "tools").mkdir(exist_ok=True)
    for name, content in files.items():
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        (root / name).write_bytes(data)


def case(changelog, expected=0, needle=OK, *, legacy="", legacy_max=None, also=(), absent=(),
         missing=()):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        write(root, {name: content for name, content in
                     {"CHANGELOG.md": changelog, LEGACY: legacy}.items() if name not in missing})
        code, output = run(root, legacy_max=listed(legacy) if legacy_max is None else legacy_max)
        return verify(code, output, expected, needle, also, absent)


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                            timeout=60, env=clean_env(GIT_ENV))
    assert result.returncode == 0, (args, result.stderr)
    return result.stdout.strip()


def git_case(base, work, expected=0, needle=OK, *, origin=True, env=None, also=(), absent=(),
             drop_tree=False):
    """Commit base (a file map) as the base, point origin/main at it unless origin is false,
    delete the base commit's root tree object if drop_tree is true, write work over it
    uncommitted, and run the gate with env ({"BASE_SHA": None} sets BASE_SHA to the base
    commit)."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        git(root, "init", "-q")
        write(root, base)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "base")
        commit = git(root, "rev-parse", "HEAD")
        if drop_tree:
            tree = git(root, "rev-parse", "HEAD^{tree}")
            (root / ".git" / "objects" / tree[:2] / tree[2:]).unlink()
        if origin:
            git(root, "update-ref", "refs/remotes/origin/main", commit)
        for name in base:
            if name not in work:
                (root / name).unlink()
        write(root, work)
        extra = dict(GIT_ENV)
        for key, value in (env or {}).items():
            extra[key] = commit if value is None else value
        legacy = work.get(LEGACY, "")
        code, output = run(root, legacy_max=listed(legacy), env=extra)
        return verify(code, output, expected, needle, also, absent)


def regenerated(extra_bullet):
    """Copy the real CHANGELOG.md, add a bullet if given, regenerate the list, run the gate."""
    text = (TOOLS.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    if extra_bullet:
        heading = re.search(r"^## [0-9]{4}-[0-9]{2}-[0-9]{2}\n\n", text, re.M)
        text = text[:heading.end()] + extra_bullet + "\n" + text[heading.end():]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "tools").mkdir()
        (root / "CHANGELOG.md").write_text(text, encoding="utf-8", newline="")
        code, output = run(root, "--list-legacy")
        assert code == 0, output
        (root / LEGACY).write_text(output, encoding="utf-8", newline="")
        return run(root)


def main():
    count = 0
    three = bullet(words(25), words(25), words(25))
    four = bullet(words(25), words(25), words(25), words(1))
    try:
        # The limits: 3 sentences of 25 words pass; a 4th sentence or a 26th word fails.
        # The preamble's 4 sentences of 30 words are never counted.
        count += case(log(three), needle=OK + "1 bullets, 1 within 3 sentences of 25 words, "
                                          "0 listed in " + LEGACY)
        count += case(log(four), expected=1, needle="  FAIL  CHANGELOG.md:7: bullet (2026-11-27 "
                      "#1), not in " + LEGACY + ", has 4 sentences; at most 3")
        count += case(log(bullet(words(25), words(26), words(25))), expected=1,
                      needle="CHANGELOG.md:7: bullet (2026-11-27 #1), not in " + LEGACY
                             + ", sentence 2 has 26 words; at most 25: 'Word w w",
                      absent=("sentences; at most",))
        # A trailing reference is neither a sentence nor a word; a mid-text #N is a word.
        count += case(log(bullet(words(25), words(25), words(25), ref=" (#1, #2).")))
        # Step 16: a trailing (PR N) or (PR N, PR M) is stripped the same way, and is named
        # as the bullet's reference; a mixed list is not a trailing reference, so it counts.
        count += case(log(bullet(words(25), words(25), words(25), ref=" (PR 1)")))
        count += case(log(bullet(words(25), words(25), words(25), ref=" (PR 1, PR 2).")))
        count += case(log(bullet(words(25), words(25), words(25), words(1), ref=" (PR 3)")),
                      expected=1, needle="  FAIL  CHANGELOG.md:7: bullet (2026-11-27 PR 3), not in "
                      + LEGACY + ", has 4 sentences; at most 3")
        count += case(log(bullet(words(23, ""), ref=" (PR 1, #2).")),
                      expected=1, needle="sentence 1 has 26 words")
        count += case(log(bullet(words(22, ""), ref=" (PR 1, PR 2).")))
        count += case(log(bullet(words(24, "") + " (#5) end.")), expected=1,
                      needle="sentence 1 has 26 words")
        count += case(log(bullet(words(23, "") + " (#5) end.")))
        # A code span is one word; a lone "-" is none.
        count += case(log(bullet(words(24, "") + " `a b c`.")))
        count += case(log(bullet(words(24, "") + " a b c.")), expected=1,
                      needle="sentence 1 has 27 words")
        count += case(log(bullet(words(12, "") + " - " + words(13))))
        # Link text is counted and its URL is not.
        link = " [two words](https://example.com/a.b.c)."
        count += case(log(bullet(words(23, "") + link)))
        count += case(log(bullet(words(24, "") + link)), expected=1,
                      needle="sentence 1 has 26 words")
        # D-1096 vote: content over 60 characters, or with more than 8 internal spaces, is
        # counted by its words. The 60-character test strips one space from each side, as
        # CommonMark renders the span, only when both sides have one, and no more.
        sixty = " ".join(["abcdefghi"] * 6) + "j"
        count += case(log(bullet(words(20, "") + f" `{sixty}`.")))
        count += case(log(bullet(words(20, "") + f" `{sixty}k`.")), expected=1,
                      needle="sentence 1 has 26 words")
        count += case(log(bullet(words(20, "") + f" ` {sixty} `.")))
        count += case(log(bullet(words(20, "") + f" `  {sixty}  `.")), expected=1,
                      needle="sentence 1 has 26 words")
        count += case(log(bullet(words(20, "") + f" ` {sixty}`.")), expected=1,
                      needle="sentence 1 has 26 words")
        count += case(log(bullet(words(20, "") + " `a b c d e f g h i`.")))
        count += case(log(bullet(words(20, "") + " ` a b c d e f g h i `.")))
        count += case(log(bullet(words(20, "") + " `a b c d e f g h i j`.")), expected=1,
                      needle="sentence 1 has 30 words")
        # An unclosed backtick is plain text, and the closed twin is one word.
        count += case(log(bullet(words(20, "") + " `a b c d e f.")), expected=1,
                      needle="sentence 1 has 26 words")
        count += case(log(bullet(words(20, "") + " `a b c d e f`.")))
        # Zero-width and other Cf characters separate words, and an unlisted bullet holding
        # one fails; the twin drops the character. A listed bullet keeps it until its batch.
        for blank in ("\u200b", "\u2060", "\ufeff", "\u00ad"):
            count += case(log(bullet(words(24, "") + f" a{blank}b.")), expected=1,
                          needle="sentence 1 has 26 words",
                          also=(f"holds U+{ord(blank):04X}, an invisible format character",))
        count += case(log(bullet(words(24, "") + " ab.")))
        glued = bullet(words(25), words(25), words(25), "A\u200bb.")
        count += case(log(glued), legacy=entry(glued) + "\n", absent=("U+200B",))
        # Not boundaries: after e.g., i.e., vs. or cf., in a code span, in a quotation, at a
        # semicolon or colon, at a dot inside a version number; etc. ends a sentence only
        # before a sentence-opening character. Each twin splits.
        for inner, split in (("e.g. Word", "eg. Word"), ("i.e. Word", "ie. Word"),
                             ("vs. Word", "vz. Word"), ("cf. Word", "cz. Word"),
                             ("`a. B`", "a. B"), ('"Stop. Now."', "Stop. Now."),
                             ("a; Word", "a. Word"), ("a: Word", "a. Word"),
                             ("v1.864.1 Word", "v1. 864.1 Word"), ("etc. next", "etc. Next")):
            count += case(log(bullet(words(3), words(3), "Word " + inner + " end.")))
            count += case(log(bullet(words(3), words(3), "Word " + split + " end.")),
                          expected=1, needle="has 4 sentences")
        # Nested items and continuation lines join their bullet.
        count += case(log("- One.\n  - Two.\n  continued here.\n  - Three."))
        count += case(log("- One.\n  - Two.\n  - Three.\n  - Four."), expected=1,
                      needle="CHANGELOG.md:7: bullet (2026-11-27 -), not in")
        # Fail closed on text outside a "- " bullet: a paragraph, a "*" item or an indented
        # item after a blank line, or text right under a heading. Twins are "- " bullets.
        for stray in (words(40), "* " + words(40), "  - " + words(40)):
            count += case(log(three, "", stray), expected=1,
                          needle="  FAIL  CHANGELOG.md:9: text under a dated heading outside")
        count += case(log(three, "", bullet(words(20), ref=" (#2)")))
        count += case(log(three).replace("## 2026-11-27\n\n", "## 2026-11-27\nNote.\n"),
                      expected=1, needle="CHANGELOG.md:6: text under a dated heading outside")
        # Fence lines fail, inside a bullet or not, and on a bullet's own first line or a
        # nested item's; the twins use a code span.
        count += case(log(three, "```", "code", "```"), expected=1,
                      needle="CHANGELOG.md:8: fence line under a dated heading",
                      also=("CHANGELOG.md:10: fence line",))
        count += case(log("- One.\n  ~~~\n  x\n  ~~~"), expected=1,
                      needle="CHANGELOG.md:8: fence line under a dated heading")
        count += case(log("- One.\n  `x`"))
        for opener in ("- ```", "- ~~~python", "-  ```", "  - ```"):
            count += case(log(three, opener, "code"), expected=1,
                          needle="CHANGELOG.md:8: fence line under a dated heading")
        count += case(log(three, "- `x`"))
        # Duplicate bullet texts fail, listed or not; the twin differs in its reference.
        count += case(log(three, three), expected=1,
                      needle="CHANGELOG.md:8: bullet repeats the text of the bullet at "
                             "CHANGELOG.md:7")
        count += case(log(three, three.replace("(#1)", "(#2)")))
        count += case(log(four, four), legacy=entry(four) + "\n", expected=1,
                      needle="CHANGELOG.md:8: bullet repeats the text")
        # A new version sentence fails, in each recorded form, even in a compliant bullet;
        # a listed legacy bullet keeps its old one until its batch. The twins name the files
        # without assigning a version.
        for form in (VERSION_FILES + " go to 1.0.5.",
                     VERSION_FILES + " stay at main's value, 1.0.7, because main is higher.",
                     VERSION_FILES + " go to the pull request's version.",
                     VERSION_FILES.replace(" and", ", and") + " go to 1.0.5.",
                     "`VERSION`, `plugin/plugin.json` and `SKILL.md` go to 1.0.1328.",
                     "`VERSION`, `plugin.json` and `SKILL.md` are 1.0.1319.",
                     "`VERSION`, `plugin/plugin.json` and the plugin's `SKILL.md` move to "
                     "`1.0.1289`.",
                     "`VERSION`, `plugin/plugin.json` and the plugin SKILL.md move to 1.0.1294.",
                     "`VERSION`, `plugin/plugin.json` and the plugin's `SKILL.md` carry the "
                     "version bump.",
                     "`VERSION` and `plugin/plugin.json` are bumped.",
                     "`VERSION` and `plugin/plugin.json` are updated.",
                     "`VERSION` and `plugin/plugin.json` stay at main's value.",
                     "`VERSION` and `plugin/plugin.json` move to this pull request's number.",
                     "`VERSION` and `plugin/plugin.json`  stays  at 1.0.9."):
            count += case(log(bullet(words(3), form)), expected=1,
                          needle="CHANGELOG.md:7: bullet (2026-11-27 #1), not in " + LEGACY
                                 + ", restates the version")
        for form in (VERSION_FILES + " are unchanged.",
                     "A gate compares `VERSION` to `plugin/plugin.json`'s version.",
                     "`VERSION` and `plugin/plugin.json` are read by the gate."):
            count += case(log(bullet(words(3), form)))
        old = bullet(words(25), words(25), words(25), VERSION_FILES + " go to 1.0.5.")
        count += case(log(old), legacy=entry(old) + "\n")
        # A bullet dated from 2026-12-12 can be copied into later release notes, so an
        # internal term, a bare version, a whole-scope claim or an unqualified whole-suite
        # claim about every pull request fails there. Each twin is the same bullet a day
        # earlier, and the forms after them pass on 2026-12-12.
        public = "CHANGELOG.md:7: bullet (2026-12-12 #1), not in " + LEGACY + ", dated from "
        for form, needle in (
                ("Messages now use the title Maintainer Prime, as fleet rule 12 requires.",
                 "holds an internal term: 'fleet'"),
                ("A review clause holds until the AIQT pin reaches 1.1.1.",
                 "holds an internal term: 'AIQT'"),
                ("A review clause holds until the AIQT pin reaches 1.1.1.",
                 "holds a bare version, which can read as the project's own: '1.1.1'"),
                ("Release check 6 accepts a pull request's own bullet.",
                 "holds an internal term: 'check 6'"),
                ("The check 6 test for a legacy hash-style own bullet now fails.",
                 "holds an internal term: 'check 6'"),
                ("This is a patch release of everything merged since the previous release.",
                 "holds a claim to cover a release's whole scope: 'everything merged since'"),
                ("CI now runs the whole gate suite on every pull request in parallel mode.",
                 "says every pull request runs the whole suite"),
                ("The contributing guide now says every pull request runs the whole suite.",
                 "says every pull request runs the whole suite"),
                # Only the version rule skips code spans; the other rules read their text.
                ("A review clause holds until the `AIQT` pin reaches `1.1.1`.",
                 "holds an internal term: 'AIQT'"),
                ("Messages now use the title Maintainer Prime, as `fleet` rule 12 requires.",
                 "holds an internal term: 'fleet'"),
                ("Messages now use the title Maintainer Prime, as `fleet` rule 12 requires.",
                 "holds an internal term: 'rule 12'"),
                ("Release `check 6` accepts a pull request's own bullet.",
                 "holds an internal term: 'check 6'"),
                ("The `TODO.md` `row 3.135` moved.", "holds an internal term: 'row 3.135'"),
                ("This covers `everything merged since` the previous release.",
                 "holds a claim to cover a release's whole scope: 'everything merged since'"),
                ("The guide says `every pull request runs the whole suite`.",
                 "says every pull request runs the whole suite"),
                # Other internal labels: backlog rows, rules, pending questions, self-test cases.
                ("`DONE.md` row 3.135 now says what moved.", "holds an internal term: 'row 3.135'"),
                ("`TODO.md` rows 3.134 and 3.135 move to `DONE.md`.",
                 "holds an internal term: 'rows 3.134'"),
                ("Messages now use the title Maintainer Prime, as rule 12 requires.",
                 "holds an internal term: 'rule 12'"),
                ("Row 3.147 carries its rule 3a.8 read-back.",
                 "holds an internal term: 'rule 3a.8'"),
                ("`PENDING-DECISIONS.md` closes P7 and P8.", "holds an internal term: 'P7'"),
                ("`PENDING-DECISIONS.md` closes P7 and P8.", "holds an internal term: 'P8'"),
                ("T17's Ctrl-C case now reads reports.", "holds an internal term: 'T17'"),
                ("The T9, T22 and T23 cases pass.", "holds an internal term: 'T22'"),
                ("Seat 3 now runs the review.", "holds an internal term: 'Seat 3'"),
                # Whole-suite paraphrases.
                ("All pull requests run the whole suite.",
                 "says every pull request runs the whole suite"),
                ("Each pull request runs the whole suite.",
                 "says every pull request runs the whole suite"),
                ("Every PR runs the whole suite.", "says every pull request runs the whole suite"),
                ("Every pull request runs the full suite.",
                 "says every pull request runs the whole suite"),
                ("The guide now says that pull requests run the whole suite.",
                 "says every pull request runs the whole suite"),
                ("CI runs the whole suite on all pull requests.",
                 "says every pull request runs the whole suite"),
                ("PRs run the whole suite.", "says every pull request runs the whole suite"),
                ("CI runs the whole suite on pull requests.",
                 "says every pull request runs the whole suite"),
                ("Pull requests are checked by the whole suite.",
                 "says every pull request runs the whole suite"),
                ("Every merged pull request ran the whole suite.",
                 "says every pull request runs the whole suite"),
                # "ready" exempts only as a word qualifying the pull request.
                ("A ready-made template runs the whole suite on every pull request.",
                 "says every pull request runs the whole suite"),
                ("The guide is ready: every pull request runs the whole suite.",
                 "says every pull request runs the whole suite"),
                # A backtick run that no run of its length closes is plain text, so it hides
                # nothing; each code span becomes a space, so "tag" and the version stay apart.
                ("A stray ` tick precedes 1.1.1 and ``code`` follows.",
                 "holds a bare version, which can read as the project's own: '1.1.1'"),
                ("The old tag`v`1.1.1 is gone.",
                 "holds a bare version, which can read as the project's own: '1.1.1'"),
                # Scope claims beyond the first forms.
                ("Every merge since the previous release changed guides.",
                 "holds a claim to cover a release's whole scope: 'Every merge since'"),
                ("Each pull request merged since the last release is listed.",
                 "holds a claim to cover a release's whole scope: "
                 "'Each pull request merged since'"),
                # A project name before a version does not make it upstream.
                ("This is Release 1.1.1 of the skill.",
                 "holds a bare version, which can read as the project's own: '1.1.1'"),
                ("The plugin moves to version 1.1.2 next.",
                 "holds a bare version, which can read as the project's own: '1.1.2'")):
            count += case(log(bullet(words(3), form), date="2026-12-12"), expected=1,
                          needle=public, also=(needle,))
            count += case(log(bullet(words(3), form), date="2026-12-11"))
        for form in ("Release v1.1.1 targets the merge of PR 34.",
                     "The release check now reads `1.1.1` from `VERSION`.",
                     "Check run 150804044390 is from a run of the whole suite.",
                     "CI says every non-draft pull request runs the whole suite.",
                     "CI runs the whole suite on every pull request that is ready for review.",
                     "All non-draft pull requests run the full suite.",
                     "Pull requests that are ready for review run the whole suite.",
                     "CI runs the whole suite on every ready pull request.",
                     "Non-draft PRs run the whole suite.",
                     # A code span is a backtick run and the next run of its length, so a
                     # double-backtick span hides its version, even around a lone backtick.
                     "The value is ``a 1.1.1 b`` here.",
                     "The span ``a ` 1.1.1`` holds a lone backtick.",
                     # Each span becomes a space, so the text on either side is not glued
                     # into a version.
                     "Values 1.1`x`.1 stay apart.",
                     # Upstream protocol, standard and version names pass.
                     "The guide now requires TLS 1.3 and cites RFC 9110.",
                     "Python 3.14.7 is pinned, and Certbot 5.10.0 renews the certificate.",
                     "The guide covers Ray 2.58.0 and Tomcat 11.0.27.",
                     "The guide now pins Node.js 22.14.0.",
                     "The release check checks 2 files.",
                     "Seat counts are not recorded.",
                     "Earlier merges since the previous release changed guides.",
                     "The p95 latency and t3 instance sizes are unchanged.",
                     "The firewall rules now drop the port."):
            count += case(log(bullet(words(3), form), date="2026-12-12"))
        # Legacy list: a listed non-compliant bullet passes, and nothing else does.
        count += case(log(four), legacy=entry(four) + "\n",
                      needle=OK + "1 bullets, 0 within 3 sentences of 25 words, 1 listed")
        count += case(log(three), legacy=entry(three) + "\n", expected=1,
                      needle=f"  FAIL  {LEGACY}:1: {entry(three)[:12]} (CHANGELOG.md:7) now "
                             "complies; delete the line")
        edited = four.replace("Word", "Ward", 1)
        count += case(log(edited), legacy=entry(four) + "\n", expected=1,
                      needle=f"{LEGACY}:1: {entry(four)[:12]} matches no bullet",
                      also=("has 4 sentences; at most 3",))
        count += case(log(four), legacy=entry(four) + "\n" + entry(four) + "\n", expected=1,
                      needle=f"{LEGACY}:2: {entry(four)[:12]} repeats line 1")
        other = bullet(words(30), ref=" (#2)")
        lines = sorted([entry(four), entry(other, ref="#2")], reverse=True)
        count += case(log(four, other), legacy="\n".join(lines) + "\n", expected=1,
                      needle="is out of order; sort by hash")
        count += case(log(four, other), legacy="\n".join(sorted(lines)) + "\n",
                      needle="2 listed in")
        count += case(log(four), legacy=entry(four, ref="#9") + "\n", expected=1,
                      needle=f"{LEGACY}:1: says 2026-11-27 #9, but its bullet at "
                             "CHANGELOG.md:7 is 2026-11-27 #1")
        count += case(log(four), legacy="# comment\n" + entry(four)[:-1] + "x\n", expected=1,
                      needle=f"{LEGACY}:2: malformed line")
        # The cut-off: a listed bullet dated after 2026-11-27 fails; the twin is dated on it.
        count += case(log(four, date="2026-11-28"), legacy=entry(four, date="2026-11-28") + "\n",
                      expected=1, needle=f"{LEGACY}:1: {entry(four)[:12]} is dated 2026-11-28, "
                                         "after the cut-off 2026-11-27")
        # LEGACY_MAX: the list must hold exactly that many entries.
        count += case(log(four), legacy=entry(four) + "\n", legacy_max=0, expected=1,
                      needle=f"  FAIL  {LEGACY}: 1 entries, more than LEGACY_MAX (0)")
        count += case(log(four), legacy=entry(four) + "\n", legacy_max=2, expected=1,
                      needle=f"  FAIL  {LEGACY}: 1 entries, but LEGACY_MAX is 2; lower")
        # The base copy: every listed hash must be in the list at the merge base. An edited
        # legacy bullet relisted under its new hash fails; its twin is the unedited bullet.
        base = {"CHANGELOG.md": log(four, other),
                LEGACY: "\n".join(sorted([entry(four), entry(other, ref="#2")])) + "\n"}
        same = {"CHANGELOG.md": log(four), LEGACY: entry(four) + "\n"}
        count += git_case({"CHANGELOG.md": log(four), LEGACY: entry(four) + "\n"}, same,
                          needle=", every entry in the list at ", absent=("  SKIP  ",))
        count += git_case(same, {"CHANGELOG.md": log(edited), LEGACY: entry(edited) + "\n"},
                          expected=1, needle=f"{LEGACY}:1: {entry(edited)[:12]} is not in the "
                                             "list at the base commit")
        # A batch only deletes lines: rewriting one listed bullet and deleting its line passes.
        count += git_case(base, {"CHANGELOG.md": log(four, bullet(words(20), ref=" (#2)")),
                                 LEGACY: entry(four) + "\n"},
                          needle=", every entry in the list at ")
        # BASE_SHA names the base when set; one git cannot resolve fails.
        count += git_case(same, same, origin=False, env={"BASE_SHA": None},
                          needle=", every entry in the list at ")
        count += git_case(same, same, env={"BASE_SHA": "0" * 40}, expected=1,
                          needle=f"  FAIL  {LEGACY}: cannot compare with the base copy: "
                                 "BASE_SHA '0000")
        count += git_case(same, same, env={"BASE_SHA": "--all"}, expected=1,
                          needle="does not name a local commit")
        # A base with neither the list nor the gate (the pull request that adds the gate) is
        # skipped, even under GitHub Actions. A base with the gate but no list is a SKIP
        # locally and a finding under GitHub Actions.
        for env in (None, {"GITHUB_ACTIONS": "true"}):
            count += git_case({"CHANGELOG.md": log(four)}, same, env=env,
                              needle=f"  SKIP  {LEGACY}: not compared with the base copy: the "
                                     "base commit ", also=("predates the gate", OK))
        gated = {"CHANGELOG.md": log(four), "tools/check_changelog_bullets.py": "# gate\n"}
        count += git_case(gated, same, needle="has tools/check_changelog_bullets.py but no "
                                              + LEGACY, also=("  SKIP  ", OK))
        count += git_case(gated, same, env={"GITHUB_ACTIONS": "true"}, expected=1,
                          needle=f"  FAIL  {LEGACY}: cannot compare with the base copy: the "
                                 "base commit ", also=("but no " + LEGACY,))
        # A git error at the base is a finding, locally and under GitHub Actions: with the
        # base commit's root tree object deleted, git merge-base succeeds and git ls-tree
        # fails, which must not read as a base that predates the gate.
        for env in (None, {"GITHUB_ACTIONS": "true"}):
            count += git_case(same, same, env=env, drop_tree=True, expected=1,
                              needle=f"  FAIL  {LEGACY}: cannot compare with the base copy: "
                                     "git ls-tree ", also=(" failed: ",), absent=("  SKIP  ",))
        # No base ref: a SKIP locally, a finding under GitHub Actions; the same holds outside
        # a work tree, as in every fixture case above.
        count += git_case(same, same, origin=False,
                          needle="BASE_SHA is unset and refs/remotes/origin/main does not exist",
                          also=(OK,))
        count += git_case(same, same, origin=False, env={"GITHUB_ACTIONS": "true"}, expected=1,
                          needle=f"  FAIL  {LEGACY}: cannot compare with the base copy: "
                                 "BASE_SHA is unset")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root, same)
            code, output = run(root, legacy_max=1, env={"GITHUB_ACTIONS": "true"})
            count += verify(code, output, 1, "not the top of a git work tree", (), ())
        # git that cannot run (an empty PATH): a SKIP locally, a finding under GitHub Actions.
        with tempfile.TemporaryDirectory() as directory:
            root, empty = Path(directory) / "tree", Path(directory) / "empty"
            root.mkdir()
            empty.mkdir()
            write(root, same)
            code, output = run(root, legacy_max=1, env={"PATH": str(empty)})
            count += verify(code, output, 0, f"  SKIP  {LEGACY}: not compared with the base "
                            "copy: git cannot run (", (OK,), ())
            code, output = run(root, legacy_max=1,
                               env={"PATH": str(empty), "GITHUB_ACTIONS": "true"})
            count += verify(code, output, 1, f"  FAIL  {LEGACY}: cannot compare with the base "
                            "copy: git cannot run (", (), ())
        # --list-legacy prints exactly the non-compliant bullets, sorted, after a header.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "CHANGELOG.md").write_text(log(three, other, four), encoding="utf-8")
            code, output = run(root, "--list-legacy")
            body = [line for line in output.split("\n") if line and not line.startswith("#")]
            assert code == 0 and body == sorted([entry(four), entry(other, ref="#2")]), output
            count += 1
        # Fail closed: CR, no bullet, a missing or non-UTF-8 file.
        count += case(log(three).replace("\n", "\r\n"), expected=1,
                      needle="CHANGELOG.md:1: this line holds a carriage return")
        count += case(log(three), legacy="\r\n", expected=1,
                      needle=f"{LEGACY}: the list holds a carriage return")
        count += case(log(), expected=1, needle="no bullet under a dated")
        count += case(log(three), expected=2, needle="  FAIL  cannot check CHANGELOG.md:",
                      missing=("CHANGELOG.md",))
        count += case(log(three), expected=2, needle=f"  FAIL  cannot check {LEGACY}:",
                      missing=(LEGACY,))
        count += case(log(three).encode("utf-8") + b"\xff\n", expected=2,
                      needle="  FAIL  cannot check CHANGELOG.md: 'utf-8' codec can't decode")
        count += case(log(three), legacy=b"\xff\n", expected=2,
                      needle=f"  FAIL  cannot check {LEGACY}: 'utf-8' codec can't decode")
        # Known limits: a boundary inside parentheses still splits, and a blank-looking
        # letter (U+3164, Lo) or symbol (U+2800, So) is not a separator, so it glues words.
        count += case(log(bullet(words(3), words(3), "Word (see a. Word) end.")), expected=1,
                      needle="has 4 sentences")
        for glue in ("\u3164", "\u2800"):
            count += case(log(bullet(words(24, "") + f" a{glue}b.")))
        # The shipped gate, unchanged, on the real CHANGELOG.md: regenerating the list
        # passes as it stands, and fails once it would exempt a new non-compliant bullet.
        code, output = regenerated("")
        assert code == 0 and "  FAIL  " not in output and " listed in " in output, output
        count += 1
        code, output = regenerated(bullet(words(30), ref=" (#99999)"))
        assert code == 1 and "entries, more than LEGACY_MAX" in output, output
        count += 1
    except (AssertionError, OSError, subprocess.SubprocessError) as exc:
        print(f"  FAIL  changelog-bullets gate self-test: {exc}")
        return 1
    print(f"  ok    {count} recorded cases for the changelog-bullets gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
