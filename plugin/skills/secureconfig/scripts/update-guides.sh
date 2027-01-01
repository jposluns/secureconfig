#!/usr/bin/env bash
# Refresh the bundled guides to the latest published release, or report that none is available.
#
# The plugin bundles its guides so that it works with no network at all. That is the whole point
# of bundling, and the cost is that the bundle freezes at the version it records. This script is
# the other half: run it when you DO have network, on whatever schedule suits you.
#
# It takes no argument but --help (or -h), which prints the usage and changes nothing. Any other
# argument is refused with status 2 before anything is read or fetched.
#
# It works in both installs. In a plugin install, where ../../plugin.json exists, it reads the
# installed version from plugin.json, refuses unless SKILL.md's metadata.version records the same
# version, and re-pins both. In a skill-only install (the skill folder alone, as a chat upload
# holds), there is no plugin.json, and it reads and re-pins only SKILL.md's metadata.version.
#
# It reads the latest published GitHub release, never the moving main branch: it asks the GitHub
# API for that release's tag and then downloads the manifest and the guides from that tag. A
# release is cut only after the release checks pass, and its tag is never moved once published.
#
# It will not leave you worse off than it found you. Everything is fetched and verified into a
# temporary directory first, and the installed bundle is replaced only once every file has matched
# the digest the publisher recorded for it. Any failure before that replacement leaves the working
# bundle untouched. The manifest is read once, as bytes, by one python3 -I program, as a closed
# format: a manifest that is over 65536 bytes or holds a NUL or CR byte, any line that is not exactly
# 64 lowercase hex digits, two spaces and the name of a .md guide, and a repeated name are each a
# failure. The same program then checks each fetched guide's SHA-256, computed with hashlib,
# against the digest from that one read, and refuses a missing or an extra file. No sha256sum runs.
# It never replaces the bundle with an older release than the one installed.
#
# One limit is accepted, not handled: SKILL.md and plugin.json are replaced by two renames, and no
# trap can run for a signal that cannot be caught, such as SIGKILL, or for a power loss. If one
# of those stops the script between the two renames, SKILL.md records the new version and
# plugin.json the old one, every later run refuses because the two disagree, and a .SKILL.md.*
# file beside SKILL.md may hold the old copy. Reinstall the whole plugin from its latest release,
# as the refusal says (an update can do nothing when plugin.json already records that release),
# not only the skill folder, which holds no plugin.json and so would leave the two disagreeing.
# The refusal names no version to set by hand because the script cannot tell this state, in which
# the guides already match SKILL.md, from a hand edit of either file, so it cannot know which
# version, if either, the installed guides match.
set -euo pipefail

# Every argument is checked before --help is answered, so a mistyped one is refused wherever it
# stands. The refused argument is not shown, since it may carry a terminal escape.
help=''
for arg in "$@"; do
  case $arg in
    -h | --help) help=1 ;;
    *)
      echo "update-guides.sh: unknown argument; it takes none but --help. Nothing was fetched or changed" >&2
      exit 2 ;;
  esac
done
if [ -n "$help" ]; then
  echo "Usage: update-guides.sh [--help]

Replace the installed guides with those of the latest published release. With no argument it asks
GitHub for that release, which needs the network. If the release is newer than the installed
version, it checks every guide against the release's digests, replaces the installed guides and
records the new version. Otherwise it changes nothing.

  -h, --help  print this text; nothing is fetched or changed

Exit status: 0 when the guides were updated or there was nothing to do, 2 for an unknown argument,
and any status but 0 when the update was refused or failed."
  exit 0
fi

REPO="https://raw.githubusercontent.com/jposluns/secureconfig"
API="https://api.github.com/repos/jposluns/secureconfig/releases/latest"
# The skill folder is the physical one, every symbolic link resolved (cd -P, pwd -P), as
# check-updates.py finds it with os.path.realpath, so a skill folder reached through a link is
# still the plugin install it belongs to, not a skill-only install. CDPATH is cleared for each cd
# and its output discarded, so an inherited CDPATH can neither redirect the cd nor add a line to
# the path. A link at the script file itself is not followed: dirname "$0" is the folder of the
# path as invoked, and check-updates.py takes the folder of its own path the same way.
here="$(CDPATH='' cd -P -- "$(dirname -- "$0")/.." >/dev/null && pwd -P)"
refs="$here/references"

# A version is three dot-separated runs of the ASCII digits 0123456789, N.N.N, and nothing else.
# The digits are listed one by one, not written as a range, because in a UTF-8 locale a range in
# [[ =~ ]] can also match other digits, such as Arabic-Indic or superscript ones. The installed and
# the published version are both matched against it before either is compared, printed or written,
# and a value that fails is refused without being shown, since it may carry a terminal escape or be
# very long. [[ =~ ]] anchors ^ and $ to the whole value, not to a line, so a second line cannot
# slip past. The installed version is the plugin.json string itself, or in a skill-only install the
# quoted SKILL.md metadata.version string itself. Of the published VERSION file,
# exactly one trailing line end (one CR LF, or else one LF) is dropped before the match, and
# everything else, any other whitespace included, must match. A release tag is a "v" and then such
# a version, matched the same way before it is used in a URL or compared.
version_re='^[0123456789]+(\.[0123456789]+){2}$'
tag_re='^v[0123456789]+(\.[0123456789]+){2}$'

# Each python3 -I below runs in isolated mode: the current directory and the PYTHON* variables
# stay out of the import path, so a json.py where this is run from is never imported.
#
# SKILL.md's metadata.version is read and rewritten by the one python3 -I program below, with the
# standard library only and no YAML package. It does not model YAML. It accepts only the one front
# matter shape this project ships and refuses any other front matter, in one line, as ambiguous.
# SKILL.md is read as bytes (at most 1 MiB, no NUL, strict UTF-8). Its first line must be exactly
# ---, and the front matter runs to the next line of exactly ---. Each line between is one of three:
# a top-level line, exactly a key, a colon, one space and a value; the one metadata: line, with
# nothing after the colon; or a metadata line, exactly two spaces and then a key, a colon, one space
# and a value, which may follow only metadata: or another metadata line. A key is [a-z][a-z0-9_-]*
# that is not one PyYAML 6 reads as a bool or null, such as yes, on or null, and appears once at
# its level. A value is a double-quoted value on one line with no backslash or
# double quote inside, or a plain value on one line that does not start with a space or an
# indicator character, holds no ": " and no " #", does not end in a colon or a space, is not
# exactly = or << (YAML 1.1 gives those two a special type), and is not a whole value that PyYAML 6
# resolves as a bool, an int, a float, a null or a timestamp (IMPLICIT below), such as yes, Off,
# ~ or Null. Some of those, such as 0b_ or
# 2001-02-30, it cannot build, so each is refused; quote it to keep it. A plain value that only
# starts with a digit, + or a dot, such as 0BSD or 1.0.1603, is a string and accepted. No control character,
# tab, CR, NEL, line or paragraph separator, BOM or non-character U+FFFE or U+FFFF is accepted
# anywhere in a line. So a blank or comment line, a list, a block scalar, a flow collection, a single-quoted
# value, an anchor, alias or tag, a tab, a repeated key, a ... marker and any other indentation are
# each refused. metadata.version must be a double-quoted N.N.N of ASCII digits. "read" prints the
# version or nothing, and the value is never shown otherwise. "stage" writes a copy of SKILL.md,
# with only that line's value changed and only if it still holds the expected version, into a file
# the script has just created beside it with mktemp, which the script renames over SKILL.md once
# the guides are replaced. Any failure there is a one-line refusal. check-updates.py holds the same
# grammar, character for character, and a test runs both over the same cases.
# shellcheck disable=SC2016  # the single quotes hold Python source, which bash must not expand
skill_tool='
import os, re, stat, sys

MAX = 1 << 20
# The front matter grammar, the same character for character in check-updates.py.
BAD = r"\x00-\x1f\x7f-\x9f￾￿  ﻿"
VALUE = (r"\x22[^\x22\\" + BAD + r"]*\x22"
         r"|[^ \x22\x27\[\]{}|>&*!%@`#?,:\-" + BAD + r"][^" + BAD + r"]*")
LINE = re.compile(r"(  )?([a-z][a-z0123456789_-]*): (" + VALUE + r")")
VERSION = re.compile(r"\x22([0123456789]+(?:\.[0123456789]+){2})\x22")
# The plain values YAML 1.1, as PyYAML 6 resolves it, reads as an int, a float or a timestamp, some
# of which (0b_, 2001-02-30) it cannot build, or as a bool or null, in exactly the case forms its
# resolver lists (yes, No, OFF, ~, Null and so on; not yEs); D lists the ASCII digits. A plain value
# that merely starts with a digit, + or a dot, such as 0BSD, 3d-printing or 1.0.1603, is a string.
D = "[0123456789]"
U = "[0123456789_]"
IMPLICIT = re.compile(
    r"[-+]?" + D + U + r"*\." + U + r"*(?:[eE][-+]" + D + r"+)?|\." + D + U + r"*(?:[eE][-+]"
    + D + r"+)?|[-+]?" + D + U + r"*(?::[012345]?" + D + r")+\." + U + r"*"
    r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)|[-+]?0b[01_]+|[-+]?0[01234567_]+"
    r"|[-+]?(?:0|[123456789]" + U + r"*)|[-+]?0x[0123456789abcdefABCDEF_]+"
    r"|[-+]?[123456789]" + U + r"*(?::[012345]?" + D + r")+|" + D + r"{4}-" + D + r"{2}-" + D
    + r"{2}|" + D + r"{4}-" + D + r"{1,2}-" + D + r"{1,2}(?:[Tt]|[ \t]+)" + D + r"{1,2}:" + D
    + r"{2}:" + D + r"{2}(?:\." + D + r"*)?(?:[ \t]*(?:Z|[-+]" + D + r"{1,2}(?::" + D
    + r"{2})?))?|yes|Yes|YES|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF"
    r"|~|null|Null|NULL")


def front_matter_version(text):
    """(line index, version) when text opens with the shipped front matter shape, else None."""
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return None
    top, meta, found, in_meta = set(), set(), None, False
    for number in range(1, lines.index("---", 1)):
        line = lines[number]
        if line == "metadata:":
            if "metadata" in top:
                return None
            top.add("metadata")
            in_meta = True
            continue
        match = LINE.fullmatch(line)
        if match is None:
            return None
        nested, key, value = match.groups()
        # A key PyYAML 6 reads as a bool or null (yes, on, null and so on) is refused, so two such
        # keys never become one and no key becomes True or None.
        if IMPLICIT.fullmatch(key):
            return None
        if value[0] != "\x22" and (": " in value or " #" in value or value[-1] in ": "
                                   or value in ("=", "<<") or IMPLICIT.fullmatch(value)):
            return None
        if nested is None:
            if key in top:
                return None
            top.add(key)
            in_meta = False
            continue
        if not in_meta or key in meta:
            return None
        meta.add(key)
        if key == "version":
            version = VERSION.fullmatch(value)
            if version is None:
                return None
            found = (number, version.group(1))
    return found


def parse(path):
    """(lines, line index, version), or None when anything is off."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX + 1)
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if len(raw) > MAX or "\0" in text:
        return None
    found = front_matter_version(text)
    if found is None:
        return None
    return text.split("\n"), found[0], found[1]


def stage(path, staged, old, new, label):
    parsed = parse(path)
    if parsed is None or parsed[2] != old or os.path.islink(path):
        sys.stderr.write("SKILL.md no longer records the installed version; refusing to update, "
                         "nothing changed\n")
        sys.exit(1)
    lines, number, _ = parsed
    lines[number] = "  version: \"" + new + "\""
    write_staged(staged, path, "\n".join(lines).encode("utf-8"), label)


def write_staged(staged, path, body, label):
    """Fill the empty file mktemp created for this run, never following a link, with the mode of
    path; any failure is one line on stderr and exit 1, with nothing replaced."""
    try:
        mode = stat.S_IMODE(os.lstat(path).st_mode)
        fd = os.open(staged, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
        with os.fdopen(fd, "wb") as fh:
            info = os.fstat(fh.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
                raise OSError("not the file this run created")
            fh.write(body)
            os.fchmod(fh.fileno(), mode)
    except (OSError, ValueError):
        sys.stderr.write("could not write the " + label + " beside it; refusing to "
                         "update, nothing changed\n")
        sys.exit(1)


def stage_plugin(path, staged, old, new):
    import json
    try:
        if os.path.islink(path):
            raise ValueError
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or data.get("version") != old:
            raise ValueError
    except (OSError, ValueError, RecursionError, MemoryError):
        sys.stderr.write("plugin.json no longer records the installed version; refusing to "
                         "update, nothing changed\n")
        sys.exit(1)
    data["version"] = new
    write_staged(staged, path, (json.dumps(data, indent=2) + "\n").encode("utf-8"),
                 "new copy of plugin.json")


if sys.argv[1] == "read":
    parsed = parse(sys.argv[2])
    print(parsed[2] if parsed else "")
elif sys.argv[1] == "stage-plugin":
    stage_plugin(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
else:
    stage(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
'
skill_md="$here/SKILL.md"
# The new copies of SKILL.md and plugin.json are created by mktemp, with O_EXCL and a name only
# this run owns, just before the guides are replaced; until then these are empty, and the trap
# removes only what this run created.
skill_new=''
plugin_new=''
skill_old=''
skill_current=$(python3 -I -c "$skill_tool" read "$skill_md")

# A plugin install has ../../plugin.json; a skill-only install has none. Anything at that path,
# a dangling link included, makes it a plugin install, so a damaged one is refused, not skipped.
# A ../.. that cannot be entered, as in a container that hides it, holds no readable plugin.json,
# so it is the skill-only branch, as in check-updates.py, rather than an abort under set -e.
if plugin_dir=$(CDPATH='' cd -P -- "$here/../.." >/dev/null 2>&1 && pwd -P); then
  plugin_json="$plugin_dir/plugin.json"
else
  plugin_json=''
fi
if [ -n "$plugin_json" ] && { [ -e "$plugin_json" ] || [ -L "$plugin_json" ]; }; then
  current=$(python3 -I -c '
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as fh:
        version = json.load(fh).get("version")
except (OSError, ValueError, AttributeError, RecursionError, MemoryError):
    version = None
ok = isinstance(version, str) and version.isascii() and version.isprintable()
print(version if ok else "")
' "$plugin_json")
  if ! [[ $current =~ $version_re ]]; then
    echo "plugin.json records no version of the form N.N.N; refusing to update, nothing changed" >&2
    exit 1
  fi
  if ! [[ $skill_current =~ $version_re ]]; then
    echo "SKILL.md records no metadata.version of the form N.N.N, or its front matter has a line this script does not read; refusing to update, nothing changed" >&2
    exit 1
  fi
  # The two are kept equal at every release, so a difference means a damaged or hand-edited
  # install, and neither can be trusted as the version to compare against or to keep.
  # A run stopped between its two renames by a signal no trap can catch leaves exactly this state
  # (the limit stated in the header), but so does a hand edit of either file, in either direction.
  # Setting either version by hand could make a later run skip guides that are older than the
  # version kept, so the first line names both and the second gives the one recovery that is safe
  # either way: this branch runs only in a plugin install, so it is the whole plugin that is
  # reinstalled (not updated, which does nothing when plugin.json already records the latest
  # release), and line for line the same recovery is given wherever a put-back fails.
  if [ "$skill_current" != "$current" ]; then
    echo "plugin.json records $current but SKILL.md records $skill_current; refusing to update, nothing changed" >&2
    echo "to recover, reinstall the whole plugin from its latest release, not only the skill folder, which holds no plugin.json; then delete any .SKILL.md.* file left beside SKILL.md and run this again" >&2
    exit 1
  fi
else
  plugin_json=''
  current=$skill_current
  if ! [[ $current =~ $version_re ]]; then
    echo "SKILL.md records no metadata.version of the form N.N.N, or its front matter has a line this script does not read; refusing to update, nothing changed" >&2
    exit 1
  fi
fi

# A symbolic link at SKILL.md or plugin.json is refused, the same way for both: renaming the new
# copy over it would replace the link and leave the file it points to at the old version, and
# writing through it would change a file outside this install that the script does not own.
if [ -L "$skill_md" ]; then
  echo "SKILL.md is a symbolic link; refusing to update, nothing changed" >&2
  exit 1
fi
if [ -n "$plugin_json" ] && [ -L "$plugin_json" ]; then
  echo "plugin.json is a symbolic link; refusing to update, nothing changed" >&2
  exit 1
fi

work=$(mktemp -d)
# An exit between the SKILL.md rename and the plugin.json rename, a signal included, puts SKILL.md
# back from its exact copy, so both pins again record the old version and the next run repeats the
# update. That state is told apart by the files, not by the variables alone: the new SKILL.md is
# gone (renamed) while the new plugin.json is still there (not renamed). HUP, INT and TERM exit
# through this trap; bash runs a trap only after the command it is waiting on ends, so a signal
# that arrives during a rename takes effect after that rename, never inside it.
cleanup() {
  if [ -n "$skill_old" ] && [ -n "$plugin_new" ] && [ -e "$plugin_new" ] \
      && { [ -z "$skill_new" ] || ! [ -e "$skill_new" ]; }; then
    if ! [ -e "$skill_old" ] && ! [ -L "$skill_old" ]; then
      # The put-back rename below had already finished when the signal was acted on.
      echo "stopped after plugin.json could not be replaced; SKILL.md was put back from its backup copy, so both still record $current and the next run repeats the update" >&2
    elif mv -f -- "$skill_old" "$skill_md"; then
      echo "stopped after SKILL.md was replaced; SKILL.md was put back from its backup copy, so both still record $current and the next run repeats the update" >&2
    else
      # The same state and the same two lines as when the put-back after plugin.json fails below.
      echo "stopped after SKILL.md was replaced and could not put it back, so plugin.json records $current but SKILL.md records $latest; its backup copy is kept at $skill_old" >&2
      echo "to recover, reinstall the whole plugin from its latest release, not only the skill folder, which holds no plugin.json; then delete any .SKILL.md.* file left beside SKILL.md and run this again" >&2
    fi
    skill_old=''
  fi
  rm -rf "$work"
  if [ -n "$skill_new" ]; then rm -f -- "$skill_new"; fi
  if [ -n "$plugin_new" ]; then rm -f -- "$plugin_new"; fi
  if [ -n "$skill_old" ]; then rm -f -- "$skill_old"; fi
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# The latest published release, from the GitHub API. That endpoint never answers with a draft or a
# pre-release, and answers 404 when there is no release, which curl -f turns into a failure. The
# answer is untrusted text: only its tag_name is used, and only after the tag form check below.
# The body is read through a bounded read, and a release object that says it is a draft or a
# pre-release, or lacks those fields, is refused.
: > "$work/release.json"
if ! curl -fsS --max-time 30 -o "$work/release.json" "$API"; then
  echo "could not read the latest published release (none is published, GitHub refused the request, as it does at a rate limit, or it did not answer); nothing changed" >&2
  exit 1
fi
tag=$(python3 -I -c '
import json, sys
try:
    with open(sys.argv[1], "rb") as fh:
        raw = fh.read(1048577)
    data = json.loads(raw) if len(raw) <= 1048576 else None
except (OSError, ValueError, RecursionError, MemoryError):
    data = None
tag = data.get("tag_name") if isinstance(data, dict) else None
ok = (isinstance(tag, str) and tag.isascii() and tag.isprintable()
      and data.get("draft") is False and data.get("prerelease") is False)
print(tag if ok else "")
' "$work/release.json")
if ! [[ $tag =~ $tag_re ]]; then
  echo "the latest release has no tag of the form vN.N.N; refusing to update, nothing changed" >&2
  exit 1
fi
tag_version=${tag#v}

# Numeric comparison of two validated versions, part by part, by length and then text after the
# leading zeros, so that no digit run is ever converted to an integer. Prints lt, eq or gt.
order=$(python3 -I -c '
import sys
def key(version):
    return [(len(part.lstrip("0")), part.lstrip("0")) for part in version.split(".")]
a, b = key(sys.argv[1]), key(sys.argv[2])
print("lt" if a < b else "gt" if a > b else "eq")
' "$tag_version" "$current")
case $order in
  eq)
    echo "already at $current; nothing to do"
    exit 0 ;;
  lt)
    # Never downgrade: a bundle ahead of the latest release, as one taken from main between
    # releases is, is left as it is.
    echo "installed $current is newer than the latest release $tag_version; nothing to do"
    exit 0 ;;
esac

RAW="$REPO/refs/tags/$tag"

# The published version is fetched into a file and read as a whole, so that no byte of it is
# dropped or changed before it is checked. The file is created first so that an empty answer always
# leaves a file to read, whether or not curl creates one for a body of no bytes. A failed fetch
# ends the script here (set -e), and the trap removes the work directory.
: > "$work/VERSION"
curl -fsS --max-time 30 -o "$work/VERSION" "$RAW/VERSION"

# bash drops a NUL byte from a $(...) value, so a file holding one is refused before it is read.
size=$(wc -c < "$work/VERSION")
kept=$(tr -d '\0' < "$work/VERSION" | wc -c)
if [ "$size" -ne "$kept" ]; then
  echo "the published version is not of the form N.N.N; refusing to update, nothing changed" >&2
  exit 1
fi

# The x stops $(...) from removing every trailing newline, so that only the one line end below
# is dropped. A lone trailing CR is kept, and fails the match.
latest=$(cat "$work/VERSION"; printf x)
latest=${latest%x}
case $latest in
  *$'\r\n') latest=${latest%$'\r\n'} ;;
  *$'\n') latest=${latest%$'\n'} ;;
esac
case $latest in
  *[![:space:]]*) ;;
  *)
    echo "could not read the published version; nothing changed" >&2
    exit 1 ;;
esac
if ! [[ $latest =~ $version_re ]]; then
  echo "the published version is not of the form N.N.N; refusing to update, nothing changed" >&2
  exit 1
fi

# A release tag is "v" plus VERSION at the tagged commit, so a VERSION that differs from its tag
# is a mislabelled or damaged release, and nothing is installed from it.
if [ "$latest" != "$tag_version" ]; then
  echo "the VERSION file at the release tag does not match the tag; refusing to update, nothing changed" >&2
  exit 1
fi
echo "installed $current, published $latest"

# The publisher's digest list for the new version. Every guide below is checked against it, so a
# truncated download or a file that changed in transit is a refusal rather than a bad guide.
curl -fsS --max-time 30 -o "$work/MANIFEST.sha256" \
  "$RAW/plugin/skills/secureconfig/references/MANIFEST.sha256"

# The manifest is opened and read once, as bytes, by the one python3 -I program below, which both
# validates it and, after the fetch, checks the fetched guides. bash never parses the manifest and
# no sha256sum runs. The validate step refuses the whole update, with the bundle untouched, if the
# manifest is over 65536 bytes, holds any NUL or CR byte, or has a line that is not exactly 64
# lowercase hex digits (listed one by one, so the set does not depend on the locale), two spaces
# and a name. A name may hold only the ASCII letters and digits, ".", "_" and "-", is at most 100
# characters, must end in ".md", may not be MANIFEST.sha256, contain "..", start with ".", or
# repeat an earlier name; an empty manifest is refused too. A last line with no line end is read
# and validated like any other. A refusal of a line names its line number, and no refusal names
# the file. It writes two files from that single read: names, one validated name per line, which
# the loop below reads, and digests, the digest and name of each line, which the verify step
# reads. The verify step lists guides/ and refuses a missing or an extra file, then compares the
# SHA-256 of each file there, computed with hashlib, with the digest from that same read.
manifest_tool='
import hashlib, os, re, stat, sys

MAX_MANIFEST = 65536
LINE = re.compile(rb"([0123456789abcdef]{64})  ([^ ]+)")
NAME = re.compile(rb"[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]{1,100}")


def refuse(why):
    sys.stderr.write(why + "; refusing to update, nothing changed\n")
    sys.exit(1)


def validate(manifest, names_path, digests_path):
    try:
        with open(manifest, "rb") as fh:
            data = fh.read(MAX_MANIFEST + 1)
    except OSError:
        refuse("could not read the manifest")
    if len(data) > MAX_MANIFEST:
        refuse("the manifest is larger than 65536 bytes")
    if b"\0" in data or b"\r" in data:
        refuse("the manifest holds a NUL or CR byte")
    if not data:
        refuse("the manifest lists no guides")
    if data.endswith(b"\n"):
        data = data[:-1]
    seen = set()
    entries = []
    for number, line in enumerate(data.split(b"\n"), 1):
        found = LINE.fullmatch(line)
        if not found:
            refuse("the manifest has a line that is not 64 lowercase hex digits, two spaces and a guide name.md (line %d)" % number)
        digest, name = found.groups()
        if (not NAME.fullmatch(name) or b".." in name or name.startswith(b".")
                or name == b"MANIFEST.sha256"):
            refuse("the manifest lists an unexpected file name (line %d)" % number)
        if not name.endswith(b".md"):
            refuse("the manifest lists a file that is not a .md guide (line %d)" % number)
        if name in seen:
            refuse("the manifest lists a file name twice (line %d)" % number)
        seen.add(name)
        entries.append((digest.decode("ascii"), name.decode("ascii")))
    with open(names_path, "w", encoding="ascii") as fh:
        for digest, name in entries:
            fh.write(name + "\n")
    with open(digests_path, "w", encoding="ascii") as fh:
        for digest, name in entries:
            fh.write(digest + "  " + name + "\n")


def verify(guides, digests_path):
    with open(digests_path, encoding="ascii") as fh:
        entries = [line.rstrip("\n").split("  ") for line in fh]
    if sorted(os.listdir(guides)) != sorted(name for digest, name in entries):
        refuse("a guide is missing, or a file that the manifest does not list was fetched")
    for digest, name in entries:
        path = os.path.join(guides, name)
        try:
            if not stat.S_ISREG(os.lstat(path).st_mode):
                refuse("a fetched guide is not a regular file")
            with open(path, "rb") as fh:
                body = fh.read()
        except OSError:
            refuse("a fetched guide could not be read")
        if hashlib.sha256(body).hexdigest() != digest:
            refuse("a fetched guide did not match its published digest")


if sys.argv[1] == "validate":
    validate(sys.argv[2], sys.argv[3], sys.argv[4])
else:
    verify(sys.argv[2], sys.argv[3])
'
python3 -I -c "$manifest_tool" validate "$work/MANIFEST.sha256" "$work/names" "$work/digests"

# The guides are fetched into "$work/guides", a folder apart from the manifest. The names come from
# the validated list, one per line, and hold only the characters above, so none can be a path.
mkdir "$work/guides"
count=0
while IFS= read -r name; do
  curl -fsS --max-time 60 -o "$work/guides/$name" "$RAW/$name"
  count=$((count + 1))
done < "$work/names"

python3 -I -c "$manifest_tool" verify "$work/guides" "$work/digests"

# Every new copy, SKILL.md's and in a plugin install plugin.json's, is written beside its target
# before anything is replaced, so a SKILL.md or plugin.json that has changed since it was read, or
# a folder where no new copy can be created or written, refuses with the bundle untouched. Each
# copy goes into a file mktemp has just created for this run (O_EXCL, mode 0600, a random name),
# which then takes the target's mode. Only after both are staged are the guides, SKILL.md and
# plugin.json replaced, in that order and in a row, each by a rename within its own folder.
if ! skill_new=$(mktemp "$here/.SKILL.md.XXXXXXXXXX" 2>/dev/null); then
  skill_new=''
  echo "could not create the new copy of SKILL.md beside it; refusing to update, nothing changed" >&2
  exit 1
fi
python3 -I -c "$skill_tool" stage "$skill_md" "$skill_new" "$current" "$latest" "new copy of SKILL.md"
if [ -n "$plugin_json" ]; then
  if ! plugin_new=$(mktemp "$(dirname "$plugin_json")/.plugin.json.XXXXXXXXXX" 2>/dev/null); then
    plugin_new=''
    echo "could not create the new copy of plugin.json beside it; refusing to update, nothing changed" >&2
    exit 1
  fi
  python3 -I -c "$skill_tool" stage-plugin "$plugin_json" "$plugin_new" "$current" "$latest"
  # An exact copy of the current SKILL.md, so that it can be put back if plugin.json cannot be
  # replaced after SKILL.md has been.
  if ! skill_old=$(mktemp "$here/.SKILL.md.XXXXXXXXXX" 2>/dev/null); then
    skill_old=''
    echo "could not create the backup copy of SKILL.md beside it; refusing to update, nothing changed" >&2
    exit 1
  fi
  python3 -I -c "$skill_tool" stage "$skill_md" "$skill_old" "$current" "$current" "backup copy of SKILL.md"
fi

# The order keeps every failure recoverable by the next run. The guides go first: guides that are
# new under pins that still record the old version make the next run repeat the update. SKILL.md
# goes next, and plugin.json last; if plugin.json cannot be replaced, SKILL.md is put back from
# its copy, so both pins again record the old version. Only if that put-back fails too do the
# two disagree; the copy is then kept, and the message names it. A stop between the two renames
# puts SKILL.md back in the trap above.
rm -rf "$refs.new"
mkdir -p "$refs.new"
cp "$work/guides"/*.md "$work/MANIFEST.sha256" "$refs.new/"
rm -rf "$refs"
mv "$refs.new" "$refs"
if ! mv -f -- "$skill_new" "$skill_md"; then
  echo "could not replace SKILL.md; the guides were replaced but SKILL.md and plugin.json (if any) still record $current, so the next run repeats the update" >&2
  exit 1
fi
skill_new=''
if [ -n "$plugin_json" ]; then
  if ! mv -f -- "$plugin_new" "$plugin_json"; then
    if mv -f -- "$skill_old" "$skill_md"; then
      skill_old=''
      echo "could not replace plugin.json; SKILL.md was put back, so both still record $current and the next run repeats the update" >&2
    else
      # The exact old SKILL.md is kept, not removed by the trap, and the message names it. The
      # trap forgets it before the message, so a signal during the message cannot retry the move.
      kept=$skill_old
      skill_old=''
      echo "could not replace plugin.json or put SKILL.md back, so plugin.json records $current but SKILL.md records $latest; its backup copy is kept at $kept" >&2
      echo "to recover, reinstall the whole plugin from its latest release, not only the skill folder, which holds no plugin.json; then delete any .SKILL.md.* file left beside SKILL.md and run this again" >&2
    fi
    exit 1
  fi
  plugin_new=''
  rm -f -- "$skill_old"
  skill_old=''
fi

echo "updated $count guides and re-pinned to $latest"
