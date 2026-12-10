#!/usr/bin/env python3
"""Offline cases for plugin/skills/secureconfig/scripts/update-guides.sh.

No case reaches the network and nothing listens. Each case builds a temporary tree laid out like
the plugin (plugin.json, skills/secureconfig/SKILL.md, skills/secureconfig/scripts/update-guides.sh
copied from this repository, skills/secureconfig/references with two guides and a MANIFEST.sha256;
the SKILL ONLY cases leave out plugin.json), because the script finds plugin.json, SKILL.md and
the references relative to itself, and runs it as bash <script> with an explicit
minimal environment and a working directory the test controls. A bash shim named curl comes first
on PATH: it serves the GitHub API's releases/latest URL from a fixture JSON file, maps a URL under
https://raw.githubusercontent.com/jposluns/secureconfig/refs/tags/ to a file in the case's fixture
folder, honours -o FILE, ignores -fsS and --max-time N, exits 22 for any other URL (a URL under
main included, and the API when the case has no release), and appends every URL it is asked for
to a log. Each case checks that log, so a fetch the shim did not make fails the case. The script's
URL constants are unchanged; there is no override for them. This process also replaces the
socket connect functions with one that raises. Every case runs with LC_ALL=C except the LOCALE
cases.

  - SHIM: an unknown URL exits 22, -o writes the fixture, and both are logged;
  - GOOD: a release whose tag is vN.N.N, newer than the installed version, with a matching
    VERSION and manifest at that tag, replaces the references, re-pins plugin.json and says so,
    fetching the API answer, then VERSION, the manifest and each guide from refs/tags/<tag>
    through the shim, in that order; a VERSION with no trailing newline and one ending in CR LF
    update the same way;
  - SAME: a release equal to the installed version is "nothing to do", nothing changed, and only
    the API answer is fetched;
  - OLDER: a release older than the installed version is not installed: exit 0, "nothing to do",
    nothing changed, only the API is fetched; the comparison is numeric (1.0.10 is newer than
    1.0.9, not older);
  - NO RELEASE: no API answer (the shim's 22) is refused with exit 1, nothing changed;
  - BAD TAG: a tag_name that is not vN.N.N (no v, two or four parts, a suffix, a trailing line
    end, an escape, non-ASCII digits, a path, a number, null, empty), a draft or pre-release
    object, one missing those fields, and an answer that is not an object or not JSON, are each
    refused with exit 1 and a message that does not echo the value, nothing fetched but the API;
  - TAG MISMATCH: a VERSION at the tag that is not the tag's version is refused;
  - BAD PUBLISHED: 1.0, 1.0.5.6, v1.0.5, 1.0.5-rc1, a terminal escape, a word, a second line, a
    trailing dot, a sign, non-ASCII digits, a huge run of digits, a huge garbage line, a second
    line that stripping whitespace would join into 1.0.56, a trailing blank with and without a
    newline, a leading blank, a blank inside, two trailing newlines, a lone trailing CR, a CR
    inside, and an embedded and a trailing NUL byte are each refused with exit 1 and a message
    that does not echo the value, nothing written and nothing fetched after VERSION; an empty or
    blank VERSION keeps its own message, and a VERSION the shim does not have is refused too;
  - BAD LOCAL: a plugin.json version of "x", none, a number, null, a list, an escape, a second
    line or two parts, and a plugin.json that is not an object, are refused before any fetch,
    with exit 1 and a message that does not echo the value, nothing written;
  - SKILL ONLY: with no plugin.json, as in a chat skill upload, the version is read from and
    re-pinned in SKILL.md's metadata.version alone (every other byte and the file mode kept), an
    equal or older release changes nothing, and a digest failure leaves SKILL.md untouched;
  - PLUGIN: plugin.json and SKILL.md disagreeing is refused before any fetch, naming both values,
    and a dangling plugin.json link is refused as a plugin install, not read as skill-only;
  - BAD SKILL: in both installs, a metadata.version that is missing, unquoted, single-quoted, two
    parts, a word, an escape, non-ASCII digits, followed by a comment, repeated, also present at
    top level or nested, indented deeper, under a second or a flow-style metadata, outside the
    first front matter block, with no or an unclosed front matter, a CR, a tab, invalid UTF-8, a
    NUL byte or an empty file, a quoted or escaped version key, an explicit ? key, an unclosed
    quoted value or any other line the parser does not understand, is refused before any fetch
    with nothing echoed or written; a skill-only install with no SKILL.md is refused too;
  - STAGING: a read-only plugin.json is updated through a staged copy and keeps its mode, as
    SKILL.md does; an unwritable plugin or skill folder refuses in one line with nothing changed,
    and the next run updates; SKILL.md or plugin.json changed during the fetch refuses in one
    line; a user's .SKILL.md.new file or folder is never touched; a symlinked SKILL.md or
    plugin.json is refused before any fetch;
  - LOCALE: up to two UTF-8 locales from a fixed list, each used only if a bash probe run under it
    shows [0-9] matching an Arabic-Indic digit (no usable locale is a PREREQ failure, and the
    probe under LC_ALL=C is its negative control); under each, Arabic-Indic, superscript and
    fullwidth digits in VERSION are refused as in BAD PUBLISHED, an Arabic-Indic plugin.json
    version is refused as in BAD LOCAL, and a GOOD update still succeeds;
  - ISOLATION: every python3 in the script text carries -I; with a json.py planted in the working
    directory the update succeeds and the plant never runs, and a plain python3 -c 'import json'
    in that same directory does run it (the negative control);
  - MANIFEST: a tampered digest, a line that is not a digest line and a "../x" entry are each
    refused, nothing changed;
  - CLOSED MANIFEST: only lines of 64 lowercase hex digits, two spaces and a .md name are accepted;
    a "#" line, a MANIFEST.sha256 entry, a blank line, a duplicate, a non-.md name, uppercase hex,
    a one-space, tab or "*" separator, a bad last line with no line end and an empty manifest each
    refuse the update with nothing changed, and a well-formed manifest with no final line end is
    accepted; a NUL byte at a line start, inside the hex, between the separators, before and
    inside a name (including the alpha.md NUL x.md case), a CR, an over-size manifest, a short,
    long or trailing-text line and an over-long name are refused before any guide is fetched and
    never name the file; the line-grammar refusals also name the line number, and the size,
    NUL, CR and empty refusals do not; a manifest of exactly 65536 bytes is accepted, one of
    65537 refused, and a name ending md without the dot or holding a slash is refused;
  - VERIFY: a guide that was not written, an extra file beside the guides and a digest mismatch
    are each refused with nothing changed, including a mismatch on the first manifest entry and
    a digest that differs only in its last hex digit; every guide is fetched into a guides folder; the script
    holds no sha256sum, and a sha256sum stand-in that exits 97 is first on PATH in every case;
  - BOUND and DEPTH: an answer of exactly 1 MiB is used and one of 1 MiB + 1 is refused, a draft or
    pre-release field of 0 is refused, JSON nested 200000 deep (a RecursionError) in the answer or
    in plugin.json is refused with no traceback, and the script keeps both isascii tests and no
    0-9 range.

Exit 0 ok, 1 on a finding.
"""
import hashlib
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'plugin' / 'skills' / 'secureconfig' / 'scripts' / 'update-guides.sh'
API = 'https://api.github.com/repos/jposluns/secureconfig/releases/latest'
RAW_PREFIX = 'https://raw.githubusercontent.com/jposluns/secureconfig/refs/tags/'
INSTALLED = '1.0.4'
PUBLISHED = '1.0.5'
TAG = 'v' + PUBLISHED
RAW = RAW_PREFIX + TAG + '/'
MANIFEST_PATH = 'plugin/skills/secureconfig/references/MANIFEST.sha256'
BAD_TAG_MESSAGE = b'the latest release has no tag of the form vN.N.N'
NO_RELEASE_MESSAGE = b'could not read the latest published release'
MISMATCH_MESSAGE = b'the VERSION file at the release tag does not match the tag'
OLD_GUIDES = {'alpha.md': b'# Alpha\n\nInstalled text.\n',
              'gamma.md': b'# Gamma\n\nOnly in the installed bundle.\n'}
NEW_GUIDES = {'alpha.md': b'# Alpha\n\nPublished text.\n',
              'beta.md': b'# Beta\n\nA new guide.\n'}
PLUGIN_JSON = '{\n  "name": "secureconfig",\n  "version": "1.0.4"\n}\n'
BAD_PUBLISHED_MESSAGE = b'the published version is not of the form N.N.N'
EMPTY_PUBLISHED_MESSAGE = b'could not read the published version; nothing changed'
BAD_LOCAL_MESSAGE = b'plugin.json records no version of the form N.N.N'
BAD_SKILL_MESSAGE = b'SKILL.md records no metadata.version of the form N.N.N'
DISAGREE_MESSAGE = b'plugin.json records 1.0.4 but SKILL.md records 1.0.3'
SKILL_MD = ('---\nname: secureconfig\ndescription: A fixture.\nlicense: Apache-2.0\n'
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n'
            '  version: "1.0.4"\n---\n\n# Secure deployment configuration\n\n'
            '---\n\nversion: "9.9.9" after the front matter is not read.\n')
MARKER = 'json-was-imported'
# The LOCALE cases run under at most two of these, one per language and territory.
LOCALE_CANDIDATES = ('en_US.UTF-8', 'en_US.utf8', 'de_DE.UTF-8', 'de_DE.utf8',
                     'fr_FR.UTF-8', 'fr_FR.utf8', 'en_IN.UTF-8', 'en_IN.utf8')
# True in a locale where a [0-9] range in bash's [[ =~ ]] matches U+0661 ARABIC-INDIC DIGIT ONE.
LOCALE_PROBE = "[[ $'\u0661' =~ ^[0-9]$ ]]".encode('utf-8')

# The shim is written per case with its log and fixture folder as literals, so it reads no
# environment variable and the script needs none.
SHIM = r'''#!/usr/bin/env bash
# Stand-in for curl, written by tools/test_update_guides.py: fixture files only, no network.
set -u
log=@LOG@
outs=@OUTS@
fixtures=@FIXTURES@
api=https://api.github.com/repos/jposluns/secureconfig/releases/latest
prefix=https://raw.githubusercontent.com/jposluns/secureconfig/refs/tags/
out='' url=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    -fsS) shift ;;
    --max-time|-o)
      if [ "$#" -lt 2 ]; then
        echo "curl shim: $1 needs a value" >&2
        exit 2
      fi
      if [ "$1" = -o ]; then
        out=$2
      fi
      shift 2 ;;
    -*) echo "curl shim: unexpected option $1" >&2; exit 2 ;;
    *) url=$1; shift ;;
  esac
done
printf '%s\n' "$url" >> "$log"
if [ -n "$out" ]; then
  printf '%s\n' "$out" >> "$outs"
fi
case "$url" in
  "$api") path=_api/releases-latest.json ;;
  "$prefix"*) path=${url#"$prefix"} ;;
  *) exit 22 ;;
esac
case "$path" in
  '' | /* | *..*) exit 22 ;;
esac
file="$fixtures/$path"
if [ ! -f "$file" ]; then
  exit 22
fi
# A case can make a fetch succeed without writing the file (_skip/NAME), or write a stray extra
# file beside the guides (_stray).
if [ -f "$fixtures/_skip/${path##*/}" ]; then
  exit 0
fi
if [ -n "$out" ]; then
  cat -- "$file" > "$out"
  if [ -f "$fixtures/_stray" ] && [ "$(basename "$(dirname "$out")")" = guides ]; then
    echo stray > "$(dirname "$out")/stray.md"
  fi
else
  cat -- "$file"
fi
# A case can run a hook after a fetch is served (_hook, given the served path), to change the
# install while the script runs.
if [ -x "$fixtures/_hook" ]; then
  "$fixtures/_hook" "$path"
fi
'''

PLANT = '''import os
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), %r), "w").close()
raise SystemExit(0)
''' % MARKER


def _no_network(*args, **kwargs):
    raise AssertionError('a test tried to open a network connection')


socket.create_connection = _no_network
socket.getaddrinfo = _no_network
socket.socket.connect = _no_network
socket.socket.connect_ex = _no_network

failures = []
cases = 0


def check(condition, message):
    global cases
    cases += 1
    if not condition:
        failures.append(message)


BASE_PATH = os.environ.get('PATH') or os.defpath
BASH = shutil.which('bash', path=BASE_PATH)
for tool in ('bash', 'python3', 'tr', 'wc', 'mktemp', 'cp', 'mv', 'rm', 'mkdir', 'cat'):
    if not shutil.which(tool, path=BASE_PATH):
        print(f'  FAIL  PREREQ: {tool} is not on PATH, so update-guides.sh cannot be exercised')
        sys.exit(1)
if not SCRIPT.is_file():
    print(f'  FAIL  PREREQ: {SCRIPT} is missing')
    sys.exit(1)


def locale_is_usable(name):
    """True if bash, run under LC_ALL=name, matches [0-9] against an Arabic-Indic digit."""
    try:
        done = subprocess.run([BASH, '-c', LOCALE_PROBE], env={'PATH': BASE_PATH, 'LC_ALL': name},
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0


# This follows the file's own prerequisite convention, as for a missing tool above: when no
# candidate locale makes [0-9] match a non-ASCII digit, the LOCALE cases would prove nothing, so
# the run fails loudly instead of skipping them.
UTF8_LOCALES = []
for name in LOCALE_CANDIDATES:
    if len(UTF8_LOCALES) == 2:
        break
    if any(name.split('.')[0] == chosen.split('.')[0] for chosen in UTF8_LOCALES):
        continue
    if locale_is_usable(name):
        UTF8_LOCALES.append(name)
if not UTF8_LOCALES:
    print('  FAIL  PREREQ: no UTF-8 locale among ' + ', '.join(LOCALE_CANDIDATES) + ' makes '
          "bash's [0-9] match an Arabic-Indic digit, so the LOCALE cases cannot be exercised; "
          'install one of them (for example en_US.UTF-8)')
    sys.exit(1)


# ---------------------------------------------------------------- fixtures

def manifest_for(guides):
    return ''.join(f'{hashlib.sha256(body).hexdigest()}  {name}\n'
                   for name, body in guides.items()).encode()


def release_json(tag=TAG, **fields):
    data = {'tag_name': tag, 'draft': False, 'prerelease': False}
    data.update(fields)
    return json.dumps(data).encode()


def padded_release(size):
    """A valid published-release answer of exactly size bytes."""
    head = release_json()[:-1] + b', "pad": "'
    return head + b'x' * (size - len(head) - 2) + b'"}'


def build(base, version=PUBLISHED.encode() + b'\n', plugin_text=PLUGIN_JSON,
          guides=None, manifest=None, release=None, tag=TAG, skill_text=None):
    """A plugin tree, a fixture folder the shim serves, the shim, a working directory.

    plugin_text None leaves out plugin.json, as a skill-only install does. skill_text is SKILL.md
    (default: SKILL_MD, with plugin.json's version when plugin_text names one).
    release is the bytes the API answers with (default: a published release named tag), or False
    for no release. The VERSION, manifest and guides are served under refs/tags/<tag>/."""
    guides = NEW_GUIDES if guides is None else guides
    plugin = base / 'plugin'
    skill = plugin / 'skills' / 'secureconfig'
    (skill / 'scripts').mkdir(parents=True)
    (skill / 'references').mkdir()
    script = skill / 'scripts' / 'update-guides.sh'
    shutil.copyfile(SCRIPT, script)
    if plugin_text is not None:
        (plugin / 'plugin.json').write_text(plugin_text, encoding='utf-8')
    if skill_text is None:
        found = re.search(r'"version": "([0-9.]+)"', plugin_text or '')
        skill_text = SKILL_MD.replace(INSTALLED, found.group(1) if found else INSTALLED, 1)
    (skill / 'SKILL.md').write_bytes(skill_text.encode('utf-8') if isinstance(skill_text, str)
                                     else skill_text)
    for name, body in OLD_GUIDES.items():
        (skill / 'references' / name).write_bytes(body)
    (skill / 'references' / 'MANIFEST.sha256').write_bytes(manifest_for(OLD_GUIDES))

    fixtures = base / 'fixtures'
    served = fixtures / tag
    (served / MANIFEST_PATH).parent.mkdir(parents=True)
    (fixtures / '_api').mkdir()
    if release is not False:
        (fixtures / '_api' / 'releases-latest.json').write_bytes(
            release_json(tag) if release is None else release)
    if version is not None:
        (served / 'VERSION').write_bytes(version)
    for name, body in guides.items():
        (served / name).write_bytes(body)
    (served / MANIFEST_PATH).write_bytes(manifest_for(guides) if manifest is None else manifest)

    shim_dir = base / 'bin'
    shim_dir.mkdir()
    log = base / 'curl.log'
    log.write_bytes(b'')
    shim = shim_dir / 'curl'
    outs = base / 'curl.outs'
    outs.write_bytes(b'')
    shim.write_text(SHIM.replace('@LOG@', shlex.quote(str(log)))
                    .replace('@OUTS@', shlex.quote(str(outs)))
                    .replace('@FIXTURES@', shlex.quote(str(fixtures))), encoding='utf-8')
    shim.chmod(0o755)
    # sha256sum is gone from the script, so a call to it is a failure: this stand-in exits 97
    # (before the update, so the case then fails on its own checks).
    sha_stub = shim_dir / 'sha256sum'
    sha_stub.write_text('#!/usr/bin/env bash\necho "sha256sum must not run" >&2\nexit 97\n',
                        encoding='utf-8')
    sha_stub.chmod(0o755)
    cwd = base / 'cwd'
    cwd.mkdir()
    tmp = base / 'tmp'
    tmp.mkdir()
    env = {'PATH': str(shim_dir) + os.pathsep + BASE_PATH, 'HOME': str(cwd),
           'TMPDIR': str(tmp), 'LC_ALL': 'C'}
    return SimpleNamespace(plugin_json=plugin / 'plugin.json', skill=skill, skill_md=skill / 'SKILL.md',
                           refs=skill / 'references', script=script, fixtures=fixtures,
                           shim=shim, log=log, outs=outs, cwd=cwd, tmp=tmp, env=env)


def run(t):
    try:
        done = subprocess.run([BASH, str(t.script)], cwd=t.cwd, env=t.env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None, b'', b'(timed out)'
    return done.returncode, done.stdout, done.stderr


def state(t):
    """plugin.json bytes (None when absent), SKILL.md bytes, every reference file, the skill
    folder listing and the temp folder."""
    return (t.plugin_json.read_bytes() if t.plugin_json.exists() else None,
            t.skill_md.read_bytes(),
            {p.name: p.read_bytes() for p in sorted(t.refs.iterdir())},
            sorted(p.name for p in t.skill.iterdir()),
            sorted(p.name for p in t.tmp.iterdir()))


def fetched(t):
    return t.log.read_text(encoding='utf-8', errors='replace').splitlines()


def echoes(token, output):
    """True if output holds token not glued into a longer word or number."""
    if not token:
        return False
    pattern = rb'(?<![A-Za-z0-9])' + re.escape(token) + rb'(?![A-Za-z0-9])'
    return re.search(pattern, output) is not None


def show(data, limit=200):
    text = data.decode('utf-8', errors='replace')
    return repr(text if len(text) <= limit else text[:limit] + '...')


def prefixed(label, locale):
    return label if locale == 'C' else f'LOCALE {locale}: {label}'


# ---------------------------------------------------------------- SHIM

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    done = subprocess.run([str(t.shim), '-fsS', '--max-time', '30', 'https://example.com/VERSION'],
                          cwd=t.cwd, env=t.env, capture_output=True, timeout=60)
    check(done.returncode == 22, f'SHIM: an unknown URL should exit 22: {done.returncode}')
    target = t.tmp / 'out'
    done = subprocess.run([str(t.shim), '-fsS', '--max-time', '30', '-o', str(target), RAW + 'beta.md'],
                          cwd=t.cwd, env=t.env, capture_output=True, timeout=60)
    check(done.returncode == 0 and target.is_file() and target.read_bytes() == NEW_GUIDES['beta.md']
          and not done.stdout, 'SHIM: -o FILE should write the fixture and print nothing')
    check(fetched(t) == ['https://example.com/VERSION', RAW + 'beta.md'],
          f'SHIM: every URL should be logged: {fetched(t)!r}')
    main_url = 'https://raw.githubusercontent.com/jposluns/secureconfig/main/VERSION'
    done = subprocess.run([str(t.shim), '-fsS', '--max-time', '30', main_url],
                          cwd=t.cwd, env=t.env, capture_output=True, timeout=60)
    check(done.returncode == 22, f'SHIM: a URL under main should exit 22: {done.returncode}')
    done = subprocess.run([str(t.shim), '-fsS', '--max-time', '30', API],
                          cwd=t.cwd, env=t.env, capture_output=True, timeout=60)
    check(done.returncode == 0 and json.loads(done.stdout)['tag_name'] == TAG,
          f'SHIM: the API URL should serve the release fixture: {done.returncode} {show(done.stdout)}')
    t = build(Path(tmp) / 'norelease', release=False)
    done = subprocess.run([str(t.shim), '-fsS', '--max-time', '30', API],
                          cwd=t.cwd, env=t.env, capture_output=True, timeout=60)
    check(done.returncode == 22, f'SHIM: no release should make the API URL exit 22: {done.returncode}')

# ---------------------------------------------------------------- GOOD


def check_updated(t, rc, out, err, label, skill_before=SKILL_MD.encode(), plugin=True):
    check(rc == 0, f'{label}: should exit 0: {rc} {show(err)}')
    if plugin:
        try:
            version = json.loads(t.plugin_json.read_text(encoding='utf-8')).get('version')
        except ValueError:
            version = None
        check(version == PUBLISHED, f'{label}: plugin.json should be re-pinned to {PUBLISHED}: {version!r}')
    else:
        check(not t.plugin_json.exists() and not t.plugin_json.is_symlink(),
              f'{label}: a skill-only install should get no plugin.json')
    want_skill = skill_before.replace(f'version: "{INSTALLED}"'.encode(),
                                      f'version: "{PUBLISHED}"'.encode(), 1)
    check(t.skill_md.read_bytes() == want_skill,
          f'{label}: SKILL.md should be re-pinned to {PUBLISHED}, every other byte unchanged: '
          f'{show(t.skill_md.read_bytes(), 400)}')
    want = dict(NEW_GUIDES, **{'MANIFEST.sha256': manifest_for(NEW_GUIDES)})
    got = {p.name: p.read_bytes() for p in t.refs.iterdir()}
    check(got == want, f'{label}: references should be the published set: {sorted(got)!r}')
    check(sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts'],
          f'{label}: no references.new or other leftover: {sorted(p.name for p in t.skill.iterdir())!r}')
    check(f'installed {INSTALLED}, published {PUBLISHED}'.encode() in out
          and f'updated {len(NEW_GUIDES)} guides and re-pinned to {PUBLISHED}'.encode() in out,
          f'{label}: stdout should say it updated: {show(out)}')
    check(fetched(t) == [API, RAW + 'VERSION', RAW + MANIFEST_PATH] + [RAW + n for n in NEW_GUIDES],
          f'{label}: every fetch should go through the shim, in order: {fetched(t)!r}')
    check(not list(t.tmp.iterdir()), f'{label}: the work folder should be removed')
    outs = t.outs.read_text(encoding='utf-8').splitlines()
    guide_outs = outs[3:]
    check(len(outs) == 3 + len(NEW_GUIDES) and all(
        Path(o).parent.name == 'guides' and Path(o).name == n
        for o, n in zip(guide_outs, NEW_GUIDES)),
        f'{label}: every guide should be fetched into a guides folder, not beside the manifest: {outs!r}')


def check_good(desc, version=PUBLISHED.encode() + b'\n', locale='C'):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), version=version)
        t.env['LC_ALL'] = locale
        rc, out, err = run(t)
        check_updated(t, rc, out, err, prefixed(desc, locale))


check_good('GOOD')
check_good('GOOD: no trailing newline', version=PUBLISHED.encode())
check_good('GOOD: a CR LF line end', version=PUBLISHED.encode() + b'\r\n')

# ---------------------------------------------------------------- SKILL ONLY

# A chat skill upload holds only the skill folder, so there is no ../../plugin.json: the version
# is read from, and re-pinned in, SKILL.md's metadata.version alone.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None)
    t.skill_md.chmod(0o640)
    rc, out, err = run(t)
    check_updated(t, rc, out, err, 'SKILL ONLY: GOOD', plugin=False)
    check(oct(t.skill_md.stat().st_mode & 0o777) == oct(0o640),
          f'SKILL ONLY: SKILL.md should keep its mode: {oct(t.skill_md.stat().st_mode)}')

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None, version=INSTALLED.encode() + b'\n', tag='v' + INSTALLED)
    before = state(t)
    rc, out, err = run(t)
    check(rc == 0 and f'already at {INSTALLED}; nothing to do'.encode() in out,
          f'SKILL ONLY: SAME should exit 0 and say nothing to do: {rc} {show(out)} {show(err)}')
    check(state(t) == before, 'SKILL ONLY: SAME: nothing should change')

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None, version=b'1.0.3\n', tag='v1.0.3')
    before = state(t)
    rc, out, err = run(t)
    check(rc == 0 and f'installed {INSTALLED} is newer than the latest release 1.0.3; '
          'nothing to do'.encode() in out and not err,
          f'SKILL ONLY: OLDER should exit 0 and not downgrade: {rc} {show(out)} {show(err)}')
    check(state(t) == before, 'SKILL ONLY: OLDER: nothing should change')
    check(fetched(t) == [API], f'SKILL ONLY: OLDER: only the API answer should be fetched: {fetched(t)!r}')

# A digest failure in a skill-only install leaves SKILL.md and the guides exactly as they were.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None,
              manifest=manifest_for(dict(NEW_GUIDES, **{'alpha.md': b'other'})))
    before = state(t)
    rc, out, err = run(t)
    check(rc == 1 and b'did not match its published digest' in err,
          f'SKILL ONLY: a digest mismatch should refuse: {rc} {show(err)}')
    check(state(t) == before, 'SKILL ONLY: a digest mismatch should change nothing')

# A plugin install keeps both pins: plugin.json and SKILL.md are re-pinned together (GOOD above).
# Where they disagree, the script refuses before any fetch. They are kept equal at every release,
# so a difference marks a damaged or hand-edited install, and neither value can be trusted as the
# one to compare against the release or to keep; refusing changes nothing and names both.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), skill_text=SKILL_MD.replace(INSTALLED, '1.0.3', 1))
    before = state(t)
    rc, out, err = run(t)
    check(rc == 1 and DISAGREE_MESSAGE in err and not out,
          f'PLUGIN: plugin.json and SKILL.md disagreeing should refuse: {rc} {show(out)} {show(err)}')
    check(state(t) == before and fetched(t) == [],
          f'PLUGIN: a disagreement should change and fetch nothing: {fetched(t)!r}')

# M1 of the #1602 round 6 review and M-A of round 7: the refusal names both versions and gives the
# one recovery that is safe in either order, never a version to set by hand. This branch runs only
# in a plugin install, so the recovery reinstalls the whole plugin, not the skill folder, which
# holds no plugin.json. Both orders: plugin.json newer, SKILL.md newer.
RECOVER_LINE = (b'to recover, reinstall the whole plugin from its latest release, not only the '
                b'skill folder, which holds no plugin.json; then delete any .SKILL.md.* file left '
                b'beside SKILL.md and run this again\n')
for label, skill_version in (('plugin.json newer', '1.0.3'), ('SKILL.md newer', PUBLISHED)):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), skill_text=SKILL_MD.replace(INSTALLED, skill_version, 1))
        before = state(t)
        rc, out, err = run(t)
        expected = (f'plugin.json records {INSTALLED} but SKILL.md records {skill_version}; refusing '
                    'to update, nothing changed\n').encode() + RECOVER_LINE
        check(rc == 1 and not out and err == expected,
              f'PLUGIN, {label}: the refusal should name both and say how to recover: {rc} {show(err)}')
        check(b'by hand' not in err and b'metadata.version to' not in err,
              f'PLUGIN, {label}: the refusal should not say to set a version: {show(err)}')
        check(state(t) == before and fetched(t) == [],
              f'PLUGIN, {label}: a disagreement should change and fetch nothing: {fetched(t)!r}')

# A dangling plugin.json link still marks a plugin install, so it is refused, not read as skill-only.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None)
    t.plugin_json.symlink_to(Path(tmp) / 'missing.json')
    rc, out, err = run(t)
    check(rc == 1 and BAD_LOCAL_MESSAGE in err and fetched(t) == [],
          f'PLUGIN: a dangling plugin.json link should refuse: {rc} {show(err)}')


def check_bad_skill(desc, skill_text, tokens, plugin_text):
    """A SKILL.md metadata.version that is missing, malformed or ambiguous is refused before any
    fetch, in either install: exit 1, BAD_SKILL_MESSAGE on stderr only, nothing echoed or changed."""
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text, skill_text=skill_text)
        before = state(t)
        rc, out, err = run(t)
        both = out + b'\n' + err
        label = f'BAD SKILL ({"plugin" if plugin_text else "skill-only"}): {desc}'
        check(rc == 1 and BAD_SKILL_MESSAGE in err and not out,
              f'{label}: should refuse with exit 1 on stderr only: {rc} {show(out)} {show(err)}')
        check(not any(echoes(token, both) for token in tokens) and b'\x1b' not in both,
              f'{label}: the local value should not be echoed: {show(err)}')
        check(b'Traceback' not in err, f'{label}: no Python traceback should reach stderr: {show(err)}')
        check(state(t) == before, f'{label}: nothing should be written')
        check(fetched(t) == [], f'{label}: nothing should be fetched: {fetched(t)!r}')


GOOD_LINE = '  version: "1.0.4"\n'
for desc, skill_text, tokens in (
        ('no metadata.version', SKILL_MD.replace(GOOD_LINE, ''), []),
        ('unquoted', SKILL_MD.replace(GOOD_LINE, '  version: 1.0.4\n'), []),
        ('single-quoted', SKILL_MD.replace(GOOD_LINE, "  version: '1.0.4'\n"), []),
        ('two parts', SKILL_MD.replace(GOOD_LINE, '  version: "1.0"\n'), [b'1.0']),
        ('"x"', SKILL_MD.replace(GOOD_LINE, '  version: "x"\n'), [b'x']),
        ('an escape', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4\x1b[31m"\n'), [b'\x1b']),
        ('Arabic-Indic digits', SKILL_MD.replace(GOOD_LINE, '  version: "١.٠.٤"\n'), []),
        ('a trailing comment', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4" # x\n'), []),
        ('two metadata.version lines', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + GOOD_LINE), []),
        ('a nested version', SKILL_MD.replace(GOOD_LINE, '  extra:\n    version: "1.0.4"\n'), []),
        ('deeper indentation', SKILL_MD.replace(GOOD_LINE, '    version: "1.0.4"\n'), []),
        ('two metadata blocks', SKILL_MD.replace('license:', 'metadata:\n  a: b\nlicense:'), []),
        ('flow-style metadata', SKILL_MD.replace(
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n' + GOOD_LINE,
            'metadata: {version: "1.0.4"}\n'), []),
        ('an escaped quoted version key', SKILL_MD.replace(
            GOOD_LINE, GOOD_LINE + '  "ver\\u0073ion": "9.9.9"\n'), [b'9.9.9']),
        ('a quoted version key', SKILL_MD.replace(
            GOOD_LINE, GOOD_LINE + "  'version': \"9.9.9\"\n"), [b'9.9.9']),
        ('an explicit ? version key', SKILL_MD.replace(
            GOOD_LINE, GOOD_LINE + '  ? version\n  : "9.9.9"\n'), [b'9.9.9']),
        ('an unclosed multi-line quoted value', SKILL_MD.replace(
            '  source: https://github.com/jposluns/secureconfig\n',
            '  source: "https://github.com/jposluns/secureconfig\n'), []),
        ('a line it does not understand', SKILL_MD.replace('license:', '%x\nlicense:'), []),
        # The MEDIUM of the #1602 round 2 review: a quoted value closed only on a later line can
        # plant a fake metadata.version, and a ... marker ends the YAML document.
        ('a multi-line single-quoted value holding metadata.version', SKILL_MD.replace(
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n' + GOOD_LINE, '').replace(
            'A fixture.', "'intro\nmetadata:\n  version: \"1.0.4\"\n'"), []),
        ('a multi-line double-quoted value holding metadata.version', SKILL_MD.replace(
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n' + GOOD_LINE, '').replace(
            'A fixture.', '"intro\nmetadata:\n  version: \\"1.0.4\\"\n"'), []),
        ('a quoted value in a flow sequence run on over lines', SKILL_MD.replace(
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n' + GOOD_LINE, '').replace(
            'A fixture.', "['intro\nmetadata:\n  version: \"1.0.4\"\n']"), []),
        ('a ... document-end marker', SKILL_MD.replace('metadata:\n', '...\nmetadata:\n'), []),
        ('a ... document-end marker after metadata', SKILL_MD.replace(
            GOOD_LINE, GOOD_LINE + '...\n'), []),
        ('no front matter', SKILL_MD[4:], []),
        ('an unclosed front matter', SKILL_MD.split('\n---\n')[0] + '\n', []),
        ('a CR in the front matter', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4"\r\n'), []),
        ('a tab in the front matter', SKILL_MD.replace(GOOD_LINE, '\tversion: "1.0.4"\n'), []),
        ('not UTF-8', SKILL_MD.encode('utf-8').replace(b'A fixture', b'\xff'), []),
        ('a NUL byte', SKILL_MD.replace('A fixture', 'A\0fixture'), []),
        ('an empty file', '', [])):
    for plugin_text in (PLUGIN_JSON, None):
        check_bad_skill(desc, skill_text, tokens, plugin_text)

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), plugin_text=None)
    t.skill_md.unlink()
    rc, out, err = run(t)
    check(rc == 1 and BAD_SKILL_MESSAGE in err and fetched(t) == [],
          f'BAD SKILL: a skill-only install with no SKILL.md should refuse: {rc} {show(err)}')

# The LOW of the #1602 round 2 review: when ../.. of the skill folder cannot be searched, the cd
# that looks for plugin.json no longer aborts under set -e; it falls through to the skill-only
# branch, which here refuses on SKILL.md, since the absolute path to it cannot be searched either.
# This shows only that the cd does not abort. A successful update after that fall-through is not
# reachable, since SKILL.md sits under the same unsearchable folder (round 3 review, LOW).
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    top = t.plugin_json.parent
    before = state(t)
    try:
        done = subprocess.run(
            [BASH, '-c', 'chmod 0600 ../../.. && exec "$0" ./update-guides.sh', BASH],
            cwd=t.script.parent, env=t.env, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=60)
        searchable = os.access(top, os.X_OK)
    finally:
        top.chmod(0o755)
    if searchable:
        check(False, 'BAD SKILL: the plugin folder is still searchable (running as root?)')
    else:
        check(done.returncode == 1 and BAD_SKILL_MESSAGE in done.stderr
              and b'cd:' not in done.stderr and not done.stdout,
              f'BAD SKILL: an unsearchable ../.. should fall through to the skill-only branch: '
              f'{done.returncode} {show(done.stdout)} {show(done.stderr)}')
        check(state(t) == before and fetched(t) == [],
              f'BAD SKILL: an unsearchable ../.. should change and fetch nothing: {fetched(t)!r}')

# ---------------------------------------------------------------- STAGING

# A read-only plugin.json no longer blocks the update: its new copy is staged beside it and renamed
# over it, so both pins move together and plugin.json keeps its mode, as SKILL.md does.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    t.plugin_json.chmod(0o444)
    t.skill_md.chmod(0o640)
    rc, out, err = run(t)
    check_updated(t, rc, out, err, 'STAGING: a read-only plugin.json')
    check(t.plugin_json.stat().st_mode & 0o777 == 0o444 and t.skill_md.stat().st_mode & 0o777 == 0o640,
          f'STAGING: plugin.json and SKILL.md should keep their modes: '
          f'{oct(t.plugin_json.stat().st_mode)} {oct(t.skill_md.stat().st_mode)}')
    check(sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
          f'STAGING: no staged plugin.json copy should be left: {sorted(p.name for p in t.plugin_json.parent.iterdir())!r}')


def unwritable_folder(desc, plugin_text, folder_of):
    """A folder where no new copy can be created refuses after the fetch, before any guide is
    replaced, with one line and nothing changed; once it is writable again the next run updates."""
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text)
        folder = folder_of(t)
        before = state(t)
        folder.chmod(0o555)
        try:
            if os.access(folder, os.W_OK):
                check(False, f'STAGING: {desc}: the folder is still writable (running as root?)')
                return
            rc, out, err = run(t)
        finally:
            folder.chmod(0o755)
        check(rc == 1 and b'refusing to update, nothing changed' in err and b'Traceback' not in err
              and len(err.strip().splitlines()) == 1,
              f'STAGING: {desc}: should refuse with one line: {rc} {show(err)}')
        check(state(t) == before, f'STAGING: {desc}: nothing should change')
        t.log.write_bytes(b'')
        t.outs.write_bytes(b'')
        rc, out, err = run(t)
        check_updated(t, rc, out, err, f'STAGING: {desc}: the next run', plugin=plugin_text is not None)


unwritable_folder('an unwritable plugin folder', PLUGIN_JSON, lambda t: t.plugin_json.parent)
unwritable_folder('an unwritable skill folder (plugin)', PLUGIN_JSON, lambda t: t.skill)
unwritable_folder('an unwritable skill folder (skill-only)', None, lambda t: t.skill)

# SKILL.md, or plugin.json, changed while the guides were fetched: the stage step refuses with one
# line, and nothing is replaced.
for desc, plugin_text, target, message in (
        ('SKILL.md changed during the fetch', PLUGIN_JSON, 'skill',
         b'SKILL.md no longer records the installed version; refusing to update, nothing changed'),
        ('SKILL.md changed during the fetch (skill-only)', None, 'skill',
         b'SKILL.md no longer records the installed version; refusing to update, nothing changed'),
        ('plugin.json changed during the fetch', PLUGIN_JSON, 'plugin',
         b'plugin.json no longer records the installed version; refusing to update, nothing changed')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text)
        path = t.skill_md if target == 'skill' else t.plugin_json
        changed = path.read_bytes().replace(INSTALLED.encode(), b'1.0.3', 1)
        changed_file = t.fixtures / '_changed'
        changed_file.write_bytes(changed)
        hook = t.fixtures / '_hook'
        hook.write_text('#!/usr/bin/env bash\ncase "$1" in */beta.md) cat -- %s > %s ;; esac\n'
                        % (shlex.quote(str(changed_file)), shlex.quote(str(path))), encoding='utf-8')
        hook.chmod(0o755)
        rc, out, err = run(t)
        check(rc == 1 and message in err and b'Traceback' not in err
              and len(err.strip().splitlines()) == 1,
              f'STAGING: {desc}: should refuse with one line: {rc} {show(err)}')
        check(path.read_bytes() == changed and {p.name for p in t.refs.iterdir()}
              == set(OLD_GUIDES) | {'MANIFEST.sha256'},
              f'STAGING: {desc}: nothing should be replaced')
        check(sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
              and not list(t.tmp.iterdir()),
              f'STAGING: {desc}: no staged copy should be left: {sorted(p.name for p in t.skill.iterdir())!r}')

# A .SKILL.md.new that the user owns, a file or a folder, is never touched: not on a refusal, not
# on "nothing to do" and not on an update.
for kind in ('file', 'folder'):
    for desc, kwargs, want_rc in (
            ('an update', {}, 0),
            ('nothing to do', {'version': INSTALLED.encode() + b'\n', 'tag': 'v' + INSTALLED}, 0),
            ('a digest refusal', {'manifest': manifest_for(dict(NEW_GUIDES, **{'alpha.md': b'x'}))}, 1)):
        with tempfile.TemporaryDirectory() as tmp:
            t = build(Path(tmp), **kwargs)
            own = t.skill / '.SKILL.md.new'
            if kind == 'file':
                own.write_bytes(b'mine\n')
            else:
                own.mkdir()
                (own / 'keep').write_bytes(b'mine\n')
            # The LOW of the #1602 round 3 review (neon): a user's .plugin.json.new survives too.
            own_plugin = t.plugin_json.parent / '.plugin.json.new'
            own_plugin.write_bytes(b'mine\n')
            rc, out, err = run(t)
            kept = (own.is_file() and own.read_bytes() == b'mine\n' if kind == 'file'
                    else (own / 'keep').is_file() and (own / 'keep').read_bytes() == b'mine\n')
            check(own_plugin.read_bytes() == b'mine\n'
                  and sorted(p.name for p in t.plugin_json.parent.iterdir())
                  == ['.plugin.json.new', 'plugin.json', 'skills'],
                  f'STAGING: a .plugin.json.new should survive {desc}, with no other leftover')
            check(rc == want_rc and kept,
                  f'STAGING: a .SKILL.md.new {kind} should survive {desc}: {rc} {show(err)}')
            check(sorted(p.name for p in t.skill.iterdir())
                  == ['.SKILL.md.new', 'SKILL.md', 'references', 'scripts'],
                  f'STAGING: {desc} with a .SKILL.md.new {kind}: no other leftover: '
                  f'{sorted(p.name for p in t.skill.iterdir())!r}')

# A symbolic link at SKILL.md or plugin.json is refused before any fetch, in one line, nothing
# changed, so neither the link nor the file it points to is left at a different version.
for desc, plugin_text, target, message in (
        ('a symlinked SKILL.md', PLUGIN_JSON, 'skill', b'SKILL.md is a symbolic link'),
        ('a symlinked SKILL.md (skill-only)', None, 'skill', b'SKILL.md is a symbolic link'),
        ('a symlinked plugin.json', PLUGIN_JSON, 'plugin', b'plugin.json is a symbolic link')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text)
        path = t.skill_md if target == 'skill' else t.plugin_json
        real = Path(tmp) / ('real-' + path.name)
        real.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(real)
        before = (real.read_bytes(), state(t))
        rc, out, err = run(t)
        check(rc == 1 and message in err and b'refusing to update, nothing changed' in err
              and len(err.strip().splitlines()) == 1 and fetched(t) == [],
              f'STAGING: {desc}: should refuse before any fetch: {rc} {show(err)}')
        check(path.is_symlink() and (real.read_bytes(), state(t)) == before,
              f'STAGING: {desc}: nothing should change')

# The LOW of the #1602 round 3 review (neon): a link put at SKILL.md or plugin.json while the
# guides are fetched is refused by the stage step, in one line, nothing replaced.
for desc, target, message in (
        ('SKILL.md replaced by a link during the fetch', 'skill',
         b'SKILL.md no longer records the installed version; refusing to update, nothing changed'),
        ('plugin.json replaced by a link during the fetch', 'plugin',
         b'plugin.json no longer records the installed version; refusing to update, nothing changed')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp))
        path = t.skill_md if target == 'skill' else t.plugin_json
        real = Path(tmp) / ('real-' + path.name)
        real.write_bytes(path.read_bytes())
        hook = t.fixtures / '_hook'
        hook.write_text('#!/usr/bin/env bash\ncase "$1" in */beta.md) ln -sf -- %s %s ;; esac\n'
                        % (shlex.quote(str(real)), shlex.quote(str(path))), encoding='utf-8')
        hook.chmod(0o755)
        rc, out, err = run(t)
        check(rc == 1 and message in err and len(err.strip().splitlines()) == 1,
              f'STAGING: {desc}: should refuse with one line: {rc} {show(err)}')
        check(path.is_symlink() and {p.name for p in t.refs.iterdir()}
              == set(OLD_GUIDES) | {'MANIFEST.sha256'}
              and sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts'],
              f'STAGING: {desc}: nothing should be replaced or left')

# The LOW of the #1602 round 3 review (neon): write_staged refuses in one line when the file it
# is given is not the empty regular file this run created (missing, or a link).
SKILL_TOOL = SCRIPT.read_text(encoding='utf-8').split("\nskill_tool='\n", 1)[1].split("\n'\nskill_md=", 1)[0]
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    (base / 'SKILL.md').write_text(SKILL_MD, encoding='utf-8')
    (base / 'plugin.json').write_text(PLUGIN_JSON, encoding='utf-8')
    (base / 'elsewhere').write_bytes(b'kept\n')
    (base / 'link').symlink_to(base / 'elsewhere')
    for desc, args, label in (
            ('a missing staged file', ['stage', 'SKILL.md', 'missing', INSTALLED, PUBLISHED,
                                       'new copy of SKILL.md'], b'new copy of SKILL.md'),
            ('a staged link', ['stage', 'SKILL.md', 'link', INSTALLED, PUBLISHED, 'new copy of SKILL.md'],
             b'new copy of SKILL.md'),
            # L4 of the #1602 round 4 review (claude): the backup copy is named as the backup copy.
            ('a missing backup copy', ['stage', 'SKILL.md', 'missing', INSTALLED, INSTALLED,
                                       'backup copy of SKILL.md'], b'backup copy of SKILL.md'),
            ('a backup copy link', ['stage', 'SKILL.md', 'link', INSTALLED, INSTALLED,
                                    'backup copy of SKILL.md'], b'backup copy of SKILL.md'),
            ('a missing staged plugin.json', ['stage-plugin', 'plugin.json', 'missing', INSTALLED, PUBLISHED],
             b'new copy of plugin.json'),
            ('a staged plugin.json link', ['stage-plugin', 'plugin.json', 'link', INSTALLED, PUBLISHED],
             b'new copy of plugin.json')):
        done = subprocess.run([sys.executable, '-I', '-c', SKILL_TOOL] + args, cwd=base,
                              capture_output=True, timeout=60)
        check(done.returncode == 1 and done.stderr == b'could not write the ' + label
              + b' beside it; refusing to update, nothing changed\n',
              f'STAGING: write_staged with {desc} should refuse in one line: {done.returncode} {show(done.stderr)}')
        check((base / 'elsewhere').read_bytes() == b'kept\n' and not (base / 'missing').exists(),
              f'STAGING: write_staged with {desc} should write nothing')

# The LOW of the #1602 round 3 review (claude): a failed final rename leaves an install the next
# run repairs. A stand-in mv, first on PATH, refuses a rename onto the named target.
REAL_MV = shutil.which('mv', path=BASE_PATH)


def failing_mv(t, plan):
    """plan: 'skill' fails every rename onto SKILL.md; 'plugin' fails the one onto plugin.json;
    'both' fails that and the put-back of SKILL.md after it."""
    count = t.fixtures / '_mv_count'
    body = {'skill': '*/SKILL.md) exit 1 ;;',
            'plugin': '*/plugin.json) exit 1 ;;',
            'both': '*/plugin.json) : > %s; exit 1 ;;\n  */SKILL.md) if [ -e %s ]; then exit 1; fi ;;'
                    % (shlex.quote(str(count)), shlex.quote(str(count)))}[plan]
    stub = t.shim.parent / 'mv'
    stub.write_text('#!/usr/bin/env bash\nfor last; do :; done\ncase "$last" in\n  %s\nesac\nexec %s "$@"\n'
                    % (body, shlex.quote(REAL_MV)), encoding='utf-8')
    stub.chmod(0o755)
    return stub


for plan, plugin_text, message in (
        ('skill', PLUGIN_JSON, b'could not replace SKILL.md; the guides were replaced'),
        ('skill', None, b'could not replace SKILL.md; the guides were replaced'),
        ('plugin', PLUGIN_JSON, b'could not replace plugin.json; SKILL.md was put back')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text)
        skill_before = t.skill_md.read_bytes()
        plugin_before = t.plugin_json.read_bytes() if plugin_text else None
        stub = failing_mv(t, plan)
        rc, out, err = run(t)
        label = f'RENAME: a failed rename onto {plan} ({"plugin" if plugin_text else "skill-only"})'
        check(rc == 1 and message in err and b'Traceback' not in err,
              f'{label}: should refuse: {rc} {show(err)}')
        check(t.skill_md.read_bytes() == skill_before
              and (t.plugin_json.read_bytes() if plugin_text else None) == plugin_before,
              f'{label}: both pins should still record {INSTALLED}')
        check(sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
              and sorted(p.name for p in t.plugin_json.parent.iterdir())
              == (['plugin.json', 'skills'] if plugin_text else ['skills']),
              f'{label}: no staged copy should be left: {sorted(p.name for p in t.skill.iterdir())!r}')
        stub.unlink()
        t.log.write_bytes(b'')
        t.outs.write_bytes(b'')
        rc, out, err = run(t)
        check_updated(t, rc, out, err, f'{label}: the next run', plugin=plugin_text is not None)

# When plugin.json cannot be replaced and SKILL.md cannot be put back either, the two disagree,
# which no ordering of two renames in two folders can rule out; L-B of the #1602 round 7 review:
# the message names both versions and the kept copy, and gives the same recovery line as the
# refusal of every later run, never a version to set by hand.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    plugin_before = t.plugin_json.read_bytes()
    stub = failing_mv(t, 'both')
    rc, out, err = run(t)
    first = (f'could not replace plugin.json or put SKILL.md back, so plugin.json records {INSTALLED} '
             f'but SKILL.md records {PUBLISHED}; its backup copy is kept at {t.skill}/.SKILL.md.')
    check(rc == 1 and err.startswith(first.encode()) and err.endswith(b'\n' + RECOVER_LINE)
          and err.count(b'\n') == 2 and b'by hand' not in err and b'metadata.version to' not in err,
          f'RENAME: plugin.json and the put-back both failing should say how to recover: {rc} {show(err)}')
    kept = [p for p in t.skill.iterdir() if p.name.startswith('.SKILL.md.')]
    # L2 of the #1602 round 3 review (claude): the exact old SKILL.md is kept, not removed.
    check(t.plugin_json.read_bytes() == plugin_before
          and f'version: "{PUBLISHED}"'.encode() in t.skill_md.read_bytes()
          and len(kept) == 1 and kept[0].read_bytes() == SKILL_MD.encode()
          and sorted(p.name for p in t.skill.iterdir() if p not in kept)
          == ['SKILL.md', 'references', 'scripts'],
          'RENAME: plugin.json and the put-back both failing should leave the stated state and the '
          f'one exact old copy: {sorted(p.name for p in t.skill.iterdir())!r}')
    kept[0].unlink()
    stub.unlink()
    rc, out, err = run(t)
    check(rc == 1 and f'plugin.json records {INSTALLED} but SKILL.md records {PUBLISHED}'.encode() in err,
          f'RENAME: the next run should refuse until the two agree again: {rc} {show(err)}')
    # N3 of the #1602 round 5 review, M1 of round 6 and M-A of round 7: this is the state the
    # header's limit describes, and the refusal names both versions and says to reinstall the whole
    # plugin, not to set one by hand. The edit below only shows that once the two agree again the
    # run proceeds.
    check(err.endswith(b'\n' + RECOVER_LINE) and err.count(b'\n') == 2 and b'by hand' not in err,
          f'RENAME: the next run should say how to recover: {show(err)}')
    t.skill_md.write_bytes(t.skill_md.read_bytes().replace(PUBLISHED.encode(), INSTALLED.encode(), 1))
    t.log.write_bytes(b'')
    t.outs.write_bytes(b'')
    rc, out, err = run(t)
    check_updated(t, rc, out, err, 'RENAME: after the hand fix, the next run')

# L1 of the #1602 round 3 review (claude): a signal between the SKILL.md rename and the plugin.json
# rename. The stand-in mv sends each signal to the script, before the rename onto plugin.json, and
# the trap puts SKILL.md back, so both pins record the old version and the next run updates.
for signal_name, want_rc in (('TERM', 143), ('INT', 130), ('HUP', 129)):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp))
        skill_before, plugin_before = t.skill_md.read_bytes(), t.plugin_json.read_bytes()
        stub = t.shim.parent / 'mv'
        stub.write_text('#!/usr/bin/env bash\nfor last; do :; done\ncase "$last" in\n'
                        '  */plugin.json) kill -%s "$PPID"; exit 1 ;;\nesac\nexec %s "$@"\n'
                        % (signal_name, shlex.quote(REAL_MV)), encoding='utf-8')
        stub.chmod(0o755)
        rc, out, err = run(t)
        label = f'RENAME: SIG{signal_name} between the two renames'
        check(rc == want_rc and b'stopped after SKILL.md was replaced; SKILL.md was put back' in err
              and b'Traceback' not in err, f'{label}: should put SKILL.md back: {rc} {show(err)}')
        check(t.skill_md.read_bytes() == skill_before and t.plugin_json.read_bytes() == plugin_before
              and sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
              and sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
              f'{label}: both pins should record {INSTALLED}, with no staged copy left')
        stub.unlink()
        t.log.write_bytes(b'')
        t.outs.write_bytes(b'')
        rc, out, err = run(t)
        check_updated(t, rc, out, err, f'{label}: the next run')

# LOW-1 of the #1602 round 8 reviews: a signal between the two renames, and the trap's put-back of
# SKILL.md fails too. That is the state the failed put-back after plugin.json reports, so the trap
# names both versions and the kept copy and prints the same recovery line, and the next run refuses
# with that line again.
for signal_name, want_rc in (('TERM', 143), ('INT', 130), ('HUP', 129)):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp))
        plugin_before = t.plugin_json.read_bytes()
        marker = t.fixtures / '_skill_renamed'
        stub = t.shim.parent / 'mv'
        stub.write_text('#!/usr/bin/env bash\nfor last; do :; done\ncase "$last" in\n'
                        '  */plugin.json) kill -%s "$PPID"; exit 1 ;;\n'
                        '  */SKILL.md) if [ -e %s ]; then exit 1; fi; : > %s ;;\n'
                        'esac\nexec %s "$@"\n'
                        % (signal_name, shlex.quote(str(marker)), shlex.quote(str(marker)),
                           shlex.quote(REAL_MV)), encoding='utf-8')
        stub.chmod(0o755)
        rc, out, err = run(t)
        label = f'RENAME: SIG{signal_name} between the two renames, the put-back failing'
        first = (f'stopped after SKILL.md was replaced and could not put it back, so plugin.json records '
                 f'{INSTALLED} but SKILL.md records {PUBLISHED}; its backup copy is kept at '
                 f'{t.skill}/.SKILL.md.')
        check(rc == want_rc and err.startswith(first.encode()) and err.endswith(b'\n' + RECOVER_LINE)
              and err.count(b'\n') == 2 and b'move it over' not in err and b'Traceback' not in err,
              f'{label}: should give the one recovery line: {rc} {show(err)}')
        kept = [p for p in t.skill.iterdir() if p.name.startswith('.SKILL.md.')]
        check(t.plugin_json.read_bytes() == plugin_before
              and f'version: "{PUBLISHED}"'.encode() in t.skill_md.read_bytes()
              and len(kept) == 1 and kept[0].read_bytes() == SKILL_MD.encode()
              and sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
              f'{label}: should leave the stated state and the one exact old copy: '
              f'{sorted(p.name for p in t.skill.iterdir())!r}')
        stub.unlink()
        rc, out, err = run(t)
        check(rc == 1 and f'plugin.json records {INSTALLED} but SKILL.md records {PUBLISHED}'.encode() in err
              and err.endswith(b'\n' + RECOVER_LINE) and err.count(b'\n') == 2,
              f'{label}: the next run should refuse with the same recovery line: {rc} {show(err)}')

# L3 of the #1602 round 4 review (claude): plugin.json cannot be replaced, and a signal arrives
# while SKILL.md is being put back. The put-back finishes first, so the trap must say SKILL.md was
# put back, not that it could not be and that a copy that is gone is kept.
for signal_name, want_rc in (('TERM', 143), ('INT', 130), ('HUP', 129)):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp))
        skill_before, plugin_before = t.skill_md.read_bytes(), t.plugin_json.read_bytes()
        count = t.fixtures / '_mv_count'
        stub = t.shim.parent / 'mv'
        stub.write_text('#!/usr/bin/env bash\nfor last; do :; done\ncase "$last" in\n'
                        '  */plugin.json) : > %s; exit 1 ;;\n'
                        '  */SKILL.md) if [ -e %s ]; then %s "$@" || exit 1; kill -%s "$PPID"; exit 0; fi ;;\n'
                        'esac\nexec %s "$@"\n'
                        % (shlex.quote(str(count)), shlex.quote(str(count)), shlex.quote(REAL_MV),
                           signal_name, shlex.quote(REAL_MV)), encoding='utf-8')
        stub.chmod(0o755)
        rc, out, err = run(t)
        label = f'RENAME: SIG{signal_name} during the put-back of SKILL.md'
        check(rc == want_rc and b'SKILL.md was put back from its backup copy' in err
              and b'could not' not in err.replace(b'could not be replaced', b'')
              and b'kept at' not in err and b'Traceback' not in err,
              f'{label}: should say only that SKILL.md was put back: {rc} {show(err)}')
        check(t.skill_md.read_bytes() == skill_before and t.plugin_json.read_bytes() == plugin_before
              and sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
              and sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
              f'{label}: both pins should record {INSTALLED}, with no staged copy left')
        stub.unlink()
        t.log.write_bytes(b'')
        t.outs.write_bytes(b'')
        rc, out, err = run(t)
        check_updated(t, rc, out, err, f'{label}: the next run')

# L4 of the #1602 round 4 review (claude): when mktemp cannot create the backup copy of SKILL.md
# (the second .SKILL.md.* it is asked for), the message names the backup copy, and nothing changes.
REAL_MKTEMP = shutil.which('mktemp', path=BASE_PATH)
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    skill_before, plugin_before = t.skill_md.read_bytes(), t.plugin_json.read_bytes()
    count = t.fixtures / '_mktemp_count'
    stub = t.shim.parent / 'mktemp'
    stub.write_text('#!/usr/bin/env bash\ncase "$1" in\n'
                    '  */.SKILL.md.*) if [ -e %s ]; then exit 1; fi; : > %s ;;\n'
                    'esac\nexec %s "$@"\n'
                    % (shlex.quote(str(count)), shlex.quote(str(count)), shlex.quote(REAL_MKTEMP)),
                    encoding='utf-8')
    stub.chmod(0o755)
    rc, out, err = run(t)
    label = 'STAGING: mktemp failing for the backup copy of SKILL.md'
    check(rc == 1 and err == b'could not create the backup copy of SKILL.md beside it; refusing to '
          b'update, nothing changed\n', f'{label}: should name the backup copy: {rc} {show(err)}')
    check(t.skill_md.read_bytes() == skill_before and t.plugin_json.read_bytes() == plugin_before
          and sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
          and sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
          f'{label}: nothing should be replaced or left')
    stub.unlink()

# N2 of the #1602 round 5 review: the whole script runs with its own backup write failing. The
# stand-in mktemp makes the second .SKILL.md.* it creates a dangling link, so the O_NOFOLLOW open of
# the backup copy fails; the message must name the backup copy (not the new copy), and neither
# version record may change.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    skill_before, plugin_before = t.skill_md.read_bytes(), t.plugin_json.read_bytes()
    guides_before = state(t)
    count = t.fixtures / '_mktemp_count'
    stub = t.shim.parent / 'mktemp'
    stub.write_text('#!/usr/bin/env bash\ncase "$1" in\n'
                    '  */.SKILL.md.*) if [ -e ' + shlex.quote(str(count)) + ' ]; then\n'
                    '    made=$(' + shlex.quote(REAL_MKTEMP) + ' "$@") || exit 1\n'
                    '    rm -f -- "$made"; ln -s -- "$made.gone" "$made"; printf "%s\\n" "$made"; exit 0\n'
                    '  fi; : > ' + shlex.quote(str(count)) + ' ;;\n'
                    'esac\nexec ' + shlex.quote(REAL_MKTEMP) + ' "$@"\n', encoding='utf-8')
    stub.chmod(0o755)
    rc, out, err = run(t)
    label = 'STAGING: the backup copy of SKILL.md failing to be written'
    check(rc == 1 and err == b'could not write the backup copy of SKILL.md beside it; refusing to '
          b'update, nothing changed\n', f'{label}: should name the backup copy: {rc} {show(err)}')
    check(t.skill_md.read_bytes() == skill_before and t.plugin_json.read_bytes() == plugin_before,
          f'{label}: SKILL.md and plugin.json should both still record {INSTALLED}')
    check(sorted(p.name for p in t.skill.iterdir()) == ['SKILL.md', 'references', 'scripts']
          and sorted(p.name for p in t.plugin_json.parent.iterdir()) == ['plugin.json', 'skills'],
          f'{label}: no staged copy should be left: {sorted(p.name for p in t.skill.iterdir())!r}')
    # L2 of the #1602 round 6 review: "nothing changed" covers the guides too.
    check(state(t) == guides_before, f'{label}: the guides should be unchanged')
    stub.unlink()

# The LOW of the #1602 round 3 review (neon): an inherited CDPATH neither redirects the cd that
# finds the skill folder nor adds its output to the path, for a script run by a relative path.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    try:
        done = subprocess.run([BASH, 'scripts/update-guides.sh'], cwd=t.skill,
                              env=dict(t.env, CDPATH='.'), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=60)
        rc, out, err = done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired:
        rc, out, err = None, b'', b'(timed out)'
    check_updated(t, rc, out, err, 'CDPATH: a relative run with CDPATH=.')

# ---------------------------------------------------------------- PHYSICAL PATH

# The MEDIUM of the #1602 round 3 review: a skill folder reached through a symbolic link is the
# plugin install it belongs to, so plugin.json is compared and re-pinned, never skipped.
for desc, plugin_text, want_rc in (('agreeing pins', PLUGIN_JSON, 0),
                                   ('disagreeing pins', PLUGIN_JSON.replace(INSTALLED, '9.9.9'), 1)):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=plugin_text, skill_text=SKILL_MD)
        link = Path(tmp) / 'home' / '.claude' / 'skills' / 'secureconfig'
        link.parent.mkdir(parents=True)
        link.symlink_to(t.skill)
        before = state(t)
        try:
            done = subprocess.run([BASH, str(link / 'scripts' / 'update-guides.sh')], cwd=t.cwd,
                                  env=t.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
            rc, out, err = done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired:
            rc, out, err = None, b'', b'(timed out)'
        label = f'PHYSICAL PATH: a linked skill folder with {desc}'
        if want_rc == 0:
            check_updated(t, rc, out, err, label)
        else:
            check(rc == 1 and b'plugin.json records 9.9.9 but SKILL.md records 1.0.4' in err,
                  f'{label}: should refuse as a plugin install: {rc} {show(err)}')
            check(state(t) == before and fetched(t) == [], f'{label}: nothing should change or be fetched')

# ---------------------------------------------------------------- PARSER

# The round 3 reviews: front matter the parser reads, and front matter it refuses.
SOURCE_LINE = '  source: https://github.com/jposluns/secureconfig\n'
# The #1602 round 4 whitelist grammar reads only the shipped shape; tools/test_check_updates.py
# runs the full set of cases through both parsers, and these run the whole script.
for desc, skill_text in (
        ('a # in a URL', SKILL_MD.replace(SOURCE_LINE, '  source: https://github.com/x/y#readme\n')),
        ('C# in a description', SKILL_MD.replace('A fixture.', 'Use C# here.')),
        ('an apostrophe in a plain value', SKILL_MD.replace('A fixture.', "It's a fixture.")),
        # Unambiguous in the shipped shape: metadata.version is read and re-pinned, the other kept.
        ('a top-level version too', SKILL_MD.replace('---\n\n# Secure', 'version: "1.0.4"\n---\n\n# Secure'))):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), skill_text=skill_text)
        rc, out, err = run(t)
        check_updated(t, rc, out, err, f'PARSER: {desc}', skill_before=skill_text.encode())
for desc, skill_text in (
        ('a comment after a plain value', SKILL_MD.replace('A fixture.', 'secureconfig # comment')),
        ('a comment line before the version line', SKILL_MD.replace(SOURCE_LINE, '    # c\n' + SOURCE_LINE)),
        ('a block scalar under metadata', SKILL_MD.replace(SOURCE_LINE, '  notes: |\n    text\n')),
        ('a block scalar on a list item hiding an open quote', SKILL_MD.replace(
            SOURCE_LINE + GOOD_LINE, "  items:\n    - notes: |\n      x: 'open\n  version: \"1.0.4\"\n"
            "      y: close'\n")),
        ('a single-quoted value', SKILL_MD.replace('A fixture.', "'A fixture.'")),
        ('a blank line', SKILL_MD.replace('metadata:\n', '\nmetadata:\n')),
        ('four-space indentation', SKILL_MD.replace(GOOD_LINE, '    version: "1.0.4"\n')),
        ('a comment line, then a block scalar holding version', SKILL_MD.replace(
            SOURCE_LINE + GOOD_LINE, '    # comment\n  notes: |\n    version: "1.0.4"\n')),
        ('a spaces-only line, then a nested version', SKILL_MD.replace(
            SOURCE_LINE + GOOD_LINE, '    \n  nested:\n    version: "1.0.4"\n')),
        ('a version key in block scalar text as well', SKILL_MD.replace(
            GOOD_LINE, GOOD_LINE + '  notes: |\n    version: "9.9.9"\n')),
        ('a list item at the metadata indentation', SKILL_MD.replace(SOURCE_LINE, '  - x\n')),
        ('a plain value wrapped onto a further line', SKILL_MD.replace('A fixture.', 'A long\n  fixture.'))):
    for plugin_text in (PLUGIN_JSON, None):
        check_bad_skill(desc, skill_text, [], plugin_text)

# The repository's own SKILL.md is read, as the version its plugin.json records.
_repo_skill = SCRIPT.parent.parent / 'SKILL.md'
_repo_version = json.loads((SCRIPT.parent.parent.parent.parent / 'plugin.json').read_text(
    encoding='utf-8')).get('version')
done = subprocess.run([sys.executable, '-I', '-c', SKILL_TOOL, 'read', str(_repo_skill)],
                      capture_output=True, timeout=60)
check(done.returncode == 0 and done.stdout == f'{_repo_version}\n'.encode(),
      f'PARSER: the repository SKILL.md should read as {_repo_version!r}: {show(done.stdout)}')

# ---------------------------------------------------------------- SAME

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), version=INSTALLED.encode() + b'\n', tag='v' + INSTALLED)
    before = state(t)
    rc, out, err = run(t)
    check(rc == 0 and f'already at {INSTALLED}; nothing to do'.encode() in out,
          f'SAME: should exit 0 and say nothing to do: {rc} {show(out)} {show(err)}')
    check(state(t) == before, 'SAME: nothing should change')
    check(fetched(t) == [API], f'SAME: only the API answer should be fetched: {fetched(t)!r}')

# ---------------------------------------------------------------- OLDER

for desc, installed, tag in (('one patch older', INSTALLED, 'v1.0.3'),
                             ('numerically older, textually later', '1.0.10', 'v1.0.9'),
                             ('older with leading zeros', INSTALLED, 'v1.0.03')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), version=tag[1:].encode() + b'\n', tag=tag,
                  plugin_text=PLUGIN_JSON.replace(INSTALLED, installed))
        before = state(t)
        rc, out, err = run(t)
        check(rc == 0 and f'installed {installed} is newer than the latest release {tag[1:]}; '
              'nothing to do'.encode() in out and not err,
              f'OLDER {desc}: should exit 0 and report, not downgrade: {rc} {show(out)} {show(err)}')
        check(state(t) == before, f'OLDER {desc}: nothing should change')
        check(fetched(t) == [API], f'OLDER {desc}: only the API answer should be fetched: {fetched(t)!r}')

# A later release whose number is textually earlier is newer: 1.0.10 over an installed 1.0.9.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), version=b'1.0.10\n', tag='v1.0.10',
              plugin_text=PLUGIN_JSON.replace(INSTALLED, '1.0.9'))
    rc, out, err = run(t)
    got = json.loads(t.plugin_json.read_text(encoding='utf-8')).get('version')
    check(rc == 0 and got == '1.0.10' and fetched(t)[:2] == [API, RAW_PREFIX + 'v1.0.10/VERSION'],
          f'OLDER: 1.0.10 over an installed 1.0.9 should update: {rc} {got!r} {show(err)}')

# ---------------------------------------------------------------- NO RELEASE

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), release=False)
    before = state(t)
    rc, out, err = run(t)
    check(rc == 1 and NO_RELEASE_MESSAGE in err and not out,
          f'NO RELEASE: should refuse with exit 1: {rc} {show(out)} {show(err)}')
    check(b'refused the request, as it does at a rate limit' in err,
          f'NO RELEASE: the message should name a refusal such as a rate limit (403, 429): {show(err)}')
    check(state(t) == before, 'NO RELEASE: nothing should change')
    check(fetched(t) == [API], f'NO RELEASE: only the API should be asked: {fetched(t)!r}')

# ---------------------------------------------------------------- BAD TAG


def check_bad_release(desc, release, tokens, locale='C'):
    """An API answer that holds release is refused: exit 1, BAD_TAG_MESSAGE on stderr only, no
    token echoed, nothing changed, only the API fetched."""
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), release=release)
        t.env['LC_ALL'] = locale
        before = state(t)
        rc, out, err = run(t)
        both = out + b'\n' + err
        label = prefixed(f'BAD TAG: {desc}', locale)
        check(rc == 1 and BAD_TAG_MESSAGE in err and not out,
              f'{label}: should refuse with exit 1 on stderr only: {rc} {show(out)} {show(err)}')
        check(not any(echoes(token, both) for token in tokens) and b'\x1b' not in both,
              f'{label}: the value should not be echoed: {show(err)}')
        check(b'Traceback' not in err, f'{label}: no Python traceback should reach stderr: {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(fetched(t) == [API], f'{label}: only the API should be fetched: {fetched(t)!r}')


for desc, tag in (
        ('no v', '1.0.5'), ('a capital V', 'V1.0.5'), ('two parts', 'v1.0'),
        ('four parts', 'v1.0.5.6'), ('a pre-release suffix', 'v1.0.5-rc1'),
        ('a trailing line end', 'v1.0.5\n'), ('a leading blank', ' v1.0.5'),
        ('a second line', 'v1.0.5\nv1.0.6'), ('a terminal escape', 'v1.0.5\x1b[31m'),
        ('non-ASCII digits', 'v١.٠.٥'), ('a path', 'v1.0.5/../../main'),
        ('a word', 'latest'), ('empty', ''), ('a v alone', 'v')):
    shown = tag.strip().encode() if tag.isascii() and any(c.isdigit() for c in tag) else b''
    check_bad_release(desc, release_json(tag), [shown] if shown else [])

for desc, release in (
        ('a number', release_json(105)), ('null', release_json(None)),
        ('a list', release_json(['v1.0.5'])),
        ('no tag_name', json.dumps({'draft': False, 'prerelease': False}).encode()),
        ('a draft', release_json(draft=True)), ('a pre-release', release_json(prerelease=True)),
        ('no draft field', json.dumps({'tag_name': TAG, 'prerelease': False}).encode()),
        ('no prerelease field', json.dumps({'tag_name': TAG, 'draft': False}).encode()),
        ('draft as a string', release_json(draft='false')),
        ('draft as the number 0', release_json(draft=0)),
        ('prerelease as the number 0', release_json(prerelease=0)),
        ('nested 200000 deep (a RecursionError)', b'[' * 200000),
        ('one byte over the bound', padded_release(1048577)),
        ('a list answer', json.dumps([{'tag_name': TAG}]).encode()),
        ('not JSON', b'<html>rate limited</html>'), ('empty body', b''),
        ('a NUL byte', b'{"tag_name": "v1.0.5\\u0000", "draft": false, "prerelease": false}'),
        ('too large', b'{"tag_name": "' + TAG.encode() + b'", "draft": false, "prerelease": false, '
         b'"body": "' + b'x' * 1048576 + b'"}')):
    check_bad_release(desc, release, [b'rate limited'])

# The bound is exact: a valid answer of exactly 1 MiB is read and used, one byte more is refused
# (above), so a bound off by one fails one of the two.
check(len(padded_release(1048576)) == 1048576 and len(padded_release(1048577)) == 1048577,
      'BOUND: the fixtures should be exactly 1 MiB and 1 MiB + 1 bytes')
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), release=padded_release(1048576))
    rc, out, err = run(t)
    check_updated(t, rc, out, err, 'BOUND: a valid answer of exactly 1 MiB')

# Defence in depth that no behaviour case can separate: both checks of an ASCII-only tag, the
# python isascii test and the explicit digit list in the regex, must stay, each covering the other.
_text = SCRIPT.read_text(encoding='utf-8')
check(_text.count('.isascii()') == 2 and '0-9' not in re.sub(r'#.*', '', _text),
      'DEPTH: both python blocks should test isascii and no regex should use a 0-9 range')

# ---------------------------------------------------------------- TAG MISMATCH

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), version=b'1.0.6\n')
    before = state(t)
    rc, out, err = run(t)
    check(rc == 1 and MISMATCH_MESSAGE in err and b'1.0.6' not in err,
          f'TAG MISMATCH: a VERSION that differs from its tag should be refused: {rc} {show(err)}')
    check(state(t) == before, 'TAG MISMATCH: nothing should change')
    check(fetched(t) == [API, RAW + 'VERSION'],
          f'TAG MISMATCH: nothing after VERSION should be fetched: {fetched(t)!r}')

# ---------------------------------------------------------------- BAD PUBLISHED


def check_bad_published(desc, raw, locale='C'):
    """VERSION holding raw is refused: exit 1, the message on stderr only, the value not echoed,
    nothing changed and nothing fetched after VERSION."""
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), version=raw)
        t.env['LC_ALL'] = locale
        before = state(t)
        rc, out, err = run(t)
        both = out + b'\n' + err
        label = prefixed(f'BAD PUBLISHED: {desc}', locale)
        check(rc == 1, f'{label}: should exit 1: {rc}')
        check(BAD_PUBLISHED_MESSAGE in err and not out,
              f'{label}: should say so on stderr only: {show(out)} {show(err)}')
        # The value as stripping every whitespace byte and dropping every NUL would leave it (an
        # earlier form of the script read "1.0.5\n6\n" as 1.0.56), and each blank-separated
        # piece without its NUL bytes; none of them may appear in the output.
        stripped = bytes(b for b in raw if b not in b' \t\n\r\v\f\x00')
        tokens = [stripped] + [piece.replace(b'\x00', b'') for piece in raw.split()]
        check(not any(echoes(token, both) for token in tokens)
              and b'\x1b' not in both and b'\x07' not in both and b'\x00' not in both,
              f'{label}: the raw value should not be echoed: {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(fetched(t) == [API, RAW + 'VERSION'],
              f'{label}: nothing after VERSION should be fetched')


for desc, raw in (
        ('two parts', b'1.0\n'),
        ('four parts', b'1.0.5.6\n'),
        ('a v prefix', b'v1.0.5\n'),
        ('a pre-release suffix', b'1.0.5-rc1\n'),
        ('a terminal escape', b'1.0.5\x1b[31m\n'),
        ('a word', b'abc\n'),
        ('a second line', b'1.0.5\n1.0.6\n'),
        ('a trailing dot', b'1.0.5.\n'),
        ('a sign', b'+1.0.5\n'),
        ('non-ASCII digits', '١.٠.٥\n'.encode()),
        ('a huge run of digits', b'9' * 200000 + b'\n'),
        ('a huge garbage line', b'garbage\x07' * 25000 + b'\n'),
        ('a second line that stripping would join into 1.0.56', b'1.0.5\n6\n'),
        ('a trailing blank before the newline', b'1.0.5 \n'),
        ('a trailing blank and no newline', b'1.0.5 '),
        ('a leading blank', b' 1.0.5\n'),
        ('a blank inside', b'1.0 .5\n'),
        ('two trailing newlines', b'1.0.5\n\n'),
        ('a lone trailing CR', b'1.0.5\r'),
        ('a CR inside', b'1.0\r.5\n'),
        ('an embedded NUL', b'1.0.\x005\n'),
        ('a trailing NUL', b'1.0.5\x00')):
    check_bad_published(desc, raw)

for desc, raw in (('empty', b''), ('a newline', b'\n'), ('blanks', b'  \t\n\n')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), version=raw)
        before = state(t)
        rc, out, err = run(t)
        label = f'BAD PUBLISHED: {desc}'
        check(rc == 1 and EMPTY_PUBLISHED_MESSAGE in err and not out,
              f'{label}: should keep the empty-value message: {rc} {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(fetched(t) == [API, RAW + 'VERSION'],
              f'{label}: nothing after VERSION should be fetched')

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), version=None)
    before = state(t)
    rc, out, err = run(t)
    check(rc not in (0, None) and state(t) == before and fetched(t) == [API, RAW + 'VERSION'],
          f'BAD PUBLISHED: a VERSION the shim does not have should refuse, nothing changed: {rc}')

# ---------------------------------------------------------------- BAD LOCAL


def check_bad_local(desc, text, tokens, locale='C'):
    """plugin.json holding text is refused before any fetch: exit 1, the message on stderr only,
    no token echoed, nothing written."""
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), plugin_text=text)
        t.env['LC_ALL'] = locale
        before = state(t)
        rc, out, err = run(t)
        both = out + b'\n' + err
        label = prefixed(f'BAD LOCAL: {desc}', locale)
        check(rc == 1, f'{label}: should exit 1: {rc}')
        check(BAD_LOCAL_MESSAGE in err and not out,
              f'{label}: should say so on stderr only: {show(out)} {show(err)}')
        check(not any(echoes(token, both) for token in tokens) and b'\x1b' not in both,
              f'{label}: the local value should not be echoed: {show(err)}')
        check(b'Traceback' not in err, f'{label}: no Python traceback should reach stderr: {show(err)}')
        check(state(t) == before, f'{label}: nothing should be written')
        check(fetched(t) == [], f'{label}: nothing should be fetched: {fetched(t)!r}')


for desc, text, tokens in (
        ('"x"', '{"name": "secureconfig", "version": "x"}\n', [b'x']),
        ('no version key', '{"name": "secureconfig"}\n', []),
        ('a number', '{"name": "secureconfig", "version": 105}\n', [b'105']),
        ('null', '{"name": "secureconfig", "version": null}\n', [b'None', b'null']),
        ('a list', '{"name": "secureconfig", "version": ["1.0.4"]}\n', [b'1.0.4']),
        ('an escape', '{"name": "secureconfig", "version": "1.0.4\\u001b[31m"}\n', [b'1.0.4', b'\x1b']),
        ('a second line', '{"name": "secureconfig", "version": "1.0.4\\n1.0.6"}\n', [b'1.0.4', b'1.0.6']),
        ('two parts', '{"name": "secureconfig", "version": "1.0"}\n', [b'1.0']),
        ('not an object', '["1.0.4"]\n', [b'1.0.4']),
        ('nested 200000 deep (a RecursionError)', '[' * 200000 + '\n', [])):
    check_bad_local(desc, text, tokens)

# ---------------------------------------------------------------- LOCALE

# Negative control for the probe: under LC_ALL=C, [0-9] does not match an Arabic-Indic digit, so a
# probe that passed there would be broken, not the locale useful.
check(not locale_is_usable('C'),
      'LOCALE: negative control: the probe should be false under LC_ALL=C, or it proves nothing')

ARABIC_INDIC = '\u0661.\u0660.\u0665'  # ARABIC-INDIC DIGIT ONE, ZERO, FIVE
for locale in UTF8_LOCALES:
    for desc, raw in (
            ('Arabic-Indic digits', (ARABIC_INDIC + '\n').encode()),
            # U+00B9 SUPERSCRIPT ONE, then U+2075 SUPERSCRIPT FIVE
            ('a superscript first digit', '\u00b9.0.5\n'.encode()),
            ('a superscript last digit', '1.0.\u2075\n'.encode()),
            # U+FF11, U+FF10, U+FF15: FULLWIDTH DIGIT ONE, ZERO, FIVE
            ('fullwidth digits', '\uff11.\uff10.\uff15\n'.encode())):
        check_bad_published(desc, raw, locale)
    # python3 already empties a version that is not ASCII, so this case shows that the refusal
    # before any fetch holds under this locale; it does not reach version_re with the digits.
    check_bad_local('Arabic-Indic digits',
                    '{"name": "secureconfig", "version": "' + ARABIC_INDIC + '"}\n',
                    [ARABIC_INDIC.encode()], locale)
    check_bad_release('Arabic-Indic digits', release_json('v' + ARABIC_INDIC), [], locale)
    check_good('GOOD', locale=locale)

# ---------------------------------------------------------------- ISOLATION

script_text = SCRIPT.read_text(encoding='utf-8')
calls = [script_text[m.end():m.end() + 4] for m in re.finditer(r'\bpython3\b', script_text)]
check(len(calls) >= 2 and all(re.match(r' -I\s', rest) for rest in calls),
      f'ISOLATION: every python3 in the script should be "python3 -I": {calls!r}')

with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp))
    (t.cwd / 'json.py').write_text(PLANT, encoding='utf-8')
    marker = t.cwd / MARKER
    rc, out, err = run(t)
    check(not marker.exists(), 'ISOLATION: the planted json.py ran inside update-guides.sh')
    check_updated(t, rc, out, err, 'ISOLATION')
    python3 = shutil.which('python3', path=t.env['PATH'])
    done = subprocess.run([python3, '-c', 'import json'], cwd=t.cwd, env=t.env,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    check(marker.exists(),
          'ISOLATION: negative control: python3 -c "import json" without -I in the planted folder '
          f'should run the plant, or this case proves nothing: {done.returncode}')

# ---------------------------------------------------------------- MANIFEST

LINE_MESSAGE = b'the manifest has a line that is not'
bad_digest = manifest_for({'alpha.md': NEW_GUIDES['alpha.md'], 'beta.md': b'something else\n'})
escape = manifest_for(NEW_GUIDES) + manifest_for({'../x': b'x\n'})
# sha256sum without --strict only warns on a line that is not a digest line and checks the rest, so
# the guide on that line would be installed unverified.
malformed = b'zz-not-a-digest  alpha.md\n' + manifest_for({'beta.md': NEW_GUIDES['beta.md']})
for desc, manifest, message in (
        ('a tampered digest', bad_digest, b'a fetched guide did not match its published digest'),
        ('a malformed digest line', malformed, LINE_MESSAGE),
        ('a "../x" entry', escape, b'the manifest lists an unexpected file name')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), manifest=manifest)
        before = state(t)
        rc, out, err = run(t)
        label = f'MANIFEST: {desc}'
        check(rc == 1 and message in err, f'{label}: should refuse: {rc} {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(fetched(t)[:3] == [API, RAW + 'VERSION', RAW + MANIFEST_PATH]
              and not any('..' in url for url in fetched(t)),
              f'{label}: fetches through the shim, never the "../x" entry: {fetched(t)!r}')
        check(not (t.tmp / 'x').exists() and not (Path(tmp) / 'x').exists(),
              f'{label}: nothing written outside the work folder')

# The manifest is a closed format: every line is 64 lowercase hex digits, two spaces and a .md
# name, and anything else refuses the whole update. Each extra file below is served, so that an
# unfixed script that fetches it can install it instead of failing on a 404.
zero = '0' * 64
alpha_line = manifest_for({'alpha.md': NEW_GUIDES['alpha.md']})
beta_line = manifest_for({'beta.md': NEW_GUIDES['beta.md']})
evil = b'# Evil\n\nNot a published guide.\n'
evil_digest = hashlib.sha256(evil).hexdigest().encode()
notes = b'not a guide\n'
whole = manifest_for(NEW_GUIDES)
evil_line = evil_digest + b'  evil.md\n'
NUL_MESSAGE = b'the manifest holds a NUL or CR byte'
for desc, manifest, extra, message in (
        ('a "#  evil.md" line', alpha_line + beta_line + b'#  evil.md\n', {'evil.md': evil},
         LINE_MESSAGE),
        ('a "# evil.md" line', alpha_line + beta_line + b'# evil.md\n', {'evil.md': evil},
         LINE_MESSAGE),
        ('a MANIFEST.sha256 entry with an all-zero guide digest',
         zero.encode() + b'  alpha.md\n' + beta_line + zero.encode() + b'  MANIFEST.sha256\n',
         {'MANIFEST.sha256': whole}, b'the manifest lists an unexpected file name'),
        ('a blank line', alpha_line + b'\n' + beta_line, {}, LINE_MESSAGE),
        ('a trailing blank line', alpha_line + beta_line + b'\n', {}, LINE_MESSAGE),
        ('a duplicate name', alpha_line + beta_line + alpha_line, {},
         b'the manifest lists a file name twice'),
        ('a name that is not .md', alpha_line + beta_line
         + hashlib.sha256(notes).hexdigest().encode() + b'  notes.txt\n', {'notes.txt': notes},
         b'the manifest lists a file that is not a .md guide'),
        ('uppercase hex', alpha_line + beta_line
         + evil_digest.upper() + b'  evil.md\n', {'evil.md': evil}, LINE_MESSAGE),
        ('a single-space separator', alpha_line + beta_line
         + evil_digest + b' evil.md\n', {'evil.md': evil}, LINE_MESSAGE),
        ('a tab separator', alpha_line + beta_line + evil_digest + b'\tevil.md\n',
         {'evil.md': evil}, LINE_MESSAGE),
        ('a "*" binary-mode marker', alpha_line + beta_line + evil_digest + b' *evil.md\n',
         {'evil.md': evil}, LINE_MESSAGE),
        ('a bad line with no final line end', alpha_line + beta_line + b'#  evil.md',
         {'evil.md': evil}, LINE_MESSAGE),
        ('an empty manifest', b'', {}, b'the manifest lists no guides'),
        # NUL: bash read drops it and GNU sha256sum ends a name at it, so each place is refused.
        ('a NUL at the start of a line', b'\x00' + alpha_line + beta_line + evil_line,
         {'evil.md': evil}, NUL_MESSAGE),
        ('a NUL at the start of the evil line', alpha_line + beta_line + b'\x00' + evil_line,
         {'evil.md': evil}, NUL_MESSAGE),
        ('a NUL inside the hex', alpha_line + beta_line + evil_digest[:10] + b'\x00' + evil_digest[10:]
         + b'  evil.md\n', {'evil.md': evil}, NUL_MESSAGE),
        ('a NUL between the two spaces', alpha_line + beta_line + evil_digest + b' \x00 evil.md\n',
         {'evil.md': evil}, NUL_MESSAGE),
        ('a NUL before the name', alpha_line + beta_line + evil_digest + b'  \x00evil.md\n',
         {'evil.md': evil}, NUL_MESSAGE),
        ('a NUL inside a name', alpha_line + beta_line + evil_digest + b'  ev\x00il.md\n',
         {'evil.md': evil}, NUL_MESSAGE),
        ('the alpha.md NUL x.md case (R2-F1)',
         alpha_line + beta_line + alpha_line.replace(b'alpha.md', b'alpha.md\x00x.md'),
         {'alpha.mdx.md': evil}, NUL_MESSAGE),
        ('the same with no final line end (R2-F1)',
         (alpha_line + beta_line + alpha_line.replace(b'alpha.md', b'alpha.md\x00x.md')).rstrip(b'\n'),
         {'alpha.mdx.md': evil}, NUL_MESSAGE),
        ('a trailing NUL', alpha_line + beta_line + b'\x00', {}, NUL_MESSAGE),
        ('CR LF line ends', (alpha_line + beta_line).replace(b'\n', b'\r\n'), {}, NUL_MESSAGE),
        ('a CR inside a name', alpha_line + beta_line + evil_digest + b'  ev\ril.md\n',
         {'evil.md': evil}, NUL_MESSAGE),
        ('a lone final CR', alpha_line + beta_line.rstrip(b'\n') + b'\r', {}, NUL_MESSAGE),
        ('a manifest over the size bound', alpha_line + beta_line + b'#' * 70000 + b'\n', {},
         b'the manifest is larger than 65536 bytes'),
        ('a manifest of one byte over the bound',
         alpha_line + beta_line + b'x' * (65537 - len(alpha_line + beta_line)), {},
         b'the manifest is larger than 65536 bytes'),
        # the digest must be exactly 64 hex digits and the line the whole line
        ('a 63-digit digest', evil_digest[:63] + b'  evil.md\n' + alpha_line + beta_line,
         {'evil.md': evil}, LINE_MESSAGE),
        ('a 1-digit digest', b'0  evil.md\n' + alpha_line + beta_line, {'evil.md': evil}, LINE_MESSAGE),
        ('a 65-digit digest', evil_digest + b'0  evil.md\n' + alpha_line + beta_line,
         {'evil.md': evil}, LINE_MESSAGE),
        ('text after the name', alpha_line.rstrip(b'\n') + b' x\n' + beta_line, {}, LINE_MESSAGE),
        ('text before the digest', b'x' + alpha_line + beta_line, {}, LINE_MESSAGE),
        ('a three-space separator', alpha_line.replace(b'  ', b'   ') + beta_line, {}, LINE_MESSAGE),
        ('a 101-character name', alpha_line + beta_line + evil_digest + b'  ' + b'a' * 98 + b'.md\n',
         {}, b'the manifest lists an unexpected file name'),
        ('a name with a terminal escape', alpha_line + beta_line + evil_digest + b'  \x1b[31m.md\n',
         {}, b'the manifest lists an unexpected file name'),
        ('a non-ASCII name', alpha_line + beta_line + evil_digest + '  \u00e9.md\n'.encode(),
         {}, b'the manifest lists an unexpected file name'),
        ('a name starting with a dot', alpha_line + beta_line + evil_digest + b'  .evil.md\n',
         {'.evil.md': evil}, b'the manifest lists an unexpected file name'),
        ('a name holding ..', alpha_line + beta_line + evil_digest + b'  a..md\n',
         {}, b'the manifest lists an unexpected file name'),
        # R3-F7: ".md" is a suffix with its dot, and a name is a bare file name
        ('a name ending md without the dot', alpha_line + beta_line + evil_digest + b'  notesmd\n',
         {'notesmd': evil}, b'the manifest lists a file that is not a .md guide'),
        ('a name with a slash', alpha_line + beta_line + evil_digest + b'  a/b.md\n',
         {}, b'the manifest lists an unexpected file name')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp), manifest=manifest, guides=dict(NEW_GUIDES, **extra))
        before = state(t)
        rc, out, err = run(t)
        label = f'CLOSED MANIFEST: {desc}'
        check(rc == 1 and message in err, f'{label}: should refuse: {rc} {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(fetched(t) == [API, RAW + 'VERSION', RAW + MANIFEST_PATH],
              f'{label}: nothing should be fetched after the manifest: {fetched(t)!r}')
        check(not any(echoes(token, err + out) for token in (b'evil', b'notes', b'alpha.mdx'))
              and b'\x1b' not in err and b'\x00' not in err,
              f'{label}: a refused name should not be printed: {show(err)}')
        # Only the line-grammar refusals name a line; the size, NUL, CR and empty ones do not.
        if message != b'the manifest lists no guides' and b'larger than' not in message \
                and b'NUL or CR' not in message:
            check(re.search(rb'\(line \d+\)', err) is not None,
                  f'{label}: the message should name the line number: {show(err)}')
        check(not (t.refs / 'evil.md').exists() and not (t.refs / 'notes.txt').exists(),
              f'{label}: no extra file in the references')
        check(not list(t.tmp.iterdir()), f'{label}: the work folder should be removed')

def _flip_last_digit(t, name):
    """Change the last hex digit of name's digest in the served manifest; the guide is unchanged."""
    path = t.fixtures / TAG / MANIFEST_PATH
    lines = path.read_bytes().split(b'\n')
    for index, line in enumerate(lines):
        if line.endswith(b'  ' + name.encode()):
            last = line[63:64]
            lines[index] = line[:63] + (b'0' if last != b'0' else b'1') + line[64:]
            break
    else:
        raise AssertionError(name)
    path.write_bytes(b'\n'.join(lines))


# After the fetch: a guide that was never written, an extra file beside the guides, and a digest
# that does not match are each refused, nothing changed.
for desc, setup, message in (
        ('a fetched guide that is missing', lambda t: (t.fixtures / '_skip').mkdir()
         or (t.fixtures / '_skip' / 'beta.md').write_bytes(b''),
         b'a guide is missing, or a file that the manifest does not list was fetched'),
        ('an extra file in the guides folder', lambda t: (t.fixtures / '_stray').write_bytes(b''),
         b'a guide is missing, or a file that the manifest does not list was fetched'),
        ('a digest mismatch (the file changed in transit)',
         lambda t: (t.fixtures / TAG / 'beta.md').write_bytes(b'# Beta\n\nChanged in transit.\n'),
         b'a fetched guide did not match its published digest'),
        # R3-F1: the FIRST manifest entry is verified too, not only the last
        ('a digest mismatch on the first manifest entry',
         lambda t: (t.fixtures / TAG / 'alpha.md').write_bytes(b'# Alpha\n\nChanged in transit.\n'),
         b'a fetched guide did not match its published digest'),
        ('a manifest digest that differs from the real one only in its last hex digit, first entry',
         lambda t: _flip_last_digit(t, 'alpha.md'),
         b'a fetched guide did not match its published digest'),
        ('a manifest digest that differs from the real one only in its last hex digit, last entry',
         lambda t: _flip_last_digit(t, 'beta.md'),
         b'a fetched guide did not match its published digest')):
    with tempfile.TemporaryDirectory() as tmp:
        t = build(Path(tmp))
        setup(t)
        before = state(t)
        rc, out, err = run(t)
        label = f'VERIFY: {desc}'
        check(rc == 1 and message in err, f'{label}: should refuse: {rc} {show(err)}')
        check(state(t) == before, f'{label}: nothing should change')
        check(not list(t.tmp.iterdir()), f'{label}: the work folder should be removed')
        check(b'beta' not in err and b'stray' not in err, f'{label}: no name should be printed')

# The manifest is parsed by python3 only: sha256sum is absent from the script's code, and the
# shim directory's sha256sum stand-in exits 97 if it were run.
check(not re.search(r'sha256sum', re.sub(r'#.*', '', SCRIPT.read_text(encoding='utf-8'))),
      'MANIFEST: the script should not run sha256sum')

# A manifest ending without a final line end is still accepted when every line is well formed.
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), manifest=(alpha_line + beta_line).rstrip(b'\n'))
    rc, out, err = run(t)
    check(rc == 0 and (t.refs / 'beta.md').read_bytes() == NEW_GUIDES['beta.md'],
          f'CLOSED MANIFEST: no final line end, every line well formed: {rc} {show(err)}')

# R3-F7: the size bound is exact. A valid manifest of exactly 65536 bytes (392 lines naming 100
# characters and a last line of 72 bytes) is accepted and one of 65537 bytes is refused before any
# guide is fetched.
def sized_guides(last_name_length):
    guides = {f'g{index:04d}'.ljust(97, 'a') + '.md': b'guide %d\n' % index for index in range(392)}
    guides['z' * (last_name_length - 3) + '.md'] = b'last\n'
    return guides


at_bound = sized_guides(5)
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), guides=at_bound)
    size = len(manifest_for(at_bound))
    check(size == 65536, f'CLOSED MANIFEST: the 65536-byte fixture is {size} bytes')
    rc, out, err = run(t)
    check(rc == 0 and all((t.refs / name).read_bytes() == body for name, body in at_bound.items()),
          f'CLOSED MANIFEST: a valid manifest of exactly 65536 bytes should be accepted: {rc} {show(err)}')
over_bound = sized_guides(6)
with tempfile.TemporaryDirectory() as tmp:
    t = build(Path(tmp), guides=over_bound)
    size = len(manifest_for(over_bound))
    check(size == 65537, f'CLOSED MANIFEST: the 65537-byte fixture is {size} bytes')
    before = state(t)
    rc, out, err = run(t)
    check(rc == 1 and b'the manifest is larger than 65536 bytes' in err,
          f'CLOSED MANIFEST: a valid manifest of 65537 bytes should be refused: {rc} {show(err)}')
    check(state(t) == before and fetched(t) == [API, RAW + 'VERSION', RAW + MANIFEST_PATH],
          'CLOSED MANIFEST: a refused 65537-byte manifest changes nothing and fetches no guide')

if failures:
    for failure in failures:
        print(f'  FAIL  {failure}')
    sys.exit(1)
print(f'  ok    {cases} cases for update-guides.sh, offline on a curl shim: the shim itself, an '
      'update from the latest release tag in a plugin and a skill-only install, plugin.json and '
      'SKILL.md disagreeing, refused SKILL.md metadata.version lines, nothing to do, an older '
      'release not installed, no '
      'release, refused tags, release objects and tag mismatch, refused published and local '
      'versions, non-ASCII digits refused '
      'and an update under ' + ' and '.join(UTF8_LOCALES) + ', python3 -I against a planted '
      'json.py with its negative control, and refused manifests')
