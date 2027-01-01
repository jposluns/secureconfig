# Streamlit: TLS and authentication

Streamlit is a Python library that turns data scripts into interactive web apps. This guide helps your AI assistant configure an app securely, including a loopback bind with TLS from a proxy or tunnel, a native OIDC login or an authenticating proxy, and reviewed uploads, static files and outbound traffic.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/streamlit.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Streamlit 1.68.0, 1.67.0, and 1.64.0, Google OpenID Connect documentation rolling documentation, checked 2026-10-15, Authlib minimum 1.3.2, httpx minimum 0.24.1, Caddy v2.11.9 and v2.11.4, oauth2-proxy v7.15.6 and v7.15.4, Keycloak 26.8.2 and 26.7.4, and curl minimum write-out version 7.75.0; 3 further sources carry no recorded version. Metadata reviewed 2026-12-19; documentation checked October 2026. The guide records 38 claims: 12 demonstrated by a check that ran; 26 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Streamlit apps have no access control unless you add it, and `streamlit run` listens on all interfaces on port `8501` by default (as of 1.68.0, unchanged since 1.64.0: `server.address` unset, which falls back to `0.0.0.0` and tries `::` first when Python supports IPv6, falling back to `0.0.0.0` if IPv6 is unavailable; `server.port` `8501`). Streamlit 1.68.0 tries up to 100 following ports when port `8501` is busy and was not set explicitly. Decide both layers before exposing an app.

## 1. TLS

Preferred: keep Streamlit on loopback and terminate TLS in a reverse proxy or tunnel ([caddy.md](caddy.md), [nginx.md](nginx.md), [cloudflare.md](cloudflare.md)):

```toml
# .streamlit/config.toml
[server]
address = "127.0.0.1"
port = 8501   # set explicitly: an unset port moves to 8502 and up when 8501 is busy, past the proxy and these checks
```

This guide adds: point the proxy at `127.0.0.1:8501` and forward the WebSocket upgrade Streamlit depends on, applying the proxy's authentication to the upgrade as well as to ordinary requests (a separately unprotected WebSocket location bypasses the boundary) and preserving the browser's `Origin` header. For nginx, inside the authenticated `location /` block:

```nginx
proxy_pass http://127.0.0.1:8501;
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
proxy_set_header Host $host;
```

Streamlit can serve HTTPS itself via `server.sslCertFile` and `server.sslKeyFile`, but its own documentation says not to use this in production ("It has not gone through security audits or performance tests") and to prefer a reverse proxy or load balancer. Treat the built-in TLS as a development convenience only:

```toml
[server]
sslCertFile = "/path/cert.pem"
sslKeyFile  = "/path/key.pem"
```

Leave `server.enableXsrfProtection` and `server.enableCORS` at their defaults (both `true`). Advice to disable them so uploads or embedding work behind a proxy removes protection rather than fixing the proxy; correct the proxy's forwarded headers and WebSocket upgrade instead. XSRF does not enable CORS or require a token when opening a WebSocket. Disabling CORS permits cross-origin WebSockets even with XSRF enabled. Keep both enabled; configure `server.corsAllowedOrigins` with origins and `server.allowedHosts` with hostnames. Streamlit's documentation checked in November 2026, when 1.67.0 was the latest release, says configuring native authentication separately enables both protections. [Streamlit 1.68.0's `user_info.py`](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L118-L120) says the same of authentication configured in `secrets.toml`, and that this takes precedence over `config.toml`. These are cross-site controls, not user authentication ([cors.md](cors.md)). Configuration precedence runs command-line over environment variables over the project `.streamlit/config.toml` (relative to the service's working directory) over the global config, so inspect the launch configuration actually in effect and restart after changing server settings. That order is what Streamlit's documentation stated in September 2026, when 1.64.0 was current; the documentation checked in November 2026, when 1.67.0 was the latest release, also lists a script-level `.streamlit/config.toml` in the entrypoint's folder, ranked above the project file, and Streamlit's `get_config_files` loads that file after the project file in both [1.64.0](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L2954-L2976) and [1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3313-L3335). When Streamlit runs from another folder, check that file too. This guide adds two instructions: restrict writes to app code and configuration to deployment administrators, and note that `client.toolbarMode` only changes menu visibility and is not an authorization boundary.

## 2. Native login (OIDC)

Streamlit 1.68.0 provides `st.login()`, `st.logout()`, and `st.user` for OpenID Connect authentication against Google, Microsoft Entra ID, Okta, or any OIDC provider (`st.login()` and `st.logout()` were introduced in 1.42.0; the 2025 release notes announce the general availability of `st.user` in 1.45.0). Streamlit's `auth` extra must be installed in the app's environment (`pip install "streamlit[auth]"`), which in 1.68.0, as in 1.64.0, requires `Authlib` 1.3.2 or later and `httpx` 0.24.1 or later; without Authlib the `[auth]` block errors. The loopback run (Streamlit 1.64.0) had Authlib installed but not httpx, and every browser login attempt got `Internal Server Error`, with `ModuleNotFoundError: No module named 'httpx'` in Streamlit's log. Configuration lives in `.streamlit/secrets.toml`:

```toml
[auth]
redirect_uri = "https://app.example.com/oauth2callback"
cookie_secret = "REPLACE_WITH_LONG_RANDOM_STRING"
client_id = "REPLACE_WITH_THE_CLIENT_ID"
client_secret = "REPLACE_WITH_THE_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

The `server_metadata_url` above is Google's [Discovery-document URI](https://developers.google.com/identity/openid-connect/openid-connect#discovery); [Streamlit 1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/auth_util.py#L421-L429) copies any configured `[auth]` `client_kwargs` (such as an `hd` hint) into its default provider configuration, and [Google says the `hd` request parameter](https://developers.google.com/identity/openid-connect/openid-connect#hd-param) only optimizes account selection.

This guide adds: authenticate and authorize before rendering protected data or performing side effects; with `st.navigation`, put the shared gate in the entrypoint before executing the selected page; with independent page scripts, gate every protected page; and recheck authorization inside privileged callbacks before their side effects. `st.login()` on its own accepts any account the configured provider authenticates: the [Streamlit 1.68.0 callback](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_auth_routes.py#L596-L620) stores returned user information without a domain check. For Google, [check the returned `hd` claim](https://developers.google.com/identity/openid-connect/openid-connect#id_token-hd) before granting access by hosted domain:

```python
import streamlit as st

ALLOWED_DOMAIN = "example.com"

if not st.user.is_logged_in:
    st.login()
    st.stop()

if st.user.get("hd") != ALLOWED_DOMAIN:
    st.error("This account is not authorized for this app.")
    st.stop()

if not st.user.get("email_verified"):
    st.error("This account's email is not verified.")
    st.stop()

st.write(f"Hello, {st.user.name}")
```

[Streamlit 1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L555-L565) copies ID-token attributes onto `st.user`, readable via `st.user.get(...)` or `st.user["..."]`. [Google says](https://developers.google.com/identity/openid-connect/openid-connect#id_token-hd) the `hd` claim is the domain associated with a Google Workspace or Cloud organization, is provided only if the account belongs to a Google Cloud organization, and its absence indicates that the account does not belong to a Google hosted domain. The [`hd` request parameter](https://developers.google.com/identity/openid-connect/openid-connect#hd-param) only optimizes account selection and does not control access; check that the returned ID token has the expected `hd` claim. You cannot rely on the email domain to identify Workspace or Cloud organization users; use `hd` instead. This guide adds an alternative for a small fixed user set: an explicit allowlist of addresses. Allowlist rules and claim checks are in [oidc-integration.md](oidc-integration.md).

Notes from the Streamlit docs: this is authentication only (identity, not per-resource authorization), and the identity cookie lasts 30 days and that period is not configurable. Streamlit's security reminders say never to save passwords or security keys in your code or commit them to your repository, to keep `.gitignore` configured so private information is not saved there, and that `st.cache_data` and `st.session_state` use `pickle`, so load only data you trust. This guide adds: `secrets.toml` holds the client secret, so never commit it, and `st.secrets` exposes secrets to server-side app code but does not make them safe to display, so never render or log secret values. Also exclude `.streamlit/secrets.toml` from Git and image build contexts, restrict its filesystem access to the service and deployment administrators, keep it outside any served directory, and rotate an exposed client or cookie secret. In Streamlit 1.68.0, `client.showErrorDetails` accepts `"full"` (default), `"stacktrace"`, `"type"`, and `"none"`; the deprecated booleans `true` and `false` map to `"full"` and `"stacktrace"`. Set `showErrorDetails = "none"` under `[client]` to hide exception details from browsers; details remain in the console logs.

Streamlit's [1.67.0 release notes](https://github.com/streamlit/streamlit/releases/tag/1.67.0) list "Prevent resuming a session after logout". In [Streamlit 1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L360-L368), `st.logout()` marks the session non-resumable before clearing its user information, so that a concurrent disconnect cannot store a session an anonymous reconnect would resume. The [1.64.0 source](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/user_info.py#L356-L363) clears the user information first. This guide adds: run 1.67.0 or later for native login; that the earlier order left a narrow window for an anonymous reconnect to resume a logged-out session is this guide's inference from that fix.

MFA: `st.login()` delegates authentication to the OIDC provider, so this guide advises enforcing MFA there (Google, Microsoft Entra ID, Okta, Keycloak, and authentik all support it). Without OIDC, front the app per section 3. Options in [mfa.md](mfa.md).

## 3. Alternatives when OIDC is not available

- Basic auth at a reverse proxy in front of a loopback-bound app ([nginx.md](nginx.md), [caddy.md](caddy.md)).
- Cloudflare Access in front of a tunnel ([cloudflare.md](cloudflare.md)), which adds SSO or one-time-PIN login without touching the app.

This guide adds: Basic auth or an emailed one-time PIN alone is not a second factor; for a sensitive app require MFA at the proxy or Access policy, disable alternative login methods that bypass it, and keep the Streamlit origin unreachable directly ([mfa.md](mfa.md)). This guide also adds that a password typed into a plain `st.text_input` and compared in the script is not authentication; it ships no session management, no hashing, and no rate limiting.

Streamlit's 1.67.0 release notes add an agent API. In [Streamlit 1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1338-L1360), `server.enableAgentApi` is off by default; once on, it lets a non-browser client drive the app at `/_stcore/agent/interact` over HTTP or at `/_stcore/agent/mcp` as a remote MCP server, wherever the app is served. This guide adds: leave it off, and if you turn it on behind an authenticating proxy, apply the proxy's authentication to `/_stcore/agent/` as well as to the WebSocket. `server.trustedUserHeaders` copies configured request headers into `st.user`, and [its warning in Streamlit 1.68.0](https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1436-L1470) says Streamlit trusts those values as they arrive, so a client that reaches Streamlit directly can claim any identity. As that warning says, set it only behind a proxy that sets those headers and strips copies the client sent, on WebSocket connections and on requests to `/_stcore/agent/`; this guide adds that the origin must stay unreachable directly.

## 4. Uploads, static files, and egress

`st.file_uploader` defaults to a 200 MB per-file limit, configured globally by `server.maxUploadSize`; an explicit per-widget `max_upload_size` overrides it. This guide adds: lower the global limit, review every widget override, and rate-limit at the proxy. Streamlit calls its file-type filter a best-effort check that does not guarantee security; this guide adds that extension and MIME-type filters do not validate file content and that uploaded content must never be executed. `server.enableStaticServing` (default `false`) serves every file under the app's `static/` directory through `/app/static/`, and Streamlit's documentation checked in November 2026, when 1.67.0 was the latest release, says to put only files you trust there. In the recorded run in section 5 that route returned the file while the script stopped at once, so an `st.login()` gate in the script does not cover it (this guide's inference from that run): leave it off unless that directory holds only public files, and never place secrets or private data there. This guide adds: TLS and login do not sandbox Python, so never pass user input to `eval`, `exec`, a shell, or unsafe deserialization, and run the service with least filesystem privilege and minimal credentials (injection defense itself is application security, beyond this deployment guide's scope). If the app fetches user-supplied URLs, constrain the host's egress and block cloud metadata and unrelated internal networks per [egress-metadata.md](egress-metadata.md).

## 5. Verify

Verification status: the checks below were demonstrated on loopback against Streamlit 1.64.0 (the PyPI wheel, its SHA-256 equal to PyPI's published digest), with native `st.login`, and behind Caddy v2.11.4 and oauth2-proxy v7.15.4, using Keycloak 26.7.4 as the OIDC provider, in the exposed and fixed states. The wildcard bind and block 3's external vantage are REASONED and marked at their steps; the end of this section records what was observed. Use curl 7.75.0 or newer; never add `-k`. Substitute the public HTTPS origin, without a trailing slash, and the server's public address inside the single quotes on their respective `set --` lines, and paste each complete subshell.

```bash
# REASONED: whole-block scope includes wildcard binding, unavailable in the recorded loopback runs; demonstrated sub-results and source reasoning are recorded below.
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input or found a required tool missing), which outranks 0, so the block ends with 2 only when no part recorded 1 or 3
  if command -v ss >/dev/null; then     # a missing ss refuses this part with status 2, ranked as above
    ss -tlnp   # listeners on the origin host; 8501 must be 127.0.0.1 behind a proxy, not a public interface
               # (loopback runs saw 127.0.0.1:8501; the default wildcard bind is REASONED: the host forbids it)
    set -- "$1" "$?"                    # the block's status so far, then ss's exit status
    [ "$2" = 0 ] || { echo "ss -tlnp exit $2: no listener inventory; inconclusive"; set -- 3; }
  else
    echo "ss is not installed here; not listing sockets"; set -- 2
  fi
  # 1) TLS on the public origin, then the fronting-proxy anonymous check. A transport error (nonzero exit,
  #    including a timeout) is inconclusive, not a pass. Native st.login serves an anonymous 200 on the index
  #    BY DESIGN and gates inside the script over the websocket, so judge that pattern by the browser checks
  #    below, not this HTTP status.
  (
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_PUBLIC_HTTPS_ORIGIN'
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
    shift
    [ "$#" -eq 1 ] || { echo "provide exactly one origin; not probing"; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the origin holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      *REPLACE_WITH_*|"") echo "substitute your HTTPS origin; not probing"; exit 2 ;;
      https://*) ;;
      *) echo "use an HTTPS origin; not probing"; exit 2 ;;
    esac
    curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 -o /dev/null \
      -w 'tls=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1/" ||
      { echo "curl exit $?: the TLS request failed, which is inconclusive, not a pass; the anonymous check did not run"; exit 3; }
    # Authentication-proxy deployments only: inspect this route's policy and response.
    # Native st.login permits anonymous index requests; use the browser controls below.
    curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 -D - \
      -w '\nanon=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1/_stcore/health" ||
      { echo "curl exit $?: the anonymous request failed, which is inconclusive, not a pass"; exit 3; }
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "block exit $1; the listener list, the tls= status and the anonymous health response are not classified, so judge them yourself"
  exit "$1"
)
```

```bash
# 3) From another host, port 8501 must not answer directly, or the proxy is bypassable. Any HTTP code,
#    including a 200 "ok", means 8501 answered externally (the finding); a refused or no-route connection
#    is consistent with closure but not proof; a DNS or local socket error or a timeout is inconclusive.
#    REASONED from another host: the loopback runs had one host and no second network (see below).
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_SERVER_PUBLIC_IP'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the server's public address on the set -- line above; not probing"; exit 2 ;;
    *) set -- "$1" "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
         -w 'http=%{http_code} time_connect=%{time_connect} exit=%{exitcode} err=%{errormsg}\n' "http://$1:8501/_stcore/health"; then printf '\n0'; else printf '\n%s' "$?"; fi)" ;;
  esac
  set -- "${2%%$'\n'*}" "${2##*$'\n'}"  # curl's write-out line, then its exit status
  printf '%s\n' "$1"
  case "$1" in
    'http=000 '*) ;;                    # no HTTP code, so curl's exit status below decides
    'http='[0123456789][0123456789][0123456789]' '*) set -- "$1" 0 ;;   # an HTTP code is an answer even if the transfer then failed
  esac
  case "$2" in
    0) echo "FINDING: port 8501 answered HTTP directly, so the proxy is bypassable"; set -- 1 ;;
    7) echo "curl could not connect: a refused or no-route connection is consistent with closure but not proof, so read err above"; set -- 0 ;;
    *) echo "curl exit $2: a DNS or local socket error or a timeout is inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; a refused or no-route connection is not classified, so judge it yourself"
  exit "$1"
)
```

REASONED: preceding block; the direct-origin fence, the listener, TLS and proxy fence before it, and this browser paragraph; per thirteen of the guide's cited entries. The first two of those entries are the guide's cited entries: Streamlit authentication concepts, st.login, st.logout, st.user, [auth] keys, default scope and stated limitations (rolling documentation, checked November 2026); and Streamlit st.user API reference, claims copied from the ID token and `st.user.email` (rolling documentation, checked November 2026, rendering Streamlit 1.67.0). The third and fourth entries are the guide's cited entries: Streamlit 1.68.0 OIDC callback, returned `userinfo` stored in the identity cookie without a domain check (checked December 2026); and Streamlit 1.68.0 `st.user`, ID-token attributes exposed to app code (checked December 2026). The fifth entry is the guide's cited entry: Google OpenID Connect, `hd` claim and request parameter, email-domain guidance, and discovery URI (rolling documentation, checked 2026-10-15). The sixth entry is the guide's cited entry: Keycloak TOTP policy and user-attribute-to-token-claim mapper used by the recorded fixture, which ran Keycloak 26.7.4; the cited text is the same at 26.8.2 (pinned tag 26.8.2, checked November 2026). The seventh and eighth entries are the guide's cited entries: Streamlit config.toml reference, server.address, server.sslCertFile, server.sslKeyFile and the production warning (rolling documentation, checked November 2026); and Streamlit `server.address` default unset and `server.port` default `8501` (pinned tag 1.68.0, checked December 2026). The ninth and tenth entries are the guide's cited entries: Streamlit's unset address falls back to `DEFAULT_SERVER_ADDRESS` `0.0.0.0` and is tried as `::` when `socket.has_ipv6` (pinned tag 1.68.0, checked December 2026); and Streamlit retries `0.0.0.0` when binding `::` fails with an IPv6-unavailable error (pinned tag 1.68.0, checked December 2026). The eleventh and twelfth entries are the guide's cited entries: Caddy basic_auth configuration and default bcrypt hashing (pinned tag v2.11.9, checked December 2026); and Streamlit Docker tutorial, the /_stcore/health health check and default port 8501 (rolling documentation, checked November 2026). The thirteenth entry is the guide's cited entry: curl manual (write-out variables require 7.75.0+). The direct-origin fence's whole-block scope is second-host reachability; that reachability was unavailable in the recorded loopback runs, and the fence's same-host result and source reasoning are recorded below. A live Streamlit, Caddy, oauth2-proxy or Keycloak stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available during marking review (October 2026). Local Bash syntax and ShellCheck 0.11.0 passed without output; both curl guards refused placeholder, empty, embedded-placeholder, omitted-assignment and wrong-count fixtures with exit 2 and no curl call, and the HTTPS guard rejected HTTP. Valid fixtures made two and one stub calls respectively. Those syntax and guard runs used an earlier form, in which these checks shared one fence whose exit status was its last curl's. The recorded loopback runs of blocks 1 and 3 later in this section, and the DEMONSTRATED claims drawn from those runs, also used an earlier form, before block 3 had its own fence and before either fence reported one exit status. The first current fence exits 3 if `ss` or either request fails, otherwise 2 if `ss` is not installed or its guard refuses and 0 if not, leaving the listener list and both responses for you to judge. The second exits 1 for any HTTP answer from port 8501, 0 when curl cannot connect, which you judge, and 3 for any other curl failure. On 2026-10-31 both fences passed bash -n and ran whole against stubs with no network, both before their non-ASCII refusals and the first also before its `ss` presence check; ShellCheck 0.11.0 was not part of that review. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the current form of both, and the first fence's form before its non-ASCII refusal also passed bash -n and ShellCheck 0.11.0 and ran whole against stubs with no network in a later review that day, with `ss` present and passing, present and failing, and missing. The first fence's origin part now also refuses an origin that holds a non-ASCII character, and the second fence a server address that holds one, with status 2 before any curl call; no run of either refusal is recorded here. TOML and Python parsing passed; fake st.user fixtures exercised allow and deny branches. No listener inventory, HTTP, websocket, browser, MFA or second-host comparison ran. Expected anonymous and disallowed browsers to lack protected content, an allowed MFA user to reach it, unprotected canaries to be visible, TLS trust to validate, and direct external origin access to fail. The historical live results elsewhere in this section were not re-observed. Then check the application gate in a browser, using the same scheme, hostname, port, and protected page for every comparison. In a fresh profile with no session an anonymous visitor must not see protected content or reach a protected operation; an allowed user who completes the provider's MFA must; and a valid identity outside the allowlist (for the `hd` check, an account that does not belong to a Google hosted domain) must be denied with nothing rendered. Visit every protected page directly, including administrative ones. A login page, a blank page, or a broken websocket is not a positive control. In an isolated test deployment only, place `st.write("SECURECONFIG_AUTH_CANARY")` after the gate, disable the applicable authentication boundary, and confirm the anonymous visit then reveals the canary; restore protection afterward, and never disable authentication on a public deployment. For a fronting proxy, confirm an unauthenticated websocket upgrade is also denied and that an authenticated browser can establish it.

REASONED: this whole paragraph, because its unset address bind rests on Streamlit's source rather than a run, as the host forbids listening on every interface; the `127.0.0.1` listener, `streamlit config show`, Caddy, oauth2-proxy and Chrome details were observed in the recorded loopback runs. On the loopback runs, with `server.address` set to `127.0.0.1`, `ss` showed Streamlit only on `127.0.0.1:8501`. With the address unset, `streamlit config show` lists it as unset, and Streamlit's source at 1.64.0, the version those runs used, and unchanged at 1.68.0, tries the IPv6 wildcard `::` first in that case when `socket.has_ipv6` holds, retrying `0.0.0.0` if IPv6 is unavailable ([`_get_bind_address`](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L80-L98) and [`_bind_server_socket`](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L139-L160) at 1.64.0 in `web/server/starlette/starlette_server.py`). That bind is REASONED, because the host forbids listening on every interface. The runs used Caddy and oauth2-proxy on `127.0.0.1:8443`, with TLS files from a private test CA that curl trusted through `CURL_CA_BUNDLE`, and a headless Chrome 154 with an SPKI exception for the test certificate's key.

The Keycloak realm was served over plain HTTP on loopback. Section 2's example uses an HTTPS metadata URL, as a real provider should. The realm had four users, and three of them had an `hd` user attribute, which a user-attribute mapper maps to an `hd` claim. This fixture stands in for Google and does not demonstrate Google's account or claim behaviour:
- an allowed user in `example.com` with a verified email and TOTP required;
- a verified user in another domain;
- an `example.com` user whose email was not verified;
- a verified `example.com` user with no `hd` user attribute, standing in for an account that does not belong to a Google hosted domain and lacks the claim.

What each run observed:

- **Block 1 against native TLS:** `tls=200` with the test CA trusted. With curl not trusting the certificate it stopped at `tls=000 exit=60`.
- **Proxy with no authentication (exposed):** block 1 printed `tls=200`, then `anon=200` with the body `ok`, which is the finding. A websocket upgrade to `/_stcore/stream` got `101` anonymously, and an anonymous browser rendered the canary.
- **[caddy.md](caddy.md)'s `basic_auth` covering every route (fixed):**
  - Block 1 got `401` on both requests, and a wrong credential also got `401`.
  - An app session over the websocket was refused with `401` anonymously and with the wrong credential, and received the canary with the right one.
  - The anonymous browser and the browser sending the wrong credential saw an empty page; the browser sending the credential rendered the canary.
- **Websocket path in a separate unauthenticated location (exposed):** the index and the health route still returned `401`, but an anonymous client that opened `/_stcore/stream` and asked for a script run received the app's output, the canary. That is the bypass section 1 describes.
- **oauth2-proxy with Keycloak, restricted to `example.com` (fixed):**
  - The anonymous health request got a `302`, and an anonymous websocket upgrade was redirected to the provider's authorization endpoint instead of upgraded.
  - The anonymous browser stopped at the provider's sign-in page.
  - The allowed user rendered the canary after the password and a TOTP code; with a wrong code the provider kept them at the one-time-code prompt ("Invalid authenticator code.").
  - The user in another domain got oauth2-proxy's `403 Forbidden`.
  - The unverified user got oauth2-proxy's `500 Internal Server Error` page, with oauth2-proxy logging "email in id_token … isn't verified".
- **oauth2-proxy with `--email-domain='*'` (exposed allowlist):** the user in another domain rendered the canary.
- **Native `st.login` with section 2's gate** (the guide's code, with only the final `Hello` line replaced by the canary):
  - The anonymous index returned `200` by design, and the anonymous browser was sent to the provider's sign-in page.
  - The allowed user rendered the canary after enrolling and then entering TOTP codes; a wrong code kept them at the one-time-code prompt.
  - The user in another domain, and the user with no `hd` attribute, saw "This account is not authorized for this app."
  - The unverified user saw "This account's email is not verified."
  - None of those three saw the canary.
- **Native `st.login` exposed states:**
  - With only the `st.login()` check and no `hd` or email check, the user in another domain and the unverified user each rendered the canary.
  - With no gate at all, an anonymous browser rendered it.
- **Block 3 from the same host:** `http=200` against the address Streamlit listened on, and `exit=7` against another loopback address.
- **Static serving:** with `server.enableStaticServing` on, the script called `st.stop()` at once, yet `/app/static/public.txt` returned the file with `200` and `text/plain`. With it off, the same path returned `200` with the app's HTML page, not the file. Judge a static-route probe by its body, not its status.

REASONED: the oauth2-proxy results above, read against the cited v7.15.6 release notes; no oauth2-proxy run was repeated at v7.15.6. Those runs used oauth2-proxy v7.15.4, so the demonstrated claim drawn from them cites the v7.15.4 email-domain option, while this guide's other oauth2-proxy citations are at v7.15.6. The [v7.15.6 release notes](https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.6) list "fix: return 403 instead of 500 when a user with an unverified email completes the OAuth2 callback", so at v7.15.6 the unverified user is expected to get a `403` rather than the `500` recorded above (this guide's inference from the release notes); that has not been observed here.

REASONED: the historical external-vantage and wildcard limitations; per five of the guide's cited entries. The first two of those entries are the guide's cited entries: Streamlit `server.address` default unset and `server.port` default `8501` (pinned tag 1.68.0, checked December 2026); and Streamlit's unset address falls back to `DEFAULT_SERVER_ADDRESS` `0.0.0.0` and is tried as `::` when `socket.has_ipv6` (pinned tag 1.68.0, checked December 2026). The third to fifth entries are the guide's cited entries: Streamlit retries `0.0.0.0` when binding `::` fails with an IPv6-unavailable error (pinned tag 1.68.0, checked December 2026); Streamlit Docker tutorial, the /_stcore/health health check and default port 8501 (rolling documentation, checked November 2026); and curl manual (write-out variables require 7.75.0+). A live Streamlit, Caddy, oauth2-proxy or Keycloak stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available during marking review (October 2026). Both curl guards rejected placeholder, empty, embedded-placeholder, omitted assignment and wrong-count fixtures with exit 2 and no curl call; valid fixtures called the curl stub twice for HTTPS and once for port 8501. No second-host probe ran. Those guard runs used an earlier form, in which block 3 shared one fence with the listener and TLS checks; the paragraph after the fences gives the current statuses. Expected a default wildcard listener to expose the service where routing permits, and a loopback proxy deployment to prevent direct second-host HTTP access; refusals alone are not proof. The following is the guide's historical report, not a newly observed live result. REASONED from the cited Streamlit 1.68.0 source, unchanged from the 1.64.0 source the runs used (at 1.64.0, `config.py` [lines 1016 to 1036](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L1016-L1036) and `starlette_server.py` [lines 80 to 98](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L80-L98) and [lines 139 to 160](https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L139-L160)), and the recorded loopback observations:
- REASONED: this reachability limitation; per the five cited entries and the authoring-host limits in the paragraph above, with no second-host probe run. Unavailable: an external vantage for block 3, since there was one host with no second network;
- REASONED: this wildcard-bind limitation; per the five cited entries and the authoring-host limits in the paragraph above, with no wildcard bind run. Unavailable: the default wildcard bind, since the host forbids binding every interface.

## Sources (checked October 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Source-checked on 2026-12-19 against Streamlit 1.68.0 (published 2026-12-01); the recorded runs used 1.64.0; `server.address` defaults to unset (all interfaces) and `server.port` to `8501`, and the explicit loopback setting above is required for the fronting-proxy pattern. `st.login()` has been available since the 1.42.0 series.

- Streamlit config.toml reference, server.address, server.sslCertFile, server.sslKeyFile and the production warning (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/api-reference/configuration/config.toml
- Streamlit `server.address` default unset and `server.port` default `8501` (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1057-L1077
- Streamlit's unset address falls back to `DEFAULT_SERVER_ADDRESS` `0.0.0.0` and is tried as `::` when `socket.has_ipv6` (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L84-L102
- Streamlit's `DEFAULT_SERVER_ADDRESS: Final = "0.0.0.0"` in `starlette_server_config.py` (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server_config.py#L59-L60
- Streamlit retries `0.0.0.0` when binding `::` fails with an IPv6-unavailable error (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L143-L164
- Streamlit's port search: `configured_port + attempt` for up to `MAX_PORT_SEARCH_RETRIES` (100) retries after the configured port, exiting instead on a busy (`EADDRINUSE`) or permission-denied (`EACCES`) port that was set explicitly (a value from `config.toml` counts; `config.py` `is_manually_set`) (pinned tag 1.68.0, checked December 2026). Streamlit 1.68.0 port-search sources: https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L403-L440, with `MAX_PORT_SEARCH_RETRIES: Final = 100` defined in `starlette_server_config.py`: https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server_config.py#L55-L57
- Streamlit 1.68.0 `is_manually_set`, true unless Streamlit's own defaults defined the option, with each `config.toml` file's values recorded under that file's name (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3055-L3073, https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3384-L3394
- Streamlit 1.68.0 `_is_port_manually_set` passes `server.port` to `is_manually_set` (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L111-L113
- Streamlit authentication concepts, st.login, st.logout, st.user, [auth] keys, default scope and stated limitations (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/concepts/connections/authentication
- Streamlit st.user API reference, claims copied from the ID token and `st.user.email` (rolling documentation, checked November 2026, rendering Streamlit 1.67.0): https://docs.streamlit.io/develop/api-reference/user/st.user
- Streamlit 1.68.0 `[auth]` default-provider parsing and `client_kwargs` passthrough (checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/auth_util.py#L415-L431
- Streamlit 1.68.0 OIDC callback, returned `userinfo` stored in the identity cookie without a domain check (checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_auth_routes.py#L596-L620
- Streamlit 1.68.0 `st.user`, ID-token attributes exposed to app code (checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L555-L565
- Streamlit 1.68.0 config files: `get_config_files` loads the global, then the project, then the script-level `.streamlit/config.toml`, each later file taking precedence (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3313-L3335
- Streamlit 1.68.0 `client.showErrorDetails` values and default (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L581-L611
- Streamlit 1.68.0 `user_info.py`, CORS and XSRF protection enabled automatically when authentication is configured in `secrets.toml`, taking precedence over `config.toml` (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L118-L120
- Streamlit 1.68.0 `st.logout()`, the session marked non-resumable before its user information is cleared (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L360-L368
- Streamlit 1.67.0 release notes, the agent API (#17731, #17510) and "Prevent resuming a session after logout" (#17310), both present in the 1.68.0 source cited here (checked December 2026): https://github.com/streamlit/streamlit/releases/tag/1.67.0
- Streamlit 1.68.0 `server.enableAgentApi`, off by default, serving `/_stcore/agent/interact` and `/_stcore/agent/mcp` once on (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1338-L1360
- Streamlit 1.68.0 `server.trustedUserHeaders` and its warning that header values are trusted as they arrive (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1436-L1470
- Google OpenID Connect, `hd` claim and request parameter, email-domain guidance, and discovery URI (rolling documentation, checked 2026-10-15): https://developers.google.com/identity/openid-connect/openid-connect
- Streamlit 2025 release notes, st.login and st.logout introduced in 1.42.0 and st.user generally available in 1.45.0 (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/quick-reference/release-notes/2025#version-1420
- Streamlit st.login reference, OIDC, Authlib 1.3.2+ dependency, and CORS and XSRF protection enabled automatically when authentication is configured (rolling documentation, checked November 2026, rendering Streamlit 1.67.0): https://docs.streamlit.io/develop/api-reference/user/st.login
- Streamlit 1.64.0 package metadata (the `auth` extra requires `Authlib>=1.3.2` and `httpx>=0.24.1`): https://pypi.org/project/streamlit/1.64.0/
- Streamlit 1.64.0 `server.address` default unset and `server.port` default `8501`, the release the recorded runs used, with the same text as the 1.68.0 range cited above (pinned tag 1.64.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L1016-L1036
- Streamlit 1.64.0 unset address falling back to `DEFAULT_SERVER_ADDRESS` and tried as `::` when `socket.has_ipv6`, with the same text as the 1.68.0 range cited above (pinned tag 1.64.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L80-L98
- Streamlit 1.64.0 retrying `0.0.0.0` when binding `::` fails with an IPv6-unavailable error, with the same text as the 1.68.0 range cited above (pinned tag 1.64.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L139-L160
- Streamlit 1.64.0 `get_config_files`, loading the script-level `.streamlit/config.toml` after the project file, with the same text as the 1.68.0 range cited above (pinned tag 1.64.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L2954-L2976
- Streamlit 1.64.0 `st.logout()`, the script context's user information cleared before `clear_user_info_for_session` runs for the session (pinned tag 1.64.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/user_info.py#L356-L363
- Streamlit 1.68.0 packaging file `lib/pyproject.toml`, the `auth` extra requiring `Authlib>=1.3.2` and `httpx>=0.24.1`, as at 1.64.0 (pinned tag 1.68.0, checked December 2026): https://github.com/streamlit/streamlit/blob/1.68.0/lib/pyproject.toml#L121-L125
- Streamlit configuration options and precedence, command line over env over project over global, the page now also listing a script-level file beside the entrypoint; restart on server changes (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/concepts/configuration/options
- Streamlit config.toml, enableCORS, enableXsrfProtection, maxUploadSize, enableStaticServing (default false) and showErrorDetails (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/api-reference/configuration/config.toml
- Streamlit static file serving, enabling server.enableStaticServing, the app/static/ path, and only trusted files in the static directory (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/concepts/configuration/serving-static-files
- Streamlit st.file_uploader, maxUploadSize per-file limit; filters are not content validation (rolling documentation, checked November 2026, rendering Streamlit 1.67.0): https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader
- Streamlit security reminders, never commit credentials, keep `.gitignore` configured, and the `pickle` warning for `st.cache_data` and `st.session_state` (rolling documentation, checked November 2026): https://docs.streamlit.io/develop/concepts/connections/security-reminders
- Streamlit Docker tutorial, the /_stcore/health health check and default port 8501 (rolling documentation, checked November 2026): https://docs.streamlit.io/deploy/tutorials/docker
- OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- curl manual (write-out variables require 7.75.0+): https://curl.se/docs/manpage.html
- Caddy bind, certificate files, and reverse-proxy configuration (pinned tag v2.11.9, checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/caddyconfig/httpcaddyfile/builtins.go#L59-L89, https://raw.githubusercontent.com/caddyserver/caddy/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go
- Caddy bind, certificate files, and reverse-proxy configuration at the release the recorded loopback runs used (pinned tag v2.11.4, checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.4/caddyconfig/httpcaddyfile/builtins.go#L58-L88, https://raw.githubusercontent.com/caddyserver/caddy/v2.11.4/modules/caddyhttp/reverseproxy/caddyfile.go
- Caddy basic_auth configuration and default bcrypt hashing (pinned tag v2.11.9, checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyfile.go#L29-L36
- Caddy basic_auth configuration and default bcrypt hashing at the release the recorded loopback runs used (pinned tag v2.11.4, checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.4/modules/caddyhttp/caddyauth/caddyfile.go#L29-L36
- oauth2-proxy email-domain restriction and wildcard configuration (pinned tag v7.15.6, checked November 2026): https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.6/pkg/apis/options/options.go#L141
- oauth2-proxy email-domain restriction and wildcard configuration at the release the recorded fixture used (pinned tag v7.15.4, checked November 2026): https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.4/pkg/apis/options/options.go#L141
- oauth2-proxy v7.15.6 release notes, the unverified-email callback now answering 403 instead of 500 (pinned tag v7.15.6, checked November 2026): https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.6
- Keycloak TOTP policy and user-attribute-to-token-claim mapper used by the recorded fixture, which ran Keycloak 26.7.4; the cited text is the same at 26.8.2 (pinned tag 26.8.2, checked November 2026): https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/authentication/otp-policies.adoc, https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/protocol/oidc/mappers/UserAttributeMapper.java#L96-L104
- Keycloak TOTP policy and user-attribute mapper at the release the fixture ran (pinned tag 26.7.4, checked November 2026): https://raw.githubusercontent.com/keycloak/keycloak/26.7.4/docs/documentation/server_admin/topics/authentication/otp-policies.adoc, https://github.com/keycloak/keycloak/blob/26.7.4/services/src/main/java/org/keycloak/protocol/oidc/mappers/UserAttributeMapper.java#L96-L104


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- streamlit: Streamlit (1.68.0)
- streamlit-1670: Streamlit (1.67.0)
- streamlit-1640: Streamlit (1.64.0)
- streamlit-rolling: Streamlit documentation (rolling) (unknown)
- release-notes: Streamlit release notes (unknown)
- google-oidc: Google OpenID Connect documentation (rolling documentation, checked 2026-10-15)
- authlib: Authlib minimum (1.3.2)
- httpx: httpx minimum (0.24.1)
- caddy: Caddy (v2.11.9)
- caddy-2114: Caddy (v2.11.4)
- oauth2-proxy: oauth2-proxy (v7.15.6)
- oauth2-proxy-7154: oauth2-proxy (v7.15.4)
- keycloak: Keycloak (26.8.2)
- keycloak-2674: Keycloak (26.7.4)
- ssrf: OWASP SSRF guidance (unknown)
- curl: curl minimum write-out version (7.75.0)

Claims (full source mapping in the JSON block below):

- bind-default (REASONED; streamlit, streamlit-1640): server.address is unset and binds wildcard: try :: when IPv6 is supported, then 0.0.0.0 if unavailable; wildcard behavior was not demonstrated.
- port-default (REASONED; streamlit): server.port defaults 8501 and may try 100 following ports when not explicitly set; explicitly configure 8501 to prevent that fallback.
- private-bind (DEMONSTRATED; streamlit, streamlit-1640, streamlit-rolling): Loopback proxy configuration keeps Streamlit on 127.0.0.1:8501; observed inventory is local, not proof of external isolation.
- proxy-websocket (DEMONSTRATED; streamlit-rolling): In the recorded run, a separately unauthenticated /_stcore/stream location gave an anonymous client app output while index and health returned 401, so proxy authentication must cover WebSocket upgrades as well as HTTP; the cited config page is cited only for its WebSocket CORS, XSRF and allowedHosts settings.
- native-tls (REASONED; streamlit-rolling): sslCertFile/sslKeyFile provide native TLS for development and the vendor recommends a production reverse proxy; forwarding the WebSocket upgrade and preserving the browser Origin is this guide's advice.
- xsrf (REASONED; streamlit-rolling): enableXsrfProtection defaults true; it does not enable CORS or require a token when opening a WebSocket.
- cors (REASONED; streamlit-rolling, streamlit): enableCORS defaults true; disabling it permits cross-origin WebSockets even with XSRF; use corsAllowedOrigins and allowedHosts, and native auth separately enables both protections.
- config (REASONED; streamlit-rolling, streamlit, streamlit-1640): Precedence is CLI, environment, project config relative to working directory, then global, as documented in September 2026; the November 2026 docs add a script-level file beside the entrypoint, which the 1.64.0 and 1.68.0 source also loads. Restart for server changes; restricting deployment writes is guide advice.
- toolbar (REASONED; streamlit-rolling): client.toolbarMode affects menu visibility, not authorization.
- oidc-versions (REASONED; streamlit-1640, authlib, httpx, streamlit-rolling, release-notes): st.login/st.logout date from 1.42.0; st.user is generally available from 1.45.0; the 1.68.0 auth extra, like 1.64.0's, needs Authlib&gt;=1.3.2 and httpx&gt;=0.24.1.
- oidc-dependencies (DEMONSTRATED; streamlit-1640): Recorded loopback login with Authlib but without httpx failed; install the complete auth extra.
- oidc-config (REASONED; streamlit-rolling, streamlit, google-oidc): secrets.toml auth config supplies redirect_uri, cookie_secret, client_id/client_secret and metadata URL; the Google metadata URL is its discovery-document URI. Streamlit copies [auth] client_kwargs into its default provider configuration and its callback stores returned userinfo without a domain check, so st.login alone does not authorize a hosted domain; st.login authenticates identity, not resource authorization.
- page-gates (REASONED; streamlit-rolling): The docs' login example ends the script run with st.stop; as guide advice, gate before rendering/side effects, before st.navigation page execution, and recheck authorization inside privileged callbacks.
- native-gate (DEMONSTRATED; streamlit-rolling, keycloak, keycloak-2674): In the recorded Keycloak claim fixture, native login plus hd/email_verified checks admitted the allowed user and denied other-domain, missing-hd and unverified users.
- email-gate (DEMONSTRATED; streamlit-rolling, keycloak, keycloak-2674): Recorded native gate denied unverified email; login without hd/email checks allowed the exposed fixture's other-domain and unverified users.
- claims (REASONED; streamlit-rolling, streamlit, google-oidc): Streamlit 1.68.0 surfaces ID-token attributes on st.user. Google says hd is the Workspace or Cloud organization domain, provided only for Google Cloud organization accounts; absence indicates no Google hosted domain. The hd request parameter only optimizes account selection; hosted-domain checks must use the returned claim. This guide adds explicit address allowlisting as a fixed-set alternative.
- cookie (REASONED; streamlit-rolling): Native identity cookie lasts 30 days and the lifetime is not configurable.
- logout (REASONED; streamlit-1670, streamlit, streamlit-1640): The 1.67.0 release notes list a fix stopping a session resuming after logout; 1.68.0 st.logout marks the session non-resumable before clearing user info, and 1.64.0 cleared user info first. Running 1.67.0 or later is guide advice; the earlier race is inferred.
- secrets (REASONED; streamlit-rolling): The security reminders say never commit credentials and keep .gitignore configured. Guide advice: keep secrets.toml out of build contexts and served directories, restrict access, never render/log st.secrets, and rotate exposed client/cookie secrets.
- errors (REASONED; streamlit-rolling, streamlit): showErrorDetails defaults full; stacktrace/type/none are alternatives, deprecated true/false map to full/stacktrace; none hides browser details while console logs retain them.
- mfa (REASONED; streamlit-rolling): st.login delegates authentication to the OIDC provider; as guide advice, enforce MFA there, Basic auth or emailed PIN alone is not MFA, and alternative login paths/direct origin must not bypass policy.
- password-widget (REASONED; streamlit-rolling): As guide advice: a plain text_input password comparison provides no session management, hashing or rate limiting.
- agent-api (REASONED; streamlit-1670, streamlit): Agent API: server.enableAgentApi defaults off; once on, it serves /_stcore/agent/interact and /_stcore/agent/mcp. Streamlit trusts trustedUserHeaders values as they arrive, so a proxy must set them and strip client copies. Leaving the API off and authenticating /_stcore/agent/ are guide advice.
- uploads (REASONED; streamlit-rolling): file_uploader defaults 200 MB per file via maxUploadSize; widget max_upload_size overrides it; filters are best-effort, not content validation; rate-limiting and never executing uploads are guide advice.
- static-default (REASONED; streamlit-rolling): enableStaticServing defaults false and the docs say to keep only trusted files in static/; the recorded static-test run implies /app/static/ is served outside a script login, so keep static/ public-only.
- static-test (DEMONSTRATED; streamlit-rolling): Recorded static serving bypassed st.stop; enabled returned marker text and disabled returned app HTML, both 200, so inspect the body.
- execution-egress (REASONED; ssrf, streamlit-rolling): TLS/login do not sandbox Python (guide advice); the security reminders warn that st.cache_data and st.session_state use pickle; use least privilege and minimal credentials, avoid executing inputs, and restrict URL-fetch egress including metadata/internal networks.
- verify-tls (DEMONSTRATED; curl, streamlit-rolling): Recorded native TLS returned 200 with the trusted test CA and failed trust with exit 60; never use -k.
- verify-proxy (DEMONSTRATED; streamlit-rolling, caddy, caddy-2114): Recorded Caddy loopback Basic-auth comparison returned exposed health 200/ok versus fixed 401; wrong credentials also failed and valid sessions received the canary.
- verify-oidc-proxy (DEMONSTRATED; streamlit-rolling, oauth2-proxy-7154, keycloak, keycloak-2674): Recorded oauth2-proxy/Keycloak fixture redirected anonymous health and WebSocket requests; an allowed user reached the canary after password/TOTP, with other-domain 403.
- oauth2-proxy-unverified-email (REASONED; oauth2-proxy): The recorded oauth2-proxy runs used v7.15.4, where the unverified user got a 500; the v7.15.6 release notes list a fix returning 403 instead of 500 when a user with an unverified email completes the OAuth2 callback, not observed here.
- verify-native-browser (DEMONSTRATED; streamlit-rolling): Native anonymous index is intentionally 200; browser comparisons must check protected content, valid users, domain/email denial and MFA rather than index status.
- verify-mfa (DEMONSTRATED; streamlit-rolling, keycloak, keycloak-2674): Recorded allowed native user reached the canary after TOTP; wrong code retained the provider's code prompt, using a loopback Keycloak fixture rather than Google.
- verify-external (REASONED; streamlit, curl, streamlit-rolling): From another host any direct 8501 HTTP response is an exposure; refusal/no-route is not proof and DNS/local errors/timeouts are inconclusive; second-host vantage was unavailable.
- verify-local-reachability (DEMONSTRATED; curl, streamlit-rolling): Recorded same-host probe distinguished a listening address from another loopback address; it does not demonstrate the external scenario.
- verify-pages (REASONED; streamlit-rolling): Guide advice: test every protected page and operation with anonymous, allowed and disallowed users, restoring an isolated exposed canary comparison; broken WebSockets or blank pages are not positive controls.
- curl-version (REASONED; curl): Use curl 7.75.0+ for diagnostic variables and keep certificate validation enabled.
- verify-fence (REASONED; streamlit, curl, streamlit-rolling): Both Verify fences remain REASONED because wildcard binding and second-host isolation were unavailable; the recorded loopback sub-results are separate historical demonstrated claims.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-10",
  "body_sha256": "df4b9d22de4bbdeb8d4c86eee5f67eb3093535f485a18fec7170f58ab65a2bf5",
  "components": {
    "streamlit": {
      "name": "Streamlit",
      "basis": "1.68.0",
      "sources": {
        "s5ed85f4c7124": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1057-L1077",
        "s265aca8c4080": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L84-L102",
        "sadc37c843477": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server_config.py#L59-L60",
        "sea90af40e86d": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L143-L164",
        "sb61298a700ab": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L403-L440",
        "s006745f19ca7": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server_config.py#L55-L57",
        "s3bc9d5868219": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/auth_util.py#L415-L431",
        "sb61b5b92aea1": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_auth_routes.py#L596-L620",
        "sb5f38d79a8d4": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L555-L565",
        "s092fde711a8d": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3313-L3335",
        "sbda6c888f2fe": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L581-L611",
        "s953b2b4daad8": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3055-L3073",
        "s68ee8df79bd4": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L3384-L3394",
        "sacf467016e8d": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/web/server/starlette/starlette_server.py#L111-L113",
        "s20cfce78e402": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L118-L120",
        "s6257c127d80a": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/user_info.py#L360-L368",
        "s440d424205bb": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1338-L1360",
        "s61a420033c2a": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/streamlit/config.py#L1436-L1470"
      }
    },
    "streamlit-1670": {
      "name": "Streamlit",
      "basis": "1.67.0",
      "sources": {
        "scaa5bab639e9": "https://github.com/streamlit/streamlit/releases/tag/1.67.0"
      }
    },
    "streamlit-1640": {
      "name": "Streamlit",
      "basis": "1.64.0",
      "sources": {
        "s9d96cdf36131": "https://pypi.org/project/streamlit/1.64.0/",
        "s208ef00c9507": "https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L1016-L1036",
        "s7e4fdd54875d": "https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L80-L98",
        "s41a3660b1c7b": "https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/web/server/starlette/starlette_server.py#L139-L160",
        "sc6c483709ef4": "https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/config.py#L2954-L2976",
        "sfa435a87f204": "https://github.com/streamlit/streamlit/blob/1.64.0/lib/streamlit/user_info.py#L356-L363"
      }
    },
    "streamlit-rolling": {
      "name": "Streamlit documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s560ba59f10f9": "https://docs.streamlit.io/develop/api-reference/configuration/config.toml",
        "s5b7392df2d3a": "https://docs.streamlit.io/develop/concepts/connections/authentication",
        "s3f8bf05ddb38": "https://docs.streamlit.io/develop/api-reference/user/st.user",
        "s1322a5f1d6a0": "https://docs.streamlit.io/develop/api-reference/user/st.login",
        "s91c471ec9924": "https://docs.streamlit.io/develop/concepts/configuration/options",
        "s6f8f2b27ef37": "https://docs.streamlit.io/develop/concepts/configuration/serving-static-files",
        "sd09e0d235dd6": "https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader",
        "s720555b11b6e": "https://docs.streamlit.io/develop/concepts/connections/security-reminders",
        "s66e514173b37": "https://docs.streamlit.io/deploy/tutorials/docker"
      }
    },
    "release-notes": {
      "name": "Streamlit release notes",
      "basis": "unknown",
      "sources": {
        "se2c98289aac5": "https://docs.streamlit.io/develop/quick-reference/release-notes/2025#version-1420"
      }
    },
    "google-oidc": {
      "name": "Google OpenID Connect documentation",
      "basis": "rolling documentation, checked 2026-10-15",
      "sources": {
        "s4f815acc2976": "https://developers.google.com/identity/openid-connect/openid-connect"
      }
    },
    "authlib": {
      "name": "Authlib minimum",
      "basis": "1.3.2",
      "sources": {
        "sd78948bbb74e": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/pyproject.toml#L121-L125"
      }
    },
    "httpx": {
      "name": "httpx minimum",
      "basis": "0.24.1",
      "sources": {
        "sd78948bbb74e": "https://github.com/streamlit/streamlit/blob/1.68.0/lib/pyproject.toml#L121-L125"
      }
    },
    "caddy": {
      "name": "Caddy",
      "basis": "v2.11.9",
      "sources": {
        "se7610ff09355": "https://github.com/caddyserver/caddy/blob/v2.11.9/caddyconfig/httpcaddyfile/builtins.go#L59-L89",
        "s32368cee5d79": "https://raw.githubusercontent.com/caddyserver/caddy/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go",
        "sad978739214a": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyfile.go#L29-L36"
      }
    },
    "caddy-2114": {
      "name": "Caddy",
      "basis": "v2.11.4",
      "sources": {
        "sb0b62262df7b": "https://github.com/caddyserver/caddy/blob/v2.11.4/caddyconfig/httpcaddyfile/builtins.go#L58-L88",
        "s9702adeb8c11": "https://raw.githubusercontent.com/caddyserver/caddy/v2.11.4/modules/caddyhttp/reverseproxy/caddyfile.go",
        "s6b8d900baeb9": "https://github.com/caddyserver/caddy/blob/v2.11.4/modules/caddyhttp/caddyauth/caddyfile.go#L29-L36"
      }
    },
    "oauth2-proxy": {
      "name": "oauth2-proxy",
      "basis": "v7.15.6",
      "sources": {
        "s14dd604fb5ce": "https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.6/pkg/apis/options/options.go#L141",
        "s7acbcc639708": "https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.6"
      }
    },
    "oauth2-proxy-7154": {
      "name": "oauth2-proxy",
      "basis": "v7.15.4",
      "sources": {
        "s088c1baa445d": "https://github.com/oauth2-proxy/oauth2-proxy/blob/v7.15.4/pkg/apis/options/options.go#L141"
      }
    },
    "keycloak": {
      "name": "Keycloak",
      "basis": "26.8.2",
      "sources": {
        "sa20c823bfbf3": "https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/authentication/otp-policies.adoc",
        "saaf5e049b457": "https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/protocol/oidc/mappers/UserAttributeMapper.java#L96-L104"
      }
    },
    "keycloak-2674": {
      "name": "Keycloak",
      "basis": "26.7.4",
      "sources": {
        "sf802dc9c4313": "https://raw.githubusercontent.com/keycloak/keycloak/26.7.4/docs/documentation/server_admin/topics/authentication/otp-policies.adoc",
        "se52072c97d20": "https://github.com/keycloak/keycloak/blob/26.7.4/services/src/main/java/org/keycloak/protocol/oidc/mappers/UserAttributeMapper.java#L96-L104"
      }
    },
    "ssrf": {
      "name": "OWASP SSRF guidance",
      "basis": "unknown",
      "sources": {
        "s7eb820e1e53b": "https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html"
      }
    },
    "curl": {
      "name": "curl minimum write-out version",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    }
  },
  "claims": {
    "bind-default": {"text": "server.address is unset and binds wildcard: try :: when IPv6 is supported, then 0.0.0.0 if unavailable; wildcard behavior was not demonstrated.", "components": ["streamlit", "streamlit-1640"], "sources": ["streamlit:s5ed85f4c7124", "streamlit:s265aca8c4080", "streamlit:sadc37c843477", "streamlit:sea90af40e86d", "streamlit-1640:s208ef00c9507", "streamlit-1640:s7e4fdd54875d", "streamlit-1640:s41a3660b1c7b"], "status": "REASONED"},
    "port-default": {"text": "server.port defaults 8501 and may try 100 following ports when not explicitly set; explicitly configure 8501 to prevent that fallback.", "components": ["streamlit"], "sources": ["streamlit:s5ed85f4c7124", "streamlit:sb61298a700ab", "streamlit:s006745f19ca7", "streamlit:s953b2b4daad8", "streamlit:s68ee8df79bd4", "streamlit:sacf467016e8d"], "status": "REASONED"},
    "private-bind": {"text": "Loopback proxy configuration keeps Streamlit on 127.0.0.1:8501; observed inventory is local, not proof of external isolation.", "components": ["streamlit", "streamlit-1640", "streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9", "streamlit:s5ed85f4c7124", "streamlit-1640:s9d96cdf36131"], "status": "DEMONSTRATED", "evidence": "On the loopback runs, with `server.address` set to `127.0.0.1`, `ss` showed Streamlit only on `127.0.0.1:8501`."},
    "proxy-websocket": {"text": "In the recorded run, a separately unauthenticated /_stcore/stream location gave an anonymous client app output while index and health returned 401, so proxy authentication must cover WebSocket upgrades as well as HTTP; the cited config page is cited only for its WebSocket CORS, XSRF and allowedHosts settings.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9"], "status": "DEMONSTRATED", "evidence": "the index and the health route still returned `401`, but an anonymous client that opened `/_stcore/stream` and asked for a script run received the app's output, the canary."},
    "native-tls": {"text": "sslCertFile/sslKeyFile provide native TLS for development and the vendor recommends a production reverse proxy; forwarding the WebSocket upgrade and preserving the browser Origin is this guide's advice.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9"], "status": "REASONED"},
    "xsrf": {"text": "enableXsrfProtection defaults true; it does not enable CORS or require a token when opening a WebSocket.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9"], "status": "REASONED"},
    "cors": {"text": "enableCORS defaults true; disabling it permits cross-origin WebSockets even with XSRF; use corsAllowedOrigins and allowedHosts, and native auth separately enables both protections.", "components": ["streamlit-rolling", "streamlit"], "sources": ["streamlit-rolling:s560ba59f10f9", "streamlit-rolling:s1322a5f1d6a0", "streamlit:s20cfce78e402"], "status": "REASONED"},
    "config": {"text": "Precedence is CLI, environment, project config relative to working directory, then global, as documented in September 2026; the November 2026 docs add a script-level file beside the entrypoint, which the 1.64.0 and 1.68.0 source also loads. Restart for server changes; restricting deployment writes is guide advice.", "components": ["streamlit-rolling", "streamlit", "streamlit-1640"], "sources": ["streamlit-rolling:s91c471ec9924", "streamlit:s092fde711a8d", "streamlit-1640:sc6c483709ef4"], "status": "REASONED"},
    "toolbar": {"text": "client.toolbarMode affects menu visibility, not authorization.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9"], "status": "REASONED"},
    "oidc-versions": {"text": "st.login/st.logout date from 1.42.0; st.user is generally available from 1.45.0; the 1.68.0 auth extra, like 1.64.0's, needs Authlib>=1.3.2 and httpx>=0.24.1.", "components": ["streamlit-1640", "authlib", "httpx", "streamlit-rolling", "release-notes"], "sources": ["release-notes:se2c98289aac5", "streamlit-rolling:s1322a5f1d6a0", "streamlit-1640:s9d96cdf36131", "authlib:sd78948bbb74e", "httpx:sd78948bbb74e"], "status": "REASONED"},
    "oidc-dependencies": {"text": "Recorded loopback login with Authlib but without httpx failed; install the complete auth extra.", "components": ["streamlit-1640"], "sources": ["streamlit-1640:s9d96cdf36131"], "status": "DEMONSTRATED", "evidence": "every browser login attempt got `Internal Server Error`, with `ModuleNotFoundError: No module named 'httpx'` in Streamlit's log."},
    "oidc-config": {"text": "secrets.toml auth config supplies redirect_uri, cookie_secret, client_id/client_secret and metadata URL; the Google metadata URL is its discovery-document URI. Streamlit copies [auth] client_kwargs into its default provider configuration and its callback stores returned userinfo without a domain check, so st.login alone does not authorize a hosted domain; st.login authenticates identity, not resource authorization.", "components": ["streamlit-rolling", "streamlit", "google-oidc"], "sources": ["streamlit-rolling:s5b7392df2d3a", "streamlit-rolling:s1322a5f1d6a0", "streamlit:s3bc9d5868219", "streamlit:sb61b5b92aea1", "google-oidc:s4f815acc2976"], "status": "REASONED"},
    "page-gates": {"text": "The docs' login example ends the script run with st.stop; as guide advice, gate before rendering/side effects, before st.navigation page execution, and recheck authorization inside privileged callbacks.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "REASONED"},
    "native-gate": {"text": "In the recorded Keycloak claim fixture, native login plus hd/email_verified checks admitted the allowed user and denied other-domain, missing-hd and unverified users.", "components": ["streamlit-rolling", "keycloak", "keycloak-2674"], "sources": ["streamlit-rolling:s5b7392df2d3a", "streamlit-rolling:s3f8bf05ddb38", "keycloak:saaf5e049b457", "keycloak-2674:se52072c97d20"], "status": "DEMONSTRATED", "evidence": "The user in another domain, and the user with no `hd` attribute, saw \"This account is not authorized for this app.\""},
    "email-gate": {"text": "Recorded native gate denied unverified email; login without hd/email checks allowed the exposed fixture's other-domain and unverified users.", "components": ["streamlit-rolling", "keycloak", "keycloak-2674"], "sources": ["streamlit-rolling:s5b7392df2d3a", "streamlit-rolling:s3f8bf05ddb38", "keycloak:saaf5e049b457", "keycloak-2674:se52072c97d20"], "status": "DEMONSTRATED", "evidence": "The unverified user saw \"This account's email is not verified.\""},
    "claims": {"text": "Streamlit 1.68.0 surfaces ID-token attributes on st.user. Google says hd is the Workspace or Cloud organization domain, provided only for Google Cloud organization accounts; absence indicates no Google hosted domain. The hd request parameter only optimizes account selection; hosted-domain checks must use the returned claim. This guide adds explicit address allowlisting as a fixed-set alternative.", "components": ["streamlit-rolling", "streamlit", "google-oidc"], "sources": ["streamlit-rolling:s5b7392df2d3a", "streamlit-rolling:s3f8bf05ddb38", "streamlit:sb5f38d79a8d4", "google-oidc:s4f815acc2976"], "status": "REASONED"},
    "cookie": {"text": "Native identity cookie lasts 30 days and the lifetime is not configurable.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "REASONED"},
    "logout": {"text": "The 1.67.0 release notes list a fix stopping a session resuming after logout; 1.68.0 st.logout marks the session non-resumable before clearing user info, and 1.64.0 cleared user info first. Running 1.67.0 or later is guide advice; the earlier race is inferred.", "components": ["streamlit-1670", "streamlit", "streamlit-1640"], "sources": ["streamlit-1670:scaa5bab639e9", "streamlit:s6257c127d80a", "streamlit-1640:sfa435a87f204"], "status": "REASONED"},
    "secrets": {"text": "The security reminders say never commit credentials and keep .gitignore configured. Guide advice: keep secrets.toml out of build contexts and served directories, restrict access, never render/log st.secrets, and rotate exposed client/cookie secrets.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s720555b11b6e"], "status": "REASONED"},
    "errors": {"text": "showErrorDetails defaults full; stacktrace/type/none are alternatives, deprecated true/false map to full/stacktrace; none hides browser details while console logs retain them.", "components": ["streamlit-rolling", "streamlit"], "sources": ["streamlit-rolling:s560ba59f10f9", "streamlit:sbda6c888f2fe"], "status": "REASONED"},
    "mfa": {"text": "st.login delegates authentication to the OIDC provider; as guide advice, enforce MFA there, Basic auth or emailed PIN alone is not MFA, and alternative login paths/direct origin must not bypass policy.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "REASONED"},
    "password-widget": {"text": "As guide advice: a plain text_input password comparison provides no session management, hashing or rate limiting.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "REASONED"},
    "agent-api": {"text": "Agent API: server.enableAgentApi defaults off; once on, it serves /_stcore/agent/interact and /_stcore/agent/mcp. Streamlit trusts trustedUserHeaders values as they arrive, so a proxy must set them and strip client copies. Leaving the API off and authenticating /_stcore/agent/ are guide advice.", "components": ["streamlit-1670", "streamlit"], "sources": ["streamlit-1670:scaa5bab639e9", "streamlit:s440d424205bb", "streamlit:s61a420033c2a"], "status": "REASONED"},
    "uploads": {"text": "file_uploader defaults 200 MB per file via maxUploadSize; widget max_upload_size overrides it; filters are best-effort, not content validation; rate-limiting and never executing uploads are guide advice.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9", "streamlit-rolling:sd09e0d235dd6"], "status": "REASONED"},
    "static-default": {"text": "enableStaticServing defaults false and the docs say to keep only trusted files in static/; the recorded static-test run implies /app/static/ is served outside a script login, so keep static/ public-only.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9", "streamlit-rolling:s6f8f2b27ef37"], "status": "REASONED"},
    "static-test": {"text": "Recorded static serving bypassed st.stop; enabled returned marker text and disabled returned app HTML, both 200, so inspect the body.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s6f8f2b27ef37"], "status": "DEMONSTRATED", "evidence": "with `server.enableStaticServing` on, the script called `st.stop()` at once, yet `/app/static/public.txt` returned the file with `200` and `text/plain`. With it off, the same path returned `200` with the app's HTML page, not the file."},
    "execution-egress": {"text": "TLS/login do not sandbox Python (guide advice); the security reminders warn that st.cache_data and st.session_state use pickle; use least privilege and minimal credentials, avoid executing inputs, and restrict URL-fetch egress including metadata/internal networks.", "components": ["ssrf", "streamlit-rolling"], "sources": ["streamlit-rolling:s720555b11b6e", "ssrf:s7eb820e1e53b"], "status": "REASONED"},
    "verify-tls": {"text": "Recorded native TLS returned 200 with the trusted test CA and failed trust with exit 60; never use -k.", "components": ["curl", "streamlit-rolling"], "sources": ["streamlit-rolling:s560ba59f10f9", "curl:s2b2686afaf41"], "status": "DEMONSTRATED", "evidence": "**Block 1 against native TLS:** `tls=200` with the test CA trusted. With curl not trusting the certificate it stopped at `tls=000 exit=60`."},
    "verify-proxy": {"text": "Recorded Caddy loopback Basic-auth comparison returned exposed health 200/ok versus fixed 401; wrong credentials also failed and valid sessions received the canary.", "components": ["streamlit-rolling", "caddy", "caddy-2114"], "sources": ["streamlit-rolling:s5b7392df2d3a", "streamlit-rolling:s66e514173b37", "caddy:se7610ff09355", "caddy:s32368cee5d79", "caddy:sad978739214a", "caddy-2114:sb0b62262df7b", "caddy-2114:s9702adeb8c11", "caddy-2114:s6b8d900baeb9"], "status": "DEMONSTRATED", "evidence": "Block 1 got `401` on both requests, and a wrong credential also got `401`."},
    "verify-oidc-proxy": {"text": "Recorded oauth2-proxy/Keycloak fixture redirected anonymous health and WebSocket requests; an allowed user reached the canary after password/TOTP, with other-domain 403.", "components": ["streamlit-rolling", "oauth2-proxy-7154", "keycloak", "keycloak-2674"], "sources": ["streamlit-rolling:s5b7392df2d3a", "oauth2-proxy-7154:s088c1baa445d", "keycloak:sa20c823bfbf3", "keycloak-2674:sf802dc9c4313"], "status": "DEMONSTRATED", "evidence": "The anonymous health request got a `302`, and an anonymous websocket upgrade was redirected to the provider's authorization endpoint instead of upgraded."},
    "oauth2-proxy-unverified-email": {"text": "The recorded oauth2-proxy runs used v7.15.4, where the unverified user got a 500; the v7.15.6 release notes list a fix returning 403 instead of 500 when a user with an unverified email completes the OAuth2 callback, not observed here.", "components": ["oauth2-proxy"], "sources": ["oauth2-proxy:s7acbcc639708"], "status": "REASONED"},
    "verify-native-browser": {"text": "Native anonymous index is intentionally 200; browser comparisons must check protected content, valid users, domain/email denial and MFA rather than index status.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "DEMONSTRATED", "evidence": "The anonymous index returned `200` by design, and the anonymous browser was sent to the provider's sign-in page."},
    "verify-mfa": {"text": "Recorded allowed native user reached the canary after TOTP; wrong code retained the provider's code prompt, using a loopback Keycloak fixture rather than Google.", "components": ["streamlit-rolling", "keycloak", "keycloak-2674"], "sources": ["streamlit-rolling:s5b7392df2d3a", "keycloak:sa20c823bfbf3", "keycloak-2674:sf802dc9c4313"], "status": "DEMONSTRATED", "evidence": "The allowed user rendered the canary after enrolling and then entering TOTP codes; a wrong code kept them at the one-time-code prompt."},
    "verify-external": {"text": "From another host any direct 8501 HTTP response is an exposure; refusal/no-route is not proof and DNS/local errors/timeouts are inconclusive; second-host vantage was unavailable.", "components": ["streamlit", "curl", "streamlit-rolling"], "sources": ["streamlit:s5ed85f4c7124", "streamlit:s265aca8c4080", "streamlit-rolling:s66e514173b37", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [2]},
    "verify-local-reachability": {"text": "Recorded same-host probe distinguished a listening address from another loopback address; it does not demonstrate the external scenario.", "components": ["curl", "streamlit-rolling"], "sources": ["streamlit-rolling:s66e514173b37", "curl:s2b2686afaf41"], "status": "DEMONSTRATED", "evidence": "**Block 3 from the same host:** `http=200` against the address Streamlit listened on, and `exit=7` against another loopback address."},
    "verify-pages": {"text": "Guide advice: test every protected page and operation with anonymous, allowed and disallowed users, restoring an isolated exposed canary comparison; broken WebSockets or blank pages are not positive controls.", "components": ["streamlit-rolling"], "sources": ["streamlit-rolling:s5b7392df2d3a"], "status": "REASONED"},
    "curl-version": {"text": "Use curl 7.75.0+ for diagnostic variables and keep certificate validation enabled.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "REASONED"},
    "verify-fence": {"text": "Both Verify fences remain REASONED because wildcard binding and second-host isolation were unavailable; the recorded loopback sub-results are separate historical demonstrated claims.", "components": ["streamlit", "curl", "streamlit-rolling"], "sources": ["streamlit:s5ed85f4c7124", "streamlit:s265aca8c4080", "streamlit-rolling:s66e514173b37", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1, 2]}
  }
}
````
<!-- version-basis:end -->
