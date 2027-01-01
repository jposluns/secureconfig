# Realtime voice and video infrastructure: LiveKit and coturn

LiveKit and coturn are media servers for live calls: LiveKit routes media between participants, and coturn relays media when devices cannot connect directly. This guide helps your AI assistant configure both securely, including strong LiveKit signing secrets, no development mode, TLS for signaling, and authenticated coturn with restricted relay destinations.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/realtime-voice-infra.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against LiveKit v1.14.1, livekit-cli v2.18.2, coturn 4.18.0, coturn DTLS opt-in introduction 4.17.0, curl minimum write-out version 7.75.0, OpenSSL CLI 3.0, OpenSSL dgst 3.5, and LiveKit ice fork v4.4.8-warp.5, plus 4 more recorded bases; 2 further sources are pinned to a commit and 1 carries no recorded version. Metadata reviewed 2026-12-23; documentation checked September 2026. The guide records 52 claims: 1 demonstrated by a check that ran; 51 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

AI voice agents run on self-hosted realtime backends that carry live media, and two of them sit at the network edge: LiveKit, a WebRTC SFU that routes participants' audio, video, and data, and coturn, a TURN/STUN server that relays media when a direct peer path cannot be found. The relay is the sharp edge. A TURN server proxies traffic on a client's behalf, so an unauthenticated or misconfigured one is an *open relay*: an attacker uses it to launder traffic, to reach services on the host's own loopback and private network, and to reflect and amplify UDP toward a victim. LiveKit's edge is different: it will not start without API keys, so the danger is not an anonymous join but a *known or weak* signing secret, which lets anyone mint a token and enter any room to eavesdrop or inject media. LiveKit terminates no TLS on its signaling, so [fronting-auth.md](fronting-auth.md) is the reverse-proxy pattern it needs for `wss://`; coturn terminates TLS and DTLS natively from its own certificate. [secrets.md](secrets.md) covers generating and holding the signing material. Values below are illustrative; replace them.

## LiveKit

LiveKit's HTTP/WebSocket signaling and API listen on `7880`, and ICE media uses a separate TCP mux on `7881`; outside development mode the UDP media sockets are allocated from a range of `50000` to `60000` (development mode instead uses a single UDP mux port, `7882`). LiveKit v1.14.1's own defaults leave the ICE port range at 0 and pass the RTC settings to `RTCConfig.Validate` in the mediatransportutil `rtcconfig` package it pins. That function sets the single UDP port `7882` in development mode and the range `50000` to `60000` otherwise, but only when neither `rtc.udp_port` nor `rtc.port_range_start` is set; setting either one skips both defaults. With no explicit `bind_addresses`, LiveKit v1.14.1's server code listens on the empty address, the wildcard, for signaling, and for metrics and debug when they are enabled; the exception is development mode with an empty `keys` map (the check does not look at `key_file`), which first fills in the loopback addresses, as the development-mode item below says. The embedded TURN service is off by default and, if enabled, needs its ports set explicitly.

The RTC sockets do not use the top-level `bind_addresses`, which is why a media port can be reachable while signaling is on loopback. There is one exception, in development mode with an empty `keys` map. If `bind_addresses` then holds an address that is neither loopback nor unspecified, each listed address is added with `/24` to `rtc.ips.includes`. Of the binds below, this changes only those of the UDP sockets, not the TCP listener or the mDNS sockets; it also filters the advertised TCP candidates. With no `rtc.ips` set it narrows them, and with an `includes` list already set it widens them. With only `excludes` set, the new `includes` list overrides `excludes`, so an excluded address can become allowed. The RTC binds below are read from the code of LiveKit v1.14.1 and of the packages its `go.mod` names:

- **TCP listener.** Unless `rtc.tcp_port` is 0 (the default is `7881`), LiveKit listens on that port with no IP address, which Go documents as all available unicast and anycast addresses of the host. `rtc.interfaces` and `rtc.ips` filter the TCP candidates it advertises, not this bind.
- **UDP port range.** Each host media socket binds one interface address, on a port in the range. Interfaces that are down are skipped, and so is loopback unless `rtc.enable_loopback_candidate` is set. `rtc.interfaces` and `rtc.ips` narrow the addresses.
- **UDP mux.** `rtc.udp_port` is used only when no full port range is set. It opens one socket per interface address and port, not a wildcard socket, under the same filters, and uses at most as many of the listed ports as the host has CPUs. `rtc.use_stun_port_as_ice` adds port `3478`.
- **STUN query sockets.** LiveKit configures STUN servers for its own media connections when `rtc.use_ice_lite` and `rtc.use_external_ip` are off and `rtc.node_ip` is not set. The extra UDP sockets that query them are wildcard, unless `rtc.interfaces` or `rtc.ips` is set, when they bind single addresses. With a port range they use a port in it. With `rtc.udp_port` the operating system picks the port, so it can fall outside that setting. `rtc.use_external_ip` is false in code and true in the sample config. The example below leaves it unset, so this case applies to it.
- **Address settings.** `rtc.use_external_ip` and `rtc.node_ip` change the addresses LiveKit advertises, and neither chooses a bind address. The address discovery that `rtc.use_external_ip` runs at startup opens short-lived UDP sockets. Its first lookup passes no local address, so that lookup's socket is a wildcard one. If the discovery maps any address, `rtc.external_ip_only` limits IPv4 media sockets to the mapped local addresses. In range mode with `rtc.use_external_ip`, LiveKit can replace the `rtc.ips` filter for some clients (a code comment names Firefox). IPv4 is then limited to mapped addresses, and `rtc.ips` no longer filters IPv6.
- **mDNS sockets.** `rtc.use_mdns` is false unless you set it. When it is set, each media connection also opens UDP `5353` for IPv4 and for IPv6. The code asks for a multicast address, and Go binds such a socket to the wildcard, so `rtc.interfaces` and `rtc.ips` do not narrow this bind. If either socket cannot be opened, the code logs an error and that connection continues with mDNS disabled.

Nothing was run for this list, so the sockets of a running server were not observed.

Authentication is by API key/secret pairs, and access tokens are HS256 JWTs that carry room grants (`roomJoin`, `room`, `canPublish`, `canSubscribe`, administrative grants such as `roomCreate`) and are signed with the secret. The critical default is that **a normal-mode server refuses to start with no keys configured** (`ValidateKeys()` returns an error), so an exposed instance is not an anonymous free-for-all. The real exposures are the ways a *usable* secret ends up known:

- **Development mode** (`--dev`) injects a hard-coded pair, `devkey` / `secret`, when the key map is empty, and (when no bind is supplied) defaults signaling to loopback. The local quickstart selects it deliberately. Never run it on an exposed host: anyone can sign a valid admin token.
- **The upstream `config-sample.yaml` ships uncommented `key1: secret1` and `key2: secret2` entries.** These are examples, not generated credentials; remove every one from the effective key set.
- **A short secret does not block startup.** Outside development mode a secret under 32 characters only logs an error; it still runs. Treat that log as a finding, and generate a long random secret.

Because a signing secret mints any grant, guard it like a root credential, and note that omitted grants are permissive: `canPublish` and `canSubscribe` default to true, so scope tokens deliberately. Generate a real pair and keep it in a key file rather than the main config:

```yaml
# livekit.yaml: front this with a proxy for wss:// (LiveKit terminates no TLS on signaling)
development: false
port: 7880
bind_addresses: ["127.0.0.1"]
key_file: /etc/livekit/keys.yaml

rtc:
  tcp_port: 7881
  port_range_start: 50000
  port_range_end: 60000
```

```yaml
# /etc/livekit/keys.yaml: generate the pair (e.g. `livekit-server generate-keys`); replace both
REPLACE_WITH_GENERATED_API_KEY: "REPLACE_WITH_GENERATED_RANDOM_SECRET"
```

LiveKit refuses a key file that grants any permission to others (it checks the world/other bits), so a world-readable `0644` file stops the server from starting; a group-readable `0640` passes that check, so create the file `0600` owned by the service account to keep the group out as well. Signaling TLS terminates at a reverse proxy or load balancer: the core server calls `Serve`, not `ServeTLS`, and there is no top-level signaling TLS flag, so front it with the [fronting-auth.md](fronting-auth.md) pattern and connect over `wss://`. A few surfaces are easy to leave open beside the main port: Prometheus metrics, off unless `prometheus.port` is set, serve unauthenticated unless you set both `prometheus.username` and `prometheus.password`; the debug and profiling routes (`/debug/pprof/`, `/debug/goroutine`, `/debug/rooms`) carry no grant check and, with `debug_handler.port` set, listen on their own port. Setting only one of the two is rejected with an error, and the sample config's commented example sets `prometheus.port: 6789`; the deprecated top-level `prometheus_port` is still read and copied into `prometheus.port`. The metrics and debug listeners open on each top-level `bind_addresses` entry, as signaling does, so the loopback bind above keeps all three on loopback; that bind does not restrict the RTC sockets, as the start of this section explains. Embedded TURN, off by default, has its own `turn.bind_addresses` (default `0.0.0.0`), which the top-level bind does not change, and its own `turn.udp_port` and `turn.tls_port`; if you enable it, set that bind list too and probe those ports and its relay range from off-host. Embedded TURN's v1.14.1 defaults also cap each participant identity in a room at 24 concurrent relay allocations (`turn.per_user_relay_allocation_limit`). They also cap at 32 the distinct peer IP addresses admitted during an allocation's lifetime, a budget that allocations from one client source address share (`turn.per_allocation_permission_limit`). A value of 0 or less removes either cap, so keep both above 0. Another surface easy to leave open beside the main port is the embedded TURN service, which derives its credentials from the same API secret, so a leaked secret also undermines TURN. For static `webhook.urls`, LiveKit sends a webhook JWT in `Authorization`, signed with the configured `webhook.api_key` secret; its `sha256` claim holds the standard-base64 SHA-256 hash of the JSON body. An extra webhook may select a different `SigningKey` and secret. Receivers must verify the JWT signature and compare that claim with a fresh hash of the received body, as protocol `webhook.Receive` does. The protocol code cited for this is the commit LiveKit v1.13.7 pins; v1.14.1 pins a later protocol commit, `74479d5d92ba`, whose code this guide has not checked.

Unverified until checked in your deployment: whether a Helm chart or package generator creates or overrides keys and binds, the effective bind of a distribution's sample config, and the JWT-library version your build pins.

## coturn

coturn listens on `3478` for STUN/TURN over both UDP and TCP, and on `5349` for TLS; **DTLS on `5349` has been opt-in since 4.17.0** and is off unless you set `dtls`. Relay endpoints are allocated on demand from `49152` to `65535` (`min-port`/`max-port`). Three side surfaces are each off until enabled: the telnet CLI (`5766`) and web admin (`8080`) bind loopback when on, but **Prometheus (`9641`) binds a wildcard address when enabled and serves metrics with no authentication**; pin it with `prometheus-address=127.0.0.1` if you use it. The default listener is *not* loopback-only: coturn enumerates addresses on every interface that is up.

The default that matters most is authentication. **With the stock example configuration (no users, and both `lt-cred-mech` and `use-auth-secret` commented out), TURN allocation is anonymous**, which is an open relay. That is the out-of-box example, not every install (the upstream Docker image ships `lt-cred-mech` on, and defining static users implies long-term auth), so confirm the effective config rather than assuming either way. Enable one credential mode and a stable realm:

```ini
# turnserver.conf: long-term credentials
lt-cred-mech
realm=turn.example.com
user=REPLACE_WITH_USER:REPLACE_WITH_RANDOM_PASSWORD

listening-port=3478
tls-listening-port=5349
cert=/etc/coturn/fullchain.pem
pkey=/etc/coturn/private-key.pem

# Relay policy: a starting denylist, not a complete one. Deny the metadata address and every
# private range explicitly; do not rely on coturn's built-in scope checks alone across versions.
allow-loopback-peers=false
no-multicast-peers
denied-peer-ip=169.254.0.0-169.254.255.255
denied-peer-ip=10.0.0.0-10.255.255.255
denied-peer-ip=172.16.0.0-172.31.255.255
denied-peer-ip=192.168.0.0-192.168.255.255
denied-peer-ip=fc00::-fdff:ffff:ffff:ffff:ffff:ffff:ffff:ffff
denied-peer-ip=fe80::-febf:ffff:ffff:ffff:ffff:ffff:ffff:ffff

cli=false
web-admin=false
```

REASONED: For static users, coturn 4.18.0's example configuration also accepts `user=REPLACE_WITH_USER:0xREPLACE_WITH_HEX_KEY`; `0x` identifies a key instead of a clear password, which the vendor calls "less secure". This keeps the clear password out of `turnserver.conf`. The cited derivation computes unsalted MD5 of `user:realm:password` after `turnadmin`'s input preparation, including `SASLprep`. It follows that the key is bound to the user and realm, and weak passwords remain guessable offline. Protect the key as a credential: the cited static-account loader stores it directly, and the long-term message-integrity routines generate and check integrity using the key.

REASONED: In the coturn 4.18.0 files cited below, `turnadmin -k` takes the password through `-p`/`--password` in argv. Tracing `main`, every `adminmain` password-buffer reference, `adminuser` and key derivation shows the argument copied into `pwd`, then `SASLprep` applied to the copy without erasing argv. No other option, config file, database, environment, stdin or prompt supplies that buffer in these files: server config loading is bypassed, database options do not populate it, and `-f` reads a separate AES key. This conclusion is limited to the reviewed files; unprovided build files, helper definitions and linked libraries were not audited. Prompting before expanding a password into `-p` still puts it in argv, where local process inspection or command-line auditing can expose it. No production turnadmin key-generation command is provided here.

For static accounts, the following alternative derives the key without sending the password to an external command as an argument. Use a fresh Bash shell with trusted startup files and real builtins; paste the entire block. Substitute the user and the configured realm inside the single quotes. This deliberately accepts only ASCII letters, digits, dot, underscore and hyphen, with 1 to 127 bytes in each field. Choose a strong, independently generated password within that alphabet. Other characters returned by read are refused, not normalized. Enter only the password at the prompt, without embedded newlines or NUL bytes; Bash read is a line input, not a binary input. These bytes are unchanged by coturn 4.18.0's byte-oriented `SASLprep` in `ns_turn_msg.c` lines 1920-1960; that routine is not a general UTF-8 normalization implementation. `mainrelay.c` lines 3105-3129 prepare all three inputs, and `ns_turn_msg.c` lines 346-358 concatenate their bytes as `user:realm:password`, without a newline or the terminating NUL in the digest. The limits here are below turnadmin's input buffers (`ns_turn_msg_defs.h` lines 53-57).

MD5 here is coturn's static-key format, not a recommendation to use MD5 for password storage. `SHATYPE_DEFAULT` selects the MD5 branch, even though the enum aliases it to `SHATYPE_SHA1`; the SHA256, SHA384 and SHA512 branches are separate. The default key is 16 bytes, printed as 32 lowercase hex digits with a `0x` prefix (`userdb.c` lines 997-1014). OpenSSL 3.5.5's dgst manual documents `-md5`, `-r` for coreutils output and stdin when no file is supplied. The block checks pipeline success and validates the extracted hex before printing the config entry; a build or policy that refuses MD5 produces no key. It does not change OpenSSL policy to enable MD5.

DEMONSTRATED: following block; on 2026-11-15 the current form, run as a script with `bash --noprofile --norc` in local Bash 5.3.9 with OpenSSL 3.5.5, with the user and realm substituted and the password piped on stdin, reproduced `user=ninefingers:0xbc807ee29df3c9ffa736523fb2c4e8ee`, the entry recorded here for coturn 4.18.0's public example in `examples/etc/turnserver.conf` lines 383-390. In those runs, unsubstituted placeholders, an empty, non-ASCII or over-long password, an invalid user or realm, an over-long realm, readonly password/IFS variables and a missing `openssl` each exited 2 without a key; empty stdin, input ending without a newline, and a substitute `openssl` that failed or printed malformed output each exited 3 without a key. An earlier form of the block was also run under an instrumented wrapper that recorded Bash, wrapper and OpenSSL command lines from procfs: none contained the example password, while a synchronized exposed control did; that argv observation was not repeated on the current form. This is a local derivation and argv observation, not a TURN allocation test or a demonstration of terminal echo suppression.

```bash
(
  trap - DEBUG RETURN ERR
  set +x +a +e
  set -o pipefail
  shopt -u nocasematch
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_USER' 'REPLACE_WITH_REALM'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not deriving'; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo 'supply exactly user and realm; not deriving'; exit 2; }
  case "$1:$2" in
    *REPLACE_WITH_*) echo 'substitute user and realm; not deriving'; exit 2 ;;
  esac
  case "$1" in
    ""|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) echo 'invalid ASCII user; not deriving'; exit 2 ;;
  esac
  case "$2" in
    ""|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) echo 'invalid ASCII realm; not deriving'; exit 2 ;;
  esac
  [ "${#1}" -le 127 ] && [ "${#2}" -le 127 ] || { echo 'user or realm too long; not deriving'; exit 2; }
  { unset -n turn_password && unset -v turn_password; } 2>/dev/null ||
    { echo 'cannot clear password variable; not deriving'; exit 2; }
  { unset -n IFS; } 2>/dev/null ||
    { echo 'cannot clear IFS; not deriving'; exit 2; }
  command -v openssl > /dev/null || { echo 'openssl is not on PATH; not deriving'; exit 2; }
  IFS= read -r -s -p 'TURN password: ' turn_password ||
    { echo 'password read failed; not deriving'; exit 3; }
  builtin printf '\n' >&2
  case "$turn_password" in
    ""|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) echo 'invalid ASCII password; not deriving'; exit 2 ;;
  esac
  [ "${#turn_password}" -le 127 ] || { echo 'password too long; not deriving'; exit 2; }
  set -- "$1" "$(builtin printf '%s:%s:%s' "$1" "$2" "$turn_password" |
    openssl dgst -md5 -r && builtin printf '\nOK')"
  unset -v turn_password
  case "$2" in
    *$'\nOK') set -- "$1" "${2%$'\nOK'}" ;;
    *) echo 'digest failed; no key produced'; exit 3 ;;
  esac
  set -- "$1" "${2%% *}"
  case "$2" in
    ""|*[!0123456789abcdef]*) echo 'unexpected digest output; no key produced'; exit 3 ;;
  esac
  [ "${#2}" -eq 32 ] || { echo 'unexpected digest length; no key produced'; exit 3; }
  builtin printf 'user=%s:0x%s\n' "$1" "$2"
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status only when a guard refuses, with 2, as when `openssl` is not on PATH, or when the password read, the digest or the digest's output fails, with 3; otherwise it ends with the status of its last command, the `builtin printf` that prints the entry. The 2026-11-15 runs recorded above used the current form of this block, and each refusal or failure they reached exited with the status given here; they did not reach the `paste the whole block` or `supply exactly user and realm` guards, or an OpenSSL build that refuses MD5.

The prompt variable is cleared of inherited attributes, never exported and used only by Bash builtins. The builtin `printf` sends the exact bytes on stdin to `openssl dgst -md5 -r`; neither the password nor the key is an external process argument. The block clears inherited traps and disables tracing, allexport and inherited errexit before reading, refuses readonly IFS, and removes the password variable after hashing. These measures close the argv channel only. They do not protect against a compromised shell, same-account or root memory inspection, terminal capture, or tracing that is re-enabled. Never type the password into the pasted block or a command line, where shell history can retain it. Paste it alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run. The printed key is itself a credential: protect its output and place the generated entry in the protected coturn configuration under the same realm. The offline-guessing and key-reuse weaknesses described above still apply.

For application-generated time-limited credentials, replace the `lt-cred-mech`/`user` lines with `use-auth-secret` and a `static-auth-secret` (plus the same `realm`); keep that shared secret in the server config, never distribute it to clients. A realm is an operational requirement for both modes, not a hard startup gate: omitting it warns rather than refuses, so set it explicitly.

Two properties of that config are worth stating plainly. First, **enabling TLS is not the same as requiring it**: coturn autodetects protocols across ports and still accepts plaintext STUN/TURN on `3478` (and even on the TLS-numbered port). Opening `5349` proves TLS is *available*, not that encryption is *mandatory*. To require encrypted client transport, drop the plaintext client listeners with `no-tcp` and `no-udp`, keeping TLS; because that removes the plain-UDP path, enable `dtls` so UDP clients can still connect over DTLS, or accept that clients are TLS-over-TCP only. This affects client transport, not the UDP relay to peers. Second, the relay destination policy does not fully contain a relay by default:

- **Loopback** (`127.0.0.0/8`, `::1`) is blocked unless you set `allow-loopback-peers`; leave it off.
- **RFC 1918 private ranges are *not* blocked by default and must be denied explicitly**, as in the block above (`10/8`, `172.16/12`, `192.168/16`); without those lines an authenticated user, or on the stock config an anonymous one, relays into your internal network. Stock coturn 4.18.0 *does* reject IPv4 link-local (`169.254.0.0/16`, the `169.254.169.254` metadata address) and IPv6 link-local/ULA through built-in scope checks, but older or modified builds have not, so the explicit link-local and IPv6 denies above are defense in depth rather than the only barrier to the metadata endpoint.
- **Multicast** is allowed unless `no-multicast-peers` is set.
- `allowed-peer-ip` is an exception list, not a default-deny allowlist: an address it does not name can still be permitted.

STUN Binding stays anonymous even when TURN allocation requires credentials, and closing anonymous allocation does not close reflection: an unauthenticated request still draws a `401` challenge response that can itself reflect and amplify toward a spoofed source. `unauthorized-ratelimit` (off by default) bounds that, `secure-stun` requests authenticated Binding, and RFC 5780 (a reflection amplifier) is off by default, so leave it off. The two admin surfaces authenticate separately from TURN users and from each other: the CLI uses `cli-password`, while the web admin uses its own provisioned admin accounts, so setting `cli-password` does not secure the web admin. Disable both (`cli=false`, `web-admin=false`) or keep them on loopback, keep `web-admin-listen-on-workers` off, and do not enable `server-relay`, which drops permission checks on relayed traffic. `--no-cli` is retired in 4.18.0, so use `cli=false`.

Unverified until checked in your deployment: the default service state and effective configuration of any specific distro or container image, the build's TLS/feature availability, and real reflection/amplification factors.

## Shared exposures

- **An open TURN relay reaches your internal network and amplifies UDP.** An anonymous (or abusive authenticated) allocator originates traffic through the relay to any permitted, reachable peer, which is an SSRF-like path into your private network and the cloud-metadata endpoint, plus a UDP amplification vector. Authentication closes anonymous allocation; explicit `denied-peer-ip` policy and network controls are still needed against authenticated abuse.
- **A weak or development LiveKit secret forges room admission.** A known signing secret lets an attacker choose identities and grants, so publishing, subscribing, or administering rooms all become available. Application end-to-end encryption is a separate content boundary, not a substitute for protecting the secret.
- **Plaintext signaling or relay.** Public HTTP/WS exposes signaling and bearer tokens in transit. Plaintext TURN does not send the long-term password itself (the protocol proves knowledge of it through a challenge and message integrity), but it exposes usernames and protocol metadata and permits offline guessing against a weak password, so terminate TLS and require it. Media transport encryption is a separate layer again.
- **STUN reflection and amplification.** Binding and `401`-challenge responses are unauthenticated regardless of TURN auth, so a spoofed source can reflect UDP toward a victim; rate limiting and disabling response-enlarging features reduce it, but authenticating allocation does not remove it.

## Verify

REASONED: following block; listener inventory and interpretation, per the guide's cited LiveKit ports and firewall reference, LiveKit sample config and coturn option reference. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. The sudo stub printed ss -tlnp and ss -aunp; no host sockets were inspected. Those runs covered an earlier form of the block; its current form, which exits 2 when the `command -v ss` check finds no `ss`, 3 when either inventory command fails and otherwise 0, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. On 2026-11-29, after a comment-only edit naming the LiveKit metrics port, the edited block passed bash -n under bash 5.3.9 and ShellCheck 0.11.0 without diagnostics; it was not run against stubs. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH, so the `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it. A local stand-up opens a listener, which the authoring host forbids without an isolated network namespace; the earlier review reported that it could not create one (`unshare: unshare failed: Operation not permitted`). Exposed signaling/admin/metrics should be reachable where the fixed deployment restricts them; media and allocated relays may remain public. Service outcomes below remain reasoned, not demonstrated: they are derived from the guide's cited vendor sources rather than observed against exposed and fixed services. Local shell, stub and certificate checks do not demonstrate those service outcomes. A redirect, a `404`, a timeout, or a TLS error is inconclusive, never proof of the fixed state; every negative check needs a working positive control.

```bash
(                # a subshell, so the exits below end only the subshell
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  set -- 0       # the block's status so far: 3 (a command failed) outranks 0; this block classifies no finding, and a missing ss exits 2 above
  sudo ss -tlnp || { echo "sudo ss -tlnp exit $?: the TCP listener inventory failed; inconclusive"; set -- 3; }
  sudo ss -aunp || { echo "sudo ss -aunp exit $?: the UDP socket inventory failed; inconclusive"; set -- 3; }
                 # Read the bind address per port, do not just confirm the port. LiveKit signaling 7880
                 # should be on loopback (behind the proxy); RTC 7881 and coturn 3478/5349 are expected
                 # PUBLIC (a relay and media are useless if unreachable), so their public bind is normal,
                 # not the finding. The findings are: a wildcard-bound 7880, or any exposed CLI 5766,
                 # web-admin 8080, coturn metrics 9641, or LiveKit metrics on its prometheus.port (6789 is
                 # only the sample config's value; read yours from the config). coturn 3478 is a persistent
                 # listener; the LiveKit 50000-60000 media range and coturn 49152-65535 relay range appear
                 # only during active calls/allocations. A private bind is not external isolation: confirm
                 # reachability from off-host separately, since NAT or Docker forwarding can publish a
                 # loopback-bound port.
  echo "block exit $1; every listener and socket above is unclassified, so read each bind address against the comments"
  exit "$1"
)
```

```bash
# LiveKit reachability/auth diagnostic against the direct listener. This ONLY shows the endpoint requires
# a token; it does NOT prove the dev/known secret is gone (see the rotation test below). Substitute the
# base URL inside the single quotes on the set -- line and paste the whole block so the guard runs.
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_LIVEKIT_BASE_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the LiveKit base URL on the set -- line above; not probing"; exit 2 ;;
    http://*|https://*) : ;;
    *) echo "expected an http:// or https:// URL; not probing"; exit 2 ;;
  esac
  set -- "$1" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1/rtc/validate"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}"   # curl's exit status, then the response and its http= line
  printf '%s' "$3"
  set -- "$1" "$2" "${3%$'\n'}"
  set -- "$1" "$2" "${3##*$'\n'}"           # the http= line alone
  case "$2:$3" in
    0:'http=401 '*) echo "block exit 0; the missing-token request was refused with 401, as expected in both key states, and only the rotation test below shows whether the dev or known secret is gone"; exit 0 ;;
    0:'http=2'??' '*) echo "FINDING: ${3%% *} without a token, so the endpoint does not require one"; exit 1 ;;
    0:*) echo "${3%% *} without a token is neither the expected 401 nor a 2xx finding; inconclusive"; exit 3 ;;
    *) echo "curl exit $2: the request failed; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: preceding block; direct token diagnostic (the unauthenticated `/rtc/validate` request), rotation and auxiliary surfaces, per the guide's cited LiveKit tokens and grants, LiveKit v1.14.1 missing-grants HTTP 401 branch, LiveKit sample config and livekit-cli v2.18.2 `lk token create`. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. A local stand-up opens a listener, which the authoring host forbids without an isolated network namespace; the earlier review reported that it could not create one (`unshare: unshare failed: Operation not permitted`). Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. A substituted URL reached only the curl stub at /rtc/validate; the prompted lk stub printed token-create arguments. Those runs covered earlier forms of the blocks; their current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of them is recorded here. The current direct-token block exits 0 on the expected 401, 1 on a 2xx and 3 on any other answer or a failed request. The unauthenticated 401 is expected in both key states; the old token must change from accepted to rejected while the new token works. The **decisive** LiveKit check is a key-rotation test that discriminates the exposed state, because an unauthenticated `/rtc/validate` returns `401` whether or not the dev key is still in use. Mint a correctly scoped token signed with the old (`devkey`/`secret`, or a retired real) secret with `livekit-cli` (the guarded block below) or a JWT tool that takes the signing secret from stdin, an owner-only file or its environment, never from its command line, and confirm it is *accepted* on an isolated development fixture. The rotation step is then to confirm the *same token is rejected* against the deployment after its key is rotated, while a token signed with the new key is accepted. An expired or wrong-room token is an invalid rotation test, and the isolated fixture is what keeps the dev secret off the public instance. Separately probe the metrics and debug routes (and any `debug_handler.port`) and the embedded TURN sockets from an untrusted network; a healthy `/` proves none of them protected.

REASONED: Allocate and peer-policy discrimination, per the guide's cited coturn option reference, coturn peer-address classification and policy and coturn 4.18.0 `turnutils_uclient` options. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. Stub output is not a protocol response; anonymous allocation must change from a relay address to a challenge without allocation, while valid credentials allocate and denied peers return 403 without traffic. For coturn, the discriminator is a TURN **Allocate** exchange, not an HTTP request. Send a well-formed Allocate requesting UDP relay with no credentials: an allocation containing a relayed address means anonymous allocation is open, while an authentication challenge with no allocation means it is closed (the required positive control is a valid-credential allocation, because the initial `401` also occurs during a successful authenticated exchange). Closing anonymous allocation is not the whole fix: authenticated, request `CreatePermission`/`ChannelBind` for an owned RFC 1918 or `169.254.169.254` test peer and confirm a `403` with no traffic reaching it, across the denied ranges and both address families (a plain allocation failure or timeout is not evidence of peer policy). The coturn project ships `turnutils_uclient` for the allocation test; run it against an isolated, plaintext-enabled authentication fixture (the hardened deployment may set `no-udp`, and you must never re-open public plaintext to get a positive control). It needs a peer address via `-e`: point it at an owned permitted peer here, or at a denied internal address to test peer policy (expect refusal).

REASONED: credential input and exposure limits, per the guide's cited coturn 4.18.0 `turnutils_uclient` option parser and coturn 4.18.0 `turnutils_uclient` password-buffer trace. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. This run observed argument construction, not the vendor client's internals or operating-system visibility; a throwaway credential bounds the exposure but remains in argv. `turnutils_uclient` takes the TURN password only on its command line, as `-w`, and `-W`, which takes a REST-API shared secret instead, is also an argument. At coturn 4.18.0 the client's option parser copies both from `optarg`, and a trace of the password buffer across the six files its build target lists in `src/apps/uclient/CMakeLists.txt` (`mainuclient.c`, `uclient.c`, `startuclient.c`, `uclient.h`, `startuclient.h` and `session.h`) found no stdin, environment, file, argument-file or prompt input for it. The password buffer, across the whole coturn 4.18.0 source tree, is written only from `-w` and from the password `-W` derives. No other TURN client that takes the password outside argv was evaluated for this guide; prefer one if you have it. The block below prompts for the password, which keeps it out of shell history, the terminal's scrollback and the pasted text, but that is not an argv fix. While the credentialed run lasts, the password is in that process's argv, readable through `ps` and `/proc/<pid>/cmdline` by every local account, your own and root included, and command-line auditing on the host can record it beyond that; an observer can keep a copy. Bound the exposure instead:

- REASONED: throwaway-account lifecycle, per the guide's cited coturn option reference. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. Account creation and removal were not exercised; the expected improvement is limiting the exposed credential's access and invalidating it after the test. Create a throwaway user on the isolated fixture for this test only, with no more access than the test needs, and remove it afterwards. Never use a production credential.
- REASONED: shared-secret exclusion, per the guide's cited coturn 4.18.0 `turnutils_uclient` option parser. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The expected improvement is keeping the credential-minting shared secret out of argv; a throwaway password remains visible there. Never use `-W` in this test, whatever secret it would carry: it takes a long-lived TURN REST API shared secret, which never qualifies, and a deployment's `static-auth-secret` would put the secret that mints every credential into argv.
- REASONED: bounded client lifetime, per the guide's cited coturn 4.18.0 `turnutils_uclient` options. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The expected improvement is omitting the documented indefinite hang; actual client lifetime was not measured. Do not add `-h`, which makes the client hang on indefinitely after the last sent packet, and keeps the password in its argv for as long as it does.
- REASONED: trusted-host prerequisite, per the guide's cited coturn 4.18.0 `turnutils_uclient` option parser. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. No host-user inventory was read; an untrusted local observer may copy argv, while using a trusted host removes that observer assumption without hiding argv. Run the block from a host with no untrusted local users.

REASONED: interpreting the allocation positive control, per the guide's cited coturn option reference and coturn 4.18.0 `turnutils_uclient` options. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The stub supplied no TURN responses; an exposed anonymous relay address must become a challenge without allocation, with a credentialed relay address as the positive control. Read the verbose output, not the exit status: the anonymous run must show a `401` challenge and no relayed address, and the credentialed run, the positive control, must show a relayed address. Substitute the test user, the peer and the TURN host inside the single quotes, and paste the whole block. It assumes a clean shell (CONTRIBUTING rule 7).

REASONED: following block; anonymous and credentialed `turnutils_uclient -v -e` allocation probes, TURN command construction and peer policy follow Sources entries coturn option reference, coturn peer-address classification and policy, coturn 4.18.0 `turnutils_uclient` options and coturn 4.18.0 `turnutils_uclient` option parser. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. A local stand-up opens a listener, which the authoring host forbids without an isolated network namespace; the earlier review reported that it could not create one (`unshare: unshare failed: Operation not permitted`). Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. The prompted stub run printed anonymous and credentialed turnutils_uclient arguments, including -w fixture-secret and neither -W nor -h. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The current block refuses a missing turnutils_uclient, exits 3 if the password read fails, refuses an empty password with 2, and otherwise exits 0; the exit status of each turnutils_uclient run is printed but not used, because its verbose output is the result, where the credentialed run must show a relayed address against a permitted peer and the refusal against a denied one. Exposed anonymous allocation should yield a relayed address; fixed anonymous allocation should yield a challenge without allocation, while valid credentials allocate and denied peers fail. Paste the throwaway password alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run.

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_TEST_USER' 'REPLACE_WITH_OWNED_PEER_IP' 'REPLACE_WITH_TURN_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo "the set -- line needs exactly 3 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$3" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the TURN test user name, value 1, which turnutils_uclient takes as a separate -u argument
  case "$1" in *REPLACE_WITH_*) echo "substitute the test user, peer and TURN host on the set -- line above (no empty value, none starting with -); not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks all three values joined; the peer address, value 2, and the TURN host, value 3, pass the non-ASCII guards above, and the test user name, value 1, is waived above
  case "|$1|$2|$3|" in
    *REPLACE_WITH_*|*'||'*|*'|-'*|*[[:cntrl:]]*)
      echo "substitute the test user, peer and TURN host on the set -- line above (no empty value, none starting with -); not probing"; exit 2 ;;
  esac
  command -v turnutils_uclient > /dev/null || { echo "turnutils_uclient is not on PATH: install coturn's client utilities; not probing"; exit 2; }
  { unset -n pw && unset -v pw; } 2>/dev/null || { echo 'cannot clear pw in this shell; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  echo '--- no credentials: expect a 401 challenge and NO relayed address'
  turnutils_uclient -v -e "$2" "$3"
  echo "turnutils_uclient exit $?: not a result; read the verbose output above for a 401 challenge and no relayed address"
  IFS= read -r -s -p 'Throwaway test password (input hidden; it WILL be in argv while the next command runs): ' pw < /dev/tty ||
    { echo 'password input failed; not probing'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the throwaway TURN password, read at a hidden prompt and passed only as turnutils_uclient's -w credential
  case "$pw" in
    ""|*REPLACE_WITH_*|*[[:cntrl:]]*) echo 'empty password, placeholder or control character; not probing'; exit 2 ;;
  esac
  echo '--- throwaway credentials (the positive control): expect a relayed address'
  # guard-conventions: allow argv-only TURN password at coturn 4.18.0; prompted throwaway credential on a trusted host under the rule 7 restrictions above
  turnutils_uclient -v -u "$1" -w "$pw" -e "$2" "$3"
  echo "turnutils_uclient exit $?: not a result; read the verbose output above for a relayed address against a permitted peer, or the refusal against a denied one"
  echo "block exit 0; neither run's exit status is classified, so read the verbose output above: the anonymous run must show a 401 challenge and no relayed address, the credentialed run against a permitted peer must show a relayed address, and a run against a denied peer must show the refusal"; exit 0
)
```

REASONED: following block; LiveKit credential resolution and storage, token minting, secret transport and rotation, per the guide's cited livekit-cli v2.18.2 credential inputs, livekit-cli v2.18.2 saved project credentials, livekit-cli v2.18.2 `lk token create` and LiveKit tokens and grants. No provisioned LiveKit or coturn exposed/fixed fixture is available for this offline review; service outcomes remain unobserved. A local stand-up opens a listener, which the authoring host forbids without an isolated network namespace; the earlier review reported that it could not create one (`unshare: unshare failed: Operation not permitted`). Local bash -n and ShellCheck 0.11.0 both exited 0 without diagnostics. Placeholder, empty, embedded-placeholder, wrong-marker and wrong-count cases exited 2 before any stub call. The prompted stub run printed lk token create --join --room test --identity probe --valid-for 5m without the secret in argv. Those runs covered an earlier form of the block; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The current block refuses a missing lk, exits 3 if the secret read or lk fails, refuses an empty secret with 2, and otherwise exits 0, leaving the printed token for you to use and protect. The same old-key token should change from accepted to rejected after rotation while the new-key token works; those service outcomes were not observed, and stub output establishes neither signature validity nor access. For the LiveKit rotation test, mint each token with `livekit-cli` (`lk`). `lk` takes the API key and secret from `--api-key` and `--api-secret`, which put them in argv, or from `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET`, and has no stdin input for them (checked at livekit-cli v2.18.2). A saved project (`lk project add`) is a file input, but it keeps a plaintext copy of the secret in `~/.livekit/cli-config.yaml` until removed, the opposite of what a rotation is for. `lk` uses the environment pair unless `--project` or `--subdomain` is given, ahead of a `livekit.toml` in the working directory and any saved default project, so run the block with neither flag. Prompting should avoid argv secrets for lk, but environment and saved-project exposure remain distinct. The block prompts for the secret, so it stays out of shell history, and hands it and the key to the one `lk` command as a prefix assignment, never exported. That moves the secret out of argv, not out of reach: while `lk` runs, the same account and root can read it from `/proc/<pid>/environ`. Run the block once with the old key and once with the new. For the public development pair the key is `devkey` and the secret typed at the prompt is `secret`. Each printed token is a bearer credential for its grants until it expires, so keep `--valid-for` short and treat the terminal output as a secret. Keep the old-key token: the same token must be accepted on the isolated development fixture and rejected by the deployment after rotation, and the new-key token must be accepted. Substitute the key inside the single quotes, and paste the whole block. It assumes a clean shell (CONTRIBUTING rule 7). Paste the API secret alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run.

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_API_KEY'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not minting"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not minting"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the LiveKit API key, passed to lk only as the LIVEKIT_API_KEY environment value
  case "$1" in
    *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the old or the new API key on the set -- line above; not minting"; exit 2 ;;
  esac
  command -v lk > /dev/null || { echo "lk (livekit-cli) is not on PATH; not minting"; exit 2; }
  { unset -n sec LIVEKIT_API_KEY LIVEKIT_API_SECRET && unset -v sec LIVEKIT_API_KEY LIVEKIT_API_SECRET; } 2>/dev/null ||
    { echo 'cannot clear sec, LIVEKIT_API_KEY or LIVEKIT_API_SECRET in this shell; not minting'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not minting'; exit 2; }
  IFS= read -r -s -p 'API secret for that key (input hidden): ' sec < /dev/tty ||
    { echo 'secret input failed; not minting'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the LiveKit API secret, read at a hidden prompt and passed to lk only as the LIVEKIT_API_SECRET environment value, the token signing key
  case "$sec" in
    ""|*REPLACE_WITH_*|*[[:cntrl:]]*) echo 'empty secret, placeholder or control character; not minting'; exit 2 ;;
  esac
  if LIVEKIT_API_KEY="$1" LIVEKIT_API_SECRET="$sec" lk token create --join --room test --identity probe --valid-for 5m; then
    echo "block exit 0; the token above is not classified: it is a bearer credential, so keep it secret and use it in the rotation test"; exit 0
  else
    echo "lk exit $?: token creation failed; inconclusive"; exit 3
  fi
)
```

REASONED: following block; fatal hostname and CA verification with `openssl s_client` and its `-verify_hostname` and `-verify_return_error` options, what a deployment run of that command does not prove, and separate plaintext rejection, per Sources entries OpenSSL 3.0 s_client hostname, CA and fatal verification options and coturn example configuration. No provisioned coturn exposed/fixed fixture is available. A loopback `openssl s_server` fixture or a local coturn stand-up opens a listener, which the authoring host forbids without an isolated network namespace; the earlier review reported that it could not create one (`unshare: unshare failed: Operation not permitted`). No listener or TLS handshake was attempted in this review, and no STUN/TURN exchange was observed. The OpenSSL fence passed `bash -n` and ShellCheck 0.11.0 without diagnostics in an earlier form that named turn.example.com. An OpenSSL 3.5.5 certificate-only fixture passed `openssl verify -verify_hostname turn.example.com` with exit 0 for a trusted matching certificate; checking the same certificate against `wrong.example.com` exited 2 with `hostname mismatch`. An `s_client` stub run of that earlier form exited 0 and recorded `-verify_hostname turn.example.com` and `-verify_return_error`; the stub did not read the CA file or connect to a service. The fence now takes the TURN server's host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains and a leading hyphen or plus sign, refuses a missing openssl and exits 3 when the command fails. Its form before this change, which lowercased the host with `tr` before refusing a reserved name, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and it refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash and busybox sh. It is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by openssl-stub runs on 2026-11-02 with no network. In those runs, bash 5.3.9 refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no openssl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached the openssl stub. Under dash and busybox sh, each host name those runs tried that passed the host-syntax check, reserved or not, was refused with 2 and the bash message before any openssl call, and the shipped placeholder was refused with 2 and the host-syntax message. None of the 2026-11-02 runs used zsh, ksh or mksh. A trusted matching certificate should pass and a mismatched certificate should fail fatally. These certificate-only and stub checks do not establish those handshake outcomes. Exposed plaintext acceptance must become rejection on both ports while valid TLS remains usable. A successful deployment run of the following command proves the certificate and handshake only, not TURN authentication, peer policy, or that plaintext is refused; also send plain STUN/TURN to `3478` and to `5349` and confirm it is rejected once `no-tcp`/`no-udp` are set. A local socket binding proves neither public reachability nor TLS. Never add `-k`/`--insecure` to any of these. Verify TLS separately, and require verification to be fatal so a diagnostic tool does not continue past a bad certificate:

```bash
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_TURN_HOST'   # the TURN server's public host name, the name its certificate covers, with no scheme, user name, port, path, query, fragment, percent sign, leading hyphen, leading plus sign or trailing dot: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*|-*|+*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute the TURN server's host name (no scheme, user name, port, path, query, fragment, percent sign, leading hyphen, leading plus sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch   # every match below compares letter case exactly again
  command -v openssl > /dev/null || { echo "openssl is not on PATH; not probing"; exit 2; }
  if openssl s_client -connect "$1:5349" -servername "$1" \
    -verify_hostname "$1" -verify_return_error \
    -CAfile /etc/ssl/certs/ca-certificates.crt </dev/null; then
    echo "block exit 0; hostname and CA verification passed and the handshake completed, which proves the certificate and handshake only, so the plaintext refusal below is still yours to check"; exit 0
  else
    echo "s_client exit $?: the connection, the handshake or certificate verification failed; read the error above; inconclusive"; exit 3
  fi
)
```

## Common mistakes

- Running LiveKit in development mode, or leaving the sample `key1: secret1` or `key2: secret2` pairs in the key set, so a public secret mints valid admin tokens; check every retained development and sample pair, not just `devkey`.
- Treating a short signing secret as safe because the server started: the length check only logs and does not block startup.
- Creating a world-readable LiveKit key file, which blocks startup; a group-readable `0640` passes the permission check but still exposes the secret to the group, so use `0600` owned by the service account.
- Running coturn with the stock example config (no `lt-cred-mech`, no users), which relays anonymously, an open relay.
- Enabling authentication but forgetting relay policy, so an authenticated user reaches RFC 1918 hosts, which coturn does not block by default (current builds cover the `169.254.169.254` metadata address with a built-in check, but the explicit deny is the control that survives an older or reconfigured build).
- Opening the coturn TLS port but leaving plain `3478` (and TLS-port plaintext) accepted because `no-tcp`/`no-udp` were not set, so clients still connect unencrypted.
- Assuming TURN credentials protect STUN Binding, the CLI, or the web admin, or that `cli-password` secures the web admin; each is a separate surface, and coturn's Prometheus exporter binds a wildcard address unauthenticated.
- Restricting LiveKit's signaling bind and assuming the RTC and embedded-TURN sockets followed. Embedded TURN has its own `turn.bind_addresses`, and the RTC sockets do not use the signaling list, apart from the development-mode exception in the LiveKit section.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- LiveKit ports and firewall reference (`7880`, `7881`, UDP media range, single-port mux): https://docs.livekit.io/transport/self-hosting/ports-firewall/
- LiveKit key validation (`ValidateKeys()` errors on an empty key map and on a key file readable by others; the sub-32-character secret log) (checked December 2026): https://raw.githubusercontent.com/livekit/livekit/v1.14.1/pkg/config/config.go
- LiveKit development-mode `devkey`/`secret` injection and conditional loopback bind (checked December 2026): https://raw.githubusercontent.com/livekit/livekit/v1.14.1/cmd/server/main.go
- LiveKit sample config (uncommented `key1: secret1` / `key2: secret2`; embedded-TURN, metrics, and debug settings) (checked December 2026): https://raw.githubusercontent.com/livekit/livekit/v1.14.1/config-sample.yaml
- LiveKit tokens and grants (HS256 JWT, room and admin grants, permissive defaults): https://docs.livekit.io/frontends/reference/tokens-grants/
- LiveKit self-hosting deployment (TLS terminates at a proxy; `wss://`): https://docs.livekit.io/transport/self-hosting/deployment/
- livekit-cli v2.18.2 credential inputs (`--api-key`/`--api-secret` with `LIVEKIT_API_KEY`/`LIVEKIT_API_SECRET` as their environment sources, lines 124-133; `resolveProject` precedence, `--project` and `--subdomain` ahead of the environment pair, lines 328-434; no stdin input): https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/cmd/lk/utils.go
- coturn example configuration (anonymous default, `allow-loopback-peers`, `no-multicast-peers`, `no-tcp`/`no-udp`, `cli`/`web-admin` defaults, `cert`/`pkey`, `tls-listening-port`): https://raw.githubusercontent.com/coturn/coturn/4.18.0/examples/etc/turnserver.conf
- coturn option reference (credential modes, `use-auth-secret`, `secure-stun`, `server-relay`, CLI and web-admin auth, `prometheus-address` and its wildcard default, `unauthorized-ratelimit`, relay port range): https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnserver
- coturn 4.17.0 release notes (DTLS listeners now opt-in, started only with `--dtls`): https://github.com/coturn/coturn/releases/tag/4.17.0
- coturn 4.18.0 release notes (`--no-cli` retired): https://github.com/coturn/coturn/releases/tag/4.18.0
- coturn peer-address classification and policy (loopback, link-local, RFC 1918, multicast handling): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/server/ns_turn_server.c
- curl manual (the `exitcode` and `errormsg` write-out variables in the Verify probe, both added in curl 7.75.0): https://curl.se/docs/manpage.html
- livekit-cli v2.18.2 `lk token create` (`--join`, `--room`, `--identity`, `--valid-for`; resolves credentials without requiring a URL, line 410; no stdin read): https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/cmd/lk/token.go
- livekit-cli v2.18.2 saved project credentials (`api_secret` in `~/.livekit/cli-config.yaml`, lines 42 and 206, written `0600`, line 192): https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/pkg/config/config.go
- coturn 4.18.0 `turnutils_uclient` option parser (`-w` and `-W` copy `optarg`, lines 380-381 and 456-458; no stdin, file or environment input for the password): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/uclient/mainuclient.c
- coturn 4.18.0 `turnutils_uclient` password-buffer trace (`g_upwd` is declared in `uclient.h` line 132, written only in `mainuclient.c` lines 381 and 553-554, and read only in `uclient.c` lines 3109 and 3132; `startuclient.c`, `startuclient.h` and `session.h` do not reference it; the build target's files are listed in `CMakeLists.txt`). The coturn 4.18.0 `turnutils_uclient` password-buffer trace sources: https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.h#L132 , https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/mainuclient.c#L553-L554 and https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.c#L3109 . More coturn 4.18.0 `turnutils_uclient` password-buffer trace sources: https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.c#L3132 , https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/mainuclient.c#L381 and https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/startuclient.c . More coturn 4.18.0 `turnutils_uclient` password-buffer trace sources: https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/startuclient.h , https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/session.h and https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/CMakeLists.txt
- coturn 4.18.0 `turnutils_uclient` options (`-h` hangs on indefinitely after the last sent packet, line 95): https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnutils
- LiveKit v1.14.1 signaling HTTP Serve call (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L336
- LiveKit v1.14.1 metrics credential gate (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L159-L164
- LiveKit v1.14.1 metrics port, elsewhere in the same `server.go` (lines 153-168: deprecated `prometheus_port` copied, metrics only with a port, one credential alone rejected; checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L153-L168
- LiveKit v1.14.1 signaling, metrics and debug listeners on each `bind_addresses` entry, and the empty (wildcard) address when none is set (`server.go` lines 245-276; checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L245-L276
- LiveKit v1.14.1 `config.go` keys: `prometheus` `port`, `username` and `password`, and the deprecated `prometheus_port` (lines 94-96, 608-615); embedded TURN's own `bind_addresses`, default `0.0.0.0`, `udp_port` and `tls_port` (lines 326-336, 729-731). Its relay allocation and peer permission limits, defaults 24 and 32, are at lines 70-79, 350-360 and 734-735 (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go
- LiveKit v1.14.1 debug routes, separate server and listener (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L175-L187, https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L269-L274
- LiveKit v1.14.1 embedded TURN password derivation from the API secret (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/turn.go#L375-L385
- LiveKit v1.14.1 missing-grants HTTP 401 branch (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/rtcservice.go#L149-L151
- LiveKit v1.14.1 protocol dependency, commit `74479d5d92ba`, later than the commit the protocol sources below were read at (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L25
- LiveKit v1.14.1 top-level `webhook` YAML key (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L107
- LiveKit v1.14.1 webhook API key lookup and notifier wiring (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/wire_gen.go#L233-L242
- LiveKit v1.14.1 RTC defaults, with the ICE port range start and end at 0 (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L656-L665
- LiveKit v1.14.1 RTC settings passed to the mediatransportutil `rtcconfig` validation (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L790-L792
- LiveKit v1.14.1 mediatransportutil dependency, commit `6af81419a977` (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L24
- LiveKit mediatransportutil `RTCConfig.Validate` port defaults at the commit LiveKit v1.14.1 pins (UDP port `7882` in development mode, ICE range `50000` to `60000` otherwise, set only when neither a UDP port nor an ICE range start is set; checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/config.go#L103-L113
- LiveKit v1.14.1 development mode with an empty `keys` map: the loopback bind, and listed `bind_addresses` added with `/24` to `rtc.ips.includes` (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/cmd/server/main.go#L211-L243
- LiveKit v1.14.1 RTC setup, which passes on the RTC settings and the development flag, not `bind_addresses` (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/config.go#L72-L82
- LiveKit v1.14.1 per-client address filter that replaces the configured one, and the code comment that names Firefox (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/transport.go#L455-L500
- LiveKit v1.14.1 peer connection created with the configured STUN servers (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/transport.go#L604
- LiveKit v1.14.1 `go` line, Go 1.26.9 (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L3
- LiveKit v1.14.1 replacement of pion webrtc and pion ice by the LiveKit forks (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L185-L187
- LiveKit mediatransportutil `rtc.interfaces` and `rtc.ips` filters at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L69-L83
- LiveKit mediatransportutil advertised-address rewriting for `rtc.use_external_ip` and `rtc.node_ip` at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L91-L116
- LiveKit mediatransportutil choice of UDP port range or UDP mux at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L127-L171
- LiveKit mediatransportutil RTC TCP listener, given a port and no IP address, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L178-L199
- LiveKit mediatransportutil conditions for configuring STUN servers at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L223-L235
- LiveKit mediatransportutil `rtc.external_ip_only` filter at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L435-L451
- LiveKit mediatransportutil `rtc.ips` include and exclude filter function at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L474-L516
- LiveKit mediatransportutil node address resolution that `RTCConfig.Validate` starts when `rtc.use_external_ip` is set or no node IP is given, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/config.go#L115-L129
- LiveKit mediatransportutil first external address lookup, which passes no local address, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L92-L133
- LiveKit mediatransportutil external address lookup functions, which pass the local address on, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L457-L473
- LiveKit mediatransportutil short-lived UDP socket for external address discovery, opened on the local address passed, if any, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L231-L261
- LiveKit mediatransportutil UDP mux, one socket per address and port, at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/transport/createmux.go#L35-L58
- LiveKit mediatransportutil address selection for the UDP mux at the commit LiveKit v1.14.1 pins (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/transport/ip.go#L44-L88
- LiveKit ice fork v4.4.8-warp.5 host candidates gathered per interface address (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L371-L383
- LiveKit ice fork v4.4.8-warp.5 TCP candidates advertised per filtered address (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L418-L428
- LiveKit ice fork v4.4.8-warp.5 UDP host socket bound to one address in the port range (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L473-L478
- LiveKit ice fork v4.4.8-warp.5 STUN query sockets, with no IP address unless an interface or IP filter is set (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L870-L1006
- LiveKit ice fork v4.4.8-warp.5 interface address selection (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/net.go#L79-L118
- LiveKit ice fork v4.4.8-warp.5 listen on port 0 when no port range is set (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/net.go#L137-L139
- LiveKit ice fork v4.4.8-warp.5 default candidate types, server-reflexive included (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent_config.go#L65-L67
- LiveKit webrtc-pion fork v4.2.25-warp.5 candidate types, host only for ICE Lite (checked December 2026): https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L214-L228
- LiveKit webrtc-pion fork v4.2.25-warp.5 STUN servers, port range, filters and muxes passed to the ICE agent (checked December 2026): https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L250-L265
- Go go1.26.9 `ListenTCP` with no IP address (checked December 2026): https://github.com/golang/go/blob/go1.26.9/src/net/tcpsock.go#L445-L447
- Go go1.26.9 `ListenUDP` with no IP address, and with port 0 (checked December 2026): https://github.com/golang/go/blob/go1.26.9/src/net/udpsock.go#L315-L319
- LiveKit ice fork v4.4.8-warp.5 agent defaults applied when an agent is made (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent.go#L391
- LiveKit ice fork v4.4.8-warp.5 default candidate types used when none are configured (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent_config.go#L325-L329
- LiveKit ice fork v4.4.8-warp.5 mDNS setup for each agent (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent.go#L504-L516
- LiveKit ice fork v4.4.8-warp.5 mDNS sockets, and none when mDNS is disabled (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/mdns.go#L53-L108
- LiveKit ice fork v4.4.8-warp.5 mDNS mode constants, which start at 1 (checked December 2026): https://github.com/livekit/ice/blob/v4.4.8-warp.5/mdns.go#L17-L31
- LiveKit webrtc-pion fork v4.2.25-warp.5 candidate types passed to the agent only when set (checked December 2026): https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L189-L193
- LiveKit webrtc-pion fork v4.2.25-warp.5 mDNS mode, query-only unless disabled or gathering (checked December 2026): https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L241-L248
- LiveKit webrtc-pion fork v4.2.25-warp.5 setting engine field for the mDNS mode, 0 when nothing sets it (checked December 2026): https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/settingengine.go#L60
- LiveKit mediatransportutil disabling mDNS unless `use_mdns` is set (checked December 2026): https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L85-L87
- Pion mDNS v2.2.2 default listen addresses, UDP port `5353` (checked December 2026): https://github.com/pion/mdns/blob/v2.2.2/config.go#L22-L30
- Pion transport v5.1.5 `ListenPacket` and `ListenUDP`, which pass the call on to Go's `net` package (checked December 2026): https://github.com/pion/transport/blob/v5.1.5/stdnet/net.go#L101-L108
- Go go1.26.9 wildcard bind for a multicast listen address (checked December 2026): https://github.com/golang/go/blob/go1.26.9/src/net/sock_posix.go#L181-L203
- LiveKit v1.14.1 embedded TURN refusing to start with neither a TLS nor a UDP port (checked December 2026): https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/turn.go#L83-L84
- LiveKit protocol static webhook key and secret passed to ResourceURLNotifier (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/notifier.go#L29-L101
- LiveKit protocol extra webhook SigningKey secret selection (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/notifier.go#L129-L153
- LiveKit protocol ResourceURLNotifier extra webhook key and secret override (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/resource_url_notifier.go#L215-L230
- LiveKit protocol ResourceURLNotifier JWT and standard-base64 SHA-256 body hash in `Authorization` (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/resource_url_notifier.go#L358-L385
- LiveKit protocol `Authorization` header name (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/consts.go#L24-L33
- LiveKit protocol `webhook.Receive` token and body-hash verification (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/verifier.go#L31-L66
- LiveKit protocol JWT issuer key lookup and HS256 verification (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/verifier.go#L27-L84
- LiveKit protocol HS256 token signing with API secret (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/accesstoken.go#L188-L199
- LiveKit protocol `sha256` claim name (checked October 2026): https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/grants.go#L175-L177
- coturn 4.18.0 Docker configuration enables lt-cred-mech (checked October 2026): https://github.com/coturn/coturn/blob/4.18.0/docker/coturn/turnserver.conf#L184
- OpenSSL 3.0 s_client hostname, CA and fatal verification options (checked October 2026): https://docs.openssl.org/3.0/man1/openssl-s_client/
- coturn 4.18.0 turnadmin key/password options and example (checked October 2026; lines 59, 105-110 and 125): https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnadmin
- coturn 4.18.0 turnadmin password-buffer trace (checked October 2026; options 1853-1900, adminmain 2971-3201, main dispatch before server config 3558-3569): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/relay/mainrelay.c
- coturn 4.18.0 password requirement and key output (checked October 2026; lines 242-248 and 941-1016), static-key loading/storage (785-810) and retrieval (637-647): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/relay/userdb.c
- coturn 4.18.0 default MD5 derivation (checked October 2026; lines 339-428), SASLprep (1920-1960), key-based integrity generation (1985-2034) and checking (2060-2145): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/client/ns_turn_msg.c
- coturn 4.18.0 SHATYPE_DEFAULT definition (checked October 2026; lines 190-196): https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/client/ns_turn_msg_defs.h
- OpenSSL 3.5 openssl-dgst(1ssl) manual (checked October 2026 against the vendor page and the installed 3.5.5 manual; `-md5`, `-r` and stdin input): https://docs.openssl.org/3.5/man1/openssl-dgst/
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- livekit: LiveKit (v1.14.1)
- lk: livekit-cli (v2.18.2)
- coturn: coturn (4.18.0)
- dtls: coturn DTLS opt-in introduction (4.17.0)
- livekit-protocol: LiveKit protocol (a4f4b5c0c23f167d0c07de1e1d7652125882e73c)
- mediatransportutil: LiveKit mediatransportutil (6af81419a977af5ad942ae9e092b1c7c066414dd)
- livekit-docs: LiveKit documentation (unknown)
- curl: curl minimum write-out version (7.75.0)
- openssl-cli: OpenSSL CLI (3.0)
- openssl-dgst: OpenSSL dgst (3.5)
- livekit-ice: LiveKit ice fork (v4.4.8-warp.5)
- livekit-webrtc: LiveKit webrtc-pion fork (v4.2.25-warp.5)
- go: Go (go1.26.9)
- pion-mdns: Pion mDNS (v2.2.2)
- pion-transport: Pion transport (v5.1.5)

Claims (full source mapping in the JSON block below):

- livekit-ports (REASONED; livekit, mediatransportutil, livekit-docs): Signaling/API use 7880, RTC TCP 7881 and normal UDP media 50000-60000; development uses UDP mux 7882. mediatransportutil RTCConfig.Validate sets both UDP defaults only when neither udp_port nor port_range_start is set.
- livekit-bind (REASONED; livekit, mediatransportutil, livekit-ice, livekit-webrtc, go, pion-transport): With bind_addresses unset, signaling and enabled metrics and debug are wildcard. RTC sockets ignore it, but development mode can add it to rtc.ips, narrowing or widening UDP only (not mDNS). RTC TCP is wildcard; UDP range and mux sockets bind single addresses. STUN query sockets (use_ice_lite, use_external_ip, node_ip unset) are wildcard unless rtc.interfaces or rtc.ips is set. From code, not run.
- livekit-mdns (REASONED; livekit, mediatransportutil, livekit-ice, livekit-webrtc, pion-mdns, go, pion-transport): rtc.use_mdns is off by default. When it is set, each media connection also opens UDP 5353 for IPv4 and IPv6 on the wildcard address, which rtc.interfaces and rtc.ips do not narrow. If either open fails, the code logs an error and that connection continues with mDNS disabled. From code, not run.
- livekit-discovery (REASONED; livekit, mediatransportutil, go): The address discovery that rtc.use_external_ip runs at startup opens short-lived UDP sockets. Its first lookup passes no local address, so that lookup's socket is a wildcard one. From code, not run.
- livekit-turn (REASONED; livekit): Embedded TURN defaults off and needs explicit ports when enabled; it has its own turn.bind_addresses (default 0.0.0.0), which the top-level bind_addresses does not change. Defaults cap concurrent relay allocations per participant identity in a room at 24, and distinct peer IPs per allocation, a budget shared per client source address, at 32; 0 or less removes either cap.
- livekit-keys (REASONED; livekit, livekit-docs): Normal mode refuses an empty key map; API secrets sign HS256 room and administrative JWT grants.
- livekit-dev (REASONED; livekit): Development mode supplies devkey/secret when keys are empty and defaults signaling to loopback only when no bind is supplied.
- livekit-samples (REASONED; livekit): Guide advice: remove the sample key1/secret1 and key2/secret2 pairs from every effective key set.
- livekit-length (REASONED; livekit): Outside development, secrets shorter than 32 characters only log an error; generate long random secrets.
- livekit-grants (REASONED; livekit-docs): canPublish and canSubscribe default true; signing secrets mint any grant, so deliberately scope issued tokens.
- livekit-keyfile (REASONED; livekit): Guide advice: use key_file with service-owned mode 0600. World permissions reject startup, but group-readable 0640 passes the server check.
- livekit-tls (REASONED; livekit-docs, livekit): As the LiveKit deployment guide advises, front signaling with TLS/WSS; the guide describes no native signaling TLS and calls Serve.
- livekit-metrics (REASONED; livekit): Metrics start only when prometheus.port is set (deprecated prometheus_port maps to it; the sample config shows 6789), listen on the same bind_addresses as signaling, and are unauthenticated unless both prometheus.username and prometheus.password are set.
- livekit-debug (REASONED; livekit): Debug/pprof, goroutine and room routes lack grant checks and can use debug_handler.port, which listens on each top-level bind_addresses entry, as signaling does.
- livekit-turn-secret (REASONED; livekit): Embedded TURN derives credentials from the API secret.
- livekit-webhook (REASONED; livekit, livekit-protocol): For static webhook.urls, LiveKit signs webhook Authorization JWTs with webhook.api_key's secret; an extra webhook may use a different SigningKey and secret; the sha256 claim holds the base64 SHA-256 body hash; receivers verify both as webhook.Receive does.
- coturn-listeners (REASONED; coturn): STUN/TURN use UDP/TCP 3478 and TLS 5349; enabled interfaces are enumerated, not loopback-only.
- coturn-dtls (REASONED; dtls): DTLS on 5349 is opt-in since 4.17.0 and requires dtls.
- coturn-relays (REASONED; coturn): On-demand relay endpoints use min-port/max-port 49152-65535.
- coturn-cli (REASONED; coturn): CLI 5766 defaults off and uses loopback plus cli-password when enabled; use cli=false, since --no-cli retired in 4.18.0.
- coturn-admin (REASONED; coturn): Web admin 8080 defaults off/loopback and uses separate admin accounts. Guide advice: keep web-admin-listen-on-workers off.
- coturn-metrics (REASONED; coturn): Prometheus 9641 defaults off but binds wildcard without authentication when enabled. Guide advice: set prometheus-address=127.0.0.1.
- coturn-anonymous (REASONED; coturn): Stock example with no users and no credential mechanism permits anonymous allocation; static users imply long-term auth.
- coturn-longterm (REASONED; coturn): Guide advice: enable lt-cred-mech, a stable realm and generated user credentials; set certificate/key paths for TLS.
- coturn-static-key (REASONED; coturn): Static user=NAME:0xKEY keeps the clear password out of the config. Default derivation is unsalted MD5 of prepared user:realm:password; realm binding and offline guessing follow. Guide advice: protect the stored key as a credential.
- coturn-key-argv (REASONED; coturn): The reviewed 4.18.0 password-buffer trace for turnadmin -k finds only -p/--password argv input, copied and SASLprep-processed without argument erasure. No alternative input appears in these files; unprovided build files, helpers and libraries are outside the review.
- coturn-key-derivation (DEMONSTRATED; coturn, openssl-dgst): On 2026-11-15, the current form of the static-key block, run as a script in local Bash 5.3.9 with OpenSSL 3.5.5 and the password supplied on stdin, reproduced the key recorded for coturn 4.18.0's public example; this does not demonstrate TURN allocation or terminal echo suppression.
- coturn-secret (REASONED; coturn): Guide advice: for timed application credentials use use-auth-secret/static-auth-secret instead of static user lines; never distribute the shared secret.
- coturn-realm (REASONED; coturn): Missing realm warns rather than preventing startup. Guide advice: set it explicitly for either credential mode.
- coturn-encryption (REASONED; coturn, dtls): TLS availability does not require encryption: plaintext can use 3478 or 5349. no-tcp/no-udp remove plaintext. Guide advice: enable dtls for encrypted UDP clients.
- coturn-loopback (REASONED; coturn): Loopback peers are blocked unless allow-loopback-peers is set; leave it off.
- coturn-private (REASONED; coturn): RFC 1918 peers are not denied by default; explicitly deny all private ranges and enforce network controls.
- coturn-linklocal (REASONED; coturn): 4.18.0 scope checks reject IPv4 link-local and IPv6 link-local/ULA; explicit denies remain defense in depth across older/modified builds.
- coturn-multicast (REASONED; coturn): Multicast is permitted unless no-multicast-peers is set.
- coturn-exceptions (REASONED; coturn): allowed-peer-ip adds exceptions rather than establishing a default-deny allowlist.
- coturn-binding (REASONED; coturn): STUN Binding stays anonymous with TURN auth; secure-stun requests authenticated Binding.
- coturn-reflection (REASONED; coturn): Anonymous 401 challenges still reflect traffic; unauthorized-ratelimit defaults off and bounds it when enabled.
- coturn-rfc5780 (REASONED; coturn): RFC 5780 is disabled by default; leave this response-enlarging feature off.
- coturn-permissions (REASONED; coturn): Do not enable server-relay, which removes relay permission checks.
- turn-plaintext (REASONED; coturn): Plain TURN hides the long-term password itself but exposes usernames/metadata and enables offline guesses against weak passwords.
- verify-listeners (REASONED; livekit-docs, livekit, coturn): Inventory TCP/UDP and actual allocations: media/TURN may be public, signaling/admin/metrics must be restricted; separately test off-host reachability.
- verify-livekit (REASONED; livekit-docs, curl, livekit): Unauthenticated rtc/validate 401 only tests token requirement, not removal of a known signing key.
- verify-rotation (REASONED; livekit-docs, lk): Guide advice: accept an old-key token on an isolated fixture, reject that same unexpired correctly scoped token after rotation, and accept a new-key token.
- verify-extra (REASONED; livekit, livekit-docs): Separately probe metrics, debug routes/port and embedded TURN from untrusted networks; a healthy root path proves no protection.
- verify-allocation (REASONED; coturn): Anonymous Allocate must challenge with no relay address; valid throwaway credentials on a private plaintext fixture must allocate. Read output, not exit status.
- verify-peers (REASONED; coturn): Authenticated CreatePermission/ChannelBind to owned denied peers must return 403 with no traffic; cover denied ranges and both families.
- uclient-argv (REASONED; coturn): turnutils_uclient has only argv password inputs -w/-W at 4.18.0. Guide advice: use a prompted throwaway user, never a production password or -W shared secret.
- uclient-lifetime (REASONED; coturn): Run on a trusted host, remove the test user afterwards and omit -h, which keeps the password-bearing process alive indefinitely.
- lk-inputs (REASONED; lk): lk reads argv or environment credentials, not stdin; explicit project/subdomain outrank environment, which outranks local/default projects.
- lk-storage (REASONED; lk): Saved projects retain plaintext api_secret in ~/.livekit/cli-config.yaml, written 0600.
- lk-mint (REASONED; lk): Prompt and prefix environment assignments keep secrets out of argv/history but expose them to same-account/root environment readers; printed short-lived tokens are secrets.
- verify-tls (REASONED; coturn, openssl-cli): Fatal hostname/CA verification tests only TURN certificate/handshake; separately test plaintext rejection on 3478 and 5349.

````json
{
  "schema": 1,
  "checked": "2026-12-23",
  "documentation_checked": "2026-09",
  "body_sha256": "a30bb32c8b21796ea3542eb641c92354511c2cec3cc1da8ded5a7d2fc86d7ed5",
  "components": {
    "livekit": {
      "name": "LiveKit",
      "basis": "v1.14.1",
      "sources": {
        "s6c27fdc577eb": "https://raw.githubusercontent.com/livekit/livekit/v1.14.1/pkg/config/config.go",
        "s7e8dd566c7bf": "https://raw.githubusercontent.com/livekit/livekit/v1.14.1/cmd/server/main.go",
        "s943e24a820b4": "https://raw.githubusercontent.com/livekit/livekit/v1.14.1/config-sample.yaml",
        "s63d54cd3b9ea": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L336",
        "s12416a301b3d": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L159-L164",
        "sa04e228f0ae8": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L175-L187",
        "sbe8f8ddc0e72": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L269-L274",
        "s4007c845ee76": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/turn.go#L375-L385",
        "sa5e69d40a404": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/rtcservice.go#L149-L151",
        "sb70d4709b0a2": "https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L25",
        "s681a2dffcaff": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L107",
        "sb9df243deecb": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/wire_gen.go#L233-L242",
        "sdf1ea43c69b7": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go",
        "s204a39762d69": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L153-L168",
        "sc5dc5ec33590": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/server.go#L245-L276",
        "sea5eb0bd7cbd": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L656-L665",
        "se62d0adc3087": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/config/config.go#L790-L792",
        "s0d13b1c07e56": "https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L24",
        "s07dff59f2c83": "https://github.com/livekit/livekit/blob/v1.14.1/cmd/server/main.go#L211-L243",
        "s84f94ddf54c5": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/config.go#L72-L82",
        "s39ecc667f956": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/transport.go#L455-L500",
        "scb7abc117ecb": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/rtc/transport.go#L604",
        "s71f40ff1220c": "https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L3",
        "scdcec897803c": "https://github.com/livekit/livekit/blob/v1.14.1/go.mod#L185-L187",
        "s2688ae3dbe4c": "https://github.com/livekit/livekit/blob/v1.14.1/pkg/service/turn.go#L83-L84"
      }
    },
    "lk": {
      "name": "livekit-cli",
      "basis": "v2.18.2",
      "sources": {
        "sa42f9b5ed5d4": "https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/cmd/lk/utils.go",
        "s6a98a324f01b": "https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/cmd/lk/token.go",
        "sf8b161b60423": "https://raw.githubusercontent.com/livekit/livekit-cli/v2.18.2/pkg/config/config.go"
      }
    },
    "coturn": {
      "name": "coturn",
      "basis": "4.18.0",
      "sources": {
        "s58d0de8f7391": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnadmin",
        "sa6b17658f8ea": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/relay/mainrelay.c",
        "s1f4d6627e0b7": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/relay/userdb.c",
        "sb4bd08fc99f5": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/client/ns_turn_msg.c",
        "sf189fba0e419": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/client/ns_turn_msg_defs.h",
        "sc4178412962b": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/examples/etc/turnserver.conf",
        "s5ec265938c96": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnserver",
        "s0728ef023209": "https://github.com/coturn/coturn/releases/tag/4.18.0",
        "s7eb31b944cf1": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/server/ns_turn_server.c",
        "se7856434c3d0": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/src/apps/uclient/mainuclient.c",
        "s1942d0158590": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.h#L132",
        "s0e40b57274d6": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/mainuclient.c#L553-L554",
        "sdd3c00ef7290": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.c#L3109",
        "s414c246eed7f": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/uclient.c#L3132",
        "s6ba3cc5d04ea": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/mainuclient.c#L381",
        "sed853e8fb3e3": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/startuclient.c",
        "se9819d0c6412": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/startuclient.h",
        "s51a288a4b86e": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/session.h",
        "s790c96d8eed7": "https://github.com/coturn/coturn/blob/4.18.0/src/apps/uclient/CMakeLists.txt",
        "s0c57f0580b5c": "https://raw.githubusercontent.com/coturn/coturn/4.18.0/README.turnutils",
        "s3a76feb6f5e4": "https://github.com/coturn/coturn/blob/4.18.0/docker/coturn/turnserver.conf#L184"
      }
    },
    "dtls": {
      "name": "coturn DTLS opt-in introduction",
      "basis": "4.17.0",
      "sources": {
        "s24abe2486071": "https://github.com/coturn/coturn/releases/tag/4.17.0"
      }
    },
    "livekit-protocol": {
      "name": "LiveKit protocol",
      "basis": "a4f4b5c0c23f167d0c07de1e1d7652125882e73c",
      "sources": {
        "sd50b1ad9e41a": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/notifier.go#L29-L101",
        "sa72bd7b593dd": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/notifier.go#L129-L153",
        "sc6a2c5977854": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/resource_url_notifier.go#L215-L230",
        "se37eb66231a5": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/resource_url_notifier.go#L358-L385",
        "s56e3ca89a351": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/consts.go#L24-L33",
        "s7bf1e6a499b7": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/webhook/verifier.go#L31-L66",
        "s8ecd81813f58": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/verifier.go#L27-L84",
        "s7fcefd30e452": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/accesstoken.go#L188-L199",
        "s34f549cb9c10": "https://github.com/livekit/protocol/blob/a4f4b5c0c23f167d0c07de1e1d7652125882e73c/auth/grants.go#L175-L177"
      }
    },
    "mediatransportutil": {
      "name": "LiveKit mediatransportutil",
      "basis": "6af81419a977af5ad942ae9e092b1c7c066414dd",
      "sources": {
        "s882005c97f85": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/config.go#L103-L113",
        "s0c226e4eb83d": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L69-L83",
        "s6c0ab0c74acc": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L91-L116",
        "s890d0bc379f0": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L127-L171",
        "s687d41b08d36": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L178-L199",
        "s971a0c6c73a8": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L223-L235",
        "s97972bed90eb": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L435-L451",
        "sae1921291195": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L474-L516",
        "sc2cca0b6c65e": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/config.go#L115-L129",
        "s9715ed69aa34": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L92-L133",
        "s7f8196e2569c": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L457-L473",
        "sd448ef178152": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/ip.go#L231-L261",
        "s5e5c2660b0a0": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/transport/createmux.go#L35-L58",
        "sdaa313f29794": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/transport/ip.go#L44-L88",
        "s5c1bb43b362d": "https://github.com/livekit/mediatransportutil/blob/6af81419a977af5ad942ae9e092b1c7c066414dd/pkg/rtcconfig/webrtc_config.go#L85-L87"
      }
    },
    "livekit-docs": {
      "name": "LiveKit documentation",
      "basis": "unknown",
      "sources": {
        "s66f19d919eb5": "https://docs.livekit.io/transport/self-hosting/ports-firewall/",
        "sb6a31fba4f62": "https://docs.livekit.io/frontends/reference/tokens-grants/",
        "s38432c6e3577": "https://docs.livekit.io/transport/self-hosting/deployment/"
      }
    },
    "curl": {
      "name": "curl minimum write-out version",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    },
    "openssl-cli": {
      "name": "OpenSSL CLI",
      "basis": "3.0",
      "sources": {
        "s00aaf106164f": "https://docs.openssl.org/3.0/man1/openssl-s_client/"
      }
    },
    "openssl-dgst": {
      "name": "OpenSSL dgst",
      "basis": "3.5",
      "sources": {
        "sd33a4ae3d052": "https://docs.openssl.org/3.5/man1/openssl-dgst/"
      }
    },
    "livekit-ice": {
      "name": "LiveKit ice fork",
      "basis": "v4.4.8-warp.5",
      "sources": {
        "s06a150a01a64": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L371-L383",
        "s7a5fd9d3bdc4": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L418-L428",
        "se6a0d151a07e": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L473-L478",
        "s81926252fcb3": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/gather.go#L870-L1006",
        "s63a49d2aa879": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/net.go#L79-L118",
        "sdb05477f405b": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/net.go#L137-L139",
        "s6c34a4ddb408": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent_config.go#L65-L67",
        "s344b2deccf23": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent.go#L391",
        "sbc55c832a3a9": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent_config.go#L325-L329",
        "se61e1b8b1f32": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/agent.go#L504-L516",
        "s425510ac8a7a": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/mdns.go#L53-L108",
        "s6169b58a01d3": "https://github.com/livekit/ice/blob/v4.4.8-warp.5/mdns.go#L17-L31"
      }
    },
    "livekit-webrtc": {
      "name": "LiveKit webrtc-pion fork",
      "basis": "v4.2.25-warp.5",
      "sources": {
        "sd6accee4ac8b": "https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L214-L228",
        "s2b357cd0c054": "https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L250-L265",
        "sd6f47a6b7966": "https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L189-L193",
        "s95ac933be3af": "https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/icegatherer.go#L241-L248",
        "sbc4e7c17f02f": "https://github.com/livekit/webrtc-pion/blob/v4.2.25-warp.5/settingengine.go#L60"
      }
    },
    "go": {
      "name": "Go",
      "basis": "go1.26.9",
      "sources": {
        "s63a7dd061160": "https://github.com/golang/go/blob/go1.26.9/src/net/tcpsock.go#L445-L447",
        "s9962d136dde3": "https://github.com/golang/go/blob/go1.26.9/src/net/udpsock.go#L315-L319",
        "sae2be154628e": "https://github.com/golang/go/blob/go1.26.9/src/net/sock_posix.go#L181-L203"
      }
    },
    "pion-mdns": {
      "name": "Pion mDNS",
      "basis": "v2.2.2",
      "sources": {
        "sabb5cceb4516": "https://github.com/pion/mdns/blob/v2.2.2/config.go#L22-L30"
      }
    },
    "pion-transport": {
      "name": "Pion transport",
      "basis": "v5.1.5",
      "sources": {
        "saa7d217c33f1": "https://github.com/pion/transport/blob/v5.1.5/stdnet/net.go#L101-L108"
      }
    }
  },
  "claims": {
    "livekit-ports": {"text": "Signaling/API use 7880, RTC TCP 7881 and normal UDP media 50000-60000; development uses UDP mux 7882. mediatransportutil RTCConfig.Validate sets both UDP defaults only when neither udp_port nor port_range_start is set.", "components": ["livekit", "mediatransportutil", "livekit-docs"], "sources": ["livekit:sea5eb0bd7cbd", "livekit:se62d0adc3087", "livekit:s0d13b1c07e56", "mediatransportutil:s882005c97f85", "livekit-docs:s66f19d919eb5"], "status": "REASONED"},
    "livekit-bind": {"text": "With bind_addresses unset, signaling and enabled metrics and debug are wildcard. RTC sockets ignore it, but development mode can add it to rtc.ips, narrowing or widening UDP only (not mDNS). RTC TCP is wildcard; UDP range and mux sockets bind single addresses. STUN query sockets (use_ice_lite, use_external_ip, node_ip unset) are wildcard unless rtc.interfaces or rtc.ips is set. From code, not run.", "components": ["livekit", "mediatransportutil", "livekit-ice", "livekit-webrtc", "go", "pion-transport"], "sources": ["livekit:sc5dc5ec33590", "livekit:sea5eb0bd7cbd", "livekit:s07dff59f2c83", "livekit:s84f94ddf54c5", "livekit:s39ecc667f956", "livekit:scb7abc117ecb", "livekit:s71f40ff1220c", "livekit:scdcec897803c", "mediatransportutil:s0c226e4eb83d", "mediatransportutil:s6c0ab0c74acc", "mediatransportutil:s890d0bc379f0", "mediatransportutil:s687d41b08d36", "mediatransportutil:s971a0c6c73a8", "mediatransportutil:s97972bed90eb", "mediatransportutil:s5e5c2660b0a0", "mediatransportutil:sdaa313f29794", "mediatransportutil:sae1921291195", "livekit-ice:s06a150a01a64", "livekit-ice:s7a5fd9d3bdc4", "livekit-ice:se6a0d151a07e", "livekit-ice:s81926252fcb3", "livekit-ice:s63a49d2aa879", "livekit-ice:sdb05477f405b", "livekit-ice:s6c34a4ddb408", "livekit-webrtc:sd6accee4ac8b", "livekit-webrtc:s2b357cd0c054", "go:s63a7dd061160", "go:s9962d136dde3", "livekit-ice:s344b2deccf23", "livekit-ice:sbc55c832a3a9", "livekit-webrtc:sd6f47a6b7966", "pion-transport:saa7d217c33f1"], "status": "REASONED"},
    "livekit-mdns": {"text": "rtc.use_mdns is off by default. When it is set, each media connection also opens UDP 5353 for IPv4 and IPv6 on the wildcard address, which rtc.interfaces and rtc.ips do not narrow. If either open fails, the code logs an error and that connection continues with mDNS disabled. From code, not run.", "components": ["livekit", "mediatransportutil", "livekit-ice", "livekit-webrtc", "pion-mdns", "go", "pion-transport"], "sources": ["livekit:sea5eb0bd7cbd", "livekit-ice:se61e1b8b1f32", "livekit-ice:s425510ac8a7a", "livekit-ice:s6169b58a01d3", "livekit-webrtc:sbc4e7c17f02f", "livekit-webrtc:s95ac933be3af", "mediatransportutil:s5c1bb43b362d", "pion-mdns:sabb5cceb4516", "go:sae2be154628e", "pion-transport:saa7d217c33f1"], "status": "REASONED"},
    "livekit-discovery": {"text": "The address discovery that rtc.use_external_ip runs at startup opens short-lived UDP sockets. Its first lookup passes no local address, so that lookup's socket is a wildcard one. From code, not run.", "components": ["livekit", "mediatransportutil", "go"], "sources": ["livekit:se62d0adc3087", "mediatransportutil:sc2cca0b6c65e", "mediatransportutil:s9715ed69aa34", "mediatransportutil:s7f8196e2569c", "mediatransportutil:sd448ef178152", "go:s9962d136dde3"], "status": "REASONED"},
    "livekit-turn": {"text": "Embedded TURN defaults off and needs explicit ports when enabled; it has its own turn.bind_addresses (default 0.0.0.0), which the top-level bind_addresses does not change. Defaults cap concurrent relay allocations per participant identity in a room at 24, and distinct peer IPs per allocation, a budget shared per client source address, at 32; 0 or less removes either cap.", "components": ["livekit"], "sources": ["livekit:s943e24a820b4", "livekit:sdf1ea43c69b7", "livekit:s2688ae3dbe4c"], "status": "REASONED"},
    "livekit-keys": {"text": "Normal mode refuses an empty key map; API secrets sign HS256 room and administrative JWT grants.", "components": ["livekit", "livekit-docs"], "sources": ["livekit:s6c27fdc577eb", "livekit-docs:sb6a31fba4f62"], "status": "REASONED"},
    "livekit-dev": {"text": "Development mode supplies devkey/secret when keys are empty and defaults signaling to loopback only when no bind is supplied.", "components": ["livekit"], "sources": ["livekit:s7e8dd566c7bf"], "status": "REASONED"},
    "livekit-samples": {"text": "Guide advice: remove the sample key1/secret1 and key2/secret2 pairs from every effective key set.", "components": ["livekit"], "sources": ["livekit:s943e24a820b4"], "status": "REASONED"},
    "livekit-length": {"text": "Outside development, secrets shorter than 32 characters only log an error; generate long random secrets.", "components": ["livekit"], "sources": ["livekit:s6c27fdc577eb"], "status": "REASONED"},
    "livekit-grants": {"text": "canPublish and canSubscribe default true; signing secrets mint any grant, so deliberately scope issued tokens.", "components": ["livekit-docs"], "sources": ["livekit-docs:sb6a31fba4f62"], "status": "REASONED"},
    "livekit-keyfile": {"text": "Guide advice: use key_file with service-owned mode 0600. World permissions reject startup, but group-readable 0640 passes the server check.", "components": ["livekit"], "sources": ["livekit:s6c27fdc577eb"], "status": "REASONED"},
    "livekit-tls": {"text": "As the LiveKit deployment guide advises, front signaling with TLS/WSS; the guide describes no native signaling TLS and calls Serve.", "components": ["livekit-docs", "livekit"], "sources": ["livekit-docs:s38432c6e3577", "livekit:s63d54cd3b9ea"], "status": "REASONED"},
    "livekit-metrics": {"text": "Metrics start only when prometheus.port is set (deprecated prometheus_port maps to it; the sample config shows 6789), listen on the same bind_addresses as signaling, and are unauthenticated unless both prometheus.username and prometheus.password are set.", "components": ["livekit"], "sources": ["livekit:s6c27fdc577eb", "livekit:s943e24a820b4", "livekit:s12416a301b3d", "livekit:s204a39762d69", "livekit:sc5dc5ec33590", "livekit:sdf1ea43c69b7"], "status": "REASONED"},
    "livekit-debug": {"text": "Debug/pprof, goroutine and room routes lack grant checks and can use debug_handler.port, which listens on each top-level bind_addresses entry, as signaling does.", "components": ["livekit"], "sources": ["livekit:s6c27fdc577eb", "livekit:s943e24a820b4", "livekit:sa04e228f0ae8", "livekit:sbe8f8ddc0e72"], "status": "REASONED"},
    "livekit-turn-secret": {"text": "Embedded TURN derives credentials from the API secret.", "components": ["livekit"], "sources": ["livekit:s943e24a820b4", "livekit:s4007c845ee76"], "status": "REASONED"},
    "livekit-webhook": {"text": "For static webhook.urls, LiveKit signs webhook Authorization JWTs with webhook.api_key's secret; an extra webhook may use a different SigningKey and secret; the sha256 claim holds the base64 SHA-256 body hash; receivers verify both as webhook.Receive does.", "components": ["livekit", "livekit-protocol"], "sources": ["livekit:s681a2dffcaff", "livekit:sb70d4709b0a2", "livekit:sb9df243deecb", "livekit-protocol:sd50b1ad9e41a", "livekit-protocol:sa72bd7b593dd", "livekit-protocol:sc6a2c5977854", "livekit-protocol:se37eb66231a5", "livekit-protocol:s56e3ca89a351", "livekit-protocol:s7bf1e6a499b7", "livekit-protocol:s8ecd81813f58", "livekit-protocol:s7fcefd30e452", "livekit-protocol:s34f549cb9c10"], "status": "REASONED"},
    "coturn-listeners": {"text": "STUN/TURN use UDP/TCP 3478 and TLS 5349; enabled interfaces are enumerated, not loopback-only.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-dtls": {"text": "DTLS on 5349 is opt-in since 4.17.0 and requires dtls.", "components": ["dtls"], "sources": ["dtls:s24abe2486071"], "status": "REASONED"},
    "coturn-relays": {"text": "On-demand relay endpoints use min-port/max-port 49152-65535.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-cli": {"text": "CLI 5766 defaults off and uses loopback plus cli-password when enabled; use cli=false, since --no-cli retired in 4.18.0.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96", "coturn:s0728ef023209"], "status": "REASONED"},
    "coturn-admin": {"text": "Web admin 8080 defaults off/loopback and uses separate admin accounts. Guide advice: keep web-admin-listen-on-workers off.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-metrics": {"text": "Prometheus 9641 defaults off but binds wildcard without authentication when enabled. Guide advice: set prometheus-address=127.0.0.1.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-anonymous": {"text": "Stock example with no users and no credential mechanism permits anonymous allocation; static users imply long-term auth.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96", "coturn:s3a76feb6f5e4"], "status": "REASONED"},
    "coturn-longterm": {"text": "Guide advice: enable lt-cred-mech, a stable realm and generated user credentials; set certificate/key paths for TLS.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-static-key": {"text": "Static user=NAME:0xKEY keeps the clear password out of the config. Default derivation is unsalted MD5 of prepared user:realm:password; realm binding and offline guessing follow. Guide advice: protect the stored key as a credential.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:sa6b17658f8ea", "coturn:s1f4d6627e0b7", "coturn:sb4bd08fc99f5", "coturn:sf189fba0e419"], "status": "REASONED"},
    "coturn-key-argv": {"text": "The reviewed 4.18.0 password-buffer trace for turnadmin -k finds only -p/--password argv input, copied and SASLprep-processed without argument erasure. No alternative input appears in these files; unprovided build files, helpers and libraries are outside the review.", "components": ["coturn"], "sources": ["coturn:s58d0de8f7391", "coturn:sa6b17658f8ea", "coturn:s1f4d6627e0b7", "coturn:sb4bd08fc99f5"], "status": "REASONED"},
    "coturn-key-derivation": {"text": "On 2026-11-15, the current form of the static-key block, run as a script in local Bash 5.3.9 with OpenSSL 3.5.5 and the password supplied on stdin, reproduced the key recorded for coturn 4.18.0's public example; this does not demonstrate TURN allocation or terminal echo suppression.", "components": ["coturn", "openssl-dgst"], "sources": ["coturn:sc4178412962b", "coturn:sb4bd08fc99f5", "openssl-dgst:sd33a4ae3d052"], "status": "DEMONSTRATED", "evidence": "on 2026-11-15 the current form, run as a script with `bash --noprofile --norc` in local Bash 5.3.9 with OpenSSL 3.5.5, with the user and realm substituted and the password piped on stdin, reproduced `user=ninefingers:0xbc807ee29df3c9ffa736523fb2c4e8ee`, the entry recorded here for coturn 4.18.0's public example in `examples/etc/turnserver.conf` lines 383-390."},
    "coturn-secret": {"text": "Guide advice: for timed application credentials use use-auth-secret/static-auth-secret instead of static user lines; never distribute the shared secret.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-realm": {"text": "Missing realm warns rather than preventing startup. Guide advice: set it explicitly for either credential mode.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-encryption": {"text": "TLS availability does not require encryption: plaintext can use 3478 or 5349. no-tcp/no-udp remove plaintext. Guide advice: enable dtls for encrypted UDP clients.", "components": ["coturn", "dtls"], "sources": ["coturn:sc4178412962b", "coturn:s5ec265938c96", "dtls:s24abe2486071"], "status": "REASONED"},
    "coturn-loopback": {"text": "Loopback peers are blocked unless allow-loopback-peers is set; leave it off.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s7eb31b944cf1"], "status": "REASONED"},
    "coturn-private": {"text": "RFC 1918 peers are not denied by default; explicitly deny all private ranges and enforce network controls.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s7eb31b944cf1"], "status": "REASONED"},
    "coturn-linklocal": {"text": "4.18.0 scope checks reject IPv4 link-local and IPv6 link-local/ULA; explicit denies remain defense in depth across older/modified builds.", "components": ["coturn"], "sources": ["coturn:s7eb31b944cf1"], "status": "REASONED"},
    "coturn-multicast": {"text": "Multicast is permitted unless no-multicast-peers is set.", "components": ["coturn"], "sources": ["coturn:sc4178412962b", "coturn:s7eb31b944cf1"], "status": "REASONED"},
    "coturn-exceptions": {"text": "allowed-peer-ip adds exceptions rather than establishing a default-deny allowlist.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96", "coturn:s7eb31b944cf1"], "status": "REASONED"},
    "coturn-binding": {"text": "STUN Binding stays anonymous with TURN auth; secure-stun requests authenticated Binding.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-reflection": {"text": "Anonymous 401 challenges still reflect traffic; unauthorized-ratelimit defaults off and bounds it when enabled.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-rfc5780": {"text": "RFC 5780 is disabled by default; leave this response-enlarging feature off.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "coturn-permissions": {"text": "Do not enable server-relay, which removes relay permission checks.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "turn-plaintext": {"text": "Plain TURN hides the long-term password itself but exposes usernames/metadata and enables offline guesses against weak passwords.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96"], "status": "REASONED"},
    "verify-listeners": {"text": "Inventory TCP/UDP and actual allocations: media/TURN may be public, signaling/admin/metrics must be restricted; separately test off-host reachability.", "components": ["livekit-docs", "livekit", "coturn"], "sources": ["livekit-docs:s66f19d919eb5", "livekit:s943e24a820b4", "livekit:sdf1ea43c69b7", "coturn:s5ec265938c96"], "status": "REASONED", "verify": [1]},
    "verify-livekit": {"text": "Unauthenticated rtc/validate 401 only tests token requirement, not removal of a known signing key.", "components": ["livekit-docs", "curl", "livekit"], "sources": ["livekit-docs:sb6a31fba4f62", "curl:s2b2686afaf41", "livekit:sa5e69d40a404"], "status": "REASONED", "verify": [2]},
    "verify-rotation": {"text": "Guide advice: accept an old-key token on an isolated fixture, reject that same unexpired correctly scoped token after rotation, and accept a new-key token.", "components": ["livekit-docs", "lk"], "sources": ["livekit-docs:sb6a31fba4f62", "lk:s6a98a324f01b"], "status": "REASONED", "verify": [4]},
    "verify-extra": {"text": "Separately probe metrics, debug routes/port and embedded TURN from untrusted networks; a healthy root path proves no protection.", "components": ["livekit", "livekit-docs"], "sources": ["livekit:s943e24a820b4", "livekit-docs:s66f19d919eb5"], "status": "REASONED"},
    "verify-allocation": {"text": "Anonymous Allocate must challenge with no relay address; valid throwaway credentials on a private plaintext fixture must allocate. Read output, not exit status.", "components": ["coturn"], "sources": ["coturn:s5ec265938c96", "coturn:s0c57f0580b5c"], "status": "REASONED", "verify": [3]},
    "verify-peers": {"text": "Authenticated CreatePermission/ChannelBind to owned denied peers must return 403 with no traffic; cover denied ranges and both families.", "components": ["coturn"], "sources": ["coturn:s7eb31b944cf1", "coturn:s0c57f0580b5c"], "status": "REASONED", "verify": [3]},
    "uclient-argv": {"text": "turnutils_uclient has only argv password inputs -w/-W at 4.18.0. Guide advice: use a prompted throwaway user, never a production password or -W shared secret.", "components": ["coturn"], "sources": ["coturn:se7856434c3d0", "coturn:s1942d0158590", "coturn:s0e40b57274d6", "coturn:sdd3c00ef7290", "coturn:s414c246eed7f", "coturn:s6ba3cc5d04ea", "coturn:sed853e8fb3e3", "coturn:se9819d0c6412", "coturn:s51a288a4b86e", "coturn:s790c96d8eed7"], "status": "REASONED", "verify": [3]},
    "uclient-lifetime": {"text": "Run on a trusted host, remove the test user afterwards and omit -h, which keeps the password-bearing process alive indefinitely.", "components": ["coturn"], "sources": ["coturn:s0c57f0580b5c"], "status": "REASONED", "verify": [3]},
    "lk-inputs": {"text": "lk reads argv or environment credentials, not stdin; explicit project/subdomain outrank environment, which outranks local/default projects.", "components": ["lk"], "sources": ["lk:sa42f9b5ed5d4"], "status": "REASONED"},
    "lk-storage": {"text": "Saved projects retain plaintext api_secret in ~/.livekit/cli-config.yaml, written 0600.", "components": ["lk"], "sources": ["lk:sf8b161b60423"], "status": "REASONED"},
    "lk-mint": {"text": "Prompt and prefix environment assignments keep secrets out of argv/history but expose them to same-account/root environment readers; printed short-lived tokens are secrets.", "components": ["lk"], "sources": ["lk:sa42f9b5ed5d4", "lk:s6a98a324f01b"], "status": "REASONED", "verify": [4]},
    "verify-tls": {"text": "Fatal hostname/CA verification tests only TURN certificate/handshake; separately test plaintext rejection on 3478 and 5349.", "components": ["coturn", "openssl-cli"], "sources": ["coturn:sc4178412962b", "openssl-cli:s00aaf106164f"], "status": "REASONED", "verify": [5]}
  }
}
````
<!-- version-basis:end -->
