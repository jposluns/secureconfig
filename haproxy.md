# HAProxy: TLS termination and authentication

HAProxy is a proxy that accepts client connections on a public frontend and forwards them to backend services. This guide helps your AI assistant make sure it is configured securely: terminating TLS and redirecting HTTP, requiring authentication, bounding expensive endpoints, and protecting the stats interface and runtime API.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/haproxy.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against HAProxy 3.5.2, HAProxy branch manual pages 3.5.0, HAProxy http-after-response minimum 2.2+, OpenSSL password command 3.0, OpenSSL group-list documentation openssl-3.5, and Certbot deploy hook documentation v2.3.0; 1 further source is pinned to a commit and 1 carries no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 34 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

HAProxy's public frontend, its stats interface, its runtime API, and any directly reachable backend are separate exposure surfaces; protect and verify each one you enable. These examples target HAProxy 3.5.2 (23 December 2026). If you run 3.5.0 or 3.5.1, update to 3.5.2 or later: both later releases fix major bugs in HTTP/2, QUIC and HTTP header rewriting, and 3.5.1 stops the `replace-*` actions from producing line breaks inside a header ([change log](https://www.haproxy.org/download/3.5/src/CHANGELOG)). Newest is not the same as safe, and 3.5 is a young branch. For long-term support, the conservative choice is HAProxy `3.4` LTS (`3.4.9` as of December 2026). Check vendor advisories for the exact version you deploy.

Get a certificate first ([free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md)). This example combines the certificate chain and its matching private key in one PEM file (HAProxy also supports separately loaded keys):

```bash
sudo mkdir -p /etc/haproxy/certs && sudo chmod 700 /etc/haproxy/certs
# Write the combined PEM to a root-only temp file (umask 077 keeps it mode 600), then rename it into place,
# so the private key is never briefly world-readable and a failure leaves nothing half-written.
sudo bash -c 'umask 077
  command -v mktemp > /dev/null || { echo "mktemp is not on PATH; nothing written"; exit 2; }
  command -v cat > /dev/null || { echo "cat is not on PATH; nothing written"; exit 2; }
  test -r /etc/letsencrypt/live/example.com/fullchain.pem || { echo "fullchain.pem is not readable; nothing written"; exit 2; }
  test -r /etc/letsencrypt/live/example.com/privkey.pem || { echo "privkey.pem is not readable; nothing written"; exit 2; }
  tmp=$(mktemp /etc/haproxy/certs/.pem.XXXXXX) || exit 3
  cat /etc/letsencrypt/live/example.com/fullchain.pem \
      /etc/letsencrypt/live/example.com/privkey.pem > "$tmp" || { rm -f "$tmp"; exit 3; }
  mv "$tmp" /etc/haproxy/certs/example.com.pem'
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status only inside `sudo bash -c`: with 2 when `mktemp` or `cat` is not on the PATH that `sudo` gives it or `test -r`, run as root, finds either certificate file unreadable, and with 3 when `mktemp` fails or `cat` or the write to the temporary file fails. Otherwise it ends with the status of its last command, `sudo bash -c`, whose status is that of `mv` when `sudo` runs it. A file that passes `test -r` but then fails to read still exits 3, as rule 6 gives a failed operation after its checks passed.

With Certbot v2.3.0, run the concatenation and reload HAProxy after a successful renewal using `certbot renew --deploy-hook /path/to/deploy-hook-script` or an executable in `/etc/letsencrypt/renewal-hooks/deploy` (assuming the `/etc/letsencrypt` configuration directory, on `certbot renew`).

## 1. Terminate TLS and redirect HTTP

```haproxy
global
    ssl-default-bind-options ssl-min-ver TLSv1.2
    # Preserve the package's service hardening; for a root-started deployment, drop privileges and set an
    # explicit chroot (provision the account and an empty, root-owned, non-writable /var/lib/haproxy, or use chroot auto).
    user haproxy
    group haproxy
    chroot /var/lib/haproxy
    stats socket /run/haproxy/admin.sock user root group root mode 600 level admin

defaults
    mode http
    timeout connect 5s
    timeout client  30s
    timeout server  30s
    timeout http-request 10s

frontend web
    bind :80
    bind :443 ssl crt /etc/haproxy/certs/example.com.pem
    http-request redirect scheme https code 301 unless { ssl_fc }
    http-after-response set-header Strict-Transport-Security "max-age=31536000" if { ssl_fc }
    default_backend app

backend app
    server app1 127.0.0.1:3000 check
```

`ssl-min-ver` defaults to `TLSv1.2` in HAProxy 3.5.2; setting it explicitly in `global` keeps that floor visible. With sufficient privileges and `set-dumpable` unset, HAProxy 3.5.2 automatically applies `chroot opportunistic` when no `chroot` directive is set, which only warns if jailing fails as root; set an explicit `chroot /var/lib/haproxy` (empty, root-owned and non-writable) or `chroot auto` (an anonymous empty read-only directory) so a failed jail does not degrade to a warning. For explicit cipher lists, `ssl-default-bind-ciphers` configures TLS 1.2 and `ssl-default-bind-ciphersuites` configures TLS 1.3; the [Mozilla SSL Configuration Generator](https://ssl-config.mozilla.org/) is a policy source, not the authority for HAProxy syntax. `http-after-response` (HAProxy 2.2+) sets the HSTS header on HAProxy's own generated responses, such as the 401 and 413 below, which `http-response` would miss; add `includeSubDomains` only once every affected subdomain is served over HTTPS. The backend here is plaintext on loopback; for a remote backend, require and verify its certificate, for example `server app1 app.internal:443 ssl verify required ca-file /etc/ssl/certs/internal-ca.crt verifyhost app.internal check`.

For post-quantum TLS, hybrid key exchange is recommended, not required: pure ML-KEM key exchange is an approved option, not a defect, and classical-only key exchange is the exposed state. On builds with OpenSSL support, `curves` on a `bind` or `server` line takes a colon-delimited curve list, global `ssl-default-bind-curves` sets the default for binds, and global `ssl-default-server-curves` sets the default for servers. The 3.5.2 manual states no default for any of them; it gives `prime256v1` as the default named curve for the `bind` keyword `ecdhe`, which is ignored when `curves` is set, so on a build that accepts an ML-KEM group, set the curve list explicitly; a build that accepts none negotiates only classical groups, which is the exposed state, and the fix is a TLS library and HAProxy build that accept one. To try hybrid key exchange on a supporting build, add `ssl-default-bind-curves X25519MLKEM768:P-384:X25519` (not run) under `global` in `/etc/haproxy/haproxy.cfg` on a test deployment. The OpenSSL 3.5 group-list documentation says a name prefixed with `?` is ignored if its implementation is missing, while an unknown name without the prefix fails to parse the list, so leave `X25519MLKEM768` unprefixed in this test. Append `:P-256` only for an old client that offers nothing else; [post-quantum.md](post-quantum.md) says until when. Check the configuration with `haproxy -c -f /etc/haproxy/haproxy.cfg` before reloading; to undo, remove the line and reload. Use [the negotiated TLS group check](post-quantum.md#10-verify-reasoned-each-check-follows-the-cited-sources-and-nobody-has-observed-these-checks-in-their-shipped-form) against the frontend with a client that supports the intended group. For that connection, hybrid or pure ML-KEM is fixed, a named classical group is exposed, and a failed handshake or an absent or unrecognized group is unverified. The example permits classical fallback, so record the result for each client profile you test. Any TLS connection from HAProxy to a `server` stays unverified until its own negotiated group is checked separately. Avoid classical-only group lists.

Certificate chain: if browsers use this frontend and its certificate does not come from Let's Encrypt, check now, and before 23 February 2027, that no CA certificate in its chain has a P-256 key: [who must act, and the check](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027).

## 2. Require authentication

Application-level login is preferable ([authentication.md](authentication.md)). At the proxy, define a userlist with a crypt(3)-hashed password and demand it:

```bash
openssl passwd -6        # prompts, outputs a $6$ SHA-512 crypt hash
```

```haproxy
userlist admins
    user admin password $6$REPLACE_WITH_HASH

backend app
    http-request auth realm Restricted unless { http_auth(admins) }
    server app1 127.0.0.1:3000 check
```

`openssl passwd -6` prompts for the password. The prompt keeps the password out of the command text, shell history and shell tracing; the account owner and root can still read it in the `openssl` process while it runs. Hashed `password` entries rely on the system's crypt(3); `$6$` works on glibc-based Linux. Avoid `insecure-password`, which stores the password in cleartext in the configuration file. For machine-to-machine access, client certificates are stronger: add `verify required ca-file /etc/ssl/certs/internal-ca.crt` to the `bind :443` line.

Basic authentication here is single-factor. For human-facing sites, add MFA with an [Authelia](https://www.authelia.com/) portal (HAProxy is supported through Authelia's Lua module) or by fronting the site with Cloudflare Access and requiring MFA in its governing Access setting (policy over application over organization); options in [mfa.md](mfa.md).

## 3. Bound the expensive endpoints

The timeouts in section 1 are half of this. Add a concurrency cap with `maxconn`, which in `global` is
the maximum per-process concurrent connections and in a frontend caps that frontend.

HAProxy has **no single request-body-size directive**. The rule below uses the `req.body_size` fetch,
which the manual defines as the *advertised* length of the body, so for a request carrying
`Content-Length` it reads that value and can reject without waiting for the request body. Two limits are worth knowing.
It needs no request buffering; do not add `option http-buffer-request` for it, because the manual says
that option waits until either the whole body is received or the request buffer is full, which buffers
the upload you are trying to refuse. And for a chunked request, which advertises no length, the manual
says the fetch returns the size of the available data instead, which without buffering is only what has
arrived so far, so this rule does not meaningfully bound a chunked upload. Enforce the real limit at the
application and treat this as a front-door guard against the common case.

```haproxy
# add to the existing global section
maxconn 4096

# add to `frontend web` from section 1. Do not paste a new frontend: that one
# carries bind, the HTTPS redirect, the HSTS header and default_backend.
maxconn 2000
http-request deny deny_status 413 if { req.body_size gt 10485760 }
```

Limit each client's request rate as well. A stick table in `frontend web` counts requests per source address, and a client over the limit gets `429 Too Many Requests`:

```haproxy
# add to `frontend web` from section 1, after the lines above (type ipv6 tracks IPv4 and IPv6 clients; type ipv4 tracks IPv4 only; avoid type ip)
stick-table type ipv6 size 100k expire 30s store http_req_rate(10s)
http-request track-sc0 src
http-request deny deny_status 429 if { sc_http_req_rate(0) gt 100 }
```

Section 11.1 of the 3.5.2 manual says `type ipv4` stores only IPv4 addresses and `type ip` (an alias for `ipv4` in 3.2+ that will mean `ipv6` in a future version) should be avoided in favor of `ipv4` or `ipv6`; `src` on a `type ipv6` table maps IPv4 addresses to their IPv6 equivalent, so this one table covers both. The rate counts every started request, valid or not, so requests the backend later refuses with 401 count too; 100 requests per 10 seconds is an example threshold to tune to your traffic. `expire` drops an entry 30 seconds after it was last refreshed by `track-sc0`. `src` is the TCP-level source address, not the address of a client behind a proxy: behind a CDN or another proxy, every client arrives from that proxy's address and shares one entry. There, `http-request set-src` placed before `track-sc0` can take the client address from the header your proxy sets; as this guide's assessment, apply it only to connections that come from that proxy, because any other client can send the same header and choose its own key.

## 4. The management plane: stats and the runtime API

The stats page and the runtime API are separate from proxied traffic and easy to leave open. Inventory both in every loaded configuration, and leave each disabled unless needed.

The stats page is disabled unless a configuration enables it (in a `frontend`, `listen`, `backend`, or `defaults`), and enabling it authenticates nothing on its own: an unauthenticated page leaks operational detail, and `stats admin` additionally lets a caller enable or disable individual servers. The 3.5.2 manual warns that `stats admin` POST requests are prone to CSRF: HAProxy's own check of `Origin` against `Host`, using `Referer` only when `Origin` is absent, is only partial protection. Inventory every loaded configuration, omit `stats admin` from a monitoring page, keep any admin page off public interfaces with restricted access, and reuse the hashed userlist rather than a cleartext `stats auth`:

```haproxy
listen monitoring
    bind 127.0.0.1:8404 ssl crt /etc/haproxy/certs/example.com.pem
    mode http
    stats enable
    stats uri /stats
    stats http-request auth unless { http_auth(admins) }
```

The runtime API (the `stats socket` added to `global` above) is not enabled by default, and its default command level is `operator`; `level admin` grants authority, not authentication. Keep it a root-owned local Unix socket at mode `600` and never expose it as an unauthenticated TCP socket, because HTTP stats authentication does not protect it.

## 5. Verify

```bash
# REASONED: configuration and exposed/fixed checks follow the cited HAProxy documentation;
# no HAProxy runtime is available in the authoring environment.
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 3 (inconclusive) outranks 2 (a part refused its input), which outranks 0; no answer here is classified
  # A failed haproxy -c records 3, not 2: the configuration test is the check the verify-config claim names, not a guard on your setup.
  if { command -v sudo && command -v haproxy && command -v systemctl; } >/dev/null; then
    sudo haproxy -c -f /etc/haproxy/haproxy.cfg && sudo systemctl reload haproxy
    case "$?" in 0) ;; *) echo "haproxy -c or reload exit $?: the requests below may test the configuration HAProxy was already running; inconclusive"; set -- 3 ;; esac
  else
    echo "sudo, haproxy and systemctl must all be installed here; not testing or reloading the configuration"; set -- 2
  fi
  # A missing sudo, haproxy or systemctl records 2 and skips the configuration test and reload. Where sudoers sets
  # secure_path, sudo looks haproxy and systemctl up in that path instead of your PATH, so the command -v check can
  # refuse although sudo would find them, or pass and then end with status 3 when sudo cannot run them, per the
  # guide's cited sudo sudoers manual, secure_path entry. REASONED, not demonstrated here: no HAProxy runtime in the
  # authoring environment, so the exposed-vs-fixed responses were not checked. The current form is covered by the
  # project's gate suite's bash -n and ShellCheck 0.11.0 passes over every block, and by stub runs on 2026-12-25
  # with Bash 5.3.9, stubbed tools, a pty for the password and no network: expected answers, failing commands,
  # missing tools and each refusal; no HAProxy answered them. A missing ss records 2 only when nothing else was
  # recorded, and an ss that runs and fails records 3. A transport, TLS, or DNS error is inconclusive, never a pass.
  (
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    set +x +a +e                                  # never trace or export the credential read below
    { unset -n pw && unset -v pw; } 2>/dev/null ||
      { echo 'a readonly pw is set in this shell; not probing'; exit 2; }
    { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HOST'
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not probing'; exit 2; }
    shift
    [ "$#" -eq 1 ] || { echo 'the set -- line needs exactly 1 value; not probing'; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in ''|*REPLACE_WITH_*) echo 'substitute the host; not probing'; exit 2 ;; esac
    IFS= read -r -s -p 'admin password: ' pw < /dev/tty || { echo; echo 'password input failed; not probing'; exit 3; }; echo
    case "$pw" in ''|*[[:cntrl:]]*) echo 'supply the admin password; not probing'; exit 2 ;; esac
    pw=${pw//\\/\\\\}; pw=${pw//\"/\\\"}   # escape \ and " so curl --config parsing keeps the exact password
    set -- "$1" 0                         # the 2nd value is this part's status so far, ranked as above
    # 1) HTTP must redirect to HTTPS.
    curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 -D - -o /dev/null -w 'redirect http=%{http_code}\n' "http://$1/"   # expect 301 + https Location
    case "$?" in 0) ;; *) echo "curl exit $?: the redirect request failed; inconclusive"; set -- "$1" 3 ;; esac
    # 2) Auth triple against ONE protected resource. No creds and wrong creds must be 401; valid creds the app's
    #    expected success. The password reaches curl through stdin config (curl --config -), never argv.
    #    The hidden prompt keeps it out of shell history and set +x keeps it out of set -x tracing. Stdin
    #    closes the argv channel only: the account owner and root can still read it in the subshell and curl.
    curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 -o /dev/null -w 'no-creds http=%{http_code}\n' "https://$1/"
    case "$?" in 0) ;; *) echo "curl exit $?: the request without credentials failed; inconclusive"; set -- "$1" 3 ;; esac
    printf 'user = "admin:%s"\n' 'definitely-wrong' | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 --config - -o /dev/null -w 'bad-creds http=%{http_code}\n' "https://$1/"
    case "$?" in 0) ;; *) echo "curl exit $?: the request with wrong credentials failed; inconclusive"; set -- "$1" 3 ;; esac
    printf 'user = "admin:%s"\n' "$pw"              | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 --config - -o /dev/null -w 'valid http=%{http_code}\n' "https://$1/"
    case "$?" in 0) ;; *) echo "curl exit $?: the request with valid credentials failed; inconclusive"; set -- "$1" 3 ;; esac
    # 3) Body-size guard, BOTH cases with valid creds so a 401 cannot masquerade as the result. Payloads live in
    #    a private temp dir removed at the end of this part.
    set -- "$1" "$2" "$(if mktemp -d; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3%%$'\n'*}" "${3##*$'\n'}"   # this part's status, the temp dir, then mktemp's exit status
    if [ "$4" != 0 ]; then
      echo 'no tempdir; not probing'; set -- "$1" 3
    else
      if head -c 1M /dev/zero > "$3/under.bin" && head -c 11M /dev/zero > "$3/over.bin"; then
        printf 'user = "admin:%s"\n' "$pw" | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 --config - --data-binary @"$3/under.bin" \
          -o /dev/null -w 'under http=%{http_code}\n' "https://$1/"
        case "$?" in 0) ;; *) echo "curl exit $?: the under request failed; inconclusive"; set -- "$1" 3 "$3" "$4" ;; esac
        printf 'user = "admin:%s"\n' "$pw" | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 30 --config - --data-binary @"$3/over.bin" \
          -o /dev/null -w 'over http=%{http_code}\n' "https://$1/"
        case "$?" in 0) ;; *) echo "curl exit $?: the over request failed; inconclusive"; set -- "$1" 3 "$3" "$4" ;; esac
      else
        echo 'payload write failed'; set -- "$1" 3 "$3" "$4"
      fi
      rm -rf -- "$3"
      case "$?" in 0) ;; *) echo "rm exit $?: the temp dir $3 could not be removed; inconclusive"; set -- "$1" 3 "$3" "$4" ;; esac
    fi
    # under: the app's success, not 413; over: 413. req.body_size reads the advertised Content-Length, which curl
    # sets here; a chunked upload advertises none and is not covered. A backend can return 413 too, so to
    # attribute the refusal to HAProxy, in an isolated fixture remove ONLY the http-request deny line and
    # confirm the over upload then reaches the app.
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 2:0) set -- 2 ;; 2:*) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  if command -v ss >/dev/null; then     # no other part needs ss, so a missing ss records 2 only when nothing else was recorded
    ss -tlnp   # inventory: the backend (3000) must be 127.0.0.1 only, never 0.0.0.0 - the checks above pass while
               # the backend also answers directly on 3000, bypassing HAProxy's TLS and auth. Confirm the runtime
               # socket is a root-owned mode-600 Unix socket (ls -l /run/haproxy/admin.sock), not a TCP listener.
    case "$?" in 0) ;; *) echo "ss -tlnp exit $?; inconclusive"; set -- 3 ;; esac
  else
    echo "ss is not installed here; not listing sockets"; case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; no answer in this block is classified: judge the redirect headers, the no-creds, bad-creds, valid, under and over codes and the listener table yourself against the comments above"
  exit "$1"
)
```

REASONED: following block; management-surface comparisons follow the cited HAProxy stats, runtime API and TLS documentation, with no HAProxy runtime or certificate fixtures available. Bash 5.3.9(1)-release passed bash -n on an earlier form, when the stats, client-certificate and runtime-socket checks shared one block, and extracted guards with local printf markers rejected empty, placeholder and missing host setup but admitted both proxy.internal and bad host, so hostname syntax is not validated. In that earlier form the certificate/key guards skipped placeholders, empty and nonexistent paths with exit 0 and reached the marker for readable plain-text files, proving neither certificate validity nor a successful TLS check; they now refuse with status 2. No network command ran. The current forms of the three blocks below are covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes over every block, and by stub runs on 2026-12-25 with Bash 5.3.9, stubbed tools, a pty for the hidden prompt and no network: expected answers, findings, failing commands, missing tools and each refusal message. On 2026-10-31, run against a local mode-000 Unix socket with no network, a real socat 1.8.1.1 printed its denial as `socat[pid] E GOPEN: ...: Permission denied`, or as `E stat(...): Permission denied` when the socket's directory was not searchable, so the runtime-socket block reads only socat's own error line with a permission denial as the `nobody` denial. Each of them exits 2 when a guard refuses, 1 for a finding, 3 when a command it attempts or its positive control fails or an answer is neither the pass nor the finding, and otherwise 0, and its last line names what it leaves for you to judge. The runtime-socket block's check for a missing sudo or socat skips only the two socat parts and records 2, so the ls -l part still runs and its failure still ends that block with 3. Where sudoers sets `secure_path`, sudo looks `socat` up in that path instead of your PATH, so the runtime-socket block's `command -v socat` check can refuse although sudo would find `socat`, or pass and then end with status 3 when sudo cannot run it, per the guide's cited sudo sudoers manual, secure_path entry. Verify each management surface you enabled, REASONED from the cited HAProxy documentation: the stats listener, the runtime
socket and, where `verify required` is set, client certificates. Run only the blocks for the surfaces you
enabled. The step for an enabled stats listener,
REASONED from the cited HAProxy documentation, is to verify that listener with an unauthenticated request
(refused) and a valid-credential request (returns the statistics) against that listener specifically.
The step for an enabled runtime socket, REASONED from the cited HAProxy
documentation, is to verify that socket by its ownership and mode and an unauthorized local identity
(permission denied), since `show cli level` reporting `admin` is the authorized level, not proof of access
control. The client certificate step, REASONED from the cited HAProxy documentation, is to verify, where
`verify required` is set, client certificates (no certificate and an untrusted one rejected at TLS, a
trusted one admitted with `--cert`/`--key`, server verification kept on).
In this block and the one above, paste the password alone at the hidden prompt: a multi-line paste leaves
every line after the first for your shell to run.

```bash
(                                       # a subshell, so the exits below end only the subshell
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  { unset -n sp && unset -v sp; } 2>/dev/null ||
    { echo 'a readonly sp is set in this shell; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not probing'; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo 'the set -- line needs exactly 1 value; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in ''|*REPLACE_WITH_*) echo 'substitute the host; not probing'; exit 2 ;; esac
  # The stats password reaches curl through stdin config (curl --config -), never argv. The hidden prompt
  # keeps it out of shell history and set +x keeps it out of set -x tracing. Stdin closes the argv channel
  # only: the account owner and root can still read it in the subshell and curl.
  IFS= read -r -s -p 'stats admin password: ' sp < /dev/tty || { echo; echo 'stats password input failed; not probing'; exit 3; }; echo
  case "$sp" in ''|*[[:cntrl:]]*) echo 'supply the stats password; not probing'; exit 2 ;; esac
  sp=${sp//\\/\\\\}; sp=${sp//\"/\\\"}
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  # Stats listener (run on the HAProxy machine; --resolve keeps the certificate hostname while connecting to
  # the loopback bind): no credentials must be refused; valid credentials return the statistics.
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 15 --resolve "$1:8404:127.0.0.1" -o /dev/null -w 'stats no-creds=%{http_code}\n' "https://$1:8404/stats"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"   # curl's exit status, then its stats no-creds= line
  printf '%s\n' "$4"
  case "$3:$4" in
    "0:stats no-creds=401"|"0:stats no-creds=403") ;;
    "0:stats no-creds=2"??) echo "FINDING: the stats listener answered without credentials"; set -- "$1" 1 ;;
    0:*) echo "the request without credentials was neither refused nor answered; inconclusive"; set -- "$1" 3 ;;
    *) echo "curl exit $3: the stats request without credentials failed; inconclusive"; set -- "$1" 3 ;;
  esac
  set -- "$1" "$2" "$(if printf 'user = "admin:%s"\n' "$sp" | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 15 --resolve "$1:8404:127.0.0.1" --config - -o /dev/null -w 'stats auth=%{http_code}\n' "https://$1:8404/stats"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"   # curl's exit status, then its stats auth= line
  printf '%s\n' "$4"
  case "$3:$4" in
    "0:stats auth=200") ;;
    0:*) echo "valid credentials did not return the statistics, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    *) echo "curl exit $3: the stats request with valid credentials failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  echo "block exit $2; the statistics page itself is not read here, so open it with valid credentials and judge it yourself"
  exit "$2"
)
```

```bash
# mTLS, only if `bind ... verify required`: no cert and an untrusted cert must be rejected at TLS; a trusted
# cert must be admitted (it may still return 401 if Basic auth is also configured). The path guards keep a
# local file error from standing in for a server rejection.
(                                       # a subshell, so the exits below end only the subshell
  set +e                                # errexit off here, so a rejected request is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HOST' 'REPLACE_WITH_UNTRUSTED_CRT' 'REPLACE_WITH_UNTRUSTED_KEY' 'REPLACE_WITH_TRUSTED_CRT' 'REPLACE_WITH_TRUSTED_KEY'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not probing'; exit 2; }
  shift
  [ "$#" -eq 5 ] || { echo 'the set -- line needs exactly 5 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in ''|*REPLACE_WITH_*) echo 'substitute the host; not probing'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the untrusted client certificate file, value 2, a local path that must be readable here and that curl reads only as its --cert file
  case "$2" in *REPLACE_WITH_*) echo "substitute the untrusted cert and key; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the untrusted client key file, value 3, a local path that must be readable here and that curl reads only as its --key file
  case "$3" in *REPLACE_WITH_*) echo "substitute the untrusted cert and key; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks both values joined; the untrusted certificate and key files, values 2 and 3, are local paths, waived on their own cases above
  case "$2$3" in *REPLACE_WITH_*) echo "substitute the untrusted cert and key; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the trusted client certificate file, value 4, a local path that must be readable here and that curl reads only as its --cert file
  case "$4" in *REPLACE_WITH_*) echo "substitute the trusted cert and key; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the trusted client key file, value 5, a local path that must be readable here and that curl reads only as its --key file
  case "$5" in *REPLACE_WITH_*) echo "substitute the trusted cert and key; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks both values joined; the trusted certificate and key files, values 4 and 5, are local paths, waived on their own cases above
  case "$4$5" in *REPLACE_WITH_*) echo "substitute the trusted cert and key; not probing"; exit 2 ;; esac
  if [ -r "$2" ] && [ -r "$3" ]; then :; else echo "untrusted cert or key not readable; not probing"; exit 2; fi
  if [ -r "$4" ] && [ -r "$5" ]; then :; else echo "trusted cert or key not readable; not probing"; exit 2; fi
  set -- "$1" "$2" "$3" "$4" "$5" 0     # the 6th value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 15 -o /dev/null -w 'mtls no-cert=%{http_code} exit=%{exitcode}\n' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "${7##*$'\n'}" "${7%%$'\n'*}"   # curl's exit status, then its mtls no-cert= line
  printf '%s\n' "$8"
  case "$7:$8" in
    0:"mtls no-cert="[0123456789][0123456789][0123456789]" "*) echo "FINDING: the request without a client certificate was admitted"; set -- "$1" "$2" "$3" "$4" "$5" 1 ;;   # a code not of three characters from 0123456789 reaches one of the last two arms: inconclusive
    "35:mtls no-cert=000 "*|"56:mtls no-cert=000 "*) ;;   # rejected at TLS with no HTTP status received; reading curl's handshake (35) and receive (56) errors as the server's certificate rejection is reasoned, not sourced
    *:"mtls no-cert=000 "*) echo "curl exit $7 is not a TLS rejection; inconclusive"; set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
    *:"mtls no-cert="[0123456789][0123456789][0123456789]" "*) echo "FINDING: the request without a client certificate received an HTTP status before curl exit $7, so TLS admitted it"; set -- "$1" "$2" "$3" "$4" "$5" 1 ;;
    35:*|56:*) echo "curl exit $7 came with a malformed write-out line, so it cannot be read as a TLS rejection; inconclusive"; set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
    *) echo "curl exit $7 is not a TLS rejection; inconclusive"; set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 15 --cert "$2" --key "$3" \
    -o /dev/null -w 'mtls untrusted=%{http_code} exit=%{exitcode}\n' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "${7##*$'\n'}" "${7%%$'\n'*}"   # curl's exit status, then its mtls untrusted= line
  printf '%s\n' "$8"
  case "$7:$8" in
    0:"mtls untrusted="[0123456789][0123456789][0123456789]" "*) echo "FINDING: the request with the untrusted certificate was admitted"; set -- "$1" "$2" "$3" "$4" "$5" 1 ;;
    "35:mtls untrusted=000 "*|"56:mtls untrusted=000 "*) ;;
    *:"mtls untrusted=000 "*) echo "curl exit $7 is not a TLS rejection; inconclusive"; [ "$6" = 1 ] || set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
    *:"mtls untrusted="[0123456789][0123456789][0123456789]" "*) echo "FINDING: the request with the untrusted certificate received an HTTP status before curl exit $7, so TLS admitted it"; set -- "$1" "$2" "$3" "$4" "$5" 1 ;;
    35:*|56:*) echo "curl exit $7 came with a malformed write-out line, so it cannot be read as a TLS rejection; inconclusive"; [ "$6" = 1 ] || set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
    *) echo "curl exit $7 is not a TLS rejection; inconclusive"; [ "$6" = 1 ] || set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 15 --cert "$4" --key "$5" \
    -o /dev/null -w 'mtls trusted=%{http_code} exit=%{exitcode}\n' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "$6" "${7##*$'\n'}" "${7%%$'\n'*}"   # curl's exit status, then its mtls trusted= line
  printf '%s\n' "$8"
  case "$7:$8" in
    0:"mtls trusted="[0123456789][0123456789][0123456789]" "*) ;;   # any code of three characters from 0123456789 is the admission, a 401 from Basic auth included
    0:*) echo "curl exit 0 came with a malformed write-out line, so the positive control cannot be read; inconclusive"; [ "$6" = 1 ] || set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
    *) echo "curl exit $7: the trusted certificate was not admitted, so the positive control failed; inconclusive"; [ "$6" = 1 ] || set -- "$1" "$2" "$3" "$4" "$5" 3 ;;
  esac
  echo "block exit $6; the HTTP codes are not classified (a trusted certificate may still draw 401 from Basic auth), and exit 35 or 56 reads as a TLS rejection only beside an admitted trusted certificate, so judge the lines above yourself"
  exit "$6"
)
```

REASONED: per-client rate-limit check for section 3, from the cited HAProxy 3.5.2 configuration manual (`stick-table`, `track-sc0`, `sc_http_req_rate`, `deny_status`) and management guide (`show table`); no HAProxy deployment is available here; no run is recorded. The preceding block's client-certificate checks are also REASONED, from the cited HAProxy `bind` `verify` documentation; for that block, no HAProxy runtime or certificate fixtures are available. For the rate-limit check, use an isolated test deployment. From one client with no other traffic from its source address, send the no-credentials request more than 100 times within 10 seconds: `curl -q -g -sS --noproxy '*' --resolve 'REPLACE_WITH_HOST:443:REPLACE_WITH_HAPROXY_ADDRESS' -o /dev/null -w '%{http_code}\n' 'https://REPLACE_WITH_HOST/'`. Substitute the certificate hostname in both places and the direct frontend address in `--resolve`. Bracket an IPv6 frontend address. Before each run, send nothing from the test client for more than 30 seconds, the table's `expire`, so the run starts with no table entry for it. With the deny rule enabled, expect 401 at first and then 429. Remove only the `http-request deny deny_status 429 if { sc_http_req_rate(0) gt 100 }` line, reload the test configuration, and repeat the same burst. With the line removed, expect 401 throughout.

REASONED: table-counter check for the rate-limit bursts above, from the cited HAProxy 3.5.0 management guide (`show table`); no HAProxy deployment is available here and nothing was run. The following block's runtime-socket checks are also REASONED, from the cited HAProxy management documentation; for that block, no HAProxy runtime is available. Immediately after each burst, run this on the HAProxy host in Bash: `(set -o pipefail && printf 'show table web\n' | sudo socat - /run/haproxy/admin.sock | awk -v key='REPLACE_WITH_TABLE_KEY' '$2 == "key=" key { for (i = 3; i <= NF; i++) { split($i, field, "="); if (field[1] == "http_req_rate(10000)" && field[2] ~ /^[[:digit:]]+$/ && field[2] > 100) above = 1 } } END { exit !above }')`. Substitute the test client's address as stored in the table, using its IPv4-mapped IPv6 form where applicable. Exit 0 confirms the counter is above 100 without printing the table. Both runs must confirm that counter for the same client. With that confirmation and 401 throughout in the run with the rule removed, the configured run is fixed if it gives 401 at first and then 429, and exposed if it stays at 401. The counter is read once after the burst, so it does not show which response crossed 100. Any other result, including a request or counter check failure, is inconclusive. Restore the deny rule and reload when the test ends, including after an inconclusive result.

```bash
# Runtime socket: root-owned mode-600 Unix socket, and an unauthorized local identity must be denied.
(                                       # a subshell, so the exit below ends only the subshell
  set +e                                # errexit off here, so the expected denial below is classified instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (sudo or socat is not installed), which outranks 0
  ls -l /run/haproxy/admin.sock                                       # expect srw------- root root
  case "$?" in 0) ;; *) echo "ls exit $?: /run/haproxy/admin.sock could not be listed; inconclusive"; set -- 3 ;; esac
  if { command -v sudo && command -v socat; } >/dev/null; then        # only the two socat parts below need sudo and socat, so the ls -l part above runs without them
    # guard-conventions: allow fixed local HAProxy admin socket /run/haproxy/admin.sock; no reader-substituted target
    set -- "$1" "$(if printf 'show info\n' | sudo socat - /run/haproxy/admin.sock; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "${2##*$'\n'}" "${2%%$'\n'*}"                        # socat's exit status, then the first line it printed
    printf '%s\n' "$3"                                                # authorized (root): prints info
    case "$2" in 0) ;; *) echo "socat exit $2: the authorized show info request failed; inconclusive"; set -- 3 ;; esac
    set -- "$1" "$(if sudo -u nobody socat - /run/haproxy/admin.sock < /dev/null 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # unauthorized identity: expect permission denied
    set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}"                         # socat's exit status, then what it printed
    printf '%s\n' "${3%$'\n'}"                                        # without its own final line feed, so no blank line follows
    case "$2:$3" in
      0:*) echo "FINDING: the nobody account connected to the runtime socket"; set -- 1 ;;
      *"] E "*"ermission denied"*) ;;                                 # socat's own error line (socat[pid] E ...) with a permission denial, as observed with socat 1.8.1.1; not sudo's or another tool's
      *) echo "socat exit $2 without a permission denial; inconclusive"; set -- 3 ;;
    esac
  else
    echo "sudo and socat must both be installed here; run this on the HAProxy host; not querying the socket"; case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; the socket's mode and owner in the ls -l line and the show info output are not classified, so judge them yourself"
  exit "$1"
)
```

## Common mistakes

- Copying only `fullchain.pem` into the combined crt file used here; that file needs the matching private key too (HAProxy can instead load a separate adjacent key file, but this example uses the combined form).
- Renewing the certificate without rebuilding the combined PEM or reloading HAProxy.
- Backends reachable directly on `0.0.0.0`, bypassing the proxy; bind them to `127.0.0.1` and confirm with `ss -tlnp`.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- HAProxy 3.5 Configuration Manual (branch page, basis 3.5.0) (`bind ssl crt`/`verify`, `ssl-default-bind-options`/`-ciphers`/`-ciphersuites`/`-curves`, `curves`, `maxconn`, `req.body_size`, `http-request deny deny_status`, `http-after-response`, `timeout http-request`, `stats enable`/`auth`/`admin`, `user`/`group`/`chroot`, checked December 2026) (http-after-response: HAProxy 2.2+). The same Sources item also covers per-client rate limiting with `stick-table` `type ipv4`/`ipv6` (avoiding `type ip`), `size`, `expire` and `store http_req_rate`, `http-request track-sc0`, `sc_http_req_rate`, `src`, `http-request set-src` and `deny_status 429` (checked December 2026). The item's sources (1 of 1): https://docs.haproxy.org/3.5/configuration.html
- HAProxy 3.5 Management Guide (branch page, basis 3.5.0) (runtime API over the `stats socket`, command levels, reload; `show table`, checked December 2026): https://docs.haproxy.org/3.5/management.html
- HAProxy 3.5.2 `chroot` (jail directory, `auto`, `opportunistic`, and default `chroot opportunistic`; checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L2370-L2394
- HAProxy 3.5.2 `ssl-default-bind-curves` and `ssl-default-server-curves` colon-delimited curve suites in `global`, with no stated default (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3698-L3703, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3771-L3776
- HAProxy 3.5.2 `curves` colon-delimited curve suite on `bind` and `server` (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18715-L18721, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L19956-L19963
- OpenSSL 3.5 `SSL_CTX_set1_curves`: a `?`-prefixed group name is ignored if its implementation is missing, and an unknown name without it fails to parse the list (lines 138-141, checked December 2026): https://github.com/openssl/openssl/blob/openssl-3.5/doc/man3/SSL_CTX_set1_curves.pod#L138-L141
- HAProxy 3.5.2 `ecdhe` default named curve `prime256v1` (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18736-L18739
- HAProxy 3.5.2 `crt` certificate cache and combined PEM loading, and `ssl-min-ver` default `TLSv1.2` (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18467-L18554, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L19237-L19241
- HAProxy 3.5.2 `ssl-default-bind-ciphers` and `ssl-default-bind-ciphersuites` (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3640-L3681
- HAProxy 3.5.2 global and frontend `maxconn` concurrency limits (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L4306-L4328, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L10569-L10599
- HAProxy 3.5.2 `http-request deny` and `req.body_size` advertised length (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L16651-L16676, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L29550-L29553
- HAProxy 3.5.2 section 11.1 `stick-table` (`type ipv4`/`ipv6`, avoiding `type ip`, `size`, `expire`, `http_req_rate`; checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L33437-L33512, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L33797-L33805
- HAProxy 3.5.2 `src` IPv4-to-IPv6 table mapping and `http-request set-src` (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L27300-L27319, https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L17814-L17839
- HAProxy 3.5.2 `stats admin` state changes and CSRF warning (checked January 2027): https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L13809-L13867
- HAProxy supported releases and security advisories (3.4 LTS branch at 3.4.9; rolling page, checked December 2026): https://www.haproxy.org/
- HAProxy statistics dashboard (`stats enable`/`auth`/`admin` capabilities): https://www.haproxy.com/documentation/haproxy-configuration-tutorials/alerts-and-monitoring/statistics/
- Authelia HAProxy integration (MFA portal): https://www.authelia.com/integration/proxies/haproxy/
- Mozilla SSL Configuration Generator (TLS policy, not HAProxy syntax): https://ssl-config.mozilla.org/
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- OpenSSL 3.0 `passwd -6` SHA-512 crypt and terminal prompting (checked October 2026): https://docs.openssl.org/3.0/man1/openssl-passwd/
- Certbot v2.3.0 deploy hooks after successful renewal (checked October 2026): https://github.com/certbot/certbot/blob/v2.3.0/certbot/docs/using.rst#L659-L675
- Cloudflare Access MFA documentation at c896795b8e8bab68d05ae78d64c9cbcda1fdb104, application or policy MFA (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L35-L81
- HAProxy 3.5 change log, entries for 3.5.1 and 3.5.2 (checked January 2027): https://www.haproxy.org/download/3.5/src/CHANGELOG


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- haproxy: HAProxy (3.5.2)
- haproxy-docs: HAProxy branch manual pages (3.5.0)
- hsts: HAProxy http-after-response minimum (2.2+)
- docs: Supporting documentation (unknown)
- openssl-cli: OpenSSL password command (3.0)
- openssl-groups: OpenSSL group-list documentation (openssl-3.5)
- certbot-source: Certbot deploy hook documentation (v2.3.0)
- cloudflare-source: Cloudflare Access MFA documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)

Claims (full source mapping in the JSON block below):

- scope (REASONED; haproxy, docs, haproxy-docs): Examples target HAProxy 3.5.2 (23 December 2026): 3.5.1 and 3.5.2 fix major bugs, so update from 3.5.0 and 3.5.1. Newest is not the same as safe, 3.4 LTS was at 3.4.9 in December 2026, and advisories must be checked for your exact version. Frontend, stats, runtime API and direct backend are separate surfaces.
- pem (REASONED; haproxy, haproxy-docs): Use matching chain/key in a combined PEM, built via a root-only temporary file and rename; separate key loading is also supported.
- renewal (REASONED; certbot-source, haproxy-docs): Rebuild the combined PEM and reload HAProxy after successful renewal using Certbot v2.3.0 --deploy-hook or an executable in /etc/letsencrypt/renewal-hooks/deploy (if the configuration directory is /etc/letsencrypt; certbot renew only).
- tls (REASONED; haproxy, haproxy-docs): Frontend :443 loads the PEM with ssl and explicit ssl-min-ver TLSv1.2 (the 3.5.2 default); :80 redirects to HTTPS with 301.
- ciphers (REASONED; haproxy, docs, haproxy-docs): ssl-default-bind-ciphers governs TLS 1.2 and -ciphersuites TLS 1.3; Mozilla is policy guidance, not HAProxy syntax authority.
- post-quantum (REASONED; haproxy, openssl-groups, haproxy-docs): For the tested connection, negotiated hybrid (recommended) or pure ML-KEM (approved) passes. Classical is exposed. A failed handshake or missing or unrecognized group is unverified. Set curves explicitly where the build accepts an ML-KEM group and avoid a classical-only list. Check the configuration and verify the negotiated group on each TLS leg.
- privileges (REASONED; haproxy, haproxy-docs): Preserve service hardening; 3.5.2 applies chroot opportunistic by default when privileged without set-dumpable (warning on root failure), so drop to haproxy user/group and set explicit chroot /var/lib/haproxy (empty, root-owned, non-writable) or chroot auto.
- timeouts (REASONED; haproxy-docs): Set connect 5s, client/server 30s and http-request 10s timeouts.
- hsts (REASONED; hsts, haproxy-docs): http-after-response (HAProxy 2.2+) covers generated 401/413 responses that http-response misses; includeSubDomains requires HTTPS on every affected subdomain.
- backend (REASONED; haproxy-docs): Example backend is plaintext 127.0.0.1:3000 with health checks. Guide advice: keep it private.
- remote-backend (REASONED; haproxy-docs): Remote TLS backends require certificate verification, a trusted CA and verifyhost matching the backend name.
- basic (REASONED; openssl-cli, haproxy-docs): Use a crypt(3)-hashed userlist and http_auth condition; $6$ works on glibc Linux, while insecure-password stores plaintext.
- mtls (REASONED; haproxy-docs): For machine access, bind verify required with ca-file requires trusted client certificates.
- mfa (REASONED; docs, cloudflare-source): Basic is single-factor; Authelia uses its HAProxy Lua integration, or front the site with Cloudflare Access and require MFA in its governing Access setting (policy over application over organization).
- maxconn (REASONED; haproxy, haproxy-docs): Global maxconn 4096 caps per-process concurrent connections; frontend maxconn 2000 caps that frontend.
- body-guard (REASONED; haproxy, haproxy-docs): No single request-body-size directive: req.body_size reads advertised Content-Length; deny_status 413 rejects values above 10485760 without buffering.
- body-buffering (REASONED; haproxy-docs): Guide advice: do not add http-buffer-request for this guard. It waits for a complete body or full request buffer.
- chunked (REASONED; haproxy-docs): Chunked req.body_size reflects available data, so this unbuffered guard does not meaningfully bound chunked uploads. Guide advice: enforce the real limit in the app.
- rate-limit (REASONED; haproxy, haproxy-docs): A frontend stick-table type ipv6 (IPv4 sources map to IPv6; type ipv4 tracks only IPv4 clients; avoid legacy type ip) storing http_req_rate(10s), track-sc0 src and deny_status 429 above 100 limit each client; every started request counts. Tune the threshold; expire 30s drops idle entries.
- rate-limit-proxy (REASONED; haproxy, haproxy-docs): src is the TCP-level source, not a client behind a proxy, so behind a CDN or proxy all clients share one key; http-request set-src can take the address from the header that proxy sets. Applying it only to connections from that proxy is this guide's assessment.
- stats-default (REASONED; docs, haproxy-docs): Stats is disabled until configured and enabling it adds no authentication. Guide advice: inventory every loaded config.
- stats-admin (REASONED; haproxy, docs, haproxy-docs): stats admin can enable or disable individual servers. Its POST requests remain prone to CSRF despite HAProxy checking Origin against Host and falling back to Referer if Origin is absent. Omit it for monitoring, keep it off public interfaces and restrict access.
- stats-auth (REASONED; docs, haproxy-docs): Bind the example stats listener to TLS 127.0.0.1:8404 at /stats and use hashed-userlist auth instead of cleartext stats auth.
- runtime-default (REASONED; haproxy-docs): Runtime API is not enabled by default; default command level is operator, and level admin grants authority rather than authentication.
- runtime-isolation (REASONED; haproxy-docs): Keep /run/haproxy/admin.sock a root-owned mode-600 Unix socket; HTTP stats auth does not protect an exposed runtime TCP socket.
- verify-config (REASONED; haproxy-docs): haproxy -c precedes reload; the guide records shell checks but no HAProxy runtime or exposed/fixed response demonstration.
- verify-redirect (REASONED; haproxy-docs): HTTP must return 301 with an HTTPS Location; transport/TLS/DNS errors are inconclusive.
- verify-auth (REASONED; haproxy-docs): On one protected resource, absent and wrong credentials yield 401 while valid credentials reach the expected app response; credentials travel via stdin.
- verify-size (REASONED; haproxy-docs): With valid credentials, 1M succeeds and 11M returns 413; remove only the deny rule in isolation to attribute refusal. These Content-Length probes do not test chunked bodies.
- verify-rate (REASONED; haproxy-docs): On one isolated frontend, run matched bursts from the same client, starting with no table entry each time. Both runs must show a rate above 100 and the run with only the 429 rule removed must give 401 throughout. The configured run is then fixed if it gives 401 at first and then 429, and exposed if it stays at 401. Other results are inconclusive. Restore the rule and reload.
- verify-backend (REASONED; haproxy-docs): Inventory all listeners: backend 3000 must be loopback-only even if frontend checks pass, and the runtime endpoint must not be TCP.
- verify-stats (REASONED; docs, haproxy-docs): Probe the 8404 stats listener itself via loopback with the certificate hostname: no credentials refused, valid credentials return statistics.
- verify-mtls (REASONED; haproxy-docs): With verify required, no/untrusted client certificates must fail TLS and trusted ones pass; readable cert/key controls avoid local errors, and Basic may still return 401.
- verify-runtime (REASONED; haproxy-docs): Check root/root mode 600 and root show info success versus nobody permission denial; reported admin command level is not proof of access control.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "9688ba57524dd18baf6f41d08ca6725c93994dbcb558d4a872dd1c5ff8a7f477",
  "components": {
    "haproxy": {
      "name": "HAProxy",
      "basis": "3.5.2",
      "sources": {
        "sb4be577a848f": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L2370-L2394",
        "s2f0e76ceda6a": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3640-L3681",
        "s453182efaf6c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3698-L3703",
        "s9189caf426f9": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L3771-L3776",
        "sff3ea8f37f4c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L4306-L4328",
        "sefe77e9159e6": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L10569-L10599",
        "s91cf26c4ba1c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L13809-L13867",
        "s23a316a8eaa0": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L16651-L16676",
        "s64210cf3357c": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L17814-L17839",
        "s7cbbb45807e5": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18467-L18554",
        "s2a18cdb0be69": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18715-L18721",
        "seeeaa6a658b4": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L18736-L18739",
        "s065d1540345b": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L19237-L19241",
        "s55c2b0e5c3a0": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L19956-L19963",
        "s89de22b9f6b0": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L27300-L27319",
        "s9243abca6546": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L29550-L29553",
        "s1955669e4706": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L33437-L33512",
        "s96db16512599": "https://github.com/haproxy/haproxy/blob/v3.5.2/doc/configuration.txt#L33797-L33805",
        "see05b2d55efd": "https://www.haproxy.org/download/3.5/src/CHANGELOG"
      }
    },
    "haproxy-docs": {
      "name": "HAProxy branch manual pages",
      "basis": "3.5.0",
      "sources": {
        "sf1df5329f055": "https://docs.haproxy.org/3.5/configuration.html",
        "sad61a0c3bb1c": "https://docs.haproxy.org/3.5/management.html"
      }
    },
    "hsts": {
      "name": "HAProxy http-after-response minimum",
      "basis": "2.2+",
      "sources": {
        "sf1df5329f055": "https://docs.haproxy.org/3.5/configuration.html"
      }
    },
    "docs": {
      "name": "Supporting documentation",
      "basis": "unknown",
      "sources": {
        "s2be90eb936bd": "https://www.haproxy.org/",
        "sae992a8ac3a7": "https://www.haproxy.com/documentation/haproxy-configuration-tutorials/alerts-and-monitoring/statistics/",
        "s192d42dd9feb": "https://www.authelia.com/integration/proxies/haproxy/",
        "s529b0eabe2ed": "https://ssl-config.mozilla.org/"
      }
    },
    "openssl-cli": {
      "name": "OpenSSL password command",
      "basis": "3.0",
      "sources": {
        "s3b2ccc45875a": "https://docs.openssl.org/3.0/man1/openssl-passwd/"
      }
    },
    "openssl-groups": {
      "name": "OpenSSL group-list documentation",
      "basis": "openssl-3.5",
      "sources": {
        "s1a4031766e47": "https://github.com/openssl/openssl/blob/openssl-3.5/doc/man3/SSL_CTX_set1_curves.pod#L138-L141"
      }
    },
    "certbot-source": {
      "name": "Certbot deploy hook documentation",
      "basis": "v2.3.0",
      "sources": {
        "sd39028a759a7": "https://github.com/certbot/certbot/blob/v2.3.0/certbot/docs/using.rst#L659-L675"
      }
    },
    "cloudflare-source": {
      "name": "Cloudflare Access MFA documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "sdcac732541da": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L35-L81"
      }
    }
  },
  "claims": {
    "scope": {"text": "Examples target HAProxy 3.5.2 (23 December 2026): 3.5.1 and 3.5.2 fix major bugs, so update from 3.5.0 and 3.5.1. Newest is not the same as safe, 3.4 LTS was at 3.4.9 in December 2026, and advisories must be checked for your exact version. Frontend, stats, runtime API and direct backend are separate surfaces.", "components": ["haproxy", "docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c", "docs:s2be90eb936bd", "haproxy:see05b2d55efd"], "status": "REASONED"},
    "pem": {"text": "Use matching chain/key in a combined PEM, built via a root-only temporary file and rename; separate key loading is also supported.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s7cbbb45807e5"], "status": "REASONED"},
    "renewal": {"text": "Rebuild the combined PEM and reload HAProxy after successful renewal using Certbot v2.3.0 --deploy-hook or an executable in /etc/letsencrypt/renewal-hooks/deploy (if the configuration directory is /etc/letsencrypt; certbot renew only).", "components": ["certbot-source", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c", "certbot-source:sd39028a759a7"], "status": "REASONED"},
    "tls": {"text": "Frontend :443 loads the PEM with ssl and explicit ssl-min-ver TLSv1.2 (the 3.5.2 default); :80 redirects to HTTPS with 301.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s7cbbb45807e5", "haproxy:s065d1540345b"], "status": "REASONED"},
    "ciphers": {"text": "ssl-default-bind-ciphers governs TLS 1.2 and -ciphersuites TLS 1.3; Mozilla is policy guidance, not HAProxy syntax authority.", "components": ["haproxy", "docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s2f0e76ceda6a", "docs:s529b0eabe2ed"], "status": "REASONED"},
    "post-quantum": {"text": "For the tested connection, negotiated hybrid (recommended) or pure ML-KEM (approved) passes. Classical is exposed. A failed handshake or missing or unrecognized group is unverified. Set curves explicitly where the build accepts an ML-KEM group and avoid a classical-only list. Check the configuration and verify the negotiated group on each TLS leg.", "components": ["haproxy", "openssl-groups", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s453182efaf6c", "haproxy:s9189caf426f9", "haproxy:s2a18cdb0be69", "haproxy:seeeaa6a658b4", "haproxy:s55c2b0e5c3a0", "openssl-groups:s1a4031766e47"], "status": "REASONED"},
    "privileges": {"text": "Preserve service hardening; 3.5.2 applies chroot opportunistic by default when privileged without set-dumpable (warning on root failure), so drop to haproxy user/group and set explicit chroot /var/lib/haproxy (empty, root-owned, non-writable) or chroot auto.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:sb4be577a848f"], "status": "REASONED"},
    "timeouts": {"text": "Set connect 5s, client/server 30s and http-request 10s timeouts.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "hsts": {"text": "http-after-response (HAProxy 2.2+) covers generated 401/413 responses that http-response misses; includeSubDomains requires HTTPS on every affected subdomain.", "components": ["hsts", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "hsts:sf1df5329f055"], "status": "REASONED"},
    "backend": {"text": "Example backend is plaintext 127.0.0.1:3000 with health checks. Guide advice: keep it private.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "remote-backend": {"text": "Remote TLS backends require certificate verification, a trusted CA and verifyhost matching the backend name.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "basic": {"text": "Use a crypt(3)-hashed userlist and http_auth condition; $6$ works on glibc Linux, while insecure-password stores plaintext.", "components": ["openssl-cli", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "openssl-cli:s3b2ccc45875a"], "status": "REASONED"},
    "mtls": {"text": "For machine access, bind verify required with ca-file requires trusted client certificates.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "mfa": {"text": "Basic is single-factor; Authelia uses its HAProxy Lua integration, or front the site with Cloudflare Access and require MFA in its governing Access setting (policy over application over organization).", "components": ["docs", "cloudflare-source"], "sources": ["docs:s192d42dd9feb", "cloudflare-source:sdcac732541da"], "status": "REASONED"},
    "maxconn": {"text": "Global maxconn 4096 caps per-process concurrent connections; frontend maxconn 2000 caps that frontend.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:sff3ea8f37f4c", "haproxy:sefe77e9159e6"], "status": "REASONED"},
    "body-guard": {"text": "No single request-body-size directive: req.body_size reads advertised Content-Length; deny_status 413 rejects values above 10485760 without buffering.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s23a316a8eaa0", "haproxy:s9243abca6546"], "status": "REASONED"},
    "body-buffering": {"text": "Guide advice: do not add http-buffer-request for this guard. It waits for a complete body or full request buffer.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "chunked": {"text": "Chunked req.body_size reflects available data, so this unbuffered guard does not meaningfully bound chunked uploads. Guide advice: enforce the real limit in the app.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED"},
    "rate-limit": {"text": "A frontend stick-table type ipv6 (IPv4 sources map to IPv6; type ipv4 tracks only IPv4 clients; avoid legacy type ip) storing http_req_rate(10s), track-sc0 src and deny_status 429 above 100 limit each client; every started request counts. Tune the threshold; expire 30s drops idle entries.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s1955669e4706", "haproxy:s96db16512599", "haproxy:s89de22b9f6b0", "haproxy:s23a316a8eaa0"], "status": "REASONED"},
    "rate-limit-proxy": {"text": "src is the TCP-level source, not a client behind a proxy, so behind a CDN or proxy all clients share one key; http-request set-src can take the address from the header that proxy sets. Applying it only to connections from that proxy is this guide's assessment.", "components": ["haproxy", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s89de22b9f6b0", "haproxy:s64210cf3357c"], "status": "REASONED"},
    "stats-default": {"text": "Stats is disabled until configured and enabling it adds no authentication. Guide advice: inventory every loaded config.", "components": ["docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "docs:sae992a8ac3a7"], "status": "REASONED"},
    "stats-admin": {"text": "stats admin can enable or disable individual servers. Its POST requests remain prone to CSRF despite HAProxy checking Origin against Host and falling back to Referer if Origin is absent. Omit it for monitoring, keep it off public interfaces and restrict access.", "components": ["haproxy", "docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy:s91cf26c4ba1c", "docs:sae992a8ac3a7"], "status": "REASONED"},
    "stats-auth": {"text": "Bind the example stats listener to TLS 127.0.0.1:8404 at /stats and use hashed-userlist auth instead of cleartext stats auth.", "components": ["docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "docs:sae992a8ac3a7"], "status": "REASONED"},
    "runtime-default": {"text": "Runtime API is not enabled by default; default command level is operator, and level admin grants authority rather than authentication.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c"], "status": "REASONED"},
    "runtime-isolation": {"text": "Keep /run/haproxy/admin.sock a root-owned mode-600 Unix socket; HTTP stats auth does not protect an exposed runtime TCP socket.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c"], "status": "REASONED"},
    "verify-config": {"text": "haproxy -c precedes reload; the guide records shell checks but no HAProxy runtime or exposed/fixed response demonstration.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sad61a0c3bb1c"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "HTTP must return 301 with an HTTPS Location; transport/TLS/DNS errors are inconclusive.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "On one protected resource, absent and wrong credentials yield 401 while valid credentials reach the expected app response; credentials travel via stdin.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED", "verify": [1]},
    "verify-size": {"text": "With valid credentials, 1M succeeds and 11M returns 413; remove only the deny rule in isolation to attribute refusal. These Content-Length probes do not test chunked bodies.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED", "verify": [1]},
    "verify-rate": {"text": "On one isolated frontend, run matched bursts from the same client, starting with no table entry each time. Both runs must show a rate above 100 and the run with only the 429 rule removed must give 401 throughout. The configured run is then fixed if it gives 401 at first and then 429, and exposed if it stays at 401. Other results are inconclusive. Restore the rule and reload.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c"], "status": "REASONED"},
    "verify-backend": {"text": "Inventory all listeners: backend 3000 must be loopback-only even if frontend checks pass, and the runtime endpoint must not be TCP.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "haproxy-docs:sad61a0c3bb1c"], "status": "REASONED", "verify": [1]},
    "verify-stats": {"text": "Probe the 8404 stats listener itself via loopback with the certificate hostname: no credentials refused, valid credentials return statistics.", "components": ["docs", "haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055", "docs:sae992a8ac3a7"], "status": "REASONED", "verify": [2]},
    "verify-mtls": {"text": "With verify required, no/untrusted client certificates must fail TLS and trusted ones pass; readable cert/key controls avoid local errors, and Basic may still return 401.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sf1df5329f055"], "status": "REASONED", "verify": [3]},
    "verify-runtime": {"text": "Check root/root mode 600 and root show info success versus nobody permission denial; reported admin command level is not proof of access control.", "components": ["haproxy-docs"], "sources": ["haproxy-docs:sad61a0c3bb1c", "haproxy-docs:sf1df5329f055"], "status": "REASONED", "verify": [4]}
  }
}
````
<!-- version-basis:end -->
