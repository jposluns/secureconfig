#!/usr/bin/env python3
"""Cases for check_exposure_index.py, run against throwaway repositories.

Every case builds a temporary tree (its own tools/, an exposure-index.md and guides) and runs the
real gate as a subprocess, so the gate's root resolution is exercised end to end. The fixture
index lists 80, 443, 9090, the narrow range 8000-8010 and a 101-port range 10000 to 10100 (the
widest range whose uncited mentions are reported as uncited rather than unmapped), all cited by
a.md, and a 102-port range 20000 to 20101 cited only by ray.md.

Detection: at least one case per port shape, each naming an unmapped port 7777 (or 7). A mutation
check (deleting each shape in turn) confirmed that every shape is needed by at least one case:
  D1 prose "port 7777"; D2 prose list tail "ports 80 and 7777"; D3 prose range end "ports 80 to
  7777"; D4 bold "port **7777**"; D5 single digit "port 7"; D6 host:port "0.0.0.0:7777"; D7 IPv6
  literal "https://[2001:db8::1]:7777"; D8 userinfo URL; D9 "TCP 7777"; D10 "7777/tcp";
  D11 "--http-port=7777" (a flag, caught by the key shape); D12 "-p 7777:9090" (host side); D13 "-p 9090:7777" (container side);
  D14 Compose "- 7777:9090"; D15 "listen 7777 ssl;"; D16 "EXPOSE 9090 7777" (not the first port);
  D17 "containerPort: 7777"; D18 "KEY_PORT=7777"; D19 an unmapped port inside a fenced code block;
  D20 a compact plural list "ports 80,7777"; D21 a backticked range after "port" in the clause;
  D22 a quoted "-p \"7777:9090\""; D23 "-p [::]:9090:7777"; D24 a Compose IPv6 "- \"[::]:9090:7777\"";
  D25 lowercase "tcp 7777"; D26 "7777/TCP"; D27 "bind 7777"; D28 "localhost:7777"; D29 a slash list
  "ports 80/7777"; D30 an en-dash range "ports 7000-7777" (written with an en dash); D31 an IPv4 bind
  host on a published mapping "-p 10.0.0.5:7777:9090"; D32 "bind *:7777"; D33 a backticked
  "TCP `7777`"; D34-D36 the "or", "through" and hyphen list separators; D37 "127.0.0.2:7777";
  D38-D39 a backticked range after a camel-case or `_port` identifier; D40-D41 capitalized "To" and
  "THROUGH" separators in a backticked range; D42-D45 a backticked pair: the host side in prose,
  the container side in a table cell with an IPv4 bind host and after a bracketed IPv6 bind host
  with `/udp`, and an equal two-digit pair `77:77`; D46 a pair in a span padded with one space
  on each side, which CommonMark strips; D47 a real span after an escaped backtick; D48-D49 a
  `Port` after an uppercase letter (`HTTPPort: 7777`, a backticked range after `HTTPPort`);
  D50 a lowercase Dockerfile "expose 9090 7777".
Precision: N1 "TCP 192.168.1.1"; N2 "TCP 7777.2"; N3 "--support=2026" and "--export 2024";
  N4 "transport: 2026" and "report: 2024"; N5 "- 10:30 UTC"; N6 "port 7,777" (an
  unmapped number, so only the thousands rule passes it); N7 versions,
  years and counts in prose; N8 a backticked range with no "port" in the clause; N9 "EXPOSE 999999"
  and N10 "EXPOSE 7777.2" (malformed tokens yield nothing); N11 "report" is not the word "port";
  N12 a decimal list item "7777.5"; N13 a dotted "1.7777/tcp" is not a port; N14 a backticked time
  `10:30`, N15 a ratio `70:30`, N16 a bare IPv6 literal and N17 a `file:line:column` reference in
  backticks are not pairs; N18 a single-backtick pair inside a double-backtick span is not one;
  N19 an escaped backtick opens no span; N20 a prose line opening with "Expose" and a bare number
  is not a Dockerfile instruction.
Mapping: M1 a mapped port passes; M2 a narrow range and M3 a 101-port range map for their cited
  guide; M4 a 102-port range maps only for its cited guide (ray.md passes, b.md fails as unmapped);
  M5 a cited link with an anchor still counts as cited; M6 a compact plural list of mapped ports;
  M7 an index range written with an en dash maps its ports.
Citation: C1 a mention of a listed port on no row that cites the guide fails as uncited; C2 the
  same pair allowlisted passes; C3 the same pair cited on its row passes; C4 an uncited mention in
  a 101-port range is uncited, not unmapped as in M4; C5 a port on two rows maps for the guides
  either row cites; C6 both sides of a backticked pair are checked per guide; C7 an allowlist entry
  for a pair its row now cites fails as redundant.
Allowlist: A1 an allowlisted pair passes; A2 a stale entry fails; A3 a redundant entry (the port is
  now mapped) fails as redundant.
Other: O1 meta files are not scanned; O2 a missing index table fails closed with exit 2; O3 a port
  above 65535 and O4 port 0 are not mentions.
Row shape: R1 a three-cell row fails; R2 an empty Default credential cell fails; R3 the old
  three-column header fails closed with exit 2; R4 an empty Port cell fails; R5 a three-cell
  separator row fails; R6 a blank-port three-cell row fails; R7 a row opening `||` (a blank Port
  cell) fails; R8 a separator with a fifth cell fails; R9 a Port cell with no number and R10 a
  second separator row mid-table fail; R11 a digit inside other text (`version9090`) is not a port
  and maps nothing; R12 a number above 65535 fails; R13 a header with an extra column fails
  closed; R14 a missing separator fails; R15 an indented row fails and later rows are still
  checked; R16 a version label is not a Port cell; R17 a descending range fails; R18 a row without
  a leading pipe fails and later rows are still checked; R19 an escaped pipe is content and the row
  maps; R20 a comment-only and R21 a zero-width credential cell count as empty; R22 prose directly
  under the table is a table row and fails; R23-R25 an entity (`&nbsp;`, `&NonBreakingSpace;`) or
  raw HTML in a cell fails; R26 an empty link is an empty cell; R27 a non-ASCII character in a
  cell fails; R28 a no-break-space line does not end the table; R29 a heading directly under the
  table is a malformed row; R30-R34 an empty link with a parenthesized target, escaped backticks,
  math, double-backtick code and an image each fail the cell grammar; R35 HTML-like text inside
  single-backtick code is content and the row maps; R36 a leading zero in a Port cell fails;
  R37-R38 a non-ASCII character inside code or link text fails; R39 a non-ASCII digit in a Port
  cell fails and maps nothing; R40 code that looks like a link target counts as text; R41-R43
  `$x$`, a parenthesized target and a backslash in code fail; R44 `>` is plain text; R45 a table
  inside an HTML comment and R46 inside a fence fail; R47 a repeated header fails; R48 a citation
  inside a code span is not a citation; R49-R52 `<`, a list item or blockquote directly above, or a
  fence marker above the header fails; R53 a link whose text is only spaces fails; R54 YAML front
  matter wrapping the table fails; R55 a math block opened above the table fails; R56 a citation
  whose link text is not its target's filename fails and maps nothing; R57 a non-citation link
  (an external URL) in the Documented in cell fails closed.
Source: S1 no inline case-insensitive group in the gate holds no letter, since such a flag scope
  changes nothing.
Stale citation: every fixture row's guide must name one of its ports, so run() appends one closing
  line naming a port of each fixture row present verbatim (COVER), after every earlier line. T1 a
  synthetic row citing a guide that names its port only as a release number fails as stale; T2
  "on 7777 by default" supports it; T3 a port only in a URL, a link target, a version or a decimal
  on a context-word line does not; T4 a cited file that is no guide fails; T5 a `stale-pending`
  line holds one citation and is not a forward allowlist entry; T6 an unneeded one fails; T7 it
  holds only the guide it names; T8 a port inside a row's range supports the row.
Corpus: K1 the 70 citations bundle 16 classed as reader limitations are supported in the
  checkout's own guides; K2 the three rows it classed as stale (2376 docker.md, 6432 and 9999
  postgresql.md), as they stood at PR #1490, fail against the checkout's guides. Both read the
  real guides, so a guide edit can move them; re-run the measurement before changing a pair.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
INDEX = ("# Exposure index\n\n| Port | May be | Default credential | Documented in |\n"
         "| --- | --- | --- | --- |\n"
         "| 80, 443 | Proxy | not stated | [a.md](a.md) |\n"
         "| 8000-8010 | A narrow range | not stated | [a.md](a.md) |\n"
         "| 9090 | Prometheus | No authentication by default | [a.md](a.md) |\n"
         "| 10000 to 10100 | A 101-port range | not stated | [a.md](a.md) |\n"
         "| 20000 to 20101 | A 102-port worker range | not stated | [ray.md](ray.md#ports) |\n")
# The stale-citation check fails a fixture row whose guide names none of its ports, so for each
# fixture row present verbatim run() appends a line naming one port the row maps for that guide.
COVER = {
    "| 80, 443 | Proxy | not stated | [a.md](a.md) |": ("a.md", 80),
    "| 8000-8010 | A narrow range | not stated | [a.md](a.md) |": ("a.md", 8000),
    "| 9090 | Prometheus | No authentication by default | [a.md](a.md) |": ("a.md", 9090),
    "| 9090 | Prometheus | No authentication by default | [a.md](a.md), [b.md](b.md) |": ("a.md", 9090),
    "| 10000 to 10100 | A 101-port range | not stated | [a.md](a.md) |": ("a.md", 10000),
    "| 20000 to 20101 | A 102-port worker range | not stated | [ray.md](ray.md#ports) |": ("ray.md", 20000),
}


def run(files, allow=None, index=INDEX):
    d = Path(tempfile.mkdtemp())
    try:
        (d / "tools").mkdir()
        for name in ("check_exposure_index.py", "_markdown.py", "_reason.py",
                     "_verify_sections.py"):
            shutil.copy(HERE / name, d / "tools" / name)
        if index is not None:
            (d / "exposure-index.md").write_text(index, encoding="utf-8")
        for name, body in files.items():
            (d / name).write_text(body, encoding="utf-8")
        cover = {}
        for row, (name, port) in COVER.items():
            if index is not None and row in index.split("\n"):
                cover.setdefault(name, []).append(f"port {port}")
        for name, ports in cover.items():  # a closing line, so no earlier line number moves
            body = (d / name).read_text(encoding="utf-8") if (d / name).exists() else ""
            body += ("" if not body or body.endswith("\n") else "\n")
            (d / name).write_text(body + "It also listens on " + ", ".join(ports) + ".\n",
                                  encoding="utf-8")
        if allow is not None:
            (d / "tools" / "exposure_index_allowlist.txt").write_text(allow, encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", "tools/check_exposure_index.py"],
                           cwd=d, capture_output=True, text=True)
        return r.returncode, r.stdout.strip()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def guide(body):
    return {"a.md": "# A\n\n" + body + "\n"}


DETECT = [
    ("D1", "It listens on port 7777.", 7777),
    ("D2", "It listens on ports 80 and 7777.", 7777),
    ("D3", "It uses ports 80 to 7777.", 7777),
    ("D4", "It listens on port **7777**.", 7777),
    ("D5", "It listens on port 7.", 7),
    ("D6", "Bound to 0.0.0.0:7777 by default.", 7777),
    ("D7", "Reach it at https://[2001:db8::1]:7777/ over IPv6.", 7777),
    ("D8", "Connect with postgres://app:pw@db.internal:7777/app today.", 7777),
    ("D9", "It serves TCP 7777 to clients.", 7777),
    ("D10", "Open 7777/tcp only on the private interface.", 7777),
    ("D11", "Start it with --http-port=7777 set (the key shape).", 7777),
    ("D12", "```sh\ndocker run -p 7777:9090 img\n```", 7777),
    ("D13", "```sh\ndocker run -p 9090:7777 img\n```", 7777),
    ("D14", "```yaml\nports:\n  - 7777:9090\n```", 7777),
    ("D15", "```nginx\nlisten 7777 ssl;\n```", 7777),
    ("D16", "```dockerfile\nEXPOSE 9090 7777\n```", 7777),
    ("D17", "```yaml\ncontainerPort: 7777\n```", 7777),
    ("D18", "```sh\nKEY_PORT=7777 ./serve\n```", 7777),
    ("D19", "```sh\nserve --bind 127.0.0.1:7777\n```", 7777),
    ("D20", "It listens on ports 80,7777.", 7777),
    ("D21", "The CLI uses its own distribution-port range, by default `7700` through `7777`.", 7777),
    ("D22", "```sh\ndocker run -p \"7777:9090\" img\n```", 7777),
    ("D23", "```sh\ndocker run -p [::]:9090:7777 img\n```", 7777),
    ("D24", "```yaml\nports:\n  - \"[::]:9090:7777\"\n```", 7777),
    ("D25", "Open it on tcp 7777 only.", 7777),
    ("D26", "Open 7777/TCP only on the private interface.", 7777),
    ("D27", "```haproxy\nbind 7777\n```", 7777),
    ("D28", "Browse to localhost:7777 to reach it.", 7777),
    ("D29", "It listens on ports 80/7777.", 7777),
    ("D30", "It listens on ports 7000\N{EN DASH}7777.", 7777),
    ("D31", "```sh\ndocker run -p 10.0.0.5:7777:9090 img\n```", 7777),
    ("D32", "```haproxy\nbind *:7777\n```", 7777),
    ("D33", "It serves TCP `7777` to clients.", 7777),
    ("D34", "It listens on ports 80 or 7777.", 7777),
    ("D35", "It listens on ports 80 through 7777.", 7777),
    ("D36", "It listens on ports 80-7777.", 7777),
    ("D37", "The listener binds 127.0.0.2:7777 locally.", 7777),
    ("D38", "The `listenPort` range is `7700` to `7777`.", 7777),
    ("D39", "The rtc_port range is `7700` to `7777`.", 7777),
    ("D40", "The port range is `7700` To `7777`.", 7777),
    ("D41", "The port range is `7700` THROUGH `7777`.", 7777),
    ("D42", "The Compose file publishes `7777:9090` on every interface.", 7777),
    ("D43", "| Svc | `127.0.0.1:9090:7777` | every interface |", 7777),
    ("D44", "It publishes `[::]:9090:7777/udp` by default.", 7777),
    ("D45", "It publishes `77:77` on every interface.", 77),
    ("D46", "It publishes ` 7777:9090 ` with padding inside the span.", 7777),
    ("D47", r"An escaped \`tick, then `7777:9090` as a real span.", 7777),
    ("D48", "```yaml\nHTTPPort: 7777\n```", 7777),
    ("D49", "The `HTTPPort` range is `7700` to `7777`.", 7777),
    ("D50", "```dockerfile\nexpose 9090 7777\n```", 7777),
]
PRECISE = [
    ("N1", "The gateway is TCP 192.168.1.1 on the LAN."),
    ("N2", "Protocol version TCP 7777.2 is not a port."),
    ("N3", "Pass --support=2026 and --export 2024 to the tool."),
    ("N4", "```yaml\ntransport: 2026\nreport: 2024\n```"),
    ("N5", "- 10:30 UTC stand-up"),
    ("N6", "It handles port 7,777 rows a day."),
    ("N7", "Version 3.12, released in 2026, handles 5000 requests."),
    ("N8", "See pages `10` to `20` of the manual."),
    ("N9", "```dockerfile\nEXPOSE 999999\n```"),
    ("N10", "```dockerfile\nEXPOSE 7777.2\n```"),
    ("N11", "The report covers years `2020` to `2026`."),
    ("N12", "It listens on ports 80,7777.5 in the release notes."),
    ("N13", "See section 1.7777/tcp of the spec."),
    ("N14", "The job runs at `10:30` each day."),
    ("N15", "Traffic splits `70:30` between the pools."),
    ("N16", "The ULA `fd00::7777:7778` is private."),
    ("N17", "The trace points at `server.py:7777:12`."),
    ("N18", "The literal is ``prefix `7777:9090` suffix`` in one span."),
    ("N19", r"An escaped \`7777:9090` opens no span."),
    ("N20", "Expose 7777 replicas behind the proxy."),
]


# K1: (Port cell, guide) for the 70 citations bundle 16 classed as reader limitations: each guide
# names the port in a form mentions() does not read ("RPC on 4647", "defaults to `4369`").
REAL_SUPPORTED = [
    ("22", "forgejo.md"), ("80, 443", "workflow-orchestrators.md"), ("1025, 8025", "llm-observability.md"),
    ("1880", "devops-uis.md"), ("2112", "vector-databases.md"), ("2222", "forgejo.md"),
    ("3128", "server-admin-panels.md"), ("3306", "cloud-firewalls.md"), ("4369", "rabbitmq.md"),
    ("4442, 4443", "headless-browser-services.md"), ("4647", "nomad-consul.md"),
    ("5432", "cloud-firewalls.md"), ("5432", "vector-databases.md"),
    ("5553, 5556, 5557, 5559", "headless-browser-services.md"), ("5766", "realtime-voice-infra.md"),
    ("5778, 5779", "observability-components.md"), ("5900, 7900", "headless-browser-services.md"),
    ("6060", "vector-databases.md"), ("6379", "cloud-firewalls.md"), ("6379", "llm-observability.md"),
    ("6443", "kubernetes.md"), ("7860", "gradio.md"), ("7882/UDP", "realtime-voice-infra.md"),
    ("7947", "vector-databases.md"), ("8001, 8002", "model-servers.md"), ("8006", "server-admin-panels.md"),
    ("8088", "bi-dashboards.md"), ("8093", "self-hosted-ci-runners.md"), ("8300", "nomad-consul.md"),
    ("8300", "vector-databases.md"), ("8301", "nomad-consul.md"), ("8301", "vector-databases.md"),
    ("8301/UDP", "nomad-consul.md"), ("8302", "nomad-consul.md"), ("8302/UDP", "nomad-consul.md"),
    ("8400, 8401", "time-series-metrics-stores.md"), ("8480", "time-series-metrics-stores.md"),
    ("8481", "time-series-metrics-stores.md"), ("8482", "time-series-metrics-stores.md"),
    ("8503", "nomad-consul.md"), ("8812", "time-series-metrics-stores.md"), ("8888", "jupyter.md"),
    ("8888", "observability-components.md"), ("9000", "model-servers.md"), ("9001", "llm-observability.md"),
    ("9003", "time-series-metrics-stores.md"), ("9004, 9005, 9010", "clickhouse.md"),
    ("9009", "clickhouse.md"), ("9009", "time-series-metrics-stores.md"), ("9090", "llm-observability.md"),
    ("9096", "observability-components.md"), ("9411", "observability-components.md"),
    ("9641", "realtime-voice-infra.md"), ("9883", "mosquitto.md"), ("10001", "ray.md"),
    ("10255", "kubernetes.md"), ("10256", "kubernetes.md"), ("10257, 10259", "kubernetes.md"),
    ("13133", "observability-components.md"), ("14250, 14268", "observability-components.md"),
    ("19529", "vector-databases.md"), ("21123, 21124, 22125, 22222", "vector-databases.md"),
    ("25672", "rabbitmq.md"), ("27017", "cloud-firewalls.md"), ("27777, 27778", "observability-components.md"),
    ("30000 to 32767", "kubernetes.md"), ("33060", "mysql.md"), ("50000 to 60000/UDP", "realtime-voice-infra.md"),
    ("55679", "llm-observability.md"), ("57800", "self-hosted-idp.md"),
]
# K2: the three rows bundle 16 classed as stale, verbatim from exposure-index.md at PR #1490.
STALE_ROWS = (
    "| 2376 | Docker API over TLS. The port is a convention, not proof of client-certificate authentication: `--tls` and `--tlsverify` are different settings | No client-certificate check without `--tlsverify` | [devops-uis.md](devops-uis.md), [docker.md](docker.md) |\n"
    "| 6432 | PgBouncer, whose client-side TLS is disabled by default | Default `auth_type` is `md5`; `pgbouncer` user passwordless over the Unix socket for a client running as the pooler's Unix UID | [connection-poolers.md](connection-poolers.md), [postgresql.md](postgresql.md) |\n"
    "| 9999 | Pgpool-II | `enable_pool_hba` off by default: Pgpool authenticates nobody itself | [connection-poolers.md](connection-poolers.md), [postgresql.md](postgresql.md) |\n")


def main() -> int:
    failures = []

    def check(desc, cond):
        if not cond:
            failures.append(desc)

    for cid, body, port in DETECT:
        rc, out = run(guide(body))
        check(f"{cid}: detects unmapped port {port} in {body!r} (rc={rc}, out={out!r})",
              rc == 1 and f"names port {port}," in out)

    for cid, body in PRECISE:
        rc, out = run(guide(body))
        check(f"{cid}: {body!r} is not a port mention (rc={rc}, out={out!r})",
              rc == 0 and "PASS" in out)

    rc, out = run(guide("It listens on port 9090 and port 443."))
    check(f"M1: mapped ports pass (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("The API uses port 8005."))
    check(f"M2: a narrow range maps for its cited guide (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("The worker uses port 10100."))
    check(f"M3: a 101-port range maps for its cited guide (rc={rc}, out={out!r})", rc == 0)
    rc, out = run({"ray.md": "# Ray\n\nWorkers use port 20101.\n",
                   "b.md": "# B\n\nThe proxy uses port 20101.\n"})
    check(f"M4: a 102-port range maps only for its cited guide (rc={rc}, out={out!r})",
          rc == 1 and "b.md:3 names port 20101" in out and "ray.md" not in out
          and "does not map" in out and "lists on no row" not in out)
    rc, out = run({"ray.md": "# Ray\n\nWorkers use port 20050.\n"})
    check(f"M5: a cited link with an anchor counts as cited (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("It listens on ports 80,443 by default."))
    check(f"M6: a compact plural list of mapped ports passes (rc={rc}, out={out!r})", rc == 0)
    rc, out = run({"b.md": "# B\n\nThe API uses port 30005.\n"},
                  index=INDEX + "| 30000\N{EN DASH}30010 | An en-dash range | not stated | [b.md](b.md) |\n")
    check(f"M7: an en-dash index range maps its ports (rc={rc}, out={out!r})", rc == 0)

    rc, out = run(guide("It connects out to port 7777."), allow="a.md 7777  # outbound\n")
    check(f"A1: an allowlisted pair passes (rc={rc}, out={out!r})", rc == 0 and "1 allowlisted" in out)
    rc, out = run(guide("It listens on port 9090."), allow="a.md 7777  # outbound\n")
    check(f"A2: a stale entry fails (rc={rc}, out={out!r})",
          rc == 1 and "stale allowlist entry `a.md 7777`" in out)
    rc, out = run(guide("It listens on port 9090."), allow="a.md 9090  # example\n")
    check(f"A3: a redundant entry fails as redundant (rc={rc}, out={out!r})",
          rc == 1 and "redundant allowlist entry `a.md 9090`" in out)

    b9090 = {"b.md": "# B\n\nThe API uses port 9090.\n"}
    cites_b = INDEX.replace("| No authentication by default | [a.md](a.md) |",
                            "| No authentication by default | [a.md](a.md), [b.md](b.md) |", 1)
    rc, out = run(b9090)
    check(f"C1: an uncited mention of a listed port fails as uncited (rc={rc}, out={out!r})",
          rc == 1 and "b.md:3 names port 9090, which exposure-index.md lists on no row that cites b.md"
          in out and "1 uncited guide/port pair(s)" in out)
    rc, out = run(b9090, allow="b.md 9090  # illustrative\n")
    check(f"C2: the same uncited pair allowlisted passes (rc={rc}, out={out!r})",
          rc == 0 and "1 allowlisted" in out)
    rc, out = run(b9090, index=cites_b)
    check(f"C3: the same pair cited on its row passes (rc={rc}, out={out!r})", rc == 0)
    rc, out = run({"b.md": "# B\n\nThe worker uses port 10100.\n"})
    check(f"C4: an uncited mention in a 101-port range is uncited, not unmapped (rc={rc}, out={out!r})",
          rc == 1 and "b.md:3 names port 10100, which exposure-index.md lists on no row that cites b.md"
          in out and "does not map" not in out)
    rc, out = run(b9090, index=INDEX + "| 9090, 9091 | Another | not stated | [b.md](b.md) |\n")
    check(f"C5: a port on two rows maps for the guides either row cites (rc={rc}, out={out!r})", rc == 0)
    rc, out = run({"b.md": "# B\n\nIt publishes `8005:9090` on every interface.\n"})
    check(f"C6: both sides of a backticked pair are checked per guide (rc={rc}, out={out!r})",
          rc == 1 and "names port 8005, which" in out and "names port 9090, which" in out
          and "2 uncited guide/port pair(s)" in out)
    rc, out = run(b9090, allow="b.md 9090  # illustrative\n", index=cites_b)
    check(f"C7: an allowlist entry for a pair its row now cites is redundant (rc={rc}, out={out!r})",
          rc == 1 and "redundant allowlist entry `b.md 9090`" in out)

    rc, out = run({"CONTRIBUTING.md": "# Contributing\n\nUse port 7777 in examples.\n",
                   "a.md": "# A\n\nport 9090\n"})
    check(f"O1: meta files are not scanned (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("port 9090"), index="# No table here\n")
    check(f"O2: a missing index table fails closed (rc={rc}, out={out!r})", rc == 2)
    rc, out = run(guide("It listens on port 99999."))
    check(f"O3: a number above 65535 is not a port (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("It listens on port 0 until configured."))
    check(f"O4: port 0 is not a port mention (rc={rc}, out={out!r})", rc == 0)

    rc, out = run(guide("port 9090"), index=INDEX + "| 7777 | Three cells | [a.md](a.md) |\n")
    check(f"R1: a row without the Default credential cell fails (rc={rc}, out={out!r})",
          rc == 1 and "row `7777` has 3 cells" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "| 7777 | Empty cell |  | [a.md](a.md) |\n")
    check(f"R2: an empty Default credential cell fails (rc={rc}, out={out!r})",
          rc == 1 and "row `7777` has an empty Default credential cell" in out)
    rc, out = run(guide("port 9090"), index=INDEX.replace("| Default credential ", "", 1))
    check(f"R3: the old three-column header fails closed (rc={rc}, out={out!r})", rc == 2)
    rc, out = run(guide("port 9090"), index=INDEX + "|  | Blank port | not stated | [a.md](a.md) |\n")
    check(f"R4: an empty Port cell fails (rc={rc}, out={out!r})",
          rc == 1 and "has an empty Port cell" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX.replace("| --- | --- | --- | --- |", "| --- | --- | --- |", 1))
    check(f"R5: a three-cell separator row fails (rc={rc}, out={out!r})",
          rc == 1 and "is not a 4-cell separator row" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "|  | Three cells | [a.md](a.md) |\n")
    check(f"R6: a blank-port three-cell row fails (rc={rc}, out={out!r})",
          rc == 1 and "has an empty Port cell" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "|| 7777 | not stated | [a.md](a.md) | x |\n")
    check(f"R7: a row opening with two pipes has a blank Port cell (rc={rc}, out={out!r})",
          rc == 1 and "has an empty Port cell" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX.replace("| --- | --- | --- | --- |", "| --- | --- | --- | --- ||", 1))
    check(f"R8: a separator row with a fifth cell fails (rc={rc}, out={out!r})",
          rc == 1 and "is not a 4-cell separator row" in out)
    bad_port = "has a Port cell that is not a list of ports or ranges"
    rc, out = run(guide("port 9090"), index=INDEX + "| TBD | Unknown | not stated | [a.md](a.md) |\n")
    check(f"R9: a Port cell with no number fails (rc={rc}, out={out!r})",
          rc == 1 and bad_port in out)
    rc, out = run(guide("port 9090"), index=INDEX + "| --- | --- | --- | --- |\n")
    check(f"R10: a second separator row mid-table fails (rc={rc}, out={out!r})",
          rc == 1 and "row `---` has" in out)
    rc, out = run(guide("port 9090"), index=INDEX.replace("| 9090 |", "| version9090 |", 1))
    check(f"R11: a digit inside other text is not a port, and maps nothing (rc={rc}, out={out!r})",
          rc == 1 and bad_port in out and "names port 9090" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "| 99999 | Too high | not stated | [a.md](a.md) |\n")
    check(f"R12: a number above 65535 in the Port cell fails (rc={rc}, out={out!r})",
          rc == 1 and bad_port in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX.replace("| Documented in |", "| Documented in | EXTRA |", 1))
    check(f"R13: a header with an extra column fails closed (rc={rc}, out={out!r})",
          rc == 2)
    rc, out = run(guide("port 9090"), index=INDEX.replace("| --- | --- | --- | --- |\n", "", 1))
    check(f"R14: a header with no separator row fails (rc={rc}, out={out!r})",
          rc == 1 and "is not a 4-cell separator row" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + " | 7777 | Indented |  | [a.md](a.md) |\n| 7778 | Three | [a.md](a.md) |\n")
    check(f"R15: an indented row fails, and rows after it are still checked (rc={rc}, out={out!r})",
          rc == 1 and "is indented" in out and "row `7778`" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "| v2 | x | not stated | [a.md](a.md) |\n")
    check(f"R16: a version label is not a Port cell (rc={rc}, out={out!r})", rc == 1 and bad_port in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "| 9400 to 9300 | Descending | not stated | [a.md](a.md) |\n")
    check(f"R17: a descending range fails (rc={rc}, out={out!r})", rc == 1 and bad_port in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "60001 | No leading pipe | not stated | [a.md](a.md) |\n"
                  "| 60002 | Bad row |  | [a.md](a.md) |\n")
    check(f"R18: a row without a leading pipe fails, and rows after it are checked (rc={rc}, out={out!r})",
          rc == 1 and "does not start with" in out
          and "row `60002` has an empty Default credential cell" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index=INDEX + "| 7777 | A \\| B | not stated | [a.md](a.md) |\n")
    check(f"R19: an escaped pipe is cell content, and the row maps (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("port 9090"), index=INDEX + "| 7777 | Hidden | <!-- --> | [a.md](a.md) |\n")
    check(f"R20: a comment-only credential cell fails (rc={rc}, out={out!r})",
          rc == 1 and "outside the table's cell grammar" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "| 7777 | Hidden | \N{ZERO WIDTH SPACE} | [a.md](a.md) |\n")
    check(f"R21: a zero-width credential cell fails (rc={rc}, out={out!r})",
          rc == 1 and "outside printable ASCII" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "See the guides for more.\n")
    check(f"R22: prose directly under the table is a table row and fails (rc={rc}, out={out!r})",
          rc == 1 and "does not start with" in out)
    entity = "outside the table's cell grammar"
    for cid, cell in (("R23", "&nbsp;"), ("R24", "&NonBreakingSpace;"), ("R25", "<span></span>")):
        rc, out = run(guide("port 9090"), index=INDEX + f"| 7777 | Svc | {cell} | [a.md](a.md) |\n")
        check(f"{cid}: {cell!r} in a cell fails (rc={rc}, out={out!r})", rc == 1 and entity in out)
    rc, out = run(guide("port 9090"), index=INDEX + "| 7777 | Svc | not stated | [](a.md) |\n")
    check(f"R26: an empty link fails (rc={rc}, out={out!r})",
          rc == 1 and "outside the table's cell grammar" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "| 7777 | Svc | not\N{ZERO WIDTH SPACE} stated | [a.md](a.md) |\n")
    check(f"R27: a non-ASCII character in a cell fails (rc={rc}, out={out!r})",
          rc == 1 and "outside printable ASCII" in out)
    rc, out = run(guide("port 9090"),
                  index=INDEX + "\N{NO-BREAK SPACE}\n| 99999 | Bad port | not stated | [a.md](a.md) |\n")
    check(f"R28: a no-break-space line does not end the table (rc={rc}, out={out!r})",
          rc == 1 and "is indented" in out and bad_port in out)
    rc, out = run(guide("port 9090"), index=INDEX + "## Heading\n")
    check(f"R29: a heading directly under the table is a malformed row (rc={rc}, out={out!r})",
          rc == 1 and "does not start with" in out)
    for cid, cell in (("R30", "[](a(b).md)"), ("R31", "[](\\`)&nbsp;[](\\`)"), ("R32", "$\\phantom{x}$"),
                      ("R33", "``a < b``"), ("R34", "![x](a.md)")):
        rc, out = run(guide("port 9090"), index=INDEX + f"| 7777 | Svc | {cell} | [a.md](a.md) |\n")
        check(f"{cid}: {cell!r} in a cell fails (rc={rc}, out={out!r})", rc == 1 and "outside the table's cell grammar" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index=INDEX + "| 7777 | Svc | `<none>` and `a&amp;b` | [a.md](a.md) |\n")
    check(f"R35: HTML-like text inside single-backtick code is content, and maps (rc={rc}, out={out!r})",
          rc == 0)
    rc, out = run(guide("port 9090"), index=INDEX + "| 00443 | Zero | not stated | [a.md](a.md) |\n")
    check(f"R36: a leading zero in the Port cell fails (rc={rc}, out={out!r})", rc == 1 and bad_port in out)
    ascii_msg = "outside printable ASCII"
    for cid, cell in (("R37", "`a\N{ESCAPE}`"), ("R38", "[a\N{ZERO WIDTH SPACE}](a.md)")):
        rc, out = run(guide("port 9090"), index=INDEX + f"| 7777 | Svc | {cell} | [a.md](a.md) |\n")
        check(f"{cid}: a non-ASCII character inside code or link text fails (rc={rc}, out={out!r})",
              rc == 1 and ascii_msg in out)
    rc, out = run(guide("It listens on port 81."),
                  index=INDEX + "| 8\N{ARABIC-INDIC DIGIT ONE} | Svc | not stated | [a.md](a.md) |\n")
    check(f"R39: a non-ASCII digit in the Port cell fails and maps nothing (rc={rc}, out={out!r})",
          rc == 1 and "names port 81" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index=INDEX + "| 7777 | Svc | `](password)` | [a.md](a.md) |\n")
    check(f"R40: code that looks like a link target still counts as text (rc={rc}, out={out!r})", rc == 0)
    for cid, cell in (("R41", "$x$"), ("R42", "[a](b(c))"), ("R43", "`a\\b`")):
        rc, out = run(guide("port 9090"), index=INDEX + f"| 7777 | Svc | {cell} | [a.md](a.md) |\n")
        check(f"{cid}: {cell!r} fails the cell grammar (rc={rc}, out={out!r})",
              rc == 1 and "outside the table's cell grammar" in out)
    rc, out = run(guide("It listens on port 7777."), index=INDEX + "| 7777 | A > B | not stated | [a.md](a.md) |\n")
    check(f"R44: `>` is plain text (rc={rc}, out={out!r})", rc == 0)
    rc, out = run(guide("It listens on port 7777."), index="<!--\n" + INDEX + "| 7777 | Svc | not stated | [a.md](a.md) |\n\n-->\n")
    check(f"R45: a table inside an HTML comment fails (rc={rc}, out={out!r})",
          rc == 1 and "puts `<` above the table" in out)
    rc, out = run(guide("It listens on port 7777."), index="```\n" + INDEX + "| 7777 | Svc | not stated | [a.md](a.md) |\n```\n")
    check(f"R46: a table inside a fenced block fails (rc={rc}, out={out!r})",
          rc == 1 and "puts a code-fence marker above the table" in out)
    rc, out = run(guide("port 9090"), index=INDEX + "\n" + INDEX)
    check(f"R47: a second copy of the header fails (rc={rc}, out={out!r})",
          rc == 1 and "repeats the table header" in out)
    rc, out = run({"ray.md": "# Ray\n\nWorkers use port 20050.\n", "b.md": "# B\n\nThe proxy uses port 20050.\n"},
                  index=INDEX.replace("[ray.md](ray.md#ports)", "[ray.md](ray.md#ports) `[b.md](b.md)`", 1))
    check(f"R48: a citation inside a code span is not a citation (rc={rc}, out={out!r})",
          rc == 1 and "b.md:3 names port 20050" in out)
    row7 = "| 7777 | Svc | not stated | [a.md](a.md) |\n"
    for cid, above, msg in (("R49", "- <!--\n\n", "puts `<` above the table"),
                            ("R50", "- note above the table\n", "must have a blank line directly above it"),
                            ("R51", "> note above the table\n", "must have a blank line directly above it"),
                            ("R52", "- example\n  ```\n  x\n```\n\n", "puts a code-fence marker above the table")):
        rc, out = run(guide("It listens on port 7777."), index=above + INDEX.split("\n\n", 1)[1] + row7)
        check(f"{cid}: {above!r} above the header fails (rc={rc}, out={out!r})", rc == 1 and msg in out)
    rc, out = run({"ray.md": "# Ray\n\nWorkers use port 20050.\n", "b.md": "# B\n\nThe proxy uses port 20050.\n"},
                  index=INDEX.replace("[ray.md](ray.md#ports)", "[ray.md](ray.md#ports)[ ](b.md)", 1))
    check(f"R53: a link whose text is only spaces fails (rc={rc}, out={out!r})",
          rc == 1 and "outside the table's cell grammar" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index="---\ntitle: x\n\n" + INDEX.split("\n\n", 1)[1] + row7 + "\n---\n\nText.\n")
    check(f"R54: YAML front matter wrapping the table fails (rc={rc}, out={out!r})",
          rc == 1 and "must open the page with a `# ` heading" in out)
    rc, out = run(guide("It listens on port 7777."), index="# X\n\n$$\n\n" + INDEX.split("\n\n", 1)[1] + row7)
    check(f"R55: a math block opened above the table fails (rc={rc}, out={out!r})",
          rc == 1 and "puts `$` above the table" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index=INDEX + "| 7777 | Svc | not stated | [b.md](a.md) |\n")
    check(f"R56: a citation whose text is not its target's filename fails and maps nothing (rc={rc}, out={out!r})",
          rc == 1 and "whose link text is not its target's filename `a.md`" in out
          and "names port 7777" in out)
    rc, out = run(guide("It listens on port 7777."),
                  index=INDEX + "| 7777 | Svc | not stated | [a.md](a.md), [docs](https://example.com/x) |\n")
    check(f"R57: a non-citation link in the Documented in cell fails closed (rc={rc}, out={out!r})",
          rc == 1 and "whose target is not a guide's bare filename" in out)

    src = (HERE / "check_exposure_index.py").read_text(encoding="utf-8")
    dead = re.findall(r"\(\?i:([^()A-Za-z]*)\)", src)
    check(f"S1: no inline case-insensitive group without a letter in the gate (found {dead!r})", not dead)

    release = {"b.md": "# B\n\nRelease 7777 shipped in May.\n"}
    row_b = "| 7777 | Svc | not stated | [b.md](b.md) |\n"
    rc, out = run(release, index=INDEX + row_b)
    check(f"T1: a citation of a guide naming none of its row's ports fails as stale (rc={rc}, out={out!r})",
          rc == 1 and "exposure-index.md:10 row `7777` cites b.md, which no longer mentions any of the "
          "row's ports" in out and "1 stale citation(s)" in out)
    rc, out = run({"b.md": "# B\n\nIt answers on 7777 by default.\n"}, index=INDEX + row_b)
    check(f"T2: a port on a line with a port-context word supports the citation (rc={rc}, out={out!r})",
          rc == 0 and "PASS" in out)
    rc, out = run({"b.md": "# B\n\nThe server notes: https://h.example/r/7777, [notes](x/7777.md), "
                           "v7777.1 and 7777.2.\n"}, index=INDEX + row_b)
    check(f"T3: a URL, link target, version or decimal is no support (rc={rc}, out={out!r})",
          rc == 1 and "cites b.md, which no longer mentions" in out)
    rc, out = run({}, index=INDEX + "| 7777 | Svc | not stated | [c.md](c.md) |\n")
    check(f"T4: a cited file that is not a guide fails as stale (rc={rc}, out={out!r})",
          rc == 1 and "cites c.md, which is not a guide this gate reads" in out)
    held = "stale-pending 7777 b.md  # pending a decision by Maintainer Prime\n"
    rc, out = run(release, index=INDEX + row_b, allow=held)
    check(f"T5: a stale-pending line holds its citation and is no forward entry (rc={rc}, out={out!r})",
          rc == 0 and "(0 allowlisted, 1 citation(s) held pending a decision by Maintainer Prime)"
          in out)
    rc, out = run({}, allow=held)
    check(f"T6: a stale-pending line no row needs fails (rc={rc}, out={out!r})",
          rc == 1 and "unneeded stale-pending entry `7777 b.md`" in out
          and "1 allowlist entr(y/ies) no longer needed" in out)
    rc, out = run({**release, "c.md": "# C\n\nRelease 7777 shipped in June.\n"},
                  index=INDEX + "| 7777 | Svc | not stated | [b.md](b.md), [c.md](c.md) |\n", allow=held)
    check(f"T7: a stale-pending line holds only the guide it names (rc={rc}, out={out!r})",
          rc == 1 and "cites c.md, which no longer mentions" in out and "cites b.md" not in out
          and "1 stale citation(s)" in out)
    rc, out = run({"b.md": "# B\n\nIt listens on port 7050.\n"},
                  index=INDEX + "| 7000 to 7100 | Svc | not stated | [b.md](b.md) |\n")
    check(f"T8: a port inside a row's range supports the row (rc={rc}, out={out!r})", rc == 0)

    sys.path.insert(0, str(HERE))
    import check_exposure_index as gate  # noqa: E402  the checkout's own gate, on its own guides
    repo = HERE.parent
    unsupported = [(cell, name) for cell, name in REAL_SUPPORTED
                   if not gate.row_ports(cell) & gate.supported_ports(repo / name)]
    check(f"K1: the 70 reader-limitation citations are supported (unsupported: {unsupported!r})",
          len(REAL_SUPPORTED) == 70 and not unsupported)
    real = {n: (repo / n).read_text(encoding="utf-8")
            for n in ("docker.md", "postgresql.md", "devops-uis.md", "connection-poolers.md")}
    rc, out = run(real, index=INDEX + STALE_ROWS)
    check(f"K2: the three rows classed as stale fail as stale, and only those (rc={rc}, out={out[-600:]!r})",
          rc == 1 and "row `2376` cites docker.md, which no longer mentions" in out
          and "row `6432` cites postgresql.md, which no longer mentions" in out
          and "row `9999` cites postgresql.md, which no longer mentions" in out
          and "3 stale citation(s)" in out)

    total = len(DETECT) + len(PRECISE) + 7 + 7 + 3 + 4 + 57 + 1 + 8 + 2
    if failures:
        for f in failures:
            print(f"  FAIL  {f}")
        print(f"FAIL: {len(failures)} of {total} exposure-index self-test cases failed")
        return 1
    print(f"PASS: {total} of {total} exposure-index self-test cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
