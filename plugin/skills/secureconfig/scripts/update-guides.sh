#!/usr/bin/env bash
# Refresh the bundled guides to the latest published release, or report that none is available.
#
# The plugin bundles its guides so that it works with no network at all. That is the whole point
# of bundling, and the cost is that the bundle freezes at the version it records. This script is
# the other half: run it when you DO have network, on whatever schedule suits you.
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
set -euo pipefail

REPO="https://raw.githubusercontent.com/jposluns/secureconfig"
API="https://api.github.com/repos/jposluns/secureconfig/releases/latest"
# The skill folder is the physical one, every symbolic link resolved (cd -P, pwd -P), as
# check-updates.py finds it with os.path.realpath, so a skill folder reached through a link is
# still the plugin install it belongs to, not a skill-only install.
here="$(cd -P "$(dirname "$0")/.." && pwd -P)"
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
# standard library only and no YAML package. It reads SKILL.md as bytes (at most 1 MiB, no NUL,
# strict UTF-8) and looks only at the first front matter block: a first line of exactly ---, up to
# the next line of exactly ---, with no CR or tab in it. That block must hold exactly one top-level
# metadata: line, with nothing after the colon, and exactly one line anywhere whose key is version.
# That line must sit directly in the indented block under metadata:, at its indentation, and be
# exactly the key, one space and a double-quoted N.N.N. Every other front matter line must be one
# the program fully understands: blank, a comment, an unquoted plain key (letters, digits, "_",
# "-" and ".") with a colon and then nothing, a plain value, a quoted value closed on that line,
# a one-line flow collection or a block scalar indicator, or a "- " list item of such a value; the
# body lines of a block scalar are taken as text, and a version key among them is refused. In a
# plain value a # after a space starts a comment and any other # is text; a plain value that
# wraps onto a further line is refused. The indentation under metadata: is taken from its first
# line that is not blank, a comment or block scalar text, and a list item at that indentation
# or a line indented less is refused. A quoted or escaped key, an explicit "?" key, an
# unclosed quoted value and any other line are refused. Anything else is refused, as ambiguous,
# and the value is never shown. "read" prints the version or nothing. "stage" writes a copy of
# SKILL.md, with only that line's value changed and only if it still holds the expected version,
# into a file the script has just created beside it with mktemp, which the script renames over
# SKILL.md once the guides are replaced. Any failure there is a one-line refusal.
# A quoted value that does not close on its own line could run on over the lines below it, and a
# line starting with ... could end the YAML document, so each is refused rather than modelled.
# shellcheck disable=SC2016  # the single quotes hold Python source, which bash must not expand
skill_tool='
import os, re, stat, sys

MAX = 1 << 20
TOP_META = re.compile(r"[\"\x27]?metadata[\"\x27]?[ ]*:")
ANY_VERSION = re.compile(r"[ ]*[\"\x27]?version[\"\x27]?[ ]*:")
VERSION_LINE = re.compile(r"([ ]+)version: \"([0123456789]+(?:\.[0123456789]+){2})\"")
KEY_LINE = re.compile(r"( *)(?:- +)?[A-Za-z0123456789_][A-Za-z0123456789_.-]*:(?: +(.*))?")
ITEM_LINE = re.compile(r"( *)- +(.*)")
COMMENT = r"(?: +#.*)?"
DOUBLE = re.compile(r"\"(?:[^\"\\]|\\.)*\"" + COMMENT)
SINGLE = re.compile(r"\x27(?:[^\x27]|\x27\x27)*\x27" + COMMENT)
FLOW = re.compile(r"(?:\[[^\[\]{}\"\x27#]*\]|\{[^\[\]{}\"\x27#]*\})" + COMMENT)
BLOCK = re.compile(r"[|>][0123456789+-]{0,2}" + COMMENT)
PLAIN = re.compile(r"([^\"\x27\[\]{}|>&*!%@`#?,: -](?:[^ ]| +[^ #])*)" + COMMENT)


def value_ok(value):
    """"block" for a block scalar indicator, True for a value understood whole, else False."""
    if value is None or value.strip() == "" or value.lstrip().startswith("#"):
        return True
    value = value.rstrip(" ")
    if BLOCK.fullmatch(value):
        return "block"
    if value[0] == "\"":
        return bool(DOUBLE.fullmatch(value))
    if value[0] == "\x27":
        return bool(SINGLE.fullmatch(value))
    if value[0] in "[{":
        return bool(FLOW.fullmatch(value))
    plain = PLAIN.fullmatch(value)
    return bool(plain) and ": " not in plain.group(1) and not plain.group(1).endswith(":")


def understood(front):
    """The set of block scalar body line numbers when every front matter line is of a form this
    program reads in full, else None."""
    block = None
    body = set()
    for number, line in enumerate(front):
        depth = len(line) - len(line.lstrip(" "))
        if block is not None:
            if line.strip() == "" or depth > block:
                body.add(number)
                continue
            block = None
        if line.strip() == "" or line.lstrip(" ").startswith("#"):
            continue
        key = KEY_LINE.fullmatch(line)
        item = None if key else ITEM_LINE.fullmatch(line)
        if key is None and item is None:
            return None
        result = value_ok(key.group(2) if key else item.group(2))
        if result is False:
            return None
        if result == "block":
            block = depth
    return body


def parse(path):
    """(lines, line index, indentation, version), or None when anything is off."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX + 1)
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if len(raw) > MAX or "\0" in text:
        return None
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return None
    close = lines.index("---", 1)
    front = lines[1:close]
    if any("\r" in line or "\t" in line or line.startswith("...") for line in front):
        return None
    body = understood(front)
    if body is None:
        return None
    meta = [i for i, line in enumerate(front) if TOP_META.match(line)]
    if len(meta) != 1 or front[meta[0]] != "metadata:":
        return None
    end = meta[0] + 1
    while end < len(front) and front[end].startswith(" "):
        end += 1
    content = [i for i in range(meta[0] + 1, end) if front[i].strip()
               and not front[i].lstrip(" ").startswith("#") and i not in body]
    if not content:
        return None
    first = front[content[0]]
    indent = first[:len(first) - len(first.lstrip(" "))]
    for i in content:
        depth = len(front[i]) - len(front[i].lstrip(" "))
        if depth < len(indent) or (depth == len(indent) and front[i].lstrip(" ").startswith("-")):
            return None
    found = [i for i, line in enumerate(front) if ANY_VERSION.match(line)]
    if len(found) != 1 or found[0] not in content:
        return None
    match = VERSION_LINE.fullmatch(front[found[0]])
    if match is None or match.group(1) != indent:
        return None
    return lines, found[0] + 1, indent, match.group(2)


def stage(path, staged, old, new):
    parsed = parse(path)
    if parsed is None or parsed[3] != old or os.path.islink(path):
        sys.stderr.write("SKILL.md no longer records the installed version; refusing to update, "
                         "nothing changed\n")
        sys.exit(1)
    lines, number, indent, _ = parsed
    lines[number] = indent + "version: \"" + new + "\""
    write_staged(staged, path, "\n".join(lines).encode("utf-8"), "SKILL.md")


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
        sys.stderr.write("could not write the new copy of " + label + " beside it; refusing to "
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
    write_staged(staged, path, (json.dumps(data, indent=2) + "\n").encode("utf-8"), "plugin.json")


if sys.argv[1] == "read":
    parsed = parse(sys.argv[2])
    print(parsed[3] if parsed else "")
elif sys.argv[1] == "stage-plugin":
    stage_plugin(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
else:
    stage(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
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
if plugin_dir=$(cd -P "$here/../.." 2>/dev/null && pwd -P); then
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
  if [ "$skill_current" != "$current" ]; then
    echo "plugin.json records $current but SKILL.md records $skill_current; refusing to update, nothing changed" >&2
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
cleanup() {
  rm -rf "$work"
  if [ -n "$skill_new" ]; then rm -f -- "$skill_new"; fi
  if [ -n "$plugin_new" ]; then rm -f -- "$plugin_new"; fi
  if [ -n "$skill_old" ]; then rm -f -- "$skill_old"; fi
}
trap cleanup EXIT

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
python3 -I -c "$skill_tool" stage "$skill_md" "$skill_new" "$current" "$latest"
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
    echo "could not create the new copy of SKILL.md beside it; refusing to update, nothing changed" >&2
    exit 1
  fi
  python3 -I -c "$skill_tool" stage "$skill_md" "$skill_old" "$current" "$current"
fi

# The order keeps every failure recoverable by the next run. The guides go first: guides that are
# new under pins that still record the old version make the next run repeat the update. SKILL.md
# goes next, and plugin.json last; if plugin.json cannot be replaced, SKILL.md is put back from
# its copy, so both pins again record the old version. Only if that put-back fails too do the
# two disagree, and the message says what to set by hand.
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
      echo "could not replace plugin.json or put SKILL.md back; set SKILL.md's metadata.version to \"$current\" by hand, then run this again" >&2
    fi
    exit 1
  fi
  plugin_new=''
  rm -f -- "$skill_old"
  skill_old=''
fi

echo "updated $count guides and re-pinned to $latest"
