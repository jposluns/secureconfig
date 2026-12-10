#!/usr/bin/env python3
"""Offline cases for plugin/skills/secureconfig/scripts/check-updates.py.

No case reaches the network. Before any case runs, socket.create_connection, socket.getaddrinfo
and the connect and connect_ex methods of socket.socket are replaced with a function that raises,
so a request that slipped past a stub would fail, never be sent. Every online path runs on a stub opener with canned answers.

  - METADATA: the two-section layout (four-backtick and three-backtick json fence before the end
    marker), the legacy front matter, and guides that must give None: no block, invalid JSON,
    a duplicate key, a NaN, no components object, a fence that does not close at the end marker,
    and two start markers;
  - REPO: github.com blob, tree and releases URLs give OWNER/REPO, and other URLs (raw, gist,
    issues, a bare repository, gitlab, http, any explicit port, 443 included, userinfo, a .git
    name) give None; a sources map gives its first such repository, the same repository in
    another case once, and none or two different repositories a skip reason;
  - BASIS: clean releases (4.4.0, v4.4.0, 26.8.0, 2026.09.0, 2.4.20.3, n8n@2.47.2 and
    @sveltejs/kit@2.70.3, keeping the prefix apart) and every skip (a commit hash, a commit
    prefixed "commit", unknown, empty, a date, ranges, series such as 2.4, 15, v262 and 4.x,
    pre-release, build and packaging suffixes, go1.27.0, curl-8_23_0 and a word);
  - COMPARE: same-major newer is drift, a newer major is major, equal and older are current,
    calver and four-part releases compare by number with zero padding;
  - CLASSIFY: tags against a basis, including a tag with another package's prefix, a tag
    without the basis's prefix, a pre-release tag and a non-numeric tag, each "could not check";
  - COLLECT: a fixture folder where a guide holds two releases for one repository (the lower is
    skipped as covered), a duplicate, a docs-only and a commit component, an unparseable block
    and a guide with no block; --guide limits the guides read;
  - NETWORK: fetch_latest() on a stub opener for a 200, 404, 403 rate limit, 429, 500, a
    connection error, a timeout, invalid JSON, a list, no tag_name, a draft flag, a pre-release
    flag and an oversized body, and check_online() asking once per repository, after a rate
    limit sending no further request, and putting a newer draft or pre-release under "could not
    check", never drift; the redirect handler refuses a redirect off api.github.com;
  - ISSUE: the exact title and prefilled URL for a fixture row, decoded back to its title and body;
  - RUN: run() offline prints what it would check and opens nothing, online prints all four
    groups and an issue link per drift or major row, and exits 0 either way; usage errors exit 2;
    --file without authentication files nothing, and with a stub gh files only on yes; with
    standard input not a terminal (a stub isatty, or no standard input), --file asks nothing,
    files nothing, even with a piped yes waiting, and says why;
  - VERSION: the bundled version is plugin.json's in a plugin install (still, when SKILL.md
    differs) and SKILL.md's metadata.version in a skill-only install; a missing, malformed or
    ambiguous metadata.version, a dangling plugin.json link, or no SKILL.md gives unknown, and a
    quoted, escaped or explicit (?) version key or an unclosed quoted value gives None;
  - PARITY: the front matter grammar is the same text in both scripts, and the SKILL.md parser in
    scripts/update-guides.sh, run as python3 -I, and skill_version() give the same answer for each
    of a set of SKILL.md inputs: every case is refused unless it is listed as read, with its version;
  - PHYSICAL PATH: a linked skill folder, a link/.. path to the script and a link at the script
    file itself each give the folder update-guides.sh would use.

Exit 0 ok, 1 on a finding.
"""
import importlib.util
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'plugin' / 'skills' / 'secureconfig' / 'scripts' / 'check-updates.py'


def _no_network(*args, **kwargs):
    raise AssertionError('a test tried to open a network connection')


spec = importlib.util.spec_from_file_location('check_updates', SCRIPT)
cu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cu)

# After the import, since ssl subclasses socket.socket while it loads.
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


# ---------------------------------------------------------------- fixtures

def eof_guide(payload, fence='````'):
    return ('# Title\n\nBody.\n\n' + cu.START + '\n## About the AI assistant section below\n\n'
            'Note.\n\n' + fence + 'json\n' + payload + '\n' + fence + '\n' + cu.END + '\n')


def components(**items):
    return json.dumps({'schema': 1, 'components': items}, indent=2)


def comp(basis, *urls):
    return {'name': 'Name', 'basis': basis,
            'sources': {f's{index:012d}': url for index, url in enumerate(urls)}}


class Response:
    def __init__(self, body):
        self.body = body

    def read(self, limit=-1):
        return self.body if limit < 0 else self.body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class StubOpener:
    """Answers per repository path; records every URL it was asked for."""

    def __init__(self, answers):
        self.answers, self.asked, self.requests = answers, [], []

    def open(self, request, timeout=None):
        url = request.full_url
        self.asked.append(url)
        self.requests.append(request)
        check(url.startswith('https://api.github.com/repos/'), 'request to an unexpected URL: ' + url)
        check(request.get_header('User-agent') == cu.USER_AGENT, 'request without User-Agent')
        answer = self.answers.get(url.split('/repos/', 1)[1].rsplit('/releases/', 1)[0])
        if isinstance(answer, BaseException):
            raise answer
        if answer is None:
            raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
        return Response(answer)


def http_error(code, headers=None):
    return urllib.error.HTTPError('https://api.github.com/x', code, 'error', headers or {}, None)


def release(tag, **extra):
    return json.dumps(dict({'tag_name': tag, 'draft': False, 'prerelease': False}, **extra)).encode()


# ---------------------------------------------------------------- METADATA

data = cu.guide_metadata(eof_guide(components(a=comp('1.2.3'))))
check(data is not None and data['components']['a']['basis'] == '1.2.3',
      'METADATA: four-backtick EOF block should parse')
data = cu.guide_metadata(eof_guide(components(a=comp('1.2.3')), fence='```'))
check(data is not None, 'METADATA: three-backtick EOF block should parse')
legacy = '---\nversion_basis: {"schema": 1, "components": {"a": {"basis": "2.0.0"}}}\n---\n# T\n'
data = cu.guide_metadata(legacy)
check(data is not None and data['components']['a']['basis'] == '2.0.0',
      'METADATA: legacy front matter should parse')
for desc, text in {
        'no block': '# Title\n\nNo metadata.\n',
        'invalid JSON': eof_guide('{"schema": 1, "components": {'),
        'duplicate key': eof_guide('{"components": {}, "components": {}}'),
        'NaN': eof_guide('{"components": {}, "x": NaN}'),
        'no components object': eof_guide('{"schema": 1, "components": []}'),
        'fence not closing at END': eof_guide(components(a=comp('1.2.3'))).replace(
            '\n````\n' + cu.END, '\n````\nmore\n' + cu.END),
        'two start markers': cu.START + '\n' + eof_guide(components(a=comp('1.2.3'))),
        'unsupported front matter': '---\ntitle: x\n---\n# T\n',
}.items():
    check(cu.guide_metadata(text) is None, f'METADATA: {desc} should give None')

# ---------------------------------------------------------------- REPO

for url, want in {
        'https://github.com/rabbitmq/rabbitmq-server/blob/v4.4.0/deps/rabbit/x.erl#L1': 'rabbitmq/rabbitmq-server',
        'https://github.com/caddyserver/caddy/tree/v2.11.4/modules': 'caddyserver/caddy',
        'https://github.com/n8n-io/n8n/releases/tag/n8n%402.47.2': 'n8n-io/n8n',
        'https://www.github.com/go-gitea/gitea/blob/v1/x.go': 'go-gitea/gitea',
        'https://github.com/a/b.c_d-e/releases': 'a/b.c_d-e',
        'https://raw.githubusercontent.com/a/b/v1.0.0/x': None,
        'https://gist.github.com/a/0123456789': None,
        'https://github.com/a/b/issues/1': None,
        'https://github.com/a/b': None,
        'https://github.com/a/b/wiki/Page': None,
        'https://gitlab.com/a/b/-/blob/v1.0.0/x': None,
        'http://github.com/a/b/blob/v1/x': None,
        'https://github.com:8443/a/b/blob/v1/x': None,
        'https://github.com:443/owner/repo/blob/v1/x': None,
        'https://user@github.com/a/b/blob/v1/x': None,
        'https://github.com/a/b.git/blob/v1/x': None,
        'https://github.com/-a/b/blob/v1/x': None,
        'https://docs.example.com/a/b/blob/v1': None,
        'not a url': None,
}.items():
    check(cu.github_repo(url) == want, f'REPO: {url} should give {want!r}: {cu.github_repo(url)!r}')
repo, why = cu.repo_from_sources({'s1': 'https://docs.example.com/x',
                                  's2': 'https://github.com/Owner/Repo/blob/v1.0.0/a',
                                  's3': 'https://github.com/owner/repo/tree/v1.0.0/b'})
check((repo, why) == ('Owner/Repo', None),
      f'REPO: the first GitHub source, the same repository in another case once: {repo!r} {why!r}')
repo, why = cu.repo_from_sources({'s1': 'https://docs.example.com/x',
                                  's2': 'https://gitlab.com/a/b/-/tree/v1.0.0'})
check(repo is None and 'no source' in why, f'REPO: docs and GitLab only should skip: {why!r}')
repo, why = cu.repo_from_sources({'s1': 'https://github.com/a/one/blob/v1.0.0/x',
                                  's2': 'https://github.com/a/two/blob/v1.0.0/y'})
check(repo is None and 'more than one' in why, f'REPO: two repositories should skip: {why!r}')
repo, why = cu.repo_from_sources(['https://github.com/a/b/blob/v1/x'])
check(repo is None and why, 'REPO: a sources list that is not a mapping should skip')

# ---------------------------------------------------------------- BASIS

for basis, want in {
        '4.4.0': ('', (4, 4, 0)), 'v4.4.0': ('', (4, 4, 0)), '26.8.0': ('', (26, 8, 0)),
        '2026.09.0': ('', (2026, 9, 0)), 'v2.4.20.3': ('', (2, 4, 20, 3)),
        'n8n@2.47.2': ('n8n', (2, 47, 2)), '@sveltejs/kit@2.70.3': ('@sveltejs/kit', (2, 70, 3)),
}.items():
    version, why = cu.parse_version(basis)
    check(version == want and why is None, f'BASIS: {basis} should parse as {want!r}: {version!r} {why!r}')
for basis, reason in {
        'c896795b8e8bab68d05ae78d64c9cbcda1fdb104': 'commit', '914ec15d1fa4': 'commit',
        'commit 72865b1e': 'commit', 'unknown': 'unknown', '': 'no recorded', '2026-07-28': 'date',
        '2026-07': 'date', '8.19.1 to 8.30.1': 'range', 'v0.71.0...v0.72.0': 'range',
        '4.2 through 5.2': 'range', '2.4.36+': 'range', 'v4-v5': 'range', '2.4': 'series',
        '15': 'series', 'v262': 'series', '4.x': 'series', '2.x': 'series',
        'v2.0.0-rc.2': 'suffix', '2.4.69-1': 'suffix', 'v1.152.0-cluster': 'suffix',
        'go1.27.0': 'not a dotted', 'curl-8_23_0': 'not a dotted', 'September 2025': 'not a dotted',
        'release-1.26.3': 'not a dotted', '@2.0.0': 'not a dotted', 'RFC 9700': 'not a dotted',
}.items():
    version, why = cu.parse_version(basis)
    check(version is None and why and reason in why, f'BASIS: {basis!r} should skip ({reason}): {why!r}')
check(cu.parse_version(None)[0] is None, 'BASIS: a non-string basis should skip')

# ---------------------------------------------------------------- COMPARE

for basis, latest, want in (
        ((4, 4, 0), (4, 5, 1), 'drift'), ((4, 4, 0), (5, 0, 0), 'major'),
        ((4, 4, 0), (4, 4, 0), 'current'), ((4, 4, 0), (4, 3, 9), 'current'),
        ((2026, 9, 0), (2026, 10, 1), 'drift'), ((26, 8, 0), (27, 0, 0), 'major'),
        ((2, 4, 20, 3), (2, 4, 21), 'drift'), ((2, 4, 20, 3), (2, 4, 20), 'current'),
        ((4, 4, 0), (4, 4, 0, 0), 'current'), ((0, 160, 0), (0, 161, 0), 'drift')):
    check(cu.compare(basis, latest) == want, f'COMPARE: {basis} -> {latest} should be {want}')

# ---------------------------------------------------------------- CLASSIFY


def entry(basis, repo='a/b', guide='g.md', component='c'):
    row = cu._row(guide, component, 'Name', basis, repo, None)
    row['prefix'], row['numbers'] = cu.parse_version(basis)[0]
    return row


for basis, tag, want in (
        ('v4.4.0', 'v4.5.0', cu.DRIFT), ('v4.4.0', 'v5.0.0', cu.MAJOR), ('v4.4.0', 'v4.4.0', None),
        ('4.4.0', 'v4.4.1', cu.DRIFT), ('n8n@2.47.2', 'n8n@2.48.0', cu.DRIFT),
        ('@sveltejs/kit@2.70.3', '@sveltejs/adapter-node@5.0.0', cu.COULD_NOT),
        ('2.47.2', 'n8n@2.48.0', cu.COULD_NOT), ('n8n@2.47.2', '2.48.0', cu.COULD_NOT),
        ('v4.4.0', 'v4.5.0-rc.1', cu.COULD_NOT), ('v4.4.0', 'release-4.5.0', cu.COULD_NOT),
        ('v4.4.0', 'nightly', cu.COULD_NOT), ('v4.4.0', '4.5', cu.COULD_NOT)):
    row = entry(basis)
    got = cu.classify(row, tag)
    check(got == want and row['latest'] == tag, f'CLASSIFY: {basis} with tag {tag} should be {want}: {got}')

# ---------------------------------------------------------------- COLLECT

with tempfile.TemporaryDirectory() as tmp:
    refs = Path(tmp)
    (refs / 'one.md').write_text(eof_guide(components(
        new=comp('26.8.2', 'https://github.com/keycloak/keycloak/blob/26.8.2/x'),
        old=comp('26.7.4', 'https://github.com/keycloak/keycloak/blob/26.7.4/x'),
        same=comp('26.8.2', 'https://github.com/keycloak/keycloak/tree/26.8.2/docs'),
        docs=comp('1.2.3', 'https://docs.example.com/x'),
        pinned=comp('4e9a5751518ed8223a8dcde53693badddd72604f', 'https://github.com/a/b/blob/4e9a575/x'),
    )), encoding='utf-8')
    (refs / 'two.md').write_text(eof_guide('{not json'), encoding='utf-8')
    (refs / 'three.md').write_text('# No metadata\n', encoding='utf-8')
    (refs / 'four.md').write_text(eof_guide(components(
        x=comp('v1.0.0', 'https://github.com/x/y/releases/tag/v1.0.0'))), encoding='utf-8')
    checkable, skipped, unparsed = cu.collect(refs)
    got = sorted((row['guide'], row['component'], row['basis']) for row in checkable)
    check(got == [('four.md', 'x', 'v1.0.0'), ('one.md', 'new', '26.8.2')],
          f'COLLECT: checkable rows should be the highest basis per repository, once: {got!r}')
    reasons = {row['component']: row['reason'] for row in skipped}
    check(set(reasons) == {'old', 'docs', 'pinned'}, f'COLLECT: skipped components: {reasons!r}')
    check('covered by basis 26.8.2' in reasons.get('old', ''), 'COLLECT: the lower basis should be covered')
    check('no source' in reasons.get('docs', ''), 'COLLECT: docs-only should be not checkable')
    check('commit' in reasons.get('pinned', ''), 'COLLECT: a commit basis should be not checkable')
    check(unparsed == ['two.md'], f'COLLECT: only two.md has an unparseable block: {unparsed!r}')
    checkable, skipped, unparsed = cu.collect(refs, {'four.md'})
    check([row['guide'] for row in checkable] == ['four.md'] and not skipped and not unparsed,
          'COLLECT: a guide filter should read only that guide')

    # ------------------------------------------------------------ RUN (offline and online)
    out = io.StringIO()
    opener = StubOpener({})
    rc = cu.run(['--references', str(refs)], out=out, opener=opener)
    text = out.getvalue()
    check(rc == 0 and not opener.asked, f'RUN: offline should exit 0 and ask nothing: {rc} {opener.asked!r}')
    check('Egress is off: no network request was made.' in text and 'Would check (2)' in text
          and 'four.md  x  basis v1.0.0  latest -  x/y' in text
          and 'Not automatically checkable (3)' in text, 'RUN: offline report text: ' + text)

    opener = StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v2.0.0')})
    out = io.StringIO()
    rc = cu.run(['--references', str(refs), '--check-online'], out=out, opener=opener, environ={})
    text = out.getvalue()
    check(rc == 0, f'RUN: online with drift should exit 0: {rc}')
    check(len(opener.asked) == 2, f'RUN: one request per repository: {opener.asked!r}')
    for heading in ('Currency drift (1)', 'Major available (1)', 'Could not check (0)',
                    'Not automatically checkable (3)', 'No newer release found: 0 components'):
        check(heading in text, f'RUN: online report should have {heading!r}: {text}')
    check('one.md  new  basis 26.8.2  latest 26.9.0  keycloak/keycloak' in text,
          'RUN: the drift row line format: ' + text)
    check(text.count('    report: ' + cu.ISSUE_NEW + '?title=') == 2,
          'RUN: one issue link per drift or major row: ' + text)

    opener = StubOpener({'keycloak/keycloak': release('26.8.2'), 'x/y': http_error(500)})
    out = io.StringIO()
    rc = cu.run(['--references', str(refs), '--check-online'], out=out, opener=opener, environ={})
    text = out.getvalue()
    check(rc == 0 and 'Currency drift (0)' in text and 'Could not check (1)' in text
          and 'No newer release found: 1 components' in text and 'report:' not in text,
          'RUN: a current release and an HTTP 500 give no drift and no link: ' + text)

    for argv, desc in ((['--file'], '--file without --check-online'),
                       (['--bogus'], 'an unknown option'),
                       (['--references', str(refs / 'missing')], 'a missing references folder'),
                       (['--references', str(refs), '--guide', 'nope.md'], 'an unknown guide'),
                       (['--references', str(refs), '--guide', '../one.md'], 'a guide path')):
        err, saved = io.StringIO(), sys.stderr
        sys.stderr = err
        try:
            rc = cu.run(argv, out=io.StringIO(), opener=StubOpener({}))
        finally:
            sys.stderr = saved
        check(rc == 2, f'RUN: {desc} should exit 2: {rc}')

    # ------------------------------------------------------------ --file
    class StubStdin(io.StringIO):
        """Standard input holding a piped yes, with a stubbed isatty answer."""

        def __init__(self, tty):
            super().__init__('yes\n')
            self.tty = tty

        def isatty(self):
            return self.tty

    saved_stdin = sys.stdin
    sys.stdin = StubStdin(True)  # the consent cases below run as if at a terminal
    calls = []
    out = io.StringIO()
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=out,
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={}, ask=lambda prompt: 'yes', gh_check=lambda: False,
                gh_file=lambda *a: calls.append(a) or ('url', None))
    check(rc == 0 and not calls and 'Not filing: no authenticated gh' in out.getvalue(),
          'RUN: --file with no gh and no token should file nothing: ' + out.getvalue())
    for answer, filed in (('no', 0), ('', 0), ('yes', 1), ('YES ', 1)):
        calls = []
        out = io.StringIO()
        rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=out,
                    opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                    environ={}, ask=lambda prompt, answer=answer: answer, gh_check=lambda: True,
                    gh_file=lambda title, body: calls.append((title, body)) or ('https://example.com/1', None))
        check(rc == 0 and len(calls) == filed, f'RUN: --file answered {answer!r} should file {filed}: {calls!r}')
    if calls:
        check(calls[0][0] == 'Version currency: keycloak/keycloak 26.8.2 -> 26.9.0 (one.md)',
              f'RUN: the filed title: {calls[0][0]!r}')

    def eof(prompt):
        raise EOFError

    calls = []
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=io.StringIO(),
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={}, ask=eof, gh_check=lambda: True,
                gh_file=lambda *a: calls.append(a) or ('url', None))
    check(rc == 0 and not calls, 'RUN: --file at end of input should file nothing')

    calls = []
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=io.StringIO(),
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={'GITHUB_TOKEN': 'test-token'}, ask=lambda prompt: 'yes',
                gh_check=lambda: False,
                token_file=lambda title, body, token, opener: calls.append(token) or ('u', None))
    check(calls == ['test-token'], f'RUN: --file with a token and no gh should use the token: {calls!r}')

    # Standard input that is not a terminal: a piped yes waits on it, and the real input() is the
    # prompt, so a missing check would read that yes and file.
    sys.stdin = StubStdin(False)
    calls, gh_checks = [], []
    out = io.StringIO()
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=out,
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={}, ask=input, gh_check=lambda: gh_checks.append(1) or True,
                gh_file=lambda *a: calls.append(a) or ('url', None))
    check(rc == 0 and not calls and not gh_checks
          and 'Not filing: issues are filed only from an interactive terminal' in out.getvalue()
          and 'Share the report links above instead.' in out.getvalue(),
          'RUN: --file with standard input not a terminal should file nothing and say so: '
          + out.getvalue())
    check(sys.stdin.read() == 'yes\n' and 'Type yes' not in out.getvalue(),
          'RUN: --file with standard input not a terminal should not prompt or read the piped yes')
    calls = []
    sys.stdin = StubStdin(False)
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=io.StringIO(),
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={'GITHUB_TOKEN': 'test-token'}, ask=lambda prompt: 'yes',
                gh_check=lambda: False,
                token_file=lambda title, body, token, opener: calls.append(token) or ('u', None))
    check(rc == 0 and not calls, f'RUN: --file with a token and no terminal should file nothing: {calls!r}')
    calls = []
    sys.stdin = None
    out = io.StringIO()
    rc = cu.run(['--references', str(refs), '--check-online', '--file'], out=out,
                opener=StubOpener({'keycloak/keycloak': release('26.9.0'), 'x/y': release('v1.0.0')}),
                environ={}, ask=lambda prompt: 'yes', gh_check=lambda: True,
                gh_file=lambda *a: calls.append(a) or ('url', None))
    check(rc == 0 and not calls and 'only from an interactive terminal' in out.getvalue(),
          'RUN: --file with no standard input should file nothing: ' + out.getvalue())
    sys.stdin = saved_stdin

# ---------------------------------------------------------------- NETWORK

for desc, answer, want in (
        ('a 200', release('v2.0.0'), ('v2.0.0', None, False)),
        ('a 404', None, (None, 'HTTP 404', False)),
        ('a 403 rate limit', http_error(403, {'X-RateLimit-Remaining': '0'}), (None, 'rate limit', True)),
        ('a 429', http_error(429), (None, 'rate limit', True)),
        ('a 403 without rate-limit headers', http_error(403), (None, 'HTTP 403', False)),
        ('a 500', http_error(500), (None, 'HTTP 500', False)),
        ('a connection error', urllib.error.URLError('refused'), (None, 'URLError', False)),
        ('a timeout', TimeoutError('slow'), (None, 'TimeoutError', False)),
        ('invalid JSON', b'{not json', (None, 'not JSON', False)),
        ('a JSON list', b'[]', (None, 'no tag_name', False)),
        ('no tag_name', b'{"name": "x"}', (None, 'no tag_name', False)),
        ('a draft flag', release('v2.0.0', draft=True), (None, 'draft', False)),
        ('a pre-release flag', release('v2.0.0', prerelease=True), (None, 'pre-release', False)),
        ('an oversized body', b' ' * (cu.MAX_BYTES + 1), (None, 'larger than', False))):
    tag, reason, limited = cu.fetch_latest('a/b', StubOpener({'a/b': answer}), None)
    ok = tag == want[0] and limited == want[2] and (want[1] is None if reason is None else want[1] in reason)
    check(ok, f'NETWORK: {desc} should give {want!r}: {(tag, reason, limited)!r}')

rows = [entry('v1.0.0', repo='a/one'), entry('v1.0.0', repo='a/one', guide='h.md'),
        entry('v1.0.0', repo='a/two'), entry('v1.0.0', repo='a/three')]
opener = StubOpener({'a/one': release('v1.1.0'),
                     'a/two': http_error(403, {'X-RateLimit-Remaining': '0'}),
                     'a/three': release('v9.0.0')})
groups, current = cu.check_online(rows, opener, None)
check(len(opener.asked) == 2, f'NETWORK: one request for a/one, none after the rate limit: {opener.asked!r}')
check(len(groups[cu.DRIFT]) == 2 and not groups[cu.MAJOR] and len(groups[cu.COULD_NOT]) == 2,
      f'NETWORK: groups after a rate limit: { {k: len(v) for k, v in groups.items()} }')
check('earlier in this run' in groups[cu.COULD_NOT][-1]['reason'],
      'NETWORK: a repository after the rate limit should say it was not requested')
for flag in ('draft', 'prerelease'):
    rows = [entry('v1.0.0', repo='a/flagged')]
    groups, current = cu.check_online(rows, StubOpener({'a/flagged': release('v1.1.0', **{flag: True})}),
                                      None)
    check(not groups[cu.DRIFT] and not groups[cu.MAJOR] and not current
          and len(groups[cu.COULD_NOT]) == 1
          and 'draft or pre-release' in groups[cu.COULD_NOT][0]['reason'],
          f'NETWORK: a newer release marked {flag} should be could not check, never drift: '
          f'{ {k: len(v) for k, v in groups.items()} }')
opener = StubOpener({'a/b': release('v1.0.0')})
cu.fetch_latest('a/b', opener, 'tok')
check(opener.requests[0].get_header('Authorization') == 'Bearer tok'
      and opener.asked == ['https://api.github.com/repos/a/b/releases/latest'],
      'NETWORK: a token is sent as a bearer header to the latest-release URL')
opener = StubOpener({'a/b': release('v1.0.0')})
cu.fetch_latest('a/b', opener, None)
check(opener.requests[0].get_header('Authorization') is None,
      'NETWORK: no Authorization header without a token')
handler = cu._ApiOnlyRedirect()
for target, allowed in (('https://api.github.com/repositories/1/releases/latest', True),
                        ('https://example.com/steal', False), ('http://api.github.com/x', False),
                        ('https://api.github.com:8443/x', False)):
    request = urllib.request.Request('https://api.github.com/repos/a/b/releases/latest',
                                     headers={'Authorization': 'Bearer tok'})
    try:
        handler.redirect_request(request, None, 301, 'Moved', {}, target)
        refused = False
    except urllib.error.HTTPError:
        refused = True
    check(refused != allowed, f'NETWORK: a redirect to {target} should be {"followed" if allowed else "refused"}')
check(cu.token_from_env({'GITHUB_TOKEN': 'a b', 'GH_TOKEN': 'good'}) == 'good'
      and cu.token_from_env({}) is None and cu.token_from_env({'GITHUB_TOKEN': 'x\n'}) is None,
      'NETWORK: a token with a space or control character is not used')
check('Authorization' not in cu.api_headers(None) and cu.api_headers('t')['Authorization'] == 'Bearer t',
      'NETWORK: the bearer header is set only with a token')

# ---------------------------------------------------------------- ISSUE

row = cu._row('rabbitmq.md', 'rabbitmq', 'RabbitMQ server', 'v4.4.0', 'rabbitmq/rabbitmq-server', None)
row['latest'] = 'v4.5.0'
title = cu.issue_title(row)
check(title == 'Version currency: rabbitmq/rabbitmq-server v4.4.0 -> v4.5.0 (rabbitmq.md)',
      f'ISSUE: title: {title!r}')
url = cu.issue_url(row, cu.DRIFT, '1.0.1')
want_prefix = ('https://github.com/jposluns/secureconfig/issues/new?title=Version%20currency%3A%20'
               'rabbitmq%2Frabbitmq-server%20v4.4.0%20-%3E%20v4.5.0%20%28rabbitmq.md%29&body=')
check(url.startswith(want_prefix), f'ISSUE: URL prefix: {url[:len(want_prefix) + 20]!r}')
query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
check(query.get('title') == [title], 'ISSUE: title should decode back')
body = query.get('body', [''])[0]
check(body == cu.issue_body(row, cu.DRIFT, '1.0.1'), 'ISSUE: body should decode back')
for part in ('Guide: rabbitmq.md', 'Component: rabbitmq (RabbitMQ server)', 'Recorded basis: v4.4.0',
             'Latest upstream release: v4.5.0',
             'Upstream repository: https://github.com/rabbitmq/rabbitmq-server',
             'Kind: a newer release in the same major version', 'Bundled skill version: 1.0.1'):
    check(part in body, f'ISSUE: body should name {part!r}')
check('a newer major version' in cu.issue_body(row, cu.MAJOR), 'ISSUE: a major row says so')
check(not any(char in url for char in ' \n#') and url.count('&') == 1,
      'ISSUE: the URL carries no raw space, newline or # and exactly one &')

# ---------------------------------------------------------------- the bundled references

checkable, skipped, unparsed = cu.collect(cu.DEFAULT_REFERENCES)
check(checkable and not unparsed,
      f'BUNDLE: the bundled references should all parse and give checkable rows: {unparsed!r}')

# ---------------------------------------------------------------- VERSION

# The bundled version for an issue body: plugin.json's in a plugin install, and SKILL.md's
# metadata.version in a skill-only install (a chat skill upload, which has no plugin.json).
SKILL_MD = ('---\nname: secureconfig\ndescription: A fixture.\n'
            'metadata:\n  source: https://github.com/jposluns/secureconfig\n'
            '  version: "1.0.4"\n---\n\n# Body\n\n---\n\nversion: "9.9.9"\n')
GOOD_LINE = '  version: "1.0.4"\n'
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    skill, plugin = base / 'SKILL.md', base / 'plugin.json'
    skill.write_text(SKILL_MD, encoding='utf-8')
    check(cu.skill_version(skill) == '1.0.4', f'VERSION: SKILL.md metadata.version: {cu.skill_version(skill)!r}')
    check(cu.bundle_version(plugin, skill) == '1.0.4',
          'VERSION: a skill-only install should read SKILL.md metadata.version')
    plugin.write_text('{"name": "secureconfig", "version": "1.0.4"}\n', encoding='utf-8')
    check(cu.bundle_version(plugin, skill) == '1.0.4', 'VERSION: a plugin install reads plugin.json')
    plugin.write_text('{"name": "secureconfig", "version": "1.0.7"}\n', encoding='utf-8')
    check(cu.bundle_version(plugin, skill) == '1.0.7',
          'VERSION: a plugin install keeps reading plugin.json, as before, when SKILL.md differs')
    plugin.unlink()
    plugin.symlink_to(base / 'missing.json')
    check(cu.bundle_version(plugin, skill) == 'unknown',
          'VERSION: a dangling plugin.json link is a damaged plugin install, not skill-only')
    plugin.unlink()
    for desc, text in (
            ('missing', SKILL_MD.replace(GOOD_LINE, '')),
            ('unquoted', SKILL_MD.replace(GOOD_LINE, '  version: 1.0.4\n')),
            ('two parts', SKILL_MD.replace(GOOD_LINE, '  version: "1.0"\n')),
            ('repeated', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + GOOD_LINE)),
            ('nested', SKILL_MD.replace(GOOD_LINE, '  extra:\n    version: "1.0.4"\n')),
            ('two metadata blocks', SKILL_MD.replace('description:', 'metadata:\n  a: b\ndescription:')),
            ('non-ASCII digits', SKILL_MD.replace(GOOD_LINE, '  version: "١.0.4"\n')),
            ('no front matter', SKILL_MD[4:]),
            ('a CR', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4"\r\n'))):
        skill.write_text(text, encoding='utf-8')
        check(cu.skill_version(skill) is None and cu.bundle_version(plugin, skill) == 'unknown',
              f'VERSION: a SKILL.md metadata.version that is {desc} should give unknown')
    for desc, text in (
            ('an escaped quoted key that is version', SKILL_MD.replace(
                GOOD_LINE, GOOD_LINE + '  "ver\\u0073ion": "9.9.9"\n')),
            ('a hex-escaped quoted key that is version', SKILL_MD.replace(
                GOOD_LINE, GOOD_LINE + '  "\\x76ersion": "9.9.9"\n')),
            ('an explicit ? key that is version', SKILL_MD.replace(
                GOOD_LINE, GOOD_LINE + '  ? version\n  : "9.9.9"\n')),
            ('an unclosed single-quoted value', SKILL_MD.replace(
                '  source: https://github.com/jposluns/secureconfig\n',
                "  source: 'https://github.com/jposluns/secureconfig\n").replace(
                GOOD_LINE, GOOD_LINE + "  more'\n")),
            ('an unclosed double-quoted value', SKILL_MD.replace(
                '  source: https://github.com/jposluns/secureconfig\n',
                '  source: "https://github.com/jposluns/secureconfig\n'))):
        skill.write_text(text, encoding='utf-8')
        check(cu.skill_version(skill) is None,
              f'VERSION: a SKILL.md with {desc} should give None: {cu.skill_version(skill)!r}')
    # The MEDIUM of the #1602 round 2 review: a quoted value that is closed only on a later line
    # can hold a fake metadata: block, and a ... marker ends the YAML document; both are refused.
    without_meta = SKILL_MD.replace('metadata:\n  source: https://github.com/jposluns/secureconfig\n'
                                    + GOOD_LINE, '')
    for desc, text in (
            ('a multi-line single-quoted value holding metadata.version', without_meta.replace(
                'A fixture.', "'intro\nmetadata:\n  version: \"1.0.4\"\n'")),
            ('a multi-line double-quoted value holding metadata.version', without_meta.replace(
                'A fixture.', '"intro\nmetadata:\n  version: \\"1.0.4\\"\n"')),
            ('a multi-line quoted list item holding metadata.version', without_meta.replace(
                'description: A fixture.', "tags:\n  - 'intro\nmetadata:\n  version: \"1.0.4\"\n'")),
            ('a quoted value in a flow sequence run on over lines', without_meta.replace(
                'A fixture.', "['intro\nmetadata:\n  version: \"1.0.4\"\n']")),
            ('a tagged quoted value run on over lines', without_meta.replace(
                'A fixture.', "!!str 'intro\nmetadata:\n  version: \"1.0.4\"\n'")),
            ('a ... document-end marker', SKILL_MD.replace('metadata:\n', '...\nmetadata:\n')),
            ('a ... document-end marker after metadata', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + '...\n'))):
        skill.write_text(text, encoding='utf-8')
        check(cu.skill_version(skill) is None,
              f'VERSION: a SKILL.md with {desc} should give None: {cu.skill_version(skill)!r}')
    # The whitelist grammar of the #1602 round 4 fix: a top-level version beside metadata.version
    # is unambiguous in the shipped shape and is read as metadata.version; a block scalar is not
    # in that shape and is refused.
    skill.write_text(SKILL_MD.replace('description:', 'version: "1.0.4"\ndescription:'), encoding='utf-8')
    check(cu.skill_version(skill) == '1.0.4',
          f'VERSION: a top-level version key does not hide metadata.version: {cu.skill_version(skill)!r}')
    skill.write_text(SKILL_MD.replace('A fixture.', "|\n  it's\n  ...\n  'open"), encoding='utf-8')
    check(cu.skill_version(skill) is None,
          f'VERSION: a block scalar is refused: {cu.skill_version(skill)!r}')
    # The LOW of the #1602 round 2 review: a plugin.json folder that cannot be searched is the
    # skill-only branch, read from SKILL.md, as update-guides.sh now does too.
    skill.write_text(SKILL_MD, encoding='utf-8')
    hidden = base / 'hidden'
    hidden.mkdir()
    hidden.chmod(0o600)
    try:
        if os.access(hidden, os.X_OK):
            check(False, 'VERSION: the hidden folder is still searchable (running as root?)')
        else:
            check(cu.bundle_version(hidden / 'plugin.json', skill) == '1.0.4',
                  'VERSION: a plugin.json folder that cannot be searched should read SKILL.md')
    finally:
        hidden.chmod(0o700)
    skill.unlink()
    check(cu.bundle_version(plugin, skill) == 'unknown', 'VERSION: no plugin.json and no SKILL.md')

# ---------------------------------------------------------------- PARITY

# skill_version() is a hand copy of the "read" parser in scripts/update-guides.sh, so both are run
# over the same SKILL.md inputs, valid and invalid, and must give the same answer for each.
UPDATER = SCRIPT.parent / 'update-guides.sh'
_shell = UPDATER.read_text(encoding='utf-8')
check("\nskill_tool='\n" in _shell and "\n'\nskill_md=" in _shell,
      'PARITY: update-guides.sh should hold its SKILL.md parser as skill_tool')
SKILL_TOOL = _shell.split("\nskill_tool='\n", 1)[-1].split("\n'\nskill_md=", 1)[0]
SOURCE_LINE = '  source: https://github.com/jposluns/secureconfig\n'
PARITY_CASES = (
    ('the fixture', SKILL_MD),
    ('version first under metadata', SKILL_MD.replace(SOURCE_LINE + GOOD_LINE, GOOD_LINE + SOURCE_LINE)),
    ('four-space indentation', SKILL_MD.replace(SOURCE_LINE + GOOD_LINE,
                                                '    source: x\n    version: "1.0.4"\n')),
    ('closed quoted values', SKILL_MD.replace('A fixture.', '"A \\"quoted\\" fixture"').replace(
        SOURCE_LINE, "  source: 'it''s here'\n")),
    ('an apostrophe in a plain value', SKILL_MD.replace('A fixture.', "It's a fixture.")),
    ('a closed quoted list item', SKILL_MD.replace(SOURCE_LINE, '  tags:\n    - "a"\n    - b\n')),
    ('no metadata.version', SKILL_MD.replace(GOOD_LINE, '')),
    ('unquoted', SKILL_MD.replace(GOOD_LINE, '  version: 1.0.4\n')),
    ('single-quoted', SKILL_MD.replace(GOOD_LINE, "  version: '1.0.4'\n")),
    ('two parts', SKILL_MD.replace(GOOD_LINE, '  version: "1.0"\n')),
    ('a trailing comment', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4" # x\n')),
    ('two metadata.version lines', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + GOOD_LINE)),
    ('a top-level version too', SKILL_MD.replace('description:', 'version: "1.0.4"\ndescription:')),
    ('a nested version', SKILL_MD.replace(GOOD_LINE, '  extra:\n    version: "1.0.4"\n')),
    ('deeper indentation', SKILL_MD.replace(GOOD_LINE, '    version: "1.0.4"\n')),
    ('two metadata blocks', SKILL_MD.replace('description:', 'metadata:\n  a: b\ndescription:')),
    ('a quoted duplicate metadata key', SKILL_MD.replace('description:', '"metadata":\n  a: b\ndescription:')),
    ('flow-style metadata', SKILL_MD.replace('metadata:\n' + SOURCE_LINE + GOOD_LINE,
                                             'metadata: {version: "1.0.4"}\n')),
    ('Arabic-Indic digits', SKILL_MD.replace(GOOD_LINE, '  version: "١.٠.٤"\n')),
    ('no front matter', SKILL_MD[4:]),
    ('an unclosed front matter', SKILL_MD.split('\n---\n')[0] + '\n'),
    ('a CR', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4"\r\n')),
    ('a tab', SKILL_MD.replace(GOOD_LINE, '\tversion: "1.0.4"\n')),
    ('a NUL byte', SKILL_MD.replace('A fixture', 'A\0fixture')),
    ('an empty file', ''),
    # Finding 4 of the #1602 fix-b review: both parsers must refuse these.
    ('an escaped quoted key that is version', SKILL_MD.replace(
        GOOD_LINE, GOOD_LINE + '  "ver\\u0073ion": "9.9.9"\n')),
    ('a quoted key that is version', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + "  'version': \"9.9.9\"\n")),
    ('an explicit ? key that is version', SKILL_MD.replace(
        GOOD_LINE, GOOD_LINE + '  ? version\n  : "9.9.9"\n')),
    ('an unclosed single-quoted value', SKILL_MD.replace(
        SOURCE_LINE, "  source: 'https://github.com/jposluns/secureconfig\n").replace(
        GOOD_LINE, GOOD_LINE + "  more'\n")),
    ('an unclosed double-quoted value', SKILL_MD.replace(
        SOURCE_LINE, '  source: "https://github.com/jposluns/secureconfig\n')),
    # The MEDIUM of the #1602 round 2 review: a closed multi-line quoted value, or a ... marker.
    ('a multi-line single-quoted value holding a fake metadata.version', SKILL_MD.replace(
        'metadata:\n' + SOURCE_LINE + GOOD_LINE, '').replace(
        'A fixture.', "'intro\nmetadata:\n  version: \"1.0.4\"\n'")),
    ('a multi-line double-quoted value holding a fake metadata.version', SKILL_MD.replace(
        'metadata:\n' + SOURCE_LINE + GOOD_LINE, '').replace(
        'A fixture.', '"intro\nmetadata:\n  version: \\"1.0.4\\"\n"')),
    ('a quoted value in a flow sequence run on over lines', SKILL_MD.replace(
        'metadata:\n' + SOURCE_LINE + GOOD_LINE, '').replace(
        'A fixture.', "['intro\nmetadata:\n  version: \"1.0.4\"\n']")),
    ('a tagged quoted value run on over lines', SKILL_MD.replace(
        'metadata:\n' + SOURCE_LINE + GOOD_LINE, '').replace(
        'A fixture.', "!!str 'intro\nmetadata:\n  version: \"1.0.4\"\n'")),
    ('a ... document-end marker before metadata', SKILL_MD.replace('metadata:\n', '...\nmetadata:\n')),
    ('a ... document-end marker with a comment', SKILL_MD.replace('metadata:\n', '... # end\nmetadata:\n')),
    ('a ... document-end marker after metadata', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + '...\n')),
    ('a block scalar holding ... and quotes', SKILL_MD.replace(
        'A fixture.', "|\n  it's\n  ...\n  'open")),
    # The MEDIUM of the #1602 round 3 review: the indentation under metadata: is taken from its
    # first line that is not blank or a comment, and a version key in block scalar text is refused.
    ('a comment line, then a block scalar holding version', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, '    # comment\n  notes: |\n    version: "1.0.4"\n')),
    ('a spaces-only line, then a block scalar holding version', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, '    \n  notes: |\n    version: "1.0.4"\n')),
    ('a comment line, then a nested version', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, '    # comment\n  nested:\n    version: "1.0.4"\n')),
    ('a spaces-only line, then a nested version', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, '    \n  nested:\n    version: "1.0.4"\n')),
    ('a comment line before the version line', SKILL_MD.replace(
        SOURCE_LINE, '    # comment\n' + SOURCE_LINE)),
    ('a block scalar under metadata, then the version line', SKILL_MD.replace(
        SOURCE_LINE, '  notes: |\n    text\n')),
    ('a version key in block scalar text as well', SKILL_MD.replace(
        GOOD_LINE, GOOD_LINE + '  notes: |\n    version: "9.9.9"\n')),
    ('a top-level block scalar holding version', SKILL_MD.replace(
        'A fixture.', '|\n  version: "9.9.9"')),
    ('a list item at the metadata indentation', SKILL_MD.replace(SOURCE_LINE, '  - x\n')),
    ('a line indented less than the first under metadata', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, '    source: x\n  version: "1.0.4"\n')),
    # The LOWs of the #1602 round 3 reviews: a # that does not follow a space is text, and a
    # comment after a plain value is a comment; a plain value wrapped onto a further line is still
    # refused, as is a plain value ending in a colon.
    ('a # in a URL', SKILL_MD.replace(SOURCE_LINE, '  source: https://github.com/x/y#readme\n')),
    ('C# in a description', SKILL_MD.replace('A fixture.', 'Use C# here.')),
    ('a comment after a plain value', SKILL_MD.replace('A fixture.', 'secureconfig # comment')),
    ('a comment holding a colon', SKILL_MD.replace('A fixture.', 'a # note: x')),
    ('a plain value wrapped onto a further line', SKILL_MD.replace(
        'A fixture.', 'A long\n  fixture.')),
    ('a plain value ending in a colon', SKILL_MD.replace('A fixture.', 'a:')),
    ('a key and value after a #', SKILL_MD.replace('A fixture.', 'a#b: c')),
    # The MEDIUM of the #1602 round 3 review (claude): a block scalar on a list item line.
    ('a block scalar on a list item hiding an open quote', SKILL_MD.replace(
        SOURCE_LINE + GOOD_LINE, "  items:\n    - notes: |\n      x: 'open\n  version: \"1.0.4\"\n"
        "      y: close'\n")),
    # The LOW of the #1602 round 3 review (neon): an invalid block indicator.
    ('a |0 block indicator', SKILL_MD.replace('A fixture.', '|0\n  text')),
    # The #1602 round 4 whitelist: each form outside the shipped shape is refused.
    ('a blank line', SKILL_MD.replace('metadata:\n', '\nmetadata:\n')),
    ('a comment line', SKILL_MD.replace('metadata:\n', '# c\nmetadata:\n')),
    ('a list under a top-level key', SKILL_MD.replace('description: A fixture.\n',
                                                      'tags:\n  - a\ndescription: A fixture.\n')),
    ('a flow sequence value', SKILL_MD.replace('A fixture.', '[a, b]')),
    ('a flow mapping value', SKILL_MD.replace('A fixture.', '{a: b}')),
    ('a single-quoted value', SKILL_MD.replace('A fixture.', "'A fixture.'")),
    ('a folded block scalar', SKILL_MD.replace('A fixture.', '>\n  text')),
    ('an anchor', SKILL_MD.replace('A fixture.', '&a A fixture.')),
    ('an alias', SKILL_MD.replace('A fixture.', '*a')),
    ('a tag on the version', SKILL_MD.replace(GOOD_LINE, '  version: !!str "1.0.4"\n')),
    ('a tag on a value', SKILL_MD.replace('A fixture.', '!!str A fixture.')),
    ('a tab inside a value', SKILL_MD.replace('A fixture.', 'A\tfixture.')),
    ('a key twice at the top level', SKILL_MD.replace('description:', 'name: other\ndescription:')),
    ('a key twice under metadata', SKILL_MD.replace(GOOD_LINE, GOOD_LINE + '  source: other\n')),
    ('three-space indentation', SKILL_MD.replace(GOOD_LINE, '   version: "1.0.4"\n')),
    ('one-space indentation', SKILL_MD.replace(GOOD_LINE, ' version: "1.0.4"\n')),
    ('an indented line under a top-level key', SKILL_MD.replace(
        'description: A fixture.\n', 'description: A fixture.\n  more: x\n')),
    ('an indented line before metadata', SKILL_MD.replace('metadata:\n', '  version: "1.0.4"\nmetadata:\n')),
    ('metadata: with a trailing space', SKILL_MD.replace('metadata:\n', 'metadata: \n')),
    ('metadata: with a value as well', SKILL_MD.replace('description:', 'metadata: x\ndescription:')),
    ('an empty value', SKILL_MD.replace('A fixture.', '')),
    ('a key with nothing after the colon', SKILL_MD.replace('description: A fixture.', 'description:')),
    ('a key with two spaces after the colon', SKILL_MD.replace('description: A', 'description:  A')),
    ('a trailing space after a value', SKILL_MD.replace('A fixture.', 'A fixture. ')),
    ('an uppercase key', SKILL_MD.replace('description:', 'Description:')),
    ('a key with a dot', SKILL_MD.replace('description:', 'desc.ription:')),
    ('a backslash in the version', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.\\x34"\n')),
    ('a backslash in a double-quoted value', SKILL_MD.replace('A fixture.', '"A \\\\ fixture"')),
    ('a NEL inside a value', SKILL_MD.replace('A fixture.', 'A\x85fixture.')),
    ('a line separator inside a value', SKILL_MD.replace('A fixture.', 'A fixture.')),
    ('a BOM', '﻿' + SKILL_MD),
    ('a list item value starting with -', SKILL_MD.replace('A fixture.', '- a')),
    ('a ? key line', SKILL_MD.replace('metadata:\n', '? x\nmetadata:\n')),
    ('a %YAML directive', '%YAML 1.2\n' + SKILL_MD),
    ('a version of four parts', SKILL_MD.replace(GOOD_LINE, '  version: "1.0.4.5"\n')),
    ('a version with a space inside the quotes', SKILL_MD.replace(GOOD_LINE, '  version: " 1.0.4"\n')),
    ('an empty metadata block', SKILL_MD.replace(SOURCE_LINE + GOOD_LINE, '')),
    # M1 of the #1602 round 4 review (claude): the non-characters U+FFFE and U+FFFF, which YAML
    # does not allow, are refused anywhere in a line.
    ('a U+FFFE inside a plain value', SKILL_MD.replace('A fixture.', 'A￾fixture.')),
    ('a U+FFFF inside a plain value', SKILL_MD.replace('A fixture.', 'A￿ fixture.')),
    ('a U+FFFE inside a double-quoted value', SKILL_MD.replace('A fixture.', '"A￾fixture"')),
    ('a U+FFFF inside a double-quoted value', SKILL_MD.replace('A fixture.', '"A￿fixture"')),
    ('a U+FFFE ending a metadata value', SKILL_MD.replace(SOURCE_LINE, '  source: x￾\n')),
    ('a U+FFFF starting a value', SKILL_MD.replace('A fixture.', '￿A fixture.')),
    # L1 of the #1602 round 4 review (claude): the plain values = and <<, which YAML 1.1 gives a
    # special type, are refused; quoted, or with more after them, they are text and are read.
    ('a plain value of exactly =', SKILL_MD.replace('A fixture.', '=')),
    ('a plain value of exactly <<', SKILL_MD.replace('A fixture.', '<<')),
    ('a metadata plain value of exactly <<', SKILL_MD.replace(SOURCE_LINE, '  source: <<\n')),
    ('a double-quoted =', SKILL_MD.replace('A fixture.', '"="')),
    ('a double-quoted <<', SKILL_MD.replace('A fixture.', '"<<"')),
    ('a plain value starting with = and going on', SKILL_MD.replace('A fixture.', '=x')),
    ('a plain value starting with << and going on', SKILL_MD.replace('A fixture.', '<< x')),
    # N1 of the #1602 round 5 review: a plain value YAML 1.1 resolves as an int, float or
    # timestamp is refused, since PyYAML cannot construct some of them (0b_, 2001-02-30).
    ('a plain value of 0b_', SKILL_MD.replace('A fixture.', '0b_')),
    ('a plain value of 0x_', SKILL_MD.replace('A fixture.', '0x_')),
    ('a plain value of 2001-02-30', SKILL_MD.replace('A fixture.', '2001-02-30')),
    ('a plain value of 2001-13-01', SKILL_MD.replace('A fixture.', '2001-13-01')),
    ('a plain value of ._', SKILL_MD.replace('A fixture.', '._')),
    ('a plain value of +0b_', SKILL_MD.replace('A fixture.', '+0b_')),
    ('a metadata plain value of 0x_', SKILL_MD.replace(SOURCE_LINE, '  source: 0x_\n')),
    ('a plain value starting with a digit', SKILL_MD.replace('A fixture.', '1 fixture')),
    # L1 of the #1602 round 6 review: only a whole plain value PyYAML resolves as an int, a float
    # or a timestamp is refused; a valid plain string that only starts with a digit, + or . is read.
    ('a plain date', SKILL_MD.replace('A fixture.', '2026-12-10')),
    ('a plain int', SKILL_MD.replace('A fixture.', '42')),
    ('a plain signed int', SKILL_MD.replace('A fixture.', '+1')),
    ('a plain float', SKILL_MD.replace('A fixture.', '1.5')),
    ('a plain exponent float', SKILL_MD.replace('A fixture.', '1.0e+3')),
    ('a plain .inf', SKILL_MD.replace('A fixture.', '.inf')),
    ('a plain .NaN', SKILL_MD.replace('A fixture.', '.NaN')),
    ('a plain sexagesimal', SKILL_MD.replace('A fixture.', '1:30')),
    ('a plain timestamp', SKILL_MD.replace('A fixture.', '2001-12-14t21:59:43.10-05:00')),
    ('a plain spaced timestamp', SKILL_MD.replace('A fixture.', '2001-12-14 21:59:43.10 -5')),
    ('a plain 0BSD license', SKILL_MD.replace('metadata:\n', 'license: 0BSD\nmetadata:\n')),
    ('a plain 3d-printing', SKILL_MD.replace('A fixture.', '3d-printing')),
    ('a plain 2fa-helper', SKILL_MD.replace('A fixture.', '2fa-helper')),
    ('a plain 108 short guides', SKILL_MD.replace('A fixture.', '108 short guides.')),
    ('a plain .NET 8', SKILL_MD.replace('A fixture.', '.NET and Kestrel hardening.')),
    ('a plain +1 vote', SKILL_MD.replace('A fixture.', '+1 vote')),
    ('a metadata plain 1.0.1603', SKILL_MD.replace(SOURCE_LINE, '  source: 1.0.1603\n')),
    ('a plain 1.0.1603', SKILL_MD.replace('A fixture.', '1.0.1603')),
    ('a double-quoted 0b_', SKILL_MD.replace('A fixture.', '"0b_"')),
    ('a double-quoted 2001-02-30', SKILL_MD.replace('A fixture.', '"2001-02-30"')),
    ('a plain value with a digit after the start', SKILL_MD.replace('A fixture.', 'A 2001-02-30')),
    # L-C and L-D of the #1602 round 7 reviews: a plain value PyYAML 6 resolves as a bool or null is
    # refused too; a case form its resolver does not list, or a quoted one, is a string and is read.
    ('a plain yes', SKILL_MD.replace('A fixture.', 'yes')),
    ('a plain No', SKILL_MD.replace('A fixture.', 'No')),
    ('a plain OFF', SKILL_MD.replace('A fixture.', 'OFF')),
    ('a plain true', SKILL_MD.replace('A fixture.', 'true')),
    ('a plain ~', SKILL_MD.replace('A fixture.', '~')),
    ('a plain Null', SKILL_MD.replace('A fixture.', 'Null')),
    ('a metadata plain null', SKILL_MD.replace(SOURCE_LINE, '  source: null\n')),
    ('a plain yEs', SKILL_MD.replace('A fixture.', 'yEs')),
    ('a plain nULL', SKILL_MD.replace('A fixture.', 'nULL')),
    ('a plain y', SKILL_MD.replace('A fixture.', 'y')),
    ('a plain yes please', SKILL_MD.replace('A fixture.', 'yes please')),
    ('a double-quoted yes', SKILL_MD.replace('A fixture.', '"yes"')),
    ('a double-quoted ~', SKILL_MD.replace('A fixture.', '"~"')),
    # LOW-3 of the #1602 round 8 reviews: a key PyYAML 6 reads as a bool or null is refused, so
    # yes: and on: never become the one key True, and null: never becomes the key None; a key that
    # only starts like one, or that its resolver does not list, is read.
    ('a top-level key yes and a key on', SKILL_MD.replace('name: secureconfig\n',
                                                         'name: secureconfig\nyes: a\non: b\n')),
    ('a top-level key yes', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\nyes: a\n')),
    ('a top-level key off', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\noff: a\n')),
    ('a top-level key true', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\ntrue: a\n')),
    ('a top-level key no', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\nno: a\n')),
    ('a metadata key null', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  null: c\n')),
    ('a metadata key false', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  false: c\n')),
    ('a top-level key on', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\non: a\n')),
    ('a top-level key false', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\nfalse: a\n')),
    ('a top-level key null', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\nnull: a\n')),
    ('a metadata key yes', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  yes: c\n')),
    ('a metadata key no', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  no: c\n')),
    ('a metadata key on', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  on: c\n')),
    ('a metadata key off', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  off: c\n')),
    ('a metadata key true', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  true: c\n')),
    ('a top-level key y', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\ny: a\n')),
    ('a top-level key yes-no', SKILL_MD.replace('name: secureconfig\n', 'name: secureconfig\nyes-no: a\n')),
    ('a metadata key nulls', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  nulls: c\n')),
    ('a metadata key on_call', SKILL_MD.replace(SOURCE_LINE, SOURCE_LINE + '  on_call: c\n')),
    ('the repository SKILL.md', (SCRIPT.parent.parent / 'SKILL.md').read_text(encoding='utf-8')),
)
# The #1602 round 4 whitelist grammar: these cases are read, with these versions, and every other
# case must be refused by both parsers.
_repo_version = json.loads((SCRIPT.parent.parent.parent.parent / 'plugin.json').read_text(
    encoding='utf-8')).get('version')
PARITY_READ = {
    'the fixture': '1.0.4',
    'version first under metadata': '1.0.4',
    'an apostrophe in a plain value': '1.0.4',
    'a top-level version too': '1.0.4',
    'a # in a URL': '1.0.4',
    'C# in a description': '1.0.4',
    'a double-quoted =': '1.0.4',
    'a double-quoted <<': '1.0.4',
    'a plain value starting with = and going on': '1.0.4',
    'a plain value starting with << and going on': '1.0.4',
    'a double-quoted 0b_': '1.0.4',
    'a double-quoted 2001-02-30': '1.0.4',
    'a plain value with a digit after the start': '1.0.4',
    'a plain value of ._': '1.0.4',
    'a plain value starting with a digit': '1.0.4',
    'a plain 0BSD license': '1.0.4',
    'a plain 3d-printing': '1.0.4',
    'a plain 2fa-helper': '1.0.4',
    'a plain 108 short guides': '1.0.4',
    'a plain .NET 8': '1.0.4',
    'a plain +1 vote': '1.0.4',
    'a metadata plain 1.0.1603': '1.0.4',
    'a plain 1.0.1603': '1.0.4',
    'a plain yEs': '1.0.4',
    'a plain nULL': '1.0.4',
    'a plain y': '1.0.4',
    'a plain yes please': '1.0.4',
    'a double-quoted yes': '1.0.4',
    'a double-quoted ~': '1.0.4',
    'a top-level key y': '1.0.4',
    'a top-level key yes-no': '1.0.4',
    'a metadata key nulls': '1.0.4',
    'a metadata key on_call': '1.0.4',
    'the repository SKILL.md': _repo_version,
}
check(set(PARITY_READ) <= {desc for desc, _ in PARITY_CASES}
      and len({desc for desc, _ in PARITY_CASES}) == len(PARITY_CASES),
      'PARITY: every read case is a case, and no case name repeats')
# The grammar text, from BAD = to the parse function, is the same in both scripts.
_grammar = _shell.split('\nBAD = ', 1)[-1].split('\n\n\ndef parse(path):', 1)[0]
_mine = SCRIPT.read_text(encoding='utf-8')
_mine = _mine.split('\nBAD = ', 1)[-1].split('\n\n\ndef skill_version(', 1)[0]
check('\nBAD = ' in _shell and 'def front_matter_version(text):' in _grammar and _grammar == _mine,
      'PARITY: the front matter grammar should be the same text in update-guides.sh and check-updates.py')
with tempfile.TemporaryDirectory() as tmp:
    skill = Path(tmp) / 'SKILL.md'
    for desc, text in PARITY_CASES:
        skill.write_text(text, encoding='utf-8')
        result = subprocess.run([sys.executable, '-I', '-c', SKILL_TOOL, 'read', str(skill)],
                                capture_output=True, timeout=60)
        shell = result.stdout.decode('utf-8', 'replace').strip() or None
        mine = cu.skill_version(skill)
        check(result.returncode == 0 and shell == mine,
              f'PARITY: {desc}: update-guides.sh read {shell!r} (exit {result.returncode}), '
              f'check-updates.py read {mine!r}')
        want = PARITY_READ.get(desc)
        check(mine == want, f'PARITY: {desc}: should read {want!r}, not {mine!r}')

# ---------------------------------------------------------------- RESOLVER

# L-C and L-D of the #1602 round 7 reviews: the value rule (= or <<, or IMPLICIT) must refuse
# exactly the plain values PyYAML 6.0's resolver gives a type other than str. Its implicit
# resolvers, copied from yaml/resolver.py with their first-character lists, are written out here
# so no YAML package is needed; the yaml tag (!, & and *) is left out, as a plain value cannot
# start with those. The grammar parity check above makes this hold for update-guides.sh as well.
import itertools  # noqa: E402
import re  # noqa: E402
PYYAML_RESOLVERS = (
    ('bool', re.compile(r'''^(?:yes|Yes|YES|no|No|NO
                    |true|True|TRUE|false|False|FALSE
                    |on|On|ON|off|Off|OFF)$''', re.X), list('yYnNtTfFoO')),
    ('float', re.compile(r'''^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?
                    |\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?
                    |[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*
                    |[-+]?\.(?:inf|Inf|INF)
                    |\.(?:nan|NaN|NAN))$''', re.X), list('-+0123456789.')),
    ('int', re.compile(r'''^(?:[-+]?0b[0-1_]+
                    |[-+]?0[0-7_]+
                    |[-+]?(?:0|[1-9][0-9_]*)
                    |[-+]?0x[0-9a-fA-F_]+
                    |[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+)$''', re.X), list('-+0123456789')),
    ('merge', re.compile(r'^(?:<<)$'), ['<']),
    ('null', re.compile(r'''^(?: ~
                    |null|Null|NULL
                    | )$''', re.X), ['~', 'n', 'N', '']),
    ('timestamp', re.compile(r'''^(?:[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]
                    |[0-9][0-9][0-9][0-9] -[0-9][0-9]? -[0-9][0-9]?
                     (?:[Tt]|[ \t]+)[0-9][0-9]?
                     :[0-9][0-9] :[0-9][0-9] (?:\.[0-9]*)?
                     (?:[ \t]*(?:Z|[-+][0-9][0-9]?(?::[0-9][0-9])?))?)$''', re.X),
     list('0123456789')),
    ('value', re.compile(r'^(?:=)$'), ['=']),
)


def pyyaml_tag(value):
    """The tag PyYAML 6.0 resolves a nonempty plain value to without a YAML package, or None for str."""
    for tag, regexp, first in PYYAML_RESOLVERS:
        if value[:1] in first and regexp.match(value):
            return tag
    return None


def refused_by_rule(value):
    return bool(value in ('=', '<<') or cu.IMPLICIT.fullmatch(value))


BOOL_FORMS = ('yes', 'Yes', 'YES', 'no', 'No', 'NO', 'true', 'True', 'TRUE', 'false', 'False',
              'FALSE', 'on', 'On', 'ON', 'off', 'Off', 'OFF')
NULL_FORMS = ('~', 'null', 'Null', 'NULL')
for form in BOOL_FORMS + NULL_FORMS:
    want = 'bool' if form in BOOL_FORMS else 'null'
    check(pyyaml_tag(form) == want, f'RESOLVER: the written-out resolver should read {form!r} as {want}')
    check(refused_by_rule(form), f'RESOLVER: the value rule should refuse the {want} form {form!r}')
    check(cu.front_matter_version(SKILL_MD.replace('A fixture.', form)) is None,
          f'RESOLVER: a plain description of {form!r} should be refused')
_corpus = set(BOOL_FORMS + NULL_FORMS)
# Every case form of each bool and null word, alone and with text around it.
for word in ('yes', 'no', 'true', 'false', 'on', 'off', 'null', 'y', 'n'):
    for letters in itertools.product(*((ch.lower(), ch.upper()) for ch in word)):
        form = ''.join(letters)
        _corpus.update((form, form + 'x', 'x' + form, form + ' x', form + '.', '~' + form))
_corpus.update(('~~', '~ ', '~x', 'x~', '-~', '+~', '<<', '<', '<<<', '<< x', '=', '==', '=x'))
# Every short value over the characters the resolver patterns turn on.
_alphabet = '0189_.:-+eEbxaAfFZtT ~nNyYoOl'
for size in (1, 2, 3):
    _corpus.update(''.join(chars) for chars in itertools.product(_alphabet, repeat=size))
# Each digit of these int, float and timestamp shapes replaced by every digit in turn, so that a digit
# class missing a digit in the rule (such as [01234567] for [0123456789]) is found.
for shape in ('2001-12-14', '2001-12-14t21:59:43.10-05:00', '2001-12-14 21:59:43.10 -5',
              '2001-1-1T1:00:00Z', '2001-12-14T21:59:43+05:30', '1:30', '190:20:30.15', '1_0:59.5',
              '-1:59', '0x1F', '0b101', '017', '+1.5e+10', '.5e-3', '1.', '12_3', '-.inf', '+0'):
    _corpus.add(shape)
    for at, ch in enumerate(shape):
        if ch in '0123456789':
            _corpus.update(shape[:at] + digit + shape[at + 1:] for digit in '0123456789')
_corpus.discard('')
_mismatch = sorted(value for value in _corpus if (pyyaml_tag(value) is not None) != refused_by_rule(value))
check(not _mismatch, f'RESOLVER: the value rule and the PyYAML 6.0 resolver differ on {_mismatch[:20]!r}')
check(len(_corpus) > 20000 and {pyyaml_tag(v) for v in _corpus} >= {
    None, 'bool', 'float', 'int', 'merge', 'null', 'timestamp', 'value'},
      'RESOLVER: the corpus should be large and hold a value of every resolved type and of str')

# The repository's own SKILL.md must be read, as the version plugin.json records.
_repo_skill = SCRIPT.parent.parent / 'SKILL.md'
check(cu.skill_version(_repo_skill) == _repo_version and _repo_version,
      f'REPO: the repository SKILL.md should read as {_repo_version!r}: {cu.skill_version(_repo_skill)!r}')

# ---------------------------------------------------------------- PHYSICAL PATH

# The MEDIUM of the #1602 round 3 review: a skill folder reached through a symbolic link is read
# as the plugin install it belongs to, from the physical path, as update-guides.sh does.
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    skill_dir = base / 'plugin' / 'skills' / 'secureconfig'
    (skill_dir / 'scripts').mkdir(parents=True)
    (skill_dir / 'scripts' / 'check-updates.py').write_bytes(SCRIPT.read_bytes())
    (skill_dir / 'SKILL.md').write_text(SKILL_MD, encoding='utf-8')
    (base / 'plugin' / 'plugin.json').write_text('{"version": "9.9.9"}\n', encoding='utf-8')
    link = base / 'home' / '.claude' / 'skills' / 'secureconfig'
    link.parent.mkdir(parents=True)
    link.symlink_to(skill_dir)
    linked = importlib.util.spec_from_file_location('check_updates_linked',
                                                    link / 'scripts' / 'check-updates.py')
    lcu = importlib.util.module_from_spec(linked)
    linked.loader.exec_module(lcu)
    check(lcu.PLUGIN_JSON == (base / 'plugin' / 'plugin.json').resolve()
          and lcu.bundle_version() == '9.9.9',
          f'PHYSICAL PATH: a linked skill folder should read the real plugin.json: '
          f'{lcu.PLUGIN_JSON} {lcu.bundle_version()!r}')
    # L3 of the #1602 round 3 review (claude): a link/.. path is resolved link first, as cd -P
    # does, and a link at the script file itself is not followed, as dirname "$0" does not.
    (base / 'lnk').symlink_to(skill_dir / 'scripts')
    for desc, path, want in (
            ('a link/.. path to the script', base / 'lnk' / '..' / 'scripts' / 'check-updates.py',
             skill_dir / 'scripts'),
            ('a link at the script file itself', base / 'bin' / 'check-updates.py', base / 'bin')):
        if desc.startswith('a link at'):
            (base / 'bin').mkdir()
            path.symlink_to(skill_dir / 'scripts' / 'check-updates.py')
        loaded = importlib.util.spec_from_file_location('check_updates_path', str(path))
        pcu = importlib.util.module_from_spec(loaded)
        loaded.loader.exec_module(pcu)
        bash_dir = subprocess.run(
            ['bash', '-c', 'CDPATH= cd -P -- "$(dirname -- "$1")" >/dev/null && pwd -P', 'x', str(path)],
            capture_output=True, text=True, timeout=60).stdout.strip()
        check(pcu.HERE == Path(os.path.realpath(want)) and str(pcu.HERE) == bash_dir,
              f'PHYSICAL PATH: {desc}: {pcu.HERE} should be {want}, as bash finds it: {bash_dir}')

# The pre-existing gap of the #1602 round 3 review: a deeply nested plugin.json is unknown, not a
# traceback.
with tempfile.TemporaryDirectory() as tmp:
    deep = Path(tmp) / 'plugin.json'
    deep.write_text('[' * 200000 + ']' * 200000, encoding='utf-8')
    try:
        got = cu.bundle_version(deep, Path(tmp) / 'SKILL.md')
    except RecursionError:
        got = 'RecursionError'
    check(got == 'unknown', f'VERSION: a deeply nested plugin.json should give unknown: {got!r}')

if failures:
    for failure in failures:
        print(f'  FAIL  {failure}')
    sys.exit(1)
print(f'  ok    {cases} offline cases for scripts/check-updates.py: metadata, repositories, '
      'bases, comparison, tags, collection, the stubbed network, issue links and runs')
