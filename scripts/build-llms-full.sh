#!/usr/bin/env bash
# Regenerates site/llms-full.txt (every guide concatenated into one file).
# Run from the repository root after adding or editing guides.
# With --check it builds the same text into a temporary file, compares it with the committed
# site/llms-full.txt and never writes that file: it exits 0 when the two are equal, and 1 with a
# one-line message when they differ or the committed file cannot be read. A failed build exits
# non-zero in either mode. tools/run_all_checks.sh runs this mode, so its llms-full section never
# writes site/llms-full.txt.
set -euo pipefail

out="site/llms-full.txt"
files=(
  README.md
  controls-reference.md
  free-certificates.md self-signed.md post-quantum.md cloudflare.md tailscale.md tunnels.md wireguard.md
  authentication.md mfa.md secrets.md vault.md
  identity-providers.md self-hosted-idp.md oidc-integration.md cloud-identity-proxies.md machine-auth.md fronting-auth.md
  apache.md nginx.md lighttpd.md caddy.md haproxy.md traefik.md
  nodejs.md python.md docker.md kubernetes.md gitops-controllers.md self-hosted-ci-runners.md frontend-frameworks.md container-hardening.md
  nextjs.md go.md dotnet.md java.md php.md ruby.md
  host.md cloud-firewalls.md paas.md egress-metadata.md gpu-clouds.md deployment-lifecycle.md
  postgresql.md connection-poolers.md mysql.md mongodb.md redis.md elasticsearch.md minio.md
  rabbitmq.md mosquitto.md
  kafka.md clickhouse.md neo4j.md memcached.md object-storage.md nats.md search-engines.md sqlite.md sqlite-http-frontends.md surrealdb.md time-series-metrics-stores.md
  jupyter.md ollama.md open-webui.md litellm.md model-servers.md
  gradio.md streamlit.md n8n.md code-server.md self-hosted-error-trackers.md
  vector-databases.md mcp-servers.md mcp-clients.md ray.md mlflow.md agent-builders.md ai-infra-services.md realtime-voice-infra.md
  image-gen-uis.md chat-uis.md openclaw.md forgejo.md gitlab.md nextcloud.md llm-observability.md workflow-orchestrators.md
  admin-uis.md observability-components.md devops-uis.md cors.md headers.md firebase-supabase.md supabase-self-hosted.md web-exposure.md realtime-webhooks.md transactional-email-posture.md bi-dashboards.md low-code-builders.md server-admin-panels.md nomad-consul.md pocketbase.md headless-browser-services.md headless-cms-instant-api.md exposure-index.md common-mistakes.md
)

# Say what we build from, so the gate that records it does not have to work it out. This
# block sits immediately before the work on purpose: anything that changes `files` has to
# happen ABOVE it, or the list reported here would not be the list built from below. A
# reviewer demonstrated exactly that drift with an append placed after an earlier position
# of this block. --list-inputs also prints the 9 files under tools/ from tools/version_basis.py
# to tools/requirements-gates.txt, and CHANGELOG.md. The build reads tools/_reason.py because
# tools/_markdown.py imports reason_present() from it, and it reads
# tools/requirements-gates.txt because the version-basis check, the bundle step, absolutize and
# certify load the pinned parser through gate_parser() in tools/check_verify_marking.py, which
# reads the pins from that file.
if [ "${1:-}" = "--list-inputs" ] || [ "${1:-}" = "--list-guides" ]; then
  printf '%s\n' "${files[@]}"
  if [ "${1:-}" = "--list-inputs" ]; then
    printf '%s\n' tools/version_basis.py tools/version_basis_guides.txt tools/version_basis_sources_baseline.txt tools/_markdown.py tools/_reason.py tools/check_guide_shape.py tools/check_verify_marking.py tools/_verify_sections.py tools/requirements-gates.txt CHANGELOG.md
  fi
  exit 0
fi

# The link check. The bundle is served from https://secureconfig.ai/, where a relative link
# such as (mfa.md) resolves to a page that does not exist, so no link in it may be relative.
# This program parses a bundle with the pinned markdown-it-py in its CommonMark preset, once
# as is and once with tables enabled as the other gates parse, and parses each piece of raw
# HTML the Markdown parser finds with Python's html.parser. It checks the target of every link
# and image, every link reference definition, and these HTML attributes: href, xlink:href, src,
# longdesc, poster, action, formaction, data, cite, background, codebase, classid, usemap,
# manifest, icon, lowsrc, dynsrc and profile, each URL in ping and archive, the url= part of a
# meta content attribute, and each url(...) in a style attribute or style element. A target
# passes only if it is an in-page anchor or has a scheme, and one that urllib.parse cannot split
# fails. A target holding a backslash fails, since a browser reads one as a slash, and so does an
# http or https URL whose host holds one after percent-decoding (the parser encodes a Markdown
# backslash), or without exactly two slashes after the scheme or with an empty host. So does
# an http or https URL whose host, after percent-decoding, holds a character outside ASCII or a
# label starting xn-- in any case: a browser maps such a host under IDNA, which drops ignorable
# characters such as a soft hyphen or zero-width space and reads an ideographic full stop as a
# dot, so the host it reaches may be github.com, and the check refuses the host rather than map
# every spelling. Any other host is percent-decoded and case-folded, without a leading www. or a
# trailing dot. A github.com or raw.githubusercontent.com URL whose path, after percent-decoding,
# holds a character outside ASCII, a backslash, a . or .. segment or an empty segment before its
# last fails.
# A github.com URL whose first two path segments are jposluns and secureconfig (or
# secureconfig.git) in any case is a link into this repository, and so is a
# raw.githubusercontent.com URL with those segments. Its blob, raw, blame and edit routes on
# github.com and its raw.githubusercontent.com path must name a file git ls-files lists and the
# checkout holds, and its tree route a directory holding one, with the route name in any case
# and the branch spelled main, HEAD, heads/main or refs/heads/main in any case. An empty path or
# ref fails, and so does a file path ending in a slash. Its other routes, such as another branch
# or commit, a pull request or the repository itself, pass as URLs with a scheme and are not
# checked. Any srcset or imagesrcset fails, as
# does CSS that holds a backslash, @import, image-set( or src(, a url( that does not close, a
# style element that continues outside the HTML that opens it, and raw HTML that html.parser
# leaves unfinished, such as a tag still open at the end of the piece. Code spans, fenced code
# and indented code are code to the parser, so a link-shaped string inside them is not checked.
# A self-test runs before the bundle is read, so what checks the bundle is the shipped rule. It
# has at least one mutation for each form, HTML attribute and CSS form named here and for each
# spelling of a repository link, and clean cases. It reads only the working tree and the list git
# ls-files gives, so it stays offline; when git cannot list the tracked files, the check fails.
# The build runs it on its output before writing site/llms-full.txt, and the gate in
# tools/run_all_checks.sh runs it on the committed file through --check-links, so the build and
# the gate apply one rule.
IFS= read -r -d '' certify <<'PY' || true
import html.parser
import os
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

sys.path.insert(0, "tools")
from check_verify_marking import ParserUnavailable, gate_parser

SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
REPO = "https://github.com/jposluns/secureconfig"
RAW = "https://raw.githubusercontent.com/jposluns/secureconfig"
# The hosts that serve this repository, its owner and the names it answers to.
HOSTS = ("github.com", "raw.githubusercontent.com")
OWNER, NAMES = "jposluns", ("secureconfig", "secureconfig.git")
# The github.com routes into this repository that name a path, and what each path must be.
ROUTES = {"blob": "file", "raw": "file", "blame": "file", "edit": "file", "tree": "directory"}
# The spellings of the main branch GitHub may resolve, as case-folded path segments.
MAIN = (["main"], ["head"], ["heads", "main"], ["refs", "heads", "main"])
# HTML attributes whose value is one URL, and those whose value is a space-separated URL list.
ONE_URL = {
    "href", "xlink:href", "src", "longdesc", "poster", "action", "formaction", "data", "cite",
    "background", "codebase", "classid", "usemap", "manifest", "icon", "lowsrc", "dynsrc", "profile",
}
URL_LIST = {"ping", "archive"}
# Each candidate in these is a URL with an optional descriptor, so neither is ever certified.
CANDIDATES = {"srcset", "imagesrcset"}
CSS_URL = re.compile(r"url\(\s*([\"']?)(.*?)\1\s*\)", re.I | re.S)
CSS_OPEN = re.compile(r"url\(", re.I)
CSS_OTHER = re.compile(r"\\|@import|image-set\(|src\(", re.I)
REFRESH = re.compile(r"url\s*=\s*[\"']?([^\"']*)", re.I)
HEADER = "=" * 70
# Each mutation must fail the check; each clean case must pass it.
MUTATIONS = [
    "[x](mfa.md)",
    "[x](./mfa.md#a)",
    '[x](mfa.md "title")',
    "[x](<mfa.md>)",
    '[x]( <mfa.md> "title")',
    "[x](foo(1).md)",
    "[x](\nmfa.md)",
    "[x]()",
    "[x](//example.com/a)",
    "![i](mfa.png)",
    "[x]: mfa.md",
    '   [x]: <mfa.md> "title"',
    "> - [x]: mfa.md",
    "[x]:\nmfa.md",
    "[a\nb]: mfa.md",
    "[`m`]: mfa.md",
    "a ` b\nc ` [x](mfa.md) ` d",
    '<a href="mfa.md">x</a>',
    "<img src='mfa.png'>",
    "<a HREF=mfa.md>x</a>",
    'See <a href\n="mfa.md">x</a>.',
    '<img\nsrc="mfa.png">',
    'See <img src\n= "mfa.png">.',
    '<img srcset="https://example.com/a.png 1x">',
    'See <img\nsrcset="https://example.com/a.png 1x">.',
    '<a href="https://example.com/" ping="https://example.com/p track">x</a>',
    '<img src="https://example.com/a.png" longdesc="mfa.md">',
    '<link rel="preload" as="image" imagesrcset="https://example.com/a.png 1x">',
    '<div style="background: url(mfa.png)">x</div>',
    "<div style='background: url(\"mfa.png\")'>x</div>",
    '<div style="background: u\\72l(mfa.png)">x</div>',
    '<div style="background: url(https://example.com/a.png">x</div>',
    "<style>\na { background: url(mfa.png) }\n</style>",
    "See <style>a { color: red }",
    '<video poster="mfa.png"></video>',
    '<form action="mfa.md"></form>',
    '<button formaction="mfa.md">x</button>',
    '<object data="mfa.md"></object>',
    '<q cite="mfa.md">x</q>',
    '<table><tr><td background="mfa.png">x</td></tr></table>',
    '<svg><a xlink:href="mfa.md">x</a></svg>',
    '<meta http-equiv="refresh" content="0; url=mfa.md">',
    '<object codebase="mfa/"></object>',
    '<object classid="mfa.md"></object>',
    '<img src="https://example.com/a.png" usemap="mfa.md">',
    '<html manifest="mfa.md">',
    '<command icon="mfa.png">',
    '<img src="https://example.com/a.png" lowsrc="mfa.png">',
    '<img src="https://example.com/a.png" dynsrc="mfa.png">',
    '<head profile="mfa.md">',
    '<applet archive="https://example.com/a.jar mfa.jar"></applet>',
    "<style>\n@import 'https://example.com/a.css';\n</style>",
    "<div style='background: image-set(\"https://example.com/a.png\" 1x)'>x</div>",
    '<div style="background: src(https://example.com/a.png)">x</div>',
    '<div>\n<a href="mfa.md"\n\ntitle="y">x</a></div>',
    '<a href="http://[nope/a">x</a>',
    f"[x]({REPO}/blob/main/nope-missing.md)",
    f"[x]({REPO}/blob/main/tools/)",
    f"[x]({REPO}/tree/main/mfa.md/)",
    f"[x]({REPO}/blob/main/../mfa.md)",
    f"[x]({REPO}/blob/main//etc/hostname)",
    f"[x]({REPO}/blob/main/)",
    f"[x]({REPO}/blob/main)",
    f"[x]({REPO}/tree/main/)",
    f"[x]({REPO}/blob/main/nope%2Dmissing.md)",
    f"[x]({REPO}/raw/main/nope-missing.md)",
    f"[x]({REPO}/Blob/main/nope-missing.md)",
    "[x](https://GITHUB.COM/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://GITHUB.COM/jposluns/secureconfig/blob/main/)",
    "[x](http://github.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](http://github.com/jposluns/secureconfig/tree/main/mfa.md/)",
    "[x](https://www.github.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://www.github.com:443/jposluns/secureconfig/blob/main/tools/)",
    "[x](https://github.com/JPosluns/SecureConfig/blob/main/nope-missing.md)",
    "[x](https://github.com./jposluns/secureconfig/blob/main/nope-missing.md)",
    f"[x]: {REPO}/blob/main/nope-missing.md",
    f'<a href="{REPO}/blob/main/nope-missing.md">x</a>',
    '<a href="HTTP://GitHub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    # Other spellings of a link into this repository, such as other names for main or the raw host.
    f"[x]({REPO}/blob/HEAD/nope-missing.md)",
    f"[x]({REPO}/blob/refs/heads/main/nope-missing.md)",
    f"[x]({REPO}/tree/REFS/Heads/Main/mfa.md/)",
    f"[x]({REPO}/blame/main/nope-missing.md)",
    "[x](https://GitHub.com/JPOSLUNS/SECURECONFIG/BLAME/head/nope-missing.md)",
    f"[x]({REPO}.git/blob/main/nope-missing.md)",
    f"[x]({RAW}/main/nope-missing.md)",
    f"[x]({RAW}/refs/heads/main/nope-missing.md)",
    "[x](https://RAW.GitHubUserContent.com/jposluns/secureconfig/HEAD/nope-missing.md)",
    f"[x]({RAW}/main/tools/)",
    '<a href="https:\\\\github.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://github.com\\jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    "[x](https:/github.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https:///github.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https:github.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://github%2Ecom/jposluns/secureconfig/blob/main/nope-missing.md)",
    '<a href="https://\uff47\uff49\uff54\uff48\uff55\uff42.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    "[x](https://github.com/x/../jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://github.com/%2e/jposluns/secureconfig/blob/main/nope-missing.md)",
    f"[x]({REPO}/blob/main/./mfa.md)",
    # Hosts a browser may map to github.com under IDNA, with an ideographic full stop or a
    # character IDNA ignores, raw, as a character reference, percent-encoded or as a punycode
    # label, and a GitHub path holding a character outside ASCII. Each fails, even for a file
    # this checkout tracks.
    '<a href="https://github\u3002com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://github\uff61com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://git&shy;hub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://git&shy;hub.com/jposluns/secureconfig/blob/main/mfa.md">x</a>',
    '<a href="https://git\u00adhub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://git\u200bhub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://git\u2060hub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://git\ufe0fhub.com/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    "[x](https://git\u00adhub.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://git%C2%ADhub.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://github%E3%80%82com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://github%EF%BD%A1com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://git%E2%80%8Bhub.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://git%E2%81%A0hub.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://git%EF%B8%8Fhub.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://xn--github-dja.com/jposluns/secureconfig/blob/main/nope-missing.md)",
    '<a href="https://XN--GITHUB-DJA.COM/jposluns/secureconfig/blob/main/nope-missing.md">x</a>',
    '<a href="https://github.com/jpos&shy;luns/secureconfig/blob/main/nope-missing.md">x</a>',
    "[x](https://github.com/jposluns/secure%E2%80%8Bconfig/blob/main/nope-missing.md)",
    # A Markdown backslash the parser percent-encodes, in the host and in a GitHub path.
    "[x](https://github.com\\jposluns/secureconfig/blob/main/nope-missing.md)",
    "<https://github.com\\jposluns/secureconfig/blob/main/nope-missing.md>",
    "[x](https://github.com/jposluns/secureconfig/blob/main\\nope-missing.md)",
    f"[x]({REPO}/edit/main/nope-missing.md)",
    f"[x]({REPO}/blob/heads/main/nope-missing.md)",
    # An empty owner or repository, a file path ending in a slash and an untracked path.
    # A checkout's .git is a file or a directory and git never tracks it.
    "[x](https://github.com//jposluns/secureconfig/blob/main/nope-missing.md)",
    "[x](https://github.com/jposluns//secureconfig/blob/main/nope-missing.md)",
    f"[x]({REPO}/blob/main/mfa.md/)",
    f"[x]({REPO}/blob/main/.git)",
    f"[x]({REPO}/tree/main/.git)",
    f"[x]({REPO}/blob/)",
]
CLEAN = [
    f"[x]({REPO}/blob/main/mfa.md)",
    f'[x]({REPO}/blob/main/mfa.md#a "title")',
    f"[x](<{REPO}/tree/main/tools/>)",
    f"[x]({REPO}/blob/main/m%66a.md) and [y]({REPO}/raw/main/mfa.md)",
    "[x](http://github.com/jposluns/secureconfig/blob/main/mfa.md)",
    "[x](https://WWW.GitHub.com/JPosluns/SecureConfig/tree/main/tools/)",
    f"[x]({REPO}) and [y]({REPO}/pull/450) and [z]({REPO}/blob/0123abc/nope-missing.md)",
    f"[x]: {REPO}/blob/main/mfa.md",
    f'<a href="{REPO}/blob/main/mfa.md" ping="https://example.com/p">x</a>',
    f'See <a href\n="{REPO}/blob/main/mfa.md">x</a>.',
    '<div style="background: url(https://example.com/a.png)">x</div>',
    "[x](#a) and [y](https://example.com/a_(b)) and <https://example.com/c>",
    "[x]( and [y]: mfa.md",
    "[x]:",
    '`[x](mfa.md)` and ``[y]: mfa.md`` and `<a href="mfa.md">`',
    "a `b\n[x](mfa.md) c` d",
    '```\n[x](mfa.md)\n[y]: mfa.md\n<a href="mfa.md">\n```',
    "~~~~md\n![i](mfa.png)\n~~~~",
    'Text.\n\n    [x](mfa.md)\n    <a href="mfa.md">x</a>',
    '<!-- <a href="mfa.md">x</a> -->',
    '<a id="ai-assistant-prompt"></a>',
    f"[x]({REPO}/blob/HEAD/mfa.md) and [y]({REPO}/blob/refs/heads/main/mfa.md)",
    f"[x]({REPO}/blame/main/mfa.md) and [y]({REPO}.git/tree/main/tools/)",
    f"[x]({RAW}/main/mfa.md) and [y]({RAW}/refs/heads/main/tools/_markdown.py)",
    f"[x]({RAW}/0123abc/nope-missing.md) and [y]({REPO}/commits/main/nope-missing.md)",
    "[x](https://github.com/) and [y](https://github.com/other/repo/blob/main/nope-missing.md)",
    '[x](https://example.com/caf%C3%A9) and <a href="https://example.com/caf\u00e9">y</a>',
    f"[x]({REPO}/edit/main/mfa.md) and [y]({REPO}/tree/heads/main/tools/)",
]


class Html(html.parser.HTMLParser):
    """The URL-valued attributes and the CSS in one piece of raw HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found, self.css, self.styling = [], [], False

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            value = (value or "").strip(" \t\n\f\r")
            if name in ONE_URL:
                self.found.append((name, value))
            elif name in URL_LIST:
                self.found.extend((name, part) for part in value.split() or [""])
            elif name in CANDIDATES:
                self.found.append((name, None))
            elif name == "style":
                self.css.append(value)
            elif name == "content" and tag == "meta":
                self.found.extend(("meta url=", part.strip()) for part in REFRESH.findall(value))
        if tag == "style":
            self.styling = True

    def handle_endtag(self, tag):
        if tag == "style":
            self.styling = False

    def handle_data(self, data):
        if self.styling:
            self.css.append(data)


def styles(css):
    """Each url(...) target in some CSS; None for a form that is never certified."""
    if CSS_OTHER.search(css):
        yield "CSS with a backslash, @import, image-set( or src(", None
    for start in CSS_OPEN.finditer(css):
        match = CSS_URL.match(css, start.start())
        yield ("url()", match.group(2).strip()) if match else ("a url( that does not close", None)


def pieces(parser, text):
    """Each (line, form, target) in parsed text; a target of None is never certified."""
    pending = [(token, 0) for token in reversed(parser.parse(text))]
    while pending:
        token, line = pending.pop()
        if token.map:
            line = token.map[0] + 1
        if token.type == "link_open":
            yield line, "link", token.attrs.get("href", "")
        elif token.type == "image":
            yield line, "image", token.attrs.get("src", "")
        elif token.type == "definition":
            yield line, "definition", token.meta["url"]
        elif token.type in ("html_inline", "html_block"):
            raw = Html()
            raw.feed(token.content)
            # Text html.parser holds back, such as a tag still open at the end of the piece, is
            # not reported to Html, so it fails rather than pass unread.
            unread = raw.rawdata.strip(" \t\n\f\r")
            raw.close()
            if unread:
                yield line, "raw HTML that html.parser leaves unfinished", None
            for form, target in raw.found:
                yield line, form, target
            for css in raw.css:
                for form, target in styles(css):
                    yield line, form, target
            if raw.styling:
                yield line, "a style element that continues outside its HTML", None
        pending.extend((child, line) for child in reversed(token.children or []))


def verdict(form, target):
    """A problem with one target, or None, and whether it points into this repository."""
    if target is None:
        return f"{form} is never certified", False
    if target.startswith("#"):
        return None, False
    if "\\" in target:
        return f'{form} target "{target}" holds a backslash, which a browser reads as a slash', False
    try:
        parts = urlsplit(target)
        host = host_of(parts.netloc)
    except ValueError:
        return f'{form} target "{target}" cannot be split as a URL', False
    web = parts.scheme in ("http", "https")
    if web and host is None:
        return (f'{form} target "{target}" has a host holding a character outside ASCII or a '
                "punycode label, which a browser may map to another host"), False
    if web and "\\" in host:
        return (f'{form} target "{target}" has a host holding an encoded backslash, which the '
                "text shows as a backslash a browser reads as a slash"), False
    after = target[len(parts.scheme) + 1:]
    if web and (not after.startswith("//") or after.startswith("///") or not host):
        return f'{form} target "{target}" needs exactly two slashes and a host after its scheme', False
    if not web or host not in HOSTS:
        if SCHEME.match(target):
            return None, False
        return f'{form} target "{target}" is not absolute, a scheme or an in-page anchor', False
    decoded = unquote(parts.path)
    if not decoded.isascii() or "\\" in decoded:
        return f"{form} {target} has a GitHub path holding a character outside ASCII or a backslash", False
    segments = decoded.split("/")[1:]
    if any(segment in (".", "..") for segment in segments) or "" in segments[:-1]:
        return f"{form} {target} has a dot or empty segment, which a browser may resolve elsewhere", False
    owner, repo = [s.casefold() for s in (segments + ["", ""])[:2]]
    if owner != OWNER or repo not in NAMES:
        return None, False
    rest = segments[2:]
    if host == "github.com":
        if not rest or rest[0].casefold() not in ROUTES:
            return None, False
        what, rest = ROUTES[rest[0].casefold()], rest[1:]
    else:
        what = "file"
    ref = next((len(m) for m in MAIN if [s.casefold() for s in rest[:len(m)]] == m), None)
    if ref is None:
        if not rest or not rest[0]:
            return f"{form} {target} names no ref", True
        return None, False
    path = rest[ref:]
    if what == "directory" and path[-1:] == [""]:
        path = path[:-1]
    path = "/".join(path)
    found = path in DIRS and os.path.isdir(path) if what == "directory" else (
        path in FILES and os.path.isfile(path))
    if not path or "" in path.split("/") or not found:
        return f"{form} {target} names no {what} git tracks in this checkout", True
    return None, True


def host_of(netloc):
    """The host in a netloc, percent-decoded and case-folded, without user information, port,
    trailing dot or leading www., or None when it holds a character outside ASCII or a label
    starting xn--: a browser maps such a host under IDNA, so it may reach github.com."""
    host = unquote(netloc.rpartition("@")[2])
    if not host.isascii():
        return None
    host = host.casefold()
    host = host if host.startswith("[") else host.partition(":")[0]
    if any(label.startswith("xn--") for label in host.split(".")):
        return None
    return host.rstrip(".").removeprefix("www.")


def tracked():
    """The files git ls-files lists for this checkout, and every directory that holds one."""
    try:
        done = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=False)
    except OSError as exc:
        sys.exit(f"the link check needs git ls-files to list the tracked files: {exc}")
    if done.returncode:
        cause = " ".join(done.stderr.decode("utf-8", "replace").split())
        sys.exit(f"the link check needs git ls-files to list the tracked files: {cause}")
    files = set(done.stdout.decode("utf-8", "surrogateescape").split("\0")) - {""}
    dirs = {"/".join(f.split("/")[:n]) for f in files for n in range(1, f.count("/") + 1)}
    return files, dirs


def check(text):
    """The problems in some Markdown, and how many of its links point into this repository."""
    lines = text.split("\n")
    guides = [(n + 1, lines[n][4:]) for n in range(1, len(lines) - 1)
              if lines[n].startswith("==> ") and lines[n - 1] == HEADER == lines[n + 1]]
    problems, counts = {}, []
    for parser in PARSERS:
        count = 0
        for line, form, target in pieces(parser, text):
            problem, own = verdict(form, target)
            count += own
            if problem:
                guide = next((g for start, g in reversed(guides) if start <= line), None)
                where = f"line {line} ({guide})" if guide else f"line {line}"
                problems.setdefault(f"{where}: {problem}")
        counts.append(count)
    return list(problems), counts[0]


# A lock that cannot be read or parsed, or a markdown_it package without the installed version
# metadata of markdown-it-py or mdurl, makes gate_parser() raise something other than
# ParserUnavailable; the check refuses each in one line naming the cause, never a traceback.
try:
    PARSERS = [gate_parser(required=True), gate_parser(required=True).disable("table")]
except ParserUnavailable as exc:
    sys.exit(f"the link check needs the pinned parser: {exc}")
except Exception as exc:  # noqa: BLE001  any failure to load the parser leaves the links unchecked
    cause = " ".join(f"{type(exc).__name__}: {exc}".split())
    sys.exit("the link check needs the pinned parser, which cannot be loaded from "
             f"tools/requirements-gates.txt and the installed markdown-it-py and mdurl: {cause}")
for parser in PARSERS:
    parser.options["inline_definitions"] = True
FILES, DIRS = tracked()
problems = []
for case in MUTATIONS:
    if not check(case)[0]:
        problems.append(f"self-test: mutation passed: {case!r}")
for case in CLEAN:
    failed = check(case)[0]
    if failed:
        problems.append(f"self-test: clean case failed: {case!r}: {failed[0]}")
with open(sys.argv[1], encoding="utf-8") as handle:
    found, links = check(handle.read())
problems += found
for problem in problems:
    print(problem)
if problems:
    sys.exit(1)
print(links)
PY

if [ "${1:-}" = "--check-links" ]; then
  exec python3 -c "$certify" "$out"
fi

check=""
if [ "${1:-}" = "--check" ]; then
  check=1
fi

python3 tools/version_basis.py --check

# Because of the relative-link problem the link check describes, each relative link outside code
# is rewritten to the same path in the repository on GitHub: blob/main/<path> for a file and
# tree/main/<path>/ for a directory, keeping any #anchor. That covers an inline link or image,
# with or without angle brackets or a title, and a link reference definition such as
# [m]: mfa.md. In-page anchors, links with a scheme, fenced blocks and code spans stay exactly
# as written, using the fence rule the gates use.
#
# The ref is the branch name main, not a commit SHA. The build has to be offline and
# deterministic, and the commit that will carry this file does not exist while the file is
# being built, so a SHA could only name an earlier commit: stale from the moment it merged, and
# a hand bump on every change. The branch name main is a constant the build knows offline, it
# is the ref that site/llms.txt and README.md already use, and the freshness gate keeps the
# committed bundle equal to the guides it was built from, so on main a link and the text around
# it describe the same revision.
#
# A link that leaves the repository, or names a path absent from this checkout, fails the
# build, so a broken target cannot reach the bundle as a dead GitHub URL. The rewrite works one
# line at a time, so it does not handle every form the parser does, such as a relative HTML
# attribute or a definition whose label spans lines. The link check above therefore runs on the
# built text before it replaces site/llms-full.txt, and any target it cannot certify fails the
# build. Each target the line rewrite finds is first replaced by a numbered marker, and the
# parser decides: a marker that is the whole destination of a link, image or definition becomes
# the absolute URL, and any other, in prose, a code span that spans lines, indented code or raw
# HTML, is put back as written. The build then parses each guide before and after the rewrite and
# fails if anything but a relative link destination changed, or if any code span, code block or
# raw HTML changed, so a misread line is refused rather than altered.
IFS= read -r -d '' absolutize <<'PY' || true
import os
import posixpath
import re
import sys

sys.path.insert(0, "tools")
from _markdown import Fences
from check_verify_marking import ParserUnavailable, gate_parser

BASE = "https://github.com/jposluns/secureconfig"
REF = "main"
KEEP = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|#)")
TICKS = re.compile(r"`+")
# An inline link or image target, bare or in angle brackets, followed by a title or ")".
INLINE = re.compile(r"(\]\([ \t]*)(?:<([^<>\n]*)>|([^\s<>()]+)(?=[ \t]|\)))")
# A link reference definition at the start of a line, inside a block quote or list item or not.
DEFINE = re.compile(r"^([ \t>]*(?:(?:[-+*]|\d{1,9}[.)])[ \t]+)*\[[^\]]+\]:[ \t]*)(?:<([^<>\n]*)>|(\S+))")
LITERAL = ("code_inline", "code_block", "fence", "html_inline", "html_block")
# The marker that stands for a found target until the parser says whether it is a destination.
SENTINEL = "llmsfullrewritetarget"
MARK = re.compile(SENTINEL + r"(\d+)z")
DESTINATION = {"link_open": "href", "image": "src"}
name = sys.argv[1]
targets = []


def absolute(target):
    if not target or any(c.isspace() for c in target):
        sys.exit(f'{name}: link target "{target}" is empty or holds whitespace, so it cannot be rewritten')
    path, mark, anchor = target.partition("#")
    clean = posixpath.normpath(path)
    if path.startswith("/") or clean == ".." or clean.startswith("../"):
        sys.exit(f"{name}: link {target} does not name a path inside the repository")
    if not os.path.exists(clean) or (path.endswith("/") and not os.path.isdir(clean)):
        sys.exit(f"{name}: link {target} names no file or directory in the repository")
    kind = "tree" if os.path.isdir(clean) else "blob"
    slash = "/" if path.endswith("/") else ""
    return f"{BASE}/{kind}/{REF}/{clean}{slash}{mark}{anchor}"


def swap(match):
    head, angled, bare = match.groups()
    target = bare if angled is None else angled
    if KEEP.match(target):
        return match.group(0)
    targets.append(target)
    target = f"{SENTINEL}{len(targets) - 1}z"
    return head + (target if angled is None else f"<{target}>")


def prose(text, first):
    # Only the text before a line's first code span can start a reference definition.
    text = INLINE.sub(swap, text)
    return DEFINE.sub(swap, text, count=1) if first else text


def rewrite(line):
    # A code span is literal text, so a link-shaped string inside one is left alone. A run of
    # backticks with no later run of the same length on its line is literal, as in CommonMark.
    runs = list(TICKS.finditer(line))
    out, pos, k = [], 0, 0
    while k < len(runs):
        n = len(runs[k].group(0))
        close = next((j for j in range(k + 1, len(runs)) if len(runs[j].group(0)) == n), None)
        if close is None:
            k += 1
            continue
        out.append(prose(line[pos:runs[k].start()], not out))
        out.append(line[runs[k].start():runs[close].end()])
        pos, k = runs[close].end(), close + 1
    out.append(prose(line[pos:], not out))
    return "".join(out)


def tokens(text):
    """Every token of some Markdown, children after their parent, in order."""
    found, pending = [], list(reversed(parser.parse(text)))
    while pending:
        token = pending.pop()
        found.append(token)
        pending.extend(reversed(token.children or []))
    return found


def destination(token):
    """The destination of a link, image or definition token, or None for any other token."""
    if token.type == "definition":
        return token.meta.get("url", "")
    return token.attrs.get(DESTINATION[token.type], "") if token.type in DESTINATION else None


def literal(found):
    """The text of each code span, code block and piece of raw HTML, in order."""
    return [(token.type, token.content) for token in found if token.type in LITERAL]


def shape(found):
    """Each token without its destination or source text, and the destinations, in order."""
    rest, ends = [], []
    for token in found:
        end = destination(token)
        if end is not None:
            ends.append(end)
        attrs, meta = dict(token.attrs or {}), dict(token.meta or {})
        attrs.pop(DESTINATION.get(token.type), None)
        if token.type == "definition":
            meta.pop("url", None)
        content = "" if token.type in ("inline", "definition") else token.content
        rest.append((token.type, token.tag, token.nesting, token.map, token.markup, token.info,
                     content, sorted(map(repr, attrs.items())), sorted(map(repr, meta.items()))))
    return rest, ends


# As in the link check, a parser that cannot be loaded at all is refused in one line naming the
# cause, never a traceback.
try:
    parser = gate_parser(required=True)
except ParserUnavailable as exc:
    sys.exit(f"{name}: the build needs the pinned parser: {exc}")
except Exception as exc:  # noqa: BLE001  any failure to load the parser stops the rewrite
    cause = " ".join(f"{type(exc).__name__}: {exc}".split())
    sys.exit(f"{name}: the build needs the pinned parser, which cannot be loaded from "
             f"tools/requirements-gates.txt and the installed markdown-it-py and mdurl: {cause}")
parser.options["inline_definitions"] = True
fences = Fences()
source = sys.stdin.buffer.read().decode("utf-8")
if SENTINEL in source:
    sys.exit(f"{name}: the text holds {SENTINEL}, which the rewrite uses to mark link targets")
lines = source.split("\n")
for i, line in enumerate(lines):
    if not fences.feed(line) and not fences.inside:
        lines[i] = rewrite(line)
marked = "\n".join(lines)
# A marker that is a whole destination is a link; any other is prose or code, put back as written.
links = set()
for token in tokens(marked):
    found = MARK.fullmatch(destination(token) or "")
    if found:
        links.add(int(found.group(1)))
result = MARK.sub(lambda found: (absolute if int(found.group(1)) in links else str)(
    targets[int(found.group(1))]), marked)
before, after = tokens(source), tokens(result)
if literal(after) != literal(before):
    sys.exit(f"{name}: the rewrite changed a code span, code block or raw HTML, which must stay as written")
(rest, old), (rest_after, new) = shape(before), shape(after)
if rest != rest_after or len(old) != len(new) or any(
        a != b and (KEEP.match(a) or not b.startswith(f"{BASE}/")) for a, b in zip(old, new)):
    sys.exit(f"{name}: the rewrite changed more than relative link destinations, which it must not")
sys.stdout.buffer.write(result.encode("utf-8"))
PY

# The built text goes to a file in a private folder, which mktemp -d creates and names (TODO row
# 3.109). The EXIT trap that removes the folder is set only after mktemp -d has exited 0, so it
# removes only a folder this script created; when mktemp -d fails, the script exits 1 and removes
# nothing beyond what the sweep below has already removed. A HUP, INT or TERM that ends this
# script once the trap is set runs that trap. One that ends it after mktemp -d has made the
# folder and before the trap is set leaves the folder, and so does a KILL, which runs no trap
# (TODO row 3.110).
# No process can remove such a folder once this script has ended, so its next run does. The
# folder is named secureconfig-llms.BOOT.NS.PID.START.XXXXXXXXXX: the kernel's boot ID, the inode
# number of this script's PID namespace, and this script's PID and start time, read from /proc, so
# the name records the folder's owner when mktemp -d makes it. Before it makes its own folder,
# this script removes each entry of the same TMPDIR whose name has exactly that shape, with no
# leading zero in the PID or start time, this boot ID and this namespace, that is a folder, not a
# symbolic link, owned by this user, and whose recorded process has ended. The process has ended
# when /proc has no entry for its PID, or when that PID runs with another start time or as a
# zombie. When /proc has an entry for the PID but its stat cannot be read, the process counts as
# running and the folder is kept, so the check fails closed. The sweep trusts the name: it removes
# a folder of this user named in exactly that shape for an ended process whatever made it, and
# nothing else in this repository makes such a name. A folder of a run still going, of another
# boot, namespace or host sharing TMPDIR, or with any other name is kept, and a process the
# earlier run started that is still running finds its folder gone. rm's messages are discarded
# and its failure does not end the script, so a folder that rm cannot remove in full stays, and
# each later run tries again without printing anything. Between these checks and rm, a process
# that can rename entries in TMPDIR (this user, root, TMPDIR's owner, a group member when TMPDIR
# is group writable and not sticky, or any user when it is writable by others and not sticky) can
# put another entry under the name, and so can a process that can rename a parent folder of
# TMPDIR, since rm resolves the full path again. rm then removes a symbolic link without
# following it, but removes a different folder with its contents. Where /proc does not give the
# boot ID, the namespace and the start time, or /proc/self is not this script's own entry, as in
# a PID namespace that uses its parent's /proc, the folder is named secureconfig-llms.XXXXXXXXXX,
# which only its own run removes, and this script removes nothing else.
llms_boot=""
llms_ns=""
llms_tag=""
# The start time of process $1 in llms_start, from /proc/$1/stat. Status 0 when the process runs,
# 1 when it has ended (/proc has no entry for $1, or it is a zombie), and 2 when /proc has an entry
# for $1 whose stat cannot be read or gives no start time.
llms_start_of() {
  local line fields
  if ! { IFS= read -r line < "/proc/$1/stat"; } 2>/dev/null; then
    [ -e "/proc/$1" ] && return 2
    return 1
  fi
  read -r -a fields <<< "${line##*) }"
  case ${fields[0]-} in Z|X) return 1 ;; esac
  [[ ${fields[19]-} =~ ^[0-9]+$ ]] || return 2
  llms_start=${fields[19]}
}
# Status 0 when process $1 has ended or runs with a start time other than $2, and 1 when it runs
# with start time $2 or /proc cannot tell (see llms_start_of).
llms_ended() {
  local llms_start rc=0
  llms_start_of "$1" || rc=$?
  case $rc in
    0) [ "$llms_start" != "$2" ] ;;
    1) return 0 ;;
    *) return 1 ;;
  esac
}
# The part of the name that records process $1, in llms_tag, with llms_boot and llms_ns set;
# status 1, and llms_tag empty, when /proc does not give it or /proc/self is not /proc/$1, this
# script's own entry.
llms_tag_of() {
  local llms_start ns
  llms_tag=""
  { IFS= read -r llms_boot < /proc/sys/kernel/random/boot_id; } 2>/dev/null || return 1
  ns=$(readlink /proc/self/ns/pid 2>/dev/null) || return 1
  llms_ns=${ns//[!0-9]/}
  [[ $llms_boot =~ ^[0-9a-f-]{36}$ ]] && [ -n "$llms_ns" ] && [ /proc/self -ef "/proc/$1" ] &&
    llms_start_of "$1" || return 1
  llms_tag=$llms_boot.$llms_ns.$1.$llms_start.
}
# Remove the folders that earlier runs left (see above); llms_tag_of has set llms_boot and llms_ns.
llms_sweep() {
  local dir m=() pid='([1-9][0-9]*)' start='(0|[1-9][0-9]*)'
  for dir in "${TMPDIR:-/tmp}"/secureconfig-llms.*; do
    [[ ${dir##*/} =~ ^secureconfig-llms\.([0-9a-f-]{36})\.$pid\.$pid\.$start\.[A-Za-z0-9]+$ ]] ||
      continue
    m=("${BASH_REMATCH[@]}")
    [ "${m[1]}" = "$llms_boot" ] && [ "${m[2]}" = "$llms_ns" ] && [ -d "$dir" ] && [ ! -L "$dir" ] &&
      [ -O "$dir" ] || continue
    if llms_ended "${m[3]}" "${m[4]}"; then
      rm -rf -- "$dir" 2>/dev/null || true
    fi
  done
}
if llms_tag_of "$$"; then
  llms_sweep
fi
tmp_dir=$(mktemp -d -- "${TMPDIR:-/tmp}/secureconfig-llms.${llms_tag}XXXXXXXXXX") || exit 1
trap 'rm -rf -- "$tmp_dir"' EXIT
built="$tmp_dir/llms-full.txt"
{
  echo "# secureconfig.ai: all guides in one file"
  echo
  echo "> Generated from https://github.com/jposluns/secureconfig (Apache-2.0; see LICENSE and NOTICE.md there)."
  echo "> Per-guide index: https://secureconfig.ai/llms.txt"
  echo "> Each file below starts with a line such as \`==> nginx.md\` between two lines of \`=\` characters."
  echo "> Every link to a guide or another repository file is an absolute URL in https://github.com/jposluns/secureconfig on the \`main\` branch, not a page on secureconfig.ai. If GitHub is unreachable, a guide's text is the section below that starts with its file name."
  for f in "${files[@]}"; do
    echo
    echo "======================================================================"
    echo "==> ${f}"
    echo "======================================================================"
    echo
    # Strip legacy front matter; retain each two-section guide whole, including JSON. Then
    # rewrite its relative links to absolute GitHub URLs, as described above.
    python3 tools/version_basis.py --no-advisory --bundle "$f" | python3 -c "$absolutize" "$f"
  done
} > "$built"

# The link check, on the built text before it replaces the committed file.
if ! links=$(python3 -c "$certify" "$built"); then
  printf '%s\n' "$links" >&2
  echo "scripts/build-llms-full.sh: the link check refused the built text; $out is unchanged" >&2
  exit 1
fi

# --check compares the built text with the committed file and stops here, so it never writes it.
if [ -n "$check" ]; then
  if cmp -s "$built" "$out"; then
    echo "$out matches a fresh build ($(wc -c < "$built") bytes, ${#files[@]} files, $links links into this repository)"
    exit 0
  fi
  echo "scripts/build-llms-full.sh --check: $out does not match a fresh build or cannot be read; run bash scripts/build-llms-full.sh and commit the result" >&2
  exit 1
fi
cat "$built" > "$out"

echo "wrote $out ($(wc -c < "$out") bytes, ${#files[@]} files, $links links into this repository)"
