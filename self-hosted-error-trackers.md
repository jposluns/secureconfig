# Self-hosted error trackers: Sentry and GlitchTip

Sentry and GlitchTip are error trackers: apps send them crash reports with stack traces and request details. This guide helps your AI assistant configure an instance securely, including a loopback bind behind a TLS proxy, open sign-up off (GlitchTip ships it on), required MFA, and unpublished backing stores.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/self-hosted-error-trackers.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Sentry and self-hosted distribution 26.12.1, Sentry prior-release frontend-migrated reference 26.8.0, Sentry self-hosted release notes 26.11.0, Sentry self-hosted prior release 26.10.1, and GlitchTip backend v6.2.6; 3 further sources carry no recorded version. Metadata reviewed 2026-12-19; documentation checked September 2026. The guide records 24 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

An error tracker exists to collect what your application would otherwise hide: stack traces, the source lines around each frame, request bodies and headers, environment variables, release and server names, and whatever user context the SDK attaches. That makes an exposed tracker one of the richest leaks in a deployment, because it aggregates secrets, tokens, and personal data that were never meant to leave the app, and it does so in a searchable UI. The two common self-hosted choices behave differently at their most important default, so the guide takes them one at a time. [fronting-auth.md](fronting-auth.md) is the reverse-proxy pattern both rely on for TLS, [secrets.md](secrets.md) covers the signing keys, and [mfa.md](mfa.md) is the account layer. Values below are illustrative; replace them.

One thing both share: the DSN a client uses to send events is a public, client-side key by design, not a secret. It authorizes event submission and nothing else, so finding one in shipped JavaScript is expected and is not the exposure this guide is about. The exposure is the tracker's own web and API, and the data they hold.

## Sentry

This section follows Sentry self-hosted 26.12.1. [Its release notes](https://github.com/getsentry/self-hosted/releases/tag/26.12.1) say that this release patches GHSA-x792-wfg4-r4jr, an SSRF in Symbolicator, and: "If you are running 26.12.0 or 26.4.2, please upgrade as soon as possible." They add that if you can't upgrade right away, the advisory lists workarounds. This guide has not read the advisory, so it does not say which releases it affects.

An upgrade to 26.12.1 from 26.10.1 or earlier passes 26.11.0, and [the 26.11.0 release notes](https://github.com/getsentry/self-hosted/releases/tag/26.11.0) say: "Make sure to update the value of `SENTRY_TSDB` on your `sentry/sentry.conf.py`." They point to the 26.10.1 to 26.11.0 diff for more information and list #4603, "Use SnubaTSDB in the example config". The bundled `sentry/sentry.conf.example.py` at 26.12.1 sets `SENTRY_TSDB = "sentry.tsdb.snuba.SnubaTSDB"` (line 227). This guide has not read that diff, so compare the value in your own `sentry/sentry.conf.py` with the shipped example when you upgrade.

That upgrade has a host prerequisite too. [The same 26.11.0 notes](https://github.com/getsentry/self-hosted/releases/tag/26.11.0) are headed "Bumping ClickHouse to 26.8 requires AVX2", and say the newer ClickHouse release "requires the host CPU to support the AVX1 and AVX2 instruction sets on x86 platforms" and may be a blocker on CPUs released before 2013. Before you upgrade, run their check on a Linux host, `grep 'avx2' /proc/cpuinfo`: they say empty output means you will need to upgrade your machine before you can run this release. They add that on a non-Linux host or inside some virtualized environments `/proc/cpuinfo` may not be available or reliable, so check your platform's documentation for an equivalent. They also call backing up your ClickHouse data before a major version bump a good idea, not strictly required but "cheap insurance".

The `getsentry/self-hosted` Docker Compose distribution fronts the web and API with a bundled nginx. Its published port comes from `SENTRY_BIND` in `.env`, which ships as `SENTRY_BIND=9000` (a bare port), so Docker publishes nginx's container port 80 on `0.0.0.0:9000` and the instance answers on every interface. Bind it to loopback and let your own proxy terminate TLS in front:

```ini
# .env
SENTRY_BIND=127.0.0.1:9000
```

Everything else in the Compose file (the web and relay processes, PostgreSQL and its pgbouncer pooler, Redis, Kafka, SeaweedFS, and the ClickHouse and Snuba services) gets no published port of its own. The bundled nginx does reach two of them: it proxies `/api/store/`, `/api/<project id>/` and `/api/0/relays/` to relay, serves `/js-sdk/` from its own `/var/www/` root, and proxies every other path to web, so an outer proxy that forwards only some paths breaks event intake. For `/js-sdk/` it sends `Access-Control-Allow-Origin *` to mimic the upstream Sentry CDN, and the comment beside it recommends, for security reasons, changing that value to your Sentry URL (in most cases the same as `system.url-prefix`). Keep the backing stores unpublished, because they hold the same event data behind nothing meant for a public boundary: PostgreSQL trusts every connection (`POSTGRES_HOST_AUTH_METHOD` is `trust`, so no authentication), SeaweedFS uses the fixed `sentry` key pair the Compose file sets, and ClickHouse gets a bind-mounted `clickhouse/default-password.xml` whose content this guide has not read. The pgbouncer pooler in front of PostgreSQL sets `AUTH_TYPE: trust` as well (Compose line 190). Self-hosted 26.12.1 pins the PostgreSQL image `postgres:18.7-trixie` (Compose line 164), and its Compose file still sets that `trust` method at line 172. ClickHouse has a further reason: [the self-hosted 26.11.0 release notes](https://github.com/getsentry/self-hosted/releases/tag/26.11.0) say ClickHouse is affected by CVE-2026-116366, a vulnerability that could allow an unauthenticated user with network access to execute arbitrary code on the ClickHouse Server. They say ClickHouse fixed it in v26.10.3.7 but that the upstream project has not backported the fix to the 25.x line, which they call an upstream decision, so self-hosted moved to the newer ClickHouse 26.8 release. Self-hosted 26.10.1 pins `altinity/clickhouse-server:25.8.28.10001.altinitystable` ([Compose line 242](https://github.com/getsentry/self-hosted/blob/26.10.1/docker-compose.yml#L242)); this guide has not read what older releases pin, nor whether the ClickHouse 26.8.36.3 image that 26.12.1 pins carries the fix, so do not publish ClickHouse at any release.

Registration is off by default: `auth.allow-registration` defaults to `False`, so an exposed instance does not by itself let a stranger create an account. Do not turn it on for an internet-facing tracker, and create the first administrator with the superuser flag set explicitly (a plain `createuser` prompts for superuser and defaults to no):

```bash
docker compose run --rm web createuser --superuser
```

Set the rest in `sentry/config.yml`, and generate the signing key rather than copying one:

```yaml
system.url-prefix: "https://sentry.example.com"
auth.allow-registration: false
# system.secret-key: generate once with `sentry config generate-secret-key`, keep it out of version control
```

The bundled `sentry/sentry.conf.example.py` offers a second route for the key: when `SENTRY_SYSTEM_SECRET_KEY` is set in `.env` or `.env.custom`, it copies that value into `system.secret-key`. The distribution's `.env` is a tracked file of its repository, so a key written there sits in your checkout. Use one route, keep the key out of version control, and do not assume which route wins if both are set. The same `.env` also ships `LAUNCHPAD_RPC_SHARED_SECRET=supersecret` (line 7), which the Compose file passes to the Sentry services and to Launchpad (lines 94 and 659). That is a published default, so replace it with a generated value of your own; this guide has not read how Launchpad uses it.

Because your proxy terminates TLS, Sentry has to be told it is behind HTTPS, or its session and CSRF cookies are never marked secure. The bundled `sentry/sentry.conf.example.py` ships the relevant settings commented out; enable them in `sentry/sentry.conf.py`:

```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SOCIAL_AUTH_REDIRECT_IS_HTTPS = True
```

The same file ships a commented `CSRF_TRUSTED_ORIGINS` example for access through a reverse proxy, and that example also lists a plaintext `http://127.0.0.1:9000` origin. If you set it, list only the public HTTPS origins your users reach, with any custom port.

One catch is specific to the bundled stack: its own nginx sets `proxy_set_header X-Forwarded-Proto $scheme`, which overwrites whatever an outer proxy sent, so if you add a TLS proxy in front of nginx on `9000` it forwards `http` and Sentry still sees plaintext. Either terminate TLS at the bundled nginx itself, or propagate the real scheme through it, and verify the scheme Sentry actually receives rather than assuming the header setting alone took effect.

Enforce member MFA and data scrubbing at the organization level (an authenticated API call, or the same fields in the org settings UI): `require2FA`, `dataScrubber`, `dataScrubberDefaults`, and `scrubIPAddresses`. Scrubbing matters precisely because the tracker ingests request data, so redacting passwords, tokens, and IPs at intake reduces what a later exposure leaks.

The file setting is authoritative for this option: `auth.allow-registration` is a prioritize-disk option, so the value in `config.yml` wins over any value stored in the database, not the other way around. Unverified until checked in your deployment: any SSO path that provisions accounts around registration, the full list of auxiliary listeners your compose revision publishes, and the effective scrubbing rules.

## GlitchTip

GlitchTip is a single Django application, and its Compose distribution publishes it on port `8000`. Its default is the opposite of Sentry's on the setting that matters most: `ENABLE_USER_REGISTRATION` defaults to `True`, which means an exposed instance offers open self-signup to anyone who reaches it. Close it, and remember the value's own nuance:

```ini
# When True (the default), anyone may self-register; when False, self-signup is disabled
# after the first user exists. Set it False once your accounts are provisioned.
ENABLE_USER_REGISTRATION=False
```

Bind the app to loopback or a private interface and terminate TLS at a reverse proxy, since GlitchTip serves no TLS of its own. Give it a unique `SECRET_KEY` (Django's session and CSRF signing key) and keep it out of version control. GlitchTip has supported two-factor authentication since v1.8; enable it and require it for your users. PostgreSQL and the optional Valkey or Redis are internal services; do not publish them.

Unverified until checked: the exact host bind in your Compose sample, whether MFA is enforced rather than merely available in your version, and whether any single-sign-on you add carries its own registration path around `ENABLE_USER_REGISTRATION`.

## Shared exposures

- **The event data itself.** Both tools store stack traces with source context, request payloads, and user identifiers. An exposed backing store is reachable with no credentials at all, as Sentry's PostgreSQL is because it trusts every connection, or with the credentials the compose ships and expects on its internal network, so publishing it is a direct disclosure of every event it holds. An exposed web or API discloses to the degree an attacker can authenticate to it, which is why the registration default and the intake scrubbing both matter. Scrub at intake and keep the stores private.
- **Open registration.** GlitchTip ships it on; Sentry ships it off. What a self-registered stranger then reaches differs by tool. Through Sentry 26.8.0, single-organization mode added a new sign-up without a pending invitation to the default organization, and at 26.10.1 this moved to the frontend and is unverified here. At GlitchTip backend v6.2.6 [the login signal](https://gitlab.com/glitchtip/glitchtip-backend/-/blob/v6.2.6/apps/users/signals.py#L16-45) adds a user with a linked social provider to an organization linked to that provider on login, with the first member of a memberless organization becoming owner. Confirm your own membership and project permissions rather than assuming a new account has none or all. Confirm the live setting rather than trusting the default.
- **The public DSN misread as a secret.** Rotating a DSN does not protect the tracker; authenticating its web and API does. Do not treat a leaked DSN as the incident.
- **Plaintext.** Neither serves TLS natively, so an instance reachable without a terminating proxy sends session cookies and the event UI in the clear.

## Verify (REASONED: listener and backing-store inventory, Sentry/GlitchTip registration, redirect handling, disposable signup, off-host backing-port reachability and HTTP-to-HTTPS routing comparisons follow the cited tracker sources; no live tracker, backing stores, authorized signup fixture or external host. Bash 5.3.9 bash -n accepted both Verify fences. With curl replaced by printf LOCAL_CURL in the complete registration subshell, https://fixture.internal/api/chat reached one marker and exit 0; empty input, original placeholders, set -- without arguments and bad value printed guard diagnostics with exit 2 and no marker. This tests those guards only, not registration, protocol reachability, redirects or TLS; these runs covered earlier forms of both fences, the gate suite's bash -n and ShellCheck 0.11.0 passes cover their current forms, and the stub runs recorded under Listener inventory also cover the inventory's current commands)

REASONED: every probe below is reasoned, not demonstrated: the authoring environment has no container runtime, so the outcomes are derived from the cited vendor sources rather than observed. A redirect to a login page, a 404, or a TLS error is inconclusive, never the fixed state. The bash -n and stub runs recorded in the heading covered both blocks in an earlier form: the inventory then ran `sudo ss -tlnp` at top level, and the registration block took one value and ended with curl's own status. The project's gate suite checks the current form of both blocks with bash -n and ShellCheck 0.11.0, like every block.

### Listener inventory

REASONED: following block; listener expectations follow the cited vendor sources and the guide's cited sudo sudoers manual, secure_path entry; no container runtime is available. The block exits 2 when ss is not installed, 3 when ss fails and otherwise 0, leaving the listeners it prints for you to judge. Where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH, so the `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it. Stub runs of its current commands, made before its comment named SeaweedFS, with stub `ss` and `sudo` commands, exited 0 when `ss` passed, 3 when it failed and 2 when it was missing, in a clean shell and under an inherited `readonly`, `declare -i` and `set -e`. A published ClickHouse port, which the block's comment rules out, matters at every release. Sentry self-hosted 26.10.1 pins a ClickHouse 25.8.28 build ([Compose line 242](https://github.com/getsentry/self-hosted/blob/26.10.1/docker-compose.yml#L242)). [The 26.11.0 release notes](https://github.com/getsentry/self-hosted/releases/tag/26.11.0) say of CVE-2026-116366, which could allow an unauthenticated user with network access to execute arbitrary code on the ClickHouse Server, that the upstream project has not backported the fix to the 25.x line. Whether that Altinity build carries a fix of its own is not established here. Sentry self-hosted 26.12.1 instead pins `clickhouse/clickhouse-server:26.8.36.3` at line 242 of its own Compose file, and whether that image carries the fix is not established here either.

```bash
(                  # a subshell, so the exits below end only the subshell
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  set -- 0         # this block's status: 2 if ss is not installed, 3 if ss fails, otherwise 0, because you judge the listeners it prints
  if sudo ss -tlnp; then :; else   # the tracker's own port only, on a private address: 9000 for Sentry, 8000 for
                                   # GlitchTip; and no PostgreSQL, Redis, Kafka, SeaweedFS, or ClickHouse port published beside it
    echo "sudo ss -tlnp exit $?: the listener inventory failed; inconclusive"; set -- 3
  fi
  echo "block exit $1; the listeners above are not classified, so judge them against the comments yourself"
  exit "$1"
)
```

### Registration and backing-store probe (REASONED: registration and backing-port checks follow the cited Sentry and GlitchTip sources; no container runtime is available)

```bash
# Registration discriminator against the plaintext listener, or a backing-store reachability probe.
# Substitute the URL inside the single quotes on the set -- line, then web for the tracker's web
# listener or store for a backing-store port probed from off-host, and paste the whole block so the
# guard runs; with web, read the body, since an open form and a closed one can both return 200.
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_REGISTER_URL' 'REPLACE_WITH_web_OR_store'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute a full URL on the set -- line above; not probing"; exit 2 ;;
    http://*|https://*) : ;;
    *) echo "expected an http:// or https:// URL; not probing"; exit 2 ;;
  esac
  case "$2" in
    web|store) : ;;
    *) echo "substitute web (the tracker's web listener) or store (a backing-store port, probed from off-host) as the second value on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$2" "${3##*$'\n'}" "${3%$'\n'*}"       # web or store, then curl's exit status and its output
  printf '%s' "$3"
  set -- "$1" "$2" "${3%$'\n'}"
  set -- "$1" "$2" "${3##*$'\n'}"                # web or store, curl's exit status, then its http= exit= err= line
  case "$1:$2:$3" in
    web:0:"http=3"??" "*|web:0:"http=404 "*) echo "for the registration check, a redirect or a 404 is inconclusive, never the fixed state (for Sentry, add -L to follow the redirect to the served login page); the HTTP-to-HTTPS routing check is read from the redirect target, not from this status"; set -- 3 ;;
    web:0:*) echo "unclassified observation: read the body above for a create-account path or signup form"; set -- 0 ;;
    store:7:*) echo "curl exit 7: the connection failed, which includes the refused connection; when err shows a refusal from this vantage, that is the closed, fixed state, and otherwise exit 7 is not proof"; set -- 0 ;;
    store:0:*|store:1:*HTTP/0.9*|store:8:*|store:52:*|store:56:*) echo "FINDING: curl exit $2 after the backing store accepted the connection, so its port is reachable from here"; set -- 1 ;;
    *) echo "curl exit $2: a transport failure or a TLS error is inconclusive; read the err field above"; set -- 3 ;;
  esac
  echo "block exit $1; the body and the err field above are not classified beyond this, so read them yourself"
  exit "$1"
)
```

Point that block, with `web`, at Sentry's `http://tracker.example.com:9000/`: through Sentry 26.8.0, because the bundled config sets `SENTRY_SINGLE_ORGANIZATION`, `/auth/register/` redirects to the organization login, so follow the redirect (add `-L`) to the served login page, where an instance with registration on presents a create-account path and a closed one (the default) does not. At 26.10.1 that page serves a React app and this redirect is unverified, so confirm the registration state from `auth.allow-registration` instead. For GlitchTip's `http://tracker.example.com:8000/`, an instance with `ENABLE_USER_REGISTRATION=True` accepts a new account through its signup, and one set `False` refuses after the first user exists; confirm by attempting a throwaway registration in an operator-controlled test, never against a shared instance. For each backing store, run the same guarded block with `store` against its port from off-host: those ports speak their own protocols, not HTTP, so read the connection outcome in the `exit` and `err` fields (a refused connection is the closed, fixed state; an accepted one is reachable) rather than any HTTP status. With `web`, the block exits 3 for a failed request, a redirect or a `404` and otherwise 0, leaving the body for you to read. With `store`, it exits 0 for curl exit 7, which includes the refused connection and is otherwise not proof. It exits 1 for curl exit 0, 8, 52 or 56, or for exit 1 with `HTTP/0.9` in `err`, curl's documented error for an HTTP/0.9 reply, one with no HTTP status line, such as a reachable Redis can give; curl reports each of these only after the connection was accepted. Any other failure, such as a timeout, which can come before or after the connection, gives 3. The `ss` inventory shows what Docker has published on the host, but a container port can be reachable through Docker's forwarding without a matching host socket, so the off-host probe is what proves it closed. Distinguish the public HTTPS proxy from the direct backend ports, and confirm plain HTTP to the web redirects to that proxy rather than serving the app. Read that routing check from the redirect target, such as the `Location` header that curl prints with `-i`, not from the block's status, which counts any redirect as inconclusive for the registration check. A reachable login page alone proves only that the port is open, not that registration or the backing stores are closed.

## Common mistakes

- Publishing Sentry with the shipped `SENTRY_BIND=9000`, which binds every interface, instead of a loopback address behind a proxy.
- Leaving GlitchTip's `ENABLE_USER_REGISTRATION` at its default `True` on an internet-facing instance, so anyone can self-register.
- Treating a leaked client DSN as the exposure while the tracker's own web and API stay unauthenticated.
- Publishing a backing service (PostgreSQL or Sentry's pgbouncer, Redis, Kafka, SeaweedFS, ClickHouse) beside the tracker, which holds the same event data behind no authentication, only the credentials the Compose file ships, or, for Sentry's ClickHouse, a bind-mounted password file whose content this guide has not read. Sentry self-hosted 26.10.1 also pins a ClickHouse 25.8.28 build ([Compose line 242](https://github.com/getsentry/self-hosted/blob/26.10.1/docker-compose.yml#L242)). [The 26.11.0 release notes](https://github.com/getsentry/self-hosted/releases/tag/26.11.0) say of CVE-2026-116366, which could allow an unauthenticated user with network access to execute arbitrary code on the ClickHouse Server, that "the upstream project has not backported the fix to the 25.x line". Whether that Altinity build carries a fix of its own is not established here. Sentry self-hosted 26.12.1 instead pins `clickhouse/clickhouse-server:26.8.36.3` at line 242 of its own Compose file, and whether that image carries the fix is not established here either.
- Skipping data scrubbing, so secrets and personal data captured in events sit in the tracker in the clear.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Sentry self-hosted Docker Compose at 26.12.1 (`SENTRY_BIND` and nginx at lines 576 and 577, the only `ports:` entry; the Launchpad secret at lines 94 and 659; PostgreSQL and pgbouncer `trust` at 172 and 190; the ClickHouse pin and password file at 242, 256 and 257; SeaweedFS keys at 292 and 293) (checked December 2026): https://github.com/getsentry/self-hosted/blob/26.12.1/docker-compose.yml
- Sentry self-hosted `.env` at 26.12.1 (`SENTRY_BIND=9000` default, lines 8 and 10; `LAUNCHPAD_RPC_SHARED_SECRET=supersecret` default, line 7) (checked December 2026): https://github.com/getsentry/self-hosted/blob/26.12.1/.env
- Sentry server `auth.allow-registration` default `False` and prioritize-disk flag at 26.12.1 (lines 208 to 212; `system.url-prefix` at lines 58 to 64 and `system.secret-key` at line 51) (checked December 2026): https://github.com/getsentry/sentry/blob/26.12.1/src/sentry/options/defaults.py
- Sentry server `createuser` (explicit `--superuser`; the superuser prompt defaults to no at lines 49 and 50) at 26.12.1 (checked December 2026): https://github.com/getsentry/sentry/blob/26.12.1/src/sentry/runner/commands/createuser.py
- Sentry organization update API (`require2FA`, data scrubbing fields): https://docs.sentry.io/api/organizations/update-an-organization/
- Sentry self-hosted bundled configuration at 26.12.1 (`SENTRY_SINGLE_ORGANIZATION` line 65, `SENTRY_SYSTEM_SECRET_KEY` lines 75 to 84, `SENTRY_TSDB` line 227, the commented proxy settings through `SOCIAL_AUTH_REDIRECT_IS_HTTPS` lines 291 to 298, `CSRF_TRUSTED_ORIGINS` lines 462 to 467) (checked December 2026): https://github.com/getsentry/self-hosted/blob/26.12.1/sentry/sentry.conf.example.py
- Sentry DSN explainer (a DSN is public and allows only event submission, not read access): https://docs.sentry.io/concepts/key-terms/dsn-explainer/
- GlitchTip installation (port `8000`, `ENABLE_USER_REGISTRATION` default and behavior): https://glitchtip.com/documentation/install/
- GlitchTip two-factor authentication (available since v1.8): https://glitchtip.com/blog/2021-09-17-glitchtip-1-8/
- [GlitchTip backend v6.2.6 organization membership on login for a user with a linked social account (checked October 2026)](https://gitlab.com/glitchtip/glitchtip-backend/-/blob/v6.2.6/apps/users/signals.py#L16-45).
- [Sentry 26.12.1 secret-key generator command, lines 161 to 164 (checked December 2026)](https://raw.githubusercontent.com/getsentry/sentry/26.12.1/src/sentry/runner/commands/config.py).
- [Sentry self-hosted 26.12.1 bundled nginx forwarded scheme at line 63, `listen 80` at line 79 and the routes at lines 81 to 106, with `/js-sdk/` served from nginx's own root at lines 90 to 95 and its security comment at lines 92 and 93 beside the `Access-Control-Allow-Origin` header at line 94 (checked December 2026)](https://github.com/getsentry/self-hosted/blob/26.12.1/nginx.conf#L63).
- [Sentry self-hosted 26.11.0 release notes, published 2026-11-18 (CVE-2026-116366 in ClickHouse, fixed in v26.10.3.7 and not backported by the upstream project to the 25.x line, and the move to ClickHouse 26.8 with its x86 AVX1 and AVX2 requirement; the `SENTRY_TSDB` upgrade note and #4603) (checked December 2026)](https://github.com/getsentry/self-hosted/releases/tag/26.11.0).
- [Sentry self-hosted 26.12.1 release notes, published 2026-12-18 (the patch for GHSA-x792-wfg4-r4jr, an SSRF in Symbolicator, and the upgrade request to anyone running 26.12.0 or 26.4.2) (checked December 2026)](https://github.com/getsentry/self-hosted/releases/tag/26.12.1).
- [Sentry self-hosted Docker Compose at 26.10.1, the ClickHouse image pin `altinity/clickhouse-server:25.8.28.10001.altinitystable` at line 242 (checked December 2026)](https://github.com/getsentry/self-hosted/blob/26.10.1/docker-compose.yml#L242).
- [Sentry 26.8.0 registration and single-organization membership (checked October 2026)](https://raw.githubusercontent.com/getsentry/sentry/26.8.0/src/sentry/web/frontend/auth_login.py).
- [sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026)](https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655).


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- sentry: Sentry and self-hosted distribution (26.12.1)
- sentry-prev: Sentry prior-release frontend-migrated reference (26.8.0)
- sentry-notes: Sentry self-hosted release notes (26.11.0)
- sentry-prior: Sentry self-hosted prior release (26.10.1)
- glitchtip-backend: GlitchTip backend (v6.2.6)
- sentry-docs: Sentry documentation (unknown)
- glitchtip: GlitchTip documentation (unknown)
- glitchtip-mfa: GlitchTip MFA announcement (unknown)

Claims (full source mapping in the JSON block below):

- dsn (REASONED; sentry-docs): Client DSNs authorize event submission, not reading tracker data.
- sentry-advisory (REASONED; sentry): The Sentry self-hosted 26.12.1 release notes say it patches GHSA-x792-wfg4-r4jr, an SSRF in Symbolicator, and ask anyone running 26.12.0 or 26.4.2 to upgrade as soon as possible. Which other releases the advisory affects is unverified here.
- sentry-bind (REASONED; sentry): SENTRY_BIND=9000 publishes nginx on all interfaces. Guide advice: set 127.0.0.1:9000 behind a TLS proxy.
- sentry-stores (REASONED; sentry, sentry-notes, sentry-prior): Guide advice: leave web, relay and backing stores unpublished. PostgreSQL trusts every connection, SeaweedFS uses a fixed sentry key pair and ClickHouse a bind-mounted password file; none is a public boundary. The 26.11.0 notes say upstream ClickHouse has not backported the CVE-2026-116366 fix to 25.x; whether the 25.8.28 Altinity build 26.10.1 pins has its own fix is not established.
- sentry-registration (REASONED; sentry): auth.allow-registration defaults False. Guide advice: keep it false on an internet-facing tracker.
- sentry-admin (REASONED; sentry): createuser --superuser explicitly creates an administrator; plain createuser defaults its superuser prompt to no.
- sentry-url (REASONED; sentry): Guide advice: set system.url-prefix to the public HTTPS origin.
- sentry-secret (REASONED; sentry): Guide advice: generate system.secret-key once and keep it out of version control. The .env ships LAUNCHPAD_RPC_SHARED_SECRET=supersecret as a default; replace it with a generated value.
- sentry-cookies (REASONED; sentry): Guide advice: enable forwarded scheme/host recognition and secure session/CSRF cookies. Bundled settings are commented out. The bundled example config says that behind a reverse SSL proxy you should enable them.
- sentry-nginx (REASONED; sentry): Bundled nginx overwrites X-Forwarded-Proto with its scheme. Guide advice: terminate TLS there or propagate the real scheme.
- sentry-mfa (REASONED; sentry-docs): Guide advice: enforce organization member MFA with require2FA.
- sentry-scrubbing (REASONED; sentry-docs): Guide advice: use dataScrubber, dataScrubberDefaults and scrubIPAddresses to reduce sensitive intake.
- sentry-precedence (REASONED; sentry, sentry-docs): auth.allow-registration prioritizes config.yml over the database. Guide advice: verify SSO provisioning and effective scrubbing separately.
- glitchtip-port (REASONED; glitchtip): GlitchTip Compose publishes 8000. GlitchTip's install docs say it is highly recommended to configure SSL next. Guide advice: bind privately behind TLS and verify the actual sample host bind.
- glitchtip-registration (REASONED; glitchtip): ENABLE_USER_REGISTRATION defaults True; False disables self-signup after the first user exists.
- glitchtip-secret (REASONED; glitchtip): GlitchTip's install docs list SECRET_KEY set to any random string. Guide advice: use a unique SECRET_KEY for Django signing and keep it out of version control.
- glitchtip-mfa (REASONED; glitchtip-mfa): Two-factor authentication is available since v1.8. Guide advice: confirm enforcement and SSO registration paths in the deployed version.
- glitchtip-stores (REASONED; glitchtip): Guide advice: keep PostgreSQL and optional Valkey or Redis internal.
- membership (REASONED; sentry, sentry-prev, glitchtip-backend): Through Sentry 26.8.0, a single-organization signup without a pending invitation joined the default organization; its 26.10.1 behaviour is unverified since that code moved to the frontend. At GlitchTip backend v6.2.6, on login the signal adds a user with a linked social provider to an organization linked to that provider, with the first member of a memberless organization becoming owner.
- verify-listeners (REASONED; sentry, sentry-notes, sentry-prior, glitchtip): Guide advice: inventory private 9000/8000 and backing ports. Docker forwarding can expose ports without host sockets.
- verify-sentry (REASONED; sentry, sentry-prev): Through Sentry 26.8.0, /auth/register/ redirects to the single-organization login; follow it and inspect the create-account path, since HTTP 200 alone cannot distinguish registration. At 26.10.1 that page serves a React app, so this redirect check is unverified; confirm registration state from the auth.allow-registration setting instead.
- verify-glitchtip (REASONED; glitchtip): On an operator-controlled fixture, signup succeeds with registration True and is refused with False after the first user.
- verify-stores (REASONED; sentry, glitchtip): Guide advice: off-host backing-port probes judge TCP connection outcomes, not HTTP codes; distinguish the public HTTPS proxy and backend ports.
- verify-https (REASONED; sentry, glitchtip): Confirm plaintext web requests redirect to the HTTPS proxy; login pages, 404s and TLS errors do not prove controls.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-09",
  "body_sha256": "ffe87679dd864a4fd6a62472ac86de24f011c0d7e6651c547d297833d7744ed1",
  "components": {
    "sentry": {
      "name": "Sentry and self-hosted distribution",
      "basis": "26.12.1",
      "sources": {
        "s645e1fcbf4e6": "https://github.com/getsentry/self-hosted/blob/26.12.1/docker-compose.yml",
        "sf6e43f83cd81": "https://github.com/getsentry/self-hosted/blob/26.12.1/.env",
        "sa7818be288a1": "https://github.com/getsentry/sentry/blob/26.12.1/src/sentry/options/defaults.py",
        "s830e9388d99c": "https://github.com/getsentry/sentry/blob/26.12.1/src/sentry/runner/commands/createuser.py",
        "sf2c68115ce73": "https://github.com/getsentry/self-hosted/blob/26.12.1/sentry/sentry.conf.example.py",
        "s8e1385602349": "https://raw.githubusercontent.com/getsentry/sentry/26.12.1/src/sentry/runner/commands/config.py",
        "sd3d6760c1e32": "https://github.com/getsentry/self-hosted/blob/26.12.1/nginx.conf#L63",
        "s3c7e792e80ee": "https://github.com/getsentry/self-hosted/releases/tag/26.12.1"
      }
    },
    "sentry-prev": {
      "name": "Sentry prior-release frontend-migrated reference",
      "basis": "26.8.0",
      "sources": {
        "se4a92c571e6f": "https://raw.githubusercontent.com/getsentry/sentry/26.8.0/src/sentry/web/frontend/auth_login.py"
      }
    },
    "sentry-notes": {
      "name": "Sentry self-hosted release notes",
      "basis": "26.11.0",
      "sources": {
        "s569dab00578d": "https://github.com/getsentry/self-hosted/releases/tag/26.11.0"
      }
    },
    "sentry-prior": {
      "name": "Sentry self-hosted prior release",
      "basis": "26.10.1",
      "sources": {
        "s3309f27627ac": "https://github.com/getsentry/self-hosted/blob/26.10.1/docker-compose.yml#L242"
      }
    },
    "glitchtip-backend": {
      "name": "GlitchTip backend",
      "basis": "v6.2.6",
      "sources": {
        "s32daf6ef6011": "https://gitlab.com/glitchtip/glitchtip-backend/-/blob/v6.2.6/apps/users/signals.py#L16-45"
      }
    },
    "sentry-docs": {
      "name": "Sentry documentation",
      "basis": "unknown",
      "sources": {
        "see399d43779f": "https://docs.sentry.io/api/organizations/update-an-organization/",
        "s5e15f3959620": "https://docs.sentry.io/concepts/key-terms/dsn-explainer/"
      }
    },
    "glitchtip": {
      "name": "GlitchTip documentation",
      "basis": "unknown",
      "sources": {
        "scaee058a19e4": "https://glitchtip.com/documentation/install/"
      }
    },
    "glitchtip-mfa": {
      "name": "GlitchTip MFA announcement",
      "basis": "unknown",
      "sources": {
        "sb4f6be6e6b48": "https://glitchtip.com/blog/2021-09-17-glitchtip-1-8/"
      }
    }
  },
  "claims": {
    "dsn": {"text": "Client DSNs authorize event submission, not reading tracker data.", "components": ["sentry-docs"], "sources": ["sentry-docs:s5e15f3959620"], "status": "REASONED"},
    "sentry-advisory": {"text": "The Sentry self-hosted 26.12.1 release notes say it patches GHSA-x792-wfg4-r4jr, an SSRF in Symbolicator, and ask anyone running 26.12.0 or 26.4.2 to upgrade as soon as possible. Which other releases the advisory affects is unverified here.", "components": ["sentry"], "sources": ["sentry:s3c7e792e80ee"], "status": "REASONED"},
    "sentry-bind": {"text": "SENTRY_BIND=9000 publishes nginx on all interfaces. Guide advice: set 127.0.0.1:9000 behind a TLS proxy.", "components": ["sentry"], "sources": ["sentry:s645e1fcbf4e6", "sentry:sf6e43f83cd81"], "status": "REASONED"},
    "sentry-stores": {"text": "Guide advice: leave web, relay and backing stores unpublished. PostgreSQL trusts every connection, SeaweedFS uses a fixed sentry key pair and ClickHouse a bind-mounted password file; none is a public boundary. The 26.11.0 notes say upstream ClickHouse has not backported the CVE-2026-116366 fix to 25.x; whether the 25.8.28 Altinity build 26.10.1 pins has its own fix is not established.", "components": ["sentry", "sentry-notes", "sentry-prior"], "sources": ["sentry:s645e1fcbf4e6", "sentry-notes:s569dab00578d", "sentry-prior:s3309f27627ac"], "status": "REASONED"},
    "sentry-registration": {"text": "auth.allow-registration defaults False. Guide advice: keep it false on an internet-facing tracker.", "components": ["sentry"], "sources": ["sentry:sa7818be288a1"], "status": "REASONED"},
    "sentry-admin": {"text": "createuser --superuser explicitly creates an administrator; plain createuser defaults its superuser prompt to no.", "components": ["sentry"], "sources": ["sentry:s830e9388d99c"], "status": "REASONED"},
    "sentry-url": {"text": "Guide advice: set system.url-prefix to the public HTTPS origin.", "components": ["sentry"], "sources": ["sentry:sa7818be288a1"], "status": "REASONED"},
    "sentry-secret": {"text": "Guide advice: generate system.secret-key once and keep it out of version control. The .env ships LAUNCHPAD_RPC_SHARED_SECRET=supersecret as a default; replace it with a generated value.", "components": ["sentry"], "sources": ["sentry:sa7818be288a1", "sentry:sf2c68115ce73", "sentry:s8e1385602349", "sentry:sf6e43f83cd81", "sentry:s645e1fcbf4e6"], "status": "REASONED"},
    "sentry-cookies": {"text": "Guide advice: enable forwarded scheme/host recognition and secure session/CSRF cookies. Bundled settings are commented out. The bundled example config says that behind a reverse SSL proxy you should enable them.", "components": ["sentry"], "sources": ["sentry:sf2c68115ce73"], "status": "REASONED"},
    "sentry-nginx": {"text": "Bundled nginx overwrites X-Forwarded-Proto with its scheme. Guide advice: terminate TLS there or propagate the real scheme.", "components": ["sentry"], "sources": ["sentry:s645e1fcbf4e6", "sentry:sf2c68115ce73", "sentry:sd3d6760c1e32"], "status": "REASONED"},
    "sentry-mfa": {"text": "Guide advice: enforce organization member MFA with require2FA.", "components": ["sentry-docs"], "sources": ["sentry-docs:see399d43779f"], "status": "REASONED"},
    "sentry-scrubbing": {"text": "Guide advice: use dataScrubber, dataScrubberDefaults and scrubIPAddresses to reduce sensitive intake.", "components": ["sentry-docs"], "sources": ["sentry-docs:see399d43779f"], "status": "REASONED"},
    "sentry-precedence": {"text": "auth.allow-registration prioritizes config.yml over the database. Guide advice: verify SSO provisioning and effective scrubbing separately.", "components": ["sentry", "sentry-docs"], "sources": ["sentry:sa7818be288a1", "sentry-docs:see399d43779f"], "status": "REASONED"},
    "glitchtip-port": {"text": "GlitchTip Compose publishes 8000. GlitchTip's install docs say it is highly recommended to configure SSL next. Guide advice: bind privately behind TLS and verify the actual sample host bind.", "components": ["glitchtip"], "sources": ["glitchtip:scaee058a19e4"], "status": "REASONED"},
    "glitchtip-registration": {"text": "ENABLE_USER_REGISTRATION defaults True; False disables self-signup after the first user exists.", "components": ["glitchtip"], "sources": ["glitchtip:scaee058a19e4"], "status": "REASONED"},
    "glitchtip-secret": {"text": "GlitchTip's install docs list SECRET_KEY set to any random string. Guide advice: use a unique SECRET_KEY for Django signing and keep it out of version control.", "components": ["glitchtip"], "sources": ["glitchtip:scaee058a19e4"], "status": "REASONED"},
    "glitchtip-mfa": {"text": "Two-factor authentication is available since v1.8. Guide advice: confirm enforcement and SSO registration paths in the deployed version.", "components": ["glitchtip-mfa"], "sources": ["glitchtip-mfa:sb4f6be6e6b48"], "status": "REASONED"},
    "glitchtip-stores": {"text": "Guide advice: keep PostgreSQL and optional Valkey or Redis internal.", "components": ["glitchtip"], "sources": ["glitchtip:scaee058a19e4"], "status": "REASONED"},
    "membership": {"text": "Through Sentry 26.8.0, a single-organization signup without a pending invitation joined the default organization; its 26.10.1 behaviour is unverified since that code moved to the frontend. At GlitchTip backend v6.2.6, on login the signal adds a user with a linked social provider to an organization linked to that provider, with the first member of a memberless organization becoming owner.", "components": ["sentry", "sentry-prev", "glitchtip-backend"], "sources": ["sentry:sf2c68115ce73", "sentry-prev:se4a92c571e6f", "glitchtip-backend:s32daf6ef6011"], "status": "REASONED"},
    "verify-listeners": {"text": "Guide advice: inventory private 9000/8000 and backing ports. Docker forwarding can expose ports without host sockets.", "components": ["sentry", "sentry-notes", "sentry-prior", "glitchtip"], "sources": ["sentry:s645e1fcbf4e6", "sentry-notes:s569dab00578d", "sentry-prior:s3309f27627ac", "glitchtip:scaee058a19e4"], "status": "REASONED", "verify": [1]},
    "verify-sentry": {"text": "Through Sentry 26.8.0, /auth/register/ redirects to the single-organization login; follow it and inspect the create-account path, since HTTP 200 alone cannot distinguish registration. At 26.10.1 that page serves a React app, so this redirect check is unverified; confirm registration state from the auth.allow-registration setting instead.", "components": ["sentry", "sentry-prev"], "sources": ["sentry:sa7818be288a1", "sentry:sf2c68115ce73", "sentry-prev:se4a92c571e6f"], "status": "REASONED", "verify": [2]},
    "verify-glitchtip": {"text": "On an operator-controlled fixture, signup succeeds with registration True and is refused with False after the first user.", "components": ["glitchtip"], "sources": ["glitchtip:scaee058a19e4"], "status": "REASONED", "verify": [2]},
    "verify-stores": {"text": "Guide advice: off-host backing-port probes judge TCP connection outcomes, not HTTP codes; distinguish the public HTTPS proxy and backend ports.", "components": ["sentry", "glitchtip"], "sources": ["sentry:s645e1fcbf4e6", "glitchtip:scaee058a19e4"], "status": "REASONED", "verify": [2]},
    "verify-https": {"text": "Confirm plaintext web requests redirect to the HTTPS proxy; login pages, 404s and TLS errors do not prove controls.", "components": ["sentry", "glitchtip"], "sources": ["sentry:sf2c68115ce73", "glitchtip:scaee058a19e4"], "status": "REASONED", "verify": [2]}
  }
}
````
<!-- version-basis:end -->
