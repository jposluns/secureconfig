# Traefik: automatic TLS and authentication middleware

Traefik is a reverse proxy that sits in front of your applications, often Docker containers, and routes each request to the right one. This guide helps your AI assistant configure it securely, including HTTPS entry points with HTTP redirected, ACME certificates, authentication middleware on routes, and request limits.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/traefik.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Traefik v3 documentation v3.8, Traefik ACME storage source v3.8.3, Traefik BasicAuth source v3.8.3, Apache httpd htpasswd source 2.4.69, curl write-out minimum 7.75.0, Traefik go.mod v3.8.3, Go crypto/tls source go1.27.5, and Traefik TLS options and access log manual v3.8.3; 2 further sources are pinned to a commit and 5 carry no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 33 claims: 1 demonstrated by a check that ran; 32 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October, November or December 2026 were checked then.

Applies to Traefik v2 and v3. Traefik obtains and renews certificates itself through ACME resolvers, which suits container deployments.

## 1. Static configuration: entry points, redirect, ACME

`traefik.yml`:

```yaml
entryPoints:
  web:
    address: ":80"
    http:
      redirections:
        entryPoint:
          to: websecure
          scheme: https
  websecure:
    address: ":443"

certificatesResolvers:
  letsencrypt:
    acme:
      email: admin@example.com
      storage: /letsencrypt/acme.json
      tlsChallenge: {}

providers:
  docker:
    exposedByDefault: false
```

`acme.json` must persist across restarts (volume-mount it) and be mode `600`. The TLS-ALPN challenge above needs port 443 reachable from the internet; use `httpChallenge` (port 80) or a `dnsChallenge` (wildcards, no inbound ports) where that fits better.

The `providers.docker` block turns on container discovery, and `exposedByDefault: false` is the security-relevant half. Its default is `true`, so a `providers.docker` block without that line builds a router for every eligible container it discovers, not only the one you labelled. The provider reads labels over the Docker socket, so mount it into the Traefik service:

```yaml
services:
  traefik:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Mounting the socket gives Traefik control of the Docker daemon, which is root-equivalent on the host: a compromised Traefik is a compromised host. The `:ro` marks the socket file read-only; it does not make the Docker API read-only. To limit what Traefik can call, put a read-only Docker socket proxy in front of the socket (see the Docker provider reference under Sources).

Raise the protocol floor with a TLS options block in the dynamic configuration:

```yaml
tls:
  options:
    default:
      minVersion: VersionTLS12
```

Post-quantum key exchange: Traefik v3.8.3's `go.mod` declares `go 1.27.0` ([go.mod](https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3)) and `toolchain go1.27.5` ([toolchain](https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L5)), and Go's `crypto/tls` default at go1.27.5 includes hybrid ML-KEM key exchanges, from Go 1.24 and 1.26, when `CurvePreferences` is empty ([CurvePreferences](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828)). As this guide's reading, the `toolchain` line names the Go toolchain the module suggests for its builds, while a build can use another Go release that meets `go 1.27.0`, so neither line shows which Go release built your binary. Confirm that release, and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of its `GODEBUG` environment. [post-quantum.md](post-quantum.md) says more about the Go defaults and these two settings.

Leave `curvePreferences` unset: Traefik then uses the Go defaults with their three hybrids, while a list replaces those defaults, and Go ignores the order of the list ([TLS options](https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229)). Traefik logs a warning for every TLS option that also allows other key exchanges, the default one included, so that warning alone is not a fault. If you must set a list, name `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`, then `CurveP384` and `X25519`, and add `CurveP256` only for an old client. To undo, remove the list. Nobody has run such a list for this guide. Traefik v3.8.3 can write the key exchange of each request to its access log in the field `TLSCurve` ([access log fields](https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/install-configuration/observability/logs-and-accesslogs.md#L397)).

Certificate chain: if browsers use this site and its certificate does not come from Let's Encrypt, check now, and before 23 February 2027, that no CA certificate in its chain has a P-256 key: [who must act, and the check](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027). Traefik's ACME key type sets only the key of your own certificate; the CA chooses the chain.

## 2. Route a service with TLS (Docker labels)

```yaml
services:
  app:
    image: yourapp
    labels:
      - traefik.enable=true
      - traefik.http.routers.app.rule=Host(`app.example.com`)
      - traefik.http.routers.app.entrypoints=websecure
      - traefik.http.routers.app.tls.certresolver=letsencrypt
      - traefik.http.services.app.loadbalancer.server.port=3000
```

Labelling this container `traefik.enable=true` opts it in; it does not keep any other container private. With `exposedByDefault: false` set in section 1, Traefik ignores every container that lacks that label. Without it, discovery is daemon-wide, not scoped to this Compose project, so any other container that exposes a port Traefik can build a service from also gets a router matched by its `Host` header on the same `:443` listener. A container with no usable port is skipped, and the port Traefik picks need not serve usable HTTP; but a router you never requested is the exposure this setting shuts off. The label opts a container in; it never opts others out, so keep it on each application you mean to publish.

Do not also publish the app's port with `ports:`; only Traefik publishes 80 and 443. See [docker.md](docker.md).

## 3. Require authentication

Application-level login is preferable ([authentication.md](authentication.md)). At the proxy, attach a basicAuth middleware with bcrypt entries from `htpasswd -nB -C 12 admin`. In Apache httpd 2.4.69, bare `-nB` defaults to bcrypt cost 5 and `-C 12` selects cost 12; OWASP at 72865b1e recommends a work factor of 10 or more for legacy bcrypt:

```yaml
    labels:
      - traefik.http.middlewares.app-auth.basicauth.users=admin:$$2y$$12$$REPLACE_WITH_HASH
      - traefik.http.routers.app.middlewares=app-auth
```

In Compose files every `$` in the hash must be doubled to `$$`. The file-provider equivalent, where no escaping is needed:

```yaml
http:
  middlewares:
    app-auth:
      basicAuth:
        users:
          - "admin:$2y$12$REPLACE_WITH_HASH"
```

Load that dynamic file with `providers.file.directory` (or `providers.file.filename`) in the static config, and when a Docker-labelled router references a file-defined middleware, qualify it as `app-auth@file`. basicAuth is single-factor. For human-facing sites, add MFA with the `forwardAuth` middleware pointed at [Authelia](https://www.authelia.com/) or [oauth2-proxy](https://github.com/oauth2-proxy/oauth2-proxy), or front the site with Cloudflare Access and require MFA in its governing Access setting (policy over application over organization); options in [mfa.md](mfa.md).

Update Traefik to the latest release, which was v3.8.3 when checked in December 2026. Traefik ended security support for v2.11 on 7 September 2026, and a fix still came on 17 December (v2.11.67), so on v2 run that release only until you move to v3. The advisory records for the seven fixes listed by v3.8.1 and v3.8.3 show that v3.8.3 carries all seven. Four of the seven records also cover the `github.com/traefik/traefik/v2` module, and the other three say v2 is not affected. On the 3.7 line, which still gets security fixes, run v3.7.23. v3.0 to v3.6 and v2.0 to v2.10 get no fix. Of those seven, GHSA-h422-c34x-hh7w (entry point TLS options shared across routers) and GHSA-m3gr-xf9r-m4pm (an unreadable `clientAuth.caFiles` entry silently dropping client-certificate checks, or an unreadable `serversTransports` `rootCAs` entry leaving backend certificates checked against the system roots) concern the TLS options and file provider this guide configures. As this guide's reading, they apply only when an entry point sets TLS options, a TLS option sets `clientAuth` or a servers transport sets `rootCAs`, which the examples here do not. The other five concern TCP routers (GHSA-7vpc-68c2-vjw4), the Compress middleware (GHSA-jh7r-pf92-7jp8), the Kubernetes providers (GHSA-h7j7-gm2j-mq6j and GHSA-wggr-xpvg-397w) and WASM plugin mounts (GHSA-mr26-95m4-7g93), none of which this guide configures. Advisory GHSA-6765-c87h-8mrf, rated low, reports a fixed flaw in which the BasicAuth singleflight key that deduplicates password checks could collide across different credential pairs, so a request could be authenticated as a different user than its own credentials. The current v3.8.3 is outside the affected range that the advisory gives. Traefik v3.8.3 keys the check on the user and the password, refuses to create a BasicAuth middleware with no users, and checks an unknown user's password against one of the configured hashes, which its source says resists timing attacks only when every configured hash uses the same algorithm. Traefik v3.8.3 also rejects any password longer than 1024 bytes without checking it against a hash, whether or not the user exists.

## 4. Bound the expensive endpoints

Three middlewares, attached to the router alongside the auth middleware from section 3.

```yaml
    # ADD these to the labels you already have. Do not replace that list:
    # section 2 carries the router rule, entrypoints, certresolver and service
    # port, and section 3 carries basicauth.users. A labels block without them
    # breaks routing and authentication.
    labels:
      - traefik.http.middlewares.app-body.buffering.maxRequestBodyBytes=10485760
      - traefik.http.middlewares.app-inflight.inflightreq.amount=10
      - traefik.http.middlewares.app-rate.ratelimit.average=10
      - traefik.http.middlewares.app-rate.ratelimit.burst=20
      # replace the section 3 middlewares= line with this one
      - traefik.http.routers.app.middlewares=app-rate,app-inflight,app-auth,app-body
```

Order matters here. `app-rate` and `app-inflight` come before `app-auth` so they bound failed-login attempts: Traefik v3.8.3 BasicAuth returns on failed credentials without calling its next handler, so a limiter placed after auth cannot count a rejected attempt. `buffering` reads the request into memory or disk before forwarding it, so it must
come after the admission controls; placed first, an accepted upload consumes the buffer before
`ratelimit` or `inflightreq` has considered it. `maxRequestBodyBytes` sets the largest body accepted;
`memRequestBodyBytes`, which defaults to 1048576, is the separate threshold at which buffering moves
from memory to disk. Raising the first increases what you will buffer, not where that buffer lives. Traefik v3.8 adds `disableRequestBuffer`, default `false`; leave it unset here, because `true` streams the request body to the backend and stops enforcing `maxRequestBodyBytes`. `ratelimit` is per source by default, while `inflightreq` caps concurrent
in-flight requests rather than their rate, and its `sourceCriterion` defaults to the request host rather
than the client, so set it explicitly if you want a per-client cap.

## 5. Verify (REASONED: all Verify scenarios follow the cited Traefik and curl documentation; no live Docker/Traefik canary demonstration is recorded. The recorded 429 alone does not demonstrate limiter attribution, and the 429 was recorded before the flood probe took a guarded host and before the first block ran its parts in one subshell with one exit status. This metadata-only review has no authorized deployment fixture. The redirect, unauthenticated, body-size and flood requests take the app's host name on guarded `set --` lines that refuse example.com, example.net, example.org and their subdomains. The project's gate suite's bash -n and ShellCheck 0.11.0 passes over every block cover the current forms of the three blocks. Stub runs on 2026-10-31 with Bash 5.3.9, stub curl, docker, sudo, rm and ss and no network ran the guards and every exit status, on the current forms of the second and third blocks and on the earlier form of the first, which lowercased the host with `tr` before refusing reserved names; no Traefik answered them. The first block now refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and each of its host parts refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. That current form is covered by stub runs on 2026-11-01 with stub curl, docker, sudo, head, rm and ss and no network. In bash, each host part refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probes. Under dash, stub runs of the current form refused every host name in each host part with 2 and the bash message before its probes; the block still ran `docker compose ps` and `sudo ss -tlnp` and exited 2. The first block records 2 for a missing `ss` only when nothing else was recorded, because none of its other parts needs `ss`, and 3 when `sudo ss -tlnp` runs and fails. Where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH (the guide's cited sudo sudoers manual, secure_path entry), so the `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it. Stub runs on 2026-11-29 in bash 5.3.9, with stub curl, docker, sudo and ss and no network, compared the earlier size-check form, which wrote fixed `/tmp/under.bin` and `/tmp/over.bin` files, with the current form, which writes them in a new `mktemp -d` directory under `${TMPDIR:-/tmp}`. Every `/tmp` in both forms was mapped to a scratch directory, so neither form wrote to the real `/tmp`. Both forms exited 0 for an 11M 413 after a 200 control, 0 for an 11M 200, which this block leaves unclassified, and 3 for curl exit 7 on both bodies, with the same output apart from the file paths. The current form left a planted `under.bin`, and an `over.bin` symlink to a victim file, unchanged in the mapped `/tmp` and under a set `TMPDIR`, while the earlier form overwrote the victim and deleted both. With `TMPDIR` naming a missing directory, the current form reported the `mktemp` failure, sent no body and exited 3; with a readonly `sizedir` it refused that part with 2 before its probes. Interrupted by SIGINT, SIGTERM or SIGHUP during the 11M request, both forms ended by that signal, and only the current form removed its files.)

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 3 (inconclusive) outranks 2 (a part refused its input), which outranks 0; no answer here is classified
  (                                     # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the public host name Traefik routes to the app (the Host rule in section 2), no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    set -- "$1" 0                       # the 2nd value is this part's status so far, ranked as above
    curl -q -g -sI "http://$1/"         # expect a redirect to https://
    case "$?" in 0) ;; *) echo "curl exit $?: the redirect request failed; inconclusive"; set -- "$1" 3 ;; esac
    curl -q -g -sI "https://$1/"        # expect 401 without credentials once auth is on
    case "$?" in 0) ;; *) echo "curl exit $?: the HTTPS request failed; inconclusive"; set -- "$1" 3 ;; esac
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 2:0) set -- 2 ;; 2:*) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  (
    # curl reads the admin password from a config stream on stdin (--config -),
    # never argv (-u admin:PASSWORD is readable in ps / /proc/<pid>/cmdline).
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    # The password you substitute on the set -- line enters shell history.
    # Clear that history line afterward.
    # Stdin closes the argv channel only: it does not hide the password from
    # set -x tracing or your own account's view of the process.
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST' 'REPLACE_WITH_PASSWORD'   # the same app host name as the checks above (no scheme, user name, port, path, query, fragment, percent sign or trailing dot), then the admin password: replace inside the quotes, keeping them
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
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
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the admin password, value 2, sent only as the password half of curl's user option in the config that curl reads on stdin (--config -)
    case "$2" in *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the admin password on the set -- line above; not probing"; exit 2 ;; esac
    { unset -n sizedir && unset -v sizedir; } 2>/dev/null || { echo "cannot clear sizedir in this shell; not probing"; exit 2; }   # the size checks keep their private directory's path in sizedir, so a nameref'd sizedir from your shell is cleared here and a readonly one is refused
    set -- "$1" "${2//\\/\\\\}"
    set -- "$1" "${2//\"/\\\"}"
    set -- "$1" "$2" 0                  # the 3rd value is this part's status so far, ranked as above
    if sizedir=$(mktemp -d "${TMPDIR:-/tmp}/verify-size.XXXXXX"); then   # a new private directory, never a fixed name in a shared /tmp that another local user could create or symlink first
      trap 'rm -f -- "$sizedir/under.bin" "$sizedir/over.bin"; rmdir -- "$sizedir"' EXIT   # set only once the directory exists, so every later exit removes it
      trap 'exit 129' HUP; trap 'exit 131' QUIT; trap 'exit 143' TERM   # a hangup, Ctrl-\ or termination ends this part through the EXIT trap above
      trap 'rm -f -- "$sizedir/under.bin" "$sizedir/over.bin"; rmdir -- "$sizedir"; trap - EXIT INT; kill -INT "$BASHPID"' INT   # Ctrl-C removes them too, then ends this part by the same signal, so the whole block stops as before instead of carrying on
    else
      echo "mktemp exit $?: no private directory could be created in ${TMPDIR:-/tmp}, so the size checks did not run; inconclusive"; set -- "$1" "$2" 3
      sizedir=""
    fi
    if [ -z "$sizedir" ]; then :   # mktemp failed and was reported above, so nothing is written
    elif head -c 1M /dev/zero > "$sizedir/under.bin" && head -c 11M /dev/zero > "$sizedir/over.bin"; then
      printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --config - --data-binary @"$sizedir/under.bin" "https://$1/"
                                       # positive control: under the limit, expect the app's own normal response (a 2xx, or its own 404/redirect), never 413; a 401 means the credentials, not the size limit, were exercised and a 000 means transport failed, either of which voids the control
      case "$?" in 0) ;; *) echo "curl exit $?: the 1M request failed; inconclusive"; set -- "$1" "$2" 3 ;; esac
      printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --config - --data-binary @"$sizedir/over.bin"  "https://$1/"
                                       # 413. Credentials matter: app-body runs after app-auth, so an
                                       # unauthenticated probe is counted by app-rate/app-inflight but stops
                                       # at 401 before app-body buffers it. A backend with its own limit
                                       # returns the same code, so attributing the refusal needs an isolated
                                       # environment with app-body removed
      case "$?" in 0) ;; *) echo "curl exit $?: the 11M request failed; inconclusive"; set -- "$1" "$2" 3 ;; esac
    else
      echo "head could not create $sizedir/under.bin and $sizedir/over.bin, so the size checks did not run; inconclusive"; set -- "$1" "$2" 3
    fi
    if [ -n "$sizedir" ]; then
      rm -f -- "$sizedir/under.bin" "$sizedir/over.bin" && rmdir -- "$sizedir"
      case "$?" in 0) ;; *) echo "rm or rmdir exit $?: $sizedir or the files in it could not be removed; inconclusive"; set -- "$1" "$2" 3 ;; esac
      trap - EXIT HUP INT QUIT TERM   # removed or reported above, so the exit below does not try again
    fi
    exit "$3"
  )
  case "$?:$1" in 0:*) ;; 2:0) set -- 2 ;; 2:*) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  (                                     # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the same app host name as the checks above, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    set -o pipefail                     # the pipeline's status is its last failing command's, so a failed request inside xargs is not hidden by uniq
    seq 1 40 | xargs -P 40 -I{} curl -q -g -s -o /dev/null -w '%{http_code}\n' "https://$1/" | sort | uniq -c
                                         # No credentials here: app-rate and app-inflight run BEFORE app-auth in the
                                         # middleware chain (section 4); Traefik v3.8.0 BasicAuth does not call its
                                         # next handler on failure, so an unauthenticated flood is counted by the
                                         # limiter, keyed on the client source. A 429 appeared. That is all this shows.
                                         # inflightreq also returns
                                         # 429, and an upstream under load can too, so this does not
                                         # establish that ratelimit fired. Attributing it needs an isolated
                                         # environment with both disabled as a baseline, then each enabled
                                         # alone, with the arrival rate actually measured
    case "$?" in 0) exit 0 ;; *) echo "flood pipeline exit $?: a request or a counting command failed; inconclusive"; exit 3 ;; esac
  )
  case "$?:$1" in 0:*) ;; 2:0) set -- 2 ;; 2:*) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  docker compose ps                     # only Traefik publishes ports; the app's 3000 must NOT be published
  case "$?" in 0) ;; *) echo "docker compose ps exit $?; inconclusive"; set -- 3 ;; esac
  if command -v ss >/dev/null; then     # no other part needs ss, so a missing ss records 2 only when nothing else was recorded
    sudo ss -tlnp                       # read the whole listener table, do not grep it down to the port you
                                        # expect (that hides an unexpected listener): only Traefik should
                                        # answer on the host. A backend answering on 3000 directly bypasses
                                        # Traefik's TLS and its authentication middleware
    case "$?" in 0) ;; *) echo "sudo ss -tlnp exit $?; inconclusive"; set -- 3 ;; esac
  else
    echo "ss is not installed here; not listing sockets"; case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; no answer in this block is classified: judge the redirect and 401 headers, the 1M and 11M codes, the flood counts and both listings yourself against the comments above"
  exit "$1"
)
```

Check the Traefik log for ACME errors on first start; issuance failures otherwise surface as a self-signed "TRAEFIK DEFAULT CERT" in the browser.

`docker compose ps` and `ss` help find a container that bypasses Traefik with its own `ports:`, though neither is exhaustive: `docker compose ps` lists only this Compose project, and a port published through NAT alone, with Docker's userland proxy disabled, opens no host listening socket for `ss` to show. Neither, in any case, sees a container Traefik routes without your asking: a routed container has no host port publication of its own. To confirm `exposedByDefault: false` actually excludes unlabelled containers, launch an unlabelled canary on Traefik's network and probe the front door. Do this on a disposable copy of the deployment; never make a container deliberately routable on the production host. These canary steps are reasoned from Traefik's documented routing behavior and the exposed-versus-fixed outcomes it predicts; they have not been demonstrated against a live Docker/Traefik deployment here.

```yaml
services:
  canary:
    image: traefik/whoami:v1.12.0   # one HTTP port, echoes its own hostname; no traefik.* labels, no ports:
```

`traefik/whoami` listens on a single HTTP port, so Traefik's single-port detection can build a service for it and a routed reply is unmistakable (the body carries a `Hostname:` line). The canary uses whoami `v1.12.0` or a later version. Read the router rule Traefik generated for the canary; its `Host(...)` value is the canary's normalized name, and you pass that value as the `Host:` header below. Probe plain HTTP against the `:443` listener: the auto-generated router never requested TLS, so it answers plain HTTP even there. Run these probe blocks with Bash and curl 7.75.0 or newer, which added the `exitcode` and `errormsg` write-out variables they print.

```bash
(                              # a subshell, so your own shell arguments are untouched; it exits 0 for 404, 1 for 200, 502 or 504, 3 otherwise
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_TRAEFIK_HOST' 'REPLACE_WITH_HTTPS_PORT' 'REPLACE_WITH_CANARY_HOST_HEADER'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo "the set -- line needs exactly 3 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$3" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  if [ -z "$1" ] || [ -z "$2" ] || [ -z "$3" ]; then echo "substitute the values on the set -- line above; not probing"; exit 2; fi
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the TCP port, value 2, which must be digits only
  case "$2" in
    *REPLACE_WITH_*) echo "substitute the values on the set -- line above; not probing"; exit 2 ;;
    *[!0123456789]*) echo "the port must be digits only; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks all three values joined; the Traefik address, value 1, and the canary Host header name, value 3, pass the non-ASCII guards above, and the port, value 2, must be digits only
  case "$1:$2:$3" in
    *REPLACE_WITH_*) echo "substitute the values on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -H "Host: $3" \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "http://$1:$2/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"   # curl's exit status, then everything it printed
  printf '%s' "$5"
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'}"              # the same, without the final line feed, so the last line is curl's http= line and the body cannot stand in for it
  case "$4:${5##*$'\n'}" in
    "0:http=404 exit="*) echo "pass: Traefik answered 404 for the canary, so it ignored the unlabelled container"; set -- 0 ;;
    "0:http=200 exit="*|"0:http=502 exit="*|"0:http=504 exit="*) echo "FINDING: Traefik routed the unlabelled canary (expected on the exposed calibration fixture; anywhere else an exposure to remove)"; set -- 1 ;;
    0:*) echo "the canary's answer is neither the 404 pass nor a 200, 502 or 504 route; inconclusive"; set -- 3 ;;
    *) echo "curl exit $4: the canary request failed; inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; a 404 counts only after the exposed-fixture calibration returned 200 with the canary's own Hostname: body, which this block does not check, so judge that and the body yourself"
  exit "$1"
)
```

With `exposedByDefault: false` the canary returns `http=404` from Traefik's unmatched-route handler: it was ignored, and that is the pass. Calibrate first on the exposed fixture (temporarily `exposedByDefault: true`), where the canary must return `http=200` with a `Hostname:` body naming the canary itself, not some other service; that proves the probe reaches Traefik through the canary's own router. Without that positive calibration a `404` is not trustworthy: it can equally mean Traefik never discovered the canary or built no matching route. A canary Traefik did discover but cannot reach on its network answers `502` or `504`, not `404`. On production, run the probe only after applying the fix; a canary that answers `200` there is a live exposure to remove, not a passing test.

A `404` for the canary also appears when the whole Docker provider is off, which breaks all routing. Confirm the provider still works by probing the app itself, published only over HTTPS:

```bash
(                              # a subshell, so your own shell arguments are untouched; it exits 0 when the app answers, 3 for 404 or a failed request
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_APP_HOST' 'REPLACE_WITH_HTTPS_PORT'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  if [ -z "$1" ] || [ -z "$2" ]; then echo "substitute the values on the set -- line above; not probing"; exit 2; fi
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the TCP port, value 2, which must be digits only
  case "$2" in
    *REPLACE_WITH_*) echo "substitute the values on the set -- line above; not probing"; exit 2 ;;
    *[!0123456789]*) echo "the port must be digits only; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks both values joined; the app host name, value 1, passes the non-ASCII guard above, and the port, value 2, must be digits only
  case "$1:$2" in
    *REPLACE_WITH_*) echo "substitute the values on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "https://$1:$2/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"   # curl's exit status, then everything it printed
  printf '%s' "$4"
  set -- "$1" "$2" "$3" "${4%$'\n'}"              # the same, without the final line feed, so the last line is curl's http= line and the body cannot stand in for it
  case "$3:${4##*$'\n'}" in
    "0:http=404 exit="*) echo "the app answered 404, so the provider is not routing it; inconclusive, and a canary 404 means nothing until it does"; set -- 3 ;;
    0:*) echo "the app answered, so the provider is routing it"; set -- 0 ;;
    *) echo "curl exit $3: the request failed, and a connection failure means the provider is not routing the app; inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; the status code is not classified, and a 401 may come from the app's own login rather than Traefik's basicAuth, so judge it and the router's middlewares yourself"
  exit "$1"
)
```

With the authentication from section 3 in place, this unauthenticated probe returns `http=401`: a response, rather than a connection failure or a `404`, means the provider is routing this app. The `401` may come from Traefik's basicAuth or from the app's own login, so it confirms routing, not specifically that the proxy middleware is attached; confirm that separately from the router's `middlewares` in the dashboard or config. (Feed the admin credential to that curl on stdin, as the section 5 Verify block does, to see the app's own authenticated response instead.) The fix is confirmed when, in the same run, the app answers `401` (or your known authenticated `200`) and the canary answers `404`: routing works and the unlabelled container is excluded. A `404` or a connection failure for the app instead means the provider is not routing it. No `-k` here; the app needs a real certificate.

## Common mistakes

- Enabling the Traefik dashboard (`api.insecure=true` or an unprotected `api@internal` router) on a public entry point; keep it off or behind the auth middleware.
- Forgetting to persist `acme.json`, which re-issues certificates on every restart and hits CA rate limits.
- Single `$` in Compose basicauth labels, which breaks the hash silently.
- Enabling the Docker provider but leaving `exposedByDefault` at its default of `true`, which exposes every eligible container it discovers to routing, not only the labelled one; a working HTTP route also needs a reachable HTTP backend on the detected port.
- Assuming this page covers Docker Swarm. It covers standalone Docker; Swarm is a separate provider (`providers.swarm` in Traefik v3) with its own `exposedByDefault`, which also defaults to `true`. Consult the Swarm provider reference for your version before relying on this page under Swarm.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Traefik documentation (rolling documentation, checked September 2026): https://doc.traefik.io/traefik/ (HTTPS/ACME, routers, and basicAuth middleware sections)
- Docker provider (`exposedByDefault`, socket endpoint): https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/
- Swarm provider (`providers.swarm.exposedByDefault`): https://doc.traefik.io/traefik/reference/install-configuration/providers/swarm/
- curl manual (the `exitcode` and `errormsg` write-out variables, both added in curl 7.75.0): https://curl.se/docs/manpage.html
- Buffering middleware (`maxRequestBodyBytes`, `memRequestBodyBytes`): https://doc.traefik.io/traefik/middlewares/http/buffering/
- InFlightReq middleware (`amount`): https://doc.traefik.io/traefik/middlewares/http/inflightreq/
- RateLimit middleware (`average`, `burst`, `period`): https://doc.traefik.io/traefik/middlewares/http/ratelimit/
- Traefik v3.8 entry-point HTTPS redirection (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/install-configuration/entrypoints/
- Traefik v3.8 ACME renewal, challenges and certificate storage (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/install-configuration/tls/certificate-resolvers/acme/
- Traefik v3.8.3 ACME storage file creation with mode 600 (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.3/pkg/provider/acme/local_store.go#L172
- Traefik v3.8 minimum TLS version (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/tls/tls-options/
- Traefik v3.8 file-provider configuration (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/install-configuration/providers/others/file/
- Traefik v3.8 BasicAuth and Compose dollar-sign escaping (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/basicauth/
- Traefik v3.8 ForwardAuth delegation (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/forwardauth/
- Traefik v3.8 buffering option that streams the request body and stops enforcing its size limit (checked December 2026): https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/buffering/
- Traefik v3.8.3 BasicAuth failure and next-handler path (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L83-L120
- Traefik v3.8.3 BasicAuth refusal of an empty users list and choice of a configured hash for unknown users (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L49-L56
- Traefik v3.8.3 BasicAuth unknown-user hash check and user-and-password singleflight key (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L123-L144
- Traefik v3.8.3 BasicAuth 1024-byte password limit (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L24
- Traefik v3.8.3, the latest release when checked in December 2026: https://github.com/traefik/traefik/releases/tag/v3.8.3
- Traefik release support dates: 3.8 and 3.7 have security support, 3.6 security support ended 16 August 2026, 3.0 to 3.5 have none, and v2.11 security support ended 7 September 2026 (checked December 2026): https://doc.traefik.io/traefik/deprecation/releases/
- Traefik releases list, v3.7.23 published 17 December 2026 beside v3.8.3 and the newest 3.7 release when checked in December 2026: https://github.com/traefik/traefik/releases
- Traefik v2.11.67, the v2.11 release of 17 December 2026 (checked December 2026): https://github.com/traefik/traefik/releases/tag/v2.11.67
- Traefik security advisory GHSA-6765-c87h-8mrf (severity low; affects v3.6.11 to v3.6.24 and v3.7.0 to v3.7.9, fixed in v3.6.25 and v3.7.10), cited in the comment above `singleflightKey` in the v3.8.3 BasicAuth source (checked November 2026): https://github.com/traefik/traefik/security/advisories/GHSA-6765-c87h-8mrf
- Traefik security advisory GHSA-h422-c34x-hh7w (severity high; entry point TLS options shared across routers, so a same-named option from another provider can replace an mTLS option; patched in v2.11.65, v3.7.21 and v3.8.1; the latest release has it) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-h422-c34x-hh7w
- Traefik security advisory GHSA-m3gr-xf9r-m4pm (severity high; file provider drops an unreadable `clientAuth.caFiles` entry, disabling client-certificate checks, or `serversTransports` `rootCAs` entry, using system roots for backends; patched in v2.11.65, v3.7.21 and v3.8.1; the latest release has it; the record says the v2.4 to v2.10 lines will not receive a patch) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-m3gr-xf9r-m4pm
- Traefik security advisory GHSA-mr26-95m4-7g93 (severity high; WASM plugin mounts follow symbolic links; patched in v3.7.21 and v3.8.1; v3.8.3 includes the fix) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-mr26-95m4-7g93
- Traefik security advisory GHSA-wggr-xpvg-397w (severity high; Kubernetes providers read `crossProviderNamespaces: []` as unset; patched in v2.11.65, v3.7.21 and v3.8.1; the latest release has it) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-wggr-xpvg-397w
- Traefik security advisory GHSA-7vpc-68c2-vjw4 (severity high; unbounded TLS handshake on TCP routers with TLS termination; patched in v2.11.67, v3.7.23 and v3.8.3; the latest release has it; the record says v2.0 to v2.10 are affected and will not receive a patch) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-7vpc-68c2-vjw4
- Traefik security advisory GHSA-h7j7-gm2j-mq6j (severity high; Kubernetes Ingress NGINX provider forwards forged `X-Original-URL` and related headers to `auth-url`; patched in v3.7.23 and v3.8.3; v3.8.3 includes the fix) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-h7j7-gm2j-mq6j
- Traefik security advisory GHSA-jh7r-pf92-7jp8 (severity high; Compress middleware memory exhaustion through unbounded `Accept-Encoding` parsing; patched in v3.7.23 and v3.8.3; v3.8.3 includes the fix) (checked December 2026): https://github.com/traefik/traefik/security/advisories/GHSA-jh7r-pf92-7jp8
- Apache httpd 2.4.69 htpasswd bcrypt default cost (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45
- Apache httpd 2.4.69 htpasswd default cost applied (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L292-L295
- Apache httpd 2.4.69 htpasswd `-C` cost option (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L382
- Apache httpd 2.4.69 htpasswd usage (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L128
- OWASP Password Storage Cheat Sheet at 72865b1e3b5754246a101778dc00b37f9c233373, legacy bcrypt work factor (checked October 2026): https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13
- Cloudflare Access MFA documentation at c896795b8e8bab68d05ae78d64c9cbcda1fdb104, application or policy MFA (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L35-L81
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- Traefik go.mod go and toolchain directives, at v3.8.3, and Go crypto/tls CurvePreferences, at go1.27.5 (checked January 2027): https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3 ; https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L5 ; https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828
- Traefik TLS options manual, post-quantum key exchange, at v3.8.3 (checked January 2027): https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229
- Traefik access log fields, TLSCurve, at v3.8.3 (checked January 2027): https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/install-configuration/observability/logs-and-accesslogs.md#L397


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- traefik-v3: Traefik v3 documentation (v3.8)
- traefik-source: Traefik ACME storage source (v3.8.3)
- traefik-basicauth-source: Traefik BasicAuth source (v3.8.3)
- traefik-advisories: Traefik security advisory records (unknown)
- traefik-docs: Traefik documentation (rolling) (unknown)
- docker: Traefik Docker provider (unknown)
- swarm: Traefik Swarm provider (unknown)
- middleware: Traefik middleware documentation (unknown)
- httpd-source: Apache httpd htpasswd source (2.4.69)
- cloudflare-source: Cloudflare Access MFA documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- curl: curl write-out minimum (7.75.0)
- owasp-source: OWASP Password Storage Cheat Sheet (72865b1e3b5754246a101778dc00b37f9c233373)
- traefik-gomod: Traefik go.mod (v3.8.3)
- go-tls: Go crypto/tls source (go1.27.5)
- traefik-tls-options: Traefik TLS options and access log manual (v3.8.3)

Claims (full source mapping in the JSON block below):

- entrypoints (REASONED; traefik-docs, traefik-v3): For Traefik v2/v3, web :80 redirects to HTTPS websecure :443 and an ACME resolver obtains/renews certificates.
- acme-storage (REASONED; traefik-docs, traefik-v3, traefik-source): Guide advice: persist acme.json across restarts with mode 600 to retain certificates and avoid repeated issuance/rate limits.
- acme-challenges (REASONED; traefik-docs, traefik-v3): TLS-ALPN requires inbound 443; HTTP-01 uses 80, while DNS supports wildcards without inbound ports.
- docker-default (REASONED; docker): Docker discovery defaults exposedByDefault to true. Guide advice: set false and opt each intended container in with traefik.enable=true.
- docker-scope (REASONED; docker): Discovery is daemon-wide, not Compose-project scoped; eligible unlabelled containers get routers unless excluded. Missing usable ports skip service creation.
- docker-socket (REASONED; docker): The Docker socket gives daemon control despite :ro. Guide advice: use a restricted socket proxy to limit API access. The Traefik Docker provider page lists a request-filtering socket proxy among its security solutions.
- tls-floor (REASONED; traefik-docs, traefik-v3): Dynamic default TLS options set minVersion VersionTLS12.
- route (REASONED; traefik-docs, docker): Docker labels select the app host, websecure, letsencrypt resolver and backend port 3000.
- backend-isolation (REASONED; docker): Guide advice: publish only Traefik 80/443, not the app's 3000, to prevent middleware/TLS bypass.
- basic (REASONED; traefik-docs, traefik-v3, httpd-source, owasp-source): Guide advice: attach bcrypt basicAuth to the router. Apache httpd 2.4.69 htpasswd -nB defaults to bcrypt cost 5, while -C 12 selects cost 12; OWASP at 72865b1e recommends 10 or more for legacy bcrypt.
- compose-hash (REASONED; traefik-docs, traefik-v3): Double each dollar sign in Compose hash labels; file-provider hashes need no such escaping.
- file-provider (REASONED; traefik-docs, traefik-v3): Load dynamic files with providers.file.directory/filename and reference their middleware from Docker as app-auth@file.
- mfa (REASONED; traefik-docs, traefik-v3, cloudflare-source): Basic is single-factor; use forwardAuth with Authelia/oauth2-proxy or front the site with Cloudflare Access and require MFA in its governing Access setting (policy over application over organization).
- basicauth-advisory (REASONED; traefik-basicauth-source): GHSA-6765-c87h-8mrf (low): a fixed flaw in which a colliding BasicAuth singleflight key could authenticate a request as another user. Traefik v3.8.3 keys on user plus password, refuses a middleware with no users, checks unknown users against a configured hash, and rejects passwords over 1024 bytes. Release v3.8.3 is outside the affected range.
- version-floor (REASONED; traefik-advisories): Guide advice: update to the latest release, v3.8.3 at this guide's basis, patched for all 7 fixes in v3.8.1 and v3.8.3 (4 also reach the v2 module); on the 3.7 line v3.7.21 has 4 of them and v3.7.23 all 7; v3.0 to v3.6 and v2.0 to v2.10 get no patch. GHSA-h422-c34x-hh7w and GHSA-m3gr-xf9r-m4pm need entry point TLS options, clientAuth or serversTransports rootCAs set.
- body-limit (REASONED; middleware, traefik-v3): Guide advice: attach buffering.maxRequestBodyBytes=10485760 alongside existing auth/routing labels. It bounds accepted body size; Traefik v3.8 stops enforcing it when disableRequestBuffer is true.
- buffer-storage (REASONED; middleware): memRequestBodyBytes defaults to 1048576 and controls the memory-to-disk threshold independently of maximum accepted body size.
- rate-limit (REASONED; middleware): average=10 and burst=20 configure a rate cap, per source by default.
- inflight (REASONED; middleware): inflightreq.amount=10 bounds concurrent requests; sourceCriterion defaults to request host rather than client, so configure a per-client cap explicitly.
- middleware-order (REASONED; traefik-docs, middleware, traefik-basicauth-source): Rate/inflight precede auth to count rejected logins: Traefik v3.8.3 BasicAuth returns on failure without calling the next handler; buffering follows admission controls to avoid buffering rejected uploads.
- dashboard (REASONED; traefik-docs): Guide advice: keep api.insecure and unprotected api@internal routers off public entry points or protect the dashboard with auth.
- swarm (REASONED; swarm): Standalone Docker guidance does not cover Swarm; v3 uses providers.swarm and its separate exposedByDefault also defaults true.
- verify-redirect (REASONED; traefik-docs): Guide advice: HTTP should redirect to HTTPS.
- verify-auth (REASONED; traefik-docs): Unauthenticated HTTPS should return 401 once auth is attached.
- verify-size (REASONED; middleware, traefik-docs): Authenticated 1M must reach the app and 11M return 413; 401/000 invalidate the control. Remove app-body in isolation to rule out backend refusal.
- observed-429 (DEMONSTRATED; middleware): The guide records only a 429 response; no limiter attribution or exposed/fixed demonstration is established; recorded on an earlier form of the flood probe, before it took a guarded host and ran inside the first block's single subshell.
- verify-rate (REASONED; middleware, traefik-basicauth-source): Concurrent unauthenticated probes can reach pre-auth limiters; 429 alone cannot distinguish rate, inflight or upstream refusal. Compare each limiter alone against both disabled.
- verify-isolation (REASONED; docker): Compose ps covers one project; ss misses NAT-only publication without a userland proxy. Neither finds unintended routes through Traefik.
- verify-acme (REASONED; traefik-docs): Guide advice: inspect ACME startup errors. Failed issuance can leave a self-signed TRAEFIK DEFAULT CERT.
- canary-route (REASONED; docker, traefik-docs): On a disposable deployment, unlabelled traefik/whoami has one HTTP port; use its generated Host rule and plain HTTP even on :443 because the generated router requests no TLS.
- verify-canary (REASONED; docker, curl): Calibrate exposedByDefault true with 200 and the canary Hostname body; false should give 404. Missing discovery/provider also gives 404, unreachable backend 502/504.
- verify-app-control (REASONED; docker, traefik-docs, curl): In the same run, the app must return 401 or known authenticated 200 while the canary gives 404; app 401 proves routing, not proxy-auth attachment. Keep TLS verification.
- pqc-kex (REASONED; traefik-gomod, go-tls, traefik-tls-options): Traefik v3.8.3 go.mod declares go 1.27.0 and suggests toolchain go1.27.5, which does not show what built a binary. Its manual says it uses the Go defaults, with three ML-KEM hybrids at go1.27.5, while curvePreferences is unset, and that a list replaces them. Keep tlsmlkem=0 and tlssecpmlkem=0 unset and confirm the negotiated group.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "c02845998891b15167f6e3c640d1d11530570dee9844c6d28dc410d248339154",
  "components": {
    "traefik-v3": {
      "name": "Traefik v3 documentation",
      "basis": "v3.8",
      "sources": {
        "sdf9746f0b9e4": "https://doc.traefik.io/traefik/v3.8/reference/install-configuration/entrypoints/",
        "s345c10d500d6": "https://doc.traefik.io/traefik/v3.8/reference/install-configuration/tls/certificate-resolvers/acme/",
        "s5cf6c726b37a": "https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/tls/tls-options/",
        "s34fdc74282e1": "https://doc.traefik.io/traefik/v3.8/reference/install-configuration/providers/others/file/",
        "s3ffcf19fe66c": "https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/basicauth/",
        "sca3abf28dc43": "https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/forwardauth/",
        "scf17d5986539": "https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/buffering/"
      }
    },
    "traefik-source": {
      "name": "Traefik ACME storage source",
      "basis": "v3.8.3",
      "sources": {
        "s7053f53c55d9": "https://github.com/traefik/traefik/blob/v3.8.3/pkg/provider/acme/local_store.go#L172"
      }
    },
    "traefik-basicauth-source": {
      "name": "Traefik BasicAuth source",
      "basis": "v3.8.3",
      "sources": {
        "s64b50d86fc1f": "https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L83-L120",
        "s782e63363a0f": "https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L49-L56",
        "s1fb30a14bd58": "https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L123-L144",
        "s6a99561c9e2b": "https://github.com/traefik/traefik/blob/v3.8.3/pkg/middlewares/auth/basic_auth.go#L24",
        "s08f357bbcbd2": "https://github.com/traefik/traefik/security/advisories/GHSA-6765-c87h-8mrf"
      }
    },
    "traefik-advisories": {
      "name": "Traefik security advisory records",
      "basis": "unknown",
      "sources": {
        "s3409e1e9998f": "https://github.com/traefik/traefik/security/advisories/GHSA-h422-c34x-hh7w",
        "s85af595671a3": "https://github.com/traefik/traefik/security/advisories/GHSA-m3gr-xf9r-m4pm",
        "s2cd1e519de5c": "https://github.com/traefik/traefik/security/advisories/GHSA-mr26-95m4-7g93",
        "s4c8d13303771": "https://github.com/traefik/traefik/security/advisories/GHSA-wggr-xpvg-397w",
        "sf959f55a1df2": "https://github.com/traefik/traefik/security/advisories/GHSA-7vpc-68c2-vjw4",
        "sc0e90c3c4f7b": "https://github.com/traefik/traefik/security/advisories/GHSA-h7j7-gm2j-mq6j",
        "s9c9b84f3695d": "https://github.com/traefik/traefik/security/advisories/GHSA-jh7r-pf92-7jp8"
      }
    },
    "traefik-docs": {
      "name": "Traefik documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "scbc0f2135c78": "https://doc.traefik.io/traefik/"
      }
    },
    "docker": {
      "name": "Traefik Docker provider",
      "basis": "unknown",
      "sources": {
        "se23fe4fe79fa": "https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/"
      }
    },
    "swarm": {
      "name": "Traefik Swarm provider",
      "basis": "unknown",
      "sources": {
        "s256d46f3f558": "https://doc.traefik.io/traefik/reference/install-configuration/providers/swarm/"
      }
    },
    "middleware": {
      "name": "Traefik middleware documentation",
      "basis": "unknown",
      "sources": {
        "sd987195d64dd": "https://doc.traefik.io/traefik/middlewares/http/buffering/",
        "sd20dcba7ebca": "https://doc.traefik.io/traefik/middlewares/http/inflightreq/",
        "scf1b1e35ef5d": "https://doc.traefik.io/traefik/middlewares/http/ratelimit/"
      }
    },
    "httpd-source": {
      "name": "Apache httpd htpasswd source",
      "basis": "2.4.69",
      "sources": {
        "sf711558bdf3c": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45",
        "s4aa0f7f341fb": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L292-L295",
        "s4482c55d79a2": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L382",
        "s309ecdd34379": "https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L128"
      }
    },
    "cloudflare-source": {
      "name": "Cloudflare Access MFA documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "sdcac732541da": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L35-L81"
      }
    },
    "curl": {
      "name": "curl write-out minimum",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    },
    "owasp-source": {
      "name": "OWASP Password Storage Cheat Sheet",
      "basis": "72865b1e3b5754246a101778dc00b37f9c233373",
      "sources": {
        "s4531e65b6502": "https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13"
      }
    },
    "traefik-gomod": {
      "name": "Traefik go.mod",
      "basis": "v3.8.3",
      "sources": {
        "s63fbe9d2413c": "https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L3",
        "s164749312721": "https://github.com/traefik/traefik/blob/v3.8.3/go.mod#L5"
      }
    },
    "go-tls": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.5",
      "sources": {
        "s7772f561ce7c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828"
      }
    },
    "traefik-tls-options": {
      "name": "Traefik TLS options and access log manual",
      "basis": "v3.8.3",
      "sources": {
        "s4606d260ee3d": "https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/routing-configuration/http/tls/tls-options.md#L218-L229",
        "s5c2fdc02d77d": "https://github.com/traefik/traefik/blob/v3.8.3/docs/content/reference/install-configuration/observability/logs-and-accesslogs.md#L397"
      }
    }
  },
  "claims": {
    "entrypoints": {"text": "For Traefik v2/v3, web :80 redirects to HTTPS websecure :443 and an ACME resolver obtains/renews certificates.", "components": ["traefik-docs", "traefik-v3"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:sdf9746f0b9e4", "traefik-v3:s345c10d500d6"], "status": "REASONED"},
    "acme-storage": {"text": "Guide advice: persist acme.json across restarts with mode 600 to retain certificates and avoid repeated issuance/rate limits.", "components": ["traefik-docs", "traefik-v3", "traefik-source"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s345c10d500d6", "traefik-source:s7053f53c55d9"], "status": "REASONED"},
    "acme-challenges": {"text": "TLS-ALPN requires inbound 443; HTTP-01 uses 80, while DNS supports wildcards without inbound ports.", "components": ["traefik-docs", "traefik-v3"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s345c10d500d6"], "status": "REASONED"},
    "docker-default": {"text": "Docker discovery defaults exposedByDefault to true. Guide advice: set false and opt each intended container in with traefik.enable=true.", "components": ["docker"], "sources": ["docker:se23fe4fe79fa"], "status": "REASONED"},
    "docker-scope": {"text": "Discovery is daemon-wide, not Compose-project scoped; eligible unlabelled containers get routers unless excluded. Missing usable ports skip service creation.", "components": ["docker"], "sources": ["docker:se23fe4fe79fa"], "status": "REASONED"},
    "docker-socket": {"text": "The Docker socket gives daemon control despite :ro. Guide advice: use a restricted socket proxy to limit API access. The Traefik Docker provider page lists a request-filtering socket proxy among its security solutions.", "components": ["docker"], "sources": ["docker:se23fe4fe79fa"], "status": "REASONED"},
    "tls-floor": {"text": "Dynamic default TLS options set minVersion VersionTLS12.", "components": ["traefik-docs", "traefik-v3"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s5cf6c726b37a"], "status": "REASONED"},
    "route": {"text": "Docker labels select the app host, websecure, letsencrypt resolver and backend port 3000.", "components": ["traefik-docs", "docker"], "sources": ["traefik-docs:scbc0f2135c78", "docker:se23fe4fe79fa"], "status": "REASONED"},
    "backend-isolation": {"text": "Guide advice: publish only Traefik 80/443, not the app's 3000, to prevent middleware/TLS bypass.", "components": ["docker"], "sources": ["docker:se23fe4fe79fa"], "status": "REASONED"},
    "basic": {"text": "Guide advice: attach bcrypt basicAuth to the router. Apache httpd 2.4.69 htpasswd -nB defaults to bcrypt cost 5, while -C 12 selects cost 12; OWASP at 72865b1e recommends 10 or more for legacy bcrypt.", "components": ["traefik-docs", "traefik-v3", "httpd-source", "owasp-source"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s3ffcf19fe66c", "httpd-source:sf711558bdf3c", "httpd-source:s4aa0f7f341fb", "httpd-source:s4482c55d79a2", "httpd-source:s309ecdd34379", "owasp-source:s4531e65b6502"], "status": "REASONED"},
    "compose-hash": {"text": "Double each dollar sign in Compose hash labels; file-provider hashes need no such escaping.", "components": ["traefik-docs", "traefik-v3"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s3ffcf19fe66c"], "status": "REASONED"},
    "file-provider": {"text": "Load dynamic files with providers.file.directory/filename and reference their middleware from Docker as app-auth@file.", "components": ["traefik-docs", "traefik-v3"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:s34fdc74282e1"], "status": "REASONED"},
    "mfa": {"text": "Basic is single-factor; use forwardAuth with Authelia/oauth2-proxy or front the site with Cloudflare Access and require MFA in its governing Access setting (policy over application over organization).", "components": ["traefik-docs", "traefik-v3", "cloudflare-source"], "sources": ["traefik-docs:scbc0f2135c78", "traefik-v3:sca3abf28dc43", "cloudflare-source:sdcac732541da"], "status": "REASONED"},
    "basicauth-advisory": {"text": "GHSA-6765-c87h-8mrf (low): a fixed flaw in which a colliding BasicAuth singleflight key could authenticate a request as another user. Traefik v3.8.3 keys on user plus password, refuses a middleware with no users, checks unknown users against a configured hash, and rejects passwords over 1024 bytes. Release v3.8.3 is outside the affected range.", "components": ["traefik-basicauth-source"], "sources": ["traefik-basicauth-source:s1fb30a14bd58", "traefik-basicauth-source:s782e63363a0f", "traefik-basicauth-source:s64b50d86fc1f", "traefik-basicauth-source:s6a99561c9e2b", "traefik-basicauth-source:s08f357bbcbd2"], "status": "REASONED"},
    "version-floor": {"text": "Guide advice: update to the latest release, v3.8.3 at this guide's basis, patched for all 7 fixes in v3.8.1 and v3.8.3 (4 also reach the v2 module); on the 3.7 line v3.7.21 has 4 of them and v3.7.23 all 7; v3.0 to v3.6 and v2.0 to v2.10 get no patch. GHSA-h422-c34x-hh7w and GHSA-m3gr-xf9r-m4pm need entry point TLS options, clientAuth or serversTransports rootCAs set.", "components": ["traefik-advisories"], "sources": ["traefik-advisories:s3409e1e9998f", "traefik-advisories:s85af595671a3", "traefik-advisories:s2cd1e519de5c", "traefik-advisories:s4c8d13303771", "traefik-advisories:sf959f55a1df2", "traefik-advisories:sc0e90c3c4f7b", "traefik-advisories:s9c9b84f3695d"], "status": "REASONED"},
    "body-limit": {"text": "Guide advice: attach buffering.maxRequestBodyBytes=10485760 alongside existing auth/routing labels. It bounds accepted body size; Traefik v3.8 stops enforcing it when disableRequestBuffer is true.", "components": ["middleware", "traefik-v3"], "sources": ["middleware:sd987195d64dd", "traefik-v3:scf17d5986539"], "status": "REASONED"},
    "buffer-storage": {"text": "memRequestBodyBytes defaults to 1048576 and controls the memory-to-disk threshold independently of maximum accepted body size.", "components": ["middleware"], "sources": ["middleware:sd987195d64dd"], "status": "REASONED"},
    "rate-limit": {"text": "average=10 and burst=20 configure a rate cap, per source by default.", "components": ["middleware"], "sources": ["middleware:scf1b1e35ef5d"], "status": "REASONED"},
    "inflight": {"text": "inflightreq.amount=10 bounds concurrent requests; sourceCriterion defaults to request host rather than client, so configure a per-client cap explicitly.", "components": ["middleware"], "sources": ["middleware:sd20dcba7ebca"], "status": "REASONED"},
    "middleware-order": {"text": "Rate/inflight precede auth to count rejected logins: Traefik v3.8.3 BasicAuth returns on failure without calling the next handler; buffering follows admission controls to avoid buffering rejected uploads.", "components": ["traefik-docs", "middleware", "traefik-basicauth-source"], "sources": ["traefik-docs:scbc0f2135c78", "middleware:sd987195d64dd", "middleware:scf1b1e35ef5d", "middleware:sd20dcba7ebca", "traefik-basicauth-source:s64b50d86fc1f"], "status": "REASONED"},
    "dashboard": {"text": "Guide advice: keep api.insecure and unprotected api@internal routers off public entry points or protect the dashboard with auth.", "components": ["traefik-docs"], "sources": ["traefik-docs:scbc0f2135c78"], "status": "REASONED"},
    "swarm": {"text": "Standalone Docker guidance does not cover Swarm; v3 uses providers.swarm and its separate exposedByDefault also defaults true.", "components": ["swarm"], "sources": ["swarm:s256d46f3f558"], "status": "REASONED"},
    "verify-redirect": {"text": "Guide advice: HTTP should redirect to HTTPS.", "components": ["traefik-docs"], "sources": ["traefik-docs:scbc0f2135c78"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "Unauthenticated HTTPS should return 401 once auth is attached.", "components": ["traefik-docs"], "sources": ["traefik-docs:scbc0f2135c78"], "status": "REASONED", "verify": [1]},
    "verify-size": {"text": "Authenticated 1M must reach the app and 11M return 413; 401/000 invalidate the control. Remove app-body in isolation to rule out backend refusal.", "components": ["middleware", "traefik-docs"], "sources": ["middleware:sd987195d64dd", "traefik-docs:scbc0f2135c78"], "status": "REASONED", "verify": [1]},
    "observed-429": {"text": "The guide records only a 429 response; no limiter attribution or exposed/fixed demonstration is established; recorded on an earlier form of the flood probe, before it took a guarded host and ran inside the first block's single subshell.", "components": ["middleware"], "sources": ["middleware:scf1b1e35ef5d", "middleware:sd20dcba7ebca"], "status": "DEMONSTRATED", "evidence": "A 429 appeared. That is all this shows."},
    "verify-rate": {"text": "Concurrent unauthenticated probes can reach pre-auth limiters; 429 alone cannot distinguish rate, inflight or upstream refusal. Compare each limiter alone against both disabled.", "components": ["middleware", "traefik-basicauth-source"], "sources": ["middleware:scf1b1e35ef5d", "middleware:sd20dcba7ebca", "traefik-basicauth-source:s64b50d86fc1f"], "status": "REASONED", "verify": [1]},
    "verify-isolation": {"text": "Compose ps covers one project; ss misses NAT-only publication without a userland proxy. Neither finds unintended routes through Traefik.", "components": ["docker"], "sources": ["docker:se23fe4fe79fa"], "status": "REASONED", "verify": [1]},
    "verify-acme": {"text": "Guide advice: inspect ACME startup errors. Failed issuance can leave a self-signed TRAEFIK DEFAULT CERT.", "components": ["traefik-docs"], "sources": ["traefik-docs:scbc0f2135c78"], "status": "REASONED", "verify": [1]},
    "canary-route": {"text": "On a disposable deployment, unlabelled traefik/whoami has one HTTP port; use its generated Host rule and plain HTTP even on :443 because the generated router requests no TLS.", "components": ["docker", "traefik-docs"], "sources": ["docker:se23fe4fe79fa", "traefik-docs:scbc0f2135c78"], "status": "REASONED", "verify": [2]},
    "verify-canary": {"text": "Calibrate exposedByDefault true with 200 and the canary Hostname body; false should give 404. Missing discovery/provider also gives 404, unreachable backend 502/504.", "components": ["docker", "curl"], "sources": ["docker:se23fe4fe79fa", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [2]},
    "verify-app-control": {"text": "In the same run, the app must return 401 or known authenticated 200 while the canary gives 404; app 401 proves routing, not proxy-auth attachment. Keep TLS verification.", "components": ["docker", "traefik-docs", "curl"], "sources": ["docker:se23fe4fe79fa", "traefik-docs:scbc0f2135c78", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [3]},
    "pqc-kex": {"text": "Traefik v3.8.3 go.mod declares go 1.27.0 and suggests toolchain go1.27.5, which does not show what built a binary. Its manual says it uses the Go defaults, with three ML-KEM hybrids at go1.27.5, while curvePreferences is unset, and that a list replaces them. Keep tlsmlkem=0 and tlssecpmlkem=0 unset and confirm the negotiated group.", "components": ["traefik-gomod", "go-tls", "traefik-tls-options"], "sources": ["traefik-gomod:s63fbe9d2413c", "traefik-gomod:s164749312721", "go-tls:s7772f561ce7c", "traefik-tls-options:s4606d260ee3d", "traefik-tls-options:s5c2fdc02d77d"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
