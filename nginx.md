# nginx: TLS and authentication

nginx is a web server, commonly run as a reverse proxy in front of applications. This guide helps your AI assistant make sure it is configured securely: an HTTPS server block with a certificate, HTTP redirected to HTTPS, authentication required, and expensive endpoints bounded.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/nginx.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against nginx source release-1.31.11, Certbot nginx configurator v2.3.0, Authelia nginx integration v4.39.28, oauth2-proxy nginx integration v7.15.6, Apache httpd source 2.4.69, Debian apache2 packaging 2.4.69-1, HSTS specification RFC 6797, and OWASP Password Storage Cheat Sheet commit 72865b1e, plus 2 more recorded bases; 3 further sources carry no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 31 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Get a certificate first: [free-certificates.md](free-certificates.md) for a public host (note that `certbot --nginx` edits the server block for you), or [self-signed.md](self-signed.md) for internal use.

On the 1.31 branch (mainline), run nginx 1.31.11 (9 December 2026) or later; on the 1.30 branch (stable), run 1.30.9 or later. On an older branch without a fixed package, move to 1.30.9 or later: this guide found no fixed nginx.org release for 1.29 or older. 1.31.11 and 1.30.9 both fix the same six security flaws, and one of them, CVE-2026-141128, can crash a worker process on TLS 1.3 connections ([nginx 1.31.11](https://github.com/nginx/nginx/releases/tag/release-1.31.11)). 1.31.10 lacks these fixes, although its number is higher than 1.30.9. A package from your distribution can carry the fixes under an older number, so look for that CVE number in its security notices. Newest is not the same as safe: check [nginx security advisories](https://nginx.org/en/security_advisories.html) for the exact version you run. When this guide read that page in December 2026, CVE-2009-4487 on unsanitized error-log data still listed `Vulnerable: all`. Where another guide in this repository records a different nginx basis, this guide has not been reconciled with it; a shared basis means re-deriving every nginx source link at the chosen tag. In both the [mainline change log](https://nginx.org/en/CHANGES) and the [1.28 change log](https://nginx.org/en/CHANGES-1.28), 1.27.3 disabled TLSv1 and TLSv1.1 by default (matching `ssl_protocols TLSv1.2 TLSv1.3` below) and 1.27.2 and 1.27.4 changed client-certificate handling (step 3); the mainline log also adds 1.29.3's `add_header_inherit` directive (Common mistakes). The current unversioned module pages still match this guide's HTTP/2 statements: the `http2` directive "appeared in version 1.25.1" ([HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html#http2)) and the `listen` directive's `http2` parameter "is deprecated" ([listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)). They also match its ticket and `auth_request` statements: `ssl_session_tickets` defaults to `on` and a shared `ssl_session_cache` is used to "periodically rotate TLS session ticket keys (1.23.2)" ([SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_session_tickets)), and "If the subrequest returns a 2xx response code, the access is allowed" ([auth_request module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)).

## 1. HTTPS server block

```nginx
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;                     # nginx 1.25.1+; on older versions: listen 443 ssl http2;
    server_name example.com;

    ssl_certificate     /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;
    server_tokens off;            # do not emit the nginx version in headers or error pages

    # Send HSTS only once HTTPS is confirmed working. `includeSubDomains` commits EVERY subdomain to HTTPS
    # for the whole max-age; drop it until each subdomain serves HTTPS, and start with a short max-age.
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    location / {
        proxy_pass http://127.0.0.1:3000;      # your app, bound to loopback only
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  $host;   # overwrite; nginx forwards a client-set value by default
    }
}
```

At nginx release-1.31.11, the HTTP/2 module provides `http2 on`; nginx 1.25.1 introduced it and deprecated the older `listen ... http2` parameter ([module](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/v2/ngx_http_v2_module.c#L76-L81), [changelog](https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3179-L3189), [listen parser](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_core_module.c#L4345-L4352)).

For explicit cipher lists, generate them with the [Mozilla SSL Configuration Generator](https://ssl-config.mozilla.org/) instead of copying from old tutorials; the protocol floor above is the part that must not be omitted. The nginx server defaults to `ssl_session_tickets on`. Unrotated ticket keys weaken forward secrecy. To keep tickets enabled, configure a shared `ssl_session_cache` for automatic key rotation and use a fixed release. The [nginx security advisories](https://nginx.org/en/security_advisories.html) list 1.23.2 through 1.31.6 as vulnerable to CVE-2026-97629, with fixes in mainline 1.31.7 and stable 1.30.6. Disable session tickets if your release lacks the fix. The default-on setting and shared-cache rotation are supported at release-1.31.11 by the [SSL module](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L926-L931), the [1.23.2 changelog](https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3448-L3484) and the [rotation code](https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L5125-L5133).

Post-quantum key exchange: nginx 1.31.11 inherits `ssl_ecdh_curve` from the enclosing configuration and falls back to `auto` when neither level specifies a value ([default](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22); [merge](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728)). On a build with the OpenSSL curve-list API, `auto` leaves the group list untouched at this step. An explicit list goes to `SSL_CTX_set1_curves_list`, and nginx reports an error if the library rejects it ([ngx_ssl_ecdh_curve](https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803)). The older single-curve branch uses `prime256v1` for `auto` ([both branches](https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818)). On the OpenSSL 3.5 or later builds covered here, remove a classical-only list at every level, or set `ssl_ecdh_curve auto;` where one would be inherited. Review any `ssl_conf_command` settings, which nginx applies after this step ([setup order](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967)), confirm the negotiated group on a new connection, and keep a hybrid group such as `X25519MLKEM768` (recommended) or a pure ML-KEM group (an approved option) in any list you set. A list that puts the hybrids first, then P-384, is `ssl_ecdh_curve X25519MLKEM768:?SecP256r1MLKEM768:?SecP384r1MLKEM1024/P-384:X25519;` (not run). Check it with `nginx -t`, reload, and test your clients; to undo, set `ssl_ecdh_curve auto;`. [post-quantum.md](post-quantum.md) says when an old client still needs P-256. Hybrid post-quantum key exchange is recommended, not required, because a pure ML-KEM group is also an approved option (this guide's recommendation); a classical group negotiated on a new connection is the exposed state. A failed connection, or a group that is absent or unrecognized, leaves that endpoint unverified. [post-quantum.md](post-quantum.md) gives the OpenSSL defaults, the list syntax and the check of the group a new connection negotiates.

Certificate chain: if browsers use this site and its certificate does not come from Let's Encrypt, check now, and before 23 February 2027, that no CA certificate in its chain has a P-256 key: [who must act, and the check](free-certificates.md#p-256-ca-keys-check-your-chain-before-23-february-2027).

## 2. Redirect HTTP to HTTPS

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name example.com;
    return 301 https://$host$request_uri;
}
```

`$host` echoes the client's `Host` header, so if this `:80` block is the `default_server` (explicit, or implicit as the first block for that address and port), a request with `Host: attacker.example.net` is redirected off-site. Give the `default_server` a `return 444;` (or a redirect to the literal canonical host) rather than reflecting `$host`.

## 3. Require authentication

Application-level login is preferable ([authentication.md](authentication.md)). To gate a site or path at the proxy, use basic authentication over TLS:

```bash
sudo apt install apache2-utils          # provides htpasswd
sudo htpasswd -B -C 12 -c /etc/nginx/.htpasswd admin   # -C 12 sets bcrypt cost; bare -B is 5, below the OWASP minimum of 10
```

At httpd 2.4.69, `htpasswd -B` selects bcrypt, `-C` sets its cost, and omitting `-C` uses cost 5 ([htpasswd usage](https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L128), [default constant](https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45), [bcrypt call](https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L290-L295), [cost option](https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L382)). The OWASP cheat sheet at commit 72865b1e recommends a work factor of at least 10 for legacy bcrypt ([OWASP recommendation](https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13)). Debian's apache2 packaging at 2.4.69-1 ([changelog](https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/changelog#L1)) lists `htpasswd` among the programs in `apache2-utils` ([package description](https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/control#L92-101)); other distributions may package it differently.

```nginx
    # this is section 1's `location /`, now also carrying the auth directives - do not paste a second
    # `location /`; the proxy_set_header lines must stay, or the app loses Host / the forwarded headers
    location / {
        auth_basic           "Restricted";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  $host;   # overwrite; nginx forwards a client-set value by default
    }
```

Mutual TLS for machine-to-machine access:

```nginx
    ssl_client_certificate /etc/ssl/certs/internal-ca.crt;
    ssl_verify_client on;
```

At nginx release-1.31.11, these directives configure client-certificate verification ([directive definitions](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L176-L195)). Setting `ssl_verify_client on` or `optional` fails the [configuration check](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L849-L867) ("no ssl_client_certificate or ssl_trusted_certificate for ssl_verify_client") only when both `ssl_client_certificate` and `ssl_trusted_certificate` are unset; `optional_no_ca` ([enum value 3](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L76-L82)) is exempt. In place of `ssl_client_certificate`, `ssl_trusted_certificate` also satisfies that check since 1.27.2 ([1.28 change log](https://nginx.org/en/CHANGES-1.28); releases before 1.27.2 required `ssl_client_certificate`), and "In contrast to the certificate set by ssl_client_certificate, the list of these certificates will not be sent to clients" ([SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_trusted_certificate)). Nginx 1.27.4 fixed CVE-2025-23419, where TLSv1.3 SNI session reuse across virtual servers could bypass client-certificate verification ([1.28 change log](https://nginx.org/en/CHANGES-1.28)). The [nginx security advisories](https://nginx.org/en/security_advisories.html) page marks 1.27.4+ and 1.26.3+ not vulnerable and 1.11.4 to 1.27.3 vulnerable, so check your release before relying on client certificates across TLS virtual servers.

Basic authentication is single-factor. For human-facing sites, add MFA with the `auth_request` mechanism pointed at an [Authelia](https://www.authelia.com/) or [oauth2-proxy](https://github.com/oauth2-proxy/oauth2-proxy) portal, or front the site with Cloudflare Access; options in [mfa.md](mfa.md) (this guide's requirement). Whether MFA is enforced in a particular installation depends on the configured portal or Access policy (this guide's assessment). Authelia v4.39.28 requires nginx's `http_auth_request` module ([requirements](https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L39-L45)); its nginx setup includes an auth-request snippet in each protected location ([location guidance](https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L245-L247)) containing `auth_request /internal/authelia/authz;` ([snippet](https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L517-L519)). oauth2-proxy v7.15.6 documents nginx `auth_request` against its authentication endpoint, requires `--reverse-proxy` for this option and says to also configure `--trusted-proxy-ip=127.0.0.1/32` when Nginx connects from localhost ([integration](https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.6/docs/docs/configuration/integrations/nginx.md#L16-L29)). The [v7.15.5 release notes](https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.5) list the critical advisory GHSA-wr5q-7wxw-x568, "Authentication bypass via spoofed client-IP headers in OAuth2 Proxy", whose fix, when `--reverse-proxy` is enabled, accepts client-IP headers configured via `--real-client-ip-header` only from direct peers that match `--trusted-proxy-ip`. The same notes say that if `--trusted-proxy-ip` is left unset, OAuth2 Proxy keeps backwards compatibility by trusting all source addresses, which does not protect against spoofed `X-Forwarded-For` headers. Releases before v7.15.5 lack that fix (this guide's inference from the release notes; the advisory page was not read), and this guide's oauth2-proxy basis is v7.15.6. Cloudflare Access documents protecting self-hosted web applications by checking requests against Access policies before allowing them through ([web applications](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/)). At nginx release-1.31.11, `auth_request` accepts a subrequest status from `NGX_HTTP_OK` (200) up to `NGX_HTTP_SPECIAL_RESPONSE` (300, exclusive), returns 401 or 403 as received, and answers any other status with 500 ([module handler](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_auth_request_module.c#L135-L182), [status codes](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_request.h#L80-L141)). The nginx source cited here does not cover the Authelia, oauth2-proxy or Cloudflare Access integrations.

## 4. Bound the expensive endpoints

An authenticated caller can still exhaust an inference, upload, or job-submission endpoint, which is
denial of wallet when the endpoint costs GPU time ([authentication.md](authentication.md)). Declare the
zones in the `http` block and apply the limits per location.

```nginx
# add to the http block
limit_req_zone  $binary_remote_addr zone=api:10m rate=10r/s;
limit_conn_zone $binary_remote_addr zone=apiconn:10m;

# add to the server block from section 1
client_max_body_size 10m;                   # 413 above this; the default is 1m

# add INSIDE the existing `location /` from sections 1 and 3. Do not paste a new
# location block: this one already carries auth_basic and the proxy_set_header
# directives, and a location without them is unauthenticated and loses the
# forwarded headers. A sibling location does not inherit either.
limit_req  zone=api burst=20 nodelay;       # 503 once the burst is spent
limit_conn apiconn 10;                      # concurrent connections per client address
proxy_read_timeout 60s;
```

Put the limits in the location that already carries authentication. nginx selects the single most
specific matching location and does not inherit `auth_basic` from a less specific one, so adding a
separate `location /api/` for the limits would create a route that is rate limited and unauthenticated.
If you do split them out, repeat the `auth_basic` directives in each location, or move them to the
`server` level so every location inherits them.

`proxy_read_timeout` bounds the gap between successive reads from the upstream, not the total duration
of a response. A stream that keeps sending stays alive indefinitely under a 60s value; a stream that
stalls for 61s is cut. Choose it from the longest acceptable silence, and note that raising it lengthens
that tolerance rather than removing the timeout.

Mind the client address these headers carry. At a direct internet edge the block above appends the peer to `X-Forwarded-For` with `$proxy_add_x_forwarded_for`, so the app must read the LAST entry (the one nginx added), never the client-controlled first one. And if nginx sits behind a CDN or another proxy (for example fronting the site with Cloudflare Access, above), `$binary_remote_addr` is the CDN's edge IP, not the client's, so all callers arriving via the same edge IP share one `limit_req`/`limit_conn` bucket. That CDN or proxy arrangement means the limits blur across clients or throttle real users, and a client-supplied `X-Forwarded-For` reaches the app, to be trusted if the app reads its first entry. Recover the real client address with `set_real_ip_from <cdn-ranges>` and `real_ip_header CF-Connecting-IP` (or `X-Forwarded-For`) from `ngx_http_realip_module`, so the limit key and the logged address are the client rather than the edge.

## 5. Verify (REASONED: all Verify scenarios follow the cited nginx documentation; this guide records no exposed/fixed deployment run. This metadata-only review has no authorized nginx deployment fixture. The gate suite's bash -n and ShellCheck 0.11.0 passes covered the form before the input checks moved ahead of `sudo nginx -t` on 2026-12-18; no gate suite run of a later form is recorded, and a local bash -n and ShellCheck 0.11.0 check on 2026-12-18 of the first reordered form reported nothing. Stub runs with the network and host commands replaced ran its guards but no deployment on an earlier form, which lowercased the host with `tr` and checked `tr`'s exit status before refusing reserved names; earlier QA reports record stub runs of forms before that one, and no exposed/fixed deployment run of any form is recorded. The form that followed it refused a reserved name under bash's `nocasematch` option instead of through `tr`, and each of its two host parts refused with 2, saying the block needs bash, when `shopt` failed, as it does in dash. Stub runs on 2026-11-01 of the previous form, before the curl exit 60, TLS 1.1, body-size and rate-limit changes recorded below, with stub curl, sudo, head, rm and ss and no network, also ran no deployment. In bash, each host part refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probes. Under dash, those stub runs refused every host name in each host part with 2 and the bash message before its probes; the block still ran `sudo nginx -t`, the reload and `ss -tlnp` and exited 3, as the earlier form did there for every host, which it reported inconclusive at its `tr` step. Stub runs on 2026-11-02 of the form with those changes, in bash 5.3.9 with stub curl, sudo, ss, openssl, wget and nc and no network, also ran no deployment. In them, curl exit 60 on the HTTPS request and a TLS 1.1 request failing locally with exit 35 each recorded 3 with a message that also names the client-side cause, an 11M body answered with the 9M control's own 405 or 302 recorded 3 with a message naming three readings, a 405 pair after an earlier TLS 1.1 finding kept 1, a 200 pair recorded 1 as accepted, and an 11M 413 passed. An 11M 400 after a 405 control recorded 3, a voided 9M control (401, 413, 502 or curl exit 28) never made the 11M answer a finding, a failing `xargs` or curl in the rate-limit run recorded 3 with the message naming `xargs`, and under dash 0.5.12 the block still exited 3. When `ss` is missing, the block prints `ss is not installed here; not listing sockets` and exits 2 only if no other part found something or was inconclusive. When sudo, `nginx` or `systemctl` is missing, it prints `sudo, nginx and systemctl must all be installed here; not testing or reloading the configuration`, skips that part and exits 2 on the same terms. Where sudoers sets `secure_path`, sudo looks `nginx` and `systemctl` up in that path instead of your PATH, so the `command -v` checks for them can refuse although sudo would find them, or pass and then end with status 3 when sudo cannot run them, per the guide's cited sudo sudoers manual, secure_path entry. If the tool is installed outside your PATH, for example in `/usr/sbin`, run `PATH=$PATH:/usr/sbin:/sbin` and paste the block again. Stub runs on 2026-11-29 in bash 5.3.9, with stub curl, sudo, nginx, systemctl and ss and no network, compared the earlier size-check form, which wrote fixed `/tmp/under.bin` and `/tmp/over.bin` files, with the later form, before its non-ASCII refusals, which writes them in a new `mktemp -d` directory under `${TMPDIR:-/tmp}`. Every `/tmp` in both forms was mapped to a scratch directory, so neither form wrote to the real `/tmp`. Both forms exited 0 for an 11M 413 after a 200 control, 1 for an 11M 200 and 3 for curl exit 7 on both bodies, with the same output apart from the file paths. The later form left a planted `under.bin`, and an `over.bin` symlink to a victim file, unchanged in the mapped `/tmp` and under a set `TMPDIR`, while the earlier form overwrote the victim and deleted both. With `TMPDIR` naming a missing directory, the later form reported the `mktemp` failure, sent no body and exited 3; with a readonly `sizedir` it refused that part with 2 before its probes. Interrupted by SIGINT, SIGTERM or SIGHUP during the 11M request, both forms ended by that signal, and only the later form removed its files. The form before 2026-12-18 also refused, in each of its two host parts, a host name that holds a non-ASCII character with status 2 before its probes. Every run recorded above covered the earlier order, in which `sudo nginx -t` and the reload ran first and each part checked its own inputs only afterward. The current form, like apache.md's block, runs every input check of both set -- lines, the password and `sizedir` checks included, before `sudo nginx -t` and the reload, and any refusal ends the whole block with 2. Three forms followed one another on 2026-12-18: the first reordered form, which moved the input checks ahead of `sudo nginx -t`; the form that added part 1's marker; and the last form, in which each part also requires the marker and which differs from the form that followed it only in the text of the 11M message for a matching 9M control. Stub runs on 2026-12-18 in bash 5.3.9, with stub sudo, nginx, systemctl, curl, head and ss and no network, compared the two orders. With the block unfilled, a partial paste, a wrong value count, a bad, reserved or non-ASCII host on either set -- line, a bad auth or open value, an unfilled or empty password or a readonly `sizedir`, the earlier order ran `sudo nginx -t` and the reload before refusing with 2. The first reordered form printed the same refusal, exited 2 and called no stub. Under dash it also exited 2 and called no stub, where the earlier order exited 3: the unfilled block, a partial paste, a wrong value count and a bad or non-ASCII host on the first set -- line printed their own refusal, since those checks precede the first `shopt`, and every other case, valid values included, printed the bash message. With valid values both orders printed the same output: 0 with `nginx -t` passing, 3 with it failing, and 1 for an uncredentialed 200 under auth, with `nginx -t` passing or failing. Neither order ran a deployment. Further stub runs on 2026-12-18, with the same stubs, started the filled block at each line from the first input check through the `sudo nginx -t` line, in bash and dash, each given the lines with -c and reading them interactively. In the first reordered form, a start from the comment above the second set -- line through that set -- line, or at the `sizedir` or status line, ran `sudo nginx -t`, the reload and part 1's curl in bash with the shell's own values and exited 3, as interactive bash also did for a start inside the auth or open check. The auth or open check sets part 1's marker, which the second set -- line carries and the status line requires. In the form that added part 1's marker, every one of those starts exited 2 and called no stub in bash, in interactive bash and in dash with -c. Interactive dash, started inside a `case`, exited 2 or 3 and reached some `curl` or `head` calls but never `sudo`, `nginx` or `systemctl`, as in the first reordered form. A start at the `sudo nginx -t` line itself still ran it in those forms. The bad-input and valid cases above, re-run that day on the form that added part 1's marker, gave the same statuses, refusals and stub call counts as the first reordered form. Later stub runs that day, with stub curl, mktemp, ss, sudo, nginx and systemctl, started the block at each probing part's opening parenthesis in bash and dash, with -c and interactively. Before each part required the marker, those starts reached `curl` in bash and `ss` in dash; in the last form of 2026-12-18, every one exited 2 and called no stub, and whole-block pastes gave the same statuses, output and stub calls as before each part required the marker. The current form adds a `command -v` check for sudo, `nginx` and `systemctl` after the input checks and before `sudo nginx -t`, so every run recorded above covered an earlier form. It passed a local bash -n and ShellCheck 0.11.0 check on 2026-12-25. Stub runs that day in bash 5.3.9, with stub sudo, nginx, systemctl, curl and ss, valid values and no network, compared it with the form before that check and ran no deployment. Both forms exited 0 with every stub passing, 2 with `ss` missing, and 3 with `nginx -t` failing or with `curl`, `mktemp`, `head`, `rm`, `rmdir`, `seq`, `xargs`, `sort`, `uniq` or `awk` missing. With sudo, `nginx` or `systemctl` missing, the current form exited 2 and the form before it exited 3. With `nginx` missing, the current form still exited 1 for an uncredentialed 200 under auth, and 3 for curl exit 7 or a failing `ss`. A start at the `command -v` line with every stub present still ran `sudo nginx -t` and the reload, then exited 2.)

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  # Every input check below runs, and refuses the whole block with 2, before nginx -t, the reload or any probe, as in apache.md
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST' 'REPLACE_WITH_auth_OR_open'   # your public host name (the server_name), no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then auth if section 3's auth covers location / or open if you left / public on purpose: replace inside the quotes, keeping them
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
    auth|open) set -- "$1" "$2" PART_1_CHECKED ;;   # only this checked path sets part 1's marker, which the set -- line below carries, so a paste that starts after part 1's checks refuses with 2 before nginx -t
    *) echo "substitute auth (section 3's auth covers location /) or open (you left / public on purpose) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  # The password you substitute on the set -- line below enters shell history.
  # Clear that history line afterward.
  # Stdin closes the argv channel only: it does not hide the password from
  # set -x tracing or your own account's view of the process.
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOST' 'REPLACE_WITH_PASSWORD' "$1" "$2" "${3-}"   # your public host name (the server_name), no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then the admin password: replace inside the quotes, keeping them; "$1" "$2" carry the values checked above and "${3-}" part 1's marker
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 5 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }   # its 2 values, then the 2 carried from the set -- line above and part 1's marker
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
  if [ "${5-}" = PART_1_CHECKED ]; then set -- 0 "$3" "$4" "$1" "$2" "$5"; else echo "paste the whole block, including its set -- line; not probing"; exit 2; fi   # without part 1's marker, part 1's checks did not run; with it, the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (an input check refused, which ends the block above or at the top of a part below, or sudo, nginx, systemctl or ss is missing), which outranks 0; then each part's two checked values, then part 1's marker, which each part below requires
  if ! { command -v sudo && command -v nginx && command -v systemctl; } >/dev/null; then   # your PATH only: sudo's secure_path may differ
    echo "sudo, nginx and systemctl must all be installed here; not testing or reloading the configuration, so the requests below test the configuration nginx was already running"; set -- 2 "$2" "$3" "$4" "$5" "$6"
  elif sudo nginx -t && sudo systemctl reload nginx; then :; else
    echo "nginx -t or reload exit $?: the requests below may test the configuration nginx was already running; inconclusive"; set -- 3 "$2" "$3" "$4" "$5" "$6"
  fi
  (                                     # a nested subshell, so this part's set -- and exit leave the block's status above untouched
    [ "${6-}" = PART_1_CHECKED ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }   # without the marker carried from the status line above, the input checks did not run, so a paste that starts at this part's ( refuses with 2 before any command, and the fold below ends the block
    set -- "$2" "$3" 0                  # the host name and auth or open, then this part's status so far, ranked as above
    curl -q -g -sI "http://$1/" ||      # expect 301 with a https:// Location
      { echo "curl exit $?: the redirect request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
    if curl -q -g -sI --max-time 10 "https://$1/"; then :; else   # TLS must verify with NO -k (a cert error means TLS is misconfigured, or that this client does not trust your CA); status is 200 if / is open, or 401 if you applied section 3's auth to it
      set -- "$1" "$2" "$3" "$?"
      case "$4" in
        60) echo "curl exit 60: the certificate did not verify, so either TLS is misconfigured or this client does not trust its CA, as with an internal CA (see self-signed.md); inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "curl exit $4: the HTTPS request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
    fi
    set -- "$1" "$2" "$3" "$(if curl -q -g -s -o /dev/null -w '%{http_code}\n' --max-time 10 "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
    printf '%s\n' "$5"                  # if section 3's auth is applied: an uncredentialed request must be 401/403, never 200
    case "$2:$4:$5" in
      auth:0:401|auth:0:403|open:0:*) ;;
      auth:0:2??) echo "FINDING: / answered $5 with no credentials, though section 3's auth should cover it"; set -- "$1" "$2" 1 ;;
      auth:0:*) echo "HTTP $5 without credentials is neither the 401/403 pass nor a 2xx finding; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "curl exit $4: the request without credentials failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    exit "$3"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 "$2" "$3" "$4" "$5" "$6" ;; 2:*) exit 2 ;; *:1) ;; *) set -- 3 "$2" "$3" "$4" "$5" "$6" ;; esac   # fold that part's status into the block's, ranked as above, keeping the next part's values and part 1's marker; the part exits 2 only when it refused at its top, which ends the block with 2
  (
    # The admin password reaches curl through a config file on stdin (curl
    # --config -), never through argv: -u admin:PASSWORD is world-readable via
    # ps and /proc/<pid>/cmdline on a shared host. This part has no set -- line
    # of its own: paste the whole block, whose checks above give this part its
    # host name and password, since without part 1's marker it refuses with 2.
    # (The TLS-floor, size-prep and rate-limit steps sit inside the same block
    # only so the host and password are entered once.)
    [ "${6-}" = PART_1_CHECKED ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }   # without the marker carried from the status line above, the input checks did not run, so a paste that starts at this part's ( refuses with 2 before any command, and the fold below ends the block
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    set -- "$4" "$5"                    # the host name and admin password checked before nginx -t above
    set -- "$1" "${2//\\/\\\\}"
    set -- "$1" "${2//\"/\\\"}"
    set -- "$1" "$2" 0                  # the 3rd value is this part's status so far, ranked as above
    set -- "$1" "$2" "$3" "$(if printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --max-time 10 --config - "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
    printf '%s\n' "$5"                  # with credentials: your app's response, never 401
    case "$4:$5" in
      0:401) echo "HTTP 401 with the credentials, so they were refused; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      0:*) ;;
      *) echo "curl exit $4: the request with credentials failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    set -- "$1" "$2" "$3" "$(if curl -q -g -s -o /dev/null -w 'http=%{http_code} err=%{errormsg}\n' --max-time 10 --tlsv1.1 --tls-max 1.1 "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then its http= and err= line
    printf '%s\n' "$5"                  # protocol floor: offering only TLS 1.1 MUST be rejected. The pass is specifically a `protocol_version` alert (the server refuses the version); a generic handshake failure (for example no shared cipher) or a local "could not load"/policy error is inconclusive, not proof. This shows the 1.1 boundary; the same TLSv1.2+ floor also refuses 1.0, which you confirm separately with `--tlsv1.0 --tls-max 1.0`
    case "$4:$5" in
      0:*) echo "FINDING: a handshake offering only TLS 1.1 succeeded, so the TLSv1.2+ floor is not in force"; set -- "$1" "$2" 1 ;;
      *protocol?version*) ;;
      *) echo "curl exit $4 without a protocol_version alert, so this probe cannot establish the server's TLS floor, and a client unable to offer TLS 1.1 cannot complete this check; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
    if sizedir=$(mktemp -d "${TMPDIR:-/tmp}/verify-size.XXXXXX"); then   # a new private directory, never a fixed name in a shared /tmp that another local user could create or symlink first
      trap 'rm -f -- "$sizedir/under.bin" "$sizedir/over.bin"; rmdir -- "$sizedir"' EXIT   # set only once the directory exists, so every later exit removes it
      trap 'exit 129' HUP; trap 'exit 131' QUIT; trap 'exit 143' TERM   # a hangup, Ctrl-\ or termination ends this part through the EXIT trap above
      trap 'rm -f -- "$sizedir/under.bin" "$sizedir/over.bin"; rmdir -- "$sizedir"; trap - EXIT INT; kill -INT "$BASHPID"' INT   # Ctrl-C removes them too, then ends this part by the same signal, so the whole block stops as before instead of carrying on
    else
      echo "mktemp exit $?: no private directory could be created in ${TMPDIR:-/tmp}, so the size checks did not run; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3
      sizedir=""
    fi
    if [ -z "$sizedir" ]; then :   # mktemp failed and was reported above, so nothing is written
    elif head -c 9M  /dev/zero > "$sizedir/under.bin" && head -c 11M /dev/zero > "$sizedir/over.bin"; then
      set -- "$1" "$2" "$3" "$(if printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --max-time 20 --config - --data-binary @"$sizedir/under.bin" "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}"   # curl's exit status, then the HTTP code
      printf '%s\n' "$5"
                                      # positive control: must be your app's normal response to this POST
                                      # (for example 200/204/405), never 413. A 401 means the credentials, not
                                      # the size limit, were exercised, and a 000 means transport failed: either voids the control
      case "$4:$5" in
        0:401|0:413) echo "HTTP $5 for the 9M body voids the positive control; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        0:2??|0:3??|0:4??) set -- "$1" "$2" "$3" "$4" "$5" "$5" ;;   # the control passed: keep its code to compare with the 11M body's
        0:*) echo "HTTP $5 for the 9M body is not your app's normal response; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "curl exit $4: the 9M request failed, which voids the positive control; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
      set -- "$1" "$2" "$3" "$(if printf 'user = "admin:%s"\n' "$2" | curl -q -g -s -o /dev/null -w '%{http_code}\n' --config - --data-binary @"$sizedir/over.bin"  "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)" "${6-}"
      set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%%$'\n'*}" "$5"   # curl's exit status, the HTTP code, then the 9M code if that control passed
      printf '%s\n' "$5"
                                      # 413. The 9M control is the discriminating half: nginx's default
                                      # client_max_body_size is 1m, so 9M is refused until `10m` is set,
                                      # while 11M returns 413 either way. Neither status says WHICH layer
                                      # refused: a backend with its own limit produces the same codes. To
                                      # attribute it to nginx, set `client_max_body_size 0` in an isolated
                                      # environment, which disables the check entirely; commenting the
                                      # directive out only restores the 1m default and still returns 413
      case "$4:$5" in
        0:413) ;;
        0:2??) echo "FINDING: the 11M body was accepted with $5, so no body-size limit refused it"; set -- "$1" "$2" 1 ;;
        "0:${6:-none}") echo "HTTP $5 for the 11M body is the 9M control's own response, so one of three readings holds: no body-size limit refused it, something answered both requests before nginx's limit applies (a proxy in front, or a server-level return or redirecting rewrite), or an error_page remapped the limit's 413; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        0:*) echo "HTTP $5 for the 11M body is neither the 413 pass, a 2xx nor the 9M control's response; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "curl exit $4: the 11M request failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
    else
      echo "head could not create $sizedir/under.bin and $sizedir/over.bin, so the size checks did not run; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3
    fi
    (set -o pipefail; seq 1 40 | xargs -P 40 -I{} curl -q -g -s -o /dev/null -w '%{http_code}\n' "https://$1/" | sort | uniq -c) ||   # pipefail only in this subshell
      { echo "rate-limit run exit $?: seq, xargs, sort, uniq or one of the 40 curl requests failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
                                      # Run them CONCURRENTLY and WITHOUT credentials: nginx evaluates
                                      # limit_req in the PREACCESS phase, before auth_basic in the ACCESS
                                      # phase, so an unauthenticated flood still exercises the limiter, which
                                      # is keyed on $binary_remote_addr (the client address). Expect 503s
                                      # (the limiter rejecting; limit_req_status defaults to 503) mixed with
                                      # 401s if section 3's auth covers /, or with 200s if it does not.
                                      # A 503 is not conclusive on its own: `limit_conn` also returns
                                      # 503, and an upstream under load returns it too, so this does not
                                      # establish that either nginx limiter fired. Attributing it needs an
                                      # isolated environment with both limiters disabled as a baseline,
                                      # then each enabled alone, with the arrival rate actually measured
    if [ -n "$sizedir" ]; then
      { rm -f -- "$sizedir/under.bin" "$sizedir/over.bin" && rmdir -- "$sizedir"; } ||
        { echo "rm or rmdir exit $?: the cleanup failed, so $sizedir or the files in it may remain; delete them yourself"; [ "$3" = 1 ] || set -- "$1" "$2" 3; }
      trap - EXIT HUP INT QUIT TERM   # removed or reported above, so the exit below does not try again
    fi
    exit "$3"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:*) exit 2 ;; *:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above; the part exits 2 only when it refused at its top, which ends the block with 2
  if command -v ss >/dev/null; then
    set -- "$1" "$(if ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the block's status so far, then the listener table
    set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"                                    # status, the listener table, then ss's exit status
    printf '%s' "$2"   # read every listener; 3000: the app itself: loopback only (bind 127.0.0.1; the check also counts any 127.x.x.x, [::1] or [::ffff:127.x.x.x] address as loopback), never 0.0.0.0. All the checks
                                      # above pass while the app also answers directly on port 3000,
                                      # which bypasses this proxy's TLS and its authentication. That
                                      # bypass is the first common mistake below, and the first item in
                                      # common-mistakes.md
    if [ "$3" != 0 ]; then
      echo "ss -tlnp failed; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"
    elif printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:3000$/ && $4 !~ /^127\./ && index($4, "[::1]") != 1 && index($4, "::ffff:127.") != 2 { found = 1 } END { exit !found }'; then
      echo "FINDING: a listener on port 3000 is bound to a non-loopback address"; set -- 1 "$2" "$3"
    else
      case "$?" in
        1) echo "no port 3000 listener outside loopback; unclassified observation: read every other listener above" ;;
        *) echo "awk could not read the listener list; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;;
      esac
    fi
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; the redirect and HTTPS headers, the rate-limit counts, the uncredentialed status with open, and listeners other than port 3000 (every listener, if ss is missing) are not classified, so judge them yourself"
  exit "$1"
)
```

## Common mistakes

- The app still listens on `0.0.0.0:3000` next to the proxy, so the proxy's TLS and auth are bypassed. Bind the app to `127.0.0.1` and confirm with `ss -tlnp`.
- With the default `add_header_inherit on`, a `location` with its own `add_header` directives replaces the enclosing level's `add_header` list. That is inheritance, which `always` does not change (`always` changes which response codes the header is added to, not inheritance). Keep HSTS at the `server` level, and if a `location` needs its own `add_header`, either re-declare HSTS inside it or set `add_header_inherit merge;` (nginx 1.29.3+). At nginx release-1.31.11, the [header merge code](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L699-L753) defaults `headers_inherit` and `trailers_inherit` to `NGX_HTTP_HEADERS_INHERIT_ON`, inheriting parent headers only when the child has no list (created on the first `add_header` by the [directive handler](https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L854-L862)). In `NGX_HTTP_HEADERS_INHERIT_MERGE` mode it appends parent entries onto a child list, and `NGX_HTTP_HEADERS_INHERIT_OFF` skips inheritance. The [headers module page](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header) documents `add_header_inherit` (`on`, `off` or `merge`, default `on`, added in 1.29.3 alongside `add_trailer_inherit`). At the default `on`, directives "are inherited from the previous configuration level if and only if there are no add_header directives defined on the current level", whereas `merge` appends previous-level values and `off` cancels inheritance.
- A default `server` block that still serves plain HTTP for unmatched hosts; give the catch-all `default_server` a `return 444;` (or a redirect to the literal canonical host), not the `$host`-reflecting redirect above.
- `auth_basic` on `/` but a later `location` (for example `/static`) that re-opens access; `auth_basic off` should be a deliberate exception, not an accident.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Configuring HTTPS servers: https://nginx.org/en/docs/http/configuring_https_servers.html
- Core module (`client_max_body_size`): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Request rate limiting (`limit_req_zone`, `limit_req`, `burst`, `nodelay`): https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- Connection limiting (`limit_conn_zone`, `limit_conn`): https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Rewrite module `return`, and `rewrite` with its `last`, `break`, `redirect` and `permanent` flags (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_rewrite_module.html
- Proxy module (`proxy_read_timeout`, and `proxy_send_timeout` and `proxy_connect_timeout` if you add them): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- ngx_http_auth_basic_module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Real IP module (`set_real_ip_from`, `real_ip_header`) for nginx behind a CDN or proxy: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- nginx download page, current mainline, stable and legacy versions (unversioned page, checked December 2026): https://nginx.org/en/download.html
- nginx mainline change log, 1.31.10 and earlier entries (unversioned page, checked December 2026): https://nginx.org/en/CHANGES
- nginx security advisories (unversioned page, checked December 2026): https://nginx.org/en/security_advisories.html
- nginx 1.28 change log, entries 1.27.0 to 1.28.3 and earlier (unversioned page, checked December 2026): https://nginx.org/en/CHANGES-1.28
- HTTP/2 module `http2` directive (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_v2_module.html#http2
- Core module `listen` `http2` parameter deprecation (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_core_module.html#listen
- SSL module `ssl_ecdh_curve` `auto` default and curve list (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_ecdh_curve
- SSL module `ssl_session_tickets` and shared-cache ticket-key rotation (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_session_tickets
- SSL module `ssl_verify_client`, `ssl_client_certificate` and `ssl_trusted_certificate` (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_verify_client
- Headers module `add_header` inheritance and `add_header_inherit` (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header
- auth_request module subrequest status handling (unversioned page, checked December 2026): https://nginx.org/en/docs/http/ngx_http_auth_request_module.html
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- Mozilla SSL Configuration Generator: https://ssl-config.mozilla.org/
- Certbot v2.3.0 nginx server-block installation (checked October 2026): https://github.com/certbot/certbot/blob/v2.3.0/certbot-nginx/certbot_nginx/_internal/configurator.py#L711
- RFC 6797 HSTS policy lifetime and subdomains (checked October 2026): https://www.rfc-editor.org/rfc/rfc6797.html#section-6.1.2
- nginx release-1.31.11 header-filter `always` handling (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L247-L249
- nginx release-1.31.11 changes http2 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3179-L3189
- nginx release-1.31.11 changes tickets (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3448-L3484
- nginx release-1.31.11 http2 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/v2/ngx_http_v2_module.c#L76-L81
- nginx release-1.31.11 listen http2 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_core_module.c#L4345-L4352
- nginx release-1.31.11 ssl_ecdh_curve directive (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L148-L153
- nginx release-1.31.11 ssl_ecdh_curve caller (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L909
- nginx release-1.31.11 ssl tickets (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L926-L931
- nginx release-1.31.11 ssl mtls (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L176-L195
- nginx release-1.31.11 ssl mtls check (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L849-L867
- nginx release-1.31.11 ssl_verify_client values (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L76-L82
- nginx release-1.31.11 headers merge (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L699-L753
- nginx release-1.31.11 add_header list creation (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L854-L862
- nginx release-1.31.11 auth request (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_auth_request_module.c#L135-L182
- nginx release-1.31.11 HTTP status codes (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_request.h#L80-L141
- Authelia v4.39.28 nginx module requirements (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L39-L45
- Authelia v4.39.28 nginx protected locations (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L245-L247
- Authelia v4.39.28 nginx auth_request snippet (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L517-L519
- oauth2-proxy v7.15.6 nginx auth_request integration and `--trusted-proxy-ip` for a localhost Nginx (checked November 2026): https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.6/docs/docs/configuration/integrations/nginx.md#L16-L29
- oauth2-proxy v7.15.5 release notes, critical advisory GHSA-wr5q-7wxw-x568 and its fix notes (read for the v7.15.6 basis, checked November 2026): https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.5
- Cloudflare Access web applications (unversioned page, checked October 2026): https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/
- nginx release-1.31.11 ngx_ssl_ecdh_curve setup (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1762-L1804
- nginx release-1.31.11 ticket rotation (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L5125-L5133
- Apache httpd 2.4.69 htpasswd (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L128
- Apache httpd 2.4.69 bcrypt default (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45
- Apache httpd 2.4.69 bcrypt use (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L290-L295
- Apache httpd 2.4.69 bcrypt cost (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L382
- Debian apache2 2.4.69-1 `apache2-utils` package description listing htpasswd (checked October 2026): https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/control#L92-101
- Debian apache2 packaging version 2.4.69-1 (checked October 2026): https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/changelog#L1
- OWASP Password Storage Cheat Sheet at commit 72865b1e (checked October 2026): https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13
- nginx ssl_ecdh_curve default and ngx_ssl_ecdh_curve, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22 ; https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803
- nginx ssl_ecdh_curve merge and HTTP SSL setup order, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728 ; https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967
- nginx ngx_ssl_ecdh_curve curve-list and single-curve branches, at release-1.31.11 (checked January 2027): https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818
- nginx release page, release-1.31.11, security fixes also in 1.30.9 (checked January 2027): https://github.com/nginx/nginx/releases/tag/release-1.31.11


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- nginx-source: nginx source (release-1.31.11)
- ng: nginx documentation (unknown)
- certbot: Certbot nginx configurator (v2.3.0)
- authelia: Authelia nginx integration (v4.39.28)
- oauth2-proxy: oauth2-proxy nginx integration (v7.15.6)
- cloudflare-access: Cloudflare Access web applications (unknown)
- httpd: Apache httpd source (2.4.69)
- debian-apache2: Debian apache2 packaging (2.4.69-1)
- policy: Mozilla TLS policy (unknown)
- hsts: HSTS specification (RFC 6797)
- owasp: OWASP Password Storage Cheat Sheet (commit 72865b1e)
- nginx-pqc-source: nginx post-quantum curve source (release-1.31.11)
- nginx-release: nginx release page (release-1.31.11)

Claims (full source mapping in the JSON block below):

- certbot (REASONED; ng, certbot): The guide says certbot --nginx edits the server block; certificate acquisition is delegated to the linked certificate guides.
- tls (REASONED; ng): 443 IPv4/IPv6 TLS uses certificate chain and private key, TLSv1.2/TLSv1.3 and ssl_prefer_server_ciphers off.
- http2 (REASONED; ng, nginx-source): At nginx release-1.31.11, http2 on is the HTTP/2 module directive; nginx 1.25.1 introduced it and deprecated the older listen 443 ssl http2 parameter.
- tokens (REASONED; ng): server_tokens off suppresses nginx version in headers and error pages.
- hsts (REASONED; ng, hsts, nginx-source): Send HSTS only after HTTPS works; includeSubDomains commits every subdomain for max-age.
- hsts-inheritance (REASONED; ng, nginx-source): At nginx release-1.31.11, with the default add_header_inherit on, a location with its own add_header directives replaces the enclosing level's add_header list. The merge mode appends the enclosing list, and off skips inheritance. The always parameter changes response-code coverage.
- proxy (REASONED; ng): Proxy to loopback 127.0.0.1:3000 and set Host, X-Forwarded-For, X-Forwarded-Proto and X-Forwarded-Host.
- forwarded-host (REASONED; ng): Guide advice: overwrite X-Forwarded-Host. Client-set values otherwise pass upstream.
- cipher-policy (REASONED; ng, policy): Use Mozilla for explicit cipher policy; retain the stated protocol floor.
- tickets (REASONED; ng, nginx-source): At nginx release-1.31.11, ssl_session_tickets defaults on; nginx 1.23.2 introduced automatic ticket-key rotation with a shared ssl_session_cache.
- redirect (REASONED; ng): Port 80 on IPv4/IPv6 redirects with 301; a default server reflecting $host can redirect unmatched hosts off-site, so use 444 or a canonical host.
- password-file (REASONED; ng, httpd, owasp, debian-apache2): At httpd 2.4.69, htpasswd -B selects bcrypt, bare -B uses cost 5, and -C sets the cost; the OWASP cheat sheet at commit 72865b1e recommends at least 10 for legacy bcrypt. Debian apache2 2.4.69-1 packages htpasswd in apache2-utils.
- basic (REASONED; ng): auth_basic and auth_basic_user_file gate the existing proxied location over TLS. Guide advice: preserve its forwarded headers.
- mtls (REASONED; ng, nginx-source): At nginx release-1.31.11, ssl_verify_client on with ssl_client_certificate or ssl_trusted_certificate configures trusted client-certificate verification.
- mfa (REASONED; ng, authelia, oauth2-proxy, cloudflare-access, nginx-source): At nginx release-1.31.11, auth_request allows 2xx authentication subresponses and returns 401/403; Authelia v4.39.28 and oauth2-proxy v7.15.6 document nginx auth_request integration, and Cloudflare Access documents protecting self-hosted web applications; the nginx source cited here does not cover those integrations. MFA is this guide's requirement; whether a given installation enforces it depends on its configured portal or Access policy (this guide's assessment).
- oauth2-proxy-client-ip (REASONED; oauth2-proxy): oauth2-proxy v7.15.6 says to set --trusted-proxy-ip=127.0.0.1/32 when Nginx connects from localhost; the v7.15.5 release notes list critical advisory GHSA-wr5q-7wxw-x568, an authentication bypass via spoofed client-IP headers, as fixed in that release, and say that an unset --trusted-proxy-ip trusts all source addresses.
- body-limit (REASONED; ng): client_max_body_size defaults to 1m; 10m rejects larger bodies with 413, and 0 disables the check.
- rate-limit (REASONED; ng): Per-address limit_req uses a 10r/s zone, burst 20 and nodelay; rejection status defaults to 503.
- connection-limit (REASONED; ng): limit_conn apiconn 10 caps concurrent connections per client address; it can also return 503.
- location-auth (REASONED; ng): Keep limits in the authenticated location; sibling locations do not inherit its auth or proxy headers. Repeat auth or inherit it from server; auth_basic off is deliberate.
- read-timeout (REASONED; ng): proxy_read_timeout 60s limits gaps between upstream reads, not total response duration; active streams can continue indefinitely.
- client-address (REASONED; ng): At a direct edge trust the appended last X-Forwarded-For entry; behind a CDN, recover the client with trusted set_real_ip_from and real_ip_header before per-client limits.
- verify-config (REASONED; ng): Guide advice: run nginx -t before reload. No configuration-test outcome is recorded.
- verify-redirect (REASONED; ng): Guide advice: HTTP should return 301 with an HTTPS Location.
- verify-tls (REASONED; ng): HTTPS must validate without -k; TLS 1.1-only rejection must be protocol_version, not a generic/local failure; test TLS 1.0 separately.
- verify-auth (REASONED; ng): An open path may return 200; the protected path must reject no credentials with 401/403, and valid credentials reach the app rather than 401.
- verify-size (REASONED; ng): Authenticated 9M succeeds normally only after raising the 1m default; 11M returns 413. Disable the check with 0 in isolation to distinguish backend refusal.
- verify-rate (REASONED; ng): Concurrent unauthenticated probes exercise pre-auth limits; 503 does not identify the limiter. Guide advice: compare both off and each alone with measured arrival rate.
- verify-backend (REASONED; ng): Guide advice: inspect every listener. Direct public access to backend 3000 bypasses proxy TLS/auth even when front-door probes pass.
- pqc-kex (REASONED; nginx-pqc-source): At nginx release-1.31.11, a block without ssl_ecdh_curve inherits its enclosing level's value and only then defaults to auto, which with the curve-list API leaves the group list untouched; other values go to SSL_CTX_set1_curves_list, ssl_conf_command applies later; keep hybrid (recommended, not required) or pure ML-KEM (approved) groups enabled.
- release (REASONED; nginx-release): Run nginx 1.31.11 or later on the 1.31 branch, and 1.30.9 or later on 1.30 or on an older branch without a fixed package: both fix the same six security flaws, one of which (CVE-2026-141128) can crash a worker process on TLS 1.3 connections. 1.31.10 lacks the fixes; a distribution package can carry them under an older number.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "622036e0b013bb707cd1012f3fe5b9ff02d6ec0e511fa0972952304cab97994b",
  "components": {
    "nginx-source": {
      "name": "nginx source",
      "basis": "release-1.31.11",
      "sources": {
        "s7bb60640f409": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L926-L931",
        "s44f7ac544ff6": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L176-L195",
        "s73e8390bd32f": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L849-L867",
        "sa0b4b0399f2d": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L76-L82",
        "sc326fc37910e": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L5125-L5133",
        "s32a751d1dff7": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L247-L249",
        "s8e30a0741df0": "https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3179-L3189",
        "s0257a8ed8d98": "https://github.com/nginx/nginx/blob/release-1.31.11/docs/xml/nginx/changes.xml#L3448-L3484",
        "s8b69f96f46b7": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/v2/ngx_http_v2_module.c#L76-L81",
        "s1a7c48325083": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_core_module.c#L4345-L4352",
        "sb8a5c24b9a0e": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L699-L753",
        "sdc93f5278393": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_headers_filter_module.c#L854-L862",
        "s0b2004b773be": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_auth_request_module.c#L135-L182",
        "seacf57275cf9": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/ngx_http_request.h#L80-L141"
      }
    },
    "ng": {
      "name": "nginx documentation",
      "basis": "unknown",
      "sources": {
        "s6a0728ca7609": "https://nginx.org/en/docs/http/configuring_https_servers.html",
        "s40bdf1af1596": "https://nginx.org/en/docs/http/ngx_http_core_module.html",
        "sb3bee9429629": "https://nginx.org/en/docs/http/ngx_http_limit_req_module.html",
        "sddc43aac8779": "https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html",
        "sf3430c5a0b22": "https://nginx.org/en/docs/http/ngx_http_proxy_module.html",
        "sf32ce2956917": "https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html",
        "sddacc1191f5f": "https://nginx.org/en/docs/http/ngx_http_realip_module.html"
      }
    },
    "certbot": {
      "name": "Certbot nginx configurator",
      "basis": "v2.3.0",
      "sources": {
        "s3a02bfe1d7ad": "https://github.com/certbot/certbot/blob/v2.3.0/certbot-nginx/certbot_nginx/_internal/configurator.py#L711"
      }
    },
    "authelia": {
      "name": "Authelia nginx integration",
      "basis": "v4.39.28",
      "sources": {
        "s279cd6449b53": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L39-L45",
        "sdf01968ab996": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L245-L247",
        "s237ae14bbb4a": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L517-L519"
      }
    },
    "oauth2-proxy": {
      "name": "oauth2-proxy nginx integration",
      "basis": "v7.15.6",
      "sources": {
        "s29777d295c56": "https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.6/docs/docs/configuration/integrations/nginx.md#L16-L29",
        "s85b199e72a39": "https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.5"
      }
    },
    "cloudflare-access": {
      "name": "Cloudflare Access web applications",
      "basis": "unknown",
      "sources": {
        "sfe56578bedf4": "https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/"
      }
    },
    "httpd": {
      "name": "Apache httpd source",
      "basis": "2.4.69",
      "sources": {
        "s309ecdd34379": "https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L128",
        "sf711558bdf3c": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45",
        "s1c1a101a70e7": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L290-L295",
        "s4482c55d79a2": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L382"
      }
    },
    "debian-apache2": {
      "name": "Debian apache2 packaging",
      "basis": "2.4.69-1",
      "sources": {
        "sc2a26b3a7af5": "https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/control#L92-101",
        "s62f6ed2866ab": "https://salsa.debian.org/apache-team/apache2/-/blob/fc6e58fa5248fc058591097c94ac8fde34283519/debian/changelog#L1"
      }
    },
    "policy": {
      "name": "Mozilla TLS policy",
      "basis": "unknown",
      "sources": {
        "s529b0eabe2ed": "https://ssl-config.mozilla.org/"
      }
    },
    "hsts": {
      "name": "HSTS specification",
      "basis": "RFC 6797",
      "sources": {
        "s3f5af5f440f9": "https://www.rfc-editor.org/rfc/rfc6797.html#section-6.1.2"
      }
    },
    "owasp": {
      "name": "OWASP Password Storage Cheat Sheet",
      "basis": "commit 72865b1e",
      "sources": {
        "s4531e65b6502": "https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13"
      }
    },
    "nginx-pqc-source": {
      "name": "nginx post-quantum curve source",
      "basis": "release-1.31.11",
      "sources": {
        "s40a1f7fe32c2": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L22",
        "s66d52991ed2e": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L727-L728",
        "sbe020d11c1c0": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1774-L1803",
        "sb44518d6c346": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1763-L1818",
        "s85ec84f909c7": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L967",
        "sa87cf1ef3e79": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L148-L153",
        "s68908976cbc1": "https://github.com/nginx/nginx/blob/release-1.31.11/src/http/modules/ngx_http_ssl_module.c#L907-L909",
        "sfb43d13f3e9a": "https://github.com/nginx/nginx/blob/release-1.31.11/src/event/ngx_event_openssl.c#L1762-L1804"
      }
    },
    "nginx-release": {
      "name": "nginx release page",
      "basis": "release-1.31.11",
      "sources": {
        "sdcddb8122e60": "https://github.com/nginx/nginx/releases/tag/release-1.31.11"
      }
    }
  },
  "claims": {
    "certbot": {"text": "The guide says certbot --nginx edits the server block; certificate acquisition is delegated to the linked certificate guides.", "components": ["ng", "certbot"], "sources": ["ng:s6a0728ca7609", "certbot:s3a02bfe1d7ad"], "status": "REASONED"},
    "tls": {"text": "443 IPv4/IPv6 TLS uses certificate chain and private key, TLSv1.2/TLSv1.3 and ssl_prefer_server_ciphers off.", "components": ["ng"], "sources": ["ng:s6a0728ca7609"], "status": "REASONED"},
    "http2": {"text": "At nginx release-1.31.11, http2 on is the HTTP/2 module directive; nginx 1.25.1 introduced it and deprecated the older listen 443 ssl http2 parameter.", "components": ["ng", "nginx-source"], "sources": ["ng:s40bdf1af1596", "nginx-source:s8e30a0741df0", "nginx-source:s8b69f96f46b7", "nginx-source:s1a7c48325083"], "status": "REASONED"},
    "tokens": {"text": "server_tokens off suppresses nginx version in headers and error pages.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED"},
    "hsts": {"text": "Send HSTS only after HTTPS works; includeSubDomains commits every subdomain for max-age.", "components": ["ng", "hsts", "nginx-source"], "sources": ["ng:s6a0728ca7609", "hsts:s3f5af5f440f9", "nginx-source:s32a751d1dff7"], "status": "REASONED"},
    "hsts-inheritance": {"text": "At nginx release-1.31.11, with the default add_header_inherit on, a location with its own add_header directives replaces the enclosing level's add_header list. The merge mode appends the enclosing list, and off skips inheritance. The always parameter changes response-code coverage.", "components": ["ng", "nginx-source"], "sources": ["ng:s40bdf1af1596", "nginx-source:s32a751d1dff7", "nginx-source:sb8a5c24b9a0e", "nginx-source:sdc93f5278393"], "status": "REASONED"},
    "proxy": {"text": "Proxy to loopback 127.0.0.1:3000 and set Host, X-Forwarded-For, X-Forwarded-Proto and X-Forwarded-Host.", "components": ["ng"], "sources": ["ng:sf3430c5a0b22"], "status": "REASONED"},
    "forwarded-host": {"text": "Guide advice: overwrite X-Forwarded-Host. Client-set values otherwise pass upstream.", "components": ["ng"], "sources": ["ng:sf3430c5a0b22"], "status": "REASONED"},
    "cipher-policy": {"text": "Use Mozilla for explicit cipher policy; retain the stated protocol floor.", "components": ["ng", "policy"], "sources": ["ng:s6a0728ca7609", "policy:s529b0eabe2ed"], "status": "REASONED"},
    "tickets": {"text": "At nginx release-1.31.11, ssl_session_tickets defaults on; nginx 1.23.2 introduced automatic ticket-key rotation with a shared ssl_session_cache.", "components": ["ng", "nginx-source"], "sources": ["ng:s6a0728ca7609", "nginx-source:s7bb60640f409", "nginx-source:s0257a8ed8d98", "nginx-source:sc326fc37910e"], "status": "REASONED"},
    "redirect": {"text": "Port 80 on IPv4/IPv6 redirects with 301; a default server reflecting $host can redirect unmatched hosts off-site, so use 444 or a canonical host.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED"},
    "password-file": {"text": "At httpd 2.4.69, htpasswd -B selects bcrypt, bare -B uses cost 5, and -C sets the cost; the OWASP cheat sheet at commit 72865b1e recommends at least 10 for legacy bcrypt. Debian apache2 2.4.69-1 packages htpasswd in apache2-utils.", "components": ["ng", "httpd", "owasp", "debian-apache2"], "sources": ["ng:sf32ce2956917", "debian-apache2:sc2a26b3a7af5", "debian-apache2:s62f6ed2866ab", "httpd:s309ecdd34379", "httpd:sf711558bdf3c", "httpd:s1c1a101a70e7", "httpd:s4482c55d79a2", "owasp:s4531e65b6502"], "status": "REASONED"},
    "basic": {"text": "auth_basic and auth_basic_user_file gate the existing proxied location over TLS. Guide advice: preserve its forwarded headers.", "components": ["ng"], "sources": ["ng:sf32ce2956917", "ng:sf3430c5a0b22"], "status": "REASONED"},
    "mtls": {"text": "At nginx release-1.31.11, ssl_verify_client on with ssl_client_certificate or ssl_trusted_certificate configures trusted client-certificate verification.", "components": ["ng", "nginx-source"], "sources": ["ng:s6a0728ca7609", "nginx-source:s44f7ac544ff6", "nginx-source:s73e8390bd32f", "nginx-source:sa0b4b0399f2d"], "status": "REASONED"},
    "mfa": {"text": "At nginx release-1.31.11, auth_request allows 2xx authentication subresponses and returns 401/403; Authelia v4.39.28 and oauth2-proxy v7.15.6 document nginx auth_request integration, and Cloudflare Access documents protecting self-hosted web applications; the nginx source cited here does not cover those integrations. MFA is this guide's requirement; whether a given installation enforces it depends on its configured portal or Access policy (this guide's assessment).", "components": ["ng", "authelia", "oauth2-proxy", "cloudflare-access", "nginx-source"], "sources": ["ng:sf32ce2956917", "nginx-source:s0b2004b773be", "nginx-source:seacf57275cf9", "authelia:s279cd6449b53", "authelia:sdf01968ab996", "authelia:s237ae14bbb4a", "oauth2-proxy:s29777d295c56", "cloudflare-access:sfe56578bedf4"], "status": "REASONED"},
    "oauth2-proxy-client-ip": {"text": "oauth2-proxy v7.15.6 says to set --trusted-proxy-ip=127.0.0.1/32 when Nginx connects from localhost; the v7.15.5 release notes list critical advisory GHSA-wr5q-7wxw-x568, an authentication bypass via spoofed client-IP headers, as fixed in that release, and say that an unset --trusted-proxy-ip trusts all source addresses.", "components": ["oauth2-proxy"], "sources": ["oauth2-proxy:s29777d295c56", "oauth2-proxy:s85b199e72a39"], "status": "REASONED"},
    "body-limit": {"text": "client_max_body_size defaults to 1m; 10m rejects larger bodies with 413, and 0 disables the check.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED"},
    "rate-limit": {"text": "Per-address limit_req uses a 10r/s zone, burst 20 and nodelay; rejection status defaults to 503.", "components": ["ng"], "sources": ["ng:sb3bee9429629"], "status": "REASONED"},
    "connection-limit": {"text": "limit_conn apiconn 10 caps concurrent connections per client address; it can also return 503.", "components": ["ng"], "sources": ["ng:sddc43aac8779"], "status": "REASONED"},
    "location-auth": {"text": "Keep limits in the authenticated location; sibling locations do not inherit its auth or proxy headers. Repeat auth or inherit it from server; auth_basic off is deliberate.", "components": ["ng"], "sources": ["ng:sf32ce2956917", "ng:s40bdf1af1596", "ng:sf3430c5a0b22"], "status": "REASONED"},
    "read-timeout": {"text": "proxy_read_timeout 60s limits gaps between upstream reads, not total response duration; active streams can continue indefinitely.", "components": ["ng"], "sources": ["ng:sf3430c5a0b22"], "status": "REASONED"},
    "client-address": {"text": "At a direct edge trust the appended last X-Forwarded-For entry; behind a CDN, recover the client with trusted set_real_ip_from and real_ip_header before per-client limits.", "components": ["ng"], "sources": ["ng:sf3430c5a0b22", "ng:sddacc1191f5f", "ng:sb3bee9429629", "ng:sddc43aac8779"], "status": "REASONED"},
    "verify-config": {"text": "Guide advice: run nginx -t before reload. No configuration-test outcome is recorded.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "Guide advice: HTTP should return 301 with an HTTPS Location.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED", "verify": [1]},
    "verify-tls": {"text": "HTTPS must validate without -k; TLS 1.1-only rejection must be protocol_version, not a generic/local failure; test TLS 1.0 separately.", "components": ["ng"], "sources": ["ng:s6a0728ca7609"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "An open path may return 200; the protected path must reject no credentials with 401/403, and valid credentials reach the app rather than 401.", "components": ["ng"], "sources": ["ng:sf32ce2956917"], "status": "REASONED", "verify": [1]},
    "verify-size": {"text": "Authenticated 9M succeeds normally only after raising the 1m default; 11M returns 413. Disable the check with 0 in isolation to distinguish backend refusal.", "components": ["ng"], "sources": ["ng:s40bdf1af1596"], "status": "REASONED", "verify": [1]},
    "verify-rate": {"text": "Concurrent unauthenticated probes exercise pre-auth limits; 503 does not identify the limiter. Guide advice: compare both off and each alone with measured arrival rate.", "components": ["ng"], "sources": ["ng:sb3bee9429629", "ng:sddc43aac8779", "ng:sf32ce2956917"], "status": "REASONED", "verify": [1]},
    "verify-backend": {"text": "Guide advice: inspect every listener. Direct public access to backend 3000 bypasses proxy TLS/auth even when front-door probes pass.", "components": ["ng"], "sources": ["ng:sf3430c5a0b22"], "status": "REASONED", "verify": [1]},
    "pqc-kex": {"text": "At nginx release-1.31.11, a block without ssl_ecdh_curve inherits its enclosing level's value and only then defaults to auto, which with the curve-list API leaves the group list untouched; other values go to SSL_CTX_set1_curves_list, ssl_conf_command applies later; keep hybrid (recommended, not required) or pure ML-KEM (approved) groups enabled.", "components": ["nginx-pqc-source"], "sources": ["nginx-pqc-source:s40a1f7fe32c2", "nginx-pqc-source:s66d52991ed2e", "nginx-pqc-source:sbe020d11c1c0", "nginx-pqc-source:sb44518d6c346", "nginx-pqc-source:s85ec84f909c7", "nginx-pqc-source:sa87cf1ef3e79", "nginx-pqc-source:s68908976cbc1", "nginx-pqc-source:sfb43d13f3e9a"], "status": "REASONED"},
    "release": {"text": "Run nginx 1.31.11 or later on the 1.31 branch, and 1.30.9 or later on 1.30 or on an older branch without a fixed package: both fix the same six security flaws, one of which (CVE-2026-141128) can crash a worker process on TLS 1.3 connections. 1.31.10 lacks the fixes; a distribution package can carry them under an older number.", "components": ["nginx-release"], "sources": ["nginx-release:sdcddb8122e60"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
