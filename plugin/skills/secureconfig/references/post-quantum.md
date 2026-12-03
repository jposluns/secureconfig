# Post-quantum key exchange for TLS and SSH

Post-quantum key exchange agrees the keys for a TLS or SSH session with ML-KEM, either alone or combined with a classical elliptic-curve exchange, to counter the "store now, decrypt later" risk described below. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and pure ML-KEM key exchange is an approved option, not a defect. This guide helps your AI assistant check that post-quantum key exchange is on and negotiated in OpenSSL, Go, nginx, HAProxy, Caddy, Traefik, OpenSSH and cloudflared, and that the RSA and ECC keys still in use are inventoried.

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

Written against OpenSSL source and manuals openssl-4.1.1, Go crypto/tls source go1.27.4, Go 1.27 release notes go1.27, Go 1.26 release notes go1.26, Caddy go.mod v2.11.9, Traefik go.mod v3.8.0, nginx source release-1.31.10, and HAProxy configuration manual v3.5.0, plus 5 more recorded bases; 1 further source is pinned to a commit. Metadata reviewed 2026-12-03; documentation checked December 2026. The guide records 18 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

OpenSSH warns when a connection negotiates key agreement that is not post-quantum because of the risk of "store now, decrypt later" attacks ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1)). As this guide reads that risk, an adversary can record encrypted traffic today and decrypt it later, and key exchange is what protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form, and treats signatures and certificates as an inventory task (section 8).

For migration timelines and governance, use grc's [post-quantum roadmap](https://github.com/jposluns/grc_library/blob/d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb/security/roadmap-post-quantum-cryptography.md) at commit d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb; it is the timeline and governance source, and this guide restates nothing from it. Each step names the release its sources were read at, and section 9 explains why that release still needs an advisory check.

## 1. TLS with OpenSSL 4.1.1

OpenSSL added ML-KEM in 3.5, together with three hybrid ECDH and post-quantum TLS groups, `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418)). OpenSSL 3.5 also changed the default supported groups to include and prefer hybrid groups, with default key shares for `X25519MLKEM768` and `X25519` ([OpenSSL 3.5 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645)).

At openssl-4.1.1 the built-in `DEFAULT` list starts with a tuple of `X25519MLKEM768`, `SecP256r1MLKEM768` and `curveSM2MLKEM768`, followed by a classical tuple of `X25519` and `secp256r1`, and marks `X25519MLKEM768` and `X25519` for predicted key shares ([default list](https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215); [list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). A TLS 1.3 server works through its tuples in order and uses a group from the first tuple the client supports, asking the client for a new key share with a HelloRetryRequest when it has to ([server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)). As this guide's reading of those lines, software linked against OpenSSL 3.5 or later that does not override the group list already offers and prefers hybrid key exchange, and the work is to keep it that way.

If you do set a list, the syntax at openssl-4.1.1 is `:` between groups, `/` between tuples, `*` before a group to send a predicted key share, `?` before a group to skip it when the build lacks it, `-` before a group to remove it, and `DEFAULT` for the built-in list ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167)). OpenSSL 3.3 added the `?` prefix, and OpenSSL 3.5 added tuples, the `*` and `-` prefixes and `DEFAULT`, so a list that uses them needs that version or later ([group history](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407)). An unknown name without `?` makes the whole list fail to parse. Groups prepended to `DEFAULT` with `:` join its first tuple, and groups appended with `:` join its last. As this guide's advice, build on `DEFAULT` rather than writing a full list, so that a later change to OpenSSL's defaults still reaches you.

OpenSSL notes that in rare cases the larger ClientHello produced by the default `X25519MLKEM768` key share no longer fits in one TCP segment, and faulty firewall software then breaks the handshake ([key share note](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179)). Its remedy is to prepend `?X25519MLKEM768:` without `*`, which drops the prediction so that the group is used only after a HelloRetryRequest from a server that expects it. As this guide's advice, apply that remedy only on a client where you have seen the failure.

nginx and HAProxy call this setting a curve list; in OpenSSL the curve functions are synonyms for the group functions ([synonyms](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302)). `openssl list -tls1_3 -tls-groups` prints the IANA names of the TLS 1.3 groups that an OpenSSL build implements ([openssl list](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224)), and the Verify section uses it.

## 2. Go crypto/tls, Caddy and Traefik

In Go 1.27.4, a `tls.Config` whose `CurvePreferences` is empty uses the default, which includes the `X25519MLKEM768` hybrid exchange from Go 1.24 and the `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` hybrid exchanges from Go 1.26 ([CurvePreferences](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821); [Go 1.26 release notes](https://go.dev/doc/go1.26)). The `GODEBUG` setting `tlsmlkem=0` restores the key exchanges Go used by default before 1.24, and `tlssecpmlkem=0` restores those used before 1.26 ([defaults](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43); [GODEBUG table](https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66)). Go 1.27 limits both settings to that default, so hybrid exchanges listed explicitly in `CurvePreferences` stay enabled even when either is set ([Go 1.27 release notes](https://go.dev/doc/go1.27)). `MLKEM1024` on its own is supported but is not in the default, and is enabled only by adding it to `CurvePreferences`.

For a Go service you build, use Go 1.26 or later, leave `CurvePreferences` empty or include a hybrid exchange (recommended) or `MLKEM1024` (an approved option) in it, and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of the service's environment.

Caddy v2.11.9's `go.mod` declares `go 1.26.0` and Traefik v3.8.0's declares `go 1.27.0` ([Caddy go.mod](https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3); [Traefik go.mod](https://github.com/traefik/traefik/blob/v3.8.0/go.mod#L3)). As this guide's reading, that line names a Go version for the module and does not record which toolchain built the binary you run, and the cited sources do not show whether either program leaves `CurvePreferences` empty; the Go defaults above reach Caddy or Traefik only when the binary was built with such a toolchain and the program leaves the list empty. Confirm from your release or build record which Go toolchain built your Caddy or Traefik binary, read its own documentation for any curve or group setting, and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of its service or container environment.

## 3. nginx 1.31.10

nginx 1.31.10 sets `ssl_ecdh_curve` to `auto` when it is not configured ([default](https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L22); [merge](https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L727-L728)). For `auto` it sets no list, which leaves the library's internal default in place, and it passes any other value unchanged to `SSL_CTX_set1_curves_list`, returning an error logged at the emerg level when OpenSSL rejects the value ([ngx_ssl_ecdh_curve](https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803)). With OpenSSL 3.5 or later, leaving `ssl_ecdh_curve` unset therefore keeps section 1's defaults. As this guide's advice, remove an inherited classical-only value such as `ssl_ecdh_curve X25519:P-256;`.

If you must set a list, put the hybrid groups in their own first tuple so that the server chooses them whenever the client supports them, for example `ssl_ecdh_curve ?X25519MLKEM768:?SecP256r1MLKEM768/X25519:P-256;` ([list syntax](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167); [server selection](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226)).

## 4. HAProxy 3.5.0

HAProxy 3.5.0 sets the group list with the `curves` keyword on a `bind` line, or with `ssl-default-bind-curves` in the global section, as a colon-delimited list of names, and ignores the `ecdhe` parameter once `curves` is set ([bind curves](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720); [global default](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703)). The manual's example is `X25519:P-256`, and the manual at v3.5.0 names no ML-KEM group. Both keywords are available only when HAProxy was built with OpenSSL support, so confirm that the HAProxy you run, with the TLS library it was built against, accepts a hybrid name such as `X25519MLKEM768` before you rely on it, for example `curves X25519MLKEM768:X25519:P-256` on a test `bind` line.

The `ssl_fc_curve` sample fetch returns the name of the curve used in the key agreement of an incoming TLS connection, in a format that depends on the HAProxy and TLS library versions, and needs OpenSSL 3.0.0 or AWS-LC 3.0.0 or later ([ssl_fc_curve](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409)). The manual's own example sends it in a response header as `%[ssl_fc_curve,curve2name(iana)]` ([curve2name example](https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942)). As this guide's advice, use that header on a test frontend only, because it shows the group to every client.

## 5. SSH with OpenSSH 10.6p2

At V_10_6_P2 the default key exchange list starts with `mlkem768x25519-sha256`, then `sntrup761x25519-sha512` and its `@openssh.com` alias, and only then the classical `curve25519-sha256` and ECDH exchanges, for both client and server ([default proposal](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/myproposal.h#L27-L41); [ssh_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359); [sshd_config KexAlgorithms](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L1064-L1130)). The client uses the first algorithm in its list that the server also supports, so as this guide's reading, two ends on these defaults use `mlkem768x25519-sha256`. Leave `KexAlgorithms` unset in `ssh_config` and `sshd_config`. If you must change it, a value beginning with `+` appends to the default, `-` removes from it and `^` puts algorithms at its head, while a plain list replaces the default.

OpenSSH 10.1 added a client warning when a connection negotiates key agreement that is not post-quantum, controlled by `WarnWeakCrypto` and on by default ([OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1); [ssh_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2265-L2278)). OpenSSH 10.6 added `WarnWeakCrypto` to `sshd_config`, on by default, where it logs when a client uses key agreement that is not post-quantum safe ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6); [sshd_config WarnWeakCrypto](https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L2151-L2164)). Keep both at their default: the `no-pq-kex` flag silences only the post-quantum warning, and `no` silences every warning. As this guide's advice, read the server log for those warnings to find clients that still connect without post-quantum key exchange, and upgrade those clients rather than silencing the warning.

## 6. cloudflared 2026.11.2

cloudflared 2026.11.2 has a `--post-quantum` flag, with the alias `--pq` and the environment variable `TUNNEL_POST_QUANTUM`, whose help text reads "When given creates an experimental post-quantum secure tunnel" ([flag definition](https://github.com/cloudflare/cloudflared/blob/2026.11.2/cmd/cloudflared/tunnel/cmd.go#L883-L888); [CLI test](https://github.com/cloudflare/cloudflared/blob/2026.11.2/component-tests/test_pq.py#L18)). Its change log says that release 2025.1.1 introduced new post-quantum curves and the ability to use them for tunnels on the QUIC protocol, in FIPS and non-FIPS builds ([CHANGES](https://github.com/cloudflare/cloudflared/blob/2026.11.2/CHANGES.md#L20-L22)). Its release notes list, under 2026.5.0, a change that adopts `X25519MLKEM768` for QUIC and HTTP/2 ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L192-L211)), and its supervisor source says that HTTP/2 supports post-quantum key exchange the same way QUIC does ([tunnel.go](https://github.com/cloudflare/cloudflared/blob/2026.11.2/supervisor/tunnel.go#L566-L568)).

Without the flag, cloudflared runs in its default prefer mode, which offers `X25519MLKEM768`, then the deprecated `P256Kyber768Draft00`, then the classical P-256 as a fallback for peers without post-quantum support ([curve lists](https://github.com/cloudflare/cloudflared/blob/2026.11.2/crypto/curves.go#L18-L56); [default mode](https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L101-L107)). With `--post-quantum` or `--pq`, it switches to a strict mode that offers only those two post-quantum hybrid groups and no classical-only group ([strict mode](https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L56-L66); [modes](https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/features.go#L50-L58)). As this guide's advice, try the flag on one connector before setting it everywhere, and keep the other controls in [cloudflare.md](cloudflare.md) unchanged.

## 7. What not to do

- Do not treat pure ML-KEM key exchange as a defect. Hybrid key exchange (a classical and an ML-KEM component, as in `X25519MLKEM768`) is recommended, and the OpenSSL, Go and OpenSSH defaults above already prefer it; pure ML-KEM key exchange is an approved option, which Go, for one, supports as `MLKEM1024` when it is added to `CurvePreferences`, outside its default ([defaults](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43); [Go 1.27 release notes](https://go.dev/doc/go1.27)).
- Do not build a home-made combiner of classical and post-quantum key material, which is a finding. As this guide's advice, use the named hybrid groups and algorithms that OpenSSL, Go and OpenSSH ship, or Go's pure `MLKEM1024` (sections 1, 2 and 5).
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

The releases above are the ones this guide was checked against, and a release being newest does not make it safe. OpenSSL 4.1.1 is itself a security patch release ([OpenSSL 4.1.1 notes](https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32)), OpenSSH 10.6 contains a number of security fixes ([OpenSSH 10.6 release notes](https://www.openssh.com/txt/release-10.6)), and cloudflared 2026.11.1 bumped a dependency under a vulnerability ticket ([release notes](https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L6-L10)). Before you deploy or keep a version, read the project's security advisories for that exact version, and upgrade when a later release fixes one that applies to you.

## 10. Verify (REASONED: each check follows the cited OpenSSL 4.1.1, Go 1.27.4, nginx 1.31.10, HAProxy 3.5.0 and OpenSSH 10.6p2 sources; no listener is approved in the authoring environment and no OpenSSL, OpenSSH or server command ran there, so no exposed or fixed run is recorded, and nobody has observed these checks in their shipped form)

Run these checks on your own hosts, in a fresh shell. The first two are local and open no connection, the third block reads local configuration, and the fourth connects only to an SSH server you run; none of them probes a host you do not run.

1. Local TLS groups: on each host whose OpenSSL your servers use, `openssl list -tls1_3 -tls-groups` lists `X25519MLKEM768` in the fixed state, while an OpenSSL older than 3.5 lists no ML-KEM group, which is the exposed state (section 1). This shows what the library implements, not what a server is configured to offer, which the configuration block below covers, and it says nothing about a server that does not use this OpenSSL.
2. Local SSH algorithms: `ssh -Q kex` lists `mlkem768x25519-sha256` in the fixed state; a client whose list lacks it cannot use the default post-quantum exchange, which is the exposed state (section 5). This shows support, not the configured list.

The following block prints every configuration line that sets a group, curve or key exchange list, a `WarnWeakCrypto` value, or a Go `GODEBUG` key exchange setting, so that you can judge each one against section 7.

```bash
# REASONED: configuration overrides that can remove hybrid key exchange, per the cited nginx 1.31.10 source, HAProxy 3.5.0 manual, OpenSSH 10.6p2 manuals and Go 1.27.4 source; no deployment configuration exists in the authoring environment, so this block has not run.
# Read-and-judge, run on the host itself as a user that can read these directories: a classical-only list, WarnWeakCrypto no or no-pq-kex, or tlsmlkem=0 or tlssecpmlkem=0 is the exposed state;
# no such line, or lists that keep a hybrid group (recommended) or a pure ML-KEM group (an approved option), is the fixed state. The block exits 0 when grep read every path (finding nothing is not an error), 3 when grep reported an error, which leaves the listing incomplete, and 2 when grep is missing.
(                                 # a subshell, so the exit below ends only the subshell
  set +e                          # errexit off here, so grep finding nothing does not end the block early
  command -v grep >/dev/null 2>&1 || { echo "block exit 2; grep is not installed on this host; not checking"; exit 2; }
  grep -rnIE 'ssl_ecdh_curve|curves|KexAlgorithms|WarnWeakCrypto|tlsmlkem|tlssecpmlkem' /etc/nginx /etc/haproxy /etc/ssh /etc/systemd/system
  case $? in
    0|1) echo "block exit 0; the lines above, if any, are not classified, so judge each against section 7"; exit 0 ;;
    *) echo "block exit 3; grep reported an error above, such as a directory for software you do not run or a file it could not read, so the listing may be incomplete"; exit 3 ;;
  esac
)
```

The following block connects to an SSH server you run, from a client with OpenSSH 10.1 or later, so that the client's post-quantum warning can show; substitute your own host inside the quotes on its `set --` line.

```bash
# REASONED: the client-side post-quantum key exchange warning, per the cited OpenSSH 10.1 and 10.6 release notes and the OpenSSH 10.6p2 ssh_config manual; no SSH server is available in the authoring environment, so this block has not run against a host.
# Read-and-judge: a warning that the connection did not use post-quantum key exchange is the exposed state, and no such warning after ssh completes a login and runs true is the fixed state.
# The block exits 0 when ssh completes a login, 3 when it does not (a missing warning then shows nothing), and 2 if it refuses its input or ssh is missing.
(                                 # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_SSH_HOST'   # replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not connecting"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not connecting"; exit 2; }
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
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not connecting"; exit 2; }
  case "${1#*@}" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org|example.com.|example.net.|example.org.|*.example.com.|*.example.net.|*.example.org.) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own SSH host on the set -- line above; not connecting"; exit 2 ;;
  esac
  shopt -u nocasematch
  command -v ssh >/dev/null 2>&1 || { echo "ssh is not installed on this host; not connecting"; exit 2; }
  if ssh -o BatchMode=yes -o WarnWeakCrypto=yes "$1" true; then
    echo "block exit 0; ssh completed a login; the block does not classify its warnings, so judge any warning above against the comments"; exit 0
  else
    echo "block exit 3; ssh did not complete a login, so the absence of a warning shows nothing; read any warning above, and rerun from an account with key login"; exit 3
  fi
)
```

3. Server-side SSH: with OpenSSH 10.6 or later on the server and `WarnWeakCrypto` at its default, the server log records each client that connected without post-quantum key agreement, which is the exposed state for that client, and records nothing for a client that used it (section 5). Read the log after running the block above.
4. HAProxy group: on a test frontend, add the manual's `curve2name` response header for `ssl_fc_curve` and read it from your own client; a hybrid group name (recommended) or a pure ML-KEM group name (an approved option) is the fixed state and a classical name such as `x25519` is the exposed state (section 4). Remove the header afterwards.

## Sources (checked December 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- OpenSSL built-in default group list, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/ssl/t1_lib.c#L208-L215
- OpenSSL group list syntax, tuples and prefixes, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L137-L167
- OpenSSL default key share and firewall note, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L169-L179
- OpenSSL TLS 1.3 server group selection, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L198-L226
- OpenSSL curve and group function synonyms, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L300-L302
- OpenSSL group list syntax version history, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407
- OpenSSL ML-KEM and hybrid group history, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L403-L418
- OpenSSL openssl list -tls1_3 -tls-groups, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-list.pod.in#L203-L224
- OpenSSL 4.1.1 security patch release, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32
- OpenSSL 3.5 default groups and key shares, at openssl-4.1.1: https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L640-L645
- Go crypto/tls default key exchanges and GODEBUG settings, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43
- Go crypto/tls CurvePreferences, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821
- Go GODEBUG table entries tlsmlkem and tlssecpmlkem, at go1.27.4: https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66
- Go 1.27 release notes, at go1.27: https://go.dev/doc/go1.27
- Go 1.26 release notes, at go1.26: https://go.dev/doc/go1.26
- Caddy go.mod go directive, at v2.11.9: https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3
- Traefik go.mod go directive, at v3.8.0: https://github.com/traefik/traefik/blob/v3.8.0/go.mod#L3
- nginx ssl_ecdh_curve default, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L22
- nginx ssl_ecdh_curve merge, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/http/modules/ngx_http_ssl_module.c#L727-L728
- nginx ngx_ssl_ecdh_curve, at release-1.31.10: https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803
- HAProxy bind curves keyword, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720
- HAProxy ssl-default-bind-curves, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703
- HAProxy ssl_fc_curve sample fetch, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409
- HAProxy curve2name example, at v3.5.0: https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942
- OpenSSH default key exchange proposal, client and server, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/myproposal.h#L27-L41
- OpenSSH client KexAlgorithms, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L1326-L1359
- OpenSSH server KexAlgorithms, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L1064-L1130
- OpenSSH client WarnWeakCrypto, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L2265-L2278
- OpenSSH server WarnWeakCrypto, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/sshd_config.5#L2151-L2164
- OpenSSH client option order and -o form, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L44-L96
- OpenSSH client BatchMode, at V_10_6_P2: https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L363-L367
- OpenSSH 10.6 release notes, release 10.6: https://www.openssh.com/txt/release-10.6
- OpenSSH 10.4 release notes, release 10.4: https://www.openssh.com/txt/release-10.4
- OpenSSH 10.1 release notes, release 10.1: https://www.openssh.com/txt/release-10.1
- cloudflared post-quantum flag definition, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/cmd/cloudflared/tunnel/cmd.go#L883-L888
- cloudflared --post-quantum invocation in its component test, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/component-tests/test_pq.py#L18
- cloudflared curve lists for the prefer and strict modes, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/crypto/curves.go#L18-L56
- cloudflared strict mode set by the post-quantum option, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L56-L66
- cloudflared default prefer mode, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L101-L107
- cloudflared post-quantum mode definitions, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/features.go#L50-L58
- cloudflared change log for 2025.1.1, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/CHANGES.md#L20-L22
- cloudflared 2026.5.0 release note for X25519MLKEM768, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L192-L211
- cloudflared release notes for 2026.11.1, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L6-L10
- cloudflared HTTP/2 post-quantum comment, at 2026.11.2: https://github.com/cloudflare/cloudflared/blob/2026.11.2/supervisor/tunnel.go#L566-L568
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
- cloudflared: cloudflared source and notes (2026.11.2)
- grc: grc post-quantum roadmap (d43e580399aaadc37c9df1e86a6a9ce7ea9a6afb)

Claims (full source mapping in the JSON block below):

- threat (REASONED; openssh101): OpenSSH 10.1 warns about key agreement that is not post-quantum because of the store now, decrypt later risk; key exchange protects recorded traffic, so this guide turns post-quantum key exchange on now, recommending the hybrid form.
- grc-pointer (REASONED; grc): Migration timelines and governance belong to the grc roadmap at d43e580, linked as the timeline and governance source; this guide restates nothing from it.
- kex-policy (REASONED; openssl, go, go127, openssh): Hybrid key exchange is recommended and the OpenSSL, Go and OpenSSH defaults prefer it; pure ML-KEM key exchange, such as Go's opt-in MLKEM1024, is an approved option, not a defect; a home-made combiner is a finding.
- openssl-default (REASONED; openssl): OpenSSL 3.5 added ML-KEM and three hybrid groups and made hybrid groups the preferred default; at 4.1.1 DEFAULT starts with a hybrid tuple and predicts X25519MLKEM768 and X25519 key shares.
- openssl-syntax (REASONED; openssl): OpenSSL group lists use : between groups, / between tuples, and the *, ? and - prefixes; ? needs 3.3 and tuples, *, - and DEFAULT need 3.5; a server picks from the first tuple the client supports, with an HRR if needed.
- openssl-firewall (REASONED; openssl): Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * removes the prediction.
- openssl-list (REASONED; openssl): openssl list -tls1_3 -tls-groups prints the IANA names of the TLS 1.3 groups the build implements; an OpenSSL older than 3.5 lists no ML-KEM group.
- go-default (REASONED; go, go126, go127): Go 1.27.4 with empty CurvePreferences offers X25519MLKEM768 (from 1.24) and SecP256r1MLKEM768 and SecP384r1MLKEM1024 (from 1.26); tlsmlkem=0 and tlssecpmlkem=0 restore older defaults, and pure MLKEM1024 is opt-in.
- go-apps (REASONED; caddy, traefik, go): Caddy v2.11.9 and Traefik v3.8.0 go.mod files declare go 1.26.0 and go 1.27.0; that line does not show the toolchain that built a binary, so the Go defaults reach them only with such a toolchain and an empty list.
- nginx (REASONED; nginx): nginx 1.31.10 defaults ssl_ecdh_curve to auto, which leaves the OpenSSL default list in place; any other value goes unchanged to SSL_CTX_set1_curves_list.
- haproxy (REASONED; haproxy): HAProxy 3.5.0 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve.
- openssh-kex (REASONED; openssh): OpenSSH 10.6p2 lists mlkem768x25519-sha256 first in its default key exchange for client and server; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it; ssh -Q kex lists support.
- openssh-warn (REASONED; openssh101, openssh106, openssh): WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.
- cloudflared (REASONED; cloudflared): cloudflared 2026.11.2 has an experimental --post-quantum flag (alias pq, TUNNEL_POST_QUANTUM); by default it offers X25519MLKEM768, the deprecated P256Kyber768Draft00, then P-256, and with the flag only the first two.
- signatures (REASONED; go127, openssh104, openssh106): Go 1.27 adds ML-DSA to crypto/mldsa, crypto/x509 and TLS 1.3, and OpenSSH 10.6 enables ssh-mldsa44-ed25519, experimental in 10.4; this guide only inventories signatures and certificates.
- newest-not-safe (REASONED; openssl, openssh106, cloudflared): OpenSSL 4.1.1 is a security patch release, OpenSSH 10.6 has security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.
- verify-config (REASONED; nginx, haproxy, openssh, go): The configuration block prints ssl_ecdh_curve, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines; a classical-only list or a disabling setting is exposed, a hybrid or pure ML-KEM list fixed, and a grep error exits 3.
- verify-ssh (REASONED; openssh, openssh101): The guarded SSH block refuses example domains and connects to the reader's own server with BatchMode and WarnWeakCrypto set; a post-quantum warning is the exposed state, no warning after a completed login the fixed state.

````json
{
  "schema": 1,
  "checked": "2026-12-03",
  "documentation_checked": "2026-12",
  "body_sha256": "3a017d4b342a233f7c2bdd614cb14258a0b02c3a3779315a49a8dca01824a728",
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
        "s326c3de4164a": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man3/SSL_CTX_set1_curves.pod#L400-L407",
        "scc9ea84ab280": "https://github.com/openssl/openssl/blob/openssl-4.1.1/NEWS.md#L29-L32"
      }
    },
    "go": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.4",
      "sources": {
        "s4518c479eb2c": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/common.go#L807-L821",
        "s55eb719f96c5": "https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/defaults.go#L16-L43",
        "s10ddf416790f": "https://github.com/golang/go/blob/go1.27.4/src/internal/godebugs/table.go#L65-L66"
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
        "s18f4e5f27e42": "https://github.com/nginx/nginx/blob/release-1.31.10/src/event/ngx_event_openssl.c#L1774-L1803"
      }
    },
    "haproxy": {
      "name": "HAProxy configuration manual",
      "basis": "v3.5.0",
      "sources": {
        "s6a833a356100": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L18714-L18720",
        "s6116563a9cfb": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L3698-L3703",
        "s53efd023e4f3": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L28401-L28409",
        "s2c202e755e13": "https://github.com/haproxy/haproxy/blob/v3.5.0/doc/configuration.txt#L22942"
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
        "s61b7e1c650b7": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh_config.5#L363-L367"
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
      "basis": "2026.11.2",
      "sources": {
        "s41a951993090": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/cmd/cloudflared/tunnel/cmd.go#L883-L888",
        "sf3baae6874d1": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/component-tests/test_pq.py#L18",
        "sd5f7bc23b5f7": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/crypto/curves.go#L18-L56",
        "s99916e720763": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L56-L66",
        "sdbe576dc3d67": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/selector.go#L101-L107",
        "s6b1c9738973b": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/features/features.go#L50-L58",
        "sf3526d91bf05": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/CHANGES.md#L20-L22",
        "s8c3966d425b5": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L192-L211",
        "s4d9efdf015a8": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/supervisor/tunnel.go#L566-L568",
        "s7925c8ff159b": "https://github.com/cloudflare/cloudflared/blob/2026.11.2/RELEASE_NOTES#L6-L10"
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
    "openssl-firewall": {"text": "Rarely, the default X25519MLKEM768 key share makes a ClientHello too large for faulty firewalls; prepending ?X25519MLKEM768: without * removes the prediction.", "components": ["openssl"], "sources": ["openssl:se377a170f595"], "status": "REASONED"},
    "openssl-list": {"text": "openssl list -tls1_3 -tls-groups prints the IANA names of the TLS 1.3 groups the build implements; an OpenSSL older than 3.5 lists no ML-KEM group.", "components": ["openssl"], "sources": ["openssl:s6c22e40ba53e", "openssl:s80c977052115"], "status": "REASONED"},
    "go-default": {"text": "Go 1.27.4 with empty CurvePreferences offers X25519MLKEM768 (from 1.24) and SecP256r1MLKEM768 and SecP384r1MLKEM1024 (from 1.26); tlsmlkem=0 and tlssecpmlkem=0 restore older defaults, and pure MLKEM1024 is opt-in.", "components": ["go", "go126", "go127"], "sources": ["go:s4518c479eb2c", "go:s55eb719f96c5", "go:s10ddf416790f", "go126:s9a02d8a0d39b", "go127:s2ed82c6aacfc"], "status": "REASONED"},
    "go-apps": {"text": "Caddy v2.11.9 and Traefik v3.8.0 go.mod files declare go 1.26.0 and go 1.27.0; that line does not show the toolchain that built a binary, so the Go defaults reach them only with such a toolchain and an empty list.", "components": ["caddy", "traefik", "go"], "sources": ["caddy:s46eaca457530", "traefik:sb6a04d072531", "go:s4518c479eb2c"], "status": "REASONED"},
    "nginx": {"text": "nginx 1.31.10 defaults ssl_ecdh_curve to auto, which leaves the OpenSSL default list in place; any other value goes unchanged to SSL_CTX_set1_curves_list.", "components": ["nginx"], "sources": ["nginx:s14a95bc69765", "nginx:s4c3cc4e94554", "nginx:s18f4e5f27e42"], "status": "REASONED"},
    "haproxy": {"text": "HAProxy 3.5.0 sets groups with curves or ssl-default-bind-curves as a colon-delimited list and names no ML-KEM group, so a hybrid name must be confirmed; ssl_fc_curve reports the negotiated curve.", "components": ["haproxy"], "sources": ["haproxy:s6a833a356100", "haproxy:s6116563a9cfb", "haproxy:s53efd023e4f3", "haproxy:s2c202e755e13"], "status": "REASONED"},
    "openssh-kex": {"text": "OpenSSH 10.6p2 lists mlkem768x25519-sha256 first in its default key exchange for client and server; a KexAlgorithms value with +, - or ^ edits the default and a plain list replaces it; ssh -Q kex lists support.", "components": ["openssh"], "sources": ["openssh:s5b47124d3ea9", "openssh:sacdcb6d74b7c", "openssh:sc588ffff053e"], "status": "REASONED"},
    "openssh-warn": {"text": "WarnWeakCrypto warns in ssh from 10.1 and logs in sshd from 10.6 when key agreement is not post-quantum; it is on by default, and no-pq-kex or no silences it.", "components": ["openssh101", "openssh106", "openssh"], "sources": ["openssh101:sb1ddc8a2567a", "openssh106:sff57910a10e0", "openssh:sbb876d631b3d", "openssh:s8584184dc73c"], "status": "REASONED"},
    "cloudflared": {"text": "cloudflared 2026.11.2 has an experimental --post-quantum flag (alias pq, TUNNEL_POST_QUANTUM); by default it offers X25519MLKEM768, the deprecated P256Kyber768Draft00, then P-256, and with the flag only the first two.", "components": ["cloudflared"], "sources": ["cloudflared:s41a951993090", "cloudflared:sf3baae6874d1", "cloudflared:sd5f7bc23b5f7", "cloudflared:s99916e720763", "cloudflared:sdbe576dc3d67", "cloudflared:s6b1c9738973b", "cloudflared:sf3526d91bf05", "cloudflared:s8c3966d425b5", "cloudflared:s4d9efdf015a8"], "status": "REASONED"},
    "signatures": {"text": "Go 1.27 adds ML-DSA to crypto/mldsa, crypto/x509 and TLS 1.3, and OpenSSH 10.6 enables ssh-mldsa44-ed25519, experimental in 10.4; this guide only inventories signatures and certificates.", "components": ["go127", "openssh104", "openssh106"], "sources": ["go127:s2ed82c6aacfc", "openssh104:s27d7657f5349", "openssh106:sff57910a10e0"], "status": "REASONED"},
    "newest-not-safe": {"text": "OpenSSL 4.1.1 is a security patch release, OpenSSH 10.6 has security fixes and cloudflared 2026.11.1 has a vulnerability-ticket bump, so check advisories for the exact version.", "components": ["openssl", "openssh106", "cloudflared"], "sources": ["openssl:scc9ea84ab280", "openssh106:sff57910a10e0", "cloudflared:s7925c8ff159b"], "status": "REASONED"},
    "verify-config": {"text": "The configuration block prints ssl_ecdh_curve, curves, KexAlgorithms, WarnWeakCrypto and tlsmlkem or tlssecpmlkem lines; a classical-only list or a disabling setting is exposed, a hybrid or pure ML-KEM list fixed, and a grep error exits 3.", "components": ["nginx", "haproxy", "openssh", "go"], "sources": ["nginx:s18f4e5f27e42", "haproxy:s6a833a356100", "openssh:sacdcb6d74b7c", "openssh:sc588ffff053e", "go:s55eb719f96c5"], "status": "REASONED", "verify": [1]},
    "verify-ssh": {"text": "The guarded SSH block refuses example domains and connects to the reader's own server with BatchMode and WarnWeakCrypto set; a post-quantum warning is the exposed state, no warning after a completed login the fixed state.", "components": ["openssh", "openssh101"], "sources": ["openssh:sbb876d631b3d", "openssh:s774b25458430", "openssh:s61b7e1c650b7", "openssh101:sb1ddc8a2567a"], "status": "REASONED", "verify": [2]}
  }
}
````
<!-- version-basis:end -->
