#!/usr/bin/env python3
"""Build the release's zip archives from the target's own tree, so that two builds of one target
give the same bytes.

ARCHIVES lists the archive kinds. Each kind holds the files under one prefix of `plugin/`, with
that prefix removed and the kind's folder (empty, or one folder name ending in `/`) put in its
place, so a later kind of that shape is a new entry in the list and not a change to the code. A
kind that puts files from more than one folder in the zip cannot be expressed by one prefix and
would also need a change to entries(). The list holds three kinds, in this order:

- the skill zip, `secureconfig-<version>.zip`, the default: every file under
  `plugin/skills/secureconfig/` with that prefix replaced by `secureconfig/`, so the zip holds
  one top-level folder, `secureconfig/`, and `SKILL.md` is at `secureconfig/SKILL.md`.
  Anthropic's help page "Creating custom skills" (section "Package your skill") says the ZIP
  should contain the skill folder as its root, not files directly at the ZIP root, and that the
  folder name should match the skill's name, which is `secureconfig` in `SKILL.md`'s front
  matter. Maintainer Prime ruled on 2026-12-10 to follow it.
- the flat skill zip, `secureconfig-flat-<version>.zip`: the same files as the skill zip with
  the prefix removed and no folder put in its place, so `SKILL.md` and every other file are at
  the zip's root. Maintainer Prime ruled on 2026-12-11 to publish both, the wrapped zip staying
  the default. It is carried from FLAT_SINCE on (see Kind.since).
- the plugin zip, `secureconfig-plugin-<version>.zip`: every file under `plugin/` with that
  prefix removed, so the zip's root is the plugin's root.

`<version>` is `VERSION` at the target, major.minor.patch, such as `1.1.0`: three runs of ASCII
digits joined by `.`, each `0` or with no leading zero, and no `v`.
No archive name ends in `-latest.zip`: a latest link is a 302 redirect with no bytes of its
own, so no build writes one, and archive_name() refuses one. A kind's since is the first
version whose release carries it, compared as a (major, minor, patch) tuple (version_key());
kinds() gives the kinds one version carries, so the releases recorded before a kind was added
keep their own asset sets.

Both skill zips are what a claude.ai chat skill upload takes. An upload test on 2026-11-15
found that such an upload refuses a zip with more than 200 files, a plugin manifest
(`.claude-plugin/plugin.json`) or more than one `SKILL.md`. So a kind marked chat_upload (both
skill zips; the plugin zip is not marked) must hold exactly one file named `SKILL.md`, the one
at its folder's root: `secureconfig/SKILL.md` in the skill zip, `SKILL.md` at the zip's root in
the flat one. It must also hold no entry outside its one top-level folder when it has one
(`secureconfig/`), no entry with a `.claude-plugin` path component, and at most CHAT_MAX_FILES
(200) files. A zip
holds no directory entries, not even one for `secureconfig/`, so its entries are its files.
Both names are matched in any letter case, which is stricter than the upload test showed.

The input is the tar stream that `git archive --format=tar <target> plugin` writes, never a
working tree; tools/check_release.py passes it in. Each zip holds file entries only, with no
directory entries, sorted by their path in the zip (Python's string order). It dates each entry
1980-01-01 00:00:00, sets its create_system to 3 (Unix), and gives it the mode 0644, or 0755
when the tar entry has an execute bit (git records a file as 100644 or 100755, so that bit is
the git mode's). tools/check_release.py runs that `git archive` with `-c tar.umask=0002`, so a
tar.umask in the publisher's git config cannot clear the bit. Each entry is compressed with
ZIP_DEFLATED at level 9 and has no extra fields, and the zip has no archive comment.

A build refuses (ArchiveError) a tar stream it cannot read; a symbolic link, a hard link or any
other entry that is neither a regular file nor a directory; a path that is absolute or holds an
empty, `.` or `..` component; and a path given twice. It also refuses a kind with no file, a kind
whose root file (`SKILL.md` for the skill, `plugin.json` for the plugin) is missing from its
folder, and a chat_upload kind that breaks one of the upload limits above. A Kind is refused when
it is made if its folder is neither empty nor one folder name ending in `/`. A chat_upload kind's
build is refused unless its skill name (its folder name, or for a flat kind the last folder name
of its prefix) equals the `name:` value in the front matter of its `SKILL.md`, taken bare or
inside one matching pair of quotes (any other quoting is refused). On its own, chat_limits()
refuses any path that is not a file under the folder: a bare folder, a trailing `/`, or an
empty, `.` or `..` segment. tools/test_release.py has a case for each of these refusals except three: an entry of another type, such as a FIFO or
a device; a kind with no file; and a missing `plugin.json`. The bytes repeat for one git, Python
and zlib.
"""
import io
import re
import stat
import tarfile
import zipfile
from dataclasses import dataclass

# The path tools/check_release.py gives `git archive`; every kind's prefix lies under it.
SOURCE = "plugin"
VERSION_SHAPE = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
LATEST_SUFFIX = "-latest.zip"
EPOCH = (1980, 1, 1, 0, 0, 0)
UNIX = 3
FILE_MODE = stat.S_IFREG | 0o644
EXEC_MODE = stat.S_IFREG | 0o755
LEVEL = 9
# The claude.ai chat skill upload's limits, from an upload test on 2026-11-15.
CHAT_MAX_FILES = 200
CHAT_SKILL_FILE = "skill.md"
CHAT_MANIFEST_FOLDER = ".claude-plugin"
# A SKILL.md front matter `name:` value: bare, or inside one matching pair of quotes, with no
# other quote character; group 2 is the name.
NAME_VALUE = re.compile(r"""(["']?)([^"']*)\1""")


class ArchiveError(ValueError):
    """A zip could not be built from the tar stream; the message says why."""


@dataclass(frozen=True)
class Kind:
    """One archive kind: its name, with `{version}` for VERSION; the folder in the tar stream it
    holds, ending in `/`; the file that folder's root must hold; how the release body describes
    it; the folder the zip puts every entry under, ending in `/`, or empty for the zip's root;
    whether it must meet the chat skill upload's limits; and since, the first major.minor.patch
    version whose release carries the kind (`0.0.0` for every release)."""
    template: str
    prefix: str
    root_file: str
    description: str
    folder: str = ""
    chat_upload: bool = False
    since: str = "0.0.0"

    def __post_init__(self):
        """Refuse (ArchiveError) a folder that is neither empty nor one path segment ending in
        `/`: one with a `/` inside, a `.` or `..` segment, or no trailing `/`. An empty folder
        puts the kind's files at the zip's root, on a chat_upload kind too (the flat skill zip)."""
        if self.folder == "":
            return
        segment = self.folder[:-1]
        if (not self.folder.endswith("/") or segment in ("", ".", "..")
                or "/" in segment):
            raise ArchiveError(f"the kind {self.template} has the folder {self.folder!r}, which "
                               "is neither empty nor one folder name ending in /")


# The first release that carries the flat skill zip: 1.1.0, the first major.minor.patch release
# (Maintainer Prime's ruling of 2026-12-09), above the newest release releases/SHA256SUMS recorded
# when the kind was added, 1.0.1422.
FLAT_SINCE = "1.1.0"
# The newest recorded release before FLAT_SINCE, which carries no flat skill zip.
PRE_FLAT = "1.0.1422"

ARCHIVES = (
    Kind("secureconfig-{version}.zip", "plugin/skills/secureconfig/", "SKILL.md",
         "the skill folder `plugin/skills/secureconfig/` at the target, as the zip's one "
         "top-level folder `secureconfig/`, with `SKILL.md` at `secureconfig/SKILL.md`",
         folder="secureconfig/", chat_upload=True),
    Kind("secureconfig-flat-{version}.zip", "plugin/skills/secureconfig/", "SKILL.md",
         "the same skill files as the skill zip with no top-level folder, so `SKILL.md` and "
         "every other file are at the zip's root",
         chat_upload=True, since=FLAT_SINCE),
    Kind("secureconfig-plugin-{version}.zip", "plugin/", "plugin.json",
         "the `plugin/` folder at the target, with that folder's contents at the zip's root"),
)


def version_key(version):
    """The (major, minor, patch) integers of a VERSION_SHAPE version, so versions compare part
    by part: 1.1.0 sorts above 1.0.1604, which a comparison of the patch alone gets wrong."""
    if not VERSION_SHAPE.fullmatch(version):
        raise ArchiveError(f"the version {version!r} is not major.minor.patch")
    return tuple(int(part) for part in version.split("."))


def carries(kind, version):
    """Whether the release of version carries kind: its since is at most version."""
    return version_key(kind.since) <= version_key(version)


def kinds(version):
    """The kinds in ARCHIVES that the release of version (major.minor.patch) carries, in
    ARCHIVES order: each whose since is at most version."""
    return tuple(kind for kind in ARCHIVES if carries(kind, version))


def archive_name(kind, version):
    """The kind's file name for version, which is major.minor.patch; never a latest name."""
    if not VERSION_SHAPE.fullmatch(version):
        raise ArchiveError(f"the version {version!r} is not major.minor.patch: three runs of "
                           "ASCII digits joined by '.', each 0 or with no leading zero")
    name = kind.template.format(version=version)
    if name.endswith(LATEST_SUFFIX):
        raise ArchiveError(f"{name} is a latest name; a latest link is a 302 redirect with no "
                           "bytes of its own, so no archive carries one")
    return name


def tree_files(stream):
    """{path: (mode, bytes)} for each regular file in a `git archive --format=tar` stream, the
    mode being FILE_MODE or EXEC_MODE. Directory entries are passed over."""
    files = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(stream), mode="r:") as tar:
            for member in tar:
                path = member.name.rstrip("/") if member.isdir() else member.name
                parts = path.split("/")
                if path.startswith("/") or any(p in ("", ".", "..") for p in parts):
                    raise ArchiveError(f"the tar entry {path!r} is not a plain relative path")
                if member.isdir():
                    continue
                if not member.isfile():
                    raise ArchiveError(f"the tar entry {path!r} is not a regular file (tar type "
                                       f"{member.type!r}); a zip holds regular files only")
                if path in files:
                    raise ArchiveError(f"the tar entry {path!r} appears twice")
                mode = EXEC_MODE if member.mode & 0o111 else FILE_MODE
                files[path] = (mode, tar.extractfile(member).read())
    except tarfile.TarError as exc:
        raise ArchiveError(f"the tar stream cannot be read: {exc}") from exc
    return files


def entries(files, kind):
    """[(path in the zip, mode, bytes)] for kind, sorted by path: each file under kind.prefix
    with that prefix replaced by kind.folder."""
    picked = sorted((kind.folder + path[len(kind.prefix):], mode, data)
                    for path, (mode, data) in files.items() if path.startswith(kind.prefix))
    if not picked:
        raise ArchiveError(f"the target has no file under {kind.prefix}")
    if kind.folder + kind.root_file not in {path for path, _, _ in picked}:
        raise ArchiveError(f"the target has no {kind.prefix}{kind.root_file}, which the zip "
                           f"needs at {kind.folder + kind.root_file}")
    if kind.chat_upload:
        skill_name(kind, files[kind.prefix + kind.root_file][1])
        chat_limits(kind, [path for path, _, _ in picked])
    return picked


def skill_name(kind, data):
    """Refuse (ArchiveError) a chat_upload kind whose skill name (its folder name, or for a flat
    kind the last folder name of its prefix) is not the `name:` value in the front matter of its
    SKILL.md (data, its bytes): the `---` block on its first lines. The value is taken bare or
    inside one matching pair of `"` or `'` quotes; any other quote in it (a mismatched pair, a
    repeated pair, or a quote at one end only or inside) is refused."""
    folder = kind.folder[:-1] or kind.prefix.rstrip("/").rsplit("/", 1)[-1]
    lines = data.decode("utf-8", "replace").splitlines()
    end = lines.index("---", 1) if lines[:1] == ["---"] and "---" in lines[1:] else 0
    values = [line[len("name:"):].strip() for line in lines[1:end] if line.startswith("name:")]
    unquoted = [NAME_VALUE.fullmatch(value) for value in values]
    bad = [value for value, match in zip(values, unquoted) if not match]
    if bad:
        raise ArchiveError(f"{kind.prefix}{kind.root_file} front matter gives the name: "
                           f"{', '.join(map(repr, bad))}, which is neither a bare name nor one "
                           f"inside one matching pair of quotes")
    names = [match.group(2) for match in unquoted]
    if names != [folder]:
        raise ArchiveError(f"the zip's skill name {folder} is not the skill's name: "
                           f"{kind.prefix}{kind.root_file} front matter gives "
                           f"{', '.join(names) or 'no name:'}; the folder name must match it")


def chat_limits(kind, paths):
    """Refuse (ArchiveError) a chat_upload kind's zip paths that a claude.ai chat skill upload
    would refuse: a second file named SKILL.md or none at kind.folder (the zip's root for a flat
    kind), an entry outside the one top-level folder kind.folder when the kind has one, a path
    that is not a file under it (a bare folder, a trailing `/`, or an empty, `.` or `..`
    segment), a `.claude-plugin` entry, or over 200 files."""
    skill = kind.folder + kind.root_file
    skills = [p for p in paths if p.rsplit("/", 1)[-1].lower() == CHAT_SKILL_FILE]
    if skills != [skill]:
        raise ArchiveError(f"the zip would hold {len(skills)} files named SKILL.md in some letter "
                           f"case ({', '.join(skills)}); a chat skill upload takes exactly one, "
                           f"{skill}")
    outside = [p for p in paths if kind.folder and not p.startswith(kind.folder)]
    if outside:
        raise ArchiveError(f"the zip would hold {', '.join(outside)} outside its one top-level "
                           f"folder {kind.folder or '(none)'}; a skill zip holds the skill folder "
                           f"as its root")
    # Each path must be a file under the folder: no bare folder, trailing /, empty, . or ..
    # segment. A real build's tree_files() already refuses these; this keeps chat_limits safe
    # for any other caller.
    unplain = [p for p in paths
               if any(part in ("", ".", "..") for part in p[len(kind.folder):].split("/"))]
    if unplain:
        root = kind.folder or "the zip's root"
        raise ArchiveError(f"the zip would hold {', '.join(map(repr, unplain))}, which is not a "
                           f"file under {root}: a bare folder, a trailing /, or an "
                           f"empty, . or .. segment")
    manifests = [p for p in paths
                 if CHAT_MANIFEST_FOLDER in (part.lower() for part in p.split("/"))]
    if manifests:
        raise ArchiveError(f"the zip would hold {', '.join(manifests)}; a chat skill upload "
                           f"refuses a zip with a {CHAT_MANIFEST_FOLDER}/ entry")
    if len(paths) > CHAT_MAX_FILES:
        raise ArchiveError(f"the zip would hold {len(paths)} files; a chat skill upload refuses "
                           f"a zip with more than {CHAT_MAX_FILES}")


def build(files, kind):
    """The zip's bytes for kind from tree_files()'s result."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for path, mode, data in entries(files, kind):
            info = zipfile.ZipInfo(path, date_time=EPOCH)
            info.create_system = UNIX
            info.external_attr = mode << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=LEVEL)
    return out.getvalue()


def build_all(stream, version):
    """[(name, bytes)] for each kind the release of version carries (kinds()), in ARCHIVES
    order, from one tar stream."""
    carried = kinds(version)
    names = [archive_name(kind, version) for kind in carried]
    files = tree_files(stream)
    return [(name, build(files, kind)) for name, kind in zip(names, carried)]
