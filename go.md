# Go: TLS and authentication with net/http

Go is a programming language whose standard `net/http` package can serve web apps and APIs. This guide helps your AI assistant deploy a Go service securely, including a loopback bind behind a TLS proxy or HTTPS in Go itself, authentication, private diagnostic endpoints, and request limits with server timeouts.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/go.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Go certificate-store qualification 1.27, Go header-count qualification 1.27, Go per-request deadline minimum 1.20+, Go Request.Host source 1.27.4, Go environment source go1.27.5, Go crypto/tls source go1.27.5, Go release history go1.27.5, and CPython socket documentation v3.15.2, plus 3 more recorded bases; 1 further source is pinned to a commit and 8 carry no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 44 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Preferred production layout: bind the Go server to `127.0.0.1` and terminate TLS in a reverse proxy ([caddy.md](caddy.md), [nginx.md](nginx.md)) or behind [cloudflare.md](cloudflare.md). `net/http` can also terminate TLS itself, shown below. Certificates: [free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md).

Each Go snippet below opens with the imports it needs. Every import path except `golang.org/x/crypto/bcrypt` and `golang.org/x/time/rate` is a package listed in the [Go standard library index](https://pkg.go.dev/std). The `go get` lines for those two packages' modules follow their snippets in section 3.

## 1. HTTPS directly in Go

```go
import (
    "crypto/tls"
    "log"
    "net/http"
    "time"
)

const canonicalHost = "app.example.com"   // r.Host comes from the client; never reflect it in the redirect.
go http.ListenAndServe(":80", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {   // port 80 only redirects
    target := r.URL.RequestURI()
    // Opaque or absolute-form targets can yield non-path values; only append an origin-form path.
    if len(target) == 0 || target[0] != '/' {
        target = "/"
    }
    http.Redirect(w, r, "https://"+canonicalHost+target, http.StatusMovedPermanently)
}))
srv := &http.Server{
    Addr:              ":443",
    Handler:           mux,
    ReadHeaderTimeout: 10 * time.Second,
    TLSConfig:         &tls.Config{MinVersion: tls.VersionTLS12},
}
log.Fatal(srv.ListenAndServeTLS("/etc/ssl/certs/server.crt", "/etc/ssl/private/server.key"))   // cert file: leaf, then intermediates
```

Set `canonicalHost` to your canonical hostname (no scheme or path) and append only an origin-form path (falling back to `/` for non-path values from opaque or absolute-form targets), so neither a forged Host nor a crafted request target can turn this into an open redirect.

crypto/tls already defaults to a TLS 1.2 minimum (as of September 2026); setting `MinVersion` keeps that true when a config is copied or a default shifts. Binding ports below 1024 needs root or `CAP_NET_BIND_SERVICE` on Linux's usual configuration (the per-namespace `net.ipv4.ip_unprivileged_port_start` defaults to 1024 but is configurable), one more reason to prefer the proxy layout.

Hybrid post-quantum key exchange is recommended for TLS 1.3. See [post-quantum.md](post-quantum.md). With the standard `go1.27.5` defaults, [`crypto/tls`](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50) prefers `X25519MLKEM768`, `SecP256r1MLKEM768`, and `SecP384r1MLKEM1024` ahead of `CurveP384`, `CurveP521`, `X25519`, and `CurveP256`. Pure `MLKEM1024` is an approved option. Add it to `Config.CurvePreferences` to make it eligible for [TLS 1.3](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L155-L168), subject to [Go's policy filters](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1292-L1324).

An empty [`Config.CurvePreferences`](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828) uses the defaults. A non-empty list [replaces the default group selection](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1292-L1324) and omits any hybrid groups absent from that list. Leave it empty unless you need to restrict groups. Go uses its own order, not the order of your list. If you need a list, name the three hybrids, `CurveP384` and `X25519`, and add `CurveP256` only for an old client ([post-quantum.md](post-quantum.md) says until when), or while one of your certificates has a P-256 key and TLS 1.2 clients connect. Without it, Go does not count such a certificate as [a match](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1498-L1523), and when nothing matches it presents [the first certificate](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1384-L1391), which can belong to another name (read in the source, not run).

Go 1.27.5 changed two things for a client that leaves the list empty ([`defaults.go`](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50)):

- The classical order was `X25519`, `CurveP256`, `CurveP384`, `CurveP521` in Go 1.27.4. It is now `CurveP384`, `CurveP521`, `X25519`, `CurveP256`.
- Its first TLS 1.3 message sends a key share for `CurveP384` beside `X25519MLKEM768`, where Go 1.27.4 sent one for `X25519`. A server that accepts only `X25519` therefore costs one more round trip (this guide's reading).

If a peer fails after the upgrade, `GODEBUG=tlsdemote256ecc=0` brings back the old order and key shares. Use it only to find the cause, then fix the peer.

Go 1.27.5 also added the settings `tlskex` and `tlsauth` ([GODEBUG table](https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L64-L66)). With the value `pq` in either one, Go refuses TLS below 1.3 ([supportedVersions](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1240-L1249)), and refuses key exchange (`tlskex`) or certificates (`tlsauth`) that are not post-quantum. Set neither on a public service, because classical clients or certificates would then fail. This guide has not read the file that defines their other values.

For the default group selection, `GODEBUG=tlsmlkem=0` disables all three hybrids. `GODEBUG=tlssecpmlkem=0` disables `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`. Keep both defaults to retain the hybrid groups. Go documents the settings in [`defaults.go`](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50) and records them in [the GODEBUG table](https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69).

After the handshake, [`tls.ConnectionState.CurveID`](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L251-L270) reports the group negotiated on that connection only. For a `tls.Conn`, read `conn.ConnectionState().CurveID`; in a handler on a Go TLS listener, read `r.TLS.CurveID` only when `r.TLS` is not nil, as the section 8 wrapper checks. Behind a TLS-terminating proxy, the backend connection does not show your clients' group, so check the public endpoint with step 1 of section 10 in [post-quantum.md](post-quantum.md). `X25519MLKEM768`, `SecP256r1MLKEM768` or `SecP384r1MLKEM1024` (recommended) or `MLKEM1024` (an approved option) is the fixed state for that connection, and `X25519`, `CurveP256`, `CurveP384` or `CurveP521` is classical key exchange, the exposed state. Zero after a completed handshake below TLS 1.3 (`Version`) is also the exposed state, because Go reports zero for legacy RSA key exchange and the hybrid and `MLKEM1024` groups are TLS 1.3 only. Zero on TLS 1.3, an unrecognized value, or a failed handshake leaves the connection unverified.

Guide advice: run the newest Go patch release (`go1.27.5`, released 2026-12-08, as of January 2027). The [Go release history](https://go.dev/doc/devel/release) records security fixes in `net/http`, `mime` and `encoding/json` in `go1.27.5`, in `net/http` and the toolchain in `go1.27.4`, in `crypto/x509` in `go1.27.3`, and in `crypto/tls` and `net/http` in `go1.27.2`. On the 1.26 branch, run `go1.26.12` or later: it was released on the same day, with security fixes in `mime`, `mime/multipart` and `net/http`. Running the newest release is not the same as being safe, so check security advisories for the exact Go version you deploy.

Certificate chain: if browsers use this service and its certificate does not come from Let's Encrypt, check now, and before 23 February 2027, that no CA certificate in its chain has a P-256 key: [who must act, and the check](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027).

## 2. Behind a proxy

```go
import (
    "log"
    "net/http"
    "time"
)

srv := &http.Server{Addr: "127.0.0.1:8080", Handler: mux, ReadHeaderTimeout: 10 * time.Second}
log.Fatal(srv.ListenAndServe())
```

`http.Server` has no trusted-proxy setting: `r.RemoteAddr` is the proxy, and `X-Forwarded-For` and `X-Forwarded-Proto` are ordinary request headers that anyone who can reach the port could set. Read them only when the listener is loopback-only and the proxy overwrites them, and set `Strict-Transport-Security` and the other headers at the proxy per [headers.md](headers.md).

## 3. Authentication

Follow [authentication.md](authentication.md). Password hashing with `golang.org/x/crypto/bcrypt`:

```go
import "golang.org/x/crypto/bcrypt"

hash, err := bcrypt.GenerateFromPassword([]byte(password), 12)   // DefaultCost is 10; input above 72 bytes is rejected
err = bcrypt.CompareHashAndPassword(hash, []byte(password))     // nil on match
```

This snippet imports `golang.org/x/crypto/bcrypt` from the `golang.org/x/crypto` module ([v0.59.0 package page](https://pkg.go.dev/golang.org/x/crypto@v0.59.0/bcrypt), [module proxy record](https://proxy.golang.org/golang.org/x/crypto/@v/v0.59.0.info)). Add that release with `go get golang.org/x/crypto@v0.59.0`, which is the form `go get example.com/theirmodule@v1.3.4` that [Managing dependencies](https://go.dev/doc/modules/managing-dependencies) gives for a specific numbered version, applied to this module path and release.

`golang.org/x/crypto/argon2` is the alternative: `argon2.IDKey(password, salt, time, memory, threads, keyLen)` returns raw bytes, so you store the random salt and the parameters next to the result. Its documentation carries the RFC 9106 parameter sets (`time=1, memory=2 GiB, threads=4`, or `time=3, memory=64 MiB, threads=4` where memory is short).

Session cookie with the flags set:

```go
import "net/http"

http.SetCookie(w, &http.Cookie{
    Name: "session", Value: token, Path: "/",
    Secure: true, HttpOnly: true, SameSite: http.SameSiteLaxMode,
})
```

Rate-limit the login handler with `golang.org/x/time/rate` (one limiter here; key a map of limiters by the proxy-supplied client address for per-client limits):

```go
import (
    "net/http"
    "time"

    "golang.org/x/time/rate"
)

var loginLimiter = rate.NewLimiter(rate.Every(3*time.Second), 5)   // about 20 per minute, burst 5
if !loginLimiter.Allow() { http.Error(w, "too many requests", http.StatusTooManyRequests); return }
```

This snippet imports `golang.org/x/time/rate` from the `golang.org/x/time` module ([v0.16.0 package page](https://pkg.go.dev/golang.org/x/time@v0.16.0/rate), [module proxy record](https://proxy.golang.org/golang.org/x/time/@v/v0.16.0.info)). Add that release with `go get golang.org/x/time@v0.16.0`, which is the form `go get example.com/theirmodule@v1.3.4` that [Managing dependencies](https://go.dev/doc/modules/managing-dependencies) gives for a specific numbered version, applied to this module path and release.

Guide advice: API keys and tokens come from the environment, never from literals in the source; generate them per [authentication.md](authentication.md). Go go1.27.5 documents [`os.Getenv(key)` and `os.LookupEnv(key)`](https://github.com/golang/go/blob/go1.27.5/src/os/env.go#L98-L115): `Getenv` returns the value, or an empty string when unset; `LookupEnv` returns the value (possibly empty) and `true` when present, or an empty string and `false` when unset. If configuration needs to distinguish an unset token from an empty one, use the boolean returned by `LookupEnv`. These APIs load values; token generation stays delegated to [authentication.md](authentication.md).

SSO: `github.com/coreos/go-oidc/v3/oidc` pairs with `golang.org/x/oauth2`; `oidc.NewProvider(ctx, issuer)` discovers the provider and `provider.Verifier(&oidc.Config{ClientID: clientID})` checks ID token signature, issuer, audience, and expiry. The allowlist checks that follow are in [oidc-integration.md](oidc-integration.md).

MFA: this guide advises app-level TOTP with [pquerna/otp](https://github.com/pquerna/otp) (v1.5.0), or a fronting identity layer such as Cloudflare Access or Authelia; requirements in [mfa.md](mfa.md). Cloudflare Access [independent MFA](https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/access-settings/independent-mfa.mdx#L15-L24) can require a TOTP authenticator or WebAuthn security key after IdP login; its [MFA settings](https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85) require organization-level enablement before application or policy configuration, and policy settings override application settings, which override organization settings. Authelia v4.39.28 [passkey login](https://github.com/authelia/authelia/blob/v4.39.28/docs/content/configuration/second-factor/webauthn.md#L69-L75) counts as a single factor and, by default, prompts for a password when the request requires MFA. Guide advice: require MFA in the effective policy and test that access without the second factor is denied; these citations do not establish MFA enforcement by default or enforcement in your Go deployment.

## 4. Client-side TLS discipline

Never set `InsecureSkipVerify: true`; the crypto/tls docs state it accepts any certificate and any host name, a machine-in-the-middle position unless you supply your own checks through `VerifyConnection` or `VerifyPeerCertificate` (which is not a deployment pattern to reach for casually). For an internal CA, trust the CA instead (see [self-signed.md](self-signed.md) for producing the file): `SSL_CERT_FILE=/path/ca.crt` (or `SSL_CERT_DIR`) overrides the system locations that `x509.SystemCertPool` reads, or add it in code:

```go
import (
    "crypto/tls"
    "crypto/x509"
    "log"
    "net/http"
    "os"
)

pool, err := x509.SystemCertPool()
if err != nil { log.Fatal(err) }
pem, err := os.ReadFile("/path/ca.crt")
if err != nil { log.Fatal(err) }
if !pool.AppendCertsFromPEM(pem) { log.Fatal("no certificate parsed from /path/ca.crt") }
client := &http.Client{Transport: &http.Transport{TLSClientConfig: &tls.Config{RootCAs: pool}}}
```

On Go 1.27, setting `SSL_CERT_FILE` or `SSL_CERT_DIR` bypasses the platform certificate-verification APIs on macOS and Windows unless you also set `GODEBUG=x509sslcertoverrideplatform=0`.

## 5. Keep diagnostic endpoints private

Importing `net/http/pprof` for its side effect registers `/debug/pprof/` (profiles, traces, `cmdline`, and requests that force a GC) on `http.DefaultServeMux`, and `expvar` registers `/debug/vars` (exposing `cmdline` and `memstats`) the same way. Neither package starts a listener by itself, but `http.ListenAndServe(addr, nil)`, or any server with a nil handler, serves the default mux, so a single stray import turns a public port into an information-disclosure and resource-exhaustion surface. Give the application its own mux and never mount diagnostics on it:

```go
import "net/http"

mux := http.NewServeMux()          // the app mux; assign it to Server.Handler, not the default mux
// ... register application routes on mux ...
```

If you need pprof or expvar, register them on a separate mux and serve it on loopback only, never through the public proxy:

```go
import (
    "expvar"
    "log"
    "net/http"
    "net/http/pprof"
    "time"
)

diag := http.NewServeMux()
diag.HandleFunc("/debug/pprof/", pprof.Index)              // import "net/http/pprof"; Index serves the named runtime profiles but not profile/trace/cmdline/symbol
diag.HandleFunc("/debug/pprof/profile", pprof.Profile)
diag.HandleFunc("/debug/pprof/trace", pprof.Trace)
diag.HandleFunc("/debug/pprof/cmdline", pprof.Cmdline)
diag.HandleFunc("/debug/pprof/symbol", pprof.Symbol)
diag.Handle("/debug/vars", expvar.Handler())
go func() { log.Fatal((&http.Server{Addr: "127.0.0.1:6060", Handler: diag, ReadHeaderTimeout: 10 * time.Second}).ListenAndServe()) }()
```

## 6. Bound request resources

Cap request bodies per endpoint so a large or slow upload cannot exhaust memory. `http.MaxBytesReader` wraps the body and makes reads past the limit fail; it does not send the 413 for you, so handle the error:

```go
import (
    "encoding/json"
    "errors"
    "net/http"
)

r.Body = http.MaxBytesReader(w, r.Body, 1<<20)   // 1 MiB example policy, choose per endpoint
dec := json.NewDecoder(r.Body)                   // build the decoder AFTER wrapping, or the cap is not applied
if err := dec.Decode(&v); err != nil {           // v is the endpoint's destination value
    var mbe *http.MaxBytesError
    if errors.As(err, &mbe) { http.Error(w, "request body too large", http.StatusRequestEntityTooLarge); return }
    http.Error(w, "bad request", http.StatusBadRequest); return
}
```

Header size is a separate control: `Server.MaxHeaderBytes` defaults to `1 << 20` (1 MiB, covering the request line and headers, not the body), and Go 1.27 adds `Server.MaxHeaderValueCount` (default 500) to bound the number of header values. Neither substitutes for the body limit above; set the body limit where you read untrusted input.

## 7. Set server deadlines

The `ReadHeaderTimeout` in the examples above bounds only header reading; add the rest of the `http.Server` deadlines so a slow body, a slow reader, or an idle keep-alive connection cannot hold a goroutine open:

```go
import (
    "net/http"
    "time"
)

srv := &http.Server{
    Addr:              "127.0.0.1:8080",
    Handler:           mux,
    ReadHeaderTimeout: 10 * time.Second,   // slow-header / Slowloris
    ReadTimeout:       30 * time.Second,   // whole request incl. body
    WriteTimeout:      60 * time.Second,   // slow readers
    IdleTimeout:       60 * time.Second,   // keep-alive between requests
}
```

These are a starting policy for short, bounded requests, not Go defaults. For `ReadTimeout` and `WriteTimeout`, a zero or negative value disables that timeout; for `ReadHeaderTimeout` and `IdleTimeout`, zero instead falls back to `ReadTimeout`, so a negative value disables them, as does zero when `ReadTimeout` is itself zero or negative. Give the port-80 redirect server the same deadlines (the `http.ListenAndServe` helper sets none). For genuinely long uploads or streaming, keep the server defaults generous and set a per-request budget with `http.NewResponseController(w)` (`SetReadDeadline`/`SetWriteDeadline`, Go 1.20+), handling the unsupported-operation error.

## 8. Security headers when Go terminates TLS

Section 2 sets `Strict-Transport-Security` and the rest at the proxy. When Go terminates its own TLS instead, set them in a middleware wrapper that runs before the handler commits the response, and send HSTS only over TLS:

```go
import "net/http"

func secure(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("X-Content-Type-Options", "nosniff")
        if r.TLS != nil { w.Header().Set("Strict-Transport-Security", "max-age=63072000; includeSubDomains") }
        next.ServeHTTP(w, r)
    })
}
```

Defer the full header catalogue and values to [headers.md](headers.md); do not send HSTS over plain HTTP. Install it with `srv.Handler = secure(mux)` (or wrap your router); defining the wrapper alone adds no headers. (Go enables HTTP/2 automatically for HTTPS servers, and a `Server.HTTP2` field (`HTTP2Config`) tunes it on current releases, but leave the maintained cipher and curve defaults and the TLS 1.2 minimum from section 1 alone unless you have a specific requirement.)

## 9. Verify (REASONED: TLS, authentication, listener and diagnostic expectations follow the Go Sources below; no deployment run or outcome is recorded in this guide. This metadata-only review has no deployed Go service, proxy or outside-network probe host.)

```bash
(                                       # a subshell, so your own script arguments are untouched
  trap - DEBUG RETURN ERR               # assumes a clean shell (CONTRIBUTING rule 7); inherited traps cleared, so no trap reads the redirect target captured below
  set +x +a +e                          # tracing and allexport off, so the redirect target is never traced; errexit off, so a check that ends nonzero is recorded below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST'   # the deployment's canonical public host name (the one http:// must redirect to), no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute your public host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch   # every match below compares letter case exactly again
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (ss or curl is missing, recorded only while nothing else was), which outranks 0
  if command -v curl >/dev/null; then   # a missing curl skips the three requests below and is recorded as a refusal, ranked as above
    set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' -o /dev/null -w '%{http_code} %{redirect_url}\n' "http://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}" # curl's exit status, then the HTTP code and redirect target
    printf 'HTTP %s\n' "${4%% *}"         # expect 301 to https:// plus the host above and a path; only the status prints, never the redirect target, a header or a cookie value
    shopt -s nocasematch                # the scheme and host name ignore letter case
    case "$3:$4" in
      "0:301 https://$1/"*|"0:301 https://$1:443/"*) ;;
      0:2*) echo "FINDING: http://$1/ answered HTTP ${4%% *} over plain HTTP instead of redirecting"; set -- "$1" 1 ;;
      "0:3"??" https://$1/"*|"0:3"??" https://$1:443/"*) echo "HTTP ${4%% *} redirects to https://$1/ with a status other than 301; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      "0:3"??" http"*) echo "FINDING: http://$1/ redirects somewhere other than https://$1/"; set -- "$1" 1 ;;
      0:*) echo "HTTP ${4%% *} from http://$1/ is neither the 301 pass nor a finding; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the redirect request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    shopt -u nocasematch                # every match below compares letter case exactly again
    curl -q -g -sI -o /dev/null "https://$1/"   # succeeds without -k; the headers go to /dev/null, so no cookie value prints
    set -- "$1" "$2" "$?"               # the 3rd value is that request's exit status
    [ "$3" = 0 ] || { echo "curl exit $3: the HTTPS request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
    set -- "$1" "$2" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/api"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}" # curl's exit status, then the HTTP code
    printf '%s\n' "$4"                  # 401 or 403 without credentials
    case "$3:$4" in
      0:401|0:403) ;;
      0:2??) echo "FINDING: /api answered $4 without credentials"; set -- "$1" 1 ;;
      0:*) echo "HTTP $4 from /api is neither the 401 or 403 pass nor a 2xx finding; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the /api request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
  else
    echo "curl is not installed here; not probing the redirect, HTTPS and /api routes"
    case "$2" in 0) set -- "$1" 2 ;; esac
  fi
  if command -v ss >/dev/null; then
    ss -tlnp   # read every listener; REPLACE_WITH_BINARY_NAME: behind a proxy: 127.0.0.1 only
    set -- "$1" "$2" "$?"               # the 3rd value is ss's exit status
    [ "$3" = 0 ] || { echo "ss -tlnp exit $3: the listener list failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
  else
    echo "ss is not installed here; not listing sockets"
    case "$2" in 0) set -- "$1" 2 ;; esac   # the refusal is the block's status only while no other part found something or was inconclusive
  fi
  if command -v curl >/dev/null; then   # a missing curl skips both diagnostic requests below and is recorded as a refusal, ranked as above
    set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' -o /dev/null -w '%{http_code}\n' http://127.0.0.1:6060/debug/pprof/; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}" # curl's exit status, then the HTTP code
    printf '%s\n' "$4"                  # local availability only: 200 here just means you enabled a diagnostic listener (section 5). What matters is off-host reachability, checked next.
    case "$3" in
      0) ;;
      7) echo "curl exit 7: nothing answers on loopback port 6060 at 127.0.0.1; the listener list above, if one was printed, shows any 6060 listener on another address" ;;
      *) echo "curl exit $3: the local diagnostic request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/debug/pprof/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}" # curl's exit status, then the HTTP code
    printf '%s\n' "$4"                  # diagnostics must never be routed on your PUBLIC app: expect 404, never 200
    case "$3:$4" in
      0:404) ;;
      0:200) echo "FINDING: /debug/pprof/ answered 200 on your public app"; set -- "$1" 1 ;;
      0:*) echo "HTTP $4 from /debug/pprof/ is neither the 404 pass nor the 200 finding; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the /debug/pprof/ request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
  else
    echo "curl is not installed here; not probing the diagnostic routes"
    case "$2" in 0) set -- "$1" 2 ;; esac
  fi
  echo "block exit $2; any listener list printed above and the local diagnostic answer are not classified, so judge them yourself"
  exit "$2"
)
```

REASONED: the missing-`ss` and missing-`curl` handling in the block above, per CONTRIBUTING rule 6 and the block's own text. When `command -v ss` finds no `ss`, the block prints `ss is not installed here; not listing sockets`, skips the listener list and still runs its other probes. When `command -v curl` finds no `curl`, the block prints a `curl is not installed here` line for each of its two groups of curl requests, skips those requests and still lists sockets. Either refusal makes the block's status 2 only while no other part has found something or been inconclusive, so a finding still exits 1 and an inconclusive part 3, whether it comes before or after the refusal, and a block that would otherwise pass exits 2, never 0. A `ss` that runs and fails is inconclusive and records 3.

```bash
(                                       # a subshell, so your own script arguments are untouched
  set +e                                # errexit off here, so the probe's status is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_SERVER_PUBLIC_IP'   # replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give one ASCII IPv4 or IPv6 address (this block refuses host names, xn-- forms included); not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the server's public address on the set -- line above; not probing"; exit 2 ;;
  esac
  command -v python3 >/dev/null || { echo "python3 is not installed here; not probing"; exit 2; }
  python3 -I -B - "$1" <<'PY'
# run from a machine OUTSIDE the server's network: the diagnostic listener (section 5) must not accept a TCP connection on 6060
import ipaddress
import socket
import sys

if sys.version_info < (3, 13):
    print("this probe needs Python 3.13 or newer, whose ipaddress module classifies the non-public ranges it refuses; not probing")
    sys.exit(2)

try:
    address = ipaddress.ip_address(sys.argv[1])
except ValueError:
    print("give the server's numeric public IP address on the set -- line; not probing")
    sys.exit(2)

if (not address.is_global or address.is_multicast or address.is_reserved
        or (address.version == 6 and address.is_site_local)):
    print("give the server's public unicast IP address, not a private, loopback, link-local, site-local, reserved, multicast or other non-global one; not probing")
    sys.exit(2)

family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
try:
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        probe.settimeout(5)
        probe.connect((str(address), 6060))
except ConnectionRefusedError:
    print("TCP 6060 refused the connection from this host: the pass from this vantage point, unless this host's own firewall or network rejects outbound TCP 6060")
    sys.exit(0)
except socket.timeout:
    print("TCP 6060 timed out from this host; inconclusive, because a dropping firewall and filtered outbound traffic from this host look the same")
    sys.exit(3)
except OSError as error:
    print(f"TCP 6060 connection failed ({error.strerror or type(error).__name__}); inconclusive")
    sys.exit(3)

print("FINDING: TCP 6060 accepted a connection from this host, so the diagnostic listener is reachable")
sys.exit(4)
PY
  set -- "$1" "$?"                      # the probe's status: 0 refusal, 4 finding, 2 not probing, 3 inconclusive; any other status is a Python failure
  case "$2" in
    0|2|3) ;;
    4) set -- "$1" 1 ;;                 # the finding is the block's status 1
    *) echo "python3 exit $2: the probe failed before classifying the connection; inconclusive"; set -- "$1" 3 ;;
  esac
  echo "block exit $2; a refusal passes only for this address from this probe host, and only if neither this host's firewall nor its network rejects outbound TCP 6060"
  exit "$2"
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- net/http (Server, ListenAndServeTLS, Cookie, SameSite, Redirect, Transport.TLSClientConfig): https://pkg.go.dev/net/http
- net/http Request.Host (Go 1.27.4, supplied by the client): https://pkg.go.dev/net/http@go1.27.4#Request
- crypto/tls (Config.MinVersion, InsecureSkipVerify, RootCAs): https://pkg.go.dev/crypto/tls
- crypto/x509 (SystemCertPool, SSL_CERT_FILE, AppendCertsFromPEM) (Go 1.27): https://pkg.go.dev/crypto/x509@go1.27.4
- golang.org/x/crypto/bcrypt: https://pkg.go.dev/golang.org/x/crypto/bcrypt
- golang.org/x/crypto/bcrypt package page, module golang.org/x/crypto (v0.59.0, checked November 2026): https://pkg.go.dev/golang.org/x/crypto@v0.59.0/bcrypt
- golang.org/x/crypto module proxy version record (v0.59.0, checked November 2026): https://proxy.golang.org/golang.org/x/crypto/@v/v0.59.0.info
- golang.org/x/crypto/argon2: https://pkg.go.dev/golang.org/x/crypto/argon2
- golang.org/x/time/rate: https://pkg.go.dev/golang.org/x/time/rate
- golang.org/x/time/rate package page, module golang.org/x/time (v0.16.0, checked November 2026): https://pkg.go.dev/golang.org/x/time@v0.16.0/rate
- golang.org/x/time module proxy version record (v0.16.0, checked November 2026): https://proxy.golang.org/golang.org/x/time/@v/v0.16.0.info
- Go managing dependencies, `go get` with a module path and with an `@` version (checked November 2026): https://go.dev/doc/modules/managing-dependencies
- Go standard library index, the standard-library import paths in the snippets (checked November 2026): https://pkg.go.dev/std
- go-oidc: https://pkg.go.dev/github.com/coreos/go-oidc/v3/oidc
- net/http/pprof and expvar register on DefaultServeMux: https://pkg.go.dev/net/http/pprof
- net/http MaxBytesReader, MaxBytesError, Server.MaxHeaderBytes / MaxHeaderValueCount (Go 1.27): https://pkg.go.dev/net/http@go1.27.4#MaxBytesReader
- net/http Server timeouts (ReadTimeout, WriteTimeout, IdleTimeout, ReadHeaderTimeout): https://pkg.go.dev/net/http#Server
- net/http ResponseController (per-request deadlines) (Go 1.20+): https://pkg.go.dev/net/http#ResponseController
- expvar (registers /debug/vars on the default mux): https://pkg.go.dev/expvar
- Linux ip-sysctl, ip_unprivileged_port_start (the privileged-port threshold is configurable): https://docs.kernel.org/networking/ip-sysctl.html#ip-unprivileged-port-start
- pquerna/otp TOTP support (v1.5.0, checked October 2026): https://github.com/pquerna/otp/blob/v1.5.0/README.md#L9
- Go environment loading (`go1.27.5`, checked January 2027), Getenv and LookupEnv including unset and empty values; token generation remains delegated to authentication.md: https://github.com/golang/go/blob/go1.27.5/src/os/env.go#L98-L115
- Cloudflare documentation `c896795b8e8bab68d05ae78d64c9cbcda1fdb104`, independent MFA and TOTP/WebAuthn factors (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/access-settings/independent-mfa.mdx#L15-L24
- Cloudflare documentation `c896795b8e8bab68d05ae78d64c9cbcda1fdb104`, MFA enforcement, policy precedence and organization-level prerequisite (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85
- Authelia source `v4.39.28`, single-factor passkey login and password prompt when a request requires MFA (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/configuration/second-factor/webauthn.md#L69-L75
- Go crypto/tls defaults (`go1.27.5`, checked January 2027), defaultCurveEnabled, curvePreferenceOrder, and tlsmlkem / tlssecpmlkem GODEBUG settings: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50
- Go crypto/tls CurveID constants and isTLS13OnlyKeyExchange (`go1.27.5`, checked January 2027), X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024 and MLKEM1024 restricted to TLS 1.3: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L155-L168
- Go crypto/tls ConnectionState.CurveID (`go1.27.5`, checked January 2027), negotiated key exchange mechanism reported on the connection: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L251-L270
- Go crypto/tls Config.CurvePreferences comment (`go1.27.5`, checked January 2027), default X25519MLKEM768, SecP256r1MLKEM768, and SecP384r1MLKEM1024 hybrid key exchanges and GODEBUG overrides: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828
- Go crypto/tls choice of a certificate, the first one when nothing matches (`go1.27.5`, checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1384-L1391
- Go crypto/tls ECDSA certificate match, only when its curve is enabled (`go1.27.5`, checked January 2027): https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1498-L1523
- Go crypto/tls Config.curvePreferences and Config.supportsCurve (`go1.27.5`, checked January 2027), non-empty CurvePreferences replacement of default group selection and TLS version and FIPS policy filtering: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1292-L1324
- Go internal/godebugs table (`go1.27.5`, checked January 2027), tlsmlkem (Changed 24, Old "0") and tlssecpmlkem (Changed 26, Old "0"): https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69
- Go release history (`go1.27.5`, checked January 2027), go1.27.5 net/http, mime and encoding/json security fixes, go1.27.2 crypto/tls and net/http security fixes, go1.27.3 crypto/x509 security fixes, go1.27.4 net/http and toolchain security fixes, and go1.26.12 mime and net/http security fixes: https://go.dev/doc/devel/release
- curl write-out `redirect_url` (`curl-7_75_0`, checked December 2026), the URL a redirect would have gone to when the request does not follow redirects: https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L91-L94
- curl write-out `http_code` (`curl-7_75_0`, checked December 2026), the numerical response code of the last HTTP transfer: https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L48-L51
- curl `--noproxy` (`curl-7_75_0`, checked December 2026), a single `*` matches all hosts and effectively disables the proxy: https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/noproxy.d#L7-L9
- curl `-o` / `--output` (`curl-7_75_0`, checked December 2026), writes output to the named file instead of stdout: https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/output.d#L8
- Python `ipaddress.ip_address` (CPython `v3.15.2` documentation, checked December 2026), an IPv4Address or IPv6Address, and ValueError for anything that is not a valid IPv4 or IPv6 address: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L38-L44
- Python `ipaddress` address `version` (CPython `v3.15.2` documentation, checked December 2026), 4 for IPv4 and 6 for IPv6: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L128-L130
- Python `ipaddress` `is_multicast` (CPython `v3.15.2` documentation, checked December 2026), true for an address reserved for multicast use: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L180-L183
- Python `ipaddress` `is_global` (CPython `v3.15.2` documentation, checked December 2026), true for addresses the IANA special-purpose registries define as globally reachable, with ranges reclassified in Python 3.13: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L185-L232
- Python `ipaddress` `is_reserved` (CPython `v3.15.2` documentation, checked December 2026), true for addresses the IETF notes as reserved, a list that excludes the former IPv6 site-local `fec0::/10`: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L239-L250
- Python `ipaddress` `is_site_local` (CPython `v3.15.2` documentation, checked December 2026), true for an IPv6 address reserved for site-local usage, deprecated by RFC 3879: https://github.com/python/cpython/blob/v3.15.2/Doc/library/ipaddress.rst#L361-L366
- Python `socket.socket` (CPython `v3.15.2` documentation, checked December 2026), AF_INET or AF_INET6 with SOCK_STREAM: https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L1478-L1484
- Python `socket.settimeout` (CPython `v3.15.2` documentation, checked December 2026), a non-zero value makes later socket operations raise `timeout` when it elapses: https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L2086-L2093
- Python `socket.timeout` (CPython `v3.15.2` documentation, checked December 2026), a deprecated alias of TimeoutError and a subclass of OSError: https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L347-L361
- Python timeouts and `connect` (CPython `v3.15.2` documentation, checked December 2026), connect is subject to the socket timeout, and the network stack may return its own connection timeout error: https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L2211-L2219
- Python `sys.argv` (CPython `v3.15.2` documentation, checked December 2026), the list of command line arguments passed to a Python script: https://github.com/python/cpython/blob/v3.15.2/Doc/library/sys.rst#L120-L124
- Python `sys.version_info` (CPython `v3.15.2` documentation, checked December 2026), a tuple of the major, minor, micro, releaselevel and serial version components: https://github.com/python/cpython/blob/v3.15.2/Doc/library/sys.rst#L2379-L2386
- Python `sys.exit` (CPython `v3.15.2` documentation, checked December 2026), an integer argument is the exit status, zero is successful termination and nonzero is abnormal termination: https://github.com/python/cpython/blob/v3.15.2/Doc/library/sys.rst#L552-L567
- Python `-` command line argument (CPython `v3.15.2` documentation, checked December 2026), reads commands from standard input and makes the first element of `sys.argv` `"-"`: https://github.com/python/cpython/blob/v3.15.2/Doc/using/cmdline.rst#L135-L142
- Python `-B` option (CPython `v3.15.2` documentation, checked December 2026), Python does not write `.pyc` files on the import of source modules: https://github.com/python/cpython/blob/v3.15.2/Doc/using/cmdline.rst#L266-L269
- Python `-I` option (CPython `v3.15.2` documentation, checked December 2026), isolated mode, which implies `-E`, `-P` and `-s`, in which `sys.path` contains neither the script's directory nor the user's site-packages directory and all `PYTHON*` environment variables are ignored: https://github.com/python/cpython/blob/v3.15.2/Doc/using/cmdline.rst#L320-L328
- Python `ConnectionRefusedError` (CPython `v3.15.2` documentation, checked December 2026), a subclass of ConnectionError raised when a connection attempt is refused by the peer, corresponding to errno ECONNREFUSED: https://github.com/python/cpython/blob/v3.15.2/Doc/builtins/exceptions.rst#L780-L784
- Go internal/godebugs table (`go1.27.5`, checked January 2027), tlsauth, tlsdemote256ecc and tlskex: https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L64-L66
- Go crypto/tls Config.supportedVersions (`go1.27.5`, checked January 2027), TLS below 1.3 dropped with tlskex or tlsauth at pq: https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1240-L1249


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- x509: Go certificate-store qualification (1.27)
- headers: Go header-count qualification (1.27)
- deadlines: Go per-request deadline minimum (1.20+)
- request: Go Request.Host source (1.27.4)
- go-env: Go environment source (go1.27.5)
- go-tls: Go crypto/tls source (go1.27.5)
- go-releases: Go release history (go1.27.5)
- py-socket: CPython socket documentation (v3.15.2)
- http: Go net/http documentation (unknown)
- tls: Go crypto/tls documentation (unknown)
- bcrypt: Go bcrypt documentation (unknown)
- argon: Go Argon2 documentation (unknown)
- rate: Go rate documentation (unknown)
- pprof: Go pprof documentation (unknown)
- expvar: Go expvar documentation (unknown)
- oidc: go-oidc documentation (v3)
- otp: pquerna/otp (v1.5.0)
- cf-docs: Cloudflare documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- authelia-source: Authelia source (v4.39.28)
- linux: Linux port-threshold documentation (unknown)

Claims (full source mapping in the JSON block below):

- tls (REASONED; http, tls): Direct TLS listens on :443 using the leaf-plus-intermediates certificate and private key; ReadHeaderTimeout is 10 seconds.
- redirect (REASONED; http, request): Port :80 sends a 301 to https:// plus the fixed canonicalHost and an origin-form request path; empty or non-path RequestURI values fall back to /. Never build the destination from r.Host.
- tls-min (REASONED; tls): crypto/tls defaults to TLS 1.2 minimum as of September 2026; explicitly set MinVersion=VersionTLS12.
- privilege (REASONED; linux): Linux privileged-port threshold defaults to 1024 but is configurable per namespace; root or CAP_NET_BIND_SERVICE is needed below it in the usual configuration.
- proxy (REASONED; http): Guide advice: bind 127.0.0.1:8080 behind a TLS proxy. net/http has no proxy trust setting. Guide advice: accept forwarded headers only from the isolated, overwriting proxy.
- proxy-headers (REASONED; http): Guide advice: set HSTS and other security headers at the proxy per the linked headers guide.
- bcrypt (REASONED; bcrypt): Guide advice: use bcrypt cost 12. DefaultCost is 10, inputs over 72 bytes are rejected and CompareHashAndPassword returns nil on match.
- argon (REASONED; argon): IDKey returns raw bytes. The argon2 package docs say to remember to get a good random salt. Guide advice: retain random salt and parameters. RFC 9106 choices are time=1/memory=2 GiB/threads=4 or time=3/memory=64 MiB/threads=4.
- cookies (REASONED; http): Guide advice: set session cookie Path=/, Secure, HttpOnly and SameSite=Lax.
- login-limit (REASONED; rate): A limiter every three seconds with burst five allows about 20/minute. Guide advice: use separate limiters keyed by trusted client address for per-client limits.
- tokens (REASONED; oidc, go-env): Guide advice: load tokens from the environment, never source literals, and generate them per authentication.md; generation stays delegated. Go go1.27.5 Getenv returns an empty string when unset or empty; use LookupEnv's boolean to distinguish them (false when unset, true when present).
- oidc (REASONED; oidc): NewProvider discovers the issuer; Verifier with ClientID checks ID-token signature, issuer, audience and expiry. Guide advice: apply separate allowlists.
- mfa (REASONED; oidc, otp, cf-docs, authelia-source): Guide advice: use app-level TOTP with pquerna/otp v1.5.0 or a fronting layer such as Cloudflare Access or Authelia; follow mfa.md. Configured Access policies or Authelia's MFA-required passkey flow can add a factor; the citations do not establish default MFA or deployed enforcement.
- client-validation (REASONED; tls): InsecureSkipVerify accepts any certificate and hostname unless custom VerifyConnection/VerifyPeerCertificate checks replace validation.
- client-ca (REASONED; tls, x509): Use SystemCertPool plus a checked AppendCertsFromPEM result and RootCAs, or override CA locations with SSL_CERT_FILE/SSL_CERT_DIR.
- platform-ca (REASONED; x509): Go 1.27 certificate-file/directory overrides bypass macOS/Windows platform verification unless GODEBUG=x509sslcertoverrideplatform=0 is also set.
- pprof (REASONED; pprof): Importing pprof registers /debug/pprof/ on DefaultServeMux; profiles, traces, cmdline and forced GC can disclose data or exhaust resources.
- expvar (REASONED; expvar): Importing expvar registers /debug/vars with cmdline and memstats on DefaultServeMux.
- diag-bind (REASONED; http, pprof, expvar): Imports do not start listeners; nil handlers serve DefaultServeMux. Guide advice: give the app its own mux and diagnostics a separate 127.0.0.1:6060 mux, never public proxy routing.
- body-limit (REASONED; headers): Wrap the body with MaxBytesReader before decoding; the example 1 MiB policy requires explicit MaxBytesError handling to return 413.
- header-size (REASONED; http): MaxHeaderBytes defaults to 1 MiB for request line and headers, independently of body limits.
- header-count (REASONED; headers): Go 1.27 adds MaxHeaderValueCount with default 500; this is separate from body limits.
- read-timeout (REASONED; http): ReadTimeout bounds the whole request including body; example 30 seconds, zero or negative disables it.
- write-timeout (REASONED; http): WriteTimeout bounds writing; example 60 seconds, zero or negative disables it.
- header-timeout (REASONED; http): ReadHeaderTimeout bounds headers; example 10 seconds, zero falls back to ReadTimeout and negative disables it.
- idle-timeout (REASONED; http): IdleTimeout bounds keep-alive idle time; example 60 seconds, zero falls back to ReadTimeout and negative disables it.
- redirect-timeout (REASONED; http): Guide advice: apply deadlines to the redirect server too. ListenAndServe sets none.
- request-deadlines (REASONED; deadlines): For long uploads/streaming, use generous server budgets and Go 1.20+ ResponseController read/write deadlines, handling unsupported operations.
- headers (REASONED; http): Guide advice: install secure(mux) before response commit for nosniff and TLS-only HSTS max-age=63072000 with includeSubDomains.
- http2 (REASONED; http, tls): HTTPS enables HTTP/2 automatically; Server.HTTP2 tunes it on current releases. Guide advice: retain maintained cipher/curve defaults.
- verify-redirect (REASONED; http): HTTP should return 301 to https:// plus the canonical host, optionally with :443, and a path; a plain-HTTP 2xx or a 3xx to any other target whose scheme begins with http is a finding, and anything else is inconclusive.
- verify-tls (REASONED; http, tls): HTTPS must succeed without -k.
- verify-auth (REASONED; http): The guide expects /api to return 401/403 without credentials; it records no valid-credential positive control.
- verify-bind (REASONED; http): Guide advice: inspect every listener for loopback-only application binding behind the proxy.
- verify-diag-local (REASONED; pprof): A local 6060/debug/pprof/ response of 200 establishes local availability only.
- verify-diag-route (REASONED; http, pprof): The public application /debug/pprof/ route should return 404, never 200.
- verify-diag-external (REASONED; http, pprof, py-socket): From outside the server network, a TCP connection to the actual public IP on 6060 must not complete: a refusal passes from that vantage point, a completed connection is the exposed state, and a connect timeout or any other connection error is inconclusive.
- request-host (REASONED; request): Go 1.27.4 Request.Host is supplied by the client; a fixed canonical hostname plus an origin-form path prevents forged Host or crafted request targets from selecting the redirect destination.
- tls-pq-defaults (REASONED; go-tls): At go1.27.5, crypto/tls enables X25519MLKEM768, SecP256r1MLKEM768, and SecP384r1MLKEM1024 by default for TLS 1.3 ahead of CurveP384, CurveP521, X25519, and CurveP256 when Config.CurvePreferences is empty.
- tls-pq-curves-override (REASONED; go-tls): A non-empty Config.CurvePreferences list replaces default group selection, so hybrid groups it omits are unavailable. On a Go-terminated connection, ConnectionState.CurveID gives the group: hybrid or MLKEM1024 is fixed, classical or zero below TLS 1.3 is exposed, and zero on TLS 1.3 or an unrecognized value is unverified. Leave CurvePreferences empty unless you must restrict groups.
- tls-pq-godebug (REASONED; go-tls): GODEBUG tlsmlkem=0 restores the pre-Go 1.24 default key exchanges (removing all three ML-KEM hybrids from the default list) and tlssecpmlkem=0 restores the pre-Go 1.26 default key exchanges (removing SecP256r1MLKEM768 and SecP384r1MLKEM1024 from it). Guide advice: keep both at their defaults to retain the hybrid groups.
- go-patch-releases (REASONED; go-releases): Go release history records security fixes in net/http, mime and encoding/json in go1.27.5, net/http and the toolchain in go1.27.4, crypto/x509 in go1.27.3, crypto/tls and net/http in go1.27.2, and mime and net/http in go1.26.12. Guide advice: run the newest patch release of your branch and check advisories for your exact version, as newest is not the same as safe.
- tls-1275-changes (REASONED; go-tls): Go 1.27.5 moved P-384 and P-521 ahead of X25519 and P-256, and its default client sends a P-384 key share beside X25519MLKEM768; GODEBUG tlsdemote256ecc=0 restores the old order and shares. New settings tlskex and tlsauth at pq refuse TLS below 1.3 and non-post-quantum key exchange or certificates.
- tls-p256-certificate (REASONED; go-tls): At go1.27.5, an ECDSA certificate matches a client only when its curve is enabled in the configuration, and when no certificate matches, crypto/tls presents the first one. Guide advice: keep CurveP256 in a list while a certificate has a P-256 key and TLS 1.2 clients connect. Read in the source, not run.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "2133dfe8478e73796474ab832be45b14a5199e16feb7b315977ea28b66e81052",
  "components": {
    "x509": {
      "name": "Go certificate-store qualification",
      "basis": "1.27",
      "sources": {
        "s1ea9cf450edd": "https://pkg.go.dev/crypto/x509@go1.27.4"
      }
    },
    "headers": {
      "name": "Go header-count qualification",
      "basis": "1.27",
      "sources": {
        "sb03097511d59": "https://pkg.go.dev/net/http@go1.27.4#MaxBytesReader"
      }
    },
    "deadlines": {
      "name": "Go per-request deadline minimum",
      "basis": "1.20+",
      "sources": {
        "s251e0db38b90": "https://pkg.go.dev/net/http#ResponseController"
      }
    },
    "request": {
      "name": "Go Request.Host source",
      "basis": "1.27.4",
      "sources": {
        "sb13f23279d3d": "https://pkg.go.dev/net/http@go1.27.4#Request"
      }
    },
    "go-env": {
      "name": "Go environment source",
      "basis": "go1.27.5",
      "sources": {
        "s5c82a6fc6e30": "https://github.com/golang/go/blob/go1.27.5/src/os/env.go#L98-L115"
      }
    },
    "go-tls": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.5",
      "sources": {
        "sd7e2a2ee225c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1498-L1523",
        "s065e860143ec": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1384-L1391",
        "s45b87dbeef45": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/defaults.go#L16-L50",
        "sd3d68004f992": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L155-L168",
        "s1e54d595c648": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L251-L270",
        "s7772f561ce7c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828",
        "s21004d212dc8": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1292-L1324",
        "sf67c3819da58": "https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L68-L69",
        "s2ca1b4a07b7f": "https://github.com/golang/go/blob/go1.27.5/src/internal/godebugs/table.go#L64-L66",
        "s9fd170f8e98d": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L1240-L1249"
      }
    },
    "go-releases": {
      "name": "Go release history",
      "basis": "go1.27.5",
      "sources": {
        "sb0a0ff88156d": "https://go.dev/doc/devel/release"
      }
    },
    "py-socket": {
      "name": "CPython socket documentation",
      "basis": "v3.15.2",
      "sources": {
        "s9333854ceaf8": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L347-L361",
        "s544eab096c3a": "https://github.com/python/cpython/blob/v3.15.2/Doc/library/socket.rst#L2211-L2219"
      }
    },
    "http": {
      "name": "Go net/http documentation",
      "basis": "unknown",
      "sources": {
        "s75405f80decc": "https://pkg.go.dev/net/http",
        "s6ab9e32b7795": "https://pkg.go.dev/net/http#Server"
      }
    },
    "tls": {
      "name": "Go crypto/tls documentation",
      "basis": "unknown",
      "sources": {
        "se2152a9c28fc": "https://pkg.go.dev/crypto/tls"
      }
    },
    "bcrypt": {
      "name": "Go bcrypt documentation",
      "basis": "unknown",
      "sources": {
        "s99bb1157593c": "https://pkg.go.dev/golang.org/x/crypto/bcrypt"
      }
    },
    "argon": {
      "name": "Go Argon2 documentation",
      "basis": "unknown",
      "sources": {
        "s95fa46eac674": "https://pkg.go.dev/golang.org/x/crypto/argon2"
      }
    },
    "rate": {
      "name": "Go rate documentation",
      "basis": "unknown",
      "sources": {
        "s5c3fdae5a0af": "https://pkg.go.dev/golang.org/x/time/rate"
      }
    },
    "pprof": {
      "name": "Go pprof documentation",
      "basis": "unknown",
      "sources": {
        "s0246034dddd1": "https://pkg.go.dev/net/http/pprof"
      }
    },
    "expvar": {
      "name": "Go expvar documentation",
      "basis": "unknown",
      "sources": {
        "se49529035a0c": "https://pkg.go.dev/expvar"
      }
    },
    "oidc": {
      "name": "go-oidc documentation",
      "basis": "v3",
      "sources": {
        "s60cc1d7a8fe6": "https://pkg.go.dev/github.com/coreos/go-oidc/v3/oidc"
      }
    },
    "otp": {
      "name": "pquerna/otp",
      "basis": "v1.5.0",
      "sources": {
        "scdd6f451714e": "https://github.com/pquerna/otp/blob/v1.5.0/README.md#L9"
      }
    },
    "cf-docs": {
      "name": "Cloudflare documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s7e793d13cf31": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/access-settings/independent-mfa.mdx#L15-L24",
        "s6f6104362214": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85"
      }
    },
    "authelia-source": {
      "name": "Authelia source",
      "basis": "v4.39.28",
      "sources": {
        "s38726e46de86": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/configuration/second-factor/webauthn.md#L69-L75"
      }
    },
    "linux": {
      "name": "Linux port-threshold documentation",
      "basis": "unknown",
      "sources": {
        "s12e5a0911ec2": "https://docs.kernel.org/networking/ip-sysctl.html#ip-unprivileged-port-start"
      }
    }
  },
  "claims": {
    "tls": {"text": "Direct TLS listens on :443 using the leaf-plus-intermediates certificate and private key; ReadHeaderTimeout is 10 seconds.", "components": ["http", "tls"], "sources": ["http:s75405f80decc", "tls:se2152a9c28fc"], "status": "REASONED"},
    "redirect": {"text": "Port :80 sends a 301 to https:// plus the fixed canonicalHost and an origin-form request path; empty or non-path RequestURI values fall back to /. Never build the destination from r.Host.", "components": ["http", "request"], "sources": ["http:s75405f80decc", "request:sb13f23279d3d"], "status": "REASONED"},
    "tls-min": {"text": "crypto/tls defaults to TLS 1.2 minimum as of September 2026; explicitly set MinVersion=VersionTLS12.", "components": ["tls"], "sources": ["tls:se2152a9c28fc"], "status": "REASONED"},
    "privilege": {"text": "Linux privileged-port threshold defaults to 1024 but is configurable per namespace; root or CAP_NET_BIND_SERVICE is needed below it in the usual configuration.", "components": ["linux"], "sources": ["linux:s12e5a0911ec2"], "status": "REASONED"},
    "proxy": {"text": "Guide advice: bind 127.0.0.1:8080 behind a TLS proxy. net/http has no proxy trust setting. Guide advice: accept forwarded headers only from the isolated, overwriting proxy.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED"},
    "proxy-headers": {"text": "Guide advice: set HSTS and other security headers at the proxy per the linked headers guide.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED"},
    "bcrypt": {"text": "Guide advice: use bcrypt cost 12. DefaultCost is 10, inputs over 72 bytes are rejected and CompareHashAndPassword returns nil on match.", "components": ["bcrypt"], "sources": ["bcrypt:s99bb1157593c"], "status": "REASONED"},
    "argon": {"text": "IDKey returns raw bytes. The argon2 package docs say to remember to get a good random salt. Guide advice: retain random salt and parameters. RFC 9106 choices are time=1/memory=2 GiB/threads=4 or time=3/memory=64 MiB/threads=4.", "components": ["argon"], "sources": ["argon:s95fa46eac674"], "status": "REASONED"},
    "cookies": {"text": "Guide advice: set session cookie Path=/, Secure, HttpOnly and SameSite=Lax.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED"},
    "login-limit": {"text": "A limiter every three seconds with burst five allows about 20/minute. Guide advice: use separate limiters keyed by trusted client address for per-client limits.", "components": ["rate"], "sources": ["rate:s5c3fdae5a0af"], "status": "REASONED"},
    "tokens": {"text": "Guide advice: load tokens from the environment, never source literals, and generate them per authentication.md; generation stays delegated. Go go1.27.5 Getenv returns an empty string when unset or empty; use LookupEnv's boolean to distinguish them (false when unset, true when present).", "components": ["oidc", "go-env"], "sources": ["oidc:s60cc1d7a8fe6", "go-env:s5c82a6fc6e30"], "status": "REASONED"},
    "oidc": {"text": "NewProvider discovers the issuer; Verifier with ClientID checks ID-token signature, issuer, audience and expiry. Guide advice: apply separate allowlists.", "components": ["oidc"], "sources": ["oidc:s60cc1d7a8fe6"], "status": "REASONED"},
    "mfa": {"text": "Guide advice: use app-level TOTP with pquerna/otp v1.5.0 or a fronting layer such as Cloudflare Access or Authelia; follow mfa.md. Configured Access policies or Authelia's MFA-required passkey flow can add a factor; the citations do not establish default MFA or deployed enforcement.", "components": ["oidc", "otp", "cf-docs", "authelia-source"], "sources": ["oidc:s60cc1d7a8fe6", "otp:scdd6f451714e", "cf-docs:s7e793d13cf31", "cf-docs:s6f6104362214", "authelia-source:s38726e46de86"], "status": "REASONED"},
    "client-validation": {"text": "InsecureSkipVerify accepts any certificate and hostname unless custom VerifyConnection/VerifyPeerCertificate checks replace validation.", "components": ["tls"], "sources": ["tls:se2152a9c28fc"], "status": "REASONED"},
    "client-ca": {"text": "Use SystemCertPool plus a checked AppendCertsFromPEM result and RootCAs, or override CA locations with SSL_CERT_FILE/SSL_CERT_DIR.", "components": ["tls", "x509"], "sources": ["tls:se2152a9c28fc", "x509:s1ea9cf450edd"], "status": "REASONED"},
    "platform-ca": {"text": "Go 1.27 certificate-file/directory overrides bypass macOS/Windows platform verification unless GODEBUG=x509sslcertoverrideplatform=0 is also set.", "components": ["x509"], "sources": ["x509:s1ea9cf450edd"], "status": "REASONED"},
    "pprof": {"text": "Importing pprof registers /debug/pprof/ on DefaultServeMux; profiles, traces, cmdline and forced GC can disclose data or exhaust resources.", "components": ["pprof"], "sources": ["pprof:s0246034dddd1"], "status": "REASONED"},
    "expvar": {"text": "Importing expvar registers /debug/vars with cmdline and memstats on DefaultServeMux.", "components": ["expvar"], "sources": ["expvar:se49529035a0c"], "status": "REASONED"},
    "diag-bind": {"text": "Imports do not start listeners; nil handlers serve DefaultServeMux. Guide advice: give the app its own mux and diagnostics a separate 127.0.0.1:6060 mux, never public proxy routing.", "components": ["http", "pprof", "expvar"], "sources": ["http:s75405f80decc", "pprof:s0246034dddd1", "expvar:se49529035a0c"], "status": "REASONED"},
    "body-limit": {"text": "Wrap the body with MaxBytesReader before decoding; the example 1 MiB policy requires explicit MaxBytesError handling to return 413.", "components": ["headers"], "sources": ["headers:sb03097511d59"], "status": "REASONED"},
    "header-size": {"text": "MaxHeaderBytes defaults to 1 MiB for request line and headers, independently of body limits.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED"},
    "header-count": {"text": "Go 1.27 adds MaxHeaderValueCount with default 500; this is separate from body limits.", "components": ["headers"], "sources": ["headers:sb03097511d59"], "status": "REASONED"},
    "read-timeout": {"text": "ReadTimeout bounds the whole request including body; example 30 seconds, zero or negative disables it.", "components": ["http"], "sources": ["http:s6ab9e32b7795"], "status": "REASONED"},
    "write-timeout": {"text": "WriteTimeout bounds writing; example 60 seconds, zero or negative disables it.", "components": ["http"], "sources": ["http:s6ab9e32b7795"], "status": "REASONED"},
    "header-timeout": {"text": "ReadHeaderTimeout bounds headers; example 10 seconds, zero falls back to ReadTimeout and negative disables it.", "components": ["http"], "sources": ["http:s6ab9e32b7795"], "status": "REASONED"},
    "idle-timeout": {"text": "IdleTimeout bounds keep-alive idle time; example 60 seconds, zero falls back to ReadTimeout and negative disables it.", "components": ["http"], "sources": ["http:s6ab9e32b7795"], "status": "REASONED"},
    "redirect-timeout": {"text": "Guide advice: apply deadlines to the redirect server too. ListenAndServe sets none.", "components": ["http"], "sources": ["http:s75405f80decc", "http:s6ab9e32b7795"], "status": "REASONED"},
    "request-deadlines": {"text": "For long uploads/streaming, use generous server budgets and Go 1.20+ ResponseController read/write deadlines, handling unsupported operations.", "components": ["deadlines"], "sources": ["deadlines:s251e0db38b90"], "status": "REASONED"},
    "headers": {"text": "Guide advice: install secure(mux) before response commit for nosniff and TLS-only HSTS max-age=63072000 with includeSubDomains.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED"},
    "http2": {"text": "HTTPS enables HTTP/2 automatically; Server.HTTP2 tunes it on current releases. Guide advice: retain maintained cipher/curve defaults.", "components": ["http", "tls"], "sources": ["http:s75405f80decc", "tls:se2152a9c28fc"], "status": "REASONED"},
    "verify-redirect": {"text": "HTTP should return 301 to https:// plus the canonical host, optionally with :443, and a path; a plain-HTTP 2xx or a 3xx to any other target whose scheme begins with http is a finding, and anything else is inconclusive.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED", "verify": [1]},
    "verify-tls": {"text": "HTTPS must succeed without -k.", "components": ["http", "tls"], "sources": ["http:s75405f80decc", "tls:se2152a9c28fc"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "The guide expects /api to return 401/403 without credentials; it records no valid-credential positive control.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED", "verify": [1]},
    "verify-bind": {"text": "Guide advice: inspect every listener for loopback-only application binding behind the proxy.", "components": ["http"], "sources": ["http:s75405f80decc"], "status": "REASONED", "verify": [1]},
    "verify-diag-local": {"text": "A local 6060/debug/pprof/ response of 200 establishes local availability only.", "components": ["pprof"], "sources": ["pprof:s0246034dddd1"], "status": "REASONED", "verify": [1]},
    "verify-diag-route": {"text": "The public application /debug/pprof/ route should return 404, never 200.", "components": ["http", "pprof"], "sources": ["http:s75405f80decc", "pprof:s0246034dddd1"], "status": "REASONED", "verify": [1]},
    "verify-diag-external": {"text": "From outside the server network, a TCP connection to the actual public IP on 6060 must not complete: a refusal passes from that vantage point, a completed connection is the exposed state, and a connect timeout or any other connection error is inconclusive.", "components": ["http", "pprof", "py-socket"], "sources": ["http:s75405f80decc", "pprof:s0246034dddd1", "py-socket:s9333854ceaf8", "py-socket:s544eab096c3a"], "status": "REASONED", "verify": [2]},
    "request-host": {"text": "Go 1.27.4 Request.Host is supplied by the client; a fixed canonical hostname plus an origin-form path prevents forged Host or crafted request targets from selecting the redirect destination.", "components": ["request"], "sources": ["request:sb13f23279d3d"], "status": "REASONED"},
    "tls-pq-defaults": {"text": "At go1.27.5, crypto/tls enables X25519MLKEM768, SecP256r1MLKEM768, and SecP384r1MLKEM1024 by default for TLS 1.3 ahead of CurveP384, CurveP521, X25519, and CurveP256 when Config.CurvePreferences is empty.", "components": ["go-tls"], "sources": ["go-tls:s45b87dbeef45", "go-tls:sd3d68004f992", "go-tls:s7772f561ce7c", "go-tls:s21004d212dc8"], "status": "REASONED"},
    "tls-pq-curves-override": {"text": "A non-empty Config.CurvePreferences list replaces default group selection, so hybrid groups it omits are unavailable. On a Go-terminated connection, ConnectionState.CurveID gives the group: hybrid or MLKEM1024 is fixed, classical or zero below TLS 1.3 is exposed, and zero on TLS 1.3 or an unrecognized value is unverified. Leave CurvePreferences empty unless you must restrict groups.", "components": ["go-tls"], "sources": ["go-tls:s1e54d595c648", "go-tls:sd3d68004f992", "go-tls:s45b87dbeef45", "go-tls:s7772f561ce7c", "go-tls:s21004d212dc8"], "status": "REASONED"},
    "tls-pq-godebug": {"text": "GODEBUG tlsmlkem=0 restores the pre-Go 1.24 default key exchanges (removing all three ML-KEM hybrids from the default list) and tlssecpmlkem=0 restores the pre-Go 1.26 default key exchanges (removing SecP256r1MLKEM768 and SecP384r1MLKEM1024 from it). Guide advice: keep both at their defaults to retain the hybrid groups.", "components": ["go-tls"], "sources": ["go-tls:s45b87dbeef45", "go-tls:s7772f561ce7c", "go-tls:sf67c3819da58"], "status": "REASONED"},
    "go-patch-releases": {"text": "Go release history records security fixes in net/http, mime and encoding/json in go1.27.5, net/http and the toolchain in go1.27.4, crypto/x509 in go1.27.3, crypto/tls and net/http in go1.27.2, and mime and net/http in go1.26.12. Guide advice: run the newest patch release of your branch and check advisories for your exact version, as newest is not the same as safe.", "components": ["go-releases"], "sources": ["go-releases:sb0a0ff88156d"], "status": "REASONED"},
    "tls-1275-changes": {"text": "Go 1.27.5 moved P-384 and P-521 ahead of X25519 and P-256, and its default client sends a P-384 key share beside X25519MLKEM768; GODEBUG tlsdemote256ecc=0 restores the old order and shares. New settings tlskex and tlsauth at pq refuse TLS below 1.3 and non-post-quantum key exchange or certificates.", "components": ["go-tls"], "sources": ["go-tls:s45b87dbeef45", "go-tls:s2ca1b4a07b7f", "go-tls:s9fd170f8e98d", "go-tls:s21004d212dc8"], "status": "REASONED"},
    "tls-p256-certificate": {"text": "At go1.27.5, an ECDSA certificate matches a client only when its curve is enabled in the configuration, and when no certificate matches, crypto/tls presents the first one. Guide advice: keep CurveP256 in a list while a certificate has a P-256 key and TLS 1.2 clients connect. Read in the source, not run.", "components": ["go-tls"], "sources": ["go-tls:s065e860143ec", "go-tls:sd7e2a2ee225c"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
