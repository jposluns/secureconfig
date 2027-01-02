# Post-quantum key exchange for TLS and SSH

Post-quantum key exchange agrees the keys for a TLS or SSH session with ML-KEM, either alone or combined with a classical elliptic-curve exchange, or, in SSH, with `sntrup761` combined with X25519, to counter the "store now, decrypt later" risk described below. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and pure ML-KEM key exchange is an approved option, not a defect. This guide helps your AI assistant review the post-quantum key exchange settings of OpenSSL, Go, nginx, HAProxy, Caddy, Traefik, OpenSSH and cloudflared, check the group or key exchange that a new connection to an endpoint you run actually negotiates, where that endpoint exposes it, and replace the P-256 and Ed25519 keys and certificate chains that have an end date.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/post-quantum.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against OpenSSL source and manuals openssl-4.1.1, Go crypto/tls source go1.27.5, Go 1.27 release notes go1.27, Go 1.26 release notes go1.26, Caddy go.mod v2.11.9, Traefik go.mod and manual v3.8.3, nginx source release-1.31.11, and HAProxy configuration manual v3.5.2, plus 20 more recorded bases; 2 further sources are pinned to a commit and 2 carry no recorded version. Metadata reviewed 2027-01-01; documentation checked December 2026. The guide records 25 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

OpenSSH warns when a connection negotiates key agreement that is not post-quantum because of the risk of "store now, decrypt later" attacks ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1)). As this guide reads that risk, an adversary can record encrypted traffic today and decrypt it later, and key exchange is what protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form, and gives signatures and certificates a dated action list (section 8).

For migration timelines and governance, use grc's [post-quantum roadmap](https://github.com/jposluns/grc_library/blob/d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb/security/roadmap-post-quantum-cryptography.md) at commit d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb; it is the governance source, and this guide restates nothing from it. For dates under NIST standards, use [NIST's transition page](https://csrc.nist.gov/projects/crypto-transitions/timelines), last updated on 30 December 2026. This guide has not checked whether that roadmap commit carries those newer dates. Each step names the release its sources were read at, and section 9 explains why that release still needs an advisory check.

## 1. TLS with OpenSSL 4.1.1

Run an OpenSSL that still gets fixes: 4.1 until 23 November 2027, 4.0 until 14 May 2027, or the long-term release 3.5 until 8 April 2030. The same page lists 3.0 as no longer supported ([OpenSSL release strategy](https://openssl-library.org/policies/releasestrat/index.html)). The three hybrid groups below are published as an RFC ([RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.txt)).

OpenSSL added ML-KEM in 3.5, together with three hybrid ECDH and post-quantum TLS groups, `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418)). OpenSSL 3.5 also changed the default supported groups to include and prefer hybrid groups, with default key shares for `X25519MLKEM768` and `X25519` ([OpenSSL 3.5 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645)).

At openssl-4.1.1 the built-in `DEFAULT` list starts with a tuple of `X25519MLKEM768`, `SecP256r1MLKEM768` and `curveSM2MLKEM768`, followed by a classical tuple of `X25519` and `secp256r1`, and marks `X25519MLKEM768` and `X25519` for predicted key shares ([default list](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215); [list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). A TLS 1.3 server works through its tuples in order and uses a group from the first tuple the client supports, asking the client for a new key share with a HelloRetryRequest when it has to ([server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)). As this guide's reading of those lines, software linked against OpenSSL 4.1.1 that does not override the group list offers and prefers the hybrid groups of that first tuple that its build implements. `SecP384r1MLKEM1024` is implemented but sits outside `DEFAULT` ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418); [default list](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215)), so as this guide's reading it is offered only by a list that names it. Whether a group is known can depend on how OpenSSL was compiled and which providers are loaded ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)), so the work is to keep that default and to confirm the negotiated group on a new connection (section 10).

If you do set a list, the syntax at openssl-4.1.1 is `:` between groups, `/` between tuples, `*` before a group to send a predicted key share, `?` before a group to skip it when the build lacks it, `-` before a group to remove it, and `DEFAULT` for the built-in list ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). OpenSSL 3.3 added the `?` prefix, and OpenSSL 3.5 added tuples, the `*` and `-` prefixes and `DEFAULT`, so a list that uses them needs that version or later ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407)). An unknown name without `?` makes the whole list fail to parse. Groups prepended to `DEFAULT` with `:` join its first tuple, and groups appended with `:` join its last. As this guide's advice, build on `DEFAULT` rather than writing a full list, so that a later change to OpenSSL's defaults still reaches you.

A full list is the choice when you must leave P-256 out, because `DEFAULT` holds it. Put the hybrids in the first tuple and P-384 first in the second, for example `X25519MLKEM768:?SecP256r1MLKEM768:?SecP384r1MLKEM1024/P-384:X25519` (not run). NIST deprecates P-256 now and disallows it after 31 December 2027 ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)). Append `:P-256` only for an old client that offers nothing else: TLS 1.3 requires P-256 and only recommends X25519 ([RFC 9846](https://www.rfc-editor.org/rfc/rfc9846.txt), section 9.1). Remove it by that date if you follow NIST, and then ask whoever checks your compliance about plain `X25519` as well, because that curve is also under 384 bits. The classical names do not protect against quantum computers, so remove them too once every client supports a hybrid (this guide's advice).

OpenSSL notes that in rare cases the larger ClientHello produced by the default `X25519MLKEM768` key share no longer fits in one TCP segment, and faulty firewall software then breaks the handshake ([key share note](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179)). Its remedy is to prepend `?X25519MLKEM768:` without `*` to `DEFAULT`, as in `?X25519MLKEM768:DEFAULT`, so that the group's own entry in `DEFAULT` is ignored as a duplicate together with its key share prediction, and the group is used only after a HelloRetryRequest from a server that expects it. In a list you write without `DEFAULT`, put `*` before each group whose key share you want sent, because a list with no `*` anywhere sends a key share for its leftmost valid group ([key shares](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L191-L196)). As this guide's advice, apply that remedy only on a client where you have seen the failure.

nginx and HAProxy call this setting a curve list; in OpenSSL the curve functions are synonyms for the group functions ([synonyms](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302)). `openssl list -tls1_3 -tls-groups` prints the IANA names of the TLS 1.3 groups that an OpenSSL build implements ([openssl list](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224)), and the Verify section uses it.

## 2. Go crypto/tls, Caddy and Traefik

In Go 1.27.5, a `tls.Config` whose `CurvePreferences` is empty uses the default, which includes the `X25519MLKEM768` hybrid exchange from Go 1.24 and the `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` hybrid exchanges from Go 1.26 ([CurvePreferences](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828); [Go 1.26 release notes](https://go.dev/doc/go1.26)). Go 1.27.5 also changed the classical order behind the hybrids to P-384, P-521, X25519 and P-256 ([defaults](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50)); [go.md](go.md) says what that changes for a client. Run Go 1.27.5 or later, or 1.26.12 or later on the 1.26 branch, because both have security fixes in `net/http` and other packages ([Go release history](https://go.dev/doc/devel/release)). In Go 1.27.5, the `GODEBUG` setting `tlsmlkem=0` removes all three hybrids from the default list, and `tlssecpmlkem=0` removes the two NIST-curve hybrids from the default list ([defaults](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50); [GODEBUG table](https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69)). Go 1.27 limits both settings to that default, so hybrid exchanges listed explicitly in `CurvePreferences` stay enabled even when either is set ([Go 1.27 release notes](https://go.dev/doc/go1.27)). Go 1.27 added `MLKEM1024` on its own, which is not in the default and is enabled only by adding it to `CurvePreferences` ([Go 1.27 release notes](https://go.dev/doc/go1.27)).

For a Go service you build, use Go 1.26 or later and either leave `CurvePreferences` empty or include a hybrid exchange in it (recommended); only with Go 1.27 or later may that list hold `MLKEM1024` instead (an approved option), because Go 1.27 is the release that added it ([Go 1.27 release notes](https://go.dev/doc/go1.27)). The hybrid and ML-KEM exchanges are used only with TLS 1.3, and when FIPS 140 mode is required Go also drops every key exchange outside its FIPS list ([supportsCurve](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1298-L1323)), so keep TLS 1.3 enabled and confirm the negotiated group under the service's real settings (section 10). Keep `tlsmlkem=0` and `tlssecpmlkem=0` out of the service's environment, out of `godebug` entries in its `go.mod` and out of `//go:debug` comments in its source, the two places in a module where the Go 1.27 release notes say a `GODEBUG` setting can appear ([Go 1.27 release notes](https://go.dev/doc/go1.27)). When relying on Go's default list, check the effective `tlsmlkem` and `tlssecpmlkem` settings and confirm the negotiated group. The Go 1.27.5 defaults suppress all three hybrids with `tlsmlkem=0` and suppress the two NIST-curve hybrids with `tlssecpmlkem=0` ([defaults](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50); [GODEBUG table](https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69)). With Go 1.27 or later you can also list the hybrid exchanges explicitly in `CurvePreferences`, which Go 1.27 keeps enabled whatever those two settings say ([Go 1.27 release notes](https://go.dev/doc/go1.27)).

Caddy v2.11.9's `go.mod` declares `go 1.26.0` and Traefik v3.8.3's declares `go 1.27.0` ([Caddy go.mod](https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3); [Traefik go.mod](https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3)). As this guide's reading, that line names a Go version for the module and does not record which toolchain built the binary you run, so the Go defaults above reach Caddy or Traefik only when such a toolchain built the binary and the program leaves the list empty. Traefik's manual says that it uses the Go defaults while `curvePreferences` is unset ([Traefik TLS options](https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229)). Caddy's manual recommends leaving its `curves` setting alone ([Caddy tls](https://caddyserver.com/docs/caddyfile/directives/tls)). The file published as Caddy v2.11.9 for Linux on amd64 was built with Go 1.27.3, so it lacks the security fixes of Go 1.27.4 and 1.27.5; [caddy.md](caddy.md) has the command that shows this and the ways out. Confirm which Go toolchain built your Caddy or Traefik binary, read its own documentation for any curve or group setting, and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of its service or container environment.

## 3. nginx 1.31.11

On the 1.31 branch, run nginx 1.31.11 or later; on the 1.30 branch, or on an older branch without a fixed package, run 1.30.9 or later. Both fix the same six security flaws, one of which can crash a worker process on TLS 1.3 connections ([nginx 1.31.11](https://github.com/nginx/nginx/releases/tag/release-1.31.11)). A distribution package can carry the fixes under an older number ([nginx.md](nginx.md)).

nginx 1.31.11 inherits `ssl_ecdh_curve` from the enclosing configuration and falls back to `auto` when neither level specifies a value ([default](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22); [merge](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728)). On a build with the OpenSSL curve-list API, `auto` leaves the group list untouched at this step. An explicit list goes to `SSL_CTX_set1_curves_list`, and nginx reports an error if the library rejects it ([ngx_ssl_ecdh_curve](https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803)). The older single-curve branch uses `prime256v1` for `auto` ([both branches](https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818)). On the OpenSSL 3.5 or later builds covered here, remove a classical-only list such as `ssl_ecdh_curve X25519:P-256;` at every level, or set `ssl_ecdh_curve auto;` where one would be inherited. nginx applies any `ssl_conf_command` settings after this step ([setup order](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967)), so review them and confirm the negotiated group on a new connection (section 10).

If you must set a list, put the hybrid groups in their own first tuple so that the server chooses them whenever the client supports them, for example `ssl_ecdh_curve X25519MLKEM768:?SecP256r1MLKEM768:?SecP384r1MLKEM1024/P-384:X25519;` (not run). Append `:P-256` only for an old client (section 1). Its `X25519MLKEM768` has no `?` prefix, so on a build without that group OpenSSL rejects the list and nginx reports the error instead of silently keeping only the classical tuple ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167); [server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)).

## 4. HAProxy 3.5.2

If you run HAProxy 3.5.0 or 3.5.1, update to 3.5.2 or later: both later releases fix major bugs in HTTP/2, QUIC and HTTP header rewriting ([HAProxy 3.5 change log](https://www.haproxy.org/download/3.5/src/CHANGELOG)).

HAProxy 3.5.2 sets the group list with the `curves` keyword on a `bind` line, or with `ssl-default-bind-curves` in the global section, as a colon-delimited list of names, and ignores the `ecdhe` parameter once `curves` is set ([bind curves](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18715-L18721); [global default](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3698-L3703)). The manual's example is `X25519:P-256`, and the manual at v3.5.2 names no ML-KEM group. Both keywords are available only when HAProxy was built with OpenSSL support, so confirm that the HAProxy you run, with the TLS library it was built against, accepts a hybrid name such as `X25519MLKEM768` before you rely on it, for example `curves X25519MLKEM768:P-384:X25519` on a test `bind` line (not run). Append `:P-256` only for an old client (section 1).

The `ssl_fc_curve` sample fetch returns the name of the curve used in the key agreement of an incoming TLS connection, in a format that depends on the HAProxy and TLS library versions, and requires OpenSSL 3.0.0 or later, or AWS-LC 3.0.0 or later at API level 30 or higher ([ssl_fc_curve](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L28405-L28413)). HAProxy 3.5.1 fixed this fetch for connections whose handshake is not finished ([HAProxy 3.5 change log](https://www.haproxy.org/download/3.5/src/CHANGELOG)). The manual's own example sends it in a response header with `http-response set-header X-Curve %[ssl_fc_curve,curve2name(iana)]` ([curve2name example](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L22946)). As this guide's advice, use that header on a test frontend only, because it shows the group to every client.

## 5. SSH with OpenSSH 10.7p2

At V_10_7_P2 the default key exchange list starts with `mlkem768x25519-sha256`, then `sntrup761x25519-sha512` and its `@openssh.com` alias, and only then the classical exchanges, with `ecdh-sha2-nistp384` first and `ecdh-sha2-nistp256` last, for both client and server ([default proposal](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/myproposal.h#L27-L41); [ssh_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402); [sshd_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165)). The client uses the first algorithm in its list that the server also supports, so as this guide's reading, two ends on these defaults use `mlkem768x25519-sha256`. Leave `KexAlgorithms` unset in `sshd_config`, in `/etc/ssh/ssh_config` and in each user's `~/.ssh/config`, which ssh reads before the system-wide file, using the first value it finds, and in any file these pull in with `Include` ([ssh_config order](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L44-L96); [Include](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L300-L314)). If you must change it, a value beginning with `+` appends to the default, `-` removes from it and `^` puts algorithms at its head, while a plain list replaces the default.

Upgrade every client and server to OpenSSH 10.7, for two reasons. It fixes security flaws, one of them exploitable by a remote server when `ssh` runs with `-O proxy`. The next release will also turn off by default the finite-field Diffie-Hellman exchanges in the client and the elliptic-curve exchanges under 384 bits in the server ([OpenSSH 10.7 release notes](https://www.openssh.com/txt/release-10.7)). An old peer that offers only those exchanges will then fail to connect, so find it now in the server log described below.

`mlkem1024nistp384-sha384` is a further hybrid, defined with the two ML-KEM-768 ones in RFC 10042 ([RFC 10042](https://www.rfc-editor.org/rfc/rfc10042.txt)). The OpenSSH 10.7p2 manual does not list it, so expect it only from other SSH software ([sshd_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165)).

OpenSSH 10.1 added a client warning when a connection negotiates key agreement that is not post-quantum, controlled by `WarnWeakCrypto` and on by default ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1); [ssh_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2326-L2339)). OpenSSH 10.6 added `WarnWeakCrypto` to `sshd_config`, on by default, where it logs when a client uses key agreement that is not post-quantum safe ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6); [sshd_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L2213-L2226)). Keep both at their default, in a user's `~/.ssh/config` and its `Include` files as well as in `ssh_config` and `sshd_config`: the `no-pq-kex` flag silences only the post-quantum warning, and `no` silences every warning. As this guide's advice, read the server log for those warnings to find clients that still connect without post-quantum key exchange, and upgrade those clients rather than silencing the warning.

## 6. cloudflared 2026.12.2

cloudflared 2026.12.2 has a `--post-quantum` flag, which its component test passes on the command line ([CLI test](https://github.com/cloudflare/cloudflared/blob/2026.12.2/component-tests/test_pq.py#L18)), and its tunnel command's flag list calls `newPostQuantumFlag` ([call site](https://github.com/cloudflare/cloudflared/blob/2026.12.2/cmd/cloudflared/tunnel/cmd.go#L841)). The definition of `newPostQuantumFlag`, which would show the flag's alias, environment variable and help text, is not among the sources this guide cites at 2026.12.2, so this guide does not restate them. Its change log says that release 2025.1.1 introduced new post-quantum curves and the ability to use them for tunnels on the QUIC protocol, in FIPS and non-FIPS builds ([CHANGES](https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L24-L26)). Its release notes list, under 2026.5.0, a change that adopts `X25519MLKEM768` for QUIC and HTTP/2 ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L231-L250)). Under 2026.12.2 they list the removal of `P256Kyber768Draft00` from the edge TLS curve preferences and a TLS 1.3 minimum for edge connections ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)). Its change log marks the TLS 1.3 requirement as a breaking change ([CHANGES](https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L1-L3)). Its supervisor source says that HTTP/2 supports post-quantum key exchange the same way QUIC does ([tunnel.go](https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L580-L582)).

Cloudflare's documentation says that Tunnel uses post-quantum key agreement by default. It also says that ML-DSA-44 certificate authentication is in beta from cloudflared 2026.12.2 with `--post-quantum` or its short form `--pq` ([Cloudflare post-quantum documentation](https://developers.cloudflare.com/ssl/post-quantum-cryptography/)).

With the post-quantum option disabled, cloudflared uses prefer mode and configures `X25519MLKEM768` and P-256 ([curve lists](https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L18-L52); [default mode](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L108-L114)). Enabling the option through `--post-quantum` selects strict mode, whose configured list contains only `X25519MLKEM768` ([strict mode](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L60-L70); [modes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/features.go#L56-L64)). Release 2026.12.2 also enables tunnel bootstrap by default with `--post-quantum` ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)); this guide has not read the bootstrap source, so its effect on the connector's TLS settings is unverified. The connector assigns the configured list to Go's `tls.Config.CurvePreferences` ([assignment](https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L63-L74)). In the Go 1.27.5 source, a nonempty list limits the eligible groups to its entries, and Go applies its own internal preference order ([CurvePreferences](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828)). Go also drops entries it does not implement or that the TLS version or FIPS 140 mode excludes ([supportsCurve](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1298-L1323)). As this guide's reading, strict mode therefore leaves the classical P-256 out of what the connector can negotiate. The 2026.12.2 release notes say "Bump Go to 1.27.5 and patch crypto/tls in external builds" ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)), which does not settle whether the Go bump covers every build or only external ones. The cited sources do not show which Go release builds a given cloudflared binary or which group a connector negotiates, so record that group as unverified (section 10). This guide has not read that patch, so the Go 1.27.5 reading above is unverified for 2026.12.2 binaries. As this guide's advice, try the flag on one connector before setting it everywhere, and keep the other controls in [cloudflare.md](cloudflare.md) unchanged.

## 7. What not to do

- Do not treat pure ML-KEM key exchange as a defect. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and the OpenSSL, Go and OpenSSH defaults above already prefer it; pure ML-KEM key exchange is an approved option, which Go, for one, supports from Go 1.27 as `MLKEM1024` when it is added to `CurvePreferences`, outside its default ([defaults](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50); [Go 1.27 release notes](https://go.dev/doc/go1.27)).
- Do not build a home-made combiner of classical and post-quantum key material, which is a finding. As this guide's advice, use the named hybrid groups and algorithms that OpenSSL, Go and OpenSSH ship, or the pure `MLKEM1024` of Go 1.27 or later (sections 1, 2 and 5).
- Do not pin an OpenSSL older than 3.5, which has no ML-KEM ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418)), or an OpenSSH older than 10.1, which does not warn about connections without post-quantum key agreement ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1)).
- Do not turn the defaults off: no `tlsmlkem=0` or `tlssecpmlkem=0`, no classical-only `ssl_ecdh_curve`, `curves` or `KexAlgorithms` list, and no `WarnWeakCrypto no` or `no-pq-kex` (sections 2 to 5).

## 8. Signatures and certificates: replace P-256 and Ed25519 first

Act on the first three dates if you run a public website or API, and on the last three if you follow NIST standards. With a certificate from Let's Encrypt, the first three ask nothing of you. If neither case is yours, no date binds you: choose the new types for your next keys.

| Date | What happens |
|---|---|
| Now, and by 15 March 2027 at the latest | Google Trust Services revokes its P-256 CAs WE1 to WE5 "in the near future" ([notice](https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation); [last day](https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults)). Renew such a certificate now. The default chain is RSA; one from WE6, which has a P-384 key, needs `?chain_attributes=ecc` on the ACME directory URL ([chains](https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains)). If a service manages it, ask or wait for that service; Cloudflare says 15 January ([Cloudflare](https://blog.cloudflare.com/pq-your-domain/)). |
| 23 February 2027 | Windows removes trust in root certificates that have a P-256 key ([Microsoft](https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md)). |
| 15 March 2027 | Edge, Chrome 164 and later, and Apple block a public chain that holds any CA certificate with a P-256 key ([Edge](https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/); [Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ); [Apple](https://github.com/apple/apple-root-program/pull/3)). |
| After 31 December 2027 | NIST disallows curves under 384 bits, such as P-256 and Ed25519, which are deprecated now ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)). |
| After 31 December 2028 | NIST deprecates RSA and P-384 ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)). |
| After 31 December 2032 | NIST plans to disallow every quantum-vulnerable algorithm ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)). |

- The browser dates concern CA keys. A site certificate with its own P-256 key still works under a chain without one ([Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ); [Apple](https://github.com/apple/apple-root-program/pull/3)).
- The Windows and browser dates are about public CAs. Chrome says that it leaves a private CA that you trust locally alone ([Chrome blog](https://blog.google/security/keeping-https-connections-safe-in-chrome/)). Edge's post does not mention private CAs, so [self-signed.md](self-signed.md#replace-an-existing-p-256-certificate) has a date for Edge users.
- The NIST dates govern use under NIST standards. They do not prove that a key is unsafe today. The page does not name X25519 or Curve25519, but its rule covers curves under 384 bits, so do not read that as an exemption: ask whoever checks your compliance. A hybrid with ML-KEM stays allowed ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)).
- P-384, and RSA of 3072 bits or more, are a step and not post-quantum ([Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ)).

### Step 1. Find every key

Record each RSA and elliptic-curve key with its algorithm and size, its owner, its end date, and the file or setting that fixes the algorithm:

- TLS: server certificates and keys at each proxy and service (sections 1 to 4), client certificates for mutual TLS ([machine-auth.md](machine-auth.md)), and internal CAs ([self-signed.md](self-signed.md)).
- SSH: host keys and user keys, including keys in agents and `authorized_keys` files ([host.md](host.md)). `ssh-keygen -l -f FILE` shows the fingerprint of a key file ([ssh-keygen -l](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L434)).
- Token and JWT signing: identity-provider and application signing keys ([oidc-integration.md](oidc-integration.md), [machine-auth.md](machine-auth.md)).
- Code signing: release, package and container-image signing keys.
- KMS and Vault: asymmetric keys held in a cloud KMS, in Vault, and in any other secret manager ([vault.md](vault.md), [secrets.md](secrets.md)).

### Step 2. Check every public chain now, before 23 February 2027

Run the block in [CA key types in the chain](free-certificates.md#ca-key-types-in-the-chain) for every public name, and again after each renewal, because a CA can issue the next certificate from another chain (this guide's advice). It exits 1 when a CA above your certificate has a P-256 key, 0 when none has, and 3 when the result is open. A browser can build another path than the one served, so also read the chain page of your CA.

### Step 3. Replace P-256 and Ed25519 keys, by 31 December 2027 if you follow NIST

Before you start, write down the way back (step 5). Keep the old key or certificate in place until the new one is proven. Count also what no person uses by hand: jobs, deploy keys, machine accounts and devices. Of this step, only a part of the SSH change was run for this guide, and [host.md](host.md#ssh-keys-which-type-to-make-and-how-to-change-one) says which.

1. **Public chain with a P-256 CA key (before 23 February 2027; from Google Trust Services, now).** Ask your CA for a certificate from an RSA or P-384 chain, or use Let's Encrypt, which lists only such CAs ([Let's Encrypt](https://letsencrypt.org/certificates/)). [free-certificates.md](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027) has the steps and the way back.
2. **Site key.** Choose P-384, or RSA of 3072 bits or more, for the next certificate ([Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ)). The browser deadline does not force this change.
3. **SSH user keys and host keys.** Add the new P-384 key beside the old one, prove it alone, and only then remove the old one: [host.md](host.md#ssh-keys-which-type-to-make-and-how-to-change-one) has the commands and the way back. OpenSSH 10.7 makes this type by default, in place of Ed25519 ([OpenSSH 10.7 release notes](https://www.openssh.com/txt/release-10.7)).
4. **Token signing keys.** Publish the new public key first, then sign with the new key. Keep the old public key until the last token it signed has expired ([machine-auth.md](machine-auth.md)).
5. **Private CA and code signing.** Give every client the new CA certificate or public key beside the old one first, then issue or sign with the new key. Remove the old one only when nothing signed with it is still in use ([self-signed.md](self-signed.md) shows how to distribute a CA). This order is this guide's advice.

### Step 4. Move to ML-DSA where both ends support it

P-384 and RSA are the step before this one. NIST recommends ML-DSA-65 as the default signature ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)).

- **Private TLS.** Go 1.27 has ML-DSA keys, certificates and TLS 1.3 signatures ([Go 1.27 release notes](https://go.dev/doc/go1.27)). OpenSSL has ML-DSA since 3.5 ([OpenSSL 3.5 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L655)). Chrome accepts it from private CAs today ([Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ)).
- **SSH.** OpenSSH 10.6 enabled `ssh-mldsa44-ed25519` ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6)). OpenSSH 10.7 adds `ssh-mldsa87-p384` ([OpenSSH 10.7 release notes](https://www.openssh.com/txt/release-10.7)). Make one with `ssh-keygen -t mldsa87-p384` when client and server both run 10.7 ([ssh-keygen -t](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L627-L640)). Both types follow an IETF draft, not an RFC.
- **Public websites.** The cited sources describe no publicly trusted certificate with an ML-DSA signature, so there is nothing to request yet.
- **Then refuse the old type.** While a server still accepts the old key type, an attacker who breaks that type can use it. Refuse it only after every client has moved (this guide's advice).

### Step 5. Prove and undo

For each key you replace, keep this order: add the new key, prove it from a new connection, keep the old key for an agreed time, then remove the old key. Write down the command that puts the old key back before you start. For governance and planning, use grc's roadmap, linked in the introduction; for NIST's dates, use NIST's page.

## 9. The newest release is not the same as a safe one

The releases above are the ones this guide was checked against, and a release being newest does not make it safe. OpenSSL 4.1.1 is itself a security patch release ([OpenSSL 4.1.1 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32)), OpenSSH 10.7 fixes a client flaw that a remote server can exploit ([OpenSSH 10.7 release notes](https://www.openssh.com/txt/release-10.7)), Go 1.27.5 and 1.26.12 have security fixes ([Go release history](https://go.dev/doc/devel/release)), and cloudflared 2026.11.1 bumped a dependency under a vulnerability ticket ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L45-L49)). Before you deploy or keep a version, read the project's security advisories for that exact version, and upgrade when a later release fixes one that applies to you.

## 10. Verify (REASONED: each check follows the cited sources, and nobody has observed these checks in their shipped form)

Run these checks on your own hosts, in a fresh shell, and specify only endpoints you run. Step 1 opens a TLS connection to the specified endpoint, and the configuration block reads local files. The SSH probe requests one direct SSH connection and retains the configuration described below. In a maintainer-approved loopback demonstration on OpenSSL 3.5.5 and OpenSSH 10.2p1, not on the cited releases, `openssl s_client -brief` printed `Negotiated TLS1.3 group: X25519MLKEM768` by default and `Peer Temp Key: X25519, 253 bits` when `X25519` was forced. In the same demonstration, `ssh -v` printed `kex: algorithm: mlkem768x25519-sha256` by default and `kex: algorithm: curve25519-sha256` when that algorithm was forced, in runs whose authentication failed. A pass therefore rests on the negotiated group or key exchange name that these checks print, never on the absence of a post-quantum warning.

1. Negotiated TLS group: use an OpenSSL client that implements the group you intend to test; `openssl list -tls1_3 -tls-groups` shows only what that local build implements, not what any server offers ([openssl list](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224)). For each TLS endpoint you run, run `openssl s_client -connect REPLACE_WITH_YOUR_ADDRESS:443 -servername REPLACE_WITH_YOUR_DNS_NAME -verify_hostname REPLACE_WITH_YOUR_DNS_NAME -verify_return_error -brief </dev/null`, substituting the address and port you operate and the DNS name that selects your TLS virtual host. This probe tests TLS over TCP, not QUIC, so it leaves a QUIC or HTTP/3 listener unverified. Without `-servername`, the client sends a server name only when the `-connect` value follows a DNS name format ([-servername](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L230-L243)). This test client otherwise continues after a certificate verification error and accepts any certificate chain ([test-tool note](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L1063-L1068)). `-verify_return_error` makes such an error abort the handshake ([-verify_return_error](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L318-L322)). The probe in [free-certificates.md](free-certificates.md) also uses `-verify_hostname` to check the certificate against that DNS name. The s_client manual cited here does not list that option, only a template placeholder for its shared certificate verification options ([verification options](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L828)), so confirm that `openssl s_client -help` on your client lists `-verify_hostname` before you rely on it. For a private CA, add `-verifyCAfile REPLACE_WITH_YOUR_CA_PEM` with the CA your clients already trust ([-verifyCAfile](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L337-L340)); for mutual TLS, add the client certificate and key you normally connect with. The s_client lines cited here cover neither IPv6 address syntax nor the client certificate and key options, so take both from your client's own manual. Read the whole output ([s_client -brief](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L660-L663)) and record a group only after a successful connection to the intended endpoint. `Negotiated TLS1.3 group:` followed by a hybrid name such as `X25519MLKEM768` (recommended) or a pure ML-KEM name such as `MLKEM1024` (an approved option) is the fixed state for that connection, and a named classical group, such as `Peer Temp Key: X25519, 253 bits`, records classical key exchange for this connection, the exposed state. A failed connection, or a group that is absent or unrecognized, leaves that endpoint unverified (section 1). A server that accepts only a pure ML-KEM group may refuse this client's default offer, so to test an explicitly configured group such as `MLKEM1024`, repeat with `-groups MLKEM1024` on a client that lists it and record that result as a forced-group connection. Keep the default-offer result beside it, because a forced group shows only what that forced connection negotiated. The s_client manual cited here does not list `-groups` either, so confirm that `openssl s_client -help` on your client lists it before this forced-group test.
2. Negotiated SSH key exchange: `ssh -Q kex` shows only which algorithms the local client supports ([ssh_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402)), so run the SSH block below, which prints the key exchange that a new, direct connection to your server completes.

Configuration inventory: the following block searches whichever of `/etc/nginx`, `/etc/haproxy`, `/etc/ssh` and `/etc/systemd/system` exist and, when `HOME` is set and nonempty, `$HOME/.ssh`. It prints matching `ssl_ecdh_curve`, `ssl_conf_command`, `curves`, `KexAlgorithms`, `WarnWeakCrypto`, `tlsmlkem` and `tlssecpmlkem` lines, including lines in files reached through symbolic links, such as a linked drop-in file. Review the candidates against section 7. It matches in any letter case, because OpenSSH keywords are case-insensitive ([sshd_config keywords](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L59-L61); [ssh_config keywords](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L98-L100)). Because ssh reads a user's `~/.ssh/config`, and any file it pulls in with `Include`, before `/etc/ssh/ssh_config` and uses the first value it finds ([ssh_config order](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L44-L96); [Include](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L300-L314)), run the block as each account that runs ssh, such as an automation account. It lists candidate overrides, not the effective configuration: it does not read settings kept elsewhere, such as another account's `~/.ssh/config`, files those programs include from other directories, a container or orchestrator environment, or a Go module's `godebug` entries and `//go:debug` comments (section 2), and a matching line may be a comment. An empty listing therefore passes nothing, and no listed line classifies a connection; record a result only from the negotiated group or key exchange that step 1 and the SSH block print. The block's scope is the configuration overrides that can remove hybrid key exchange, per the cited nginx 1.31.11 source, HAProxy 3.5.2 manual, OpenSSH 10.7p2 manuals and Go 1.27.5 source. No deployment configuration exists in the authoring environment, so this block has not run.

```bash
# Read-and-judge, run on the host itself as a user that can read these directories; review the matching lines as candidates: a classical-only list can restrict key exchange, WarnWeakCrypto no or no-pq-kex can silence the warning,
# and tlsmlkem=0 or tlssecpmlkem=0 can change Go's default group list, though in Go 1.27 these two settings leave explicitly listed groups enabled, subject to the TLS-version and FIPS filters.
# A list that keeps a hybrid group (recommended) or a pure ML-KEM group (an approved option) is not a finding; use a negotiated group or key exchange name (step 1, the SSH block) to classify a connection.
# The exit status describes whether the search completed: the block exits 0 when grep read every listed path that exists (finding nothing is not an error), 3 when none exists or grep reported an error, which leaves the listing incomplete, and 2 when grep is missing.
(                                 # a subshell, so the exit below ends only the subshell
  set +e                          # errexit off here, so grep finding nothing does not end the block early
  command -v grep >/dev/null 2>&1 || { echo "block exit 2; grep is not installed on this host; not checking"; exit 2; }
  set --                          # only the paths below that exist, so software you do not run is not an error
  for path in /etc/nginx /etc/haproxy /etc/ssh /etc/systemd/system; do
    [ -e "$path" ] && set -- "$@" "$path"
  done
  [ -n "${HOME-}" ] && [ -e "$HOME/.ssh" ] && set -- "$@" "$HOME/.ssh"   # skip ~/.ssh when HOME is unset or empty, instead of reading /.ssh
  [ "$#" -gt 0 ] || { echo "block exit 3; none of these paths exists on this host, so nothing was read"; exit 3; }
  grep -RniIE 'ssl_ecdh_curve|ssl_conf_command|curves|KexAlgorithms|WarnWeakCrypto|tlsmlkem|tlssecpmlkem' "$@"   # -R also reads files reached through symbolic links; -i because OpenSSH keywords are case-insensitive
  case $? in
    0|1) echo "block exit 0; the lines above, if any, are not classified, so judge each against section 7; an empty listing is not a pass"; exit 0 ;;
    *) echo "block exit 3; grep reported an error above, such as a file it could not read, so the listing may be incomplete"; exit 3 ;;
  esac
)
```

The following block makes one new connection to an SSH server you run, with connection sharing off (`ControlPath none`, [ssh_config ControlPath](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L762-L768)) so that a fresh key exchange takes place; substitute your own host and that server's host key fingerprint inside the quotes on its `set --` line. It turns off any configured proxy with `ProxyCommand none`, which also keeps a `ProxyJump` read later from taking effect, so that no jump host stands between the client and the server it reaches ([ssh_config ProxyCommand and ProxyJump](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1662-L1731)). A `Hostname` or `HostKeyAlias` setting in the account's configuration can still send the connection to a different host from the name you typed, or look its key up under another name ([ssh_config HostKeyAlias and Hostname](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1170-L1187)). The block therefore prints the address and port that ssh connected to and the host key the server presented, and it classifies the exchange only when that key's fingerprint equals the one you give. That ties the result to a host key, not to a listener: another address or port that presents the same key also passes, so check that the printed address and port are your server's before you record the result. Read that fingerprint on the server itself with `ssh-keygen -l -f` and the host public key file for the key type the block prints, such as `ecdsa-sha2-nistp384` ([ssh-keygen -l](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L434)). By default it prints a `SHA256:` value ([ssh-keygen -E](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L339-L346)). It sets `StrictHostKeyChecking yes`, so ssh never adds a host key to `~/.ssh/known_hosts` itself and refuses a changed one ([ssh_config StrictHostKeyChecking](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2090-L2103)), and `UpdateHostKeys no`, so ssh adds no further host key that the server sends after authentication ([ssh_config UpdateHostKeys](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2202-L2236)). It also sets `CheckHostIP no`, so ssh adds no address entry to `~/.ssh/known_hosts` ([ssh_config CheckHostIP](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L620-L635)), and `VerifyHostKeyDNS no`, so ssh trusts no key from a DNS fingerprint ([ssh_config VerifyHostKeyDNS](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2283-L2299)). Run it from a client that reaches the server directly and already trusts its host key, whether from its known-hosts files or from a command that its configuration sets with `KnownHostsCommand` ([ssh_config KnownHostsCommand](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1403-L1430)). From OpenSSH 10.7, a `KnownHostsCommand` that fails ends the connection ([OpenSSH 10.7 release notes](https://www.openssh.com/txt/release-10.7)). As this guide reads those lines, a server whose key the client does not yet trust leaves the block unverified (exit 3), so add that key only after its fingerprint equals one you read on the server. It also sets `ClearAllForwardings yes`, so ssh opens no port forward from your configuration ([ssh_config ClearAllForwardings](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L675-L690)), and `ForkAfterAuthentication no` and `FingerprintHash sha256`, so ssh stays in the foreground and logs the `SHA256:` form you compare ([ssh_config FingerprintHash and ForkAfterAuthentication](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L890-L935)). It sets `ForwardAgent no` and `ForwardX11 no` as well, so ssh forwards neither your agent nor your X11 display ([ssh_config ForwardAgent and ForwardX11](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L936-L973)). It sets `StdinNull yes`, the same as the `-n` option, `RequestTTY no` and `PermitLocalCommand no`, so the session reads none of your input, requests no terminal and runs no `LocalCommand` from your configuration ([ssh_config StdinNull](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2048-L2063); [ssh_config RequestTTY](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1897-L1913); [ssh_config LocalCommand](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1431-L1450); [ssh_config PermitLocalCommand](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1592-L1603)). Review the applicable `Match exec` and `KnownHostsCommand` entries before running the probe ([ssh_config Match exec](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L198-L207); [ssh_config KnownHostsCommand](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1403-L1430)). SSH can execute those configured commands locally before the block compares the fingerprint, and the probe cannot limit the connections or other actions they perform. It gives `true` as `RemoteCommand` with `SessionType default` instead of as a command argument, so, as this guide reads the option order, a `RemoteCommand` or `SessionType` in your configuration is not used and the session requests only `true` ([ssh_config RemoteCommand](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1829-L1838); [ssh_config SessionType](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2016-L2030)). The block removes the carriage return that ssh writes at the end of each log line, then prints the first `kex: algorithm:` name only when `SSH2_MSG_NEWKEYS received` follows it, which shows that the key exchange completed. Authentication need not succeed, because ssh prints these lines before it authenticates, and a later authentication failure does not undo a completed exchange. Run the block under each account that connects to your servers. The result applies to the probe invocation under that account's configuration, including `~/.ssh/config` and its `Include` files. A `Match command` or `Match sessiontype` rule can select different `KexAlgorithms` for an ordinary command, shell or subsystem ([ssh_config Match command and sessiontype](https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L256-L299)). Record those invocations as unverified unless you separately confirm their negotiated key exchange and intended peer. The block's scope is the negotiated SSH key exchange on a new, unshared, direct connection, per the OpenSSH 10.7p2 ssh_config and sshd_config manuals and RFC 10042. The Connecting to, Server host key:, kex: algorithm: and SSH2_MSG_NEWKEYS received lines, each ending in a carriage return, were seen on OpenSSH 10.2p1 in a loopback demonstration, and this block has not run in its shipped form.

```bash
# Classified from the first kex: algorithm: name that SSH2_MSG_NEWKEYS received follows: mlkem768x25519-sha256, mlkem768nistp256-sha256 or sntrup761x25519-sha512 (with or without @openssh.com), names the OpenSSH 10.7p2 sshd_config manual lists without a label and this guide reads as hybrids, is the fixed state,
# and so is mlkem1024nistp384-sha384, a hybrid that RFC 10042 defines and that manual does not list;
# a classical name that manual lists (curve25519-sha256 with or without @libssh.org, an ecdh-sha2-nistp name or one of the diffie-hellman names listed below) is the exposed state, and any other name is unverified until you identify it from your client's documentation.
# Tied to your server's host key: it classifies only when the Server host key: fingerprint equals the one you read on the server, so a Hostname or HostKeyAlias setting that leads to a host with another key cannot pass; another address or port presenting the same key can, so check the printed address and port.
# The block exits 0 for the fixed state, 1 for the exposed state, 3 when no completed key exchange or Connecting to line was seen, the host key fingerprint differs or the name is not recognized (unverified), and 2 if it refuses its input or ssh or tr is missing; it never reads the post-quantum warning.
(                                 # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_SSH_HOST' 'REPLACE_WITH_YOUR_HOST_KEY_FINGERPRINT'   # replace inside the quotes, keeping them; the fingerprint is the SHA256: value ssh-keygen -l -f prints on the server
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not connecting"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not connecting"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host holds a non-ASCII character: give an ASCII host name or address, or the host punycode (xn--) form; not connecting"; exit 2 ;;
    *) echo "could not switch to the C locale; not connecting"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*YOUR_SSH_HOST*|"") echo "substitute your own SSH host on the set -- line above; not connecting"; exit 2 ;;
    *@*@*|@*|*@|.) echo "give a host name, an address or user@host; not connecting"; exit 2 ;;
    -*|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.:@_-]*) echo "give a host name, an address or user@host in ASCII letters, digits and . : @ _ - only; not connecting"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # the same C-locale refusal for the fingerprint, before its checks below
    a) ;;
    n) echo "the fingerprint holds a non-ASCII character: give the ASCII SHA256: value ssh-keygen -l prints, never a punycode (xn--) form; not connecting"; exit 2 ;;
    *) echo "could not switch to the C locale; not connecting"; exit 2 ;;
  esac
  case "$2" in
    *REPLACE_WITH_*|*YOUR_HOST_KEY*) echo "substitute the host key fingerprint you read on your server on the set -- line above; not connecting"; exit 2 ;;
    SHA256:|SHA256:*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]*) echo "give the fingerprint as SHA256: and the base64 text after it that ssh-keygen -l prints; not connecting"; exit 2 ;;
    SHA256:*) ;;
    *) echo "give the fingerprint as SHA256: and the base64 text after it that ssh-keygen -l prints; not connecting"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not connecting"; exit 2; }
  case "${1#*@}" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org|example.com.|example.net.|example.org.|*.example.com.|*.example.net.|*.example.org.) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own SSH host on the set -- line above; not connecting"; exit 2 ;;
  esac
  shopt -u nocasematch
  command -v ssh >/dev/null 2>&1 || { echo "ssh is not installed on this host; not connecting"; exit 2; }
  command -v tr >/dev/null 2>&1 || { echo "tr is not installed on this host; not connecting"; exit 2; }
  set +e                          # errexit off here, so a failed login or an empty result does not end the block early
  log="$(ssh -v -o BatchMode=yes -o ControlPath=none -o ProxyCommand=none -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o CheckHostIP=no -o VerifyHostKeyDNS=no -o ClearAllForwardings=yes -o ForwardAgent=no -o ForwardX11=no -o ForkAfterAuthentication=no -o FingerprintHash=sha256 -o StdinNull=yes -o RequestTTY=no -o PermitLocalCommand=no -o SessionType=default -o RemoteCommand=true "$1" 2>&1 | tr -d '\r')"   # BatchMode: no prompt; ControlPath=none: no shared connection; ProxyCommand=none: no proxy or jump host; StrictHostKeyChecking=yes: only a host key you already trust; UpdateHostKeys=no: no host key learned after authentication; CheckHostIP=no: no address entry added; VerifyHostKeyDNS=no: no key trusted from DNS; ClearAllForwardings=yes: no configured port forward; ForwardAgent=no and ForwardX11=no: no agent or X11 forwarding; ForkAfterAuthentication=no: no backgrounding; FingerprintHash=sha256: the SHA256: form compared below; StdinNull=yes: no input read, as with -n; RequestTTY=no: no terminal; PermitLocalCommand=no: no configured local command; SessionType=default and RemoteCommand=true: only the remote command true, in place of any your configuration sets; tr: ssh ends each log line with a carriage return
  peer=""
  hostkey=""
  name=""
  kex=""
  while IFS= read -r line; do     # the latest Connecting to line, the first Server host key: line and the first kex: algorithm: name, kept only once SSH2_MSG_NEWKEYS received shows the exchange completed
    case "$line" in
      'debug1: Connecting to '*) peer="${line#'debug1: Connecting to '}" ;;
      'debug1: Server host key: '*) [ -n "$hostkey" ] || hostkey="${line#'debug1: Server host key: '}" ;;
      'debug1: kex: algorithm: '*) [ -n "$name" ] || name="${line#'debug1: kex: algorithm: '}" ;;
      'debug1: SSH2_MSG_NEWKEYS received') [ -z "$name" ] || { kex="$name"; break; } ;;
    esac
  done <<< "$log"
  [ -n "$kex" ] || { echo "block exit 3; no kex: algorithm: line followed by SSH2_MSG_NEWKEYS received, so no completed key exchange was seen; check that the host runs SSH, is reachable directly and has a host key your ssh client already trusts, and record the result as unverified"; exit 3; }
  printf 'connected to: %s\n' "${peer:-(no Connecting to line)}"
  printf 'server host key: %s\n' "${hostkey:-(no Server host key: line)}"
  printf 'kex: algorithm: %s (key exchange completed)\n' "$kex"
  [ -n "$peer" ] || { echo "block exit 3; no Connecting to line was printed, so the address and port cannot be checked; record the result as unverified"; exit 3; }
  [ -n "$hostkey" ] && [ "${hostkey##* }" = "$2" ] || { echo "block exit 3; the server host key above does not match the fingerprint you gave, so this exchange is not tied to your server; check any Hostname, Port or HostKeyAlias setting for this host in your ssh configuration and record the result as unverified"; exit 3; }
  echo "the server host key above matches the fingerprint you gave"
  case "$kex" in
    mlkem768x25519-sha256|mlkem768nistp256-sha256|mlkem1024nistp384-sha384|sntrup761x25519-sha512|sntrup761x25519-sha512@openssh.com)
      echo "block exit 0; the key exchange above is a post-quantum hybrid, the fixed state for this connection"; exit 0 ;;
    curve25519-sha256|curve25519-sha256@libssh.org|ecdh-sha2-nistp256|ecdh-sha2-nistp384|ecdh-sha2-nistp521|diffie-hellman-group1-sha1|diffie-hellman-group14-sha1|diffie-hellman-group14-sha256|diffie-hellman-group16-sha512|diffie-hellman-group18-sha512|diffie-hellman-group-exchange-sha1|diffie-hellman-group-exchange-sha256)
      echo "block exit 1; the key exchange above is classical, not post-quantum, the exposed state for this connection"; exit 1 ;;
    *) echo "block exit 3; this block does not recognize the key exchange above; identify it from your client's documentation and record the result as unverified until then"; exit 3 ;;
  esac
)
```

For the key types of the certificate chain, run the block in [free-certificates.md](free-certificates.md#ca-key-types-in-the-chain).

3. HAProxy, Caddy, Traefik and Go services: use step 1 on each TLS endpoint you operate. On an existing HAProxy HTTP-mode test frontend that terminates TLS and returns a backend response, you can also use `http-response set-header X-Curve %[ssl_fc_curve,curve2name(iana)]`, which works only in the HTTP context ([http-response](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L9874-L9877)). Read `X-Curve` on a new TLS connection that your own HTTPS client makes directly to that frontend, then remove the header. The fetch describes the incoming connection that HAProxy received ([ssl_fc_curve](https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L28405-L28413)), so if another proxy terminates TLS in front of HAProxy, the header describes that proxy's connection, not your client's; use step 1 for such an endpoint. The fetch requires OpenSSL 3.0.0 or later, or AWS-LC 3.0.0 or later at API level 30 or higher (section 4). A hybrid group name (recommended) or a pure ML-KEM group name (an approved option) is the fixed state, a classical name such as `x25519` is the exposed state, and an absent or unrecognized value is unverified.
4. Go services: a Go service that already exposes `ConnectionState.CurveID` can identify the negotiated group after a completed handshake ([ConnectionState](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L267-L270)). The value describes only the connection it was read from, so read it for a new connection that your own client made directly to that service. In Go 1.27.5, 4588 is `X25519MLKEM768`, 4587 is `SecP256r1MLKEM768`, 4589 is `SecP384r1MLKEM1024` and 514 is `MLKEM1024` ([CurveID values](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L151-L158)). The same lines give the classical values 23 (`CurveP256`), 24 (`CurveP384`), 25 (`CurveP521`) and 29 (`X25519`): a classical value is the exposed state, and an absent or unrecognized value is unverified.

cloudflared has no numbered check here. The cloudflared 2026.12.2 connector logs `Tunnel connection curve preferences` with its configured groups before it dials the edge over HTTP/2 or QUIC ([HTTP/2 path](https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L522-L528); [QUIC path](https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L605-L616)). Release 2026.12.1 added reporting of negotiated edge TLS algorithms ([2026.12.1 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L8-L11)), but this guide has not read where or how that is reported, so record the connector-to-edge group as unverified. A TLS probe to the public hostname (step 1) measures the separate client-to-edge connection.

## Sources (checked December 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- OpenSSL built-in default group list, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215
- OpenSSL group list syntax, tuples and prefixes, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167
- OpenSSL default key share and firewall note, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179
- OpenSSL key shares sent for a list with and without `*`, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L191-L196
- OpenSSL TLS 1.3 server group selection, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226
- OpenSSL curve and group function synonyms, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302
- OpenSSL group list syntax version history, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407
- OpenSSL ML-KEM and hybrid group history, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418
- OpenSSL openssl list -tls1_3 -tls-groups, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224
- OpenSSL openssl s_client -brief, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L660-L663
- OpenSSL openssl s_client -servername, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L230-L243
- OpenSSL openssl s_client -verify_return_error, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L318-L322
- OpenSSL openssl s_client -verifyCAfile, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L337-L340
- OpenSSL openssl s_client certificate verification options, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L828
- OpenSSL openssl s_client acceptance of any certificate chain without -verify_return_error, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L1063-L1068
- OpenSSL 4.1.1 security patch release, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32
- OpenSSL 3.5 default groups and key shares, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645
- Go crypto/tls default key exchanges and GODEBUG settings, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50
- Go crypto/tls CurvePreferences, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828
- Go crypto/tls TLS 1.3-only and FIPS key exchange filter, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1298-L1323
- Go crypto/tls ConnectionState.CurveID, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L267-L270
- Go crypto/tls CurveID values, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L151-L158
- Go GODEBUG table entries tlsmlkem and tlssecpmlkem, at go1.27.5 (checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69
- Go 1.27 release notes, at go1.27: https://go.dev/doc/go1.27
- Go 1.26 release notes, at go1.26: https://go.dev/doc/go1.26
- Caddy go.mod go directive, at v2.11.9: https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3
- Traefik go.mod go directive, at v3.8.3 (checked January 2027): https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3
- nginx ssl_ecdh_curve default, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22
- nginx ssl_ecdh_curve merge, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728
- nginx ngx_ssl_ecdh_curve, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803
- nginx ngx_ssl_ecdh_curve curve-list and single-curve branches, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818
- nginx HTTP SSL setup order, ssl_ecdh_curve before ssl_conf_command, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967
- HAProxy bind curves keyword, at v3.5.2 (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18715-L18721
- HAProxy ssl-default-bind-curves, at v3.5.2 (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3698-L3703
- HAProxy ssl_fc_curve sample fetch, at v3.5.2 (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L28405-L28413
- HAProxy curve2name example, at v3.5.2 (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L22946
- HAProxy http-response HTTP context, at v3.5.2 (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L9874-L9877
- OpenSSH default key exchange proposal, client and server, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/myproposal.h#L27-L41
- OpenSSH client KexAlgorithms, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402
- OpenSSH server KexAlgorithms, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165
- OpenSSH client WarnWeakCrypto, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2326-L2339
- OpenSSH server WarnWeakCrypto, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L2213-L2226
- OpenSSH client option order and -o form, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L44-L96
- OpenSSH client Include, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L300-L314
- OpenSSH client Match exec, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L198-L207
- OpenSSH client Match command and sessiontype, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L256-L299
- OpenSSH client BatchMode, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L376-L380
- OpenSSH client ControlPath none, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L762-L768
- OpenSSH client ProxyCommand and ProxyJump none, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1662-L1731
- OpenSSH client StrictHostKeyChecking, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2090-L2103
- OpenSSH client UpdateHostKeys, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2202-L2236
- OpenSSH client CheckHostIP, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L620-L635
- OpenSSH client VerifyHostKeyDNS, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2283-L2299
- OpenSSH client ClearAllForwardings, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L675-L690
- OpenSSH client ForwardAgent and ForwardX11, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L936-L973
- OpenSSH client FingerprintHash and ForkAfterAuthentication, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L890-L935
- OpenSSH client HostKeyAlias and Hostname, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1170-L1187
- OpenSSH client KnownHostsCommand, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1403-L1430
- OpenSSH client StdinNull and -n, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2048-L2063
- OpenSSH client RequestTTY, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1897-L1913
- OpenSSH client LocalCommand, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1431-L1450
- OpenSSH client PermitLocalCommand, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1592-L1603
- OpenSSH client RemoteCommand, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1829-L1838
- OpenSSH client SessionType, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2016-L2030
- OpenSSH ssh-keygen -l fingerprint, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L434
- OpenSSH ssh-keygen default SHA256 fingerprint hash, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L339-L346
- OpenSSH server keywords are case-insensitive, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L59-L61
- OpenSSH client keywords are case-insensitive, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L98-L100
- OpenSSH 10.6 release notes, release 10.6: https://www.openssh.com/txt/release-10.6
- OpenSSH 10.1 release notes, release 10.1: https://www.openssh.com/txt/release-10.1
- cloudflared post-quantum flag registration, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/cmd/cloudflared/tunnel/cmd.go#L841
- cloudflared --post-quantum invocation in its component test, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/component-tests/test_pq.py#L18
- cloudflared curve lists for the prefer and strict modes, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L18-L52
- cloudflared curve list assigned to Go's CurvePreferences, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L63-L74
- cloudflared strict mode set by the post-quantum option, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L60-L70
- cloudflared default prefer mode, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L108-L114
- cloudflared post-quantum mode definitions, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/features.go#L56-L64
- cloudflared change log for 2025.1.1, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L24-L26
- cloudflared 2026.5.0 release note for X25519MLKEM768, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L231-L250
- cloudflared release notes for 2026.11.1, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L45-L49
- cloudflared HTTP/2 post-quantum comment, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L580-L582
- cloudflared HTTP/2 curve preference log, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L522-L528
- cloudflared QUIC curve preference log, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L605-L616
- cloudflared 2026.12.2 release notes (Go 1.27.5 build, P256Kyber768Draft00 removal, TLS 1.3 minimum, tunnel bootstrap), at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6
- cloudflared change log TLS 1.3 requirement for 2026.12.2, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L1-L3
- cloudflared 2026.12.1 release note for negotiated edge TLS algorithm reporting, at 2026.12.2: https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L8-L11
- grc post-quantum roadmap, linked as the timeline and governance source only, at d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb: https://github.com/jposluns/grc_library/blob/d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb/security/roadmap-post-quantum-cryptography.md
- NIST transition timelines for algorithms and key sizes, last updated 30 December 2026 (checked January 2027): https://csrc.nist.gov/projects/crypto-transitions/timelines
- Microsoft Trusted Root Program, removal of P-256 roots, announcement of 4 December 2026, at commit b0096788702a93d7061eb491d5eeb9c7cfa1b07d (checked January 2027): https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md
- Google Trust Services, revocation of its P-256 intermediates, notice of 4 December 2026 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation
- Google Trust Services, last day of that revocation, 15 March 2027 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults
- Google Trust Services, WE1 to WE5 (P-256) and WE6 (P-384), notice updated 18 December 2026 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains
- Cloudflare blog, December 2026, new chains for the certificates it manages by 15 January 2027 (checked January 2027): https://blog.cloudflare.com/pq-your-domain/
- Microsoft Edge blog of 4 December 2026, CA certificates with P-256 keys (checked January 2027): https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/
- Chrome Root Program announcement of 3 December 2026, CA certificates with P-256 keys and private PKIs (checked January 2027): https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ
- Chrome security blog, updated 11 December 2026, locally trusted private PKIs (checked January 2027): https://blog.google/security/keeping-https-connections-safe-in-chrome/
- Apple Root Program policy 2.1, CA certificates with P-256 keys (checked January 2027): https://github.com/apple/apple-root-program/pull/3
- Let's Encrypt chains of trust, last updated 11 November 2026 (checked January 2027): https://letsencrypt.org/certificates/
- OpenSSH 10.7 release notes, release 10.7 (checked January 2027): https://www.openssh.com/txt/release-10.7
- OpenSSH ssh-keygen -t key types, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L627-L640
- RFC 10024, hybrid ML-KEM groups for TLS 1.3 (checked January 2027): https://www.rfc-editor.org/rfc/rfc10024.txt
- RFC 10042, hybrid ML-KEM key exchange for SSH (checked January 2027): https://www.rfc-editor.org/rfc/rfc10042.txt
- RFC 9846, TLS 1.3, section 9.1, mandatory groups (checked January 2027): https://www.rfc-editor.org/rfc/rfc9846.txt
- OpenSSL release strategy, last modified 7 May 2026, supported releases and end dates (checked January 2027): https://openssl-library.org/policies/releasestrat/index.html
- OpenSSL 3.5 ML-KEM, ML-DSA and SLH-DSA support, at openssl-4.1.1 (checked January 2027): https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L655
- Go release history, go1.27.5 and go1.26.12 (checked January 2027): https://go.dev/doc/devel/release
- nginx release page, release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/releases/tag/release-1.31.11
- HAProxy 3.5 change log, entries for 3.5.1 and 3.5.2 (checked January 2027): https://www.haproxy.org/download/3.5/src/CHANGELOG
- Traefik TLS options manual, post-quantum key exchange, at v3.8.3 (checked January 2027): https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229
- Caddy tls directive, `curves` (rolling documentation, checked January 2027): https://caddyserver.com/docs/caddyfile/directives/tls
- Cloudflare post-quantum documentation, Tunnel (rolling documentation, checked January 2027): https://developers.cloudflare.com/ssl/post-quantum-cryptography/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- openssl: OpenSSL source and manuals (openssl-4.1.1)
- go: Go crypto/tls source (go1.27.5)
- go127: Go 1.27 release notes (go1.27)
- go126: Go 1.26 release notes (go1.26)
- caddy: Caddy go.mod (v2.11.9)
- traefik: Traefik go.mod and manual (v3.8.3)
- nginx: nginx source (release-1.31.11)
- haproxy: HAProxy configuration manual (v3.5.2)
- openssh: OpenSSH source and manuals (V_10_7_P2)
- openssh106: OpenSSH 10.6 release notes (10.6)
- openssh101: OpenSSH 10.1 release notes (10.1)
- cloudflared: cloudflared source and notes (2026.12.2)
- grc: grc post-quantum roadmap (d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb)
- nist: NIST transition timelines (30 December 2026)
- cloudflare-blog: Cloudflare blog on P-256 chains (December 2026)
- edge: Microsoft Edge blog (4 December 2026)
- chrome: Chrome Root Program announcement (3 December 2026)
- chrome-blog: Chrome security blog (11 December 2026)
- apple: Apple Root Program policy (2.1)
- letsencrypt: Let's Encrypt chains of trust (11 November 2026)
- openssh107: OpenSSH 10.7 release notes (10.7)
- rfc10024: TLS hybrid groups (RFC 10024)
- rfc10042: SSH hybrid key exchange (RFC 10042)
- rfc9846: TLS 1.3 (RFC 9846)
- openssl-life: OpenSSL release strategy (7 May 2026)
- go-releases: Go release history (go1.27.5)
- nginx-release: nginx release page (release-1.31.11)
- haproxy-log: HAProxy 3.5 change log (3.5.2)
- caddy-docs: Caddy documentation (rolling) (unknown)
- cloudflare-docs: Cloudflare documentation (rolling) (unknown)
- microsoft-roots: Microsoft Trusted Root Program announcements (b0096788702a93d7061eb491d5eeb9c7cfa1b07d)
- google-trust: Google Trust Services notices on P-256 intermediates (checked January 2027)

Claims (full source mapping in the JSON block below):

- threat (REASONED; openssh101): OpenSSH 10.1 warns about key agreement that is not post-quantum because of the store now, decrypt later risk; key exchange protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form.
- grc-pointer (REASONED; grc, nist): Migration governance belongs to the grc roadmap at d43e580; this guide restates nothing from it, takes NIST dates from the NIST page of 30 December 2026, and has not checked whether that roadmap commit carries them.
- kex-policy (REASONED; openssl, go, go127, openssh): Hybrid key exchange is recommended and the OpenSSL, Go and OpenSSH defaults prefer it; pure ML-KEM key exchange, such as Go's opt-in MLKEM1024, is an approved option, not a defect; a home-made combiner is a finding.
- openssl-default (REASONED; openssl): OpenSSL 3.5 added ML-KEM and three hybrid groups and made hybrid groups the preferred default; at 4.1.1 DEFAULT starts with a hybrid tuple and predicts X25519MLKEM768 and X25519 key shares.
- openssl-syntax (REASONED; openssl): OpenSSL group lists use : between groups, / between tuples, and the *, ? and - prefixes; ? needs 3.3 and tuples, *, - and DEFAULT need 3.5; a server picks from the first tuple the client supports, with an HRR if needed.
- openssl-firewall (REASONED; openssl): Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * to DEFAULT removes the prediction, and a list without DEFAULT or any * sends a key share for its leftmost valid group.
- openssl-list (REASONED; openssl): openssl list -tls1_3 -tls-groups shows only local support; openssl s_client -brief with -servername, -verify_hostname and -verify_return_error shows the group a successful connection to the intended endpoint negotiated: hybrid or pure ML-KEM passes, classical is exposed, and a failure is unverified.
- go-default (REASONED; go, go126, go127, go-releases): Go 1.27.5 with empty CurvePreferences offers three hybrids (X25519MLKEM768 from 1.24, the two NIST-curve ones from 1.26) over TLS 1.3, then P-384, P-521, X25519 and P-256; tlsmlkem=0 removes all three, tlssecpmlkem=0 the two NIST-curve ones, also via go.mod or //go:debug; pure MLKEM1024 is opt-in from Go 1.27. go1.27.5 and go1.26.12 have security fixes.
- go-apps (REASONED; caddy, traefik, go, caddy-docs): Caddy v2.11.9 and Traefik v3.8.3 go.mod files declare go 1.26.0 and go 1.27.0, which does not show the toolchain that built a binary; Traefik's manual says it uses the Go defaults while curvePreferences is unset, and Caddy's recommends leaving curves alone.
- nginx (REASONED; nginx): nginx 1.31.11 inherits ssl_ecdh_curve from the enclosing level and only then defaults to auto, which with the curve-list API leaves the group list untouched (the single-curve branch uses prime256v1); other values go to SSL_CTX_set1_curves_list, and later ssl_conf_command settings apply after it.
- haproxy (REASONED; haproxy): HAProxy 3.5.2 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve, read through an http-response header in a mode http frontend.
- openssh-kex (REASONED; openssh): OpenSSH 10.7p2 lists mlkem768x25519-sha256 first in its default key exchange, then sntrup761, then P-384 ahead of X25519 and P-256; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it, and ~/.ssh/config or its Include files win over /etc/ssh/ssh_config; ssh -Q kex lists support.
- openssh-warn (REASONED; openssh101, openssh106, openssh): WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.
- cloudflared (REASONED; cloudflared, go, cloudflare-docs): cloudflared 2026.12.2 configures X25519MLKEM768 and P-256 in prefer mode; --post-quantum selects strict mode, whose list is only X25519MLKEM768. Go 1.27.5 limits groups to CurvePreferences, with its own order and filters; the 2026.12.2 notes also name a crypto/tls patch this guide has not read, so this is unverified for its binaries.
- signatures (REASONED; go127, openssh106, openssl, openssh107, openssh, chrome, nist): Go 1.27 has ML-DSA in crypto/mldsa, crypto/x509 and TLS 1.3, OpenSSL has it since 3.5, OpenSSH 10.6 enables ssh-mldsa44-ed25519 and 10.7 adds ssh-mldsa87-p384, and Chrome accepts it from private PKIs; NIST recommends ML-DSA-65 as the default. No cited source describes a public certificate with an ML-DSA signature.
- newest-not-safe (REASONED; openssl, cloudflared, openssh107, go-releases): OpenSSL 4.1.1 is a security patch release, OpenSSH 10.7, Go 1.27.5 and Go 1.26.12 have security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.
- verify-config (REASONED; nginx, haproxy, openssh, go): The configuration block prints ssl_ecdh_curve, ssl_conf_command, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines in any letter case, through symbolic links, under four system paths and a nonempty $HOME/.ssh; lines are candidates, only a negotiated name classifies a connection, and no path or a grep error exits 3.
- verify-ssh (REASONED; openssh, openssh101, rfc10042, openssh107): The guarded SSH block makes one unshared, direct connection with a trusted host key, strips carriage returns, prints the address and server host key, and classifies the kex: algorithm: name once SSH2_MSG_NEWKEYS received follows, an address was printed and the key matches the server's fingerprint: a listed hybrid exits 0, a listed classical name 1, anything else 3, and a guard refusal 2.
- nist-dates (REASONED; nist): NIST, 30 December 2026: curves under 384 bits (P-256, Ed25519) are deprecated now and disallowed after 31 December 2027; RSA and P-384 are deprecated after 2028; all quantum-vulnerable algorithms are planned to be disallowed after 2032. X25519 is not named, which is no exemption; a hybrid with ML-KEM stays allowed. These dates govern use under NIST standards.
- chain-dates (REASONED; microsoft-roots, edge, chrome, chrome-blog, apple): Windows removes P-256 roots on 23 February 2027; from 15 March 2027 Edge, Chrome 164 and Apple block a public chain with any P-256 CA key. The key of the site certificate is not concerned, Chrome exempts locally trusted private PKIs, and P-384 or RSA of 3072 bits is a step, not post-quantum.
- replace-first (REASONED; letsencrypt, chrome, openssh107, openssh): Replace a public chain with a P-256 CA key first (Let's Encrypt lists only RSA and P-384 CAs), then P-256 and Ed25519 keys with P-384, the ssh-keygen default in OpenSSH 10.7. Add the new key, prove it, and only then remove the old one.
- ssh-next (REASONED; openssh107, rfc10042, openssh): OpenSSH 10.7 fixes a client flaw that a remote server can exploit with -O proxy, and its notes say the next release disables by default finite-field Diffie-Hellman in the client and elliptic-curve exchange under 384 bits in the server. mlkem1024nistp384-sha384 is a hybrid of RFC 10042 that the 10.7p2 manual does not list.
- group-lists (REASONED; rfc10024, rfc9846, nist, openssl): Where a list must leave P-256 out, put the RFC 10024 hybrids first, then P-384, then X25519; append P-256 only for an old client, because TLS 1.3 requires P-256 and only recommends X25519, and remove it by 31 December 2027 if you follow NIST.
- releases (REASONED; openssl-life, nginx-release, haproxy-log): Support ends on 23 November 2027 for OpenSSL 4.1, 14 May 2027 for 4.0 and 8 April 2030 for 3.5, and 3.0 is no longer supported. nginx 1.31.11 and 1.30.9 fix six security flaws, one in TLS 1.3; HAProxy 3.5.1 and 3.5.2 fix major bugs.
- google-trust-revocation (REASONED; google-trust, cloudflare-blog): Google Trust Services revokes its P-256 intermediates WE1 to WE5 in the near future, on or before 15 March 2027; its default chain is RSA, and WE6 (P-384) needs chain_attributes=ecc. Guide advice: renew now; if a service manages the certificate, ask or wait for it. Cloudflare says 15 January 2027.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-12",
  "body_sha256": "4822405b3edefb8eed5e69bbe8f8ec7e24d2b78dca79609fd38ba5d37e64d35d",
  "components": {
    "openssl": {
      "name": "OpenSSL source and manuals",
      "basis": "openssl-4.1.1",
      "sources": {
        "s80c977052115": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418",
        "sd2c840fa1907": "https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645",
        "s00861d9c1e8a": "https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215",
        "sa2a7224055a1": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167",
        "sd6d7ca23ac96": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226",
        "se377a170f595": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179",
        "sda6b96a1f138": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302",
        "s6c22e40ba53e": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224",
        "s7fc9d8888204": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L660-L663",
        "sddddb712050a": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L230-L243",
        "s9905e5e5e0a2": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L318-L322",
        "sb4a49de08184": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L337-L340",
        "sf98b87d95474": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L1063-L1068",
        "s326c3de4164a": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407",
        "scc9ea84ab280": "https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32",
        "sf0bb1a6d20a1": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L191-L196",
        "s18180865de9b": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L828",
        "sf45c9477aaf8": "https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L655"
      }
    },
    "go": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.5",
      "sources": {
        "s7772f561ce7c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828",
        "s45b87dbeef45": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50",
        "sf67c3819da58": "https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69",
        "s9e0770f6fa2c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1298-L1323",
        "s2c13b33bbd5d": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L267-L270",
        "sc3045c5fff78": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L151-L158"
      }
    },
    "go127": {
      "name": "Go 1.27 release notes",
      "basis": "go1.27",
      "sources": {
        "s2ed82c6aacfc": "https://go.dev/doc/go1.27"
      }
    },
    "go126": {
      "name": "Go 1.26 release notes",
      "basis": "go1.26",
      "sources": {
        "s9a02d8a0d39b": "https://go.dev/doc/go1.26"
      }
    },
    "caddy": {
      "name": "Caddy go.mod",
      "basis": "v2.11.9",
      "sources": {
        "s46eaca457530": "https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3"
      }
    },
    "traefik": {
      "name": "Traefik go.mod and manual",
      "basis": "v3.8.3",
      "sources": {
        "s63fbe9d2413c": "https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3",
        "s4606d260ee3d": "https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229"
      }
    },
    "nginx": {
      "name": "nginx source",
      "basis": "release-1.31.11",
      "sources": {
        "s40a1f7fe32c2": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22",
        "s66d52991ed2e": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728",
        "sbe020d11c1c0": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803",
        "sb44518d6c346": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818",
        "s85ec84f909c7": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967"
      }
    },
    "haproxy": {
      "name": "HAProxy configuration manual",
      "basis": "v3.5.2",
      "sources": {
        "s2a18cdb0be69": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18715-L18721",
        "s453182efaf6c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3698-L3703",
        "sbf05a12dd64c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L28405-L28413",
        "se40806361701": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L22946",
        "s12f5cd884773": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L9874-L9877"
      }
    },
    "openssh": {
      "name": "OpenSSH source and manuals",
      "basis": "V_10_7_P2",
      "sources": {
        "sacb0b7bcc9fd": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/myproposal.h#L27-L41",
        "s1ceb27b21c43": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402",
        "s22a8fe948e48": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165",
        "scb8b8277d12e": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2326-L2339",
        "s8202aa1eb7f1": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L2213-L2226",
        "sc49aaeb57f7e": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L44-L96",
        "s72d2fd7feb1e": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L376-L380",
        "sacf9e2df477f": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L762-L768",
        "s62e0204775c5": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L59-L61",
        "s911c132a1b0f": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L98-L100",
        "sa9367af0fcb5": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L300-L314",
        "sf964ddcaf81c": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1662-L1731",
        "sdb8c659373ae": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2090-L2103",
        "s85d5a8455773": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2202-L2236",
        "s32aec07abb6e": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L620-L635",
        "s6c25ed489def": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2283-L2299",
        "s19ee29335b89": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1170-L1187",
        "s015d9f660898": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L434",
        "sc2a8645dd823": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L339-L346",
        "sc48533d40664": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L675-L690",
        "s5940fc2108ff": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L936-L973",
        "saff56d89216a": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L890-L935",
        "s51396d7adb9c": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1403-L1430",
        "seff1de8b1c4b": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2048-L2063",
        "s6f7af5959dd7": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1897-L1913",
        "sa2477b9155d2": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1431-L1450",
        "s3a4a08102770": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1592-L1603",
        "sf6fa27c304a6": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1829-L1838",
        "s91da49c51eaa": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2016-L2030",
        "s38293ed6b765": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L198-L207",
        "sf26c42ec89f5": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L256-L299",
        "s61d7ae26e8af": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L627-L640"
      }
    },
    "openssh106": {
      "name": "OpenSSH 10.6 release notes",
      "basis": "10.6",
      "sources": {
        "sff57910a10e0": "https://www.openssh.com/txt/release-10.6"
      }
    },
    "openssh101": {
      "name": "OpenSSH 10.1 release notes",
      "basis": "10.1",
      "sources": {
        "sb1ddc8a2567a": "https://www.openssh.com/txt/release-10.1"
      }
    },
    "cloudflared": {
      "name": "cloudflared source and notes",
      "basis": "2026.12.2",
      "sources": {
        "s6f54d8ff7626": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/cmd/cloudflared/tunnel/cmd.go#L841",
        "s3d4dcb108e12": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/component-tests/test_pq.py#L18",
        "sfd64edc7b586": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L18-L52",
        "s0c2e3ed2fcf8": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L60-L70",
        "sb0589f15aaca": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L108-L114",
        "s0a9f416aeec4": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/features.go#L56-L64",
        "sb0b4f404c033": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L24-L26",
        "saff09f028f24": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L231-L250",
        "sb2a80953000d": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L580-L582",
        "s189a6bd8c600": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L45-L49",
        "s991faa71ced2": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L522-L528",
        "sb565277ee940": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L63-L74",
        "s5153098ab719": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L605-L616",
        "s145b87172e17": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6",
        "sb98528c24ef5": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L1-L3",
        "scb5f3c53007d": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L8-L11"
      }
    },
    "grc": {
      "name": "grc post-quantum roadmap",
      "basis": "d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb",
      "sources": {
        "s2c30e7653635": "https://github.com/jposluns/grc_library/blob/d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb/security/roadmap-post-quantum-cryptography.md"
      }
    },
    "nist": {
      "name": "NIST transition timelines",
      "basis": "30 December 2026",
      "sources": {
        "s5c28117d1be6": "https://csrc.nist.gov/projects/crypto-transitions/timelines"
      }
    },
    "cloudflare-blog": {
      "name": "Cloudflare blog on P-256 chains",
      "basis": "December 2026",
      "sources": {
        "s136ecec649a4": "https://blog.cloudflare.com/pq-your-domain/"
      }
    },
    "edge": {
      "name": "Microsoft Edge blog",
      "basis": "4 December 2026",
      "sources": {
        "s485876c8b45d": "https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/"
      }
    },
    "chrome": {
      "name": "Chrome Root Program announcement",
      "basis": "3 December 2026",
      "sources": {
        "s0f287aaba03d": "https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ"
      }
    },
    "chrome-blog": {
      "name": "Chrome security blog",
      "basis": "11 December 2026",
      "sources": {
        "se5f2440055ec": "https://blog.google/security/keeping-https-connections-safe-in-chrome/"
      }
    },
    "apple": {
      "name": "Apple Root Program policy",
      "basis": "2.1",
      "sources": {
        "s95781ece9d03": "https://github.com/apple/apple-root-program/pull/3"
      }
    },
    "letsencrypt": {
      "name": "Let's Encrypt chains of trust",
      "basis": "11 November 2026",
      "sources": {
        "sddb622173ca8": "https://letsencrypt.org/certificates/"
      }
    },
    "openssh107": {
      "name": "OpenSSH 10.7 release notes",
      "basis": "10.7",
      "sources": {
        "s0c3f614512c5": "https://www.openssh.com/txt/release-10.7"
      }
    },
    "rfc10024": {
      "name": "TLS hybrid groups",
      "basis": "RFC 10024",
      "sources": {
        "s2cacad7b995e": "https://www.rfc-editor.org/rfc/rfc10024.txt"
      }
    },
    "rfc10042": {
      "name": "SSH hybrid key exchange",
      "basis": "RFC 10042",
      "sources": {
        "s9dd89db5e43c": "https://www.rfc-editor.org/rfc/rfc10042.txt"
      }
    },
    "rfc9846": {
      "name": "TLS 1.3",
      "basis": "RFC 9846",
      "sources": {
        "sb1900bc1e9df": "https://www.rfc-editor.org/rfc/rfc9846.txt"
      }
    },
    "openssl-life": {
      "name": "OpenSSL release strategy",
      "basis": "7 May 2026",
      "sources": {
        "s7f18e13bd41c": "https://openssl-library.org/policies/releasestrat/index.html"
      }
    },
    "go-releases": {
      "name": "Go release history",
      "basis": "go1.27.5",
      "sources": {
        "sb0a0ff88156d": "https://go.dev/doc/devel/release"
      }
    },
    "nginx-release": {
      "name": "nginx release page",
      "basis": "release-1.31.11",
      "sources": {
        "sdcddb8122e60": "https://github.com/nginx/nginx/releases/tag/release-1.31.11"
      }
    },
    "haproxy-log": {
      "name": "HAProxy 3.5 change log",
      "basis": "3.5.2",
      "sources": {
        "see05b2d55efd": "https://www.haproxy.org/download/3.5/src/CHANGELOG"
      }
    },
    "caddy-docs": {
      "name": "Caddy documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s2e47c3139bd2": "https://caddyserver.com/docs/caddyfile/directives/tls"
      }
    },
    "cloudflare-docs": {
      "name": "Cloudflare documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s6f96ac9038fc": "https://developers.cloudflare.com/ssl/post-quantum-cryptography/"
      }
    },
    "microsoft-roots": {
      "name": "Microsoft Trusted Root Program announcements",
      "basis": "b0096788702a93d7061eb491d5eeb9c7cfa1b07d",
      "sources": {
        "sf8c6fb335a9c": "https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md"
      }
    },
    "google-trust": {
      "name": "Google Trust Services notices on P-256 intermediates",
      "basis": "checked January 2027",
      "sources": {
        "sb4e3a8be76a9": "https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation",
        "s359087197f0a": "https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults",
        "s024f4a2dec20": "https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains"
      }
    }
  },
  "claims": {
    "threat": {"text": "OpenSSH 10.1 warns about key agreement that is not post-quantum because of the store now, decrypt later risk; key exchange protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form.", "components": ["openssh101"], "sources": ["openssh101:sb1ddc8a2567a"], "status": "REASONED"},
    "grc-pointer": {"text": "Migration governance belongs to the grc roadmap at d43e580; this guide restates nothing from it, takes NIST dates from the NIST page of 30 December 2026, and has not checked whether that roadmap commit carries them.", "components": ["grc", "nist"], "sources": ["grc:s2c30e7653635", "nist:s5c28117d1be6"], "status": "REASONED"},
    "kex-policy": {"text": "Hybrid key exchange is recommended and the OpenSSL, Go and OpenSSH defaults prefer it; pure ML-KEM key exchange, such as Go's opt-in MLKEM1024, is an approved option, not a defect; a home-made combiner is a finding.", "components": ["openssl", "go", "go127", "openssh"], "sources": ["openssl:sd2c840fa1907", "go:s45b87dbeef45", "go127:s2ed82c6aacfc", "openssh:sacb0b7bcc9fd"], "status": "REASONED"},
    "openssl-default": {"text": "OpenSSL 3.5 added ML-KEM and three hybrid groups and made hybrid groups the preferred default; at 4.1.1 DEFAULT starts with a hybrid tuple and predicts X25519MLKEM768 and X25519 key shares.", "components": ["openssl"], "sources": ["openssl:s80c977052115", "openssl:sd2c840fa1907", "openssl:s00861d9c1e8a"], "status": "REASONED"},
    "openssl-syntax": {"text": "OpenSSL group lists use : between groups, / between tuples, and the *, ? and - prefixes; ? needs 3.3 and tuples, *, - and DEFAULT need 3.5; a server picks from the first tuple the client supports, with an HRR if needed.", "components": ["openssl"], "sources": ["openssl:sa2a7224055a1", "openssl:s326c3de4164a", "openssl:sd6d7ca23ac96", "openssl:sda6b96a1f138"], "status": "REASONED"},
    "openssl-firewall": {"text": "Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * to DEFAULT removes the prediction, and a list without DEFAULT or any * sends a key share for its leftmost valid group.", "components": ["openssl"], "sources": ["openssl:se377a170f595", "openssl:sf0bb1a6d20a1"], "status": "REASONED"},
    "openssl-list": {"text": "openssl list -tls1_3 -tls-groups shows only local support; openssl s_client -brief with -servername, -verify_hostname and -verify_return_error shows the group a successful connection to the intended endpoint negotiated: hybrid or pure ML-KEM passes, classical is exposed, and a failure is unverified.", "components": ["openssl"], "sources": ["openssl:s6c22e40ba53e", "openssl:s80c977052115", "openssl:s7fc9d8888204", "openssl:sddddb712050a", "openssl:s9905e5e5e0a2", "openssl:sb4a49de08184", "openssl:sf98b87d95474", "openssl:s18180865de9b"], "status": "REASONED"},
    "go-default": {"text": "Go 1.27.5 with empty CurvePreferences offers three hybrids (X25519MLKEM768 from 1.24, the two NIST-curve ones from 1.26) over TLS 1.3, then P-384, P-521, X25519 and P-256; tlsmlkem=0 removes all three, tlssecpmlkem=0 the two NIST-curve ones, also via go.mod or //go:debug; pure MLKEM1024 is opt-in from Go 1.27. go1.27.5 and go1.26.12 have security fixes.", "components": ["go", "go126", "go127", "go-releases"], "sources": ["go:s7772f561ce7c", "go:s45b87dbeef45", "go:sf67c3819da58", "go:s9e0770f6fa2c", "go:s2c13b33bbd5d", "go:sc3045c5fff78", "go126:s9a02d8a0d39b", "go127:s2ed82c6aacfc", "go-releases:sb0a0ff88156d"], "status": "REASONED"},
    "go-apps": {"text": "Caddy v2.11.9 and Traefik v3.8.3 go.mod files declare go 1.26.0 and go 1.27.0, which does not show the toolchain that built a binary; Traefik's manual says it uses the Go defaults while curvePreferences is unset, and Caddy's recommends leaving curves alone.", "components": ["caddy", "traefik", "go", "caddy-docs"], "sources": ["caddy:s46eaca457530", "traefik:s63fbe9d2413c", "go:s7772f561ce7c", "traefik:s4606d260ee3d", "caddy-docs:s2e47c3139bd2"], "status": "REASONED"},
    "nginx": {"text": "nginx 1.31.11 inherits ssl_ecdh_curve from the enclosing level and only then defaults to auto, which with the curve-list API leaves the group list untouched (the single-curve branch uses prime256v1); other values go to SSL_CTX_set1_curves_list, and later ssl_conf_command settings apply after it.", "components": ["nginx"], "sources": ["nginx:s40a1f7fe32c2", "nginx:s66d52991ed2e", "nginx:sbe020d11c1c0", "nginx:sb44518d6c346", "nginx:s85ec84f909c7"], "status": "REASONED"},
    "haproxy": {"text": "HAProxy 3.5.2 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve, read through an http-response header in a mode http frontend.", "components": ["haproxy"], "sources": ["haproxy:s2a18cdb0be69", "haproxy:s453182efaf6c", "haproxy:sbf05a12dd64c", "haproxy:se40806361701", "haproxy:s12f5cd884773"], "status": "REASONED"},
    "openssh-kex": {"text": "OpenSSH 10.7p2 lists mlkem768x25519-sha256 first in its default key exchange, then sntrup761, then P-384 ahead of X25519 and P-256; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it, and ~/.ssh/config or its Include files win over /etc/ssh/ssh_config; ssh -Q kex lists support.", "components": ["openssh"], "sources": ["openssh:sacb0b7bcc9fd", "openssh:s1ceb27b21c43", "openssh:s22a8fe948e48", "openssh:sc49aaeb57f7e", "openssh:sa9367af0fcb5"], "status": "REASONED"},
    "openssh-warn": {"text": "WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.", "components": ["openssh101", "openssh106", "openssh"], "sources": ["openssh101:sb1ddc8a2567a", "openssh106:sff57910a10e0", "openssh:scb8b8277d12e", "openssh:s8202aa1eb7f1"], "status": "REASONED"},
    "cloudflared": {"text": "cloudflared 2026.12.2 configures X25519MLKEM768 and P-256 in prefer mode; --post-quantum selects strict mode, whose list is only X25519MLKEM768. Go 1.27.5 limits groups to CurvePreferences, with its own order and filters; the 2026.12.2 notes also name a crypto/tls patch this guide has not read, so this is unverified for its binaries.", "components": ["cloudflared", "go", "cloudflare-docs"], "sources": ["cloudflared:s6f54d8ff7626", "cloudflared:s3d4dcb108e12", "cloudflared:sfd64edc7b586", "cloudflared:s0c2e3ed2fcf8", "cloudflared:sb0589f15aaca", "cloudflared:s0a9f416aeec4", "cloudflared:sb0b4f404c033", "cloudflared:saff09f028f24", "cloudflared:sb2a80953000d", "cloudflared:s991faa71ced2", "cloudflared:sb565277ee940", "cloudflared:s5153098ab719", "cloudflared:s145b87172e17", "cloudflared:sb98528c24ef5", "cloudflared:scb5f3c53007d", "go:s7772f561ce7c", "go:s9e0770f6fa2c", "cloudflare-docs:s6f96ac9038fc"], "status": "REASONED"},
    "signatures": {"text": "Go 1.27 has ML-DSA in crypto/mldsa, crypto/x509 and TLS 1.3, OpenSSL has it since 3.5, OpenSSH 10.6 enables ssh-mldsa44-ed25519 and 10.7 adds ssh-mldsa87-p384, and Chrome accepts it from private PKIs; NIST recommends ML-DSA-65 as the default. No cited source describes a public certificate with an ML-DSA signature.", "components": ["go127", "openssh106", "openssl", "openssh107", "openssh", "chrome", "nist"], "sources": ["go127:s2ed82c6aacfc", "openssh106:sff57910a10e0", "openssl:sf45c9477aaf8", "openssh107:s0c3f614512c5", "openssh:s61d7ae26e8af", "chrome:s0f287aaba03d", "nist:s5c28117d1be6"], "status": "REASONED"},
    "newest-not-safe": {"text": "OpenSSL 4.1.1 is a security patch release, OpenSSH 10.7, Go 1.27.5 and Go 1.26.12 have security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.", "components": ["openssl", "cloudflared", "openssh107", "go-releases"], "sources": ["openssl:scc9ea84ab280", "cloudflared:s189a6bd8c600", "openssh107:s0c3f614512c5", "go-releases:sb0a0ff88156d"], "status": "REASONED"},
    "verify-config": {"text": "The configuration block prints ssl_ecdh_curve, ssl_conf_command, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines in any letter case, through symbolic links, under four system paths and a nonempty $HOME/.ssh; lines are candidates, only a negotiated name classifies a connection, and no path or a grep error exits 3.", "components": ["nginx", "haproxy", "openssh", "go"], "sources": ["nginx:sbe020d11c1c0", "nginx:s85ec84f909c7", "haproxy:s2a18cdb0be69", "openssh:s1ceb27b21c43", "openssh:s22a8fe948e48", "openssh:s62e0204775c5", "openssh:s911c132a1b0f", "openssh:sc49aaeb57f7e", "openssh:sa9367af0fcb5", "go:s45b87dbeef45"], "status": "REASONED", "verify": [1]},
    "verify-ssh": {"text": "The guarded SSH block makes one unshared, direct connection with a trusted host key, strips carriage returns, prints the address and server host key, and classifies the kex: algorithm: name once SSH2_MSG_NEWKEYS received follows, an address was printed and the key matches the server's fingerprint: a listed hybrid exits 0, a listed classical name 1, anything else 3, and a guard refusal 2.", "components": ["openssh", "openssh101", "rfc10042", "openssh107"], "sources": ["openssh:scb8b8277d12e", "openssh:sc49aaeb57f7e", "openssh:s72d2fd7feb1e", "openssh:sacf9e2df477f", "openssh:sa9367af0fcb5", "openssh:sf964ddcaf81c", "openssh:sdb8c659373ae", "openssh:s85d5a8455773", "openssh:s32aec07abb6e", "openssh:s6c25ed489def", "openssh:s22a8fe948e48", "openssh:s19ee29335b89", "openssh:s015d9f660898", "openssh:sc2a8645dd823", "openssh:sc48533d40664", "openssh:s5940fc2108ff", "openssh:saff56d89216a", "openssh:s51396d7adb9c", "openssh:seff1de8b1c4b", "openssh:s6f7af5959dd7", "openssh:sa2477b9155d2", "openssh:s3a4a08102770", "openssh:sf6fa27c304a6", "openssh:s91da49c51eaa", "openssh:s38293ed6b765", "openssh:sf26c42ec89f5", "openssh101:sb1ddc8a2567a", "rfc10042:s9dd89db5e43c", "openssh107:s0c3f614512c5"], "status": "REASONED", "verify": [2]},
    "nist-dates": {"text": "NIST, 30 December 2026: curves under 384 bits (P-256, Ed25519) are deprecated now and disallowed after 31 December 2027; RSA and P-384 are deprecated after 2028; all quantum-vulnerable algorithms are planned to be disallowed after 2032. X25519 is not named, which is no exemption; a hybrid with ML-KEM stays allowed. These dates govern use under NIST standards.", "components": ["nist"], "sources": ["nist:s5c28117d1be6"], "status": "REASONED"},
    "chain-dates": {"text": "Windows removes P-256 roots on 23 February 2027; from 15 March 2027 Edge, Chrome 164 and Apple block a public chain with any P-256 CA key. The key of the site certificate is not concerned, Chrome exempts locally trusted private PKIs, and P-384 or RSA of 3072 bits is a step, not post-quantum.", "components": ["microsoft-roots", "edge", "chrome", "chrome-blog", "apple"], "sources": ["microsoft-roots:sf8c6fb335a9c", "edge:s485876c8b45d", "chrome:s0f287aaba03d", "chrome-blog:se5f2440055ec", "apple:s95781ece9d03"], "status": "REASONED"},
    "replace-first": {"text": "Replace a public chain with a P-256 CA key first (Let's Encrypt lists only RSA and P-384 CAs), then P-256 and Ed25519 keys with P-384, the ssh-keygen default in OpenSSH 10.7. Add the new key, prove it, and only then remove the old one.", "components": ["letsencrypt", "chrome", "openssh107", "openssh"], "sources": ["letsencrypt:sddb622173ca8", "chrome:s0f287aaba03d", "openssh107:s0c3f614512c5", "openssh:s015d9f660898"], "status": "REASONED"},
    "ssh-next": {"text": "OpenSSH 10.7 fixes a client flaw that a remote server can exploit with -O proxy, and its notes say the next release disables by default finite-field Diffie-Hellman in the client and elliptic-curve exchange under 384 bits in the server. mlkem1024nistp384-sha384 is a hybrid of RFC 10042 that the 10.7p2 manual does not list.", "components": ["openssh107", "rfc10042", "openssh"], "sources": ["openssh107:s0c3f614512c5", "rfc10042:s9dd89db5e43c", "openssh:s22a8fe948e48"], "status": "REASONED"},
    "group-lists": {"text": "Where a list must leave P-256 out, put the RFC 10024 hybrids first, then P-384, then X25519; append P-256 only for an old client, because TLS 1.3 requires P-256 and only recommends X25519, and remove it by 31 December 2027 if you follow NIST.", "components": ["rfc10024", "rfc9846", "nist", "openssl"], "sources": ["rfc10024:s2cacad7b995e", "rfc9846:sb1900bc1e9df", "nist:s5c28117d1be6", "openssl:sa2a7224055a1"], "status": "REASONED"},
    "releases": {"text": "Support ends on 23 November 2027 for OpenSSL 4.1, 14 May 2027 for 4.0 and 8 April 2030 for 3.5, and 3.0 is no longer supported. nginx 1.31.11 and 1.30.9 fix six security flaws, one in TLS 1.3; HAProxy 3.5.1 and 3.5.2 fix major bugs.", "components": ["openssl-life", "nginx-release", "haproxy-log"], "sources": ["openssl-life:s7f18e13bd41c", "nginx-release:sdcddb8122e60", "haproxy-log:see05b2d55efd"], "status": "REASONED"},
    "google-trust-revocation": {"text": "Google Trust Services revokes its P-256 intermediates WE1 to WE5 in the near future, on or before 15 March 2027; its default chain is RSA, and WE6 (P-384) needs chain_attributes=ecc. Guide advice: renew now; if a service manages the certificate, ask or wait for it. Cloudflare says 15 January 2027.", "components": ["google-trust", "cloudflare-blog"], "sources": ["google-trust:sb4e3a8be76a9", "google-trust:s359087197f0a", "google-trust:s024f4a2dec20", "cloudflare-blog:s136ecec649a4"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
