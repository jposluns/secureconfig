# Post-quantum key exchange for TLS and SSH

Post-quantum key exchange agrees the keys for a TLS or SSH session with ML-KEM, either alone or combined with a classical elliptic-curve exchange, or, in SSH, with `sntrup761` combined with X25519, to counter the "store now, decrypt later" risk described below. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and pure ML-KEM key exchange is an approved option, not a defect. This guide helps your AI assistant review the post-quantum key exchange settings of OpenSSL, Go, nginx, HAProxy, Caddy, Traefik, OpenSSH and cloudflared, check the group or key exchange that a new connection to an endpoint you run actually negotiates, where that endpoint exposes it, and inventory the RSA and ECC keys still in use.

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

Written against OpenSSL source and manuals openssl-4.1.1, Go crypto/tls source go1.27.4, Go 1.27 release notes go1.27, Go 1.26 release notes go1.26, Caddy go.mod v2.11.9, Traefik go.mod v3.8.0, nginx source release-1.31.10, and HAProxy configuration manual v3.5.0, plus 5 more recorded bases; 1 further source is pinned to a commit. Metadata reviewed 2026-12-18; documentation checked December 2026. The guide records 18 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

OpenSSH warns when a connection negotiates key agreement that is not post-quantum because of the risk of "store now, decrypt later" attacks ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1)). As this guide reads that risk, an adversary can record encrypted traffic today and decrypt it later, and key exchange is what protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form, and treats signatures and certificates as an inventory task (section 8).

For migration timelines and governance, use grc's [post-quantum roadmap](https://github.com/jposluns/grc_library/blob/d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb/security/roadmap-post-quantum-cryptography.md) at commit d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb; it is the timeline and governance source, and this guide restates nothing from it. Each step names the release its sources were read at, and section 9 explains why that release still needs an advisory check.

## 1. TLS with OpenSSL 4.1.1

OpenSSL added ML-KEM in 3.5, together with three hybrid ECDH and post-quantum TLS groups, `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418)). OpenSSL 3.5 also changed the default supported groups to include and prefer hybrid groups, with default key shares for `X25519MLKEM768` and `X25519` ([OpenSSL 3.5 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645)).

At openssl-4.1.1 the built-in `DEFAULT` list starts with a tuple of `X25519MLKEM768`, `SecP256r1MLKEM768` and `curveSM2MLKEM768`, followed by a classical tuple of `X25519` and `secp256r1`, and marks `X25519MLKEM768` and `X25519` for predicted key shares ([default list](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215); [list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). A TLS 1.3 server works through its tuples in order and uses a group from the first tuple the client supports, asking the client for a new key share with a HelloRetryRequest when it has to ([server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)). As this guide's reading of those lines, software linked against OpenSSL 4.1.1 that does not override the group list offers and prefers the hybrid groups of that first tuple that its build implements. `SecP384r1MLKEM1024` is implemented but sits outside `DEFAULT` ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418); [default list](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215)), so as this guide's reading it is offered only by a list that names it. Whether a group is known can depend on how OpenSSL was compiled and which providers are loaded ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)), so the work is to keep that default and to confirm the negotiated group on a new connection (section 10).

If you do set a list, the syntax at openssl-4.1.1 is `:` between groups, `/` between tuples, `*` before a group to send a predicted key share, `?` before a group to skip it when the build lacks it, `-` before a group to remove it, and `DEFAULT` for the built-in list ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). OpenSSL 3.3 added the `?` prefix, and OpenSSL 3.5 added tuples, the `*` and `-` prefixes and `DEFAULT`, so a list that uses them needs that version or later ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407)). An unknown name without `?` makes the whole list fail to parse. Groups prepended to `DEFAULT` with `:` join its first tuple, and groups appended with `:` join its last. As this guide's advice, build on `DEFAULT` rather than writing a full list, so that a later change to OpenSSL's defaults still reaches you.

OpenSSL notes that in rare cases the larger ClientHello produced by the default `X25519MLKEM768` key share no longer fits in one TCP segment, and faulty firewall software then breaks the handshake ([key share note](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179)). Its remedy is to prepend `?X25519MLKEM768:` without `*` to `DEFAULT`, as in `?X25519MLKEM768:DEFAULT`, so that the group's own entry in `DEFAULT` is ignored as a duplicate together with its key share prediction, and the group is used only after a HelloRetryRequest from a server that expects it. In a list you write without `DEFAULT`, put `*` before each group whose key share you want sent, because a list with no `*` anywhere sends a key share for its leftmost valid group ([key shares](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L191-L196)). As this guide's advice, apply that remedy only on a client where you have seen the failure.

nginx and HAProxy call this setting a curve list; in OpenSSL the curve functions are synonyms for the group functions ([synonyms](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302)). `openssl list -tls1_3 -tls-groups` prints the IANA names of the TLS 1.3 groups that an OpenSSL build implements ([openssl list](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224)), and the Verify section uses it.

## 2. Go crypto/tls, Caddy and Traefik

In Go 1.27.4, a `tls.Config` whose `CurvePreferences` is empty uses the default, which includes the `X25519MLKEM768` hybrid exchange from Go 1.24 and the `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` hybrid exchanges from Go 1.26 ([CurvePreferences](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821); [Go 1.26 release notes](https://go.dev/doc/go1.26)). In Go 1.27.4, the `GODEBUG` setting `tlsmlkem=0` removes all three hybrids from the default list, and `tlssecpmlkem=0` removes the two NIST-curve hybrids from the default list ([defaults](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43); [GODEBUG table](https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66)). Go 1.27 limits both settings to that default, so hybrid exchanges listed explicitly in `CurvePreferences` stay enabled even when either is set ([Go 1.27 release notes](https://go.dev/doc/go1.27)). Go 1.27 added `MLKEM1024` on its own, which is not in the default and is enabled only by adding it to `CurvePreferences` ([Go 1.27 release notes](https://go.dev/doc/go1.27)).

For a Go service you build, use Go 1.26 or later and either leave `CurvePreferences` empty or include a hybrid exchange in it (recommended); only with Go 1.27 or later may that list hold `MLKEM1024` instead (an approved option), because Go 1.27 is the release that added it ([Go 1.27 release notes](https://go.dev/doc/go1.27)). The hybrid and ML-KEM exchanges are used only with TLS 1.3, and when FIPS 140 mode is required Go also drops every key exchange outside its FIPS list ([supportsCurve](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L1287-L1307)), so keep TLS 1.3 enabled and confirm the negotiated group under the service's real settings (section 10). Keep `tlsmlkem=0` and `tlssecpmlkem=0` out of the service's environment, out of `godebug` entries in its `go.mod` and out of `//go:debug` comments in its source, the two places in a module where the Go 1.27 release notes say a `GODEBUG` setting can appear ([Go 1.27 release notes](https://go.dev/doc/go1.27)). When relying on Go's default list, check the effective `tlsmlkem` and `tlssecpmlkem` settings and confirm the negotiated group. The Go 1.27.4 defaults suppress all three hybrids with `tlsmlkem=0` and suppress the two NIST-curve hybrids with `tlssecpmlkem=0` ([defaults](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43); [GODEBUG table](https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66)). With Go 1.27 or later you can also list the hybrid exchanges explicitly in `CurvePreferences`, which Go 1.27 keeps enabled whatever those two settings say ([Go 1.27 release notes](https://go.dev/doc/go1.27)).

Caddy v2.11.9's `go.mod` declares `go 1.26.0` and Traefik v3.8.0's declares `go 1.27.0` ([Caddy go.mod](https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3); [Traefik go.mod](https://github.com/traefik/traefik/blob/v3.8.0/go.mod#L3)). As this guide's reading, that line names a Go version for the module and does not record which toolchain built the binary you run, and the cited sources do not show whether either program leaves `CurvePreferences` empty; the Go defaults above reach Caddy or Traefik only when the binary was built with such a toolchain and the program leaves the list empty. Confirm from your release or build record which Go toolchain built your Caddy or Traefik binary, read its own documentation for any curve or group setting, and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of its service or container environment.

## 3. nginx 1.31.10

nginx 1.31.10 inherits `ssl_ecdh_curve` from the enclosing configuration and falls back to `auto` when neither level specifies a value ([default](https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L22); [merge](https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L727-L728)). On a build with the OpenSSL curve-list API, `auto` leaves the group list untouched at this step. An explicit list goes to `SSL_CTX_set1_curves_list`, and nginx reports an error if the library rejects it ([ngx_ssl_ecdh_curve](https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803)). The older single-curve branch uses `prime256v1` for `auto` ([both branches](https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1763-L1818)). On the OpenSSL 3.5 or later builds covered here, remove a classical-only list such as `ssl_ecdh_curve X25519:P-256;` at every level, or set `ssl_ecdh_curve auto;` where one would be inherited. nginx applies any `ssl_conf_command` settings after this step ([setup order](https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L907-L967)), so review them and confirm the negotiated group on a new connection (section 10).

If you must set a list, put the hybrid groups in their own first tuple so that the server chooses them whenever the client supports them, for example `ssl_ecdh_curve X25519MLKEM768:?SecP256r1MLKEM768/X25519:P-256;`. Its `X25519MLKEM768` has no `?` prefix, so on a build without that group OpenSSL rejects the list and nginx reports the error instead of silently keeping only the classical tuple ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167); [server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)).

## 4. HAProxy 3.5.0

HAProxy 3.5.0 sets the group list with the `curves` keyword on a `bind` line, or with `ssl-default-bind-curves` in the global section, as a colon-delimited list of names, and ignores the `ecdhe` parameter once `curves` is set ([bind curves](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720); [global default](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703)). The manual's example is `X25519:P-256`, and the manual at v3.5.0 names no ML-KEM group. Both keywords are available only when HAProxy was built with OpenSSL support, so confirm that the HAProxy you run, with the TLS library it was built against, accepts a hybrid name such as `X25519MLKEM768` before you rely on it, for example `curves X25519MLKEM768:X25519:P-256` on a test `bind` line.

The `ssl_fc_curve` sample fetch returns the name of the curve used in the key agreement of an incoming TLS connection, in a format that depends on the HAProxy and TLS library versions, and requires OpenSSL 3.0.0 or later, or AWS-LC 3.0.0 or later at API level 30 or higher ([ssl_fc_curve](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409)). The manual's own example sends it in a response header with `http-response set-header X-Curve %[ssl_fc_curve,curve2name(iana)]` ([curve2name example](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942)). As this guide's advice, use that header on a test frontend only, because it shows the group to every client.

## 5. SSH with OpenSSH 10.6p2

At V_10_6_P2 the default key exchange list starts with `mlkem768x25519-sha256`, then `sntrup761x25519-sha512` and its `@openssh.com` alias, and only then the classical `curve25519-sha256` and ECDH exchanges, for both client and server ([default proposal](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/myproposal.h#L27-L41); [ssh_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359); [sshd_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L1064-L1130)). The client uses the first algorithm in its list that the server also supports, so as this guide's reading, two ends on these defaults use `mlkem768x25519-sha256`. Leave `KexAlgorithms` unset in `sshd_config`, in `/etc/ssh/ssh_config` and in each user's `~/.ssh/config`, which ssh reads before the system-wide file, using the first value it finds, and in any file these pull in with `Include` ([ssh_config order](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L44-L96); [Include](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L288-L302)). If you must change it, a value beginning with `+` appends to the default, `-` removes from it and `^` puts algorithms at its head, while a plain list replaces the default.

OpenSSH 10.1 added a client warning when a connection negotiates key agreement that is not post-quantum, controlled by `WarnWeakCrypto` and on by default ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1); [ssh_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2265-L2278)). OpenSSH 10.6 added `WarnWeakCrypto` to `sshd_config`, on by default, where it logs when a client uses key agreement that is not post-quantum safe ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6); [sshd_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L2151-L2164)). Keep both at their default, in a user's `~/.ssh/config` and its `Include` files as well as in `ssh_config` and `sshd_config`: the `no-pq-kex` flag silences only the post-quantum warning, and `no` silences every warning. As this guide's advice, read the server log for those warnings to find clients that still connect without post-quantum key exchange, and upgrade those clients rather than silencing the warning.

## 6. cloudflared 2026.12.2

cloudflared 2026.12.2 has a `--post-quantum` flag, which its component test passes on the command line ([CLI test](https://github.com/cloudflare/cloudflared/blob/2026.12.2/component-tests/test_pq.py#L18)), and its tunnel command's flag list calls `newPostQuantumFlag` ([call site](https://github.com/cloudflare/cloudflared/blob/2026.12.2/cmd/cloudflared/tunnel/cmd.go#L841)). The definition of `newPostQuantumFlag`, which would show the flag's alias, environment variable and help text, is not among the sources this guide cites at 2026.12.2, so this guide does not restate them. Its change log says that release 2025.1.1 introduced new post-quantum curves and the ability to use them for tunnels on the QUIC protocol, in FIPS and non-FIPS builds ([CHANGES](https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L24-L26)). Its release notes list, under 2026.5.0, a change that adopts `X25519MLKEM768` for QUIC and HTTP/2 ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L231-L250)). Under 2026.12.2 they list the removal of `P256Kyber768Draft00` from the edge TLS curve preferences and a TLS 1.3 minimum for edge connections ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)). Its change log marks the TLS 1.3 requirement as a breaking change ([CHANGES](https://github.com/cloudflare/cloudflared/blob/2026.12.2/CHANGES.md#L1-L3)). Its supervisor source says that HTTP/2 supports post-quantum key exchange the same way QUIC does ([tunnel.go](https://github.com/cloudflare/cloudflared/blob/2026.12.2/supervisor/tunnel.go#L580-L582)).

With the post-quantum option disabled, cloudflared uses prefer mode and configures `X25519MLKEM768` and P-256 ([curve lists](https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L18-L52); [default mode](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L108-L114)). Enabling the option through `--post-quantum` selects strict mode, whose configured list contains only `X25519MLKEM768` ([strict mode](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/selector.go#L60-L70); [modes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/features/features.go#L56-L64)). Release 2026.12.2 also enables tunnel bootstrap by default with `--post-quantum` ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)); this guide has not read the bootstrap source, so its effect on the connector's TLS settings is unverified. The connector assigns the configured list to Go's `tls.Config.CurvePreferences` ([assignment](https://github.com/cloudflare/cloudflared/blob/2026.12.2/crypto/curves.go#L63-L74)). In the Go 1.27.4 source, a nonempty list limits the eligible groups to its entries, and Go applies its own internal preference order ([CurvePreferences](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821)). Go also drops entries it does not implement or that the TLS version or FIPS 140 mode excludes ([supportsCurve](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L1287-L1307)). As this guide's reading, strict mode therefore leaves the classical P-256 out of what the connector can negotiate. The 2026.12.2 release notes say "Bump Go to 1.27.5 and patch crypto/tls in external builds" ([2026.12.2 release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L1-L6)), which does not settle whether the Go bump covers every build or only external ones. The cited sources do not show which Go release builds a given cloudflared binary or which group a connector negotiates, so record that group as unverified (section 10). This guide has not read the Go 1.27.5 source or that patch, so the Go 1.27.4 reading above is unverified for 2026.12.2 binaries. As this guide's advice, try the flag on one connector before setting it everywhere, and keep the other controls in [cloudflare.md](cloudflare.md) unchanged.

## 7. What not to do

- Do not treat pure ML-KEM key exchange as a defect. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and the OpenSSL, Go and OpenSSH defaults above already prefer it; pure ML-KEM key exchange is an approved option, which Go, for one, supports from Go 1.27 as `MLKEM1024` when it is added to `CurvePreferences`, outside its default ([defaults](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43); [Go 1.27 release notes](https://go.dev/doc/go1.27)).
- Do not build a home-made combiner of classical and post-quantum key material, which is a finding. As this guide's advice, use the named hybrid groups and algorithms that OpenSSL, Go and OpenSSH ship, or the pure `MLKEM1024` of Go 1.27 or later (sections 1, 2 and 5).
- Do not pin an OpenSSL older than 3.5, which has no ML-KEM ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418)), or an OpenSSH older than 10.1, which does not warn about connections without post-quantum key agreement ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1)).
- Do not turn the defaults off: no `tlsmlkem=0` or `tlssecpmlkem=0`, no classical-only `ssl_ecdh_curve`, `curves` or `KexAlgorithms` list, and no `WarnWeakCrypto no` or `no-pq-kex` (sections 2 to 5).

## 8. Signatures and certificates: inventory them, do not act yet

This section is information only. Go 1.27 adds a `crypto/mldsa` package, ML-DSA keys and signatures in `crypto/x509`, and ML-DSA signature schemes for TLS 1.3 in `crypto/tls` ([Go 1.27 release notes](https://go.dev/doc/go1.27)). OpenSSH 10.4 added experimental support, not enabled by default, for a composite post-quantum signature scheme that combines ML-DSA 44 and Ed25519 ([OpenSSH 10.4 release notes](https://www.openssh.com/txt/release-10.4)). OpenSSH 10.6 enables it as `ssh-mldsa44-ed25519`, without the `@openssh.com` suffix of the experimental version, and keys made with the earlier experimental support must be regenerated or removed ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6)). None of the cited sources describes a publicly trusted certificate with a post-quantum signature, so as this guide's advice, change no certificate or key type because of this guide, and keep an inventory instead.

Record where RSA and ECC keys are used, with each key's algorithm and size, its owner, and the file or setting that fixes the algorithm:

- TLS: server certificates and keys at each proxy and service (sections 1 to 4), client certificates for mutual TLS ([machine-auth.md](machine-auth.md)), and internal CAs ([self-signed.md](self-signed.md)).
- SSH: host keys and user keys, including keys in agents and `authorized_keys` files ([host.md](host.md)).
- Token and JWT signing: identity-provider and application signing keys ([oidc-integration.md](oidc-integration.md), [machine-auth.md](machine-auth.md)).
- Code signing: release, package and container-image signing keys.
- KMS and Vault: asymmetric keys held in a cloud KMS, in Vault, and in any other secret manager ([vault.md](vault.md), [secrets.md](secrets.md)).

Keep that inventory with your migration planning; for timelines, use grc's roadmap, linked in the introduction as the timeline source, because this guide sets no timeline.

## 9. The newest release is not the same as a safe one

The releases above are the ones this guide was checked against, and a release being newest does not make it safe. OpenSSL 4.1.1 is itself a security patch release ([OpenSSL 4.1.1 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32)), OpenSSH 10.6 contains a number of security fixes ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6)), and cloudflared 2026.11.1 bumped a dependency under a vulnerability ticket ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.12.2/RELEASE_NOTES#L45-L49)). Before you deploy or keep a version, read the project's security advisories for that exact version, and upgrade when a later release fixes one that applies to you.

## 10. Verify (REASONED: each check follows the cited OpenSSL 4.1.1, Go 1.27.4, nginx 1.31.10, HAProxy 3.5.0 and OpenSSH 10.6p2 sources, and nobody has observed these checks in their shipped form)

Run these checks on your own hosts, in a fresh shell, and specify only endpoints you run. Step 1 opens a TLS connection to the specified endpoint, and the configuration block reads local files. The SSH probe requests one direct SSH connection and retains the configuration described below. In a maintainer-approved loopback demonstration on OpenSSL 3.5.5 and OpenSSH 10.2p1, not on the cited releases, `openssl s_client -brief` printed `Negotiated TLS1.3 group: X25519MLKEM768` by default and `Peer Temp Key: X25519, 253 bits` when `X25519` was forced. In the same demonstration, `ssh -v` printed `kex: algorithm: mlkem768x25519-sha256` by default and `kex: algorithm: curve25519-sha256` when that algorithm was forced, in runs whose authentication failed. A pass therefore rests on the negotiated group or key exchange name that these checks print, never on the absence of a post-quantum warning.

1. Negotiated TLS group: use an OpenSSL client that implements the group you intend to test; `openssl list -tls1_3 -tls-groups` shows only what that local build implements, not what any server offers ([openssl list](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224)). For each TLS endpoint you run, run `openssl s_client -connect REPLACE_WITH_YOUR_ADDRESS:443 -servername REPLACE_WITH_YOUR_DNS_NAME -verify_hostname REPLACE_WITH_YOUR_DNS_NAME -verify_return_error -brief </dev/null`, substituting the address and port you operate and the DNS name that selects your TLS virtual host. This probe tests TLS over TCP, not QUIC, so it leaves a QUIC or HTTP/3 listener unverified. Without `-servername`, the client sends a server name only when the `-connect` value follows a DNS name format ([-servername](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L230-L243)). This test client otherwise continues after a certificate verification error and accepts any certificate chain ([test-tool note](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L1063-L1068)). `-verify_return_error` makes such an error abort the handshake ([-verify_return_error](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L318-L322)). The probe in [free-certificates.md](free-certificates.md) also uses `-verify_hostname` to check the certificate against that DNS name. The s_client manual cited here does not list that option, only a template placeholder for its shared certificate verification options ([verification options](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L828)), so confirm that `openssl s_client -help` on your client lists `-verify_hostname` before you rely on it. For a private CA, add `-verifyCAfile REPLACE_WITH_YOUR_CA_PEM` with the CA your clients already trust ([-verifyCAfile](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L337-L340)); for mutual TLS, add the client certificate and key you normally connect with. The s_client lines cited here cover neither IPv6 address syntax nor the client certificate and key options, so take both from your client's own manual. Read the whole output ([s_client -brief](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L660-L663)) and record a group only after a successful connection to the intended endpoint. `Negotiated TLS1.3 group:` followed by a hybrid name such as `X25519MLKEM768` (recommended) or a pure ML-KEM name such as `MLKEM1024` (an approved option) is the fixed state for that connection, and a named classical group, such as `Peer Temp Key: X25519, 253 bits`, records classical key exchange for this connection, the exposed state. A failed connection, or a group that is absent or unrecognized, leaves that endpoint unverified (section 1). A server that accepts only a pure ML-KEM group may refuse this client's default offer, so to test an explicitly configured group such as `MLKEM1024`, repeat with `-groups MLKEM1024` on a client that lists it and record that result as a forced-group connection. Keep the default-offer result beside it, because a forced group shows only what that forced connection negotiated. The s_client manual cited here does not list `-groups` either, so confirm that `openssl s_client -help` on your client lists it before this forced-group test.
2. Negotiated SSH key exchange: `ssh -Q kex` shows only which algorithms the local client supports ([ssh_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359)), so run the SSH block below, which prints the key exchange that a new, direct connection to your server completes.

Configuration inventory: the following block searches whichever of `/etc/nginx`, `/etc/haproxy`, `/etc/ssh` and `/etc/systemd/system` exist and, when `HOME` is set and nonempty, `$HOME/.ssh`. It prints matching `ssl_ecdh_curve`, `ssl_conf_command`, `curves`, `KexAlgorithms`, `WarnWeakCrypto`, `tlsmlkem` and `tlssecpmlkem` lines, including lines in files reached through symbolic links, such as a linked drop-in file. Review the candidates against section 7. It matches in any letter case, because OpenSSH keywords are case-insensitive ([sshd_config keywords](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L59-L61); [ssh_config keywords](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L98-L100)). Because ssh reads a user's `~/.ssh/config`, and any file it pulls in with `Include`, before `/etc/ssh/ssh_config` and uses the first value it finds ([ssh_config order](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L44-L96); [Include](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L288-L302)), run the block as each account that runs ssh, such as an automation account. It lists candidate overrides, not the effective configuration: it does not read settings kept elsewhere, such as another account's `~/.ssh/config`, files those programs include from other directories, a container or orchestrator environment, or a Go module's `godebug` entries and `//go:debug` comments (section 2), and a matching line may be a comment. An empty listing therefore passes nothing, and no listed line classifies a connection; record a result only from the negotiated group or key exchange that step 1 and the SSH block print. The block's scope is the configuration overrides that can remove hybrid key exchange, per the cited nginx 1.31.10 source, HAProxy 3.5.0 manual, OpenSSH 10.6p2 manuals and Go 1.27.4 source. No deployment configuration exists in the authoring environment, so this block has not run.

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

The following block makes one new connection to an SSH server you run, with connection sharing off (`ControlPath none`, [ssh_config ControlPath](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L746-L752)) so that a fresh key exchange takes place; substitute your own host and that server's host key fingerprint inside the quotes on its `set --` line. It turns off any configured proxy with `ProxyCommand none`, which also keeps a `ProxyJump` read later from taking effect, so that no jump host stands between the client and the server it reaches ([ssh_config ProxyCommand and ProxyJump](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1613-L1682)). A `Hostname` or `HostKeyAlias` setting in the account's configuration can still send the connection to a different host from the name you typed, or look its key up under another name ([ssh_config HostKeyAlias and Hostname](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1129-L1146)). The block therefore prints the address and port that ssh connected to and the host key the server presented, and it classifies the exchange only when that key's fingerprint equals the one you give. That ties the result to a host key, not to a listener: another address or port that presents the same key also passes, so check that the printed address and port are your server's before you record the result. Read that fingerprint on the server itself with `ssh-keygen -l -f` and the host public key file for the key type the block prints, such as `ssh-ed25519` ([ssh-keygen -l](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L414-L417)). By default it prints a `SHA256:` value ([ssh-keygen -E](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L322-L329)). It sets `StrictHostKeyChecking yes`, so ssh never adds a host key to `~/.ssh/known_hosts` itself and refuses a changed one ([ssh_config StrictHostKeyChecking](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2037-L2050)), and `UpdateHostKeys no`, so ssh adds no further host key that the server sends after authentication ([ssh_config UpdateHostKeys](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2149-L2180)). It also sets `CheckHostIP no`, so ssh adds no address entry to `~/.ssh/known_hosts` ([ssh_config CheckHostIP](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L604-L619)), and `VerifyHostKeyDNS no`, so ssh trusts no key from a DNS fingerprint ([ssh_config VerifyHostKeyDNS](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2227-L2243)). Run it from a client that reaches the server directly and already trusts its host key, whether from its known-hosts files or from a command that its configuration sets with `KnownHostsCommand` ([ssh_config KnownHostsCommand](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1360-L1384)). As this guide reads those lines, a server whose key the client does not yet trust leaves the block unverified (exit 3), so add that key only after its fingerprint equals one you read on the server. It also sets `ClearAllForwardings yes`, so ssh opens no port forward from your configuration ([ssh_config ClearAllForwardings](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L659-L674)), and `ForkAfterAuthentication no` and `FingerprintHash sha256`, so ssh stays in the foreground and logs the `SHA256:` form you compare ([ssh_config FingerprintHash and ForkAfterAuthentication](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L874-L919)). It sets `ForwardAgent no` and `ForwardX11 no` as well, so ssh forwards neither your agent nor your X11 display ([ssh_config ForwardAgent and ForwardX11](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L920-L957)). It sets `StdinNull yes`, the same as the `-n` option, `RequestTTY no` and `PermitLocalCommand no`, so the session reads none of your input, requests no terminal and runs no `LocalCommand` from your configuration ([ssh_config StdinNull](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1995-L2010); [ssh_config RequestTTY](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1844-L1860); [ssh_config LocalCommand](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1385-L1404); [ssh_config PermitLocalCommand](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1543-L1554)). Review the applicable `Match exec` and `KnownHostsCommand` entries before running the probe ([ssh_config Match exec](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L196-L205); [ssh_config KnownHostsCommand](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1360-L1384)). SSH can execute those configured commands locally before the block compares the fingerprint, and the probe cannot limit the connections or other actions they perform. It gives `true` as `RemoteCommand` with `SessionType default` instead of as a command argument, so, as this guide reads the option order, a `RemoteCommand` or `SessionType` in your configuration is not used and the session requests only `true` ([ssh_config RemoteCommand](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1776-L1785); [ssh_config SessionType](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1963-L1977)). The block removes the carriage return that ssh writes at the end of each log line, then prints the first `kex: algorithm:` name only when `SSH2_MSG_NEWKEYS received` follows it, which shows that the key exchange completed. Authentication need not succeed, because ssh prints these lines before it authenticates, and a later authentication failure does not undo a completed exchange. Run the block under each account that connects to your servers. The result applies to the probe invocation under that account's configuration, including `~/.ssh/config` and its `Include` files. A `Match command` or `Match sessiontype` rule can select different `KexAlgorithms` for an ordinary command, shell or subsystem ([ssh_config Match command and sessiontype](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L244-L287)). Record those invocations as unverified unless you separately confirm their negotiated key exchange and intended peer. The block's scope is the negotiated SSH key exchange on a new, unshared, direct connection, per the OpenSSH 10.6p2 ssh_config and sshd_config manuals. The Connecting to, Server host key:, kex: algorithm: and SSH2_MSG_NEWKEYS received lines, each ending in a carriage return, were seen on OpenSSH 10.2p1 in a loopback demonstration, and this block has not run in its shipped form.

```bash
# Classified from the first kex: algorithm: name that SSH2_MSG_NEWKEYS received follows: mlkem768x25519-sha256, mlkem768nistp256-sha256 or sntrup761x25519-sha512 (with or without @openssh.com), names the OpenSSH 10.6p2 sshd_config manual lists without a label and this guide reads as hybrids, is the fixed state;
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
    mlkem768x25519-sha256|mlkem768nistp256-sha256|sntrup761x25519-sha512|sntrup761x25519-sha512@openssh.com)
      echo "block exit 0; the key exchange above is a post-quantum hybrid, the fixed state for this connection"; exit 0 ;;
    curve25519-sha256|curve25519-sha256@libssh.org|ecdh-sha2-nistp256|ecdh-sha2-nistp384|ecdh-sha2-nistp521|diffie-hellman-group1-sha1|diffie-hellman-group14-sha1|diffie-hellman-group14-sha256|diffie-hellman-group16-sha512|diffie-hellman-group18-sha512|diffie-hellman-group-exchange-sha1|diffie-hellman-group-exchange-sha256)
      echo "block exit 1; the key exchange above is classical, not post-quantum, the exposed state for this connection"; exit 1 ;;
    *) echo "block exit 3; this block does not recognize the key exchange above; identify it from your client's documentation and record the result as unverified until then"; exit 3 ;;
  esac
)
```

3. HAProxy, Caddy, Traefik and Go services: use step 1 on each TLS endpoint you operate. On an existing HAProxy HTTP-mode test frontend that terminates TLS and returns a backend response, you can also use `http-response set-header X-Curve %[ssl_fc_curve,curve2name(iana)]`, which works only in the HTTP context ([http-response](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L9873-L9876)). Read `X-Curve` on a new TLS connection that your own HTTPS client makes directly to that frontend, then remove the header. The fetch describes the incoming connection that HAProxy received ([ssl_fc_curve](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409)), so if another proxy terminates TLS in front of HAProxy, the header describes that proxy's connection, not your client's; use step 1 for such an endpoint. The fetch requires OpenSSL 3.0.0 or later, or AWS-LC 3.0.0 or later at API level 30 or higher (section 4). A hybrid group name (recommended) or a pure ML-KEM group name (an approved option) is the fixed state, a classical name such as `x25519` is the exposed state, and an absent or unrecognized value is unverified.
4. Go services: a Go service that already exposes `ConnectionState.CurveID` can identify the negotiated group after a completed handshake ([ConnectionState](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L267-L270)). The value describes only the connection it was read from, so read it for a new connection that your own client made directly to that service. In Go 1.27.4, 4588 is `X25519MLKEM768`, 4587 is `SecP256r1MLKEM768`, 4589 is `SecP384r1MLKEM1024` and 514 is `MLKEM1024` ([CurveID values](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L151-L158)). The same lines give the classical values 23 (`CurveP256`), 24 (`CurveP384`), 25 (`CurveP521`) and 29 (`X25519`): a classical value is the exposed state, and an absent or unrecognized value is unverified.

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
- Go crypto/tls default key exchanges and GODEBUG settings, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43
- Go crypto/tls CurvePreferences, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821
- Go crypto/tls TLS 1.3-only and FIPS key exchange filter, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L1287-L1307
- Go crypto/tls ConnectionState.CurveID, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L267-L270
- Go crypto/tls CurveID values, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L151-L158
- Go GODEBUG table entries tlsmlkem and tlssecpmlkem, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66
- Go 1.27 release notes, at go1.27: https://go.dev/doc/go1.27
- Go 1.26 release notes, at go1.26: https://go.dev/doc/go1.26
- Caddy go.mod go directive, at v2.11.9: https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3
- Traefik go.mod go directive, at v3.8.0: https://github.com/traefik/traefik/blob/v3.8.0/go.mod#L3
- nginx ssl_ecdh_curve default, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L22
- nginx ssl_ecdh_curve merge, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L727-L728
- nginx ngx_ssl_ecdh_curve, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803
- nginx ngx_ssl_ecdh_curve curve-list and single-curve branches, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1763-L1818
- nginx HTTP SSL setup order, ssl_ecdh_curve before ssl_conf_command, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L907-L967
- HAProxy bind curves keyword, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720
- HAProxy ssl-default-bind-curves, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703
- HAProxy ssl_fc_curve sample fetch, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409
- HAProxy curve2name example, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942
- HAProxy http-response HTTP context, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L9873-L9876
- OpenSSH default key exchange proposal, client and server, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/myproposal.h#L27-L41
- OpenSSH client KexAlgorithms, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359
- OpenSSH server KexAlgorithms, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L1064-L1130
- OpenSSH client WarnWeakCrypto, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2265-L2278
- OpenSSH server WarnWeakCrypto, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L2151-L2164
- OpenSSH client option order and -o form, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L44-L96
- OpenSSH client Include, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L288-L302
- OpenSSH client Match exec, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L196-L205
- OpenSSH client Match command and sessiontype, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L244-L287
- OpenSSH client BatchMode, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L363-L367
- OpenSSH client ControlPath none, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L746-L752
- OpenSSH client ProxyCommand and ProxyJump none, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1613-L1682
- OpenSSH client StrictHostKeyChecking, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2037-L2050
- OpenSSH client UpdateHostKeys, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2149-L2180
- OpenSSH client CheckHostIP, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L604-L619
- OpenSSH client VerifyHostKeyDNS, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2227-L2243
- OpenSSH client ClearAllForwardings, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L659-L674
- OpenSSH client ForwardAgent and ForwardX11, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L920-L957
- OpenSSH client FingerprintHash and ForkAfterAuthentication, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L874-L919
- OpenSSH client HostKeyAlias and Hostname, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1129-L1146
- OpenSSH client KnownHostsCommand, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1360-L1384
- OpenSSH client StdinNull and -n, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1995-L2010
- OpenSSH client RequestTTY, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1844-L1860
- OpenSSH client LocalCommand, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1385-L1404
- OpenSSH client PermitLocalCommand, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1543-L1554
- OpenSSH client RemoteCommand, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1776-L1785
- OpenSSH client SessionType, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1963-L1977
- OpenSSH ssh-keygen -l fingerprint, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L414-L417
- OpenSSH ssh-keygen default SHA256 fingerprint hash, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L322-L329
- OpenSSH server keywords are case-insensitive, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L59-L61
- OpenSSH client keywords are case-insensitive, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L98-L100
- OpenSSH 10.6 release notes, release 10.6: https://www.openssh.com/txt/release-10.6
- OpenSSH 10.4 release notes, release 10.4: https://www.openssh.com/txt/release-10.4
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


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- openssl: OpenSSL source and manuals (openssl-4.1.1)
- go: Go crypto/tls source (go1.27.4)
- go127: Go 1.27 release notes (go1.27)
- go126: Go 1.26 release notes (go1.26)
- caddy: Caddy go.mod (v2.11.9)
- traefik: Traefik go.mod (v3.8.0)
- nginx: nginx source (release-1.31.10)
- haproxy: HAProxy configuration manual (v3.5.0)
- openssh: OpenSSH source and manuals (V_10_6_P2)
- openssh106: OpenSSH 10.6 release notes (10.6)
- openssh104: OpenSSH 10.4 release notes (10.4)
- openssh101: OpenSSH 10.1 release notes (10.1)
- cloudflared: cloudflared source and notes (2026.12.2)
- grc: grc post-quantum roadmap (d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb)

Claims (full source mapping in the JSON block below):

- threat (REASONED; openssh101): OpenSSH 10.1 warns about key agreement that is not post-quantum because of the store now, decrypt later risk; key exchange protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form.
- grc-pointer (REASONED; grc): Migration timelines and governance belong to the grc roadmap at d43e580, linked as the timeline and governance source; this guide restates nothing from it.
- kex-policy (REASONED; openssl, go, go127, openssh): Hybrid key exchange is recommended and the OpenSSL, Go and OpenSSH defaults prefer it; pure ML-KEM key exchange, such as Go's opt-in MLKEM1024, is an approved option, not a defect; a home-made combiner is a finding.
- openssl-default (REASONED; openssl): OpenSSL 3.5 added ML-KEM and three hybrid groups and made hybrid groups the preferred default; at 4.1.1 DEFAULT starts with a hybrid tuple and predicts X25519MLKEM768 and X25519 key shares.
- openssl-syntax (REASONED; openssl): OpenSSL group lists use : between groups, / between tuples, and the *, ? and - prefixes; ? needs 3.3 and tuples, *, - and DEFAULT need 3.5; a server picks from the first tuple the client supports, with an HRR if needed.
- openssl-firewall (REASONED; openssl): Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * to DEFAULT removes the prediction, and a list without DEFAULT or any * sends a key share for its leftmost valid group.
- openssl-list (REASONED; openssl): openssl list -tls1_3 -tls-groups shows only local support; openssl s_client -brief with -servername, -verify_hostname and -verify_return_error shows the group a successful connection to the intended endpoint negotiated: hybrid or pure ML-KEM passes, classical is exposed, and a failure is unverified.
- go-default (REASONED; go, go126, go127): Go 1.27.4 with empty CurvePreferences offers X25519MLKEM768 (from 1.24) and SecP256r1MLKEM768 and SecP384r1MLKEM1024 (from 1.26) over TLS 1.3; tlsmlkem=0 suppresses all three default hybrids and tlssecpmlkem=0 suppresses the two NIST-curve default hybrids, including when set via go.mod or //go:debug, and pure MLKEM1024 is opt-in from Go 1.27.
- go-apps (REASONED; caddy, traefik, go): Caddy v2.11.9 and Traefik v3.8.0 go.mod files declare go 1.26.0 and go 1.27.0; that line does not show the toolchain that built a binary, so the Go defaults reach them only with such a toolchain and an empty list.
- nginx (REASONED; nginx): nginx 1.31.10 inherits ssl_ecdh_curve from the enclosing level and only then defaults to auto, which with the curve-list API leaves the group list untouched (the single-curve branch uses prime256v1); other values go to SSL_CTX_set1_curves_list, and later ssl_conf_command settings apply after it.
- haproxy (REASONED; haproxy): HAProxy 3.5.0 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve, read through an http-response header in a mode http frontend.
- openssh-kex (REASONED; openssh): OpenSSH 10.6p2 lists mlkem768x25519-sha256 first in its default key exchange for client and server; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it, and a user's ~/.ssh/config or its Include files win over /etc/ssh/ssh_config; ssh -Q kex lists support.
- openssh-warn (REASONED; openssh101, openssh106, openssh): WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.
- cloudflared (REASONED; cloudflared, go): cloudflared 2026.12.2 configures X25519MLKEM768 and P-256 in prefer mode; --post-quantum selects strict mode, whose list is only X25519MLKEM768. Go 1.27.4 limits eligible groups to CurvePreferences, with its own order and filters; 2026.12.2 notes name Go 1.27.5, so this is unverified for its binaries. Notes record X25519MLKEM768 adoption in 2026.5.0 and P256Kyber768Draft00 removal in 2026.12.2.
- signatures (REASONED; go127, openssh104, openssh106): Go 1.27 adds ML-DSA to crypto/mldsa, crypto/x509 and TLS 1.3, and OpenSSH 10.6 enables ssh-mldsa44-ed25519, experimental in 10.4; this guide only inventories signatures and certificates.
- newest-not-safe (REASONED; openssl, openssh106, cloudflared): OpenSSL 4.1.1 is a security patch release, OpenSSH 10.6 has security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.
- verify-config (REASONED; nginx, haproxy, openssh, go): The configuration block prints ssl_ecdh_curve, ssl_conf_command, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines in any letter case, through symbolic links, under four system paths and a nonempty $HOME/.ssh; lines are candidates, only a negotiated name classifies a connection, and no path or a grep error exits 3.
- verify-ssh (REASONED; openssh, openssh101): The guarded SSH block makes one unshared, direct connection with a trusted host key, strips carriage returns, prints the address and server host key, and classifies the kex: algorithm: name once SSH2_MSG_NEWKEYS received follows, an address was printed and the key matches the server's fingerprint: a listed hybrid exits 0, a listed classical name 1, anything else 3, and a guard refusal 2.

````json
{
  "schema": 1,
  "checked": "2026-12-18",
  "documentation_checked": "2026-12",
  "body_sha256": "20f33748611871a922481fe3085a8752f0c87f0ddd42b5e7e3526175149723c1",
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
        "s18180865de9b": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L828"
      }
    },
    "go": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.4",
      "sources": {
        "s4518c479eb2c": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821",
        "s55eb719f96c5": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43",
        "s10ddf416790f": "https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66",
        "s9a5d9efc9386": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L1287-L1307",
        "sfc4a829b8c17": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L267-L270",
        "se120d234da98": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L151-L158"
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
      "name": "Traefik go.mod",
      "basis": "v3.8.0",
      "sources": {
        "sb6a04d072531": "https://github.com/traefik/traefik/blob/v3.8.0/go.mod#L3"
      }
    },
    "nginx": {
      "name": "nginx source",
      "basis": "release-1.31.10",
      "sources": {
        "s14a95bc69765": "https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L22",
        "s4c3cc4e94554": "https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L727-L728",
        "s18f4e5f27e42": "https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803",
        "s1a59b7f6fa0e": "https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1763-L1818",
        "sb81d75bce82f": "https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L907-L967"
      }
    },
    "haproxy": {
      "name": "HAProxy configuration manual",
      "basis": "v3.5.0",
      "sources": {
        "s6a833a356100": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720",
        "s6116563a9cfb": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703",
        "s53efd023e4f3": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409",
        "s2c202e755e13": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942",
        "s4ac99a8f2e71": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L9873-L9876"
      }
    },
    "openssh": {
      "name": "OpenSSH source and manuals",
      "basis": "V_10_6_P2",
      "sources": {
        "s5b47124d3ea9": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/myproposal.h#L27-L41",
        "sacdcb6d74b7c": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359",
        "sc588ffff053e": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L1064-L1130",
        "sbb876d631b3d": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2265-L2278",
        "s8584184dc73c": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L2151-L2164",
        "s774b25458430": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L44-L96",
        "s61b7e1c650b7": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L363-L367",
        "s15f0fa27f593": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L746-L752",
        "sde511279a154": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L59-L61",
        "sf88bcffe564a": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L98-L100",
        "s2e10906a8e04": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L288-L302",
        "s248213a052cf": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1613-L1682",
        "scbe5bebc7bdf": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2037-L2050",
        "s6245b323e378": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2149-L2180",
        "s7b4d2d363a9b": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L604-L619",
        "s586e46be40ed": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2227-L2243",
        "sbab982d8d77b": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1129-L1146",
        "s106a1c47c8de": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L414-L417",
        "s107c08984b8e": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L322-L329",
        "sccd74f7f5f77": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L659-L674",
        "s749d84fdbfbb": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L920-L957",
        "sa8f21b22adc6": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L874-L919",
        "s2d62991adb03": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1360-L1384",
        "sceb93fc76bd8": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1995-L2010",
        "sf7cce9c398bb": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1844-L1860",
        "sf04e8bd19f5b": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1385-L1404",
        "sd5f0a1114ce8": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1543-L1554",
        "s394ed5fcc11f": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1776-L1785",
        "s6d90b265a0e2": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1963-L1977",
        "s2cbeebb0cb57": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L196-L205",
        "s4d44b61f52af": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L244-L287"
      }
    },
    "openssh106": {
      "name": "OpenSSH 10.6 release notes",
      "basis": "10.6",
      "sources": {
        "sff57910a10e0": "https://www.openssh.com/txt/release-10.6"
      }
    },
    "openssh104": {
      "name": "OpenSSH 10.4 release notes",
      "basis": "10.4",
      "sources": {
        "s27d7657f5349": "https://www.openssh.com/txt/release-10.4"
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
    }
  },
  "claims": {
    "threat": {"text": "OpenSSH 10.1 warns about key agreement that is not post-quantum because of the store now, decrypt later risk; key exchange protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form.", "components": ["openssh101"], "sources": ["openssh101:sb1ddc8a2567a"], "status": "REASONED"},
    "grc-pointer": {"text": "Migration timelines and governance belong to the grc roadmap at d43e580, linked as the timeline and governance source; this guide restates nothing from it.", "components": ["grc"], "sources": ["grc:s2c30e7653635"], "status": "REASONED"},
    "kex-policy": {"text": "Hybrid key exchange is recommended and the OpenSSL, Go and OpenSSH defaults prefer it; pure ML-KEM key exchange, such as Go's opt-in MLKEM1024, is an approved option, not a defect; a home-made combiner is a finding.", "components": ["openssl", "go", "go127", "openssh"], "sources": ["openssl:sd2c840fa1907", "go:s55eb719f96c5", "go127:s2ed82c6aacfc", "openssh:s5b47124d3ea9"], "status": "REASONED"},
    "openssl-default": {"text": "OpenSSL 3.5 added ML-KEM and three hybrid groups and made hybrid groups the preferred default; at 4.1.1 DEFAULT starts with a hybrid tuple and predicts X25519MLKEM768 and X25519 key shares.", "components": ["openssl"], "sources": ["openssl:s80c977052115", "openssl:sd2c840fa1907", "openssl:s00861d9c1e8a"], "status": "REASONED"},
    "openssl-syntax": {"text": "OpenSSL group lists use : between groups, / between tuples, and the *, ? and - prefixes; ? needs 3.3 and tuples, *, - and DEFAULT need 3.5; a server picks from the first tuple the client supports, with an HRR if needed.", "components": ["openssl"], "sources": ["openssl:sa2a7224055a1", "openssl:s326c3de4164a", "openssl:sd6d7ca23ac96", "openssl:sda6b96a1f138"], "status": "REASONED"},
    "openssl-firewall": {"text": "Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * to DEFAULT removes the prediction, and a list without DEFAULT or any * sends a key share for its leftmost valid group.", "components": ["openssl"], "sources": ["openssl:se377a170f595", "openssl:sf0bb1a6d20a1"], "status": "REASONED"},
    "openssl-list": {"text": "openssl list -tls1_3 -tls-groups shows only local support; openssl s_client -brief with -servername, -verify_hostname and -verify_return_error shows the group a successful connection to the intended endpoint negotiated: hybrid or pure ML-KEM passes, classical is exposed, and a failure is unverified.", "components": ["openssl"], "sources": ["openssl:s6c22e40ba53e", "openssl:s80c977052115", "openssl:s7fc9d8888204", "openssl:sddddb712050a", "openssl:s9905e5e5e0a2", "openssl:sb4a49de08184", "openssl:sf98b87d95474", "openssl:s18180865de9b"], "status": "REASONED"},
    "go-default": {"text": "Go 1.27.4 with empty CurvePreferences offers X25519MLKEM768 (from 1.24) and SecP256r1MLKEM768 and SecP384r1MLKEM1024 (from 1.26) over TLS 1.3; tlsmlkem=0 suppresses all three default hybrids and tlssecpmlkem=0 suppresses the two NIST-curve default hybrids, including when set via go.mod or //go:debug, and pure MLKEM1024 is opt-in from Go 1.27.", "components": ["go", "go126", "go127"], "sources": ["go:s4518c479eb2c", "go:s55eb719f96c5", "go:s10ddf416790f", "go:s9a5d9efc9386", "go:sfc4a829b8c17", "go:se120d234da98", "go126:s9a02d8a0d39b", "go127:s2ed82c6aacfc"], "status": "REASONED"},
    "go-apps": {"text": "Caddy v2.11.9 and Traefik v3.8.0 go.mod files declare go 1.26.0 and go 1.27.0; that line does not show the toolchain that built a binary, so the Go defaults reach them only with such a toolchain and an empty list.", "components": ["caddy", "traefik", "go"], "sources": ["caddy:s46eaca457530", "traefik:sb6a04d072531", "go:s4518c479eb2c"], "status": "REASONED"},
    "nginx": {"text": "nginx 1.31.10 inherits ssl_ecdh_curve from the enclosing level and only then defaults to auto, which with the curve-list API leaves the group list untouched (the single-curve branch uses prime256v1); other values go to SSL_CTX_set1_curves_list, and later ssl_conf_command settings apply after it.", "components": ["nginx"], "sources": ["nginx:s14a95bc69765", "nginx:s4c3cc4e94554", "nginx:s18f4e5f27e42", "nginx:s1a59b7f6fa0e", "nginx:sb81d75bce82f"], "status": "REASONED"},
    "haproxy": {"text": "HAProxy 3.5.0 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve, read through an http-response header in a mode http frontend.", "components": ["haproxy"], "sources": ["haproxy:s6a833a356100", "haproxy:s6116563a9cfb", "haproxy:s53efd023e4f3", "haproxy:s2c202e755e13", "haproxy:s4ac99a8f2e71"], "status": "REASONED"},
    "openssh-kex": {"text": "OpenSSH 10.6p2 lists mlkem768x25519-sha256 first in its default key exchange for client and server; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it, and a user's ~/.ssh/config or its Include files win over /etc/ssh/ssh_config; ssh -Q kex lists support.", "components": ["openssh"], "sources": ["openssh:s5b47124d3ea9", "openssh:sacdcb6d74b7c", "openssh:sc588ffff053e", "openssh:s774b25458430", "openssh:s2e10906a8e04"], "status": "REASONED"},
    "openssh-warn": {"text": "WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.", "components": ["openssh101", "openssh106", "openssh"], "sources": ["openssh101:sb1ddc8a2567a", "openssh106:sff57910a10e0", "openssh:sbb876d631b3d", "openssh:s8584184dc73c"], "status": "REASONED"},
    "cloudflared": {"text": "cloudflared 2026.12.2 configures X25519MLKEM768 and P-256 in prefer mode; --post-quantum selects strict mode, whose list is only X25519MLKEM768. Go 1.27.4 limits eligible groups to CurvePreferences, with its own order and filters; 2026.12.2 notes name Go 1.27.5, so this is unverified for its binaries. Notes record X25519MLKEM768 adoption in 2026.5.0 and P256Kyber768Draft00 removal in 2026.12.2.", "components": ["cloudflared", "go"], "sources": ["cloudflared:s6f54d8ff7626", "cloudflared:s3d4dcb108e12", "cloudflared:sfd64edc7b586", "cloudflared:s0c2e3ed2fcf8", "cloudflared:sb0589f15aaca", "cloudflared:s0a9f416aeec4", "cloudflared:sb0b4f404c033", "cloudflared:saff09f028f24", "cloudflared:sb2a80953000d", "cloudflared:s991faa71ced2", "cloudflared:sb565277ee940", "cloudflared:s5153098ab719", "cloudflared:s145b87172e17", "cloudflared:sb98528c24ef5", "cloudflared:scb5f3c53007d", "go:s4518c479eb2c", "go:s9a5d9efc9386"], "status": "REASONED"},
    "signatures": {"text": "Go 1.27 adds ML-DSA to crypto/mldsa, crypto/x509 and TLS 1.3, and OpenSSH 10.6 enables ssh-mldsa44-ed25519, experimental in 10.4; this guide only inventories signatures and certificates.", "components": ["go127", "openssh104", "openssh106"], "sources": ["go127:s2ed82c6aacfc", "openssh104:s27d7657f5349", "openssh106:sff57910a10e0"], "status": "REASONED"},
    "newest-not-safe": {"text": "OpenSSL 4.1.1 is a security patch release, OpenSSH 10.6 has security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.", "components": ["openssl", "openssh106", "cloudflared"], "sources": ["openssl:scc9ea84ab280", "openssh106:sff57910a10e0", "cloudflared:s189a6bd8c600"], "status": "REASONED"},
    "verify-config": {"text": "The configuration block prints ssl_ecdh_curve, ssl_conf_command, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines in any letter case, through symbolic links, under four system paths and a nonempty $HOME/.ssh; lines are candidates, only a negotiated name classifies a connection, and no path or a grep error exits 3.", "components": ["nginx", "haproxy", "openssh", "go"], "sources": ["nginx:s18f4e5f27e42", "nginx:sb81d75bce82f", "haproxy:s6a833a356100", "openssh:sacdcb6d74b7c", "openssh:sc588ffff053e", "openssh:sde511279a154", "openssh:sf88bcffe564a", "openssh:s774b25458430", "openssh:s2e10906a8e04", "go:s55eb719f96c5"], "status": "REASONED", "verify": [1]},
    "verify-ssh": {"text": "The guarded SSH block makes one unshared, direct connection with a trusted host key, strips carriage returns, prints the address and server host key, and classifies the kex: algorithm: name once SSH2_MSG_NEWKEYS received follows, an address was printed and the key matches the server's fingerprint: a listed hybrid exits 0, a listed classical name 1, anything else 3, and a guard refusal 2.", "components": ["openssh", "openssh101"], "sources": ["openssh:sbb876d631b3d", "openssh:s774b25458430", "openssh:s61b7e1c650b7", "openssh:s15f0fa27f593", "openssh:s2e10906a8e04", "openssh:s248213a052cf", "openssh:scbe5bebc7bdf", "openssh:s6245b323e378", "openssh:s7b4d2d363a9b", "openssh:s586e46be40ed", "openssh:sc588ffff053e", "openssh:sbab982d8d77b", "openssh:s106a1c47c8de", "openssh:s107c08984b8e", "openssh:sccd74f7f5f77", "openssh:s749d84fdbfbb", "openssh:sa8f21b22adc6", "openssh:s2d62991adb03", "openssh:sceb93fc76bd8", "openssh:sf7cce9c398bb", "openssh:sf04e8bd19f5b", "openssh:sd5f0a1114ce8", "openssh:s394ed5fcc11f", "openssh:s6d90b265a0e2", "openssh:s2cbeebb0cb57", "openssh:s4d44b61f52af", "openssh101:sb1ddc8a2567a"], "status": "REASONED", "verify": [2]}
  }
}
````
<!-- version-basis:end -->
