#!/usr/bin/env python3
"""A guide's Verify probe must speak the scheme of the listener it is aimed at (OF:802).

A guide that configures a TLS-only listener and then probes it with http:// (or a plain
listener with https:// or openssl s_client) gives the reader a check that fails for the
wrong reason or, worse, passes against something other than what the guide configured.

LISTENERS are read from every fenced block of a top-level guide (the roster of
tools/check_guard_conventions.py, iter_md_files). Only a listener whose scheme the guide
states explicitly is recorded, as (port, scheme, line):
  nginx      `listen [ADDR:]PORT ... ;`     https when `ssl` is a parameter, else http
  HAProxy    `bind [ADDR]:PORT ...`         https when `ssl` is a word on the line, else http
  Puma       `bind "tcp://H:PORT"`          http; `ssl://H:PORT` is https
  Apache     `<VirtualHost ...:PORT>`       https when `SSLEngine on` is inside, else http
  lighttpd   `$SERVER["socket"] == "...:PORT" {`  https when `ssl.engine = "enable"` is
             inside the block, else http
  Caddy      a site address line `http://...[:PORT] {` or `https://...[:PORT] {`; a
             scheme-less Caddy address (automatic HTTPS) is not recorded
  RabbitMQ   `[management.][listeners.]tcp|ssl.port|default|N = [ADDR:]PORT`   tcp is
             http, ssl is https
  ClickHouse `<http_port>`, `<tcp_port>` (http); `<https_port>`, `<tcp_port_secure>` (https)
  Kafka-style `listeners=NAME://H:PORT,...`  only the names https, http, SSL (https) and
             PLAINTEXT (http); a custom name such as CLIENT:// is not recorded
  Vault      a `listener "tcp" {` block with `address = "...:PORT"`: http with
             `tls_disable = true`, https with `tls_cert_file`, else not recorded
  Neo4j      `server.http.listen_address=...:PORT` (http), `server.https...` (https)
  Grafana    one `protocol = http|https` with one `http_port = PORT` in the same fence
  Elasticsearch/OpenSearch  one `xpack.security.http.ssl.enabled` (or
             `plugins.security.ssl.http.enabled`) true|false with one `http.port` in the fence
  Kestrel    `ASPNETCORE_URLS` or `Kestrel__Endpoints__NAME__Url` items `http(s)://H:PORT`,
             and `ASPNETCORE_HTTP_PORTS` / `ASPNETCORE_HTTPS_PORTS` lists; the singular
             `ASPNETCORE_HTTPS_PORT` is a redirect target and is not read
  uvicorn/gunicorn  `--ssl-keyfile`, `--ssl-certfile`, `--certfile` or `--keyfile` with
             `--port PORT` or `--bind H:PORT` on the same command: https
Here https stands for TLS and http for plain, whatever the protocol over them. A listener
in any other form is not recorded, so a probe aimed at it is unpaired. A fence holding
`mode tcp` (HAProxy passthrough), `stream {` (nginx stream) or `ssl on;` (legacy nginx)
records none of its plain listeners, since TLS may pass through or be on server-wide.

PROBES are read only from fenced shell or console blocks in the guide's Verify sections, as
check_verify_marking.guide_context selects them (the shared parser helper; the pinned
markdown-it-py is required, as in tools/check_guard_conventions.py). Backslash continuations
are joined. From the guard tool's PROBE_CMDS roster only curl and wget carry a scheme; each
`http://` or `https://` operand after one of them on the logical line is a probe, at its
explicit port or 80/443. An operand whose port is not digits (`http://$1:$2/`) or that has a
userinfo part is not a probe. An operand starting `$NAME` or `${NAME}` is read with the URL
an earlier line of the same block assigned (`NAME=URL` or `export NAME=URL` alone on its
line; one URL per name). `openssl s_client -connect H:PORT` is an https-class probe unless
`-starttls` is given, which is ambiguous. The other roster commands (nc, socat, ssh and the
rest) carry no scheme and are not classified.

PAIRING is by port only, within one guide; the host is not compared.
  SCHEME-MISMATCH  every listener the guide records on that port has the other scheme:
                   an unambiguous pairing, and a failure
  note: ambiguous  the guide records both schemes on that port, or the probe is
                   s_client -starttls: printed as a note, never a failure
A probe on a port with no recorded listener is unpaired and only counted.
  note: insecure-http  a curl with -k or --insecure, a plain http:// operand and no -L or
                   --location: the flag has no effect, which suggests the scheme is wrong.
                   Printed as a note whether or not the port pairs, never a failure; wget
                   follows redirects by default, so --no-check-certificate is not read

WAIVER, in the style of the sibling gates: a shell comment
    # listener-scheme: allow <non-empty reason>
waives SCHEME-MISMATCH on its own physical line and on the next one (the probe it guards).
reason_present() judges the reason; an empty or blank reason grants nothing.

BASELINE: tools/listener_scheme_baseline.txt holds today's known mismatches, one per line as
    PATH<TAB>URL-OR-CONNECT-TARGET<TAB>REASON
A finding that matches an entry is reported as baselined and does not fail. An entry that
matches no finding fails the run (a stale entry must be removed), so the file can only
shrink as guides are fixed; adding an entry is a reviewed change to this file.

OUTPUT: findings print as `path:line: [SCHEME-MISMATCH] ...`, notes as `path:line: note: ...`;
then `GATE listener-scheme: PASS ...` (exit 0) or `GATE listener-scheme: FAIL ...` (exit 1).
--self-test prints `GATE listener-scheme-selftest: PASS/FAIL`. --min-probes N fails a run
that classified fewer than N probes, so a scope regression cannot pass vacuously.

LIMITS, disclosed: a listener configured outside a fence, through a shell variable, an
include, a generically named environment variable (APP_HTTPS_PORT) or a CLI flag other than
the uvicorn/gunicorn TLS flags is not recorded; ports are compared, hosts are not, so two
servers in one guide that share a port with different schemes read as ambiguous; a URL built
from variables other than one block-local NAME=URL assignment (curl "http://$H:$P/") is not
a probe here.
"""
import argparse
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _markdown import reason_present  # noqa: E402
from check_guard_conventions import (  # noqa: E402
    PROBE_CMDS, SHELL_INFOS, CONSOLE_INFOS, _blocks, iter_md_files, parser_unavailable)
from check_verify_marking import guide_context  # noqa: E402

GATE = "listener-scheme"
BASELINE = Path(__file__).with_name("listener_scheme_baseline.txt")
WAIVER_RE = re.compile(r"#\s*listener-scheme:\s*allow\s+(\S.*)$")
SCHEME_PROBES = frozenset(("curl", "wget")) & PROBE_CMDS
DEFAULT_PORT = {"http": 80, "https": 443}
SEPARATORS = (";", "&&", "||", "|", "&", "(", ")", "|&")

NGINX_LISTEN = re.compile(r"^\s*listen\s+(?:\[[^\]]*\]:|[A-Za-z0-9_.*-]+:)?(\d+)\b([^;]*);")
HAPROXY_BIND = re.compile(r"^\s*bind\s+(?:\[[^\]]*\]|[A-Za-z0-9_.*-]*)?:(\d+)\b(.*)$")
PUMA_BIND = re.compile(r"^\s*bind\s+[\"'](tcp|ssl)://[^\"':]*:(\d+)")
APACHE_VHOST = re.compile(r"^\s*<VirtualHost\s+[^>]*:(\d+)\s*>")
APACHE_END = re.compile(r"^\s*</VirtualHost>")
APACHE_SSL = re.compile(r"^\s*SSLEngine\s+on\b", re.I)
LIGHTTPD_SOCKET = re.compile(r'^\s*\$SERVER\["socket"\]\s*==\s*"[^"]*:(\d+)"\s*\{')
LIGHTTPD_SSL = re.compile(r'^\s*ssl\.engine\s*=\s*"enable"')
CADDY_SITE = re.compile(r"^(https?)://[^\s{,/:]*(?::(\d+))?[^\s{]*\s*(?:,.*)?\{\s*$")
RABBIT_PORT = re.compile(r"^\s*(?:management\.)?(?:listeners\.)?(tcp|ssl)\.(?:port|default|\d+)"
                         r"\s*=\s*(?:\S*:)?(\d+)\s*$")
CLICKHOUSE_PORT = re.compile(r"^\s*<(https?_port|tcp_port_secure|tcp_port)>(\d+)</\1>")
URL_LISTENERS = re.compile(r"^\s*listeners\s*=\s*(\S+)\s*$")
URL_LISTENER = re.compile(r"^(https?|SSL|PLAINTEXT)://[^,]*:(\d+)$")
VAULT_LISTENER = re.compile(r'^\s*listener\s+"tcp"\s*\{')
VAULT_ADDRESS = re.compile(r'^\s*address\s*=\s*"[^"]*:(\d+)"')
VAULT_TLS_OFF = re.compile(r'^\s*tls_disable\s*=\s*(?:true|"true"|1|"1")\s*(?:#.*)?$')
VAULT_TLS_ON = re.compile(r"^\s*tls_cert_file\s*=")
NEO4J_LISTEN = re.compile(r"^\s*server\.(https?)\.listen_address\s*=\s*\S*:(\d+)\s*$")
TLS_WORDS = {"https": "https", "ssl": "https", "SSL": "https", "tcp_port_secure": "https",
             "https_port": "https", "http": "http", "tcp": "http", "PLAINTEXT": "http",
             "http_port": "http", "tcp_port": "http"}
# The authority must end at /, ?, # or the word's end, so a port that is not digits ($PORT)
# or a userinfo part leaves the operand unclassified instead of defaulting it to 80 or 443.
URL_RE = re.compile(r"^(https?)://(\[[^\]]*\]|[^/:?#@]*)(?::(\d+))?(?=[/?#]|$)")
# Listeners stated outside the server forms above, each only where the scheme is explicit.
GRAFANA_PROTOCOL = re.compile(r'^\s*protocol\s*=\s*"?(https?)"?\s*(?:[#;].*)?$')
GRAFANA_PORT = re.compile(r'^\s*http_port\s*=\s*"?(\d+)"?\s*(?:[#;].*)?$')
ES_HTTP_SSL = re.compile(r"^\s*(?:xpack\.security\.http\.ssl\.enabled|"
                         r"plugins\.security\.ssl\.http\.enabled)\s*[:=]\s*\"?(true|false)\"?\s*$")
ES_HTTP_PORT = re.compile(r'^\s*http\.port\s*[:=]\s*"?(\d+)"?\s*$')
# Kestrel URLs and the ASPNETCORE_HTTP(S)_PORTS lists name the listener's scheme;
# ASPNETCORE_HTTPS_PORT (singular) is a redirect target, not a listener, and is not read.
ENV_URLS = re.compile(r"\b(?:ASPNETCORE_URLS|Kestrel__Endpoints__[A-Za-z0-9]+__Url)[\"']?\s*[=:]\s*"
                      r"[\"']?([^\"'\s]+)")
ENV_PORTS = re.compile(r"\bASPNETCORE_(HTTPS?)_PORTS[\"']?\s*[=:]\s*[\"']?([0-9;]+)")
ENV_URL_ITEM = re.compile(r"^(https?)://[^/;]*:(\d+)/?$")
CLI_TLS = re.compile(r"\s--(?:ssl-keyfile|ssl-certfile|certfile|keyfile)[=\s]")
CLI_PORT = re.compile(r"\s--(?:port[=\s](\d+)|bind[=\s]\S*:(\d+))\b")
# TLS passed through (HAProxy `mode tcp`, an nginx `stream {}` block) or turned on server-wide
# (legacy nginx `ssl on;`): a plain-looking listener in that fence is ambiguous.
PASSTHROUGH = re.compile(r"^\s*(?:mode\s+tcp\b|stream\s*\{|ssl\s+on\s*;)")
ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(https?://\S+)$")
VAR_REF = re.compile(r"^\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")


def listeners(text):
    """[(port, scheme, line)] for every listener the guide's fences state a scheme for."""
    found = []
    for _lang, start, body in _blocks(text):
        mark = len(found)
        # [port, line, tls] while inside an Apache, lighttpd or Vault block
        vhost = socket = vault = None
        for offset, line in enumerate(body):
            lineno = start + offset
            if vault is not None:
                m = VAULT_ADDRESS.match(line)
                if m:
                    vault[0] = int(m.group(1))
                if VAULT_TLS_OFF.match(line):
                    vault[2] = "http"
                elif VAULT_TLS_ON.match(line) and vault[2] is None:
                    vault[2] = "https"
                if line.startswith("}"):
                    if vault[0] is not None and vault[2] is not None:
                        found.append((vault[0], vault[2], vault[1]))
                    vault = None
                continue
            if vhost is not None:
                if APACHE_SSL.match(line):
                    vhost[2] = True
                if APACHE_END.match(line):
                    found.append((vhost[0], "https" if vhost[2] else "http", vhost[1]))
                    vhost = None
                continue
            if socket is not None:
                if LIGHTTPD_SSL.match(line):
                    socket[2] = True
                if line.strip() == "}":
                    found.append((socket[0], "https" if socket[2] else "http", socket[1]))
                    socket = None
                continue
            m = NGINX_LISTEN.match(line)
            if m:
                params = m.group(2).split()
                if "quic" not in params:
                    found.append((int(m.group(1)), "https" if "ssl" in params else "http",
                                  lineno))
                continue
            m = PUMA_BIND.match(line)
            if m:
                found.append((int(m.group(2)), "https" if m.group(1) == "ssl" else "http",
                              lineno))
                continue
            m = HAPROXY_BIND.match(line)
            if m:
                words = m.group(2).split("#", 1)[0].split()
                found.append((int(m.group(1)), "https" if "ssl" in words else "http", lineno))
                continue
            m = APACHE_VHOST.match(line)
            if m:
                vhost = [int(m.group(1)), lineno, False]
                continue
            m = LIGHTTPD_SOCKET.match(line)
            if m:
                socket = [int(m.group(1)), lineno, False]
                continue
            m = CADDY_SITE.match(line)
            if m:
                port = int(m.group(2)) if m.group(2) else DEFAULT_PORT[m.group(1)]
                found.append((port, m.group(1), lineno))
                continue
            if VAULT_LISTENER.match(line):
                vault = [None, lineno, None]
                continue
            for regex in (RABBIT_PORT, CLICKHOUSE_PORT, NEO4J_LISTEN):
                m = regex.match(line)
                if m:
                    found.append((int(m.group(2)), TLS_WORDS[m.group(1)], lineno))
                    break
            m = URL_LISTENERS.match(line)
            if m:
                # Only a listener named by its protocol states a scheme; a custom name
                # (CLIENT://) depends on a security-protocol map and is not recorded.
                for item in m.group(1).split(","):
                    u = URL_LISTENER.match(item)
                    if u:
                        found.append((int(u.group(2)), TLS_WORDS[u.group(1)], lineno))
        found.extend(_stated_elsewhere(start, body))
        if any(PASSTHROUGH.match(line) for line in body):
            found[mark:] = [item for item in found[mark:] if item[1] != "http"]
    return found


def _stated_elsewhere(start, body):
    """Listeners whose scheme a config key, a Kestrel environment variable or a server's TLS
    flags state: Grafana `protocol` with one `http_port`, Elasticsearch or OpenSearch HTTP
    TLS on or off with one `http.port`, and uvicorn or gunicorn TLS flags with `--port` or
    `--bind` on the same command."""
    found = []
    proto = [m.group(1) for line in body if (m := GRAFANA_PROTOCOL.match(line))]
    port = [(i, m.group(1)) for i, line in enumerate(body) if (m := GRAFANA_PORT.match(line))]
    if len(proto) == 1 and len(port) == 1:
        found.append((int(port[0][1]), proto[0], start + port[0][0]))
    ssl = [m.group(1) for line in body if (m := ES_HTTP_SSL.match(line))]
    port = [(i, m.group(1)) for i, line in enumerate(body) if (m := ES_HTTP_PORT.match(line))]
    if len(ssl) == 1 and len(port) == 1:
        found.append((int(port[0][1]), "https" if ssl[0] == "true" else "http",
                      start + port[0][0]))
    for offset, line in enumerate(body):
        for m in ENV_URLS.finditer(line):
            for item in m.group(1).split(";"):
                u = ENV_URL_ITEM.match(item)
                if u:
                    found.append((int(u.group(2)), u.group(1), start + offset))
        for m in ENV_PORTS.finditer(line):
            found.extend((int(p), m.group(1).lower(), start + offset)
                         for p in m.group(2).split(";") if p)
    for lineno, logical in _logical_lines(start, body):
        if CLI_TLS.search(logical):
            m = CLI_PORT.search(logical)
            if m:
                found.append((int(m.group(1) or m.group(2)), "https", lineno))
    return found


def _logical_lines(start, body):
    """(first physical line, joined text) with backslash continuations joined."""
    out, buf, first = [], [], None
    for offset, line in enumerate(body):
        if first is None:
            first = start + offset
        if line.endswith("\\"):
            buf.append(line[:-1])
            continue
        buf.append(line)
        out.append((first, " ".join(buf)))
        buf, first = [], None
    if buf:
        out.append((first, " ".join(buf)))
    return out


def _words(text):
    """Shell words with comments dropped; None when the line does not lex."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        return list(lexer)
    except ValueError:
        return None


def _substitutions(text):
    """The text and the body of every $(...) in it, at any depth (balanced parentheses;
    quotes are not tracked), so a curl inside "$(if curl ...)" is lexed as a command."""
    out, pending = [], [text]
    while pending:
        current = pending.pop(0)
        kept, last = [], 0
        i = current.find("$(")
        while i != -1:
            depth, j = 0, i + 1
            while j < len(current):
                depth += {"(": 1, ")": -1}.get(current[j], 0)
                if depth == 0:
                    break
                j += 1
            pending.append(current[i + 2:j])
            # The body is lexed on its own, so the outer text keeps a stand-in word.
            kept.append(current[last:i] + "SUBST")
            last = j + 1
            i = current.find("$(", last)
        out.append("".join(kept) + current[last:])
    return out


def probes(start, body):
    """[(line, scheme or 'ambiguous', port, target)] for the scheme-bearing probes."""
    out, values = [], {}
    for lineno, logical in _logical_lines(start, body):
        logical = re.sub(r"^\s*[$#]\s", "", logical)  # one console prompt
        for text in _substitutions(logical):
            out.extend(_probes_in(lineno, text, values))
        # A line that only assigns literal URLs (NAME=URL, or export NAME=URL) sets them for
        # the later lines of this block; a prefix assignment before a command does not. A
        # name given two different URLs in one block is not resolved.
        words = _words(logical) or []
        assigns = [ASSIGN.match(w) for w in (words[1:] if words[:1] == ["export"] else words)]
        if assigns and all(assigns):
            for m in assigns:
                name, url = m.groups()
                values[name] = url if values.get(name, url) == url else None
    return out


def _resolve(word, values):
    """word with a leading $NAME or ${NAME} replaced by the URL the block assigned to NAME."""
    m = VAR_REF.match(word)
    value = values.get(m.group(1) or m.group(2)) if m else None
    return value + word[m.end():] if value else word


def _probes_in(lineno, text, values=None):
    out = []
    words = _words(text)
    if words is not None:
        words = [_resolve(word, values or {}) for word in words]
        command = None
        for i, word in enumerate(words):
            if word in SEPARATORS:
                command = None
                continue
            base = os.path.basename(word)
            if base in SCHEME_PROBES:
                command = base
                continue
            if base == "openssl" and words[i + 1:i + 2] == ["s_client"]:
                command = "s_client"
                rest = words[i + 2:]
                target = next((rest[j + 1] for j, w in enumerate(rest[:-1])
                               if w == "-connect"), None)
                if target:
                    m = re.search(r":(\d+)$", target)
                    if m:
                        kind = "ambiguous" if "-starttls" in rest else "https"
                        out.append((lineno, kind, int(m.group(1)), "-connect " + target))
                continue
            if command in SCHEME_PROBES:
                m = URL_RE.match(word)
                if m:
                    port = int(m.group(3)) if m.group(3) else DEFAULT_PORT[m.group(1)]
                    out.append((lineno, m.group(1), port, m.group(0) + "/"))
    return out


def waived_lines(text):
    waived = set()
    for i, line in enumerate(text.splitlines(), 1):
        m = WAIVER_RE.search(line)
        if m and reason_present(m.group(1)):
            waived.update((i, i + 1))
    return waived


def scan(path, text, stats):
    """(findings, notes): findings are (path, line, target, message)."""
    found = listeners(text)
    by_port = {}
    for port, scheme, line in found:
        by_port.setdefault(port, {}).setdefault(scheme, line)
    stats["listeners"] += len(found)
    verify = guide_context(text, enrolled=True)[3]
    waived = waived_lines(text)
    findings, notes = [], []
    for lang, start, body in _blocks(text):
        if lang not in SHELL_INFOS and lang not in CONSOLE_INFOS:
            continue
        if start - 2 not in verify:
            continue
        for lineno, scheme, port, target in probes(start, body):
            stats["probes"] += 1
            schemes = by_port.get(port)
            if not schemes:
                stats["unpaired"] += 1
                continue
            if scheme == "ambiguous" or len(schemes) > 1:
                stats["ambiguous"] += 1
                declared = ", ".join(f"{s} (line {n})" for s, n in sorted(schemes.items()))
                notes.append((path, lineno, f"ambiguous: {target} on port {port}; the guide "
                              f"declares {declared or 'no listener'}"))
                continue
            (listener_scheme, listener_line), = schemes.items()
            if listener_scheme == scheme:
                stats["matched"] += 1
                continue
            if lineno in waived:
                stats["waived"] += 1
                continue
            findings.append((path, lineno, target,
                             f"{scheme} probe {target} on port {port}, but the listener on "
                             f"line {listener_line} is {listener_scheme}-only"))
        for lineno, target in insecure_http(start, body):
            stats["insecure"] += 1
            notes.append((path, lineno, f"insecure-http: {target} is plain http and redirects "
                          f"are not followed, so -k/--insecure has no effect; check the scheme"))
    return findings, notes


def insecure_http(start, body):
    """[(line, target)] for each curl that turns off certificate checks (-k, --insecure) yet
    has a plain http:// operand and does not follow redirects (-L, --location). wget is not
    read: it follows redirects by default, so --no-check-certificate can matter there."""
    out = []
    for lineno, logical in _logical_lines(start, body):
        logical = re.sub(r"^\s*[$#]\s", "", logical)  # one console prompt
        for text in _substitutions(logical):
            segment = []
            for word in (_words(text) or []) + [";"]:
                if word not in SEPARATORS:
                    segment.append(word)
                    continue
                out.extend((lineno, target) for target in _insecure_segment(segment))
                segment = []
    return out


def _insecure_segment(words):
    at = next((i for i, w in enumerate(words) if os.path.basename(w) == "curl"), None)
    if at is None:
        return []
    rest = words[at + 1:]
    short = "".join(w[1:] for w in rest if w.startswith("-") and not w.startswith("--"))
    if not ("--insecure" in rest or "k" in short):
        return []
    if "--location" in rest or "--location-trusted" in rest or "L" in short:
        return []
    return [m.group(0) + "/" for w in rest if (m := URL_RE.match(w)) and m.group(1) == "http"]


def load_baseline(path):
    entries = []
    if not path.exists():
        return entries
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not reason_present(parts[2]):
            raise ValueError(f"{path.name}:{n}: not PATH<TAB>TARGET<TAB>REASON")
        entries.append((parts[0], parts[1]))
    return entries


def run(roots, baseline_path, min_probes, out=sys.stdout):
    stats = dict(files=0, listeners=0, probes=0, matched=0, unpaired=0, waived=0, ambiguous=0,
                 insecure=0)
    findings, notes = [], []
    for path in iter_md_files(roots):
        text = Path(path).read_text(encoding="utf-8")
        stats["files"] += 1
        try:
            f, n = scan(os.path.relpath(path), text, stats)
        except ValueError as exc:
            cause = parser_unavailable(exc)
            if cause is None:
                raise
            print(f"{path}: parser unavailable: {cause}", file=out)
            print(f"GATE {GATE}: FAIL -- the pinned parser is unavailable; this is a host "
                  f"problem, not a code finding", file=out)
            return 1
        findings += f
        notes += n
    baseline = load_baseline(baseline_path)
    used, failing, baselined = set(), [], 0
    for item in sorted(findings):
        key = (item[0], item[2])
        if key in baseline:
            used.add(key)
            baselined += 1
            print(f"{item[0]}:{item[1]}: baselined: {item[3]}", file=out)
        else:
            failing.append(item)
    for path, line, _target, message in failing:
        print(f"{path}:{line}: [SCHEME-MISMATCH] {message}", file=out)
    stale = [e for e in baseline if e not in used]
    for path, target in stale:
        print(f"{baseline_path.name}: [STALE-BASELINE] {path} {target} matches no finding; "
              f"remove the entry", file=out)
    for path, line, message in sorted(notes):
        print(f"{path}:{line}: note: {message}", file=out)
    summary = (f"{stats['files']} file(s), {stats['listeners']} listener(s), "
               f"{stats['probes']} probe(s): {stats['matched']} matched, "
               f"{stats['unpaired']} unpaired, {stats['ambiguous']} ambiguous, "
               f"{stats['waived']} waived, {baselined} baselined, {len(failing)} mismatched; "
               f"{stats['insecure']} insecure-http note(s)")
    print(f"checked {summary}", file=out)
    if failing or stale:
        print(f"GATE {GATE}: FAIL -- {len(failing)} mismatch(es), {len(stale)} stale "
              f"baseline entr(ies)", file=out)
        return 1
    if stats["probes"] < min_probes:
        print(f"GATE {GATE}: FAIL -- {stats['probes']} probe(s) classified, fewer than "
              f"--min-probes {min_probes}", file=out)
        return 1
    print(f"GATE {GATE}: PASS -- {summary}", file=out)
    return 0


VERIFY_HEAD = "# T\n\n## Verify\n\n"
NGINX_TLS = "```nginx\nserver {\n    listen 443 ssl;\n    listen 80;\n}\n```\n\n"
SELF_TESTS = (
    # (name, guide text, baseline text, expected exit, required output fragments)
    ("matching schemes pass", NGINX_TLS + VERIFY_HEAD +
     '```bash\ncurl -q -g -sI "http://$1/"\ncurl -q -g -sI "https://$1/"\n```\n', "", 0,
     ("2 matched",)),
    ("http against a TLS-only port fails", "```nginx\nlisten 8443 ssl;\n```\n\n" + VERIFY_HEAD +
     '```bash\ncurl -q -g -sI "http://$1:8443/"\n```\n', "", 1,
     ("t.md:10: [SCHEME-MISMATCH] http probe http://$1:8443/",)),
    ("https against a plain port fails", "```haproxy\n    bind :8080\n```\n\n" + VERIFY_HEAD +
     "```sh\ncurl -q -g -s \\\n  https://h:8080/x\n```\n", "", 1,
     ("t.md:10: [SCHEME-MISMATCH] https probe https://h:8080/",)),
    ("s_client against a plain port fails", "```haproxy\nbind 127.0.0.1:8404\n```\n\n" +
     VERIFY_HEAD + "```bash\nopenssl s_client -connect h:8404 </dev/null\n```\n", "", 1,
     ("[SCHEME-MISMATCH] https probe -connect h:8404",)),
    ("s_client -starttls is a note", "```haproxy\nbind :25\n```\n\n" + VERIFY_HEAD +
     "```bash\nopenssl s_client -starttls smtp -connect h:25\n```\n", "", 0,
     ("note: ambiguous: -connect h:25",)),
    ("both schemes on one port is a note", "```nginx\nlisten 8080;\n```\n\n```haproxy\n"
     "bind :8080 ssl crt /x.pem\n```\n\n" + VERIFY_HEAD + "```bash\ncurl -q https://h:8080/\n```\n",
     "", 0, ("note: ambiguous: https://h:8080/",)),
    ("waiver with reason suppresses", NGINX_TLS + VERIFY_HEAD + "```bash\n"
     "# listener-scheme: allow the redirect listener is probed on purpose here\n"
     "curl -q http://h:443/\n```\n", "", 0, ("1 waived",)),
    ("waiver without reason grants nothing", NGINX_TLS + VERIFY_HEAD + "```bash\n"
     "# listener-scheme: allow  \ncurl -q http://h:443/\n```\n", "", 1, ("[SCHEME-MISMATCH]",)),
    ("probe outside Verify is not checked", NGINX_TLS + "## Setup\n\n```bash\n"
     "curl -q http://h:443/\n```\n", "", 0, ("0 probe(s)",)),
    ("comment and -w text are not probes", NGINX_TLS + VERIFY_HEAD + "```bash\n"
     "curl -q -w 'see https://h:80/' http://h/  # not http://h:443/\n```\n", "", 0,
     ("1 matched", "1 probe(s)")),
    ("a curl inside a quoted $(...) is a probe, once", NGINX_TLS + VERIFY_HEAD + "```bash\n"
     "set -- \"$1\" \"$(if curl -q -s \"http://$1:443/\"; then printf '\\n0'; fi)\"\n```\n", "", 1,
     ("1 probe(s)", "[SCHEME-MISMATCH] http probe http://$1:443/")),
    ("unpaired port is counted only", NGINX_TLS + VERIFY_HEAD +
     "```bash\nwget -q http://h:9999/\n```\n", "", 0, ("1 unpaired",)),
    ("Apache vhost with SSLEngine", "```apache\n<VirtualHost *:443>\n  SSLEngine on\n"
     "</VirtualHost>\n```\n\n" + VERIFY_HEAD + "```bash\ncurl -q http://h/ http://h:443/\n```\n",
     "", 1, ("[SCHEME-MISMATCH] http probe http://h:443/",)),
    ("lighttpd socket and Caddy address", '```lighttpd\n$SERVER["socket"] == ":8443" {\n'
     '  ssl.engine = "enable"\n}\n```\n\n```caddy\nhttp://app.example.com:8081 {\n}\n```\n\n' +
     VERIFY_HEAD + "```bash\ncurl -q https://h:8443/ https://h:8081/\n```\n", "", 1,
     ("[SCHEME-MISMATCH] https probe https://h:8081/", "1 matched")),
    ("Puma tcp bind is plain", '```ruby\nbind "tcp://127.0.0.1:3000"\n```\n\n' + VERIFY_HEAD +
     "```bash\ncurl -q https://127.0.0.1:3000/\n```\n", "", 1, ("[SCHEME-MISMATCH]",)),
    ("RabbitMQ and ClickHouse ports", "```ini\nlisteners.ssl.1 = REPLACE_WITH_IP:5671\n"
     "management.tcp.port = 15672\ntcp.keepalive = 1\n```\n\n```xml\n<https_port>8443</https_port>\n"
     "```\n\n" + VERIFY_HEAD + "```bash\nopenssl s_client -connect h:5671\n"
     "curl -q https://h:15672/ https://h:8443/ http://h:1/\n```\n", "", 1,
     ("[SCHEME-MISMATCH] https probe https://h:15672/", "2 matched", "1 unpaired")),
    ("Vault blocks and protocol-named listeners", '```hcl\nlistener "tcp" {\n'
     '  address = "10.0.0.1:8200"\n  tls_disable = true\n}\nlistener "tcp" {\n'
     '  address = "10.0.0.1:8201"\n}\n```\n\n```properties\n'
     "listeners=CLIENT://0.0.0.0:9093,https://10.0.0.2:8444\n```\n\n" + VERIFY_HEAD +
     "```bash\ncurl -q https://h:8200/ https://h:8201/ http://h:9093/ http://h:8444/\n```\n", "",
     1, ("[SCHEME-MISMATCH] https probe https://h:8200/", "[SCHEME-MISMATCH] http probe "
         "http://h:8444/", "2 unpaired")),
    ("Vault tls_cert_file is TLS", '```hcl\nlistener "tcp" {\n  address = "0.0.0.0:8200"\n'
     '  tls_cert_file = "/v/c.pem"\n}\n```\n\n' + VERIFY_HEAD +
     "```bash\ncurl -q http://h:8200/\n```\n", "", 1,
     ("[SCHEME-MISMATCH] http probe http://h:8200/",)),
    ("a variable port is not read as 80 or 443", NGINX_TLS + VERIFY_HEAD +
     '```bash\ncurl -q "http://$1:$2/" "https://$1:$3/" http://u@h/\n```\n', "", 0,
     ("0 probe(s)",)),
    ("config keys, Kestrel URLs and TLS flags state a scheme", "```ini\n[server]\n"
     "protocol = https\nhttp_port = 3000\n```\n\n```yaml\nhttp.port: 9200\n"
     "xpack.security.http.ssl.enabled: true\n```\n\n```bash\nuvicorn m:app --port 8001 "
     "--ssl-keyfile k.pem --ssl-certfile c.pem\nASPNETCORE_URLS='https://+:5001;http://+:5000' "
     "ASPNETCORE_HTTPS_PORT=443 dotnet run\n```\n\n" + VERIFY_HEAD + "```bash\ncurl -q "
     "http://h:3000/ http://h:9200/ http://h:8001/ http://h:5001/ https://h:5000/ "
     "http://h:443/\n```\n", "", 1, ("1 unpaired", "5 mismatched")),
    ("a URL held in a variable is a probe", "```nginx\nlisten 9443 ssl;\n```\n\n" + VERIFY_HEAD +
     '```bash\nexport BASE_URL=http://h:9443\ncurl -q "$BASE_URL/healthz" "${BASE_URL}/ready"\n'
     'U=http://h:9443 curl -q "$U/"\n```\n', "", 1, ("2 probe(s)", "2 mismatched")),
    ("TLS passthrough and ssl on are not plain listeners", "```haproxy\nfrontend k\n"
     "    mode tcp\n    bind :6443\n```\n\n```nginx\nserver {\n    listen 8843;\n    ssl on;\n"
     "}\n```\n\n" + VERIFY_HEAD + "```bash\ncurl -q https://h:6443/ https://h:8843/\n```\n", "", 0,
     ("2 unpaired",)),
    ("Neo4j, Kafka SSL/PLAINTEXT names and the quic skip", "```properties\n"
     "server.https.listen_address=:7473\nlisteners=SSL://h:9094,PLAINTEXT://h:9092\n```\n\n"
     "```nginx\nlisten 443 quic reuseport;\nlisten 443 ssl;\n```\n\n" + VERIFY_HEAD +
     "```bash\ncurl -q http://h:7473/ http://h:9094/ https://h:9092/ https://h/\n```\n", "", 1,
     ("1 matched", "0 ambiguous", "3 mismatched")),
    ("curl -k with an http:// operand is a note", NGINX_TLS + VERIFY_HEAD + "```bash\n"
     "curl -q -sk http://h:7001/\ncurl -q --insecure -L http://h/\nwget -q "
     "--no-check-certificate http://h:7002/\n```\n", "", 0,
     ("note: insecure-http: http://h:7001/", "1 insecure-http note(s)")),
    ("baselined finding passes", "```nginx\nlisten 8443 ssl;\n```\n\n" + VERIFY_HEAD +
     "```bash\ncurl -q http://h:8443/\n```\n", "t.md\thttp://h:8443/\tcontent PR pending\n", 0,
     ("t.md:10: baselined:",)),
    ("stale baseline entry fails", NGINX_TLS + VERIFY_HEAD + "```bash\ncurl -q https://h/\n```\n",
     "t.md\thttp://h:8443/\tfixed already\n", 1, ("[STALE-BASELINE]",)),
    ("baseline entry without reason is refused", NGINX_TLS,
     "t.md\thttp://h:8443/\t \n", "error", ()),
    ("min-probes floor", NGINX_TLS, "", 1, ("fewer than --min-probes 1",)),
)


def self_test():
    import io
    import tempfile
    failures = 0
    cwd = os.getcwd()
    for name, guide, baseline, want, fragments in SELF_TESTS:
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "t.md").write_text(guide, encoding="utf-8")
            Path(tmp, "b.txt").write_text(baseline, encoding="utf-8")
            os.chdir(tmp)
            try:
                floor = 1 if name == "min-probes floor" else 0
                got = run(["."], Path(tmp, "b.txt"), floor, out)
            except ValueError:
                got = "error"
            finally:
                os.chdir(cwd)
        text = out.getvalue()
        missing = [f for f in fragments if f not in text]
        if got != want or missing:
            failures += 1
            print(f"  FAIL  {name}: exit {got!r}, wanted {want!r}; missing {missing!r}")
            print("        " + text.replace("\n", "\n        "))
        else:
            print(f"  ok    {name}")
    print(f"GATE {GATE}-selftest: {'FAIL' if failures else 'PASS'} -- "
          f"{len(SELF_TESTS) - failures}/{len(SELF_TESTS)} case(s)")
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("roots", nargs="*", default=["."])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--min-probes", type=int, default=0)
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    return run(args.roots, BASELINE, args.min_probes)


if __name__ == "__main__":
    sys.exit(main())
