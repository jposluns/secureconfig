# Caddy: TLS and authentication

Caddy is a web server that hosts sites and passes requests to applications behind it. This guide helps your AI assistant configure it securely, including automatic HTTPS for public domains, its local CA for internal hosts, authentication, request size limits (stock builds lack rate limiting), and a private admin API.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/caddy.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Caddy admin source v2.11.9, Caddy prior-release admin source v2.11.4, systemd manual v262, Let's Encrypt expiration-email notice 2025, Caddy forward_auth source v2.5.1, Caddy request_body source v2.11.9, Caddy go.mod v2.11.9, and Go crypto/tls source go1.27.5, plus 2 more recorded bases; 7 further sources are pinned to a commit and 1 carries no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 36 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Caddy 2 obtains, installs, and renews publicly trusted certificates automatically and redirects HTTP to HTTPS by default. For a new deployment with a public domain, it is the shortest correct path to HTTPS: no ACME client, no renewal timer, no redirect block.

## 1. Public site with automatic HTTPS

`/etc/caddy/Caddyfile`:

```caddyfile
{
    email admin@example.com        # ACME account contact (Let's Encrypt no longer emails expiry notices; monitor renewal yourself)
}

app.example.com {
    reverse_proxy 127.0.0.1:3000
    header Strict-Transport-Security "max-age=31536000; includeSubDomains"   # Caddy sets no HSTS on its own; add once every subdomain serves HTTPS (includeSubDomains/preload are hard to undo)
}
```

Requirements: the DNS record points at this host, and ports 80 and 443 are reachable from the internet. Start or reload:

```bash
sudo systemctl reload caddy
```

That is the whole certificate setup: certificates come from Let's Encrypt or ZeroSSL and renew automatically. Two things automatic HTTPS does not do on its own: it does not send HSTS (the `header Strict-Transport-Security` line above adds it, so a browser stays on HTTPS after the first visit rather than being downgradable before the redirect). The second thing is that automatic HTTPS, on its own, does not trust client-supplied `X-Forwarded-*` headers (Caddy ignores them by default to prevent spoofing; if Caddy runs behind a CDN or another proxy, set `trusted_proxies` so it honours them).

Post-quantum key exchange: Caddy v2.11.9's `go.mod` declares `go 1.26.0` ([go.mod](https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3)), and Go's `crypto/tls` default includes hybrid ML-KEM key exchanges, from Go 1.24 and 1.26, when `CurvePreferences` is empty ([CurvePreferences](https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828)). As this guide's reading, the `go.mod` line does not show which toolchain built your binary, so confirm that and keep `tlsmlkem=0` and `tlssecpmlkem=0` out of its `GODEBUG` environment; [post-quantum.md](post-quantum.md) has the details. Caddy's manual recommends leaving the `curves` setting of `tls` alone ([tls directive](https://caddyserver.com/docs/caddyfile/directives/tls)), so set no list; if one is there, test without it first and keep a copy to put back. Use a Caddy binary built with Go 1.27.5 or later ([Go release history](https://go.dev/doc/devel/release)).

**Caddy v2.11.9 itself does not give you that.** The file published as v2.11.9 for Linux on amd64 was built with Go 1.27.3, so it lacks the security fixes of Go 1.27.4 and 1.27.5: on 1 January 2027 this guide found the text `go1.27.3` in that file and did not run it ([release](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)). The missing fixes concern HTTP (`net/http`, in both releases), JSON (`encoding/json`) and e-mail style and form data (`mime`, `mime/multipart`), and also Go's build tools ([Go release history](https://go.dev/doc/devel/release)). Caddy is an HTTP server, so count them as yours (this guide's reading).

- See what you run: `go version PATH_TO_CADDY` prints the Go release that built the file (not run). It needs Go, so copy the file to a computer that has it. A package or container image can be built with another Go release than the published file, so look at the file you run.
- First keep the way back: leave the old file beside the new one. To go back, put it in place again and restart Caddy.
- Way out 1: build v2.11.9 yourself with Go 1.27.5 or later, with the same plugins as now.
- Way out 2: take the next Caddy release, when that command shows `go1.27.5` or later for it.

Before the restart, check your Caddyfile with the new file's `validate` command. Then restart Caddy and test each site (not run).

Certificate chain: if browsers use this site and its certificate does not come from Let's Encrypt, check now, and before 23 February 2027, that no CA certificate in its chain has a P-256 key: [who must act, and the check](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027). Caddy's `key_type` setting sets only the key of your own certificate; the CA chooses the chain.

## 2. Internal hosts without a public domain

`tls internal` makes Caddy issue from its own local CA instead of a public one:

```caddyfile
app.internal {
    tls internal
    reverse_proxy 127.0.0.1:3000
}
```

Clients must trust Caddy's root CA (on the Caddy host itself, `caddy trust` installs it into the local trust store). Distribution of that trust to other machines follows [self-signed.md](self-signed.md). To use certificate files you generated yourself instead: `tls /path/cert.pem /path/key.pem`.

## 3. Require authentication

Application-level login is preferable ([authentication.md](authentication.md)). At the proxy, use `basic_auth` (named `basicauth` before Caddy v2.8.0). Hash the password first:

```bash
caddy hash-password        # prompts, outputs a bcrypt hash
```

```caddyfile
app.example.com {
    basic_auth {
        admin $2a$14$REPLACE_WITH_HASH_FROM_caddy_hash-password
    }
    reverse_proxy 127.0.0.1:3000
}
```

To protect only part of a site, wrap the directive in a matcher:

```caddyfile
    @admin path /admin /admin/*
    basic_auth @admin {
        admin $2a$14$REPLACE_WITH_HASH
    }
```

Path matches are exact, and `/admin/*` alone does not match `/admin` itself, so list both forms; multiple paths in one matcher are OR'ed.

`basic_auth` is single-factor. For human-facing sites, add MFA with the `forward_auth` directive (Caddy 2.5.1 and later: the [v2.5.1 source registers it](https://github.com/caddyserver/caddy/blob/v2.5.1/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L31) and the [v2.5.1 release notes](https://github.com/caddyserver/caddy/releases/tag/v2.5.1) introduce it) pointed at an [Authelia](https://www.authelia.com/) portal, or front the site with Cloudflare Access. Cloudflare docs at c896795b describe identity-provider MFA and independent Access MFA; the governing setting follows policy over application over organization, so configure it to require MFA ([MFA requirements](https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85)). As this guide reasons, per [cloudflare.md](cloudflare.md), fronting with Cloudflare Access only helps if the origin is locked down. The same reasoning, again per `cloudflare.md`, is that Caddy still answers on 443, so a client that discovers the origin IP connects directly and bypasses Access unless you close direct ingress (a tunnel, or Authenticated Origin Pulls plus a Cloudflare-IP firewall) and validate the Access JWT at the origin ([JWT validation](https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json.mdx#L15-L17); [tunnel `access` setting](https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L196-L215)). Options in [mfa.md](mfa.md).

## 4. Bound the expensive endpoints

Caddy caps request bodies natively. **It has no rate limiting in the standard build**: `rate_limit` is
not a Caddyfile directive, and rate limiting requires the community `caddy-ratelimit` module compiled in
with xcaddy, or a layer in front of Caddy. Do not assume a stock Caddy is rate limited, and do not
follow a `rate_limit` example without checking that your binary has that module.

Add `request_body` to the site block you already have, rather than pasting a fresh one: the `basic_auth`
directive from section 3 lives in that block, and a site block without it is a public route.

```caddy
# add to the existing app.example.com site block from sections 1 and 3.
# Do not replace that block: basic_auth lives there, and a site block
# without it is a public route.
request_body {
    max_size 10MB
}
```

## 5. The admin API

Caddy runs a local admin API, by default on `localhost:2019` (as of v2.11.9), that requires no credentials: anything that can reach it replaces the whole configuration with `POST /load`, edits it path by path under `/config/`, or stops the server with `POST /stop`. Its Host and Origin header checks block a browser on another site, but they are not process isolation, so the endpoint's safety rests on the loopback bind. Never publish it: do not reverse-proxy a route to `:2019`, and never move it to a public address.

The official [2.11.4 runtime tag map](https://github.com/docker-library/official-images/blob/d82ca5102fa6735be29d5e1fc6ce03af77eb091e/library/caddy#L7-L65) maps [2.11.4-alpine](https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L59-L63), [2.11.4-windowsservercore-ltsc2022](https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2022/Dockerfile#L42-L47), [2.11.4-windowsservercore-ltsc2025](https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2025/Dockerfile#L42-L47), [2.11.4-nanoserver-ltsc2022](https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2022/Dockerfile#L27-L32), [2.11.4-nanoserver-ltsc2025](https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2025/Dockerfile#L27-L32) to Dockerfiles at fba28535. Each lists 2019 in `EXPOSE` and runs the default Caddyfile, which has no `admin` option; as shipped, with no mounted configuration that sets `admin` and no `CADDY_ADMIN`, the admin API listens on `localhost:2019`. On Docker Engine on Linux, ordinary bridge networking keeps that address on the container's own loopback. Host networking shares the host's network namespace, while `--network container:<name|id>` shares another container's networking stack, including its loopback. Treat processes in that shared namespace as potential admin clients. Do not set `admin 0.0.0.0:2019` (or `CADDY_ADMIN`) to make that port work, do not publish it, and do not run the container with host networking or share its namespace with untrusted containers; run `caddy` commands inside the container instead, for example with `docker exec`.

On a host where untrusted workloads share the machine, loopback is not enough, because any local process can reach `127.0.0.1:2019`. Bind the endpoint to a permissioned Unix socket instead, in the same global options block from section 1 (a Caddyfile has only one), so only processes that can open the socket file reconfigure Caddy:

```caddy
{
    email admin@example.com
    admin unix//run/caddy/admin.sock   # defaults to mode 0200 (owner-only); append |0600 to set the mode explicitly
}
```

The caddyserver/dist [service unit at 33ae08ff](https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/init/caddy.service#L22-L32) runs as `caddy` and has no `RuntimeDirectory=` setting. To give that user a directory for the socket under `/run`, add a drop-in with `sudo systemctl edit caddy`:

```ini
[Service]
RuntimeDirectory=caddy
```

The [systemd v262 manual](https://github.com/systemd/systemd/blob/v262/man/systemd.exec.xml#L1558-L1660) says `RuntimeDirectory=caddy` creates `/run/caddy` when the unit starts, owns it according to `User=`/`Group=`, and removes it when the unit stops unless preservation is configured. The switch from the default TCP endpoint to the socket needs `sudo systemctl restart caddy`, not a reload: this is the guide's reasoning that a restart creates the runtime directory and binds the socket in one step. After that, `caddy reload`, and the [dist unit's `ExecReload` at 33ae08ff](https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/init/caddy.service#L22-L32), apply config through this API by reading the admin address from the Caddyfile, so the socket keeps reload working. Disabling the endpoint with `admin off` turns off API reload, so under systemd a config change then needs `systemctl restart caddy`. A manual `caddy run` process started without `--resume` can instead reload the startup config file with `SIGUSR1`. A change made through the admin API, or a `caddy reload` with a different file or adapter, disables signal reloads, so check the logs to confirm the reload took.

Caddy can also expose a remote admin endpoint for mutual-TLS management from other hosts, configured through the JSON `admin.remote` block with `access_control`. Caddy marks this endpoint EXPERIMENTAL and subject to change, and it is off unless you enable it, so prefer the local endpoint unless remote management is required. If you do enable it, scope each client key tightly, because the access-control enforcement differs between v2.11.4 and v2.11.9. In v2.11.9 a request is allowed if any single permission in any `access_control` entry that lists the key matches it, and an entry with no `permissions` grants that key everything. In v2.11.4 only the first entry that listed the key was consulted and every permission in it had to match, so a configuration carried forward can grant more access after an upgrade. Version 2.11.9 also rejects a `paths` value that is not canonical, a check v2.11.4 did not perform. Give each key one entry holding one permission that sets both `paths` and `methods`, write every `paths` value in canonical form, and re-check a configuration carried from an earlier version before upgrading.

## 6. Verify (REASONED: all Verify scenarios follow the cited Caddy documentation and pinned admin/image sources; this guide records no exposed/fixed deployment run. This metadata-only review has no authorized Caddy deployment fixture. The redirect, authentication and matcher-scope curls and the body-size password subshell take the site host on guarded `set --` lines that refuse example.com, example.net, example.org and their subdomains. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the current form of this block. Stub runs with the network and host commands replaced ran its guards but no deployment on an earlier form, which lowercased the host with `tr` and checked `tr`'s exit status before refusing reserved names; earlier QA reports record stub runs of forms before that one, and no exposed/fixed deployment run of any form is recorded. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and each of its two host parts refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. Stub runs on 2026-11-01 of that form, before its non-ASCII refusal, with stub curl, caddy, head, rm, ss and ls and no network, also ran no deployment. In bash, each host part refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probes. Under dash, stub runs of that form refused every host name in each host part with 2 and the bash message before its probes; the block still ran `caddy validate`, `ss -tlnp` and `ls` and exited 3, as the earlier form did there for every host, which it reported inconclusive at its `tr` step. When `ss` is missing, the block prints `ss is not installed here; not listing sockets` and exits 2 only if no other part found something or was inconclusive. With no `/run/caddy/admin.sock` as well, it records 3, because without the listener table it cannot tell an admin API on TCP or turned off from a failed `ls`. Stub runs on 2026-11-29 in bash 5.3.9, with stub curl, caddy and ss, the real `ls` (no `/run/caddy/admin.sock` existed) and no network, compared the earlier size-check form, which wrote fixed `/tmp/under.bin` and `/tmp/over.bin` files, with the form after it, which writes them in a new `mktemp -d` directory under `${TMPDIR:-/tmp}` and has no non-ASCII refusal. Every `/tmp` in both forms was mapped to a scratch directory, so neither form wrote to the real `/tmp`. Both forms exited 0 for an 11M 413 after a 200 control, 3 for an 11M 200 and 3 for curl exit 7 on both bodies, with the same output apart from the file paths. That later form left a planted `under.bin`, and an `over.bin` symlink to a victim file, unchanged in the mapped `/tmp` and under a set `TMPDIR`, while the earlier form overwrote the victim and deleted both. With `TMPDIR` naming a missing directory, that later form reported the `mktemp` failure, sent no body and exited 3; with a readonly `sizedir` it refused that part with 2 before its probes. Interrupted by SIGINT, SIGTERM or SIGHUP during the 11M request, both forms ended by that signal, and only that later form removed its files. The current form also has each host part refuse a host name that holds a non-ASCII character with status 2 before that part's probes, and is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes; no stub run of it is recorded here.)

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input or found ss missing), which outranks 0
  caddy validate --config /etc/caddy/Caddyfile ||
    { echo "caddy validate exit $?: the configuration did not validate; inconclusive"; set -- 3; }
  (                                     # a nested subshell, so this part's set -- and exit leave the block's status above untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST' 'REPLACE_WITH_site_OR_admin'   # your public host name (the site address), no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then site if section 3's basic_auth covers the whole site or admin for its @admin matcher variant: replace inside the quotes, keeping them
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
    case "$2" in
      site|admin) ;;
      *) echo "substitute site (basic_auth covers the whole site) or admin (the @admin matcher variant) inside the quotes on the set -- line above; not probing"; exit 2 ;;
    esac
    set -- "$1" "$2" 0                  # the 3rd value is this part's status so far, ranked as above
    curl -q -g -sI "http://$1/" ||      # expect a redirect to https://
      { echo "curl exit $?: the redirect request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
    curl -q -g -sI "https://$1/" ||     # expect 401 without credentials once auth is on (site); the last request below classifies /
      { echo "curl exit $?: the HTTPS request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
    set -- "$1" "$2" "$3" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/admin"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
    printf '%s\n' "$5"                  # with either variant: 401
    case "$4:$5" in
      0:401) ;;
      0:2??) echo "FINDING: /admin answered $5 with no credentials"; set -- "$1" "$2" 1 ;;
      0:*) echo "HTTP $5 from /admin is neither the 401 pass nor a 2xx finding; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "curl exit $4: the /admin request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    set -- "$1" "$2" "$3" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/admin/x"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
    printf '%s\n' "$5"                  # 401 as well
    case "$4:$5" in
      0:401) ;;
      0:2??) echo "FINDING: /admin/x answered $5 with no credentials"; set -- "$1" "$2" 1 ;;
      0:*) echo "HTTP $5 from /admin/x is neither the 401 pass nor a 2xx finding; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "curl exit $4: the /admin/x request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    set -- "$1" "$2" "$3" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
    printf '%s\n' "$5"                  # with site, 401 is the pass and a 2xx the finding. With admin, to prove the matcher SCOPES auth to /admin (not the whole site), a non-/admin path must NOT return 401: it reaches the app (a 200, or the app's own redirect or 404). A 401 here means auth is applied site-wide, not scoped to /admin
    case "$2:$4:$5" in
      site:0:401|admin:0:2??|admin:0:3??|admin:0:404) ;;
      site:0:2??) echo "FINDING: / answered $5 with no credentials, so basic_auth does not cover the whole site"; set -- "$1" "$2" 1 ;;
      admin:0:401) echo "FINDING: / answered 401, so auth is applied site-wide, not scoped to /admin"; set -- "$1" "$2" 1 ;;
      *:0:*) echo "HTTP $5 from / is not a result this check classifies for $2; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "curl exit $4: the request to / failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    exit "$3"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  (
    # curl reads the admin password from a config stream on stdin (--config -),
    # never argv (-u admin:PASSWORD is readable in ps / /proc/<pid>/cmdline).
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    # The password you substitute on the set -- line enters shell history.
    # Clear that history line afterward.
    # Stdin closes the argv channel only: it does not hide the password from
    # set -x tracing or your own account's view of the process.
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST' 'REPLACE_WITH_PASSWORD'   # your public host name (the site address), no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then the admin password: replace inside the quotes, keeping them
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
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the admin password, value 2, a secret that its own case checks for the placeholder, emptiness and control characters and that reaches curl only on stdin, inside the quoted user value of a --config - file with its backslashes and double quotes escaped, never in a host name or URL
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
      set -- "$1" "$2" "$3" "$(if printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --config - --data-binary @"$sizedir/under.bin" "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
      printf '%s\n' "$5"
                                       # positive control: under the limit, expect the app's own normal response (a 2xx, or its own 404/redirect), never 413; a 401 means the credentials, not the size limit, were exercised and a 000 means transport failed, either of which voids the control
      case "$4:$5" in
        0:2??|0:3??|0:404) ;;
        0:*) echo "HTTP $5 for the 1M body is not the app's own response, so the positive control failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "curl exit $4: the 1M request failed, so the positive control failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
      set -- "$1" "$2" "$3" "$(if printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --config - --data-binary @"$sizedir/over.bin"  "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
      printf '%s\n' "$5"
                                       # 413. As of Caddy v2.11.9, the default order puts request_body ahead
                                       # of basic_auth, and request_body refuses a declared Content-Length
                                       # over max_size with 413 before authentication runs. So a declared
                                       # 11M body gets 413 with or without credentials, and only the 1M
                                       # control above shows the credentials work. A backend with its own
                                       # limit returns the same code, so attributing the refusal needs an
                                       # isolated environment with request_body removed
      case "$4:$5" in
        0:413) ;;
        0:*) echo "HTTP $5 for the 11M body is not the expected 413; inconclusive: confirm that request_body with max_size 10MB is in this site block"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "curl exit $4: the 11M request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
    else
      echo "head could not create $sizedir/under.bin and $sizedir/over.bin, so the size checks did not run; inconclusive"; set -- "$1" "$2" 3
    fi
    if [ -n "$sizedir" ]; then
      { rm -f -- "$sizedir/under.bin" "$sizedir/over.bin" && rmdir -- "$sizedir"; } ||
        { echo "rm or rmdir exit $?: the cleanup failed, so $sizedir or the files in it may remain; delete them yourself"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
      trap - EXIT HUP INT QUIT TERM   # removed or reported above, so the exit below does not try again
    fi
    exit "$3"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  if command -v ss >/dev/null; then
    set -- "$1" "$(if ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the block's status so far, then the listeners
    set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"                                    # status, the listener table, then ss's exit status
    printf '%s' "$2"   # read every listener; 3000: the app itself: loopback only (bind 127.0.0.1; the check also counts any 127.x.x.x, [::1] or [::ffff:127.x.x.x] address as loopback), never 0.0.0.0. Every check above
                                       # passes while the app also answers directly on port 3000, which
                                       # bypasses Caddy's TLS and its authentication. The admin API on TCP: only a loopback
                                       # address, such as 127.0.0.1:2019 or [::1]:2019, never a
                                       # public address. A missing 2019 line is not a pass on its own: it also
                                       # means you moved it to a unix socket or set admin off, so confirm which
    [ "$3" = 0 ] || { echo "ss -tlnp failed; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"; }
    if printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:3000$/ && $4 !~ /^127\./ && index($4, "[::1]") != 1 && index($4, "::ffff:127.") != 2 { found = 1 } END { exit !found }'; then
      echo "FINDING: a listener on port 3000 is bound to a non-loopback address"; set -- 1 "$2" "$3"
    else
      case "$?" in 1) ;; *) echo "awk could not read the listener list; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
    fi
    if printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:2019$/ && $4 !~ /^127\./ && index($4, "[::1]") != 1 && index($4, "::ffff:127.") != 2 { found = 1 } END { exit !found }'; then
      echo "FINDING: a listener on port 2019, the admin API's default, is bound to a non-loopback address"; set -- 1 "$2" "$3"
    else
      case "$?" in 1) ;; *) echo "awk could not read the listener list; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
    fi
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 "" missing ;; *) set -- "$1" "" missing ;; esac   # an empty listener table, so the checks below read no listeners, and missing in place of ss's exit status for the admin-socket check
  fi
  if ls -l /run/caddy/admin.sock; then  # if you bound it to a unix socket: it exists and is owner-restricted
                                       # (a stream socket, so it does not show in ss -tlnp; use ss -xlp to list it)
    echo "unclassified observation: read the socket's mode and owner above; the pass is a socket that is owner-restricted"
  elif printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:2019$/ { found = 1 } END { exit !found }'; then
    echo "no /run/caddy/admin.sock, and the admin API is on TCP: the port 2019 check above classified it"
  elif [ "$3" = missing ]; then
    echo "ls could not list /run/caddy/admin.sock, and with ss missing this block cannot tell an admin API on TCP or turned off from a failed ls; inconclusive"
    [ "$1" = 1 ] || set -- 3 "$2" "$3"
  else
    echo "ls could not list /run/caddy/admin.sock; inconclusive (if the admin API is on TCP or off, the ss -tlnp lines above are the check)"
    [ "$1" = 1 ] || set -- 3 "$2" "$3"
  fi
  echo "block exit $1; the redirect and HTTPS headers, the admin socket's mode and owner, and listeners on ports other than 3000 and 2019 (every listener, if ss is missing) are not classified, so judge them yourself"
  exit "$1"
)
```

## Common mistakes

- The app also listens on a public interface, bypassing Caddy; bind it to `127.0.0.1`.
- Blocking port 80 at the firewall: Caddy needs it for the HTTP-01 challenge and for the automatic redirect.
- Enabling on-demand TLS without an `ask` endpoint or a host allowlist: this guide does not use it, but an unrestricted `on_demand` lets anyone point a hostname at the server to mint certificates and exhaust resources.
- Putting the literal password in the Caddyfile; `basic_auth` takes the bcrypt hash, not the password.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Official Caddy Docker images: the tag map (library file pinned commit d82ca5102fa6735be29d5e1fc6ce03af77eb091e), and at image source pinned commit fba2853501d36e8a72f946ac8cb7ff64d07e48f2 each runtime image's Caddyfile download, `EXPOSE 2019` and `CMD`. The same item also covers the default Caddyfile at caddyserver/dist pinned commit 33ae08ff08d168572df2956ed14fbc4949880d94 and the `CADDY_ADMIN` variable that sets the admin address (pinned tag v2.11.9). Sources for this item (1 of 7): https://github.com/docker-library/official-images/blob/d82ca5102fa6735be29d5e1fc6ce03af77eb091e/library/caddy#L7-L65 and https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L17. Sources for this item (2 of 7): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L59-L63 and https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2022/Dockerfile#L10. Sources for this item (3 of 7): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2022/Dockerfile#L42-L47 and https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2025/Dockerfile#L10. Sources for this item (4 of 7): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2025/Dockerfile#L42-L47 and https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2022/Dockerfile#L8. Sources for this item (5 of 7): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2022/Dockerfile#L27-L32 and https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2025/Dockerfile#L8. Sources for this item (6 of 7): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2025/Dockerfile#L27-L32 and https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/config/Caddyfile. Sources for this item (7 of 7): https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L60-L69
- Automatic HTTPS (rolling documentation, checked September 2026): https://caddyserver.com/docs/automatic-https
- Caddy admin API (default `localhost:2019`, `POST /load` and `/config/` replace or edit the whole config, requires no credentials with only Host/Origin header checks, the permissioned-unix-socket warning for untrusted-workload hosts; rolling documentation, checked September 2026): https://caddyserver.com/docs/api
- Caddy `admin` global option (`admin off`, an address, or `admin unix//...`; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/options
- `request_body` directive (`max_size`; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/request_body
- Caddy `request_body` order and size check: the default Caddyfile directive order, which puts `request_body` ahead of `basic_auth` and `reverse_proxy`, and the handler's 413 for a declared Content-Length over `max_size` before any later handler runs (pinned tag v2.11.9, checked December 2026). Sources: https://github.com/caddyserver/caddy/blob/v2.11.9/caddyconfig/httpcaddyfile/directives.go#L47-L100 and https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/requestbody/requestbody.go#L71-L76
- Caddyfile directive list, which carries no `rate_limit` entry (rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives
- caddy-ratelimit, the community module that adds rate limiting (pinned README): https://raw.githubusercontent.com/mholt/caddy-ratelimit/5625512f24f6f59d6f64fb3aafe5eecff0b286db/README.md
- basic_auth directive (renamed from basicauth in Caddy v2.8.0; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/basic_auth
- tls directive (rolling documentation, checked January 2027): https://caddyserver.com/docs/caddyfile/directives/tls
- reverse_proxy directive (X-Forwarded-* ignored from untrusted sources by default; `trusted_proxies`; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/reverse_proxy
- Caddy conventions (unix socket default mode 0200, `|<mode>` suffix; rolling documentation, checked September 2026): https://caddyserver.com/docs/conventions
- header directive (HSTS; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/header
- forward_auth directive (rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/forward_auth
- Caddy `forward_auth` directive introduced in v2.5.1: the directive registration and the release notes (pinned tag v2.5.1). Sources: https://github.com/caddyserver/caddy/blob/v2.5.1/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L31 and https://github.com/caddyserver/caddy/releases/tag/v2.5.1
- Caddy command-line signals (SIGUSR1 reload conditions; rolling documentation, checked September 2026): https://caddyserver.com/docs/command-line#signals
- Let's Encrypt ending expiration-notification emails (2025): https://letsencrypt.org/2025/01/22/ending-expiration-emails
- Request matchers (path, wildcards, multiple paths; rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/matchers
- Caddy admin API default `DefaultAdminListen = "localhost:2019"` (pinned tag v2.11.9): https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L1477
- Caddy remote admin endpoint access controls: the RemoteAdmin endpoint definition, the enforceAccessControls authorization logic and the access_control permission-path canonical check (pinned tag v2.11.9), compared against the prior enforcement and provisioning (pinned tag v2.11.4). Sources: https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L174-L193 and https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L678-L758 and https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L559-L570 and https://github.com/caddyserver/caddy/blob/v2.11.4/admin.go#L664-L723 and https://github.com/caddyserver/caddy/blob/v2.11.4/admin.go#L545-L557
- caddyserver/dist service unit (pinned commit 33ae08ff08d168572df2956ed14fbc4949880d94, checked October 2026): https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/init/caddy.service#L22-L32
- systemd execution manual (pinned v262, checked October 2026): https://github.com/systemd/systemd/blob/v262/man/systemd.exec.xml#L1558-L1660
- Cloudflare Access MFA requirements (pinned commit c896795b8e8bab68d05ae78d64c9cbcda1fdb104, checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85
- Cloudflare Access JWT validation (pinned commit c896795b8e8bab68d05ae78d64c9cbcda1fdb104, checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json.mdx#L15-L17
- Cloudflare Tunnel `access` setting, `cloudflared` validating the Access JWT (pinned commit c896795b8e8bab68d05ae78d64c9cbcda1fdb104, checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L196-L215
- Docker networking documentation at 4e9a5751518ed8223a8dcde53693badddd72604f (container loopback, host namespace sharing, and the `--network container:` loopback example; the Linux bridge/host distinction above is inferred from these documented namespace semantics). Sources for this item (1 of 2): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/_index.md#L286 and https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/drivers/host.md#L11-L13. Sources for this item (2 of 2): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/_index.md#L302-L325
- Caddy go.mod go directive, at v2.11.9, and Go crypto/tls CurvePreferences, at go1.27.5 (checked January 2027): https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3 ; https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828
- Go release history, go1.27.5, with the security fixes of 1.27.4, 1.27.5 and 1.26.12 (checked January 2027): https://go.dev/doc/devel/release
- Caddy v2.11.9 release, whose file for Linux on amd64 holds the text go1.27.3 (checked January 2027): https://github.com/caddyserver/caddy/releases/tag/v2.11.9


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- admin: Caddy admin source (v2.11.9)
- admin-prev: Caddy prior-release admin source (v2.11.4)
- images: Caddy Docker source (fba2853501d36e8a72f946ac8cb7ff64d07e48f2)
- dist: Default Caddyfile source (33ae08ff08d168572df2956ed14fbc4949880d94)
- docs-rolling: Caddy documentation (rolling) (unknown)
- service: caddyserver/dist service unit (33ae08ff08d168572df2956ed14fbc4949880d94)
- ratelimit-source: caddy-ratelimit source (5625512f24f6f59d6f64fb3aafe5eecff0b286db)
- tags: Official image tag map (d82ca5102fa6735be29d5e1fc6ce03af77eb091e)
- docker-network: Docker networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- systemd: systemd manual (v262)
- cloudflare: Cloudflare docs (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- letsencrypt-notice: Let's Encrypt expiration-email notice (2025)
- forwardauth-source: Caddy forward_auth source (v2.5.1)
- body-source: Caddy request_body source (v2.11.9)
- caddy-gomod: Caddy go.mod (v2.11.9)
- go-tls: Go crypto/tls source (go1.27.5)
- go-releases: Go release history (go1.27.5)
- caddy-release: Caddy release file for Linux on amd64 (v2.11.9)

Claims (full source mapping in the JSON block below):

- auto-https (REASONED; docs-rolling): Caddy 2 obtains and renews public certificates and redirects HTTP to HTTPS; DNS must point here and the example requires public 80/443.
- issuers (REASONED; docs-rolling): Public certificates come from Let's Encrypt or ZeroSSL and renew automatically.
- renewal-monitoring (REASONED; docs-rolling, letsencrypt-notice): Set the ACME email contact but monitor renewal yourself: Let's Encrypt stopped expiration emails.
- backend (REASONED; docs-rolling): reverse_proxy sends traffic to 127.0.0.1:3000. Guide advice: keep the app private to prevent TLS/auth bypass.
- hsts (REASONED; docs-rolling): Caddy sends no HSTS automatically. Guide advice: add it only after HTTPS works across every included subdomain.
- forwarded (REASONED; docs-rolling): Caddy ignores untrusted client X-Forwarded-* by default; configure trusted_proxies behind a trusted CDN/proxy.
- internal-tls (REASONED; docs-rolling): tls internal uses a local CA; clients must trust its root, with caddy trust for the local host. tls also accepts explicit cert/key files.
- basic (REASONED; docs-rolling): basic_auth uses hashed passwords from caddy hash-password; it was named basicauth before v2.8.0 and remains single-factor.
- path-auth (REASONED; docs-rolling): Guide advice: protect /admin and /admin/* together. Path matches are exact and multiple paths are OR'ed.
- mfa (REASONED; docs-rolling, cloudflare, forwardauth-source): forward_auth (Caddy 2.5.1+) can delegate human authentication to Authelia; Cloudflare Access is a proposed layer that enforces MFA when its governing Access setting (policy over application over organization) requires it.
- access-origin (REASONED; docs-rolling, cloudflare): Cloudflare Access can require MFA when configured; the guide reasons that direct origin ingress can bypass Access, so restrict it; validate the Access JWT at the origin, which a tunnel's `access` setting has `cloudflared` do. Caddy still answers directly on 443.
- body-limit (REASONED; docs-rolling): Guide advice: add request_body max_size 10MB inside the existing authenticated site. Replacing the site without basic_auth makes it public.
- rate-limit (REASONED; docs-rolling, ratelimit-source): The standard build has no rate_limit directive. Guide advice: use a compiled community caddy-ratelimit module or an upstream layer.
- admin-bind (REASONED; admin, docs-rolling): The admin API defaults to localhost:2019 as of v2.11.9; never publish it or reverse-proxy to it.
- admin-authority (REASONED; docs-rolling): Reachable unauthenticated admin clients can replace config at POST /load, edit /config/ or stop with POST /stop.
- admin-isolation (REASONED; docs-rolling): Host/Origin checks are not process isolation; local untrusted workloads require a permissioned Unix socket.
- docker-admin (REASONED; tags, images, dist, admin): The official 2.11.4 Alpine, Windows Server Core 2022/2025, and Nano Server 2022/2025 runtime tags map to fba28535 Dockerfiles that EXPOSE 2019 and run the default Caddyfile without admin; absent overrides, the endpoint stays namespace-local.
- admin-override (REASONED; admin, dist, docs-rolling): A mounted admin setting or CADDY_ADMIN changes the address; do not set 0.0.0.0:2019 to make publication work.
- namespace (REASONED; images, dist, admin, docker-network, docs-rolling): The shipped admin default is localhost:2019. On Docker Engine on Linux, bridge networking keeps loopback container-local; host or container networking shares a namespace, so treat its processes as potential admin clients.
- admin-socket (REASONED; docs-rolling): admin unix//run/caddy/admin.sock uses owner-only mode 0200 by default; append &#124;0600 to set it explicitly.
- remote-admin-perms (REASONED; admin, admin-prev): On Caddy's remote admin endpoint, v2.11.9 allows a request if any permission in any access_control entry listing the key matches it; an entry with no permissions grants everything. v2.11.4 used only the first entry listing the key and required all its permissions to match, so a carried-forward config can grant more on upgrade. Give each key one entry with one permission setting paths and methods.
- remote-admin-canonical (REASONED; admin, admin-prev): On Caddy's remote admin endpoint, v2.11.9 rejects a permission paths value that is not canonical, with a "path ... is not canonical" error; v2.11.4 had no such check, so re-check permission paths before upgrading.
- remote-admin-experimental (REASONED; admin): Caddy's remote admin endpoint is off unless enabled, authenticates clients with mutual TLS, and Caddy marks it EXPERIMENTAL and subject to change. Guide advice: prefer the local endpoint unless remote management is required.
- runtime-directory (REASONED; docs-rolling, service, systemd): The dist service at 33ae08ff runs as caddy without RuntimeDirectory; systemd v262 creates /run/caddy for RuntimeDirectory=caddy at service start and owns it as caddy. Restart for the socket switch is guide reasoning.
- reload (REASONED; docs-rolling, service): The dist service at 33ae08ff uses caddy reload --config /etc/caddy/Caddyfile --force; API reload uses the Caddyfile admin address. With admin off, guide reasoning requires systemd restart.
- signal-reload (REASONED; docs-rolling): A manual run without --resume may reload startup config via SIGUSR1; API changes or reload with a different file/adapter disable signal reloads.
- on-demand (REASONED; docs-rolling): Do not enable unrestricted on_demand TLS without an ask endpoint or host allowlist; this guide does not enable it.
- verify-config (REASONED; docs-rolling): Guide advice: validate /etc/caddy/Caddyfile. No validation outcome is recorded.
- verify-redirect (REASONED; docs-rolling): HTTP should redirect to HTTPS.
- verify-auth (REASONED; docs-rolling): With site-wide auth, HTTPS without credentials returns 401.
- verify-scope (REASONED; docs-rolling): The @admin variant must return 401 for /admin and /admin/x, but an app response rather than 401 for a non-admin path.
- verify-size (REASONED; docs-rolling, body-source): Authenticated 1M reaches the app and 11M returns 413; 401/000 void the control. As of v2.11.9, request_body in Caddy's default order refuses a declared oversize length before basic_auth; a backend limit also returns 413.
- verify-backend (REASONED; docs-rolling): Guide advice: read all listeners: app 3000 must be loopback-only even if proxy checks pass.
- verify-admin (REASONED; docs-rolling): TCP admin must bind only loopback; absent 2019 requires confirming admin off or a socket. Check Unix socket existence and owner restrictions separately.
- pqc-kex (REASONED; caddy-gomod, go-tls, docs-rolling, go-releases): Caddy v2.11.9 go.mod declares go 1.26.0, and Go crypto/tls at go1.27.5 includes hybrid ML-KEM key exchanges in the default used when CurvePreferences is empty; Caddy's manual recommends leaving curves alone. Confirm the build toolchain (go1.27.5 and go1.26.12 have security fixes), keep tlsmlkem=0 and tlssecpmlkem=0 unset, and confirm the negotiated group.
- caddy-go-build (REASONED; caddy-release, go-releases): The Caddy v2.11.9 file published for Linux on amd64 holds the text go1.27.3, so it lacks the security fixes of Go 1.27.4 and 1.27.5 in net/http, encoding/json, mime and mime/multipart. Guide advice: read the Go release with go version, then build Caddy with Go 1.27.5 or later, or take the next release once it shows go1.27.5 or later. The file was searched, not run.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "1ccb4198c78135afca2841cd00b1ac99244e71a78587286fe868770482e22704",
  "components": {
    "admin": {
      "name": "Caddy admin source",
      "basis": "v2.11.9",
      "sources": {
        "s0aae83b9b68f": "https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L1477",
        "s17a528119e04": "https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L174-L193",
        "s5972de88e037": "https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L559-L570",
        "sabfb2d5a0b65": "https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L60-L69",
        "sd22c92915883": "https://github.com/caddyserver/caddy/blob/v2.11.9/admin.go#L678-L758"
      }
    },
    "admin-prev": {
      "name": "Caddy prior-release admin source",
      "basis": "v2.11.4",
      "sources": {
        "s70916972291e": "https://github.com/caddyserver/caddy/blob/v2.11.4/admin.go#L545-L557",
        "sab913697fac4": "https://github.com/caddyserver/caddy/blob/v2.11.4/admin.go#L664-L723"
      }
    },
    "images": {
      "name": "Caddy Docker source",
      "basis": "fba2853501d36e8a72f946ac8cb7ff64d07e48f2",
      "sources": {
        "s0f0994ef9fac": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L17",
        "s2dce0bbf3a70": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L59-L63",
        "sd2c1b05a8088": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2022/Dockerfile#L27-L32",
        "sf3e9c2d4e0cd": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2022/Dockerfile#L8",
        "sc5dd3f9746fe": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2025/Dockerfile#L27-L32",
        "s6c800a156eac": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows-nanoserver/ltsc2025/Dockerfile#L8",
        "sc5c82704d33f": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2022/Dockerfile#L10",
        "sc1cb0e1fb9eb": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2022/Dockerfile#L42-L47",
        "s11528dfcc516": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2025/Dockerfile#L10",
        "s70b76475a281": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/windows/ltsc2025/Dockerfile#L42-L47"
      }
    },
    "dist": {
      "name": "Default Caddyfile source",
      "basis": "33ae08ff08d168572df2956ed14fbc4949880d94",
      "sources": {
        "s433758a90af0": "https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/config/Caddyfile"
      }
    },
    "docs-rolling": {
      "name": "Caddy documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s434e7b7d7f63": "https://caddyserver.com/docs/automatic-https",
        "s3923477355fb": "https://caddyserver.com/docs/api",
        "sdbcd496895d6": "https://caddyserver.com/docs/caddyfile/options",
        "s31af5ed45a20": "https://caddyserver.com/docs/caddyfile/directives/request_body",
        "sec59a61934c5": "https://caddyserver.com/docs/caddyfile/directives",
        "sbc2bd9599bd1": "https://caddyserver.com/docs/caddyfile/directives/basic_auth",
        "s2e47c3139bd2": "https://caddyserver.com/docs/caddyfile/directives/tls",
        "s3865a73ccda3": "https://caddyserver.com/docs/caddyfile/directives/reverse_proxy",
        "s82efc39a8130": "https://caddyserver.com/docs/conventions",
        "s5a6da5adf385": "https://caddyserver.com/docs/caddyfile/directives/header",
        "s8df93f3e3d4c": "https://caddyserver.com/docs/caddyfile/directives/forward_auth",
        "sf12ad47e81b5": "https://caddyserver.com/docs/command-line#signals",
        "s38b1b78ce980": "https://caddyserver.com/docs/caddyfile/matchers"
      }
    },
    "service": {
      "name": "caddyserver/dist service unit",
      "basis": "33ae08ff08d168572df2956ed14fbc4949880d94",
      "sources": {
        "se70d276b03a1": "https://github.com/caddyserver/dist/blob/33ae08ff08d168572df2956ed14fbc4949880d94/init/caddy.service#L22-L32"
      }
    },
    "ratelimit-source": {
      "name": "caddy-ratelimit source",
      "basis": "5625512f24f6f59d6f64fb3aafe5eecff0b286db",
      "sources": {
        "s093420cd3d2f": "https://raw.githubusercontent.com/mholt/caddy-ratelimit/5625512f24f6f59d6f64fb3aafe5eecff0b286db/README.md"
      }
    },
    "tags": {
      "name": "Official image tag map",
      "basis": "d82ca5102fa6735be29d5e1fc6ce03af77eb091e",
      "sources": {
        "sdc8aca42f5e2": "https://github.com/docker-library/official-images/blob/d82ca5102fa6735be29d5e1fc6ce03af77eb091e/library/caddy#L7-L65"
      }
    },
    "docker-network": {
      "name": "Docker networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "se1437c0f19fb": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/_index.md#L286",
        "sfce645f8b46e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/drivers/host.md#L11-L13",
        "sfd29f33e4108": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/_index.md#L302-L325"
      }
    },
    "systemd": {
      "name": "systemd manual",
      "basis": "v262",
      "sources": {
        "see108b0e0bba": "https://github.com/systemd/systemd/blob/v262/man/systemd.exec.xml#L1558-L1660"
      }
    },
    "cloudflare": {
      "name": "Cloudflare docs",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s6f6104362214": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85",
        "s81e5dd28d3e5": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json.mdx#L15-L17",
        "sa7c8d635bfd5": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L196-L215"
      }
    },
    "letsencrypt-notice": {
      "name": "Let's Encrypt expiration-email notice",
      "basis": "2025",
      "sources": {
        "sc33d2e1f6703": "https://letsencrypt.org/2025/01/22/ending-expiration-emails"
      }
    },
    "forwardauth-source": {
      "name": "Caddy forward_auth source",
      "basis": "v2.5.1",
      "sources": {
        "s7d10e70ae1d1": "https://github.com/caddyserver/caddy/blob/v2.5.1/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L31",
        "s0f1101e4e257": "https://github.com/caddyserver/caddy/releases/tag/v2.5.1"
      }
    },
    "body-source": {
      "name": "Caddy request_body source",
      "basis": "v2.11.9",
      "sources": {
        "s882f76600b84": "https://github.com/caddyserver/caddy/blob/v2.11.9/caddyconfig/httpcaddyfile/directives.go#L47-L100",
        "se7ec385c0fb5": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/requestbody/requestbody.go#L71-L76"
      }
    },
    "caddy-gomod": {
      "name": "Caddy go.mod",
      "basis": "v2.11.9",
      "sources": {
        "s46eaca457530": "https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L3"
      }
    },
    "go-tls": {
      "name": "Go crypto/tls source",
      "basis": "go1.27.5",
      "sources": {
        "s7772f561ce7c": "https://github.com/golang/go/blob/go1.27.5/src/crypto/tls/common.go#L807-L828"
      }
    },
    "go-releases": {
      "name": "Go release history",
      "basis": "go1.27.5",
      "sources": {
        "sb0a0ff88156d": "https://go.dev/doc/devel/release"
      }
    },
    "caddy-release": {
      "name": "Caddy release file for Linux on amd64",
      "basis": "v2.11.9",
      "sources": {
        "s4a0d973a9202": "https://github.com/caddyserver/caddy/releases/tag/v2.11.9"
      }
    }
  },
  "claims": {
    "auto-https": {"text": "Caddy 2 obtains and renews public certificates and redirects HTTP to HTTPS; DNS must point here and the example requires public 80/443.", "components": ["docs-rolling"], "sources": ["docs-rolling:s434e7b7d7f63"], "status": "REASONED"},
    "issuers": {"text": "Public certificates come from Let's Encrypt or ZeroSSL and renew automatically.", "components": ["docs-rolling"], "sources": ["docs-rolling:s434e7b7d7f63"], "status": "REASONED"},
    "renewal-monitoring": {"text": "Set the ACME email contact but monitor renewal yourself: Let's Encrypt stopped expiration emails.", "components": ["docs-rolling", "letsencrypt-notice"], "sources": ["docs-rolling:sdbcd496895d6", "letsencrypt-notice:sc33d2e1f6703"], "status": "REASONED"},
    "backend": {"text": "reverse_proxy sends traffic to 127.0.0.1:3000. Guide advice: keep the app private to prevent TLS/auth bypass.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3865a73ccda3"], "status": "REASONED"},
    "hsts": {"text": "Caddy sends no HSTS automatically. Guide advice: add it only after HTTPS works across every included subdomain.", "components": ["docs-rolling"], "sources": ["docs-rolling:s5a6da5adf385", "docs-rolling:s434e7b7d7f63"], "status": "REASONED"},
    "forwarded": {"text": "Caddy ignores untrusted client X-Forwarded-* by default; configure trusted_proxies behind a trusted CDN/proxy.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3865a73ccda3"], "status": "REASONED"},
    "internal-tls": {"text": "tls internal uses a local CA; clients must trust its root, with caddy trust for the local host. tls also accepts explicit cert/key files.", "components": ["docs-rolling"], "sources": ["docs-rolling:s2e47c3139bd2", "docs-rolling:s434e7b7d7f63"], "status": "REASONED"},
    "basic": {"text": "basic_auth uses hashed passwords from caddy hash-password; it was named basicauth before v2.8.0 and remains single-factor.", "components": ["docs-rolling"], "sources": ["docs-rolling:sbc2bd9599bd1"], "status": "REASONED"},
    "path-auth": {"text": "Guide advice: protect /admin and /admin/* together. Path matches are exact and multiple paths are OR'ed.", "components": ["docs-rolling"], "sources": ["docs-rolling:s38b1b78ce980", "docs-rolling:sbc2bd9599bd1"], "status": "REASONED"},
    "mfa": {"text": "forward_auth (Caddy 2.5.1+) can delegate human authentication to Authelia; Cloudflare Access is a proposed layer that enforces MFA when its governing Access setting (policy over application over organization) requires it.", "components": ["docs-rolling", "cloudflare", "forwardauth-source"], "sources": ["docs-rolling:s8df93f3e3d4c", "cloudflare:s6f6104362214", "forwardauth-source:s7d10e70ae1d1", "forwardauth-source:s0f1101e4e257"], "status": "REASONED"},
    "access-origin": {"text": "Cloudflare Access can require MFA when configured; the guide reasons that direct origin ingress can bypass Access, so restrict it; validate the Access JWT at the origin, which a tunnel's `access` setting has `cloudflared` do. Caddy still answers directly on 443.", "components": ["docs-rolling", "cloudflare"], "sources": ["docs-rolling:s3865a73ccda3", "cloudflare:s6f6104362214", "cloudflare:s81e5dd28d3e5", "cloudflare:sa7c8d635bfd5"], "status": "REASONED"},
    "body-limit": {"text": "Guide advice: add request_body max_size 10MB inside the existing authenticated site. Replacing the site without basic_auth makes it public.", "components": ["docs-rolling"], "sources": ["docs-rolling:s31af5ed45a20", "docs-rolling:sbc2bd9599bd1"], "status": "REASONED"},
    "rate-limit": {"text": "The standard build has no rate_limit directive. Guide advice: use a compiled community caddy-ratelimit module or an upstream layer.", "components": ["docs-rolling", "ratelimit-source"], "sources": ["docs-rolling:sec59a61934c5", "ratelimit-source:s093420cd3d2f"], "status": "REASONED"},
    "admin-bind": {"text": "The admin API defaults to localhost:2019 as of v2.11.9; never publish it or reverse-proxy to it.", "components": ["admin", "docs-rolling"], "sources": ["admin:s0aae83b9b68f", "admin:sabfb2d5a0b65", "docs-rolling:s3923477355fb"], "status": "REASONED"},
    "admin-authority": {"text": "Reachable unauthenticated admin clients can replace config at POST /load, edit /config/ or stop with POST /stop.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3923477355fb"], "status": "REASONED"},
    "admin-isolation": {"text": "Host/Origin checks are not process isolation; local untrusted workloads require a permissioned Unix socket.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3923477355fb", "docs-rolling:sdbcd496895d6"], "status": "REASONED"},
    "docker-admin": {"text": "The official 2.11.4 Alpine, Windows Server Core 2022/2025, and Nano Server 2022/2025 runtime tags map to fba28535 Dockerfiles that EXPOSE 2019 and run the default Caddyfile without admin; absent overrides, the endpoint stays namespace-local.", "components": ["tags", "images", "dist", "admin"], "sources": ["tags:sdc8aca42f5e2", "images:s0f0994ef9fac", "images:s2dce0bbf3a70", "images:sd2c1b05a8088", "images:sf3e9c2d4e0cd", "images:s6c800a156eac", "images:sc5c82704d33f", "images:sc1cb0e1fb9eb", "images:s11528dfcc516", "images:s70b76475a281", "dist:s433758a90af0", "admin:s0aae83b9b68f", "admin:sabfb2d5a0b65", "images:sc5dd3f9746fe"], "status": "REASONED"},
    "admin-override": {"text": "A mounted admin setting or CADDY_ADMIN changes the address; do not set 0.0.0.0:2019 to make publication work.", "components": ["admin", "dist", "docs-rolling"], "sources": ["docs-rolling:sdbcd496895d6", "admin:s0aae83b9b68f", "admin:sabfb2d5a0b65", "dist:s433758a90af0"], "status": "REASONED"},
    "namespace": {"text": "The shipped admin default is localhost:2019. On Docker Engine on Linux, bridge networking keeps loopback container-local; host or container networking shares a namespace, so treat its processes as potential admin clients.", "components": ["images", "dist", "admin", "docker-network", "docs-rolling"], "sources": ["docs-rolling:s3923477355fb", "images:s0f0994ef9fac", "images:s2dce0bbf3a70", "images:sd2c1b05a8088", "images:sf3e9c2d4e0cd", "images:sc5dd3f9746fe", "images:s6c800a156eac", "images:sc5c82704d33f", "images:sc1cb0e1fb9eb", "images:s11528dfcc516", "images:s70b76475a281", "dist:s433758a90af0", "admin:s0aae83b9b68f", "docker-network:se1437c0f19fb", "docker-network:sfce645f8b46e", "docker-network:sfd29f33e4108"], "status": "REASONED"},
    "admin-socket": {"text": "admin unix//run/caddy/admin.sock uses owner-only mode 0200 by default; append |0600 to set it explicitly.", "components": ["docs-rolling"], "sources": ["docs-rolling:sdbcd496895d6", "docs-rolling:s82efc39a8130"], "status": "REASONED"},
    "remote-admin-perms": {"text": "On Caddy's remote admin endpoint, v2.11.9 allows a request if any permission in any access_control entry listing the key matches it; an entry with no permissions grants everything. v2.11.4 used only the first entry listing the key and required all its permissions to match, so a carried-forward config can grant more on upgrade. Give each key one entry with one permission setting paths and methods.", "components": ["admin", "admin-prev"], "sources": ["admin:sd22c92915883", "admin-prev:sab913697fac4"], "status": "REASONED"},
    "remote-admin-canonical": {"text": "On Caddy's remote admin endpoint, v2.11.9 rejects a permission paths value that is not canonical, with a \"path ... is not canonical\" error; v2.11.4 had no such check, so re-check permission paths before upgrading.", "components": ["admin", "admin-prev"], "sources": ["admin:s5972de88e037", "admin-prev:s70916972291e"], "status": "REASONED"},
    "remote-admin-experimental": {"text": "Caddy's remote admin endpoint is off unless enabled, authenticates clients with mutual TLS, and Caddy marks it EXPERIMENTAL and subject to change. Guide advice: prefer the local endpoint unless remote management is required.", "components": ["admin"], "sources": ["admin:s17a528119e04"], "status": "REASONED"},
    "runtime-directory": {"text": "The dist service at 33ae08ff runs as caddy without RuntimeDirectory; systemd v262 creates /run/caddy for RuntimeDirectory=caddy at service start and owns it as caddy. Restart for the socket switch is guide reasoning.", "components": ["docs-rolling", "service", "systemd"], "sources": ["docs-rolling:sdbcd496895d6", "service:se70d276b03a1", "systemd:see108b0e0bba"], "status": "REASONED"},
    "reload": {"text": "The dist service at 33ae08ff uses caddy reload --config /etc/caddy/Caddyfile --force; API reload uses the Caddyfile admin address. With admin off, guide reasoning requires systemd restart.", "components": ["docs-rolling", "service"], "sources": ["docs-rolling:sdbcd496895d6", "docs-rolling:sf12ad47e81b5", "service:se70d276b03a1"], "status": "REASONED"},
    "signal-reload": {"text": "A manual run without --resume may reload startup config via SIGUSR1; API changes or reload with a different file/adapter disable signal reloads.", "components": ["docs-rolling"], "sources": ["docs-rolling:sf12ad47e81b5"], "status": "REASONED"},
    "on-demand": {"text": "Do not enable unrestricted on_demand TLS without an ask endpoint or host allowlist; this guide does not enable it.", "components": ["docs-rolling"], "sources": ["docs-rolling:s434e7b7d7f63"], "status": "REASONED"},
    "verify-config": {"text": "Guide advice: validate /etc/caddy/Caddyfile. No validation outcome is recorded.", "components": ["docs-rolling"], "sources": ["docs-rolling:sf12ad47e81b5"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "HTTP should redirect to HTTPS.", "components": ["docs-rolling"], "sources": ["docs-rolling:s434e7b7d7f63"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "With site-wide auth, HTTPS without credentials returns 401.", "components": ["docs-rolling"], "sources": ["docs-rolling:sbc2bd9599bd1"], "status": "REASONED", "verify": [1]},
    "verify-scope": {"text": "The @admin variant must return 401 for /admin and /admin/x, but an app response rather than 401 for a non-admin path.", "components": ["docs-rolling"], "sources": ["docs-rolling:s38b1b78ce980", "docs-rolling:sbc2bd9599bd1"], "status": "REASONED", "verify": [1]},
    "verify-size": {"text": "Authenticated 1M reaches the app and 11M returns 413; 401/000 void the control. As of v2.11.9, request_body in Caddy's default order refuses a declared oversize length before basic_auth; a backend limit also returns 413.", "components": ["docs-rolling", "body-source"], "sources": ["docs-rolling:s31af5ed45a20", "docs-rolling:sbc2bd9599bd1", "docs-rolling:sec59a61934c5", "body-source:s882f76600b84", "body-source:se7ec385c0fb5"], "status": "REASONED", "verify": [1]},
    "verify-backend": {"text": "Guide advice: read all listeners: app 3000 must be loopback-only even if proxy checks pass.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3865a73ccda3"], "status": "REASONED", "verify": [1]},
    "verify-admin": {"text": "TCP admin must bind only loopback; absent 2019 requires confirming admin off or a socket. Check Unix socket existence and owner restrictions separately.", "components": ["docs-rolling"], "sources": ["docs-rolling:s3923477355fb", "docs-rolling:sdbcd496895d6", "docs-rolling:s82efc39a8130"], "status": "REASONED", "verify": [1]},
    "pqc-kex": {"text": "Caddy v2.11.9 go.mod declares go 1.26.0, and Go crypto/tls at go1.27.5 includes hybrid ML-KEM key exchanges in the default used when CurvePreferences is empty; Caddy's manual recommends leaving curves alone. Confirm the build toolchain (go1.27.5 and go1.26.12 have security fixes), keep tlsmlkem=0 and tlssecpmlkem=0 unset, and confirm the negotiated group.", "components": ["caddy-gomod", "go-tls", "docs-rolling", "go-releases"], "sources": ["caddy-gomod:s46eaca457530", "go-tls:s7772f561ce7c", "docs-rolling:s2e47c3139bd2", "go-releases:sb0a0ff88156d"], "status": "REASONED"},
    "caddy-go-build": {"text": "The Caddy v2.11.9 file published for Linux on amd64 holds the text go1.27.3, so it lacks the security fixes of Go 1.27.4 and 1.27.5 in net/http, encoding/json, mime and mime/multipart. Guide advice: read the Go release with go version, then build Caddy with Go 1.27.5 or later, or take the next release once it shows go1.27.5 or later. The file was searched, not run.", "components": ["caddy-release", "go-releases"], "sources": ["caddy-release:s4a0d973a9202", "go-releases:sb0a0ff88156d"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
