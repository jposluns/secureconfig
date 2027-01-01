# SQLite HTTP front-ends: Datasette and sqlite-web

Datasette and sqlite-web are web apps for browsing and querying an SQLite database; sqlite-web can edit rows and drop tables. This guide helps your AI assistant configure them securely, including loopback binds, Datasette's permissions, sqlite-web's read-only mode where possible, TLS and login at a fronting layer, and an unprivileged account.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/sqlite-http-frontends.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Datasette container generator (pinned to a commit), sqlite-web package 0.8.1, sqlite-web tagged implementation 0.8.1, datasette-auth-passwords 1.1.1, datasette-write 0.4, Docker localhost-publication boundary 28.0.0, and curl minimum write-out version 7.75.0; 3 further sources are pinned to a commit and 12 carry no recorded version. Metadata reviewed 2026-09-27; documentation checked September 2026. The guide records 58 claims: 18 demonstrated by a check that ran; 40 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

An SQLite HTTP front-end turns a local file into a network service: **the port is the exposure**. Datasette allows anonymous browsing and read-only SQL by default; sqlite-web provides queries, imports, exports, row changes, and schema deletion. An unprotected, reachable instance exposes those capabilities. See Datasette permissions and sqlite-web features.

A reachable, unauthenticated, writable sqlite-web instance therefore permits compromise of the databases its process can modify. That is an inference from its documented capabilities, not a claim of automatic host compromise.

Use [sqlite.md](sqlite.md) for the files at rest and [web-exposure.md](web-exposure.md) for accidental file publication. Application-level SQL injection is outside this guide's scope; see the OWASP SQL Injection Prevention Cheat Sheet.

## Datasette

The stable changelog, rechecked on 2026-11-26, lists 0.65.6 (2026-11-15), which "Fixed a security issue where a database registered using `add_database(db, name=..., route=...)` with a route that differs from its name could be downloaded from `/<route>.db` by actors who were denied access to it." The entry adds that a `permission_allowed()` plugin hook that matched `view-database-download` against the route "will now be passed the database name instead." Before it, 0.65.5 fixed a table-permission bypass. This guide's advice: on the 0.65.x line, deploy 0.65.6 or a later 0.65.x release, check whether any database is registered with a route that differs from its name, check any such plugin hook after upgrading, and check the changelog when deploying. The stable changelog does not say whether any 1.0 alpha carries this fix, so on a 1.0 alpha, check that release's own changelog for it.

**Bind privately and inspect the deployment path.** Bare `datasette` invokes `serve`, whose defaults are `127.0.0.1:8001`; `-h/--host` and `-p/--port` override them. The following baseline serves an unchanging snapshot on loopback, disables arbitrary SQL by default, and disables whole-file downloads. The pathname is an example. See the CLI reference and settings reference.

```bash
datasette serve \
  --host 127.0.0.1 --port 8001 \
  --immutable /var/lib/sqlite-http/published.db \
  --setting default_allow_sql off \
  --setting allow_download off
```

Use `--immutable` only when the file will remain unchanged while served. SQLite skips locking and change detection in immutable mode; changing the file can produce incorrect results or corruption errors. A live database written by another process does not meet that condition. See Datasette immutable mode and SQLite URI semantics.

Packaging can widen exposure:

- Datasette's documented Docker command binds `0.0.0.0:8001` inside the container and publishes `8001:8001`. Container binding and host publication are separate decisions.
- At Datasette commit `caf238aac86ebe370959b25384d6e05f6a1e2359`, `make_dockerfile()` starts the command with `datasette serve --host 0.0.0.0`, adds `-i filename` for each supplied file (the CLI's immutable mode), then always adds `--cors --inspect-file inspect-data.json`. For truthy `metadata_file`, `template_dir`, `plugins_dir` and `version_note`, respectively, it adds `--metadata` with that filename, `--template-dir templates/`, `--plugins-dir plugins/` and `--version-note` with that value. For truthy `static`, each `(mount_point, path)` adds `--static mount_point:mount_point`; the path is not a command argument. Truthy `extra_options` is split on whitespace and appended token by token. The generator applies `shlex.quote()` to all tokens so far, then appends literal, unquoted `--port $PORT` and joins the tokens with spaces, in that order. See the pinned generator and immutable-option passages in Sources.

  The parameters `files`, `metadata_file`, `extra_options`, `branch`, `template_dir`, `plugins_dir`, `static`, `install`, `spatialite`, `version_note` and `secret` have no defaults in this function's signature; `environment_variables=None`, `port=8001` and `apt_get_extras=None` do. Falsy environment and apt inputs become empty containers, and `DATASETTE_SECRET` is set from `secret`. A truthy `branch` prepends its Datasette GitHub archive URL to `install`; otherwise the package name `datasette` is prepended. Truthy `spatialite` adds `python3-dev`, `gcc` and `libsqlite3-mod-spatialite` to the apt packages and sets `SQLITE_EXTENSIONS` to `/usr/lib/x86_64-linux-gnu/mod_spatialite.so`. The Dockerfile inserts an apt block only when the resulting list is nonempty, renders the environment entries, installs the selected packages and runs `datasette inspect` with the space-joined files and `--inspect-file inspect-data.json`. These branches affect the image or environment, not additional serve arguments. The `port` parameter supplies both `ENV PORT` and `EXPOSE`; it does not replace `$PORT` in the command. See the pinned generator passage.

  The Dockerfile uses shell-form `CMD`, with the command text following `CMD`, rather than a JSON argument array. In this guide's reasoning, the literal `$PORT` therefore needs shell expansion to become a numeric argument; the generator does not expand it. The pinned package tests assert the generated text with Docker calls mocked, including a changed `port` value; those assertions do not demonstrate container execution or runtime expansion. This guide's advice: review the generated command, not just its bind address.

  At this same commit, `datasette package` passes its port option (default 8001) to `temporary_docker_directory()`, which calls `make_dockerfile()` with file basenames and, only when the merged metadata is nonempty, `metadata.json`, and writes the Dockerfile. `datasette publish` registers publisher subcommands; the cited `cloudrun` publisher uses that wrapper without overriding its default port and adds `--setting force_https_urls on` unless `extra_options` already contains the substring `force_https_urls`. The cited `heroku` publisher instead uses `temporary_heroku_directory()` and writes a separate Procfile. See the pinned wrapper, package, publish-registration, Cloud Run caller and Heroku passages. These passages do not establish other publishing plugins' behaviour, or a relationship to the separately pinned Cloud Run implementation below.
- The inspected Cloud Run publisher uses `--allow-unauthenticated`. Cloud Run requires its ingress container to listen on `0.0.0.0`, supplies `PORT` with an ingress default of 8080, and terminates external TLS. That platform requirement does not supply application authorization.
- Review each `datasette-publish-*` plugin as another exposure path. For example, `datasette-publish-fly` documents an application hostname under `app.fly.dev`. No universal authentication default across publishing plugins was established.

Docker publishes to all host addresses by default when the mapping omits an address. For a proxy on the Docker host, use a mapping such as `-p 127.0.0.1:8001:8001`. Check direct routing and Docker's documented pre-28.0.0 localhost-publication caveat too; verify the resulting reachability.

**Configure authentication and authorization.** Requests have an actor; permissions decide what it may access. Metadata `allow` blocks cover instances, databases, tables, and canned queries. Authentication alone does not establish those restrictions.

Authentication plugins include datasette-auth-passwords and datasette-auth-github. The latter explicitly documents that anonymous access remains possible until permissions restrict it.

This illustrative metadata permits actor `analyst` and disables arbitrary SQL. It is authorization configuration, not a user database. Save it as `metadata.json` and add `--metadata metadata.json` to the launch command.

```json
{
  "allow": {"id": ["analyst"]},
  "allow_sql": false
}
```

`datasette --root` prints a one-use login URL that establishes the root actor through a cookie. It does not close anonymous access. Treat that URL as a credential per [secrets.md](secrets.md).

**Review every write capability.** The ordinary SQL interface is read-only. Writable canned queries use `"write": true`; plugins can provide further writes, rather than a global write mode.

For example, `datasette-write` adds `/db/-/write`, governed by the `datasette-write` permission and restricted to root by default. Installing it does not grant anonymous writes. Review other mutable plugins individually.

**Restrict SQL and exports separately.** The `?sql=` interface and its `.json?sql=` form expose arbitrary read queries. Read-only access still discloses data.

Table and view `allow` restrictions do not prevent arbitrary SQL from reading those objects; restrict SQL alongside table access. Metadata `allow_sql` can express actor-specific policy.

`--setting default_allow_sql off` changes the default `execute-sql` decision. There is no generic `--setting permissions` option in the stable settings reference.

Queries default to a one-second time limit and at most 1,000 returned rows at a time. Pagination can retrieve further rows, so the row limit is not a confidentiality boundary. Repeated expensive requests may still consume resources; that is an inference, not a demonstrated denial of service.

`allow_download` defaults on for immutable, file-backed databases. Make an explicit download decision when using `--immutable`; `--setting allow_download off` disables whole-file downloads, not ordinary data exports.

**Review browser-facing and auxiliary routes.** `--cors` adds `Access-Control-Allow-Origin: *` to JSON endpoints. Omit it unless cross-origin access is intended; its absence does not authenticate requests. Remember that the generated Dockerfile adds it.

`/-/metadata`, `/-/plugins`, `/-/versions`, `/-/settings`, and `/-/databases`, including their `.json` forms, expose configuration or instance details. Review them explicitly. The permissions debugger is separately restricted to root or an actor granted its permission; "internal" is not one access class.

Core `hash_urls` was removed in 0.61. Its replacement, `datasette-hashed-urls`, provides content-hash URLs for caching, not secrecy or authorization; omit it from this private-data baseline.

Datasette uses `asgi-csrf`, comparing the `ds_csrftoken` cookie with a `csrftoken` form field or `x-csrftoken` header. Preserve that protection for write-capable routes and review plugins using `skip_csrf`. It does not restrict anonymous reads.

Datasette signs secure values such as cookies with a secret, which the stable settings reference says can be passed with `--secret` or the `DATASETTE_SECRET` environment variable. Its default authentication plugin looks for a signed `ds_actor` cookie, which is also how the root login works. Without a configured secret, Datasette creates one at startup that resets on every restart, so authentication cookies do not stay valid; the baseline above sets none. In this guide's reasoning, anyone who holds the secret can sign a `ds_actor` cookie naming any actor, including root; the cited pages do not state this. Where sign-ins must survive restarts or redeploys, set a secret and treat it as a credential per [secrets.md](secrets.md): generate it randomly, as the settings reference does with Python's `secrets.token_hex(32)`, and keep it out of metadata, repositories and shared output. Also in this guide's reasoning, prefer `DATASETTE_SECRET` to `--secret` for `serve`, because a command-line value is readable in the process's argument list by other local accounts, while an environment value is readable by the same account and root.

The settings reference says `datasette package` and `datasette publish` generate a new secret on each deploy, and that a secret passed with `--secret` can be reused across deploys. At the pinned commit, `make_dockerfile()` sets `DATASETTE_SECRET` from its `secret` parameter and renders each environment entry as an `ENV` line, so the Dockerfile carries a line beginning `ENV DATASETTE_SECRET`. Docker documents that `ENV` values persist when a container is run from the image and can be viewed with `docker inspect`. In this guide's reasoning, anyone who can pull or inspect such an image can read the secret, so limit access to the image to accounts trusted with root on the deployment. Verify section D inspects an image to find the entry. See the settings, authentication, CLI, pinned generator and Dockerfile `ENV` passages in Sources.

Keep plugin secrets out of public metadata through the documented environment or file indirection. Handle root login URLs and credential files per [secrets.md](secrets.md).

## sqlite-web

At the time of writing, sqlite-web defaults to `127.0.0.1:8080`. Overrides are `-H/--host`, with uppercase `H`, and `-p/--port`. Its UI supports arbitrary queries, imports and exports, row insert/update/delete, and dropping schema objects.

The project Dockerfile starts with `-H 0.0.0.0` and exposes 8080; the README publishes `8080:8080`. For a proxy on the Docker host, use an explicit loopback publication such as `-p 127.0.0.1:8080:8080`, then verify it externally.

Authentication requires a nonempty password. In the tagged sqlite-web 0.8.1 implementation, `-P/--password` enables password setup: it uses `SQLITE_WEB_PASSWORD` when that variable is nonempty and otherwise prompts; the variable is read only inside that option's branch. In this guide's assessment of that release, the environment variable alone therefore does not enable authentication. The browser login uses one shared password, without per-table roles.

For the shared proxy-authentication pattern below:

```bash
sqlite_web \
  --host 127.0.0.1 --port 8080 \
  --read-only /var/lib/sqlite-http/published.db
```

`--read-only` opens the database using SQLite `mode=ro`. It reduces exposure to reads; it does not authenticate callers. The path is an example.

The inspected query handler executes a read through GET, while writes and scripts require POST; the drop handler also deletes through POST. Use a harmless read GET to establish anonymous access.

sqlite-web documents native TLS through `--ssl-cert` and `--ssl-key`; the recommended deployment here still uses the shared TLS proxy.

sqlite-web 0.8.1 from PyPI showed no CSRF check on its insert route on loopback: an authenticated `POST` insert with no token and a foreign `Origin` header wrote a row, and the insert form contains no CSRF field. Its session cookie was set with `HttpOnly; Path=/` and no `SameSite` or `Secure` attribute, even over TLS, so whether a browser sends it on a cross-site request depends on that browser's default. Prefer `--read-only` behind the proxy. The flags and routes described here matched the installed 0.8.1 package for everything the loopback runs exercised.

## Fronting layer, TLS, and least privilege

For a same-host deployment, keep both origins on loopback and put the complete application behind TLS and authentication. Datasette documents reverse-proxy deployment. Follow [nginx.md](nginx.md) or [caddy.md](caddy.md), applying Basic authentication to every route, including SQL, JSON, exports, downloads, and auxiliary paths. See Datasette proxy deployment, nginx HTTPS, nginx Basic authentication, and Caddy Basic authentication.

For human access, use an identity-aware proxy: [cloud-identity-proxies.md](cloud-identity-proxies.md) covers Google IAP and [cloudflare.md](cloudflare.md) covers Cloudflare Access. Both evaluate access before forwarding requests.

Neither core tool supplies native MFA in the reviewed authentication interfaces. Enforce MFA at the identity provider per [mfa.md](mfa.md), or through Cloudflare Access independent MFA.

For private access, see [tailscale.md](tailscale.md). Serve shares within the tailnet; Funnel publishes to the internet. Verify which is configured.

A proxy login must not be bypassable through another published origin or provider hostname. Inventory and test those paths separately; IAP specifically documents direct-backend and Cloud Run hostname bypass precautions.

Run the service under a dedicated unprivileged OS account with access only to the intended databases. Prefer a curated snapshot whose file and parent directory the serving account cannot modify. This recommendation follows from SQLite's direct filesystem access and its warning about files writable across security boundaries. Reuse [sqlite.md](sqlite.md) section 3 for permissions, sidecars, and temporary files, adapting ownership for a read-only serving account.

## Verify

REASONED: historical service-run overview, not a new demonstration; a live Datasette, sqlite-web or Caddy stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. All five shell blocks passed bash -n and ShellCheck 0.11.0 without output, and local metadata JSON parsing printed metadata JSON parsed. Block A printed `STUB sudo <ss> <-tlnp>`; 42 block B/C guard runs rejected invalid fixtures with exit 2 and refusal messages, and valid fixtures printed curl argument records with exit 0. These local checks do not establish HTTP behavior. Exposed routes return protected data anonymously; fixed authentication denies or filters it, per the guide's cited Datasette authentication and permissions (rolling documentation, checked September 2026) and sqlite-web README, features, options, and Docker usage (sqlite-web 0.8.1 from PyPI, tested on loopback). The following is the historical authoring record. The service outcomes below were **demonstrated on loopback** against Datasette 0.65.5 (with datasette-auth-passwords 1.1.1 and datasette-write 0.4) and sqlite-web 0.8.1, installed from PyPI into a virtual environment, with every server on 127.0.0.1 and, for the HTTPS blocks, native TLS or a Caddy TLS proxy with certificates from a private test CA that curl trusted through `CURL_CA_BUNDLE`. Blocks B and C ran as printed with only their placeholders substituted. What those runs do not show is marked **REASONED** where it occurs, with its reason and basis in the cited vendor documentation. Those runs, and the loopback runs recorded below, used earlier forms of blocks A, B and C, which did not classify their results. Block A now refuses with status 2 when `ss` is not installed, exits 3 if `ss` fails and otherwise 0, block B classifies its response by the step named on its `set --` line, and block C compares the authorized and anonymous responses against an expected text. Their current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026 with no network.

DEMONSTRATED: local shell preparation on 2026-10-05 in private /dev/shm scratch with Bash 5.3.9. All five shell blocks passed bash -n and the metadata JSON parsed. An unescaped URL apostrophe failed bash -n with exit 2; proper escaping forwarded one intact URL argument to an explicitly substituted curl argument recorder. Blocks B and C forwarded -q -g, --noproxy and error write-out options, without -k or redirect-following. These are local argument checks, not HTTP observations, and they ran on earlier forms of blocks B and C, which did not classify their results; the current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Use Bash with real, unshadowed builtins and curl 7.75.0 or newer. Paste whole subshells and substitute inside the single quotes. A literal apostrophe requires proper shell escaping; do not simply paste it between those quotes. Use URLs without embedded credentials or signed tokens. Every curl begins with `-q -g`, disables environment proxies, and reports the error text. Do not add `-k` or redirect-following.

### A. Listener inventory

REASONED: listener-inventory scope; a live Datasette/sqlite-web stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The Cloud Run ingress comparison also needs a provider deployment, and the root inventory needs sudo; neither was available. Block A passed bash -n and ShellCheck 0.11.0 without output and a sudo stub printed `STUB sudo <ss> <-tlnp>`, exiting 0; no privileged inventory ran. That run covered an earlier form of block A, which ran `sudo ss -tlnp` at top level; its current form, which refuses with status 2 when `ss` is not installed, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Expect a wildcard origin in the exposed state and the intended loopback listeners in the fixed same-host state, per the guide's cited ss manual, Datasette CLI reference (rolling documentation, checked September 2026), and sqlite-web README, features, options, and Docker usage (sqlite-web 0.8.1 from PyPI, tested on loopback). Host publication is separate per Docker port publishing (Docker's pre-28.0.0 localhost-publication caveat) and Cloud Run container contract. The following capability statements describe the historical authoring environment. **The fixed bind demonstrated on loopback; a wildcard bind and container publications REASONED** (the host forbids binding every interface and has no container runtime). On the deployment host, inspect the complete listener table:

REASONED: following block; the cited ss and deployment documentation supplies the full inventory check; sudo, wildcard binding and container publication were unavailable. Only the unprivileged loopback inventory is recorded as demonstrated below. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH, so the `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it.

```bash
(                                       # a subshell, so the exit below ends only the subshell
  command -v ss >/dev/null 2>&1 || { echo "ss is not installed here; not listing sockets"; exit 2; }
  if sudo ss -tlnp; then
    set -- 0
  else
    echo "sudo ss -tlnp exit $?: the listener table could not be read, and an inspection error followed by an empty table is inconclusive"; set -- 3
  fi
  echo "block exit $1; every listener is an unclassified observation, including IPv6 entries and unexpected ports, so judge it yourself: a wildcard origin bind is the finding"
  exit "$1"
)
```

For the same-host examples, expect `127.0.0.1:8001` and/or `127.0.0.1:8080`, owned by the intended processes. A wildcard origin bind is the finding. Read IPv6 entries and unexpected ports too. An inspection error followed by an empty table is inconclusive. These example ports match the documented CLI defaults; substitute the actual configured ports when testing. On loopback, bare `datasette serve` with no host or port flag listened on `127.0.0.1:8001` and bare `sqlite_web` on `127.0.0.1:8080`, as `ss -tlnp` run without `sudo` by the same account showed (the authoring host has no `sudo`).

REASONED: publication boundaries from the cited Docker and Cloud Run documentation; no container runtime or provider deployment is available. Inspect container publications separately: Docker forwarding can expose a port without a corresponding host listening process. A wildcard bind inside a container is distinct from a public host publication; managed ingress such as Cloud Run also has its own binding contract. Confirm those boundaries through configuration and external probes.

### B. Direct reachability and anonymous access

REASONED: historical direct, provider and proxy comparison scope; a live Datasette/sqlite-web stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. An external vantage, provider deployment, and IAP or Cloudflare Access tenancy remain prerequisites for those comparisons. Block B passed bash -n and ShellCheck 0.11.0 without output; across ordinary Bash, set -u, and set -u with IFS=0, placeholders, missing assignments, empty URLs, non-HTTP schemes and userinfo exited 2 with their refusal messages, while valid URLs exited 0 and printed one STUB curl argument record. Those runs covered an earlier form of block B; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Exposed paths return protected data anonymously; fixed protected routes deny or filter it, and a loopback-only direct origin gives no answer from an external vantage after a successful local control. Those outcomes are per the guide's cited Datasette authentication and permissions (rolling documentation, checked September 2026), sqlite-web README, features, options, and Docker usage (sqlite-web 0.8.1 from PyPI, tested on loopback), Caddy Basic authentication (rolling documentation, checked September 2026), Google IAP overview and origin protection, and Cloudflare Access HTTP applications. The following is the historical authoring record, including its missing second network and provider deployment. **Demonstrated on loopback against both tools; an external vantage and provider hostnames REASONED** (the host has no second network and no provider deployment). The same-host reverse proxy was demonstrated with Caddy (section C); identity-aware-proxy routes are REASONED, since no IAP or Cloudflare Access tenancy was available.

REASONED: deployment controls from the cited route and proxy documentation; no external vantage or provider deployment is available. First obtain a successful local control against the running backend. Then run the block from an authorized external testing host against each direct origin and provider hostname, followed by the published HTTPS routes. For a protected route, establish section C's authorized positive control first. Use disposable databases for any local exposed-state reproduction.

REASONED: following block; the complete deployment scenario needs an external vantage and provider deployment, neither available. Its direct-origin and provider reachability and anonymous-access expectations follow the cited Datasette/sqlite-web routes, deployment and proxy documentation, because no running frontend, external test path or provider deployment is available for these service checks; the separate loopback outcomes and local guard observations are recorded below. The block's second value names the step: `control` for the local control, `direct` for a direct origin probed from the external testing host, and `route` for a provider hostname or published route. With `direct` it exits 1 for any HTTP response and 0 for a curl exit 7 or 28, whose err text you read; `control` and `route` exit 0 with an unclassified-observation line when a response arrives, and any other curl failure exits 3. In November 2026, stub-client runs of this block under LC_ALL unset and C.UTF-8 refused a non-ASCII URL with exit 2 and the punycode message before any probe, and gave the same output as before for ASCII and xn-- values and the placeholders.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTP_OR_HTTPS_URL' 'REPLACE_WITH_control_OR_direct_OR_route'   # the URL, then control (the local control against the running backend), direct (a direct origin, probed from the external testing host) or route (a provider hostname or published route)
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo 'exactly one URL and one of control, direct or route required; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ''|*REPLACE_WITH_*|*YOUR_PUBLIC_IP*) echo 'substitute the target URL; not probing'; exit 2 ;;
  esac
  case "$1" in http://?*|https://?*) ;; *) echo 'HTTP or HTTPS required; not probing'; exit 2 ;; esac
  case "$1" in *@*|*[[:cntrl:]]*) echo 'userinfo or control character rejected; not probing'; exit 2 ;; esac
  case "$2" in control|direct|route) ;; *) echo 'substitute control, direct or route as the second value; not probing'; exit 2 ;; esac
  set -- "$1" "$2" "$(if curl -q -g -sS -i --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --url "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the URL, the step, the response with its write-out line, then curl's exit status
  printf '%s' "$3"
  case "$2:$4" in
    direct:0) echo "FINDING: the direct origin answered, and any HTTP response from a direct origin, including 401, 403 or 404, proves that path answered"; set -- 1 ;;
    direct:7|direct:28) echo "unclassified observation: a refusal or timeout supports isolation only after confirming the target and a successful local control"; set -- 0 ;;
    control:0) echo "unclassified observation: the local control answered; confirm from the response that it came from the running backend"; set -- 0 ;;
    route:0) echo "unclassified observation: a database listing, schema result or protected rows without credentials is the finding, and a denial or the configured login redirect with no protected data is the fixed state"; set -- 0 ;;
    control:*) echo "curl exit $4: the local control failed; inconclusive"; set -- 3 ;;
    *) echo "curl exit $4: DNS, TLS and local socket errors prove nothing about exposure; inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; the response headers, its body and curl's err text are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: following block; the local request examples and query targets in the table below follow the cited Datasette/sqlite-web routes documentation, and no running frontend is available to answer them. For a disposable `published.db` containing at least one table, these are local control examples:

| Tool | UI | Read query |
|---|---|---|
| REASONED: request targets from the cited Datasette query and JSON API documentation; no running Datasette fixture is available. Datasette | `http://127.0.0.1:8001/` | `http://127.0.0.1:8001/published.json?sql=SELECT+name+FROM+sqlite_master+LIMIT+1` |
| REASONED: request targets from the cited sqlite-web query handler; no running sqlite-web fixture is available. sqlite-web | `http://127.0.0.1:8080/` | `http://127.0.0.1:8080/query/?sql=SELECT+name+FROM+sqlite_master+LIMIT+1` |

REASONED: query-route provenance; a live Datasette/sqlite-web stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Block B passed bash -n and ShellCheck 0.11.0 without output; across ordinary Bash, set -u, and set -u with IFS=0, placeholders, missing assignments, empty URLs, non-HTTP schemes and userinfo exited 2 with their refusal messages, while valid URLs exited 0 and printed one STUB curl argument record. Those runs covered an earlier form of block B; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. An in-memory SQLite fixture with an items table ran SELECT name FROM sqlite_master LIMIT 1 and printed [('items',)]; this checks the query only. Exposed anonymous query routes return schema data and fixed protected routes deny or filter it. Those outcomes are per the guide's cited Datasette SQL queries and writable canned queries (rolling documentation, checked September 2026), Datasette JSON API and CORS (rolling documentation, checked September 2026), Datasette authentication and permissions (rolling documentation, checked September 2026), and sqlite-web implementation. The following source and package confirmation is the historical record. Datasette's query and JSON interfaces are documented; sqlite-web's GET route was traced to the inspected source and confirmed for the 0.8.1 package on loopback.

REASONED: external test scope from the cited deployment and curl references; no external testing host or provider deployment is available. For external testing, replace loopback with the actual deployment address, port, and path. Loopback on the testing machine cannot test the server's external exposure. Interpret the results as follows:

- REASONED: reachability interpretation from the cited curl and deployment references; no external vantage is available. **Reachability:** any HTTP response from a direct origin, including 401, 403, or 404, proves that path answered. A loopback-only origin should not answer externally. Refusal or timeout supports isolation only after confirming the target and a successful local control; DNS, TLS, and local socket errors are inconclusive.
- REASONED: exposure criteria from the cited query and authentication references; no live frontend fixture is available. **Anonymous exposure:** a bare GET of the UI, a `?sql=` route, or a `.json` route returns a database listing, schema result, or protected rows without credentials. That is the finding. The schema query reveals a name; repeat with a known nonsensitive row endpoint to check row access.
- REASONED: denial interpretation from the cited authentication references; no live protected frontend fixture is available. **Fixed:** a denial or the configured login redirect returns no protected data. A 200 login page is not query success, and an unexplained 404 does not prove authentication.
- REASONED: SQL comparison from the cited Datasette permissions and settings; no authorized browsing fixture is available. **SQL disabled:** an authorized browsing account still reaches its permitted table page but receives no SQL result. Check that browsing positive control separately.
- REASONED: proxy-only comparison; a live Caddy and Datasette stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Block C passed bash -n and ShellCheck 0.11.0 without output. Block C's guard runs across ordinary Bash, set -u, and set -u with IFS=0 showed that placeholders, missing assignments, empty URLs, non-HTTPS schemes, userinfo, missing header files and directories exited 2 with their refusal messages; valid URLs and a regular mode-0600 header file exited 0 and printed two STUB curl argument records, with only the header path forwarded. Those runs covered an earlier form of block C; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. An untrusted direct backend path exposes data; the fixed proxy path denies anonymous requests while allowing the authorized control, and requires backend isolation, per the guide's cited Caddy Basic authentication (rolling documentation, checked September 2026) and Datasette proxy deployment (rolling documentation, checked September 2026). The demonstration reference is historical. **Proxy-only authentication (demonstrated with Caddy; see section C):** a loopback backend may intentionally return data without credentials. Exposure exists when an untrusted caller reaches it or bypasses the proxy.

DEMONSTRATED: historical loopback runs at authoring against Datasette 0.65.5 and sqlite-web 0.8.1, recorded as observed. On loopback, block B against bare `datasette serve` returned the database listing, and the SQL JSON route returned the known row (`widget-canary`), both with `200`, and `/-/versions.json` answered `200` anonymously: the exposed state. Against the baseline command above, the SQL JSON route returned `403` while the table's JSON page still returned `200` (SQL disabled, browsing permitted), and `/published.db` returned `403`; without `--setting allow_download off` it returned `200`. `--cors` added `Access-Control-Allow-Origin: *`, absent without it. Bare `sqlite_web` answered the query GET with `200` anonymously, and an anonymous `POST` insert wrote a row to a disposable database; with `--read-only` the read still returned `200` and the insert changed nothing. `SQLITE_WEB_PASSWORD` set without `-P` left sqlite-web open (`200` anonymously), as the source reading above says; with `-P` the anonymous query GET got `302` to `/login/`. Block B in these runs was an earlier form that printed the response without classifying it; the current form prints the same response before its classification line and is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026.

### C. Authorized positive control versus anonymous access

REASONED: historical native-TLS, same-host proxy and identity-aware-proxy comparison scope; a live Datasette/sqlite-web stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Caddy TLS proxy reproduction also needs a listener under that isolation requirement, and IAP or Cloudflare Access header comparisons need their respective tenancy. Block C passed bash -n and ShellCheck 0.11.0 without output. Block C's guard runs across ordinary Bash, set -u, and set -u with IFS=0 showed that placeholders, missing assignments, empty URLs, non-HTTPS schemes, userinfo, missing header files and directories exited 2 with their refusal messages; valid URLs and a regular mode-0600 header file exited 0 and printed two STUB curl argument records, with only the header path forwarded. Those runs covered an earlier form of block C; its current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Exposed routes answer anonymously; fixed routes deny or filter anonymous data while returning it to the authorized control. Those outcomes are per the guide's cited Datasette authentication and permissions (rolling documentation, checked September 2026), sqlite-web README, features, options, and Docker usage (sqlite-web 0.8.1 from PyPI, tested on loopback), Caddy Basic authentication (rolling documentation, checked September 2026), Google IAP overview and origin protection, and Cloudflare Access HTTP applications. The following is the historical authoring record. **Demonstrated on loopback over native TLS; the same-host proxy demonstrated with Caddy; identity-aware-proxy headers REASONED, since no IAP or Cloudflare Access tenancy was available.**

DEMONSTRATED: local file preparation and block C guards on 2026-10-05 in private /dev/shm scratch with Bash 5.3.9 and a disposable Authorization header. The real file tests accepted a regular mode-0600 file and an explicitly substituted curl argument recorder received only its @path, not its contents. Missing, directory and mode-000 files exited 2 before the recorder ran. A mode-0644 file was also accepted, confirming the guard does not establish privacy; chmod 600 restored the private fixture. No service authentication was tested, and these runs used an earlier form of block C, with two values on its `set --` line; the current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Prepare a private mode-0600 header file per [secrets.md](secrets.md), containing the required Authorization, session Cookie, or fronting-layer headers. Only its path enters argv through `-H "@file"`. Keep credentials out of the URL, shell history, tracing, and shared output. The guard checks that the file is readable and regular; preparation must establish its privacy.

REASONED: positive-control selection from the cited query and permission references; no protected deployment or test identity is available. Choose a URL that returns known nonsensitive protected data. When arbitrary SQL is disabled, use a permitted table page or its JSON representation.

REASONED: following block; the complete fronting-layer scenario includes IAP or Cloudflare Access, and no tenancy was available. The cited authentication documentation supplies expectations; native-TLS and Caddy loopback outcomes are recorded below. The block's third value is a nonsensitive text that appears only in that protected data. It exits 3 when the authorized response lacks that text or a request fails, 1 when the anonymous response contains it, 0 when the control contains it and the anonymous response withholds it, and 2 for a guard refusal. In November 2026, stub-client runs of this block under LC_ALL unset and C.UTF-8 refused a non-ASCII URL with exit 2 and the punycode message before any probe, and gave the same output as before for ASCII and xn-- values and the placeholders.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_DATA_URL' 'REPLACE_WITH_AUTH_HEADER_FILE' 'REPLACE_WITH_EXPECTED_DATA_TEXT'   # the data URL, the header file, then a nonsensitive text that appears only in the protected data
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo 'exactly one URL, one file and one expected text required; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in ''|*REPLACE_WITH_*) echo 'substitute the data URL; not probing'; exit 2 ;; esac
  case "$1" in https://?*) ;; *) echo 'HTTPS required; not probing'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the authorization header file path
  case "$2" in ''|*REPLACE_WITH_*) echo 'substitute the header file; not probing'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the expected data text
  case "$3" in ''|*REPLACE_WITH_*) echo 'substitute the expected data text; not probing'; exit 2 ;; esac
  case "$1" in *@*) echo 'userinfo rejected; not probing'; exit 2 ;; esac
  case "$1$2$3" in *[[:cntrl:]]*) echo 'control character rejected; not probing'; exit 2 ;; esac
  [ -f "$2" ] || { echo 'regular header file required; not probing'; exit 2; }
  [ -r "$2" ] || { echo 'readable header file required; not probing'; exit 2; }

  set -- "$1" "$2" "$3" "$(if curl -q -g -sS -i --noproxy '*' --connect-timeout 5 --max-time 20 \
    -H "@$2" -w '\nauthorized http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --url "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"   # the authorized response with its write-out line, then curl's exit status
  printf '%s' "$4"
  set -- "$1" "$2" "$3" 0 "${4%$'\n'authorized http=*}" "$5"   # the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0), the response, then curl's exit status
  case "$6" in
    0)
      case "$5" in
        *"$3"*) echo "positive control: the authorized response contains the expected data" ;;
        *) echo "the authorized response does not contain the expected data, and HTTP success alone is insufficient: the control failed, so the comparison is inconclusive"; set -- "$1" "$2" "$3" 3 ;;
      esac ;;
    *) echo "curl exit $6: the authorized request failed, so the comparison is inconclusive"; set -- "$1" "$2" "$3" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" "$(if curl -q -g -sS -i --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nanonymous http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --url "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'*}" "${5##*$'\n'}"   # the status, the anonymous response with its write-out line, then curl's exit status
  printf '%s' "$5"
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'anonymous http=*}" "$6"
  case "$6" in
    0)
      case "$5" in
        *"$3"*) echo "FINDING: the anonymous response contains the expected protected data"; set -- "$1" "$2" "$3" 1 ;;
        *) echo "the anonymous response withholds the expected data" ;;
      esac ;;
    *) echo "curl exit $6: the anonymous request failed; inconclusive"; [ "$4" = 1 ] || set -- "$1" "$2" "$3" 3 ;;
  esac
  echo "block exit $4; the response headers and bodies, and the repeat with an authenticated but unauthorized account, are not classified, so judge them yourself"
  exit "$4"
)
```

- REASONED: authorization comparison from the cited authentication and permission references; no live deployment or test identities are available. The authorized response must contain the expected data; HTTP success alone is insufficient. Only then assess whether the anonymous response withholds that result. If the control fails, the comparison is inconclusive. Repeat with an authenticated but unauthorized account where actor permissions apply.

DEMONSTRATED: historical loopback runs at authoring, recorded as observed. On loopback, with the metadata above plus datasette-auth-passwords, the block returned the table's rows to the `analyst` session cookie (`authorized http=200`) and `403` anonymously; an authenticated `guest` got `403`, the unauthorized outcome, and the analyst got `403` on SQL under `allow_sql: false`. For sqlite-web with `-P`, the session cookie got the row with `200` and the anonymous request `302` to `/login/`. With datasette-write on a disposable database, an anonymous write got `403`, a root write without the CSRF token `403`, and with the token `302`, and the row was written. Under the same metadata, `/-/versions.json`, `/-/metadata.json`, `/-/plugins.json`, `/-/settings.json` and `/-/databases.json` returned `403` anonymously and `200` to a freshly logged-in analyst. Under the same metadata, `/-/metadata.json` showed that analyst both users' password hashes when they were written inline in the plugin configuration, but only the `$env` references when they were supplied through environment variables. Block C in these runs was an earlier form that printed both responses without comparing them; the current form prints the same responses before its classification lines and is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026.

DEMONSTRATED: historical loopback run of a Caddy TLS proxy at authoring, recorded as observed. The Caddy proxy was Caddy v2.11.4 (the release tarball, its SHA-256 equal to GitHub's published digest) on `127.0.0.1:8443` with `bind 127.0.0.1`, `auto_https off`, the admin API off and TLS files from the test CA, with [caddy.md](caddy.md)'s `basic_auth` in front of a Datasette that had no authentication of its own. Requests through that Caddy proxy to `/`, the SQL JSON route, `/published.db`, `/-/versions.json` and `/published/items.csv` returned `401` anonymously and `200` with the Basic credential, while the loopback backend answered each of those routes directly with `200`: the proxy-only pattern, safe only while nothing untrusted reaches the backend. Block C through the proxy gave `authorized http=200` with the rows and `anonymous http=401` with `www-authenticate: Basic realm="restricted"`. That block C run used an earlier form, which printed both responses without comparing them; the current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026.

DEMONSTRATED: historical local authoring checks, recorded as run. Local authoring checks passed: `bash -n` on all five shell blocks, parsing of the metadata JSON, and 120 guard executions covering 40 cases under ordinary Bash, `set -u`, and `set -u` with `IFS=0`. The cases included missing assignments or markers, shortened and extra arguments, embedded placeholders, invalid schemes, URL userinfo, control characters, invalid header-file paths, and valid argument forwarding. An isolated curl argument recorder measured guard behavior; the HTTP outcomes above were demonstrated separately on loopback. Those checks covered earlier forms of blocks A, B and C; their current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026.

DEMONSTRATED: local guard limits on 2026-10-05 in private /dev/shm scratch with Bash 5.3.9. Across 48 block B/C cases under ordinary Bash, set -u, and set -u with IFS=0, an explicitly substituted curl argument recorder ran with valid whole-block values, inherited matching marker/arguments, and pastes below the guards. Whole-block placeholders and omitted assignments without a matching marker exited 2 without calling it. These observations establish shell behavior only, and they covered earlier forms of blocks B and C, whose current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by drafting stub runs in October 2026. Partial pastes beginning below the guards remain unguarded. An inherited marker with exactly the expected arguments is indistinguishable from a complete assignment. Paste whole blocks; these checks do not claim otherwise.

**REASONED:** the cited vendor documentation is the basis for what the loopback runs could not show: a wildcard bind and container publications, an external vantage against direct origins and provider hostnames, the identity-aware-proxy pattern, and `ss` run as root.

### D. Datasette signing secret in an image

REASONED: image inspection per the guide's cited Dockerfile reference and pinned Datasette generator (caf238aac86ebe370959b25384d6e05f6a1e2359); no container runtime or built Datasette image is available in the authoring environment, so this check has not run. It is an inventory of one image, not a check of a fixed deployment. Where it runs: on a host whose Docker client can read the image, as an account already trusted with the secret, because the output shows it. Command: `docker image inspect`, with the image's name, tag or ID as its only argument. The Dockerfile reference says "To view an image's labels, use the `docker image inspect` command. You can use the `--format` option to show just the labels;" and gives `--format='{{json .Config.Labels}}'` as its example. It also says that values set with `ENV` "will persist when a container is run from the resulting image. You can view the values using `docker inspect`". In this guide's reading, `docker image inspect` reads images only, so a container with the same name is not inspected. The output includes every `ENV` value, the signing secret among them. So run the command in a terminal whose output is not recorded, logged or shared, and do not paste the output anywhere.

REASONED: outcome reading for the inspection above, from the cited pinned generator and Dockerfile reference; not observed, because no container runtime is available. Exposed: the image's environment values include an entry whose name is exactly `DATASETTE_SECRET`. That each entry shows as its name followed directly by `=` and its value is this guide's inference from the `ENV` and `docker run --env <key>=<value>` forms on the Dockerfile reference; no cited page shows the output. A longer name that only contains it, such as `X_DATASETTE_SECRET`, is not that entry. Anyone who can inspect or pull such an image can read the signing secret. Every image the pinned generator builds carries the entry, so for those images the fix is limiting who can pull or inspect them, which this check cannot test. Inventory result for this one image only: the command exits 0, you read its output in full, and it lists the image's environment values with none named exactly `DATASETTE_SECRET`. That says nothing about other images, the image history or how the running service receives its secret, so also check the Dockerfile or build configuration that produced the image. Inconclusive, never a pass: an error or non-zero exit, empty output, output you did not read in full, or output that shows no environment values at all, because that cannot be told from a read that missed them. The cited page's `--format` example reads `.Config.Labels`, but no cited page names the field that holds environment values, so this guide gives no `--format` template, and the full output, values included, is what you read.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Applicability checked on 2026-09-18: Datasette stable documentation then listed 0.65.5; the container-generator discussion here is scoped to commit `caf238aac86ebe370959b25384d6e05f6a1e2359`, not a tagged release or the separately pinned Cloud Run implementation. On 2026-11-26 the Datasette changelog was rechecked, and it now lists 0.65.6 (2026-11-15); the other Sources items keep their recorded check dates, and no run used 0.65.6. The sqlite-web source was inspected on moving `master`, identifying itself as 0.8.1; the released 0.8.1 package matched it for the flags and routes the loopback runs exercised. Runtime confirmation used Datasette 0.65.5, datasette-auth-passwords 1.1.1, datasette-write 0.4 and sqlite-web 0.8.1 from PyPI.

Every URL listed below was checked against the published page, except the sqlite-web 0.8.1 tag entries, which were checked against the locally extracted tag snapshot in October 2026, and the sudo sudoers manual entry, which was checked against the file at its tag on 2026-10-31. This list also records the source review.

- Datasette CLI reference (rolling documentation, checked September 2026; `serve` `--secret` option rechecked November 2026): https://docs.datasette.io/en/stable/cli-reference.html
- Datasette authentication and permissions (rolling documentation, checked September 2026; signed `ds_actor` cookie passage rechecked November 2026): https://docs.datasette.io/en/stable/authentication.html
- Datasette settings (rolling documentation, checked September 2026; secret configuration and publish secret passages rechecked November 2026): https://docs.datasette.io/en/stable/settings.html
- Datasette SQL queries and writable canned queries (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/sql_queries.html
- Datasette JSON API and CORS (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/json_api.html
- Datasette introspection routes (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/introspection.html
- Datasette Docker installation (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/installation.html
- Datasette proxy deployment (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/deploying.html
- Datasette publishing (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/publish.html
- Datasette container generator: <https://raw.githubusercontent.com/simonw/datasette/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py>
- Datasette generator parameters, command construction and Dockerfile (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py#L576-L655>
- Datasette temporary Docker directory wrapper (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py#L658-L736>
- Datasette publish command registration (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L173-L179>
- Datasette package command and port option (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L203-L306>
- Datasette immutable option (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L352-L358>
- Datasette Cloud Run generator caller (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/publish/cloudrun.py#L17-L244>
- Datasette Heroku separate Procfile path (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/publish/heroku.py#L21-L254>
- Datasette package text assertions with mocked Docker calls (caf238aac86ebe370959b25384d6e05f6a1e2359): <https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/tests/test_package.py#L11-L61>
- Datasette Cloud Run publisher: https://github.com/simonw/datasette/blob/e889403d3bbe143854262682161c98a57bdb6594/datasette/publish/cloudrun.py
- Datasette Fly publishing plugin: https://github.com/simonw/datasette-publish-fly
- Datasette immutable mode and hashed URLs (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/performance.html
- Datasette CSRF protection (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/internals.html#csrf-protection
- Datasette plugin secret configuration (rolling documentation, checked September 2026): https://docs.datasette.io/en/stable/plugins.html#secret-configuration-values
- Datasette changelog and security fixes (0.65.6 route download fix; 0.65.5 table-permission fix; Datasette core hash_urls removed in 0.61; rolling documentation, checked November 2026): https://docs.datasette.io/en/stable/changelog.html
- Datasette password authentication plugin (datasette-auth-passwords 1.1.1 used in the loopback demonstrations): https://github.com/simonw/datasette-auth-passwords/blob/1.1.1/README.md
- Datasette GitHub authentication plugin: https://github.com/simonw/datasette-auth-github
- Datasette write plugin (datasette-write 0.4 used in the loopback demonstrations): https://github.com/simonw/datasette-write/blob/0.4/README.md
- sqlite-web README, features, options, and Docker usage (sqlite-web 0.8.1 from PyPI, tested on loopback): https://github.com/coleifer/sqlite-web/blob/0.8.1/README.md
- sqlite-web implementation: https://raw.githubusercontent.com/coleifer/sqlite-web/825b4a050fe2a04e6c6cf4b8ee1f56eaea4feef2/sqlite_web/sqlite_web.py
- sqlite-web 0.8.1 tag f86cfc7613a511114a804720448d8a145c17cc79 version line (checked October 2026): https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L3
- sqlite-web 0.8.1 tag f86cfc7613a511114a804720448d8a145c17cc79 password option (checked October 2026): https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L1735-L1740
- sqlite-web 0.8.1 tag f86cfc7613a511114a804720448d8a145c17cc79 password branch (checked October 2026): https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L1944-L1956
- sqlite-web Dockerfile: https://raw.githubusercontent.com/coleifer/sqlite-web/7f6658b012a789f0b9418cad543e7798ce850130/docker/Dockerfile
- SQLite security: https://www.sqlite.org/security.html
- SQLite serverless architecture and filesystem access: https://www.sqlite.org/serverless.html
- SQLite URI semantics: https://www.sqlite.org/uri.html
- Docker port publishing (Docker's pre-28.0.0 localhost-publication caveat): https://docs.docker.com/engine/network/port-publishing/
- Dockerfile reference ENV persistence and `docker image inspect` (rolling documentation, checked November 2026): https://docs.docker.com/reference/dockerfile/#env
- Cloud Run container contract: https://docs.cloud.google.com/run/docs/container-contract
- nginx HTTPS configuration: https://nginx.org/en/docs/http/configuring_https_servers.html
- nginx Basic authentication: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Caddy Basic authentication (rolling documentation, checked September 2026): https://caddyserver.com/docs/caddyfile/directives/basic_auth
- Google IAP overview and origin protection: https://docs.cloud.google.com/iap/docs/concepts-overview
- Cloudflare Access HTTP applications: https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/
- Cloudflare independent MFA: https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/independent-mfa/
- Tailscale Serve and Funnel distinction: https://tailscale.com/docs/reference/tailscale-cli/serve
- curl manual (write-out variables `exitcode` and `errormsg` added in curl 7.75.0): https://curl.se/docs/manpage.html
- ss manual: https://man7.org/linux/man-pages/man8/ss.8.html
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- OWASP SQL injection prevention: https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- ds-container: Datasette container generator (caf238aac86ebe370959b25384d6e05f6a1e2359)
- web: sqlite-web package (0.8.1)
- web-tag-source: sqlite-web tagged implementation (0.8.1)
- ds-cloud: Datasette Cloud Run publisher (e889403d3bbe143854262682161c98a57bdb6594)
- fly: Datasette Fly publishing plugin (unknown)
- datasette-docs: Datasette documentation (rolling) (unknown)
- web-source: sqlite-web implementation (825b4a050fe2a04e6c6cf4b8ee1f56eaea4feef2)
- web-image: sqlite-web Dockerfile (7f6658b012a789f0b9418cad543e7798ce850130)
- passwords: datasette-auth-passwords (1.1.1)
- github-auth: datasette-auth-github (unknown)
- write: datasette-write (0.4)
- sqlite: SQLite documentation (unknown)
- docker: Docker localhost-publication boundary (28.0.0)
- cloudrun: Cloud Run documentation (unknown)
- nginx: nginx documentation (unknown)
- iap: Google IAP documentation (unknown)
- access: Cloudflare Access documentation (unknown)
- tailscale: Tailscale documentation (unknown)
- caddy-docs: Caddy documentation (rolling) (unknown)
- curl: curl minimum write-out version (7.75.0)
- ss: ss documentation (unknown)
- dockerfile-docs: Dockerfile reference (rolling) (unknown)

Claims (full source mapping in the JSON block below):

- release (REASONED; datasette-docs): The stable Datasette changelog, rechecked 2026-11-26, lists 0.65.6 (2026-11-15), fixing downloads, by actors denied access, of a database that add_database registered with a route differing from its name; 0.65.5 fixed a table-permission bypass. Guide advice: on 0.65.x deploy 0.65.6 or later 0.65.x, check such routes and permission_allowed() hooks matching them; on a 1.0 alpha check its changelog.
- datasette-bind (DEMONSTRATED; datasette-docs): Bare datasette serve without host or port flags listened on 127.0.0.1:8001 in the recorded unprivileged local ss inventory.
- immutable (REASONED; sqlite, datasette-docs): Guide advice: use --immutable only for an unchanged snapshot. SQLite skips locking/change detection, so changing it can yield incorrect results or corruption errors.
- datasette-docker (REASONED; datasette-docs): Documented Docker launch binds 0.0.0.0:8001 and publishes 8001:8001; container bind and host publication are separate.
- container-generator (REASONED; ds-container): At the pinned commit, make_dockerfile starts datasette serve --host 0.0.0.0, applies shlex.quote to all prior tokens, then appends literal unquoted --port $PORT in shell-form CMD; runtime expansion is undemonstrated. Package and publish cloudrun use the wrapper, Heroku a separate Procfile path (other publishers unestablished); guide advice: review the generated command, not just its bind address.
- cloudrun (REASONED; ds-cloud, cloudrun): Inspected publisher uses --allow-unauthenticated; Cloud Run requires 0.0.0.0 and PORT, ingress default 8080, with external TLS termination but no implied application authorization.
- publish-plugins (REASONED; fly, datasette-docs): Guide advice: review each publishing plugin and provider hostname. datasette-publish-fly documents app.fly.dev and no universal plugin authentication default was established.
- docker-publication (REASONED; docker): Address-less Docker publication binds all host addresses. Guide advice: use explicit host loopback mappings for 8001 or 8080, and check direct routing and the pre-28.0.0 caveat externally.
- actor-policy (REASONED; github-auth, datasette-docs): Metadata allow blocks authorize actors at instance, database, table and canned-query scope; authentication alone does not restrict access. GitHub authentication explicitly leaves anonymous access until permissions restrict it.
- root-url (REASONED; datasette-docs): datasette --root issues a one-use root-cookie login URL, not an anonymous-access restriction. Guide advice: treat the URL as a credential.
- canned-writes (REASONED; datasette-docs): Ordinary SQL is read-only; canned queries enable writes with write:true and plugins may add further mutable routes, not a global write mode.
- write-plugin (REASONED; write, datasette-docs): datasette-write adds /db/-/write governed by its own permission, root-only by default; installing it does not grant anonymous writes.
- sql-policy (REASONED; datasette-docs): ?sql= and .json?sql= allow arbitrary reads; table/view allow rules do not prevent SQL reading those objects. Set allow_sql policy or default_allow_sql off; no generic --setting permissions exists.
- query-limits (REASONED; datasette-docs): Queries default to a one-second time limit; repeated expensive requests may still consume resources, an inference rather than demonstrated denial of service.
- downloads (DEMONSTRATED; datasette-docs): allow_download defaults on for immutable file-backed databases; disabling it controls whole-file downloads, not ordinary exports. Local /published.db changed from 200 to 403.
- cors (DEMONSTRATED; datasette-docs): The local --cors run added Access-Control-Allow-Origin: *; the header was absent without the flag.
- introspection (REASONED; datasette-docs): /-/metadata, /-/plugins, /-/versions, /-/settings and /-/databases, including JSON forms, expose instance details; permissions debugger separately requires root or its permission.
- hash-urls (REASONED; datasette-docs): Core hash_urls was removed in 0.61; datasette-hashed-urls provides cache-oriented content hashes, not secrecy or authorization.
- csrf (REASONED; datasette-docs): Datasette asgi-csrf compares ds_csrftoken cookie with csrftoken form field or x-csrftoken header. Guide advice: preserve it for writes and review skip_csrf plugins. It does not restrict anonymous reads.
- plugin-secrets (DEMONSTRATED; passwords, datasette-docs): The local analyst saw inline password hashes in metadata, but only $env references after environment indirection.
- web-bind (DEMONSTRATED; web, web-source): Bare sqlite_web listened on 127.0.0.1:8080 in the recorded unprivileged local ss inventory.
- web-capabilities (REASONED; web): sqlite-web supports queries, imports/exports, row changes and dropping schema objects; reachable unauthenticated write access implies database compromise, not automatic host compromise.
- web-container (REASONED; web-image, web): sqlite-web Dockerfile starts -H 0.0.0.0 and exposes 8080; README publishes 8080:8080. Guide advice: use explicit loopback publication for a same-host proxy.
- web-password (DEMONSTRATED; web, web-source): Local SQLITE_WEB_PASSWORD without -P left anonymous query access at 200; with -P the anonymous query redirected to /login/.
- web-readonly (DEMONSTRATED; web, web-source, sqlite): In the local --read-only run the anonymous read still returned 200 while the insert changed nothing.
- web-methods (REASONED; web-source): Inspected sqlite-web query handler permits read GETs; writes, scripts and drops require POST. A harmless query GET establishes anonymous read access.
- web-tls (REASONED; web): sqlite-web documents native --ssl-cert and --ssl-key; this deployment baseline uses the shared TLS proxy.
- web-csrf (DEMONSTRATED; web, web-source): sqlite-web 0.8.1 loopback insert accepted an authenticated POST without a token and with foreign Origin; the form has no CSRF field. Guide advice: prefer read-only behind the proxy.
- web-cookie (DEMONSTRATED; web, web-source): sqlite-web 0.8.1 set HttpOnly; Path=/ without SameSite or Secure even over TLS; cross-site cookie sending therefore depends on browser defaults.
- fronting (REASONED; nginx, caddy-docs, datasette-docs): Guide advice: keep same-host origins on loopback and apply TLS and authentication to every UI, SQL, JSON, export, download and auxiliary route.
- identity-proxy (REASONED; iap, access): IAP and Cloudflare Access evaluate access before forwarding; no tenancy was available to demonstrate these routes.
- mfa (REASONED; web, access, datasette-docs): Neither reviewed core authentication interface supplies native MFA. Guide advice: enforce it at the identity provider or through Cloudflare Access independent MFA.
- tailnet (REASONED; tailscale): Tailscale Serve shares inside the tailnet; Funnel publishes publicly. Verify which path is configured.
- origin-bypass (REASONED; iap): Inventory direct origins and provider hostnames so proxy login cannot be bypassed; IAP documents backend and Cloud Run hostname precautions.
- os-account (REASONED; sqlite): Guide advice: use a dedicated unprivileged account and curated snapshot whose file and parent it cannot modify; protect sidecars and temporary files under SQLite filesystem authority.
- verify-inventory (REASONED; web, ss, docker, cloudrun, datasette-docs): Guide advice: inspect complete listener table, IPv6 and unexpected ports. Empty output after an error is inconclusive. Root ss, wildcard binds, Docker publication and managed ingress remain reasoned without sudo/container capability.
- verify-external (REASONED; web, iap, curl, datasette-docs): External origin/provider tests require a successful local control and actual deployment targets; any HTTP response proves reachability, while transport failures alone prove no isolation. No second network/provider deployment was available.
- verify-anonymous (REASONED; web, datasette-docs): UI, schema or row data without credentials is exposure; login pages, unexplained 404s and HTTP success alone do not establish protection. SQL-disabled tests also need an authorized browsing control.
- datasette-exposed (DEMONSTRATED; datasette-docs): Local bare Datasette returned listing and known SQL row with 200 and /-/versions.json anonymously with 200; baseline SQL returned 403 while table JSON still returned 200. Block B was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.
- web-exposed (DEMONSTRATED; web, web-source): Local bare sqlite-web returned query GET 200 anonymously and accepted an anonymous insert into a disposable database.
- verify-authorized (REASONED; web, curl, iap, access, datasette-docs): Private mode-0600 header file supplies credentials by path, not argv values. Guide advice: compare known authorized data with anonymous denial and repeat with an unauthorized actor. File guards establish readability/type, not privacy; identity-proxy scenarios lack a tenancy.
- actor-results (DEMONSTRATED; passwords, datasette-docs): Local password-plugin analyst cookie returned table rows with 200, anonymous and guest requests got 403, and analyst SQL got 403 under allow_sql:false. Block C was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.
- web-auth-results (DEMONSTRATED; web, web-source): Local sqlite-web -P session cookie returned the row with 200 and the anonymous request redirected to /login/.
- introspection-results (DEMONSTRATED; passwords, datasette-docs): Under the local metadata policy, all five auxiliary JSON routes returned 403 anonymously and 200 to a freshly logged-in analyst.
- caddy-results (DEMONSTRATED; caddy-docs, datasette-docs): Caddy v2.11.4 loopback TLS/Basic proxy denied anonymous UI, SQL, database download, versions and CSV with 401 and allowed credentials with 200; direct backend remained anonymous. Protection depends on backend isolation. Block C was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.
- local-checks (DEMONSTRATED; curl): Recorded bash parsing, metadata JSON parsing and 120 guard executions passed; curl argument recording tested guards separately from service outcomes. They covered earlier forms of blocks A, B and C; their current forms have the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.
- guard-limits (DEMONSTRATED; curl): Use Bash with real unshadowed builtins and curl 7.75.0 or newer; paste whole blocks, escape apostrophes, avoid credential URLs, and retain TLS verification. Partial pastes and inherited matching marker/arguments remain outside guard coverage. Those cases ran on earlier forms of blocks B and C; their current forms have the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.
- datasette-cli (REASONED; datasette-docs): Bare datasette invokes serve; -h/--host and -p/--port override its bind and port.
- web-cli (REASONED; web, web-source): sqlite-web -H/--host uses uppercase H and -p/--port overrides the port; the documented default is 127.0.0.1:8080.
- write-test (DEMONSTRATED; write, datasette-docs): Local anonymous write and root write without CSRF were denied; root write with the token returned 302 and wrote the row.
- secret-indirection (REASONED; datasette-docs): Keep plugin secrets out of public metadata with documented environment or file indirection, and protect root login URLs and credential files.
- web-auth-config (REASONED; web, web-source, web-tag-source): In tagged sqlite-web 0.8.1, a nonempty shared password requires -P/--password; SQLITE_WEB_PASSWORD is read only inside that option branch, and an unset or empty variable leads to a prompt. The shared login supplies no per-table roles.
- web-readonly-config (REASONED; web, web-source, sqlite): --read-only opens SQLite with mode=ro and reduces exposure to reads; it does not authenticate callers.
- cors-policy (REASONED; datasette-docs): --cors permits cross-origin JSON access and should be omitted unless intended; its absence does not authenticate requests.
- query-pages (REASONED; datasette-docs): Queries return at most 1,000 rows at a time by default; pagination retrieves more, so that limit is not a confidentiality boundary.
- signing-secret (REASONED; datasette-docs): Stable Datasette docs: a secret signs secure values such as cookies, including the signed ds_actor cookie behind default authentication and root login; --secret or DATASETTE_SECRET sets it, else one created at startup resets on restart. Guide inference: its holder can forge a ds_actor cookie for any actor. Guide advice: treat it as a credential and prefer the environment variable to argv.
- secret-image (REASONED; ds-container, datasette-docs, dockerfile-docs): Stable Datasette docs: package and publish generate a secret per deploy. At the pinned commit, make_dockerfile sets DATASETTE_SECRET from secret and writes it as a Dockerfile ENV line; Docker documents that ENV values persist in containers and are viewable with docker inspect. Guide inference: whoever can inspect or pull the image can read the secret. Guide advice: restrict such images.
- verify-secret (REASONED; ds-container, dockerfile-docs): Guide advice: run docker image inspect on one image where output is unrecorded; an environment entry named exactly DATASETTE_SECRET is the finding, an error, empty or unread output, or no environment values is inconclusive, and absence is an inventory result for that image only. Every image the pinned generator builds carries the entry. Not run.

````json
{
  "schema": 1,
  "checked": "2026-09-27",
  "documentation_checked": "2026-09",
  "body_sha256": "ff7322da6391d123ed6de09a1bc94903e336be67fdc0c13f051abdca3ac32328",
  "components": {
    "ds-container": {
      "name": "Datasette container generator",
      "basis": "caf238aac86ebe370959b25384d6e05f6a1e2359",
      "sources": {
        "s3c9be24424e0": "https://raw.githubusercontent.com/simonw/datasette/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py",
        "sffebbc2c5528": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py#L576-L655",
        "seae12396d87a": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/utils/__init__.py#L658-L736",
        "s9e735f75bf4b": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L173-L179",
        "s224af1264bb1": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L203-L306",
        "sf0ea47721a46": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/cli.py#L352-L358",
        "sae5997e91b6b": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/publish/cloudrun.py#L17-L244",
        "s735b0ff17b61": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/datasette/publish/heroku.py#L21-L254",
        "s2484732fbf31": "https://github.com/simonw/datasette/blob/caf238aac86ebe370959b25384d6e05f6a1e2359/tests/test_package.py#L11-L61"
      }
    },
    "web": {
      "name": "sqlite-web package",
      "basis": "0.8.1",
      "sources": {
        "s91f8591a5f84": "https://github.com/coleifer/sqlite-web/blob/0.8.1/README.md"
      }
    },
    "web-tag-source": {
      "name": "sqlite-web tagged implementation",
      "basis": "0.8.1",
      "sources": {
        "s1626cd0d975f": "https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L3",
        "s8c12f9aab57c": "https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L1735-L1740",
        "s30bba3ce63c6": "https://github.com/coleifer/sqlite-web/blob/0.8.1/sqlite_web/sqlite_web.py#L1944-L1956"
      }
    },
    "ds-cloud": {
      "name": "Datasette Cloud Run publisher",
      "basis": "e889403d3bbe143854262682161c98a57bdb6594",
      "sources": {
        "sf5859249ea9f": "https://github.com/simonw/datasette/blob/e889403d3bbe143854262682161c98a57bdb6594/datasette/publish/cloudrun.py"
      }
    },
    "fly": {
      "name": "Datasette Fly publishing plugin",
      "basis": "unknown",
      "sources": {
        "s2a2db4192225": "https://github.com/simonw/datasette-publish-fly"
      }
    },
    "datasette-docs": {
      "name": "Datasette documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s3e64933fe2e9": "https://docs.datasette.io/en/stable/changelog.html",
        "sb0aae2446988": "https://docs.datasette.io/en/stable/cli-reference.html",
        "sca59b58c5c84": "https://docs.datasette.io/en/stable/performance.html",
        "s8f2fe7a13b3f": "https://docs.datasette.io/en/stable/installation.html",
        "se7cc29f79be8": "https://docs.datasette.io/en/stable/publish.html",
        "s878851fd8eac": "https://docs.datasette.io/en/stable/authentication.html",
        "s824eb176fda7": "https://docs.datasette.io/en/stable/sql_queries.html",
        "s406cc998a5da": "https://docs.datasette.io/en/stable/internals.html#csrf-protection",
        "se154b0fa47dd": "https://docs.datasette.io/en/stable/settings.html",
        "s96c8e6562139": "https://docs.datasette.io/en/stable/json_api.html",
        "s1e93b280c5af": "https://docs.datasette.io/en/stable/introspection.html",
        "sb1b30f98f026": "https://docs.datasette.io/en/stable/plugins.html#secret-configuration-values",
        "s53e84082f6d1": "https://docs.datasette.io/en/stable/deploying.html"
      }
    },
    "web-source": {
      "name": "sqlite-web implementation",
      "basis": "825b4a050fe2a04e6c6cf4b8ee1f56eaea4feef2",
      "sources": {
        "s13d71c0a8cb2": "https://raw.githubusercontent.com/coleifer/sqlite-web/825b4a050fe2a04e6c6cf4b8ee1f56eaea4feef2/sqlite_web/sqlite_web.py"
      }
    },
    "web-image": {
      "name": "sqlite-web Dockerfile",
      "basis": "7f6658b012a789f0b9418cad543e7798ce850130",
      "sources": {
        "s4c81e6becc20": "https://raw.githubusercontent.com/coleifer/sqlite-web/7f6658b012a789f0b9418cad543e7798ce850130/docker/Dockerfile"
      }
    },
    "passwords": {
      "name": "datasette-auth-passwords",
      "basis": "1.1.1",
      "sources": {
        "sb6597be5af67": "https://github.com/simonw/datasette-auth-passwords/blob/1.1.1/README.md"
      }
    },
    "github-auth": {
      "name": "datasette-auth-github",
      "basis": "unknown",
      "sources": {
        "s90107b903580": "https://github.com/simonw/datasette-auth-github"
      }
    },
    "write": {
      "name": "datasette-write",
      "basis": "0.4",
      "sources": {
        "s073e10d21091": "https://github.com/simonw/datasette-write/blob/0.4/README.md"
      }
    },
    "sqlite": {
      "name": "SQLite documentation",
      "basis": "unknown",
      "sources": {
        "s4e4e320abf5b": "https://www.sqlite.org/uri.html",
        "s2721da91f8d2": "https://www.sqlite.org/serverless.html",
        "sadf0431c1271": "https://www.sqlite.org/security.html"
      }
    },
    "docker": {
      "name": "Docker localhost-publication boundary",
      "basis": "28.0.0",
      "sources": {
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/"
      }
    },
    "cloudrun": {
      "name": "Cloud Run documentation",
      "basis": "unknown",
      "sources": {
        "sb90a6c13388a": "https://docs.cloud.google.com/run/docs/container-contract"
      }
    },
    "nginx": {
      "name": "nginx documentation",
      "basis": "unknown",
      "sources": {
        "s6a0728ca7609": "https://nginx.org/en/docs/http/configuring_https_servers.html",
        "sf32ce2956917": "https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html"
      }
    },
    "iap": {
      "name": "Google IAP documentation",
      "basis": "unknown",
      "sources": {
        "saafdfc163fce": "https://docs.cloud.google.com/iap/docs/concepts-overview"
      }
    },
    "access": {
      "name": "Cloudflare Access documentation",
      "basis": "unknown",
      "sources": {
        "sfe56578bedf4": "https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/",
        "s06747cf7388c": "https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/independent-mfa/"
      }
    },
    "tailscale": {
      "name": "Tailscale documentation",
      "basis": "unknown",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve"
      }
    },
    "caddy-docs": {
      "name": "Caddy documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sbc2bd9599bd1": "https://caddyserver.com/docs/caddyfile/directives/basic_auth"
      }
    },
    "curl": {
      "name": "curl minimum write-out version",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    },
    "ss": {
      "name": "ss documentation",
      "basis": "unknown",
      "sources": {
        "sfc58f455acfa": "https://man7.org/linux/man-pages/man8/ss.8.html"
      }
    },
    "dockerfile-docs": {
      "name": "Dockerfile reference (rolling)",
      "basis": "unknown",
      "sources": {
        "sec7a3789cbd2": "https://docs.docker.com/reference/dockerfile/#env"
      }
    }
  },
  "claims": {
    "release": {"text": "The stable Datasette changelog, rechecked 2026-11-26, lists 0.65.6 (2026-11-15), fixing downloads, by actors denied access, of a database that add_database registered with a route differing from its name; 0.65.5 fixed a table-permission bypass. Guide advice: on 0.65.x deploy 0.65.6 or later 0.65.x, check such routes and permission_allowed() hooks matching them; on a 1.0 alpha check its changelog.", "components": ["datasette-docs"], "sources": ["datasette-docs:s3e64933fe2e9"], "status": "REASONED"},
    "datasette-bind": {"text": "Bare datasette serve without host or port flags listened on 127.0.0.1:8001 in the recorded unprivileged local ss inventory.", "components": ["datasette-docs"], "sources": ["datasette-docs:sb0aae2446988"], "status": "DEMONSTRATED", "evidence": "bare `datasette serve` with no host or port flag listened on `127.0.0.1:8001`"},
    "immutable": {"text": "Guide advice: use --immutable only for an unchanged snapshot. SQLite skips locking/change detection, so changing it can yield incorrect results or corruption errors.", "components": ["sqlite", "datasette-docs"], "sources": ["datasette-docs:sca59b58c5c84", "sqlite:s4e4e320abf5b"], "status": "REASONED"},
    "datasette-docker": {"text": "Documented Docker launch binds 0.0.0.0:8001 and publishes 8001:8001; container bind and host publication are separate.", "components": ["datasette-docs"], "sources": ["datasette-docs:s8f2fe7a13b3f"], "status": "REASONED"},
    "container-generator": {"text": "At the pinned commit, make_dockerfile starts datasette serve --host 0.0.0.0, applies shlex.quote to all prior tokens, then appends literal unquoted --port $PORT in shell-form CMD; runtime expansion is undemonstrated. Package and publish cloudrun use the wrapper, Heroku a separate Procfile path (other publishers unestablished); guide advice: review the generated command, not just its bind address.", "components": ["ds-container"], "sources": ["ds-container:s3c9be24424e0", "ds-container:sffebbc2c5528", "ds-container:seae12396d87a", "ds-container:s9e735f75bf4b", "ds-container:s224af1264bb1", "ds-container:sf0ea47721a46", "ds-container:sae5997e91b6b", "ds-container:s735b0ff17b61", "ds-container:s2484732fbf31"], "status": "REASONED"},
    "cloudrun": {"text": "Inspected publisher uses --allow-unauthenticated; Cloud Run requires 0.0.0.0 and PORT, ingress default 8080, with external TLS termination but no implied application authorization.", "components": ["ds-cloud", "cloudrun"], "sources": ["ds-cloud:sf5859249ea9f", "cloudrun:sb90a6c13388a"], "status": "REASONED"},
    "publish-plugins": {"text": "Guide advice: review each publishing plugin and provider hostname. datasette-publish-fly documents app.fly.dev and no universal plugin authentication default was established.", "components": ["fly", "datasette-docs"], "sources": ["datasette-docs:se7cc29f79be8", "fly:s2a2db4192225"], "status": "REASONED"},
    "docker-publication": {"text": "Address-less Docker publication binds all host addresses. Guide advice: use explicit host loopback mappings for 8001 or 8080, and check direct routing and the pre-28.0.0 caveat externally.", "components": ["docker"], "sources": ["docker:s1e53417c513d"], "status": "REASONED"},
    "actor-policy": {"text": "Metadata allow blocks authorize actors at instance, database, table and canned-query scope; authentication alone does not restrict access. GitHub authentication explicitly leaves anonymous access until permissions restrict it.", "components": ["github-auth", "datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "github-auth:s90107b903580"], "status": "REASONED"},
    "root-url": {"text": "datasette --root issues a one-use root-cookie login URL, not an anonymous-access restriction. Guide advice: treat the URL as a credential.", "components": ["datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "datasette-docs:sb0aae2446988"], "status": "REASONED"},
    "canned-writes": {"text": "Ordinary SQL is read-only; canned queries enable writes with write:true and plugins may add further mutable routes, not a global write mode.", "components": ["datasette-docs"], "sources": ["datasette-docs:s824eb176fda7"], "status": "REASONED"},
    "write-plugin": {"text": "datasette-write adds /db/-/write governed by its own permission, root-only by default; installing it does not grant anonymous writes.", "components": ["write", "datasette-docs"], "sources": ["datasette-docs:s406cc998a5da", "write:s073e10d21091"], "status": "REASONED"},
    "sql-policy": {"text": "?sql= and .json?sql= allow arbitrary reads; table/view allow rules do not prevent SQL reading those objects. Set allow_sql policy or default_allow_sql off; no generic --setting permissions exists.", "components": ["datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "datasette-docs:se154b0fa47dd", "datasette-docs:s824eb176fda7"], "status": "REASONED"},
    "query-limits": {"text": "Queries default to a one-second time limit; repeated expensive requests may still consume resources, an inference rather than demonstrated denial of service.", "components": ["datasette-docs"], "sources": ["datasette-docs:se154b0fa47dd", "datasette-docs:s824eb176fda7"], "status": "REASONED"},
    "downloads": {"text": "allow_download defaults on for immutable file-backed databases; disabling it controls whole-file downloads, not ordinary exports. Local /published.db changed from 200 to 403.", "components": ["datasette-docs"], "sources": ["datasette-docs:se154b0fa47dd"], "status": "DEMONSTRATED", "evidence": "`/published.db` returned `403`; without `--setting allow_download off` it returned `200`."},
    "cors": {"text": "The local --cors run added Access-Control-Allow-Origin: *; the header was absent without the flag.", "components": ["datasette-docs"], "sources": ["datasette-docs:s96c8e6562139"], "status": "DEMONSTRATED", "evidence": "`--cors` added `Access-Control-Allow-Origin: *`, absent without it."},
    "introspection": {"text": "/-/metadata, /-/plugins, /-/versions, /-/settings and /-/databases, including JSON forms, expose instance details; permissions debugger separately requires root or its permission.", "components": ["datasette-docs"], "sources": ["datasette-docs:s1e93b280c5af", "datasette-docs:s878851fd8eac"], "status": "REASONED"},
    "hash-urls": {"text": "Core hash_urls was removed in 0.61; datasette-hashed-urls provides cache-oriented content hashes, not secrecy or authorization.", "components": ["datasette-docs"], "sources": ["datasette-docs:s3e64933fe2e9", "datasette-docs:sca59b58c5c84"], "status": "REASONED"},
    "csrf": {"text": "Datasette asgi-csrf compares ds_csrftoken cookie with csrftoken form field or x-csrftoken header. Guide advice: preserve it for writes and review skip_csrf plugins. It does not restrict anonymous reads.", "components": ["datasette-docs"], "sources": ["datasette-docs:s406cc998a5da"], "status": "REASONED"},
    "plugin-secrets": {"text": "The local analyst saw inline password hashes in metadata, but only $env references after environment indirection.", "components": ["passwords", "datasette-docs"], "sources": ["datasette-docs:sb1b30f98f026", "passwords:sb6597be5af67"], "status": "DEMONSTRATED", "evidence": "`/-/metadata.json` showed that analyst both users' password hashes when they were written inline in the plugin configuration, but only the `$env` references when they were supplied through environment variables."},
    "web-bind": {"text": "Bare sqlite_web listened on 127.0.0.1:8080 in the recorded unprivileged local ss inventory.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "bare `sqlite_web` on `127.0.0.1:8080`, as `ss -tlnp` run without `sudo` by the same account showed"},
    "web-capabilities": {"text": "sqlite-web supports queries, imports/exports, row changes and dropping schema objects; reachable unauthenticated write access implies database compromise, not automatic host compromise.", "components": ["web"], "sources": ["web:s91f8591a5f84"], "status": "REASONED"},
    "web-container": {"text": "sqlite-web Dockerfile starts -H 0.0.0.0 and exposes 8080; README publishes 8080:8080. Guide advice: use explicit loopback publication for a same-host proxy.", "components": ["web-image", "web"], "sources": ["web-image:s4c81e6becc20", "web:s91f8591a5f84"], "status": "REASONED"},
    "web-password": {"text": "Local SQLITE_WEB_PASSWORD without -P left anonymous query access at 200; with -P the anonymous query redirected to /login/.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "`SQLITE_WEB_PASSWORD` set without `-P` left sqlite-web open (`200` anonymously), as the source reading above says; with `-P` the anonymous query GET got `302` to `/login/`."},
    "web-readonly": {"text": "In the local --read-only run the anonymous read still returned 200 while the insert changed nothing.", "components": ["web", "web-source", "sqlite"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2", "sqlite:s4e4e320abf5b"], "status": "DEMONSTRATED", "evidence": "with `--read-only` the read still returned `200` and the insert changed nothing."},
    "web-methods": {"text": "Inspected sqlite-web query handler permits read GETs; writes, scripts and drops require POST. A harmless query GET establishes anonymous read access.", "components": ["web-source"], "sources": ["web-source:s13d71c0a8cb2"], "status": "REASONED"},
    "web-tls": {"text": "sqlite-web documents native --ssl-cert and --ssl-key; this deployment baseline uses the shared TLS proxy.", "components": ["web"], "sources": ["web:s91f8591a5f84"], "status": "REASONED"},
    "web-csrf": {"text": "sqlite-web 0.8.1 loopback insert accepted an authenticated POST without a token and with foreign Origin; the form has no CSRF field. Guide advice: prefer read-only behind the proxy.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "an authenticated `POST` insert with no token and a foreign `Origin` header wrote a row, and the insert form contains no CSRF field."},
    "web-cookie": {"text": "sqlite-web 0.8.1 set HttpOnly; Path=/ without SameSite or Secure even over TLS; cross-site cookie sending therefore depends on browser defaults.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "Its session cookie was set with `HttpOnly; Path=/` and no `SameSite` or `Secure` attribute, even over TLS"},
    "fronting": {"text": "Guide advice: keep same-host origins on loopback and apply TLS and authentication to every UI, SQL, JSON, export, download and auxiliary route.", "components": ["nginx", "caddy-docs", "datasette-docs"], "sources": ["datasette-docs:s53e84082f6d1", "nginx:s6a0728ca7609", "nginx:sf32ce2956917", "caddy-docs:sbc2bd9599bd1"], "status": "REASONED"},
    "identity-proxy": {"text": "IAP and Cloudflare Access evaluate access before forwarding; no tenancy was available to demonstrate these routes.", "components": ["iap", "access"], "sources": ["iap:saafdfc163fce", "access:sfe56578bedf4"], "status": "REASONED"},
    "mfa": {"text": "Neither reviewed core authentication interface supplies native MFA. Guide advice: enforce it at the identity provider or through Cloudflare Access independent MFA.", "components": ["web", "access", "datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "web:s91f8591a5f84", "access:s06747cf7388c"], "status": "REASONED"},
    "tailnet": {"text": "Tailscale Serve shares inside the tailnet; Funnel publishes publicly. Verify which path is configured.", "components": ["tailscale"], "sources": ["tailscale:s5b9a9b15ae80"], "status": "REASONED"},
    "origin-bypass": {"text": "Inventory direct origins and provider hostnames so proxy login cannot be bypassed; IAP documents backend and Cloud Run hostname precautions.", "components": ["iap"], "sources": ["iap:saafdfc163fce"], "status": "REASONED"},
    "os-account": {"text": "Guide advice: use a dedicated unprivileged account and curated snapshot whose file and parent it cannot modify; protect sidecars and temporary files under SQLite filesystem authority.", "components": ["sqlite"], "sources": ["sqlite:s2721da91f8d2", "sqlite:sadf0431c1271"], "status": "REASONED"},
    "verify-inventory": {"text": "Guide advice: inspect complete listener table, IPv6 and unexpected ports. Empty output after an error is inconclusive. Root ss, wildcard binds, Docker publication and managed ingress remain reasoned without sudo/container capability.", "components": ["web", "ss", "docker", "cloudrun", "datasette-docs"], "sources": ["datasette-docs:sb0aae2446988", "web:s91f8591a5f84", "ss:sfc58f455acfa", "docker:s1e53417c513d", "cloudrun:sb90a6c13388a"], "status": "REASONED", "verify": [1]},
    "verify-external": {"text": "External origin/provider tests require a successful local control and actual deployment targets; any HTTP response proves reachability, while transport failures alone prove no isolation. No second network/provider deployment was available.", "components": ["web", "iap", "curl", "datasette-docs"], "sources": ["datasette-docs:s53e84082f6d1", "web:s91f8591a5f84", "iap:saafdfc163fce", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [2]},
    "verify-anonymous": {"text": "UI, schema or row data without credentials is exposure; login pages, unexplained 404s and HTTP success alone do not establish protection. SQL-disabled tests also need an authorized browsing control.", "components": ["web", "datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "datasette-docs:s824eb176fda7", "web:s91f8591a5f84"], "status": "REASONED", "verify": [2]},
    "datasette-exposed": {"text": "Local bare Datasette returned listing and known SQL row with 200 and /-/versions.json anonymously with 200; baseline SQL returned 403 while table JSON still returned 200. Block B was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.", "components": ["datasette-docs"], "sources": ["datasette-docs:sb0aae2446988", "datasette-docs:se154b0fa47dd", "datasette-docs:s96c8e6562139", "datasette-docs:s1e93b280c5af"], "status": "DEMONSTRATED", "evidence": "Against the baseline command above, the SQL JSON route returned `403` while the table's JSON page still returned `200` (SQL disabled, browsing permitted)"},
    "web-exposed": {"text": "Local bare sqlite-web returned query GET 200 anonymously and accepted an anonymous insert into a disposable database.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "Bare `sqlite_web` answered the query GET with `200` anonymously, and an anonymous `POST` insert wrote a row to a disposable database"},
    "verify-authorized": {"text": "Private mode-0600 header file supplies credentials by path, not argv values. Guide advice: compare known authorized data with anonymous denial and repeat with an unauthorized actor. File guards establish readability/type, not privacy; identity-proxy scenarios lack a tenancy.", "components": ["web", "curl", "iap", "access", "datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "web:s91f8591a5f84", "curl:s2b2686afaf41", "iap:saafdfc163fce", "access:sfe56578bedf4"], "status": "REASONED", "verify": [3]},
    "actor-results": {"text": "Local password-plugin analyst cookie returned table rows with 200, anonymous and guest requests got 403, and analyst SQL got 403 under allow_sql:false. Block C was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.", "components": ["passwords", "datasette-docs"], "sources": ["datasette-docs:s878851fd8eac", "passwords:sb6597be5af67"], "status": "DEMONSTRATED", "evidence": "the block returned the table's rows to the `analyst` session cookie (`authorized http=200`) and `403` anonymously; an authenticated `guest` got `403`, the unauthorized outcome, and the analyst got `403` on SQL under `allow_sql: false`."},
    "web-auth-results": {"text": "Local sqlite-web -P session cookie returned the row with 200 and the anonymous request redirected to /login/.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "DEMONSTRATED", "evidence": "For sqlite-web with `-P`, the session cookie got the row with `200` and the anonymous request `302` to `/login/`."},
    "introspection-results": {"text": "Under the local metadata policy, all five auxiliary JSON routes returned 403 anonymously and 200 to a freshly logged-in analyst.", "components": ["passwords", "datasette-docs"], "sources": ["datasette-docs:s1e93b280c5af", "datasette-docs:s878851fd8eac", "passwords:sb6597be5af67"], "status": "DEMONSTRATED", "evidence": "Under the same metadata, `/-/versions.json`, `/-/metadata.json`, `/-/plugins.json`, `/-/settings.json` and `/-/databases.json` returned `403` anonymously and `200` to a freshly logged-in analyst"},
    "caddy-results": {"text": "Caddy v2.11.4 loopback TLS/Basic proxy denied anonymous UI, SQL, database download, versions and CSV with 401 and allowed credentials with 200; direct backend remained anonymous. Protection depends on backend isolation. Block C was then in an earlier form; its current form has the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.", "components": ["caddy-docs", "datasette-docs"], "sources": ["caddy-docs:sbc2bd9599bd1", "datasette-docs:s53e84082f6d1"], "status": "DEMONSTRATED", "evidence": "Block C through the proxy gave `authorized http=200` with the rows and `anonymous http=401` with `www-authenticate: Basic realm=\"restricted\"`."},
    "local-checks": {"text": "Recorded bash parsing, metadata JSON parsing and 120 guard executions passed; curl argument recording tested guards separately from service outcomes. They covered earlier forms of blocks A, B and C; their current forms have the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "DEMONSTRATED", "evidence": "Local authoring checks passed: `bash -n` on all five shell blocks, parsing of the metadata JSON, and 120 guard executions covering 40 cases under ordinary Bash, `set -u`, and `set -u` with `IFS=0`."},
    "guard-limits": {"text": "Use Bash with real unshadowed builtins and curl 7.75.0 or newer; paste whole blocks, escape apostrophes, avoid credential URLs, and retain TLS verification. Partial pastes and inherited matching marker/arguments remain outside guard coverage. Those cases ran on earlier forms of blocks B and C; their current forms have the gate suite's bash -n and ShellCheck 0.11.0 passes and drafting stub runs.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "DEMONSTRATED", "evidence": "Across 48 block B/C cases under ordinary Bash, set -u, and set -u with IFS=0, an explicitly substituted curl argument recorder ran with valid whole-block values, inherited matching marker/arguments, and pastes below the guards. Whole-block placeholders and omitted assignments without a matching marker exited 2 without calling it."},
    "datasette-cli": {"text": "Bare datasette invokes serve; -h/--host and -p/--port override its bind and port.", "components": ["datasette-docs"], "sources": ["datasette-docs:sb0aae2446988"], "status": "REASONED"},
    "web-cli": {"text": "sqlite-web -H/--host uses uppercase H and -p/--port overrides the port; the documented default is 127.0.0.1:8080.", "components": ["web", "web-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2"], "status": "REASONED"},
    "write-test": {"text": "Local anonymous write and root write without CSRF were denied; root write with the token returned 302 and wrote the row.", "components": ["write", "datasette-docs"], "sources": ["datasette-docs:s406cc998a5da", "write:s073e10d21091"], "status": "DEMONSTRATED", "evidence": "With datasette-write on a disposable database, an anonymous write got `403`, a root write without the CSRF token `403`, and with the token `302`, and the row was written."},
    "secret-indirection": {"text": "Keep plugin secrets out of public metadata with documented environment or file indirection, and protect root login URLs and credential files.", "components": ["datasette-docs"], "sources": ["datasette-docs:sb1b30f98f026", "datasette-docs:s878851fd8eac"], "status": "REASONED"},
    "web-auth-config": {"text": "In tagged sqlite-web 0.8.1, a nonempty shared password requires -P/--password; SQLITE_WEB_PASSWORD is read only inside that option branch, and an unset or empty variable leads to a prompt. The shared login supplies no per-table roles.", "components": ["web", "web-source", "web-tag-source"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2", "web-tag-source:s1626cd0d975f", "web-tag-source:s8c12f9aab57c", "web-tag-source:s30bba3ce63c6"], "status": "REASONED"},
    "web-readonly-config": {"text": "--read-only opens SQLite with mode=ro and reduces exposure to reads; it does not authenticate callers.", "components": ["web", "web-source", "sqlite"], "sources": ["web:s91f8591a5f84", "web-source:s13d71c0a8cb2", "sqlite:s4e4e320abf5b"], "status": "REASONED"},
    "cors-policy": {"text": "--cors permits cross-origin JSON access and should be omitted unless intended; its absence does not authenticate requests.", "components": ["datasette-docs"], "sources": ["datasette-docs:s96c8e6562139"], "status": "REASONED"},
    "query-pages": {"text": "Queries return at most 1,000 rows at a time by default; pagination retrieves more, so that limit is not a confidentiality boundary.", "components": ["datasette-docs"], "sources": ["datasette-docs:se154b0fa47dd", "datasette-docs:s824eb176fda7"], "status": "REASONED"},
    "signing-secret": {"text": "Stable Datasette docs: a secret signs secure values such as cookies, including the signed ds_actor cookie behind default authentication and root login; --secret or DATASETTE_SECRET sets it, else one created at startup resets on restart. Guide inference: its holder can forge a ds_actor cookie for any actor. Guide advice: treat it as a credential and prefer the environment variable to argv.", "components": ["datasette-docs"], "sources": ["datasette-docs:se154b0fa47dd", "datasette-docs:s878851fd8eac", "datasette-docs:sb0aae2446988"], "status": "REASONED"},
    "secret-image": {"text": "Stable Datasette docs: package and publish generate a secret per deploy. At the pinned commit, make_dockerfile sets DATASETTE_SECRET from secret and writes it as a Dockerfile ENV line; Docker documents that ENV values persist in containers and are viewable with docker inspect. Guide inference: whoever can inspect or pull the image can read the secret. Guide advice: restrict such images.", "components": ["ds-container", "datasette-docs", "dockerfile-docs"], "sources": ["ds-container:sffebbc2c5528", "datasette-docs:se154b0fa47dd", "dockerfile-docs:sec7a3789cbd2"], "status": "REASONED"},
    "verify-secret": {"text": "Guide advice: run docker image inspect on one image where output is unrecorded; an environment entry named exactly DATASETTE_SECRET is the finding, an error, empty or unread output, or no environment values is inconclusive, and absence is an inventory result for that image only. Every image the pinned generator builds carries the entry. Not run.", "components": ["ds-container", "dockerfile-docs"], "sources": ["ds-container:sffebbc2c5528", "dockerfile-docs:sec7a3789cbd2"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
