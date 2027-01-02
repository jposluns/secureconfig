# Workflow and agent orchestrators: Prefect, Dagster, Airflow, Temporal, Flower, Argo

Prefect, Dagster, Airflow, Temporal, Flower and Argo Workflows schedule, run or monitor jobs and pipelines, and their consoles and APIs can start code on workers. This guide helps your AI assistant configure each securely, including no public UI or API, MFA for people, separate machine-client credentials, and limited worker egress.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/workflow-orchestrators.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Prefect Basic Auth minimum 3.1.8, Prefect Basic Auth fixes 3.6.22, Dagster OSS 1.13.24, Apache Airflow 3.4.1, Temporal Go SDK codec source v1.28.0, Temporal Server v1.28.4, Temporal API protos v1.50.1, and Flower v2.2.0, plus 15 more recorded bases; 7 further sources carry no recorded version. Metadata reviewed 2026-12-19; documentation checked October 2026. The guide records 63 claims: 3 demonstrated by a check that ran; 60 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

These webservers and UIs schedule and trigger arbitrary code execution across your infrastructure, and most
ship with no authentication at all. Keep every one of them off the public internet and add auth before
anyone but you can reach the port. The same baseline applies across all of them: keep each UI and API origin on
loopback or a restricted private network, require HTTPS and an authenticating reverse proxy with MFA at the
identity provider for browser access, and protect the API routes as well as the HTML ones, configuring
machine-client authentication separately from interactive MFA ([fronting-auth.md](fronting-auth.md),
[mfa.md](mfa.md), [docker.md](docker.md)). Because each of these executes arbitrary tasks, also restrict every
worker's and task's egress to the destinations it needs and deny cloud metadata and unrelated internal
services; inbound authentication does not constrain what an executing workload reaches outward
([egress-metadata.md](egress-metadata.md)).

## Prefect (self-hosted server)

There is no default authentication; `prefect server start` accepts unauthenticated API calls until you set
one up. Built-in Basic Auth first shipped in Prefect 3.1.8, but run 3.6.22 or newer: Prefect's 3.6.22 release notes record the fix for an auth bypass (PR #21063) and the switch of auth token comparisons to `hmac.compare_digest` (PR #21072). That floor is for authentication only and is not a general safe minimum: Prefect's 3.8.9 release notes remove `orjson` from `prefect` and `prefect-client` after a security disclosure, and the 3.9.8 release notes record the same removal. Earlier release notes record, among other auth items, auth headers passed to `/csrf` in 3.1.9, Basic Auth fixes in 3.1.13, server-side client auth string handling in 3.1.14 and auth for websockets in 3.3.5 (PR #17741). They also record CSRF protection support on internal server requests in 3.4.4 (PR #18157), the correct Basic Auth local storage key name in 3.4.8 (PR #18457), and authentication on the `/api/events/in` WebSocket from 3.6.14 (PR #20372). That list is a selection, not every auth change before the floor. This guide has not read PR #17741 or PR #20372, so which WebSocket routes required the auth string before 3.6.14 is not established here. Prefect's 3.8.3 release notes, after that floor, record sending the Basic auth header on the self-hosted events WebSocket handshake (PR #22813); this guide has not read that PR, so it does not establish how older clients fare against a server with the auth string set. Prefect's 3.8.0 release notes make the V2 UI the default for self-hosted servers (PR #22519), and its 3.9.4 release notes record that the UI v2 login redirect accepts only same-origin paths (PR #23980). Earlier titles show the V2 UI shipping before it became the default: Prefect's 3.7.0 release notes add a per-browser UI version switcher (PR #21706), and its 3.7.1 release notes preserve the trailing slash when redirecting to the V2 UI (PR #21912). The default does not decide which UI a link opens: as of 3.9.8, `server.py` serves a request that targets the V2 UI's base URL whenever the V2 bundle is mounted, whatever the default or the UI version cookie. Judged from those titles alone, 3.7.0 to 3.9.3 can serve a V2 UI whose login redirect did not yet have that same-origin limit, so upgrade a server in that range to 3.9.4 or newer. That target meets only the login redirect point: Prefect's 3.8.9 release notes say that release backports PR #24318, the `orjson` removal, to the 3.8 series, its 3.9.8 release notes record PR #24318 itself, and no release note from 3.9.0 to 3.9.7 mentions `orjson`. This guide's reading of those notes is that 3.9.0 to 3.9.7 still ship `orjson`, so a move from 3.8.9 to any of them brings it back; on the 3.9 series, run 3.9.8 or newer. This guide has not read the 3.7.x server source, so which release first mounted the V2 UI with its login redirect, and whether any release before 3.7.0 did, is not established here. Prefect's 3.7.7 release notes record a fix for the UI version redirect leaking an internal host behind a reverse proxy (PR #22406); this guide has not read that PR, but it bears on the reverse proxy this guide advises, and the 3.9.4 upgrade above includes it. Prefect's 3.9.6 release notes record sending auth and CSRF headers with UI v2 template validation requests (PR #24112), a client-side header fix like PR #22813. This guide has not read PR #22519, PR #23980 or PR #24112, so what the login redirect accepted before 3.9.4 is not established here. In the code that PR #21063 replaced, the server let an unauthenticated GET through whenever its path ended in `health` or `ready`, such as `/api/variables/name/system-health`, and PR #21063 also closed a crafted `Host` header that made a GET of another route, such as `/api/version`, read as a health path. PR #21072 replaced `!=` with `hmac.compare_digest` in the Basic auth middleware, the CSRF token check and the WebSocket auth token check, because `!=` stops at the first character that differs, a timing side channel that the PR says could in theory let an attacker guess a token character by character. Basic Auth uses a single administrator/password string, set on the server with
`PREFECT_SERVER_API_AUTH_STRING` (or the `server.api.auth_string` setting) and the identical value on every
client with `PREFECT_API_AUTH_STRING` (`api.auth_string`); the UI prompts for the string on first load. This
is unrelated to Prefect Cloud: `PREFECT_API_KEY` authenticates only to Prefect Cloud, and if it happens to be
set alongside `PREFECT_API_AUTH_STRING` on a client talking to a self-hosted server, the key takes precedence
and the request fails with 401. Store the auth string in a secret manager or a private `.env` file, never in
the repository ([secrets.md](secrets.md)). Treat access to the server API as access to credential-bearing Blocks
and workflow controls: Prefect 3.9.8 block-document read routes accept `include_secrets`, and
`Secret.get()` returns the underlying value. These source files do not establish per-caller authorization
for `include_secrets`; restrict API and worker access, and keep credentials out of flow parameters and logs.

As of Prefect 3.9.8, by reading its `server.py`, the auth string middleware is added only when the server's string is set, lets a request through without it only when the request is a GET whose path inside the API app is exactly `/health` or `/ready`, and compares the decoded Basic credential with `hmac.compare_digest`. That `/health` is the default of the `health_check_path` parameter of `create_api_app`, and `create_app` calls `create_api_app` without overriding it. In 3.9.8 `server.py` reads the server's string as `PREFECT_SERVER_API_AUTH_STRING`, and the `server.api` and `api` settings models each have an `auth_string` field, unset by default. That the server's string is the `server.api` field and the client's is the `api` field is this guide's reading. In 3.9.8 the `server.api` field `csrf_protection_enabled`, with the aliases `prefect_server_api_csrf_protection_enabled` and `prefect_server_csrf_protection_enabled`, defaults to `False`, and `server.py` adds its CSRF middleware only when `PREFECT_SERVER_CSRF_PROTECTION_ENABLED` is on. That this accessor reads that field, so that CSRF protection is off by default, is this guide's reading. PR #21072's diff of that middleware, as of 3.6.22, answers with 403 and `Invalid CSRF token or client identifier.` when no token is stored for the client identifier or the sent token differs. Prefect's 3.9.5 release notes record a fix that stops concurrent requests from invalidating each other's CSRF tokens (PR #23667); this guide has not read that PR or the 3.9.8 middleware. The UI gets its API address and auth mode from the server's UI settings route, which returns `PREFECT_UI_API_URL.value()` as its API URL and reports Basic auth when the server's string is set. The `server.ui` settings model has an `api_url` field, unset by default, with the aliases `prefect_server_ui_api_url` and `prefect_ui_api_url`. That the route's `PREFECT_UI_API_URL` reads that field, and which environment names set it, is this guide's reading too: the files it read do not show how accessors and environment names map to fields. By that field's description, an unset UI API URL falls back to `PREFECT_API_URL` if set, and otherwise to a URL built from `PREFECT_SERVER_API_HOST` and `PREFECT_SERVER_API_PORT`. `server.py` mounts the API app at the `PREFECT_SERVER_API_BASE_PATH` value in place of `/api`, so with a base path set the Verify block's `/api/flows/filter` does not reach the API; probe that base path instead. The `server.api` settings model has a `base_path` field, unset by default, with the example `/v2/api`; that this accessor reads that field is this guide's reading. Prefect's 3.2.7 release notes record that release adding the `PREFECT_SERVER_API_BASE_PATH` setting (PR #16967), and its 3.4.13 release notes record the internal client using the server base path configuration (PR #18668).

## Dagster (OSS)

The open-source `dagster-webserver` (as of 1.13.24, run directly or by `dagster dev`) binds `127.0.0.1` on port
3000 unless a flag or an environment variable sets the host or a nonzero port, and with no port set either way, or a port
of 0, it moves to a free port when 3000 is taken. The official Helm chart (as of 1.13.24) always passes `-h 0.0.0.0`,
on the Service port, 80 by default, behind a Service of type `ClusterIP` by default. In the open-source
`dagster-webserver` (as of 1.13.24), `build_middleware()` adds only a call-counting middleware and
`build_graphql_middleware()` adds none, so neither adds authentication; this guide therefore treats the
webserver as having no built-in login or access control.
Put it entirely behind an identity-aware fronting layer ([fronting-auth.md](fronting-auth.md)) or your own
reverse proxy with its own authentication ([nginx.md](nginx.md), [caddy.md](caddy.md)) plus MFA
([mfa.md](mfa.md)); for a proxy on the same host, bind the webserver explicitly with
`dagster-webserver --host 127.0.0.1 --port 3000`, and never publish the port directly.

## Apache Airflow

Airflow's own security model states it plainly: "Airflow doesn't support unauthenticated users by default"
and "Airflow is not designed to be exposed to untrusted users on the public internet"; every user of the UI
and API is assumed to be authenticated and known, and keeping it off the public internet is the deployment
manager's responsibility, not something the software enforces for you. The guidance below targets Airflow 3
(checked against 3.4.1 with FAB provider 3.12.0); earlier releases differ, so confirm your version. Airflow 2.11.0 governs API authentication through `[api] auth_backends`, defaulting to
`airflow.api.auth.backend.session`. Before 2.3 the setting was singular `auth_backend`; in 2.2.5 its default was
`airflow.api.auth.backend.deny_all`. Airflow 3's public API uses JWT independently of FAB's `[fab] auth_backends`.
Access is governed by a pluggable "auth manager". The default is the Simple Auth Manager, which the documentation marks for development and
testing only: it prints a warning banner on login, and its users and roles (`viewer`, `user`, `op`, `admin`)
come from `simple_auth_manager_users` in `[core]` (for example `bob:admin,peter:viewer`), with a password
auto-generated per user and printed to the webserver logs unless you set your own. For production, configure
the FAB auth manager instead: install the FAB provider, then set `[core] auth_manager` to
`airflow.providers.fab.auth_manager.fab_auth_manager.FabAuthManager` and confirm the effective manager with
`airflow config get-value core auth_manager`. `[fab] auth_backends` is a different setting that selects the
authentication backends for the FAB API, not the auth manager. Point FAB at LDAP, OAuth, or another real identity backend,
and put MFA at that identity provider ([mfa.md](mfa.md), [identity-providers.md](identity-providers.md)).
Switching FAB to another backend does not by itself retire local passwords. At FAB provider 3.9.0 the API token
endpoint falls back to the local database password check whenever LDAP is not the configured type or returns
no user, and that check ignores the configured type, so under LDAP, OAuth or another non-database backend any
active local user given a nonempty password still obtains API tokens without the identity provider or its MFA.
FAB provider 3.12.0 checks only the configured LDAP or database login and issues no token for other types.
The releases between 3.9.0 and 3.12.0 were not read for this guide, so the release that removed the fallback is
not known. Once FAB uses a backend other than database login, on any FAB provider older than 3.12.0 delete or
disable every local user given a nonempty password, such as the account the development Compose file creates.
This excludes users FAB 3.9.0 registers from LDAP or OAuth: it stores a hash of an empty password for them,
which the token endpoint never accepts because it refuses an empty password, and disabling them would also
block their identity provider login. If you set up FAB with an earlier form of this guide, on a provider older than
3.12.0 and with a login other than the database one, look now for local users that were given a nonempty password, and
delete or disable them as above, but first make sure that an administrator can still sign in through the identity
provider, with an account that is not one of these: that form did not name this way past it. Keep
`[core] simple_auth_manager_all_admins` unset or `False`, since setting it disables login and treats every
visitor as an admin, and with FAB leave `[fab] auth_role_public` and legacy `AUTH_ROLE_PUBLIC` in `webserver_config.py` unset.
A configured public role can make the FAB logged-in check pass for an anonymous visitor and can supply that
role's permissions; check the effective configuration and anonymous API behavior after deployment.

The official `docker-compose.yaml` takes the right first step and the wrong second one: it selects the FAB
auth manager, then seeds it with a known admin, `_AIRFLOW_WWW_USER_USERNAME` and `_AIRFLOW_WWW_USER_PASSWORD`
both defaulting to `airflow`, and gives the API a fallback signing secret, `AIRFLOW__API_AUTH__JWT_SECRET`
defaulting to `airflow_jwt_secret`, used whenever that variable is unset. Its header marks it
local-development only, but it is the quickstart the docs give for a local run, so a reader who brings it up
unchanged gets an `airflow`/`airflow` admin login exposed wherever port 8080 is reachable, and a
token-signing secret published in the vendor's file, which lets anyone forge an API token and impersonate an
existing user. Set the admin username and password before the first start creates the account (changing them
afterward does not reset the account already created, so update or delete that account instead), set your own
`AIRFLOW__API_AUTH__JWT_SECRET` (`openssl rand -hex 32`) and give it to every component that signs or
validates tokens. That is separate from the web and API signing secret `secret_key` (`[webserver] secret_key`
on 2.11.0, `[api] secret_key` on 3.4.1): provision a strong value for it too, because securing one does not
secure the other. Keep configuration exposure off as well (`AIRFLOW__WEBSERVER__EXPOSE_CONFIG=False` on 2.11.0,
`AIRFLOW__API__EXPOSE_CONFIG=False` on 3.4.1). An exposed Airflow is also a credential store: its Connections
and Variables hold credentials for the systems your DAGs reach, protected at rest by the `[core] fernet_key`, so
restrict permissions on Connections and Variables and protect the metadata database, the Fernet key, and any
secrets backend, since encryption at rest and UI masking do not stop an authorized workload from using them. An
empty `[core] fernet_key` selects `_NullFernet`, which does not encrypt newly stored values; configured
comma-separated keys use `MultiFernet`; preserve keys needed to decrypt existing ciphertext. Keep every secret out of the repository
([secrets.md](secrets.md)), and publish 8080 to loopback for the proxy (`127.0.0.1:8080:8080`) rather than to
every interface, behind your fronting layer.

## Temporal (self-hosted)

With no authorizer configured, the server runs the default `noopAuthorizer`, which the documentation says
"allows every API request, with no authentication or access control" at all, including administrative
operations. Configure both an `Authorizer` and a `ClaimMapper`: at Temporal Server v1.28.4, leaving either selector empty selects a no-op, and the
no-op claim mapper grants system-admin claims, so both matter. For the built-in JWT implementation set
`global.authorization.authorizer: default`, `global.authorization.claimMapper: default`, and a trusted
`global.authorization.jwtKeyProvider.keySourceURIs`, with frontend TLS configured, so
protected workflow API calls require sufficient mapped claims. The current Temporal security documentation's example JWT payload carries an audience claim (`"aud"`), but the v1.28.4 `global.authorization` keys include no audience setting. The programmatic equivalents for the built-in JWT
implementation are `temporal.WithAuthorizer()` and `temporal.WithClaimMapper()`. At v1.28.4 the built-in default authorizer permits two health-check APIs, the gRPC health check and `GetSystemInfo`, without claims. This is entirely separate from Web
UI login: the UI's own config reference documents an `auth` block whose `enabled` flag turns UI login on and
whose `providers` list carries each OIDC entry (`type: oidc`, `providerUrl`, `issuerUrl`, `clientId`,
`clientSecret`, `callbackUrl`, `scopes`) for SSO into the dashboard. `enabled` is a sibling of `providers`, not
a field inside a provider entry, and with environment configuration it is `TEMPORAL_AUTH_ENABLED=true` alongside
the `TEMPORAL_AUTH_*` provider settings. That only gates the UI, not the server API a worker or CLI talks to
directly. mTLS secures
internode and frontend traffic separately again. Set up both layers; MFA comes from whichever identity
provider the UI's OIDC settings point at. In the Temporal API protos (v1.50.1, the version Temporal Server v1.28.4 requires), a workflow's input and its result are fields of history events.
The server's architecture notes describe appending history events as durable writes to the persistence layer, and the data conversion documentation says results are stored encoded on the Temporal Service.
So keep plaintext credentials out of workflow inputs and results and fetch operational
secrets inside authorized workers; if you encrypt payloads with a Payload Codec, authenticate and restrict any
Codec Server independently of the UI and the frontend. The Temporal Go SDK v1.28.0 codec HTTP handler
accepts encode/decode POSTs without an authentication check; a deployed server needs its own access control.

## Flower (for Celery)

Flower binds every interface by default (as of v2.2.0, `--address` is empty, meaning all interfaces, and `--port`
defaults to 5555, unless `--unix_socket` names a socket path, `FLOWER_`-prefixed environment variables set them, or
a `flowerconfig.py` in the working directory, which it loads without being asked, does) with authentication disabled
unless you configure it. When no
authentication is configured its HTTP API
is disabled unless you set `FLOWER_UNAUTHENTICATED_API=true`, which at v2.2.0 also lets scripts on other websites read the API (`Access-Control-Allow-Origin: *`), so keep that unset and never read an API
rejection as proof the dashboard itself is protected. `--basic-auth="user1:password1,user2:password2"`
turns on HTTP Basic Auth with a comma-separated credential list; OAuth 2.0 login against Google, GitHub,
GitLab, or Okta is enabled by setting `--auth_provider` to the provider's handler class plus `--oauth2_key`,
`--oauth2_secret`, `--oauth2_redirect_uri`, and an `--auth` value naming the email addresses allowed
to sign in. At v2.2.0 `--auth` is not a general regular expression: it takes one address, a list of exact addresses separated by `|`, or one address whose local part holds a single literal `.*` wildcard, such as `.*@example.com`.
Flower refuses to start, logging `Invalid '--auth' option`, when the value has more than one `*`, a `*` together with `|`, or a `*` after the last `@` (or anywhere, when the value has no `@`). Supply the Basic Auth credential list through `FLOWER_BASIC_AUTH` and the OAuth client secret through
`FLOWER_OAUTH2_SECRET`, or set `basic_auth` and `oauth2_secret` in a protected configuration file, rather than on
the command line where they are readable in the process list ([secrets.md](secrets.md)). Prefer OAuth against a provider that enforces MFA over Basic Auth alone
([mfa.md](mfa.md)), and bind `--address=127.0.0.1` behind a proxy rather than relying on Basic Auth as the only
control.

With `--unix_socket` set to a filesystem path, Flower v2.2.0 passes Tornado a fixed mode, `0o777`, for the socket
file: each start deletes any socket left at that path, creates a new one and applies that mode, so a `chmod` of the
socket is undone at the next start. On Linux, connecting needs write permission on the socket and search permission
on every directory in its path, so the socket's mode lets any unprivileged local account that can search the
directory connect. A Linux process whose effective `CAP_DAC_OVERRIDE` or `CAP_DAC_READ_SEARCH` applies to the
directories bypasses the search check: root on the host does, and so does root in a container that shares the
host's user namespace, since Docker's default capabilities include `CAP_DAC_OVERRIDE`. A capability inside a
separate Linux user namespace applies only to files whose owner and group are mapped there. Put the socket in a directory of its own,
owned by Flower's user, with a group that only the proxy uses and mode `0750`, and with no ACL entry that grants
anyone else search. Set that owner, group and mode in whatever creates the directory, because files under `/run` are
cleared at boot and systemd's `RuntimeDirectory=` creates its directory with mode `0755` unless
`RuntimeDirectoryMode=` sets another. When the proxy runs in another container and shares the directory through a
volume, permissions are checked against numeric IDs, not names, after any user-namespace or idmapped-mount mapping,
so the proxy's process must hold the directory's group, as the kernel sees it, as its primary or a supplementary
group. Use a filesystem path, never an abstract socket name (one beginning with a NUL byte): Tornado applies no mode
to such a name, and on Linux file permissions have no meaning for abstract sockets.

## Argo Workflows

At Argo Workflows v3.7.18 and v4.1.4, Argo Server binds `:<port>` (`:2746` by default) using
Go's `tcp` listener: a wildcard bind, with IPv4/IPv6 availability determined by the host. There is no
bind-address flag. The CLI defaults are `--secure=true`, `--auth-mode=client` and `--hsts=true`;
flags or their `ARGO_*` environment equivalents can override them. Client mode uses the caller's
Kubernetes credentials and permissions. At v4.1.4 it also validates the token with a
`SelfSubjectReview`, requiring Kubernetes 1.28 or later.

**The shipped quick-start manifests override the authentication default.** At both tags,
`manifests/quick-start-minimal.yaml`, `manifests/quick-start-mysql.yaml` and
`manifests/quick-start-postgres.yaml` pass `--auth-mode server --auth-mode client`; v4.1.4 also ships
`manifests/quick-start-telemetry.yaml` with those arguments. They leave TLS enabled. Following the
quick-start therefore leaves 2746 open to anonymous callers who can reach it, acting with the
`argo-server` ServiceAccount's permissions. Its `argo-server-cluster-role` is bound cluster-wide and
permits creating, listing, updating and deleting workflows and templates, as well as getting and
creating Secrets. The quick-start also binds `argo-server-clusterworkflowtemplate-role`. These are
demo installations: the quick-start docs explicitly say they are unsuitable for production.

The sources used to build `manifests/install.yaml` set only `args: [server]`, retaining client auth
and TLS, and bind the same `argo-server-cluster-role` to the server account. The sources for
`manifests/namespace-install.yaml` add `--namespaced` and instead bind the namespace-scoped
`argo-server-role`. Neither enables server auth or disables TLS. In all these manifests the
`argo-server` Service omits `type` (Kubernetes defaults it to `ClusterIP`) and maps port 2746 to
2746. That does not publish it on the internet, but does not authenticate reachable callers either.

Remove `--auth-mode=server` from the effective configuration. Adding client or SSO mode does not
remove anonymous access while server mode remains: a request without credentials falls back to the
server's own Kubernetes clients. In local mode those use the server's kubeconfig credentials instead.
`--auth-mode=sso` provides OIDC login; enable SSO RBAC (`sso.rbac.enabled: true`) and map groups to
narrowly scoped ServiceAccounts with `workflows.argoproj.io/rbac-rule` and
`workflows.argoproj.io/rbac-rule-precedence`. Without SSO RBAC, authenticated users share the server's
permissions. Store OAuth client credentials in Kubernetes Secrets referenced by the SSO configuration,
and feed API tokens to clients through protected input rather than command-line arguments
([secrets.md](secrets.md)).

Keep 2746 private behind an authenticating HTTPS proxy, with MFA enforced at the identity provider
([fronting-auth.md](fronting-auth.md), [mfa.md](mfa.md)); restrict direct Pod and Service access with
NetworkPolicy and do not publish the port publicly. Enforce private exposure at the network and
Service layers. Keep TLS enabled and provision a certificate trusted by clients using
`--tls-certificate-secret-name`. With secure mode enabled and no certificate Secret name supplied,
the server generates a self-signed certificate; failure to load a named Secret fails startup.
`--secure=false` switches the same listener to plaintext, and HSTS has no effect without TLS.
The server's `/metrics` endpoint shares this listener and uses the auth gate unless
`ARGO_SERVER_METRICS_AUTH=false`; server mode also admits anonymous metrics requests.
Limit the namespaces and permissions available to the server, SSO accounts, and workflow execution
accounts. Permission to submit workflows permits arbitrary containers by default (workflow restrictions
and admission policies can constrain the permitted specs), and powerful execution accounts or privileged
Pods can turn an exposed API into cluster compromise.

## Verify

REASONED: the nine blocks below each carry their own declaration, in the paragraph before the block or, for the last block, the paragraph after it. Together they hold the ss inventory, the Prefect, Dagster, Airflow, Temporal, Flower and Argo anonymous and authorized calls, the Flower socket-directory stat and getfacl lines, and the guarded direct-origin probe. Those declarations rest on the guide's cited entries Prefect, security settings; Dagster webserver and UI; Apache Airflow FAB provider, API authentication; Apache Airflow running in Docker; Temporal, self-hosted security; Flower configuration; and Argo anonymous fallback when server mode is enabled. The checks are separate blocks because each tests a different product or vantage, so one product's result can never hide another's in a shared exit status. The authoring environment has no container runtime, Kubernetes cluster or orchestrator install, and no network access to obtain one. During marking review (October 2026) the block passed bash -n under bash 5.3.9 and ShellCheck 0.11.0 and ran with stub ss, curl and temporal and no network: each illustrative probe reached only the stubs. The origin guard in that stub run (marking review, October 2026) printed its substitute-your-origin-URL refusal unchanged, the paste-the-whole-block refusal without its set -- line, the exactly-1-value refusal when shortened and the http-or-https refusal for an ftp:// URL, and passed a substituted https:// URL to the stub. The October 2026 marking review reported piped-input helper checks, including header encoding, JSON escaping and invalid Argo tokens; these are historical observations, not new runs. In the first stub review of the credential-helper change, the unchanged and changed blocks ran from files with hidden prompts driven through a pseudo-terminal, dummy credentials, and stubs for every external command (the Python stub delegated only the known helpers to the isolated interpreter). No probe reached a service. Before the change, all three authenticated labels still ran when their helper exited 73, including after partial output. An empty terminal response produced a Basic header with an empty value for Prefect and JSON containing an empty username or password for Airflow; those helpers succeeded. Argo rejected an empty response, but its curl still ran with empty stdin. After the change, valid dummy inputs reached all three authenticated curl stubs with the expected header or JSON. Each empty credential, each helper exit 73 and each partial-output failure printed the matching credential-helper refusal and skipped only that authenticated probe; the other labelled calls were unchanged. These local runs test shell control flow, not service authentication. During marking review (October 2026), a second stub review, of credential-helper failures under errexit, ran the unchanged and revised blocks from files under bash 5.3.9(1)-release and Python 3.14.4 with dummy credentials on a pseudo-terminal, stubs for every external command and only the known credential helpers delegated to the scratch interpreter. Under bash -e before that revision, each helper exit 73, partial-output failure or empty credential stopped the calling shell at that authenticated probe, so later probes did not run. In those second-review fixtures, where every other external-command stub succeeded, each refusal skipped only its authenticated request and all later probes ran. Valid credentials reached all three authenticated curl stubs with the expected header or JSON before and after, with and without bash -e. All four empty credential cases and each helper failure were also checked without errexit before and after. With PYTHONOPTIMIZE=1 and an empty Argo token, the unchanged helper sent an empty bearer header; the revised helper refused it and skipped the Argo authenticated request, with and without bash -e. In that second review, every completed sequence reached the unchanged direct-origin placeholder refusal; all files exited 2, either at the first unhandled refusal before that revision under bash -e or at the final origin guard. These runs checked shell flow and credential encoding only, not service authentication. During marking review (October 2026), a third stub review, of failing commands and probes under errexit, ran the unchanged and revised blocks from files under bash 5.3.9(1)-release and Python 3.14.4 through a pseudo-terminal with dummy credentials, stubs for every external command and only the three exact credential helpers delegated to the isolated scratch interpreter. No probe reached a service or read the host socket paths. Before this revision, under bash -e, exit 1 from ss, Temporal, stat or getfacl, and curl exits 6, 7 or 28 from each anonymous or default-account probe, stopped the file at that label and skipped the remaining probes. After this revision, under bash -e, those same cases reached every later label and the final origin-placeholder refusal. Each authenticated curl exit 6, 7 or 28, helper exit 73, partial-output failure and empty credential case reached all later probes before and after; helper refusals sent no authenticated request. Valid dummy credentials produced the expected Basic header, JSON and bearer header before and after. An empty Argo token was also refused with PYTHONOPTIMIZE=1 before and after. With a substituted origin URL, origin curl exits 6, 7 and 28 were reported before and after. The missing-set-line, short-set-line and ftp:// origin cases refused without an origin request before and after. The revised files exited 0 after their labelled continuation messages, including the final origin refusal; this status means the sequence continued, not that any service was secure. These stub runs establish shell flow and encoding only, not service authentication. All of the local runs above covered these checks in earlier forms, when they were one block, and before its three Airflow requests took the Airflow host on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains. In the latest form those runs covered, the prefect-auth, airflow-valid-token, argo-auth and origin subshells ended with an echo of `skipped or failed; continuing` that printed no status; a later form ended each guarded subshell with an echo of the form `) || echo "origin: block exit $?; continuing"`, and no recorded run covered that form.
Each of the nine blocks now records every classified result and every failed command in it and exits once: 0 for a pass or for an observation it says it cannot classify, 1 for a finding, 2 for a guard refusal and 3 for a failed or inconclusive check, a finding outranking an inconclusive result and both outranking a refusal. The current form of every block is covered by the bash -n and ShellCheck 0.11.0 passes that the project's gate suite runs over every block. During drafting (October 2026) each block also ran whole under bash 5.3.9 with stub curl, ss, temporal, stat, getfacl, tr and credential prompts and no network, including the Airflow and origin guards and runs that inherited a readonly variable, a declare -i variable and set -e. Those runs also covered a missing ss or python3 and malformed and validly spaced JSON answers; they test shell flow and status only, not service authentication. The two Airflow token print lines, which show only curl's write-out line after curl exits 0 and otherwise a fixed message naming curl's exit status or the missing line, and the Airflow block's opening trap reset and `set +x +a +e` were changed after those runs. Those changes are covered by the gate passes and by later stub runs of the Airflow block under bash 5.3.9 with no network (October 2026). Those runs inherited a readonly variable, a declare -i variable, set -e, set -x and a DEBUG trap under set -T, and included a curl stopped before its write-out line, also after a response holding a line shaped like that write-out line, and a transfer error after a full write-out line. The drafting and later stub runs of the Airflow block covered its earlier form, which lowercased the Airflow host with `tr`, checked `tr`'s exit status and exited 3 when it failed. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and it refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. In curl-stub runs on 2026-11-01 of the form before this change, with no network, bash refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no request to that host, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`. In those runs a host name outside the reserved names reached the default-account and anonymous requests. Under dash, stub runs of that form refused every host name with 2 and the bash message before any request, except that under an inherited `set -e` the block ended with status 1 at its `trap` line, which dash rejects. The Airflow block now checks for bash before its `trap` line and for curl before its first request. In stub runs on 2026-11-29 of the form before its non-ASCII refusal, with no network and no terminal, it exited 2 with the bash message under dash and `dash -e`, where the form before this change exited 2 and 1 after dash's bad-trap error, and 2 naming curl when curl was absent from PATH, where that form ran on and exited 3. With curl present, both forms exited 3 when the valid-account prompt, with no terminal, read no input, and both refused the unsubstituted host with 2. The Airflow block and the direct-origin block now also refuse, with status 2 before any request, an Airflow host name or origin URL that holds a non-ASCII character; no run of either refusal is recorded here.
The stat and getfacl observations are recorded after the last block. These probes are reasoned, not demonstrated, because the authoring environment has no container runtime, so no
live orchestrator was stood up in its exposed or fixed state. For Argo, the authoring host forbids opening listeners without an isolated network namespace, and has none;
no Kubernetes cluster is available. Its listener, TLS and authentication checks remain REASONED.
The exception is the Flower unix-socket stat mode
and named-ACL checks, demonstrated without a container and recorded after the last block. Each names its expected
exposed and fixed result so it discriminates against a live instance, based on the cited vendor documentation
and pinned sources across all six tools. The `*.internal` hostnames are examples for a reachable vantage (you have not isolated the
port yet, or you are on an allowed network); substitute your own. For every negative check run the matched
authorized call against the SAME origin, and separately probe the origin directly from an untrusted vantage with
the guarded block at the end, because a rejection seen only through a proxy does not prove the origin enforces
anything. The write-out fields need curl 7.75.0 or newer; never use `-k`.

REASONED: following block; the ss inventory in the following block rests on the guide's cited `ss` manual and network-namespaces entries and on the default ports in its Prefect, Dagster, Airflow, Temporal, Flower and Argo entries. It classifies no listener, so it exits 0 after printing the table, or 3 if ss fails, and its last line leaves the table for you to read. If ss is not installed it lists nothing and refuses with status 2.

```bash
(                                       # a subshell, so the exit below ends only the subshell
  set +e                                # errexit off here, so a failing ss still reaches the status line below
  set -- 0                              # the block's status: 2 if ss is missing, 3 if ss fails, otherwise 0, because no listener is classified
  command -v ss > /dev/null || { echo 'ss is not installed here; not listing sockets'; exit 2; }   # a missing required tool is a refusal
  ss -tlnp || { echo 'ss: exited nonzero; continuing'; set -- 3; }   # TCP listeners in THIS network namespace only (4200/3000/8080/7233/8233/5555/2746): not a firewall,
             # publication, routing, or auth check. Inspect container publications and probe external
             # reachability separately; a wildcard bind is a prompt to investigate, not proof of exposure
  echo "inventory: block exit $1; no listener is classified, so read every listener above yourself"
  exit "$1"
)
```

REASONED: following block; the Prefect anonymous and authorized calls in the following block follow the guide's cited entries Prefect, security settings and Prefect server source, and no Prefect server was available in the authoring environment to show either state.

```bash
# Prefect: an empty JSON filter. Once the auth string is set the anonymous call is 401 and the authorized call
# returns a JSON flow list; an anonymous list, even an empty one, is the finding. Feed the auth string on stdin.
# getpass prompts without echo on a terminal, so the auth string enters neither shell history nor set -x
# tracing; stdin closes the argv channel only, and the account owner and root can still read it in
# python3, the block's subshell and curl.
# Do NOT use /api/health or /api/ready as the authentication discriminator. Current server source exempts
# those GET paths; this behavior is version-dependent, and whether 3.1.8 exempted them is unconfirmed.
# Credential guards assume a clean shell with trusted startup files and real builtins.
# Each capture ends with the helper status; strip it only after success, then feed curl on stdin.
(                                       # the whole block in one subshell, so one exit status covers both calls
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
  set -- "$1" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nprefect-anon http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    -H 'Content-Type: application/json' -X POST --data-binary '{}' http://prefect.internal:4200/api/flows/filter; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, curl's output, then curl's exit status
  printf '%s' "$2"
  case "$3:${2##*$'\nprefect-anon http='}" in
    0:401' '*) ;;                       # the anonymous call is refused
    0:2??' '*)                          # parse the body, so a list counts whatever JSON whitespace ends it and a malformed body does not
      if ! command -v python3 > /dev/null; then
        echo 'prefect-anon: python3 not found, so the 2xx above is not classified'; set -- 2
      elif printf '%s' "${2%$'\nprefect-anon http='*}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); sys.exit(not isinstance(d, list))'; then
        echo 'FINDING: prefect-anon returned a JSON list with no credential'; set -- 1
      else
        echo 'prefect-anon: a 2xx without a JSON list is neither the 401 pass nor the finding; inconclusive'; set -- 3
      fi ;;
    0:*) echo 'prefect-anon: an HTTP code other than 401 or a 2xx; inconclusive'; set -- 3 ;;
    *) echo 'prefect-anon: exited nonzero; continuing'; set -- 3 ;;
  esac
  (
    trap - DEBUG RETURN ERR
    set +x +a +e
    command -v python3 > /dev/null || { echo 'prefect-auth: python3 not found; not probing'; exit 2; }
    set -- "$(if python3 -I -c 'import base64,getpass,sys; s=getpass.getpass("Prefect username:password: "); s or sys.exit(print("empty credential", file=sys.stderr) or 64); print("header = \"Authorization: Basic " + base64.b64encode(s.encode()).decode() + "\"")'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    case "$1" in
      *$'\n0') set -- "${1%$'\n'*}" ;;
      *$'\n64') echo "prefect-auth: credential input refused; not probing"; exit 2 ;;
      *) echo "prefect-auth: credential helper failed; not probing"; exit 3 ;;
    esac
    # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
    set -- "$(if printf '%s' "$1" \
      | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --config - \
          -w '\nprefect-auth http=%{http_code} exit=%{exitcode}\n' \
          -H 'Content-Type: application/json' -X POST --data-binary '{}' http://prefect.internal:4200/api/flows/filter; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "${1%$'\n'*}" "${1##*$'\n'}"   # curl's output, then curl's exit status
    printf '%s' "$1"
    case "$2:${1##*$'\nprefect-auth http='}" in
      0:2??' '*)                        # parse the body: a JSON flow list is a JSON list of objects
        if printf '%s' "${1%$'\nprefect-auth http='*}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); sys.exit(not (isinstance(d, list) and all(isinstance(f, dict) for f in d)))'; then exit 0; fi
        echo 'prefect-auth: a 2xx without a JSON flow list; inconclusive'; exit 3 ;;
      0:*) echo 'prefect-auth: no JSON flow list with the auth string, so the matched authorized call failed; inconclusive'; exit 3 ;;
      *) echo 'prefect-auth: exited nonzero; inconclusive'; exit 3 ;;
    esac
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "prefect: block exit $1; both calls are classified, so only the cause an inconclusive line names above is left for you to judge"
  exit "$1"
)
```

REASONED: following block; the Dagster anonymous query in the following block follows the guide's cited entry Dagster webserver and UI and its pinned Dagster 1.13.24 webserver sources, and no Dagster webserver was available in the authoring environment to show either state. Against the origin it reports 0 only for an answer it cannot classify: an isolated origin exits 3 and a reachable Dagster answers the query, since it has no login; sent to the proxy URL, a 401 or login redirect exits 0 and is left for you to judge, unless its whole body is JSON with a nonempty top-level errors list, which exits 3. It classifies the answer by parsing it as JSON with python3, as the guide's Prefect, Airflow, Flower and Argo checks do, so a type name inside an error message or a page is not read as a RepositoryConnection; with no python3 it refuses with 2 when curl succeeded, while a failed curl exits 3 either way. On 2026-12-17 the block ran whole under bash 5.3.9 and Python 3.14.4 with a stub curl, canned answers and no network. A read, an empty read and a read with an escaped type name exited 1; a GraphQL error and a PythonError 3; a login page, a 401, non-JSON and an empty body 0; a curl failure or a python3 failure other than a ValueError 3; and a missing python3 after a successful curl 2. A JSON decode failure, as for non-JSON or an empty body, is a ValueError and exits 0, not 3. Those runs test classification only, not a live Dagster.

```bash
# dagster-webserver 1.13.24's build_middleware() and build_graphql_middleware() add no authentication,
# so test whether /graphql at the origin answers an anonymous query.
# python3 parses the answer as JSON: a RepositoryConnection whose nodes is a list (including an empty list) is a successful read.
# PythonError, a nonempty top-level GraphQL errors list, and transport failures are inconclusive; with no python3 the block refuses with 2
# when curl succeeded, while a failed curl exits 3 either way.
# Test the proxy separately: send this identical query anonymously and authenticated to the SAME proxy URL.
# Test origin reachability independently; proxy authentication does not authenticate the OSS origin.
# Against the origin this block reports 0 only for an answer it cannot classify: an isolated origin exits 3 and a
# reachable Dagster answers the query, since it has no login; sent to the proxy URL, a 401 or login redirect exits 0 and is left for you to judge,
# though some exit 3, such as a 401 whose whole body is JSON with a nonempty top-level errors list.
(                                       # a subshell, so the exit below ends only the subshell
  set +e                                # errexit off here, so a failed query still reaches the status line below
  # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
  set -- "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\ndagster-anon http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    -H 'Content-Type: application/json' -X POST \
    --data-binary '{"query":"{ repositoriesOrError { __typename ... on RepositoryConnection { nodes { name location { name } } } } }"}' http://dagster.internal:3000/graphql; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "${1%$'\n'*}" "${1##*$'\n'}"   # curl's output, then curl's exit status
  printf '%s' "$1"
  case "$2" in
    0)                                  # parse the body, so a read counts however its JSON is spaced or escaped, and a type name inside an error message or a page does not
      if ! command -v python3 > /dev/null; then
        echo 'dagster-anon: python3 not found, so the answer above is not classified'; set -- 2
      elif printf '%s' "${1%$'\ndagster-anon http='*}" | python3 -I -c 'import json, os, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr, flush=True) or os._exit(4 if issubclass(k, ValueError) else 1); d = json.load(sys.stdin.buffer); r = d.get("data") if isinstance(d, dict) else None; r = r.get("repositoriesOrError") if isinstance(r, dict) else None; t = r.get("__typename") if isinstance(r, dict) else None; sys.exit(0 if t == "RepositoryConnection" and isinstance(r.get("nodes"), list) else 5 if t == "PythonError" or isinstance(d, dict) and isinstance(d.get("errors"), list) and d.get("errors") else 6)'; then
        echo 'FINDING: dagster-anon read a RepositoryConnection with no credential'; set -- 1
      else
        case "$?" in                    # the parser's status: 5 for a PythonError or a nonempty top-level errors list, 6 for other JSON, 4 for any ValueError, such as an empty or non-JSON answer
          5) echo 'dagster-anon: a PythonError or GraphQL error, not a read; inconclusive'; set -- 3 ;;
          4|6) echo 'dagster-anon: unclassified observation: neither a RepositoryConnection nor a GraphQL error; read the answer above'; set -- 0 ;;
          *) echo 'dagster-anon: python3 failed, so the answer above is not classified; inconclusive'; set -- 3 ;;
        esac
      fi ;;
    *) echo 'dagster-anon: exited nonzero; continuing'; set -- 3 ;;
  esac
  echo "dagster: block exit $1; an answer classified as neither a RepositoryConnection nor a GraphQL error is left for you to judge"
  exit "$1"
)
```

REASONED: following block; the Airflow default-account, valid-account and anonymous API calls in the following block follow the guide's cited entries Apache Airflow FAB provider, API authentication and Apache Airflow running in Docker, and no Airflow deployment was available in the authoring environment to show either state. FAB provider 3.12.0 issues tokens only under database or LDAP login, per the guide's cited entry Apache Airflow FAB provider 3.12.0 source for its token check (`fab_auth_manager.py` lines 521 to 528), so under OAuth the valid-account call gets no token and the block reports that comparison as inconclusive; no run covers this.

```bash
# Airflow: obtaining a token from the documented Compose account is the finding. Send the credentials as JSON
# on stdin; a 2xx response with a nonempty access_token means airflow/airflow works. Compare with a valid account on
# the same route (the second call below), and test an API read with no token then a token at the proxy and the
# origin. On Airflow 2 use its /api/v1/ endpoint and its own auth mechanism instead. The first call's body is
# fixed; never type a real password into it.
# Credential guards assume a clean shell with trusted startup files and real builtins.
# Each capture ends with the helper status; strip it only after success, then feed curl on stdin.
(                                       # a subshell, so your own script arguments are untouched
  (shopt -u nocasematch) || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # checked before the trap line, which dash rejects, in its own subshell so the nocasematch setting stays as your shell left it; no token is in this subshell yet
  trap - DEBUG RETURN ERR               # inherited traps cleared, so no trap reads an issued token (rule 7)
  set +x +a +e                          # tracing and allexport off, so no issued token is traced; errexit off, so a part that ends nonzero is folded into the status below
  command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_AIRFLOW_HOST'   # the host name the Airflow API server is served on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    *)
      shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
      case "$1" in
        example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
      esac
      shopt -u nocasematch   # every match below compares letter case exactly again
      set -- "$1" 0                     # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
      set -- "$1" "$2" "$(if printf '%s' '{"username":"airflow","password":"airflow"}' \
        | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
            -w '\nairflow-token http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
            -H 'Content-Type: application/json' --data-binary @- "https://$1/auth/token"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the host, the status, curl's output, then curl's exit status
      # the body carries any access_token issued to the default account, so print only curl's write-out line, and only after curl exits 0
      case "$4:$3" in                   # curl's exit status first: a body can hold a line shaped like the write-out line, so after a nonzero exit none of the capture is shown
        0:*$'\nairflow-token http='*) printf 'airflow-token http=%s' "${3##*$'\nairflow-token http='}" ;;
        0:*) echo 'airflow-token: no write-out line, so the response is not shown; inconclusive'; set -- "$1" "$2" '' skip ;;   # the response is dropped unread
        *) printf 'airflow-token: curl exit %s, so the response is not shown; inconclusive\n' "$4"; set -- "$1" "$2" '' "$4" ;;   # the response is dropped unread, and the exited-nonzero arm below records 3
      esac
      case "$4:${3##*$'\nairflow-token http='}" in
        skip:*) [ "$2" = 1 ] || set -- "$1" 3 ;;   # no write-out line, so this request is not classified
        0:2??' '*)                      # parse the body: the finding is a nonempty access_token string, however the JSON is spaced
          if ! command -v python3 > /dev/null; then
            echo 'airflow-token: python3 not found, so the 2xx above is not classified'; set -- "$1" 2
          elif printf '%s' "${3%$'\nairflow-token http='*}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); t = d.get("access_token") if isinstance(d, dict) else None; sys.exit(0 if isinstance(t, str) and t else 5 if t == "" else 1)'; then
            echo 'FINDING: airflow-token obtained an access_token for the documented airflow/airflow account'; set -- "$1" 1
          else
            case "$?" in                # the parser's status: 5 for an empty access_token, otherwise no access_token or no JSON object
              5) echo 'airflow-token: an empty access_token; inconclusive' ;;
              *) echo 'airflow-token: a 2xx without an access_token; inconclusive' ;;
            esac
            set -- "$1" 3
          fi ;;
        0:*) ;;                         # no token for the documented account
        *) echo 'airflow-token: exited nonzero; continuing'; set -- "$1" 3 ;;
      esac
      # The valid-account comparison. getpass prompts without echo on a terminal, so the username and password enter
      # neither shell history nor set -x tracing, and json.dumps escapes any double quote, backslash or control
      # character in them, so the body stays one JSON object; stdin closes the argv channel only, and the account
      # owner and root can still read the password in python3, the block's subshell and curl.
      (
        trap - DEBUG RETURN ERR
        set +x +a +e
        command -v python3 > /dev/null || { echo 'airflow-valid-token: python3 not found; not probing'; exit 2; }
        set -- "$1" "$(if python3 -I -c 'import getpass,json,sys; u=getpass.getpass("Airflow username: "); p=getpass.getpass("Airflow password: "); (u and p) or sys.exit(print("empty credential", file=sys.stderr) or 64); print(json.dumps({"username": u, "password": p}))'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
        case "$2" in
          *$'\n0') set -- "$1" "${2%$'\n'*}" ;;
          *$'\n64') echo "airflow-valid-token: credential input refused; not probing"; exit 2 ;;
          *) echo "airflow-valid-token: credential helper failed; not probing"; exit 3 ;;
        esac
        set -- "$1" "$(if printf '%s' "$2" \
          | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
              -w '\nairflow-valid-token http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
              -H 'Content-Type: application/json' --data-binary @- "https://$1/auth/token"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
        set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the host, curl's output, then curl's exit status
        # the body carries the access_token issued to the valid account, so print only curl's write-out line, and only after curl exits 0
        case "$3:$2" in                 # curl's exit status first: a body can hold a line shaped like the write-out line, so after a nonzero exit none of the capture is shown
          0:*$'\nairflow-valid-token http='*) printf 'airflow-valid-token http=%s' "${2##*$'\nairflow-valid-token http='}" ;;
          0:*) echo 'airflow-valid-token: no write-out line, so the response is not shown; inconclusive'; exit 3 ;;
          *) printf 'airflow-valid-token: curl exit %s, so the response is not shown; inconclusive\n' "$3"; set -- "$1" '' "$3" ;;   # the response is dropped unread, and the exited-nonzero arm below exits 3
        esac
        case "$3:${2##*$'\nairflow-valid-token http='}" in
          0:2??' '*)                    # parse the body: the pass is a nonempty access_token string, however the JSON is spaced
            if printf '%s' "${2%$'\nairflow-valid-token http='*}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); t = d.get("access_token") if isinstance(d, dict) else None; sys.exit(not (isinstance(t, str) and t))'; then exit 0; fi
            echo 'airflow-valid-token: no nonempty access_token for the valid account; inconclusive'; exit 3 ;;
          0:*) echo 'airflow-valid-token: no token for the valid account, so the comparison failed; inconclusive'; exit 3 ;;
          *) echo 'airflow-valid-token: exited nonzero; inconclusive'; exit 3 ;;
        esac
      )
      case "$?:$2" in 0:*) ;; 1:*) set -- "$1" 1 ;; 2:0) set -- "$1" 2 ;; 2:*|*:1) ;; *) set -- "$1" 3 ;; esac   # fold that part's status into the block's, ranked as above
      curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -w '\nairflow-pools-anon http=%{http_code} exit=%{exitcode}\n' "https://$1/api/v2/pools" \
        || { echo 'airflow-pools-anon: exited nonzero; continuing'; [ "$2" = 1 ] || set -- "$1" 3; }
      echo "airflow: block exit $2; the anonymous pools answer is not classified, so judge it yourself"
      exit "$2"
      ;;
  esac
)
```

REASONED: following block; the Temporal workflow listing in the following block follows the guide's cited entry Temporal, self-hosted security, and no Temporal Service was available in the authoring environment to show either state. As its comments say, it cannot report 0: a rejection and a TLS, namespace or connection error all make temporal exit nonzero, so it exits 3 and leaves that error for you to read.

```bash
# Temporal: a protected read against the frontend gRPC port. With an Authorizer and ClaimMapper configured this
# is rejected without credentials (an mTLS deployment refuses the connection outright); a listing, even an empty
# one, is the finding. Health checks, TLS errors, missing namespaces, and unavailable services do not prove
# authorization, so use a real workflow list, not a health call, and run it with no ambient credentials set.
# This block cannot report 0: a rejection and a TLS, namespace or connection error all make temporal exit
# nonzero, so a nonzero exit records 3 and you read the error it printed.
(                                       # a subshell, so the exit below ends only the subshell
  set +e                                # errexit off here, so a failing temporal still reaches the status line below
  if temporal workflow list --address temporal.internal:7233 --namespace default --limit 1; then
    echo 'FINDING: temporal workflow list answered with no credential'; set -- 1
  else
    echo 'temporal: exited nonzero; continuing'; set -- 3
  fi
  echo "temporal: block exit $1; any error above is not classified, so judge it yourself: a rejection without credentials, or a refused mTLS connection, is the pass, and a TLS, namespace or availability error is inconclusive"
  exit "$1"
)
```

REASONED: following block; the Flower dashboard and API calls in the following block follow the guide's cited entry Flower configuration, and no Flower install was available in the authoring environment to show either state.

```bash
# Flower: the dashboard and the API. With Basic Auth an anonymous request is 401; with OAuth it is a 302 redirect into
# the login flow, not 401, so inspect the redirect without following it and confirm access with a
# valid session. An anonymous worker list from /api/workers is the finding; an API-disabled response does not
# prove the dashboard is protected.
(                                       # the whole block in one subshell, so one exit status covers both calls
  set +e                                # errexit off here, so a failed call still reaches the status line below
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (no python3 to classify the API answer), which outranks 0
  # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
  set -- "$1" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --dump-header - \
    -w '\nflower-ui http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' http://flower.internal:5555/; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, curl's output, then curl's exit status
  printf '%s' "$2"
  case "$3:${2##*$'\nflower-ui http='}" in
    0:401' '*) ;;                       # Basic Auth refused the anonymous request
    0:2??' '*) echo 'FINDING: flower-ui rendered the dashboard with no credential'; set -- 1 ;;
    0:302' '*) echo 'flower-ui: unclassified observation: a 302; read its Location above, which must lead into your login flow' ;;
    0:*) echo 'flower-ui: an HTTP code other than 401, 302 or a 2xx; inconclusive'; set -- 3 ;;
    *) echo 'flower-ui: exited nonzero; continuing'; set -- 3 ;;
  esac
  # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
  set -- "$1" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --dump-header - \
    -w '\nflower-api http=%{http_code} exit=%{exitcode}\n' http://flower.internal:5555/api/workers; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, curl's output, then curl's exit status
  printf '%s' "$2"
  case "$3:${2##*$'\nflower-api http='}" in
    0:2??' '*)                          # parse the body: a worker list is a JSON object whose values are all objects, one per worker, even when empty
      set -- "$1" "${2%$'\nflower-api http='*}"   # the status, then the headers and body without the write-out line
      if ! command -v python3 > /dev/null; then
        echo 'flower-api: python3 not found, so the 2xx above is not classified'; [ "$1" != 0 ] || set -- 2
      elif printf '%s' "${2#*$'\r\n\r\n'}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); sys.exit(not (isinstance(d, dict) and all(isinstance(w, dict) for w in d.values())))'; then
        echo 'FINDING: flower-api returned a worker list with no credential'; set -- 1
      else
        echo 'flower-api: a 2xx without a JSON worker list; inconclusive'; [ "$1" = 1 ] || set -- 3
      fi ;;
    0:*) ;;                             # no anonymous worker list; an API-disabled answer says nothing about the dashboard, which the call above checks
    *) echo 'flower-api: exited nonzero; continuing'; [ "$1" = 1 ] || set -- 3 ;;
  esac
  echo "flower: block exit $1; a 302's Location and any API answer other than a 2xx are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: following block; the Flower socket-directory checks in the following block follow the guide's cited Flower `--unix_socket` entry and the Linux permission and ACL manual pages it lists. The stat and getfacl values recorded after the last block were demonstrated on directories; the mode and named-entry classification this block adds ran only against stub output modelled on those values.

```bash
# Flower on a unix socket. The stat mode and named-ACL checks were demonstrated (recorded after the last block); the
# socket line is reasoned, not demonstrated: this authoring environment has no Flower install, and the authoring
# host forbids opening listeners, unix sockets included (the expectation follows the cited Flower source). Expect the directory
# to grant nothing to "other" (750, or 2750 with setgid), owned by Flower's user and the proxy-only group,
# compared by number (%u:%g) from inside each container that uses it; the socket shows 777 by design. The mode
# bits do not show named ACL entries, so getfacl (from the acl package) should list only the user::, group:: and
# other:: access entries. Any named user: or group: entry whose own permissions include x is a finding, even where
# getfacl prints #effective: without x, because a later chmod of the directory resets mask:: to its group bits.
# default: entries set the ACL of files created inside, not access to the directory. Recheck after each reboot and
# deployment change. Substitute your socket's directory and path.
(                                       # the whole block in one subshell, so one exit status covers both checks
  set +e                                # errexit off here, so a failed check still reaches the status line below
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set -- "$1" "$(if stat -c '%a %U:%G %u:%g %n' /run/flower; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the directory alone, so a missing socket cannot skip its mode check
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, stat's output, then stat's exit status
  printf '%s' "$2"
  if [ "$3" != 0 ]; then
    echo 'flower-stat: exited nonzero; continuing'; set -- 3
  else
    case "${2%%' '*}" in                # the directory's mode, the first field of its line
      *0) ;;
      *) echo 'FINDING: the socket directory grants permissions to other'; set -- 1 ;;
    esac
  fi
  set -- "$1" "$(if stat -c '%a %U:%G %u:%g %n' /run/flower/flower.sock; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the socket, whose mode is left for you to read
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, stat's output, then stat's exit status
  printf '%s' "$2"
  if [ "$3" != 0 ]; then
    echo 'flower-stat: exited nonzero; continuing'; [ "$1" = 1 ] || set -- 3
  fi
  set -- "$1" "$(if getfacl -p /run/flower; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, getfacl's output, then getfacl's exit status
  printf '%s' "$2"
  if [ "$3" != 0 ]; then
    echo 'flower-getfacl: exited nonzero; continuing'; [ "$1" = 1 ] || set -- 3
  elif printf '%s' "$2" | awk -F: '($1 == "user" || $1 == "group") && $2 != "" && substr($3, 1, 3) ~ /x/ { found = 1 } END { exit !found }'; then
    echo 'FINDING: a named user: or group: access entry on the socket directory includes x'; set -- 1
  else
    case "$?" in 1) ;; *) echo 'awk could not read the getfacl output; inconclusive'; [ "$1" = 1 ] || set -- 3 ;; esac
  fi
  echo "flower-socket: block exit $1; the owners, the numeric IDs and the socket's own mode are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: following block; the Argo anonymous and authorized calls in the following block follow the guide's cited entries Argo anonymous fallback when server mode is enabled and the Argo Workflows workflow-list API, and no Kubernetes cluster was available in the authoring environment to show either state.

```bash
# Argo: REASONED, not demonstrated; the authoring host forbids opening listeners without an isolated
# network namespace, and has none; no Kubernetes cluster is available.
# Server mode: an anonymous HTTP 200 containing a workflow list, even empty, is the finding,
# provided the server identity can list workflows in this namespace. Without server mode (client/sso only):
# a missing token is 401. A 403 means only that this operation was denied to the identity used; it does NOT
# prove server mode is off, since server mode can be enabled yet lack list RBAC in this namespace and also
# return 403, so confirm the configured --auth-mode separately. The matched authorized call must return
# HTTP 200 with a workflow list. A health endpoint is NOT the discriminator. Replace the hostname and
# namespace in BOTH calls; use a reachable allowed vantage and trusted TLS, configure the private CA if
# necessary, never -k. TLS/DNS errors, redirects, 404s, and 5xx are inconclusive.
# Credential guards assume a clean shell with trusted startup files and real builtins.
# Each capture ends with the helper status; strip it only after success, then feed curl on stdin.
(                                       # the whole block in one subshell, so one exit status covers both calls
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
  set -- "$1" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --dump-header - \
    -w '\nargo-anon http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    https://argo.internal:2746/api/v1/workflows/argo; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status, curl's output, then curl's exit status
  printf '%s' "$2"
  case "$3:${2##*$'\nargo-anon http='}" in
    0:401' '*) ;;                       # a missing token is refused
    0:200' '*)                          # parse the body: a workflow list is a JSON object with a metadata object and an items list, null or absent
      set -- "$1" "${2%$'\nargo-anon http='*}"   # the status, then the headers and body without the write-out line
      if ! command -v python3 > /dev/null; then
        echo 'argo-anon: python3 not found, so the 200 above is not classified'; set -- 2
      elif printf '%s' "${2#*$'\r\n\r\n'}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); sys.exit(not (isinstance(d, dict) and isinstance(d.get("metadata"), dict) and isinstance(d.get("items"), (list, type(None)))))'; then
        echo 'FINDING: argo-anon returned a workflow list with no credential'; set -- 1
      else
        echo 'argo-anon: a 200 without a workflow list; inconclusive'; set -- 3
      fi ;;
    0:403' '*) echo 'argo-anon: a 403 does not prove server mode is off, so confirm the configured --auth-mode; inconclusive'; set -- 3 ;;
    0:*) echo 'argo-anon: a redirect, 404, 5xx or other code that is neither the 401 pass nor the finding; inconclusive'; set -- 3 ;;
    *) echo 'argo-anon: exited nonzero; continuing'; set -- 3 ;;
  esac
  # Enter a Kubernetes bearer token (client mode) or an Argo session token (SSO mode) with list permission in
  # this namespace. The token goes to curl on stdin, never argv.
  # getpass prompts without echo on a terminal, so the token enters neither shell history nor set -x
  # tracing; stdin closes the argv channel only, and the account owner and root can still read it in
  # python3, the block's subshell and curl.
  (
    trap - DEBUG RETURN ERR
    set +x +a +e
    command -v python3 > /dev/null || { echo 'argo-auth: python3 not found; not probing'; exit 2; }
    set -- "$(if python3 -I -c 'import getpass,sys; t=getpass.getpass("Argo bearer token (without Bearer prefix): "); (t and all(33 <= ord(c) <= 126 for c in t)) or sys.exit(print("invalid token", file=sys.stderr) or 64); print("Authorization: Bearer " + t)'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    case "$1" in
      *$'\n0') set -- "${1%$'\n'*}" ;;
      *$'\n64') echo "argo-auth: credential input refused; not probing"; exit 2 ;;
      *) echo "argo-auth: credential helper failed; not probing"; exit 3 ;;
    esac
    # guard-conventions: allow probe of an illustrative internal host; no reader-substituted placeholder in this probe's argv
    set -- "$(if printf '%s' "$1" \
      | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --dump-header - \
          --header @- -w '\nargo-auth http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
          https://argo.internal:2746/api/v1/workflows/argo; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "${1%$'\n'*}" "${1##*$'\n'}"   # curl's output, then curl's exit status
    printf '%s' "$1"
    case "$2:${1##*$'\nargo-auth http='}" in
      0:200' '*)                        # parse the body as the anonymous call does
        set -- "${1%$'\nargo-auth http='*}"   # the headers and body without the write-out line
        if printf '%s' "${1#*$'\r\n\r\n'}" | python3 -I -c 'import json, sys; sys.excepthook = lambda k, e, b: print("python3:", k.__name__, e, file=sys.stderr); d = json.load(sys.stdin.buffer); sys.exit(not (isinstance(d, dict) and isinstance(d.get("metadata"), dict) and isinstance(d.get("items"), (list, type(None)))))'; then exit 0; fi
        echo 'argo-auth: a 200 without a workflow list; inconclusive'; exit 3 ;;
      0:*) echo 'argo-auth: the matched authorized call did not return HTTP 200 with a workflow list; inconclusive'; exit 3 ;;
      *) echo 'argo-auth: exited nonzero; inconclusive'; exit 3 ;;
    esac
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "argo: block exit $1; the response headers are not classified, and a 403 needs the configured --auth-mode, so judge those yourself"
  exit "$1"
)
```

```bash
# Direct-origin reachability from an UNTRUSTED vantage (run from OUTSIDE your network). Paste the whole block and
# substitute your origin URL inside the quotes; any HTTP response means the origin is published and is itself the
# finding, whatever a fronting proxy does. First confirm this SAME origin URL responds from an allowed
# vantage, then probe it from the untrusted vantage. DNS, TLS, connection errors, and timeouts remain
# inconclusive. A responding public proxy is only a separate connectivity check.
# This block cannot report 0: any HTTP response records 1, read from the http= field even when a later transfer
# error such as curl exit 18 follows it, and with no HTTP response it exits 3, because the fixed state and a local
# DNS, TLS or connection failure look the same from here, so read curl's error against the allowed-vantage confirmation.
(
  set +e                                # errexit off here, so a failed probe still reaches the status line below
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_ORIGIN_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute your origin URL on the set -- line above; not probing"; exit 2 ;;
    http://*|https://*)
      set -- "$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 -o /dev/null \
        -w 'origin http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1")"   # curl's write-out line; its http= field, not curl's exit status, says whether a response arrived
      printf '%s\n' "$1"
      case "$1" in
        'origin http=000 '*) set -- 3 ;;  # no HTTP response
        'origin http='???' '*) echo 'FINDING: the origin answered over HTTP from this vantage'; set -- 1 ;;
        *) set -- 3 ;;                  # no write-out line, so whether a response arrived is unknown
      esac
      echo "origin: block exit $1; whether this vantage is untrusted, the allowed-vantage confirmation and any curl error above are not classified, so judge them yourself"
      exit "$1" ;;
    *) echo "give an http:// or https:// URL; not probing"; exit 2 ;;
  esac
)
```

REASONED: preceding block; the direct-origin probe in the block above follows the guide's cited entries Apache Airflow security model and the Argo Workflows security model, and as its comments say, it cannot report 0, because from the untrusted vantage the fixed state and a local DNS, TLS or connection failure look the same. This paragraph also summarizes the blocks above as findings, per the guide's cited entries Prefect, security settings; Dagster webserver and UI; Apache Airflow running in Docker; Temporal, self-hosted security; Temporal, Web UI configuration reference; Flower configuration; and Argo anonymous fallback when server mode is enabled. It adds no probe of its own. The local runs of these blocks are recorded in the first paragraph of this section, and the 2026-12-17 stub run of the Dagster block in the REASONED paragraph before that block. No orchestrator was available in the authoring environment to show either state. Exposed, a listing answers without a credential; fixed, the anonymous call is refused while the matched authorized call succeeds. A DAG list, flow run, task graph, repository, or worker pool that renders without a credential is a finding; so
is a Temporal Service that answers `temporal workflow list` with no claim behind it, since the UI login does not
cover the frontend gRPC path.

DEMONSTRATED: the Flower socket-directory stat and getfacl checks in the items below, on directories only, exposed (mode 0755, or a named entry granting x) against fixed (mode 0750 with only the base entries). During marking review (October 2026) they were run again in a btrfs scratch directory with uutils stat 0.8.0 and getfacl 2.3.2 and printed the values recorded below; again no socket was created and no Flower process ran. The Flower unix-socket directory checks were demonstrated on the authoring host, on tmpfs, with directories only:
no socket was created and no Flower process ran.

- DEMONSTRATED: the mode check, exposed 0755 against fixed 0750; the marking-review run (October 2026, btrfs, uutils stat 0.8.0, getfacl 2.3.2) printed the same values. `stat -c '%a %U:%G %u:%g %n'` printed `755` for a directory created with mode `0755` and `750` for one created
  with `0750`; `getfacl -p` on the `0750` directory listed only `user::rwx`, `group::r-x` and `other::---`.
- DEMONSTRATED: a named entry on the fixed 0750 directory, before and after; the marking-review run (October 2026, btrfs, uutils stat 0.8.0, getfacl 2.3.2) printed the same values. After `setfacl -m u:nobody:--x` on the `0750` directory, `stat` still printed `750`. Only the trailing `+` in
  `ls -ld` and getfacl's `user:nobody:--x` line showed the named entry.
- DEMONSTRATED: the mask and chmod interaction, compared with the fixed 0750 directory in the first item, where `getfacl -p` listed only `user::rwx`, `group::r-x` and `other::---`; the marking-review run (October 2026, btrfs, uutils stat 0.8.0, getfacl 2.3.2) printed the same values, and access as nobody was again not tested. After `setfacl -m m::r--`, getfacl printed `user:nobody:--x` with `#effective:---`. While masked, `stat` printed `740`. A later
  `chmod 0750` reset `mask::` to `r-x`, and getfacl printed `user:nobody:--x` with no `#effective:` mark, so
  under acl(5) the entry's `x` is in effect again (access as `nobody` was not tested).

REASONED: the Flower service, cross-account and container checks remain unobserved, per the guide's cited Flower `--unix_socket` passes the fixed mode `0o777` entry (pinned v2.2.0 and v6.5.10, with unix(7), path_resolution(7), user_namespaces(7) and acl(5)). The authoring environment has no Flower install, no container runtime and no privilege to act as a second account, so neither an outside account's refusal at a 0750 directory (fixed) nor its traversal through a named x entry (exposed) was observed. During marking review (October 2026) the 2750 form and a default: entry were run in a btrfs scratch directory: after chmod 2750, uutils stat 0.8.0 printed 2750 (uutils mkdir 0.8.0 given -m 2750 had left 750); getfacl 2.3.2 listed default:user:nobody:--x beside an access ACL of only user::, group:: and other::, and a directory created inside inherited user:nobody:--x as an access entry. Not run: whether an account outside the proxy's group is refused at the directory, the socket's `777` after each
Flower start, and the `%u:%g` comparison from inside a container that
shares the directory.

## Common mistakes

- Assuming Airflow's Simple Auth Manager, meant for development, is acceptable in production because it
  technically requires a password.
- Configuring Temporal's UI SSO and believing the server API is now protected too; they are independent.
- Setting `PREFECT_API_KEY` on a client that should be using `PREFECT_API_AUTH_STRING` against a self-hosted
  server, then debugging the resulting 401 as a server problem.
- Publishing Flower's `5555` or Dagster's `3000` straight to the internet "for the team" with no proxy.
- Storing credentials in Airflow Connections and Variables, Prefect Blocks, or Temporal payloads without
  restricting who can retrieve or use them. UI masking and database encryption do not enforce caller
  authorization. Temporal client-side payload encryption adds a separate boundary: decoding requires the key or
  access to a Codec Server, so authenticate and restrict any Codec Server separately.

## Sources (checked October 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Prefect block-document routes and `Secret.get()` are checked against Prefect 3.9.8, its Basic Auth against 3.1.8 with the later fixes through 3.6.22, and its auth string middleware, CSRF, UI API URL and API base path settings against 3.9.8. These defaults are checked against Dagster 1.13.x, Apache Airflow 3.4.1 with FAB provider 3.12.0 (Airflow 2.11.0 noted where the configuration paths differ), Temporal Server 1.28.x and UI Server 2.34.x, and Flower 2.2.0; confirm your own versions, since several of these settings moved between releases. Argo Workflows listener, authentication paths, TLS and manifest settings were checked against tags v3.7.18 (66e32e5cc367f223e2ecf4fbe852b95eaed83034) and v4.1.4 (b5b4d665e9be9b87c115f943584c3e0ae96fe073). Temporal Server authorization selectors, the default authorizer and the authorization configuration keys were checked against tag v1.28.4 (246f0667ac40a863186237f0f10bce13ce84efc5), whose go.mod requires Temporal API v1.50.1. The install manifests were traced through their build recipes and Kustomize inputs; their generated YAML files were not present in the supplied trees. SSO setup, API examples and security guidance retain the release-3.7 documentation links.

- Prefect, security settings (`PREFECT_SERVER_API_AUTH_STRING`, `PREFECT_API_AUTH_STRING`, Cloud API keys
  taking precedence and causing 401) (rolling documentation, checked November 2026): https://docs.prefect.io/v3/advanced/security-settings
- Prefect 3.1.8 release announcement, Basic Auth support added to the API and UI: https://github.com/PrefectHQ/prefect/releases/tag/3.1.8
- Prefect release notes for auth headers passed to `/csrf` in 3.1.9, Basic Auth fixes in 3.1.13, server-side client auth string handling in 3.1.14, auth for websockets in 3.3.5, CSRF protection support on internal server requests in 3.4.4, the Basic Auth local storage key name in 3.4.8 and `/api/events/in` WebSocket authentication in 3.6.14, a selection of auth items before the 3.6.22 floor. Prefect release notes (1 of 3): https://github.com/PrefectHQ/prefect/releases/tag/3.1.9, https://github.com/PrefectHQ/prefect/releases/tag/3.1.13 and https://github.com/PrefectHQ/prefect/releases/tag/3.1.14. Prefect release notes (2 of 3): https://github.com/PrefectHQ/prefect/releases/tag/3.3.5, https://github.com/PrefectHQ/prefect/releases/tag/3.4.4 and https://github.com/PrefectHQ/prefect/releases/tag/3.4.8. Prefect release notes (3 of 3): https://github.com/PrefectHQ/prefect/releases/tag/3.6.14
- Prefect release notes, before the 3.6.22 floor, for the `PREFECT_SERVER_API_BASE_PATH` setting added in 3.2.7 (PR #16967) and the internal client's use of the server base path configuration in 3.4.13 (PR #18668). Prefect release notes: https://github.com/PrefectHQ/prefect/releases/tag/3.2.7 and https://github.com/PrefectHQ/prefect/releases/tag/3.4.13
- Prefect 3.6.22 release notes, PR #21063, the fix for the auth bypass through the `endswith()` health check path exemption, with its regression tests, and PR #21072, which replaced `!=` with `hmac.compare_digest` in the Basic auth, CSRF token and WebSocket auth token comparisons to close a timing side channel, and whose CSRF hunk answers a missing or differing token with 403. Prefect 3.6.22 sources: https://github.com/PrefectHQ/prefect/releases/tag/3.6.22, https://github.com/PrefectHQ/prefect/pull/21063 and https://github.com/PrefectHQ/prefect/pull/21072
- Prefect 3.7.0, 3.7.1 and 3.7.7 release notes, after the 3.6.22 floor, judged from their titles alone: 3.7.0 adds a per-browser UI version switcher (PR #21706), 3.7.1 preserves the trailing slash when redirecting to the V2 UI (PR #21912), and 3.7.7 fixes the UI version redirect leaking an internal host behind a reverse proxy (PR #22406). Prefect release notes: https://github.com/PrefectHQ/prefect/releases/tag/3.7.0, https://github.com/PrefectHQ/prefect/releases/tag/3.7.1 and https://github.com/PrefectHQ/prefect/releases/tag/3.7.7
- Prefect release notes after the 3.6.22 floor, judged from their titles alone: 3.6.28 stops `PREFECT_API_KEY` overwriting the Authorization entry of `custom_headers` in `check_server_version` (PR #21621), 3.8.0 makes the V2 UI the default for self-hosted servers (PR #22519), and 3.8.3 sends the Basic auth header on the self-hosted events WebSocket handshake (PR #22813). After that floor, 3.9.4 accepts only same-origin paths in the UI v2 login redirect (PR #23980), 3.9.5 stops concurrent requests from invalidating each other's CSRF tokens (PR #23667), and 3.9.6 sends auth and CSRF headers with UI v2 template validation requests (PR #24112). Prefect release notes (1 of 2): https://github.com/PrefectHQ/prefect/releases/tag/3.6.28, https://github.com/PrefectHQ/prefect/releases/tag/3.8.0 and https://github.com/PrefectHQ/prefect/releases/tag/3.8.3. Prefect release notes (2 of 2): https://github.com/PrefectHQ/prefect/releases/tag/3.9.4, https://github.com/PrefectHQ/prefect/releases/tag/3.9.5 and https://github.com/PrefectHQ/prefect/releases/tag/3.9.6
- Prefect 3.8.9 and 3.9.8 release notes removing `orjson` from `prefect` and `prefect-client` after a security disclosure, which the 3.6.22 auth floor does not address. Prefect release notes: https://github.com/PrefectHQ/prefect/releases/tag/3.8.9 and https://github.com/PrefectHQ/prefect/releases/tag/3.9.8
- Prefect 3.9.8 block-document filter and ID read routes accept `include_secrets`, and `Secret.get()` returns the underlying value. Prefect 3.9.8 sources: https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/block_documents.py#L56-L80, https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/block_documents.py#L110-L128 and https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/blocks/system.py#L72-L79
- Apache Airflow FAB provider 3.12.0 reads `[fab] auth_role_public` with legacy `AUTH_ROLE_PUBLIC` fallback, attaches the public role's permissions to an anonymous user when that role exists, and pins Flask-AppBuilder 5.2.2 (checked December 2026). Apache Airflow FAB provider 3.12.0 sources: https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L431-L490 and https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/pyproject.toml#L73-L79
- Apache Airflow FAB provider 3.9.0 token creation refuses an empty username or password, then falls back to the local database password check whenever LDAP is not the configured type or returns no user, and its `auth_user_db` refuses inactive users but does not check the configured type. FAB provider 3.12.0 checks only the configured LDAP or database login and issues no token for other types (checked December 2026). Apache Airflow FAB provider 3.9.0 sources: https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L401-L415 and https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2162-L2195. Apache Airflow FAB provider 3.12.0 source: https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L521-L528
- Apache Airflow FAB provider 3.9.0 `add_user` stores a hash of its default empty password for users that LDAP or OAuth login registers, and the LDAP and OAuth logins refuse inactive users (checked December 2026). Apache Airflow FAB provider 3.9.0 sources (1 of 2): https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L1457-L1479 and https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2110-L2120. Apache Airflow FAB provider 3.9.0 sources (2 of 2): https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L1977-L1979 and https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2255-L2275
- Apache Airflow 3.4.1 `_NullFernet` and `get_fernet()` key selection (checked December 2026): https://github.com/apache/airflow/blob/3.4.1/airflow-core/src/airflow/models/crypto.py#L47-L68 and https://github.com/apache/airflow/blob/3.4.1/airflow-core/src/airflow/models/crypto.py#L154-L173
- Temporal Go SDK v1.28.0 codec HTTP handler POST encode/decode paths and construction: https://github.com/temporalio/sdk-go/blob/v1.28.0/converter/codec.go#L284-L350
- Prefect self-hosted server, default port 4200 (rolling documentation, checked November 2026): https://docs.prefect.io/v3/how-to-guides/self-hosted/server-cli
- Dagster webserver and UI, default local port and no documented built-in auth (rolling documentation, checked November 2026): https://dagster.io/docs/guides/operate/webserver
- Dagster webserver `DEFAULT_WEBSERVER_HOST` "127.0.0.1" and port 3000 with the free-port fallback, and `dagster dev` forwarding `--host` only when one is given (pinned tag 1.13.24). The Dagster environment-variable routes (`DAGSTER_WEBSERVER_*` through `auto_envvar_prefix`, legacy `DAGIT_*` copied onto them, and the `dagster` CLI's `DAGSTER_CLI` prefix, which Click extends per subcommand, so `dagster dev` reads `DAGSTER_CLI_DEV_*`) (pinned tag 1.13.24). The Helm chart's webserver command, which hardcodes `-h 0.0.0.0` and takes the port from `dagsterWebserver.service.port` (80 by default, Service type `ClusterIP` by default) (pinned tag 1.13.24). Dagster 1.13.24 sources (1 of 3): https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L41-L42, https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L81-L96 and https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L306-L311. Dagster 1.13.24 sources (2 of 3): https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster/dagster/_cli/dev.py#L251-L252, https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L339-L351 and <https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster/dagster/_cli/__init__.py#L45-L50>. Click's subcommand prefix rule (pinned tag 8.5.0): https://github.com/pallets/click/blob/8.5.0/src/click/core.py#L476-L484. Dagster 1.13.24 sources (3 of 3): https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/templates/helpers/_deployment-webserver.tpl#L86-L90, https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/templates/helpers/_helpers.tpl#L55 and https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/values.yaml#L54-L58
- Dagster webserver `build_graphql_middleware()` returning an empty list, `build_middleware()` returning only `DagsterTracedCounterMiddleware`, that middleware counting traced calls and adding an `x-dagster-call-counts` response header, and `/graphql` routed for HTTP GET and POST and for WebSocket (pinned tag 1.13.24). Dagster 1.13.24 `webserver.py` sources (1 of 2): https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L74-L75 and https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L83-L84. Dagster 1.13.24 `webserver.py` sources (2 of 2): https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L299-L315 and https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L368-L390
- Apache Airflow, auth manager selection (`[core] auth_manager`, `airflow config get-value core auth_manager`) (Airflow 3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/auth-manager/index.html
- Apache Airflow FAB provider, API authentication (`[fab] auth_backends`, independent of the auth manager) (rolling documentation, checked November 2026, rendering FAB provider 3.11.1): https://airflow.apache.org/docs/apache-airflow-providers-fab/stable/auth-manager/api-authentication.html
- Prefect server source (3.9.8): the auth string middleware lets only a GET whose path inside the API app is exactly `/health` or `/ready` through without the auth string, the UI settings route returns the UI API URL, the CSRF flag and the Basic auth mode, the CSRF middleware is added only when its setting is on, and the API app is mounted at the base path or at `/api`. That `/health` is the `health_check_path` default of `create_api_app`, which `create_app` does not override. The UI redirect middleware passes a request that targets the V2 UI's base URL through whenever the V2 bundle is mounted, before it reads the UI version cookie or the default. Prefect 3.9.8 `server.py` sources (1 of 3): https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L561-L563, https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L655-L692 and https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L755-L762. Prefect 3.9.8 `server.py` sources (2 of 3): https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1116-L1135, https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1162-L1163 and https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1181-L1186. Prefect 3.9.8 `server.py` sources (3 of 3): https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L784-L796
- Prefect 3.9.8 settings models: the `server.api` fields `auth_string` and `base_path` (both unset by default) and `csrf_protection_enabled` (default `False`), the `api` field `auth_string`, and the `server.ui` field `api_url` (unset by default). Prefect 3.9.8 settings sources (1 of 2): https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/api.py#L15-L38 and https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/api.py#L64-L86. Prefect 3.9.8 settings sources (2 of 2): https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/api.py#L18-L26 and https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/ui.py#L27-L35
- Apache Airflow, quickstart (default port 8080): https://airflow.apache.org/docs/apache-airflow/stable/start.html
- Apache Airflow running in Docker, development Compose default account, token request and port publication (rolling documentation, checked November 2026, rendering Airflow 3.4.0): https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html
- Apache Airflow security model, authenticated users and private deployment (Airflow 3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/security/security_model.html
- Apache Airflow Simple auth manager, default for development/testing, configured users and generated passwords (Airflow 3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/auth-manager/simple/index.html
- Temporal, self-hosted security (`noopAuthorizer` default, `Authorizer`, `ClaimMapper`) (rolling documentation, checked November 2026): https://docs.temporal.io/self-hosted-guide/security
- Temporal, Web UI configuration reference (`auth.providers`, `enabled`, `type: oidc`, `providerUrl`,
  `clientId`, `clientSecret`, `callbackUrl`, `scopes`) (rolling documentation, checked November 2026): https://docs.temporal.io/references/web-ui-configuration
- Temporal CLI server reference, default frontend gRPC port 7233 and Web UI port 8233 (rolling documentation, checked November 2026): https://docs.temporal.io/cli/command-reference/server
- Temporal Server no-op authorizer and claim mapper for an empty selector, the no-op mapper's system-admin claims, the default authorizer's health-check exemption, the `global.authorization` keys, history-event appends as durable writes to the persistence layer, and the required Temporal API version v1.50.1 (pinned tag v1.28.4). Temporal Server v1.28.4 sources (1 of 4): https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L32, https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L138 and https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L576-L595. Temporal Server v1.28.4 sources (2 of 4): https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/authorizer.go#L61-L70, https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/claim_mapper.go#L52-L59 and https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/claim_mapper.go#L61-L70. Temporal Server v1.28.4 sources (3 of 4): https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/default_authorizer.go#L24-L42, https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/frontend_api.go#L8-L11 and https://github.com/temporalio/temporal/blob/v1.28.4/docs/architecture/workflow-lifecycle.md#L16. Temporal Server v1.28.4 sources (4 of 4): <https://github.com/temporalio/temporal/blob/v1.28.4/go.mod#L62>
- Temporal API workflow input and result as history-event fields (pinned tag v1.50.1, required by Temporal Server v1.28.4): https://github.com/temporalio/api/blob/v1.50.1/temporal/api/history/v1/message.proto#L41-L42 and https://github.com/temporalio/api/blob/v1.50.1/temporal/api/history/v1/message.proto#L156-L158
- Temporal data conversion, results stored encoded on the Temporal Service (rolling documentation, checked November 2026): https://docs.temporal.io/dataconversion
- Flower configuration, `--address`, `--port` 5555 default, `--basic-auth`, `--auth_provider`, `--oauth2_key`, `--oauth2_secret`, `--oauth2_redirect_uri` and `--auth` (rolling documentation, checked November 2026): https://flower.readthedocs.io/en/latest/config.html
- Flower `port` default 5555, `address` default `''` and the `unix_socket` branch, the `FLOWER_` environment variables, and the implicit `flowerconfig.py` load from the working directory (pinned tag v2.2.0), with Tornado's `bind_sockets` treating an empty address as all interfaces (pinned tag v6.5.10). Flower v2.2.0 and Tornado v6.5.10 sources: https://github.com/mher/flower/blob/v2.2.0/flower/options.py#L7-L15, https://github.com/mher/flower/blob/v2.2.0/flower/options.py#L56-L57, https://github.com/mher/flower/blob/v2.2.0/flower/command.py#L39-L91, https://github.com/mher/flower/blob/v2.2.0/flower/app.py#L71-L76 and https://github.com/tornadoweb/tornado/blob/v6.5.10/tornado/netutil.py#L72-L73
- Flower `--auth` validation and refusal to start, its accepted forms, and the API's 401 without authentication unless `FLOWER_UNAUTHENTICATED_API`, with its any-origin CORS (pinned tag v2.2.0). Flower v2.2.0 sources: https://github.com/mher/flower/blob/v2.2.0/flower/command.py#L147-L149, https://github.com/mher/flower/blob/v2.2.0/flower/utils/authentication.py#L4-L18, <https://github.com/mher/flower/blob/v2.2.0/flower/api/__init__.py#L18-L21>, <https://github.com/mher/flower/blob/v2.2.0/flower/views/__init__.py#L21-L34> and https://github.com/mher/flower/blob/v2.2.0/docs/api.rst#L4-L7
- Flower `--unix_socket` passes the fixed mode `0o777` (pinned tag v2.2.0); Tornado's `bind_unix_socket` removes an existing socket at a filesystem path, binds, then applies that mode, and binds a name with a leading NUL with no mode (pinned tag v6.5.10). A connection to a stream socket on Linux needs write permission on that socket, and file permissions on Linux have no meaning for abstract sockets. Path lookup needs search permission on each directory, `CAP_DAC_OVERRIDE` overrides permission checks and `CAP_DAC_READ_SEARCH` grants search on directories. File permission checks in a user namespace compare IDs mapped back to the initial namespace, and a capability in a user namespace applies only to a file whose owner and group are mapped there. Docker's default capability set includes `CAP_DAC_OVERRIDE` (moby docker-v29.8.1); an idmapped mount changes ownership for that mount only; `RuntimeDirectoryMode=` defaults to `0755` (systemd v257); files under `/run` must be cleared at the beginning of the boot process (FHS 3.0). Named ACL entries grant access only up to the mask, changing a file's group permission bits sets its `ACL_MASK` entry, a directory's default ACL governs the initial ACL of objects created within it, and `getfacl` marks a limited entry `#effective:`; `stat -c` format sequences. Sources for this item (1 of 3): https://github.com/mher/flower/blob/v2.2.0/flower/app.py#L85-L89, https://github.com/tornadoweb/tornado/blob/v6.5.10/tornado/netutil.py#L215-L228, https://man7.org/linux/man-pages/man7/unix.7.html and https://man7.org/linux/man-pages/man7/path_resolution.7.html. Sources for this item (2 of 3): https://man7.org/linux/man-pages/man7/user_namespaces.7.html, https://www.kernel.org/doc/html/latest/filesystems/idmappings.html and https://github.com/moby/moby/blob/docker-v29.8.1/daemon/pkg/oci/caps/defaults.go#L4-L7. Sources for this item (3 of 3): https://github.com/systemd/systemd/blob/v257/man/systemd.exec.xml#L1630-L1640, https://refspecs.linuxfoundation.org/FHS_3.0/fhs/ch03s15.html, https://man7.org/linux/man-pages/man5/acl.5.html, https://man7.org/linux/man-pages/man1/getfacl.1.html and https://man7.org/linux/man-pages/man1/stat.1.html
- Linux `ss` socket statistics (`iproute2` v6.15.0), with `-N`/`--net` to switch network namespace. The `iproute2` v6.15.0 `ss` manual sources: https://github.com/iproute2/iproute2/blob/v6.15.0/man/man8/ss.8#L7-L12 and https://github.com/iproute2/iproute2/blob/v6.15.0/man/man8/ss.8#L358-L359. Network namespaces isolating network devices, protocol stacks and port numbers (Linux man-pages-5.13). The Linux man-pages-5.13 source: https://github.com/mkerrisk/man-pages/blob/man-pages-5.13/man7/network_namespaces.7#L30-L40
- Argo CLI defaults and environment overrides: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/cmd/argo/commands/server.go#L191-L229), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/cmd/argo/commands/server.go#L195-L239).
- Argo TLS certificate selection and generation: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/cmd/argo/commands/server.go#L113-L137), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/cmd/argo/commands/server.go#L119-L143).
- Argo wildcard TCP listener and TLS wrapper: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/apiserver/argoserver.go#L263-L282), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/apiserver/argoserver.go#L299-L320).
- Argo anonymous fallback when server mode is enabled: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/mode.go#L33-L44), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/mode.go#L33-L44).
- Argo client credentials, server credentials and SSO RBAC selection: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/gatekeeper.go#L166-L218), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/gatekeeper.go#L189-L244).
- Argo quick-start auth override: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/overlays/argo-server-deployment.yaml#L1-L15), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start/base/overlays/argo-server-deployment.yaml#L1-L15).
- Argo quick-start-minimal server deployment: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-minimal.yaml#L3613-L3664), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-minimal.yaml#L192772-L192823).
- Argo quick-start-mysql server deployment: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-mysql.yaml#L3678-L3729), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-mysql.yaml#L192838-L192889).
- Argo quick-start-postgres server deployment: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-postgres.yaml#L3677-L3728), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-postgres.yaml#L192837-L192888).
- Argo additional quick-start-telemetry server deployment: [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-telemetry.yaml#L192919-L192970).
- Argo install manifest build recipes: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/Makefile#L493-L515), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/Makefile#L608-L634).
- Argo base server account, args and HTTPS readiness probe: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/base/argo-server/argo-server-deployment.yaml#L14-L34), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/base/argo-server/argo-server-deployment.yaml#L14-L34).
- Argo base Service ports (type omitted): [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/base/argo-server/argo-server-service.yaml#L1-L11), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/base/argo-server/argo-server-service.yaml#L1-L11).
- Argo namespace install server args overlay: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/overlays/argo-server-deployment.yaml#L1-L4), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/overlays/argo-server-deployment.yaml#L1-L4).
- Argo server ClusterRole permissions: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterole.yaml#L1-L65), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterole.yaml#L1-L67).
- Argo server ClusterRole binding: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterolebinding.yaml#L1-L11), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterolebinding.yaml#L1-L11).
- Argo namespace server Role permissions: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/argo-server-rbac/argo-server-role.yaml#L1-L65), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/argo-server-rbac/argo-server-role.yaml#L1-L67).
- Argo namespace server Role binding: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/argo-server-rbac/argo-server-rolebinding.yaml#L1-L11), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/argo-server-rbac/argo-server-rolebinding.yaml#L1-L11).
- Argo quick-start base resources, which include `cluster-install-no-crds`: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/kustomization.yaml#L4-L5), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start/base/kustomization.yaml#L4-L5).
- Argo additional quick-start cluster-template permissions and bindings: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/cluster-workflow-template-rbac.yaml#L1-L58), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start/base/cluster-workflow-template-rbac.yaml#L1-L58).
- Argo gatekeeper `Context` path to the same client selection: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/gatekeeper.go#L106-L121), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/gatekeeper.go#L133-L148).
- Argo metrics auth and conditional HSTS: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/apiserver/argoserver.go#L430-L449), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/apiserver/argoserver.go#L476-L494).
- Argo quick-start purpose and production warning: [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/docs/quick-start.md#L3-L34), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/docs/quick-start.md#L3-L34).
- Argo auth-mode history and hosted/local identities (v4.1.4 also documents the Kubernetes 1.28 requirement): [v3.7.18](https://github.com/argoproj/argo-workflows/blob/v3.7.18/docs/argo-server-auth-mode.md#L3-L9), [v4.1.4](https://github.com/argoproj/argo-workflows/blob/v4.1.4/docs/argo-server-auth-mode.md#L3-L9).
- Argo Workflows, [SSO and RBAC](https://argo-workflows.readthedocs.io/en/release-3.7/argo-server-sso/),
  [workflow-list API](https://argo-workflows.readthedocs.io/en/release-3.7/rest-examples/), and
  [security model](https://argo-workflows.readthedocs.io/en/release-3.7/security/).
- Apache Airflow API authentication setting and default (2.11.0 documentation): https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#auth-backends
- Apache Airflow singular API authentication setting and deny-all default (2.2.5 documentation): https://airflow.apache.org/docs/apache-airflow/2.2.5/configurations-ref.html#auth-backend
- Apache Airflow Simple Auth Manager all-admin authentication bypass (3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#simple-auth-manager-all-admins
- Apache Airflow public API JWT authentication (3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/security/api.html
- Apache Airflow development Compose FAB selection, administrator credentials and JWT fallback secret (pinned tag 3.4.1, checked December 2026): https://raw.githubusercontent.com/apache/airflow/3.4.1/airflow-core/docs/howto/docker-compose/docker-compose.yaml
- Apache Airflow webserver secret_key and EXPOSE_CONFIG settings (2.11.0 documentation): https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#secret-key, https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#expose-config
- Apache Airflow API secret_key and EXPOSE_CONFIG settings (3.4.1 documentation, checked December 2026): https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#secret-key, https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#expose-config


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- prefect: Prefect Basic Auth minimum (3.1.8)
- prefect-auth-fixes: Prefect Basic Auth fixes (3.6.22)
- dagster: Dagster OSS (1.13.24)
- airflow: Apache Airflow (3.4.1)
- temporal-codec: Temporal Go SDK codec source (v1.28.0)
- temporal-server: Temporal Server (v1.28.4)
- temporal-api: Temporal API protos (v1.50.1)
- flower: Flower (v2.2.0)
- argo-three: Argo Workflows (v3.7.18)
- argo-four: Argo Workflows (v4.1.4)
- prefect-blocks: Prefect Blocks source (3.9.8)
- airflow-two: Apache Airflow historical configuration (2.11.0)
- airflow-old: Apache Airflow historical default (2.2.5)
- fab-source: Apache Airflow FAB provider source (providers-fab/3.12.0)
- fab-old: Apache Airflow FAB provider historical token check (providers-fab/3.9.0)
- airflow-crypto: Apache Airflow crypto source (3.4.1)
- argo-docs: Argo Workflows documentation (release-3.7)
- prefect-source: Prefect server source (3.9.8)
- prefect-rolling: Prefect documentation (rolling) (unknown)
- dagster-rolling: Dagster documentation (rolling) (unknown)
- airflow-rolling: Apache Airflow documentation (rolling) (unknown)
- fab-rolling: Apache Airflow FAB provider documentation (rolling) (unknown)
- temporal-rolling: Temporal documentation (rolling) (unknown)
- flower-rolling: Flower documentation (rolling) (unknown)
- tornado: Tornado (v6.5.10)
- docker: Moby Docker (docker-v29.8.1)
- linux: Linux permissions and tools (unknown)
- systemd: systemd (v257)
- fhs: Filesystem Hierarchy Standard (3.0)
- iproute2: iproute2 ss manual (v6.15.0)
- network-namespaces: Linux network namespaces manual (man-pages-5.13)

Claims (full source mapping in the JSON block below):

- fronting (REASONED; airflow, argo-docs, temporal-rolling): Keep UI/API origins private behind HTTPS and authentication; use IdP MFA for browsers and separate machine authentication, and constrain worker egress.
- prefect-auth (REASONED; prefect, prefect-auth-fixes, prefect-source, prefect-rolling): Self-hosted Prefect defaults unauthenticated; Basic Auth from 3.1.8 uses matching server/client auth strings and prompts the UI. Run 3.6.22 or newer: code its PR #21063 replaced let any GET path ending in health or ready skip the auth string; its PR #21072 moved token checks to hmac.compare_digest, closing a timing side channel. At 3.9.8 only an API app GET of exactly /health or /ready skips it.
- prefect-key (REASONED; prefect, prefect-rolling): Cloud-only PREFECT_API_KEY takes precedence over PREFECT_API_AUTH_STRING and produces 401 against a self-hosted server.
- prefect-secrets (REASONED; prefect-blocks, prefect-rolling): The Prefect security settings page recommends storing the auth string in a secure way. Guide advice: protect the auth string and credential-bearing Blocks. Prefect 3.9.8 block-document read routes accept include_secrets, and Secret.get() returns the underlying value. Guide advice: restrict API and worker access. UI masking does not enforce authorization.
- prefect-port (REASONED; prefect-rolling): The self-hosted Prefect server uses port 4200.
- dagster-bind (REASONED; dagster): Direct dagster-webserver/dev defaults to 127.0.0.1:3000, with flag/environment overrides and free-port fallback when the port is unset or 0; explicitly bind the private origin.
- dagster-helm (REASONED; dagster): The chart passes -h 0.0.0.0 on the Service port, default 80, with ClusterIP Service by default.
- dagster-auth (REASONED; dagster): In dagster-webserver 1.13.24, build_middleware() returns only DagsterTracedCounterMiddleware, which counts traced calls and adds a response header, and build_graphql_middleware() returns an empty list, so neither adds authentication; this guide therefore treats the OSS webserver as having no built-in login. Guide advice: protect all routes with an authenticating proxy.
- airflow-boundary (REASONED; airflow): Airflow assumes authenticated known users and is not designed for untrusted public exposure; deployment managers must keep it private.
- airflow-two-api (REASONED; airflow-two, airflow-old): Airflow 2.11.0 uses [api] auth_backends with session default; before 2.3 the name was auth_backend and 2.2.5 defaulted to deny_all.
- airflow-simple (REASONED; airflow): Airflow 3 defaults to development-only Simple Auth Manager, with configured users/roles and generated passwords printed to logs unless supplied.
- airflow-fab (REASONED; airflow, fab-rolling): For production install FAB and select FabAuthManager through [core] auth_manager; verify the effective manager and use an identity backend with MFA.
- airflow-api (REASONED; airflow, fab-rolling): Airflow 3 public API uses JWT independently of [fab] auth_backends, which selects FAB API backends rather than the auth manager.
- airflow-all-admins (REASONED; airflow): Keep simple_auth_manager_all_admins unset or False; enabling it disables login and grants every visitor admin.
- fab-public-role (REASONED; fab-source): Guide advice: leave [fab] auth_role_public and legacy AUTH_ROLE_PUBLIC unset. A configured public role can make FAB treat an anonymous visitor as logged in and supply that role's permissions.
- fab-token-fallback (REASONED; fab-old, fab-source): FAB provider 3.9.0 checks local database passwords for API tokens whenever LDAP is not the configured type or returns no user; 3.12.0 checks only the configured LDAP or database login. Releases between them were not read. Guide advice: with a non-database backend before 3.12.0, delete or disable local users given a nonempty password, not users registered from LDAP or OAuth.
- airflow-compose-account (REASONED; airflow-rolling, fab-rolling, airflow): Development Compose selects FAB but defaults to airflow/airflow. Guide advice: set credentials before account creation and update/delete an existing account separately.
- airflow-jwt (REASONED; airflow): Replace Compose fallback AIRFLOW__API_AUTH__JWT_SECRET=airflow_jwt_secret and share the strong value with all signers/validators; the public fallback permits token forgery.
- airflow-secret-key (REASONED; airflow-two, airflow): Guide advice: provision the independent secret_key too: [webserver] on 2.11.0 and [api] on 3.4.1.
- airflow-config (REASONED; airflow-two, airflow): Keep configuration exposure off with WEBSERVER__EXPOSE_CONFIG on 2.11.0 or API__EXPOSE_CONFIG on 3.4.1.
- airflow-fernet (REASONED; airflow-crypto): Guide advice: protect Connections, Variables, database and Fernet keys. An empty [core] FERNET_KEY selects a no-encryption implementation for new values, while configured comma-separated keys use MultiFernet. Guide advice: preserve keys needed to decrypt existing values. Authorized workloads still use secrets.
- airflow-port (REASONED; airflow-rolling): Compose publishes 8080 on all interfaces. Guide advice: use 127.0.0.1:8080:8080 behind the fronting layer.
- temporal-authorizer (REASONED; temporal-rolling, temporal-server): Empty authorizer selects noopAuthorizer allowing every API request, including administration; configure default authorization with trusted JWT keys.
- temporal-claims (REASONED; temporal-rolling, temporal-server): Empty claimMapper selects a no-op granting system-admin claims; configure both Authorizer and ClaimMapper, with frontend TLS.
- temporal-health (REASONED; temporal-server): The built-in default authorizer permits the gRPC health check and GetSystemInfo without claims; health is not an authorization discriminator.
- temporal-ui (REASONED; temporal-rolling): UI OIDC auth.enabled is a sibling of providers; TEMPORAL_AUTH_ENABLED plus provider settings gates the UI only, with MFA at the IdP.
- temporal-tls (REASONED; temporal-rolling): Internode and frontend mTLS are separate from UI login and API authorization.
- temporal-payloads (REASONED; temporal-rolling, temporal-server, temporal-api, temporal-codec): Workflow inputs and results are history-event fields and history is durably persisted, so keep plaintext credentials out of them; the Temporal Go SDK v1.28.0 codec HTTP handler accepts encode/decode POSTs without an authentication check, so authenticate and restrict a deployed Codec Server separately.
- temporal-ports (REASONED; temporal-rolling): Frontend gRPC uses 7233 and the Web UI 8233 in the cited CLI server reference.
- flower-bind (REASONED; flower, tornado): Flower defaults to wildcard address and 5555 unless Unix socket, FLOWER_ variables or implicit working-directory flowerconfig.py override. Guide advice: bind loopback explicitly.
- flower-api (REASONED; flower-rolling, flower): Authentication defaults off; unauthenticated HTTP API is disabled unless FLOWER_UNAUTHENTICATED_API=true, which must not be mistaken for dashboard protection; at v2.2.0 it also allows any-origin CORS.
- flower-basic (REASONED; flower-rolling): Basic auth uses a comma-separated credential list; supply it through FLOWER_BASIC_AUTH or protected config rather than argv and retain private TLS fronting.
- flower-oauth (REASONED; flower-rolling, flower): OAuth needs handler, client key/secret, redirect and --auth allowed emails (exact, pipe-separated list, or one local-part .* wildcard; startup fails only on more than one *, a * with &#124;, or a * after the last @ (or anywhere, when the value has no @)). Guide advice: protect the secret outside argv and prefer an MFA-enforcing provider.
- flower-socket (REASONED; flower, tornado, linux): Flower passes fixed mode 0777; Tornado removes/recreates filesystem sockets on startup, so chmod does not persist. Abstract sockets have no filesystem permission boundary.
- flower-directory (REASONED; linux): Guide advice: restrict socket directory search with Flower ownership, proxy-only group, mode 0750 and no outsider ACL. Directory access is essential because socket mode permits writes.
- flower-capabilities (REASONED; linux, docker): Applicable DAC capabilities bypass directory search checks; Docker defaults include CAP_DAC_OVERRIDE, while user namespaces and idmapped mounts change identity interpretation.
- flower-runtime-dir (REASONED; systemd, fhs): Reapply directory owner/group/mode on creation: /run is cleared at boot and RuntimeDirectory defaults 0755 unless RuntimeDirectoryMode overrides it.
- flower-numeric-ids (REASONED; linux): A proxy sharing the socket directory must hold the required numeric group after namespace/mount mappings; names alone do not establish access.
- argo-bind (REASONED; argo-three, argo-four): Argo Server binds wildcard :2746 with host-dependent IPv4/IPv6 support and no bind-address flag.
- argo-defaults (REASONED; argo-three, argo-four): Both tags default secure=true, auth-mode=client and hsts=true; flags and ARGO_ environment equivalents can override.
- argo-client (REASONED; argo-three, argo-four): Client mode uses caller Kubernetes credentials/RBAC; v4.1.4 validates via SelfSubjectReview and requires Kubernetes 1.28+.
- argo-quickstart (REASONED; argo-three, argo-four): Both tags' minimal/mysql/postgres quick-starts enable server plus client mode while retaining TLS; v4.1.4 telemetry does too. Anonymous callers inherit server permissions.
- argo-quickstart-rbac (REASONED; argo-three, argo-four): Quick-start binds cluster-wide workflow/template and Secret get/create permissions, plus cluster-workflow-template rights; it is demo-only.
- argo-installs (REASONED; argo-three, argo-four): Traced install inputs keep client auth/TLS with cluster-wide server RBAC; namespace-install adds --namespaced and namespace RBAC. Generated install YAML was absent.
- argo-service (REASONED; argo-three, argo-four): Base Service omits type, defaulting to ClusterIP, and maps 2746 to 2746; this does not authenticate reachable callers.
- argo-fallback (REASONED; argo-three, argo-four): Guide advice: remove server auth mode. Adding client/SSO does not prevent anonymous fallback to server credentials; local mode uses the server kubeconfig.
- argo-sso (REASONED; argo-docs, argo-three, argo-four): Enable sso.rbac.enabled and map groups to narrow ServiceAccounts through rbac-rule/precedence; without SSO RBAC, authenticated users share server permissions.
- argo-secrets (REASONED; argo-docs): Store SSO OAuth credentials in referenced Kubernetes Secrets, as the Argo SSO page instructs. Guide advice: supply API tokens through protected input, not argv.
- argo-tls (REASONED; argo-three, argo-four): Guide advice: keep TLS enabled with a trusted certificate Secret. No name generates a self-signed certificate, failed named-Secret loading fails startup, secure=false is plaintext and defeats HSTS.
- argo-metrics (REASONED; argo-three, argo-four): /metrics shares the server listener and auth gate unless ARGO_SERVER_METRICS_AUTH=false; server mode also admits anonymous metrics.
- argo-network (REASONED; argo-docs): Keep 2746 private behind authenticated HTTPS; restrict direct Pod/Service access and scope server, SSO and execution-account permissions. Workflow submission permits arbitrary containers unless constrained.
- verify-inventory (REASONED; flower, argo-three, iproute2, network-namespaces, prefect-rolling): ss inventories only the current namespace, not publication, routing or authentication. Guide advice: inspect publications and external reachability separately.
- verify-prefect (REASONED; prefect, prefect-source, prefect-rolling): Anonymous POST /api/flows/filter returning a JSON list is exposed; fixed is 401 with an authorized list on the same origin. Health/ready GET exemptions are version-dependent.
- verify-dagster (REASONED; dagster, dagster-rolling): Dagster 1.13.24 routes /graphql over HTTP GET and POST and over WebSocket, and its build_middleware() adds no authentication. This guide reads a RepositoryConnection from /graphql as a read, including empty nodes; GraphQL/transport errors are inconclusive. Guide advice: test proxy authentication and origin isolation separately.
- verify-airflow (REASONED; airflow-two, airflow-rolling, fab-rolling): A 2xx with a nonempty access_token for airflow/airflow is exposed; pair a valid account and anonymous/authenticated API reads at proxy and origin. Airflow 2 uses its own API/auth.
- verify-temporal (REASONED; temporal-rolling): Credential-free workflow listing on 7233 is exposed. Guide advice: require rejection and a matched authorized call, not health, TLS errors or missing namespaces as proof of auth.
- verify-flower (REASONED; flower-rolling): Anonymous UI/API should yield Basic 401 or OAuth login redirect, with a valid-session control; API-disabled is not proof the dashboard is protected.
- verify-socket (REASONED; flower, linux): Directory/socket permissions, outsider denial, reboot persistence and container numeric IDs remain reasoned; no socket or Flower process ran.
- flower-stat-run (DEMONSTRATED; linux): Tmpfs directory-only stat distinguished 0755 and 0750; the 0750 directory initially had only base ACL entries.
- flower-acl-run (DEMONSTRATED; linux): A named nobody search ACL remained invisible in stat mode 750; ls and getfacl exposed the entry.
- flower-mask-run (DEMONSTRATED; linux): Changing the ACL mask hid named search permission; chmod 0750 restored its reported effectiveness. Access as nobody was not tested.
- verify-argo (REASONED; argo-three, argo-four, argo-docs): Anonymous workflow JSON is exposed when server RBAC permits; missing tokens should yield 401 without server mode. A 403 alone is inconclusive; pair authorized 200 and inspect auth modes.
- verify-origin (REASONED; airflow, argo-docs): Any HTTP response from the origin at an untrusted vantage proves publication. Guide advice: use the same responding allowed origin as control and treat connection errors/timeouts as inconclusive.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-10",
  "body_sha256": "dc20773642c4d67d5717efdb68c97cea4d1d3586617802376e0164c28def3ffc",
  "components": {
    "prefect": {
      "name": "Prefect Basic Auth minimum",
      "basis": "3.1.8",
      "sources": {
        "s12416d1a0d69": "https://github.com/PrefectHQ/prefect/releases/tag/3.1.8"
      }
    },
    "prefect-auth-fixes": {
      "name": "Prefect Basic Auth fixes",
      "basis": "3.6.22",
      "sources": {
        "sff052cf4b2e6": "https://github.com/PrefectHQ/prefect/releases/tag/3.1.9",
        "s44ed8b97673d": "https://github.com/PrefectHQ/prefect/releases/tag/3.1.13",
        "s011477dc9a9c": "https://github.com/PrefectHQ/prefect/releases/tag/3.1.14",
        "sbd655bd2d462": "https://github.com/PrefectHQ/prefect/releases/tag/3.3.5",
        "s2a59b582f3eb": "https://github.com/PrefectHQ/prefect/releases/tag/3.6.14",
        "s597eb2e05207": "https://github.com/PrefectHQ/prefect/releases/tag/3.6.22",
        "s4b7474d79657": "https://github.com/PrefectHQ/prefect/pull/21063",
        "sa6f483f6182c": "https://github.com/PrefectHQ/prefect/pull/21072",
        "s3912106309cc": "https://github.com/PrefectHQ/prefect/releases/tag/3.8.3",
        "sc15da8f7f12b": "https://github.com/PrefectHQ/prefect/releases/tag/3.9.5",
        "s8ec2e4828163": "https://github.com/PrefectHQ/prefect/releases/tag/3.4.4",
        "s8ba3a220f8a0": "https://github.com/PrefectHQ/prefect/releases/tag/3.4.8",
        "s4f58a1b7bcc1": "https://github.com/PrefectHQ/prefect/releases/tag/3.8.0",
        "scf2200d5a327": "https://github.com/PrefectHQ/prefect/releases/tag/3.9.4",
        "s7a2325ebc78a": "https://github.com/PrefectHQ/prefect/releases/tag/3.9.6",
        "s9e0f0343d5bd": "https://github.com/PrefectHQ/prefect/releases/tag/3.7.0",
        "sb7957efffdce": "https://github.com/PrefectHQ/prefect/releases/tag/3.7.1",
        "s239b7beb764a": "https://github.com/PrefectHQ/prefect/releases/tag/3.7.7"
      }
    },
    "dagster": {
      "name": "Dagster OSS",
      "basis": "1.13.24",
      "sources": {
        "sab1b42d92f27": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L41-L42",
        "s6bc57f86dfe1": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L81-L96",
        "s2455602a504b": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L306-L311",
        "s3c7d8f17f245": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster/dagster/_cli/dev.py#L251-L252",
        "s469c458c4a71": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/cli.py#L339-L351",
        "s695dfd19dcca": "https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/templates/helpers/_deployment-webserver.tpl#L86-L90",
        "sf6f027e96a0d": "https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/templates/helpers/_helpers.tpl#L55",
        "seda3a1b24425": "https://github.com/dagster-io/dagster/blob/1.13.24/helm/dagster/values.yaml#L54-L58",
        "sabd01546900d": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L74-L75",
        "s1fb740d34a69": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L83-L84",
        "sf751886ecbdd": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L299-L315",
        "s9e0d6cad1a6f": "https://github.com/dagster-io/dagster/blob/1.13.24/python_modules/dagster-webserver/dagster_webserver/webserver.py#L368-L390"
      }
    },
    "airflow": {
      "name": "Apache Airflow",
      "basis": "3.4.1",
      "sources": {
        "s55304603acf9": "https://airflow.apache.org/docs/apache-airflow/3.4.1/security/security_model.html",
        "s318e23578f95": "https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/auth-manager/simple/index.html",
        "sed4bfcebf3f9": "https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/auth-manager/index.html",
        "s65d55bb212d4": "https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#simple-auth-manager-all-admins",
        "sbbcf1e3b2a8a": "https://airflow.apache.org/docs/apache-airflow/3.4.1/security/api.html",
        "sd3bdf15d7ddd": "https://raw.githubusercontent.com/apache/airflow/3.4.1/airflow-core/docs/howto/docker-compose/docker-compose.yaml",
        "sf7335593e209": "https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#secret-key",
        "s3cbcfa74a1da": "https://airflow.apache.org/docs/apache-airflow/3.4.1/configurations-ref.html#expose-config"
      }
    },
    "temporal-codec": {
      "name": "Temporal Go SDK codec source",
      "basis": "v1.28.0",
      "sources": {
        "s24435f531da0": "https://github.com/temporalio/sdk-go/blob/v1.28.0/converter/codec.go#L284-L350"
      }
    },
    "temporal-server": {
      "name": "Temporal Server",
      "basis": "v1.28.4",
      "sources": {
        "sb4d451d8f177": "https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L32",
        "s537356607253": "https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L138",
        "sef004b833487": "https://github.com/temporalio/temporal/blob/v1.28.4/common/config/config.go#L576-L595",
        "s1e01342c7097": "https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/authorizer.go#L61-L70",
        "s20f33679583a": "https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/claim_mapper.go#L52-L59",
        "s9d2da973f482": "https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/claim_mapper.go#L61-L70",
        "s1c4f53a766dd": "https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/default_authorizer.go#L24-L42",
        "s1ee69c3435e4": "https://github.com/temporalio/temporal/blob/v1.28.4/common/authorization/frontend_api.go#L8-L11",
        "s249327d2511c": "https://github.com/temporalio/temporal/blob/v1.28.4/docs/architecture/workflow-lifecycle.md#L16",
        "s14f6fef761a5": "https://github.com/temporalio/temporal/blob/v1.28.4/go.mod#L62"
      }
    },
    "temporal-api": {
      "name": "Temporal API protos",
      "basis": "v1.50.1",
      "sources": {
        "s21d7cb2affbe": "https://github.com/temporalio/api/blob/v1.50.1/temporal/api/history/v1/message.proto#L41-L42",
        "sdffc315eef58": "https://github.com/temporalio/api/blob/v1.50.1/temporal/api/history/v1/message.proto#L156-L158"
      }
    },
    "flower": {
      "name": "Flower",
      "basis": "v2.2.0",
      "sources": {
        "s25760fae7152": "https://github.com/mher/flower/blob/v2.2.0/flower/options.py#L7-L15",
        "s1f72a8415337": "https://github.com/mher/flower/blob/v2.2.0/flower/options.py#L56-L57",
        "s4dd518442b7f": "https://github.com/mher/flower/blob/v2.2.0/flower/command.py#L39-L91",
        "s4e49ebc71dc1": "https://github.com/mher/flower/blob/v2.2.0/flower/app.py#L71-L76",
        "s0fe6c77e9c9d": "https://github.com/mher/flower/blob/v2.2.0/flower/app.py#L85-L89",
        "sf695595bb713": "https://github.com/mher/flower/blob/v2.2.0/flower/command.py#L147-L149",
        "s9c21cbbf7fe2": "https://github.com/mher/flower/blob/v2.2.0/flower/utils/authentication.py#L4-L18",
        "sde1d63f80212": "https://github.com/mher/flower/blob/v2.2.0/flower/api/__init__.py#L18-L21",
        "se8205c45d58a": "https://github.com/mher/flower/blob/v2.2.0/flower/views/__init__.py#L21-L34",
        "sd30e9a154fb3": "https://github.com/mher/flower/blob/v2.2.0/docs/api.rst#L4-L7"
      }
    },
    "argo-three": {
      "name": "Argo Workflows",
      "basis": "v3.7.18",
      "sources": {
        "s262098553d2f": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/cmd/argo/commands/server.go#L191-L229",
        "sbddb9f07a301": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/apiserver/argoserver.go#L263-L282",
        "s2ca4f14c3164": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/gatekeeper.go#L166-L218",
        "sfbb904619bfa": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/overlays/argo-server-deployment.yaml#L1-L15",
        "s0ac72aa1a86c": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterole.yaml#L1-L65",
        "s1689f25010be": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/cluster-workflow-template-rbac.yaml#L1-L58",
        "sf0c3a52d3302": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/Makefile#L493-L515",
        "sfdcdf614ee37": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/base/argo-server/argo-server-deployment.yaml#L14-L34",
        "sc7ca3a37b16c": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/overlays/argo-server-deployment.yaml#L1-L4",
        "s01f102470d97": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/base/argo-server/argo-server-service.yaml#L1-L11",
        "s49cdaf0691c0": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/mode.go#L33-L44",
        "sdb4a0c18b7c6": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/cmd/argo/commands/server.go#L113-L137",
        "s36759aec55fa": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/apiserver/argoserver.go#L430-L449",
        "s862033e52c9b": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-minimal.yaml#L3613-L3664",
        "s73e9beeef775": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-mysql.yaml#L3678-L3729",
        "s476ff15db454": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start-postgres.yaml#L3677-L3728",
        "sa4b2fa875915": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterolebinding.yaml#L1-L11",
        "s48db5ba07d23": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/quick-start/base/kustomization.yaml#L4-L5",
        "se3ffdf2973a6": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/argo-server-rbac/argo-server-role.yaml#L1-L65",
        "sb901e7f87b54": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/manifests/namespace-install/argo-server-rbac/argo-server-rolebinding.yaml#L1-L11",
        "s49a8855b6da2": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/docs/argo-server-auth-mode.md#L3-L9",
        "s64e74b0dbe95": "https://github.com/argoproj/argo-workflows/blob/v3.7.18/server/auth/gatekeeper.go#L106-L121"
      }
    },
    "argo-four": {
      "name": "Argo Workflows",
      "basis": "v4.1.4",
      "sources": {
        "s774215022573": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/cmd/argo/commands/server.go#L195-L239",
        "s0f074a9ac21e": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/apiserver/argoserver.go#L299-L320",
        "sb284f93cde9c": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/gatekeeper.go#L189-L244",
        "s0871a1dd9b13": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/docs/argo-server-auth-mode.md#L3-L9",
        "sa7b9db8384be": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start/base/overlays/argo-server-deployment.yaml#L1-L15",
        "s79648b46d3f5": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-telemetry.yaml#L192919-L192970",
        "sd2706d04971d": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterole.yaml#L1-L67",
        "sd920da4ad4b7": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/docs/quick-start.md#L3-L34",
        "s144b824252c1": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/Makefile#L608-L634",
        "s51645bfbc47c": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/base/argo-server/argo-server-deployment.yaml#L14-L34",
        "s5188f6f2efbb": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/overlays/argo-server-deployment.yaml#L1-L4",
        "s639e9fe0024e": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/base/argo-server/argo-server-service.yaml#L1-L11",
        "s4613c15c72af": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/mode.go#L33-L44",
        "s0b16f1ac50df": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/cmd/argo/commands/server.go#L119-L143",
        "sa120f74372eb": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/apiserver/argoserver.go#L476-L494",
        "s6c08a5f34f2c": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-minimal.yaml#L192772-L192823",
        "sa0bf6187d1db": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-mysql.yaml#L192838-L192889",
        "s31f4a149576b": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start-postgres.yaml#L192837-L192888",
        "s3be9b03e29be": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/cluster-install-no-crds/argo-server-rbac/argo-server-clusterolebinding.yaml#L1-L11",
        "sc263bd937cf0": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/quick-start/base/kustomization.yaml#L4-L5",
        "s1b134f96428f": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/argo-server-rbac/argo-server-role.yaml#L1-L67",
        "s2418ee1aa49d": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/manifests/namespace-install/argo-server-rbac/argo-server-rolebinding.yaml#L1-L11",
        "se758d83aaf1f": "https://github.com/argoproj/argo-workflows/blob/v4.1.4/server/auth/gatekeeper.go#L133-L148"
      }
    },
    "prefect-blocks": {
      "name": "Prefect Blocks source",
      "basis": "3.9.8",
      "sources": {
        "s8a5dea0d2ff4": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/block_documents.py#L56-L80",
        "s330da5dcfe1e": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/block_documents.py#L110-L128",
        "s7c5aa2562334": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/blocks/system.py#L72-L79"
      }
    },
    "airflow-two": {
      "name": "Apache Airflow historical configuration",
      "basis": "2.11.0",
      "sources": {
        "sb97f3044e215": "https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#auth-backends",
        "sabb71378ad74": "https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#secret-key",
        "s6813801b7880": "https://airflow.apache.org/docs/apache-airflow/2.11.0/configurations-ref.html#expose-config"
      }
    },
    "airflow-old": {
      "name": "Apache Airflow historical default",
      "basis": "2.2.5",
      "sources": {
        "s4e72b1f51038": "https://airflow.apache.org/docs/apache-airflow/2.2.5/configurations-ref.html#auth-backend"
      }
    },
    "fab-source": {
      "name": "Apache Airflow FAB provider source",
      "basis": "providers-fab/3.12.0",
      "sources": {
        "se5b7f499f468": "https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L431-L490",
        "s96b6f07fb05b": "https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/pyproject.toml#L73-L79",
        "sd9a250d643fe": "https://github.com/apache/airflow/blob/providers-fab/3.12.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L521-L528"
      }
    },
    "fab-old": {
      "name": "Apache Airflow FAB provider historical token check",
      "basis": "providers-fab/3.9.0",
      "sources": {
        "s332201488f19": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/fab_auth_manager.py#L401-L415",
        "s263b6084a031": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2162-L2195",
        "sfa25a0716ed2": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L1457-L1479",
        "s824869c3f2d7": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2110-L2120",
        "saad884fa267a": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L1977-L1979",
        "see459592d2dc": "https://github.com/apache/airflow/blob/providers-fab/3.9.0/providers/fab/src/airflow/providers/fab/auth_manager/security_manager/override.py#L2255-L2275"
      }
    },
    "airflow-crypto": {
      "name": "Apache Airflow crypto source",
      "basis": "3.4.1",
      "sources": {
        "sdb6217e1df56": "https://github.com/apache/airflow/blob/3.4.1/airflow-core/src/airflow/models/crypto.py#L47-L68",
        "s713349bb88af": "https://github.com/apache/airflow/blob/3.4.1/airflow-core/src/airflow/models/crypto.py#L154-L173"
      }
    },
    "argo-docs": {
      "name": "Argo Workflows documentation",
      "basis": "release-3.7",
      "sources": {
        "s6c8e78288632": "https://argo-workflows.readthedocs.io/en/release-3.7/security/",
        "s9898d4653a47": "https://argo-workflows.readthedocs.io/en/release-3.7/argo-server-sso/",
        "s96145eacf345": "https://argo-workflows.readthedocs.io/en/release-3.7/rest-examples/"
      }
    },
    "prefect-source": {
      "name": "Prefect server source",
      "basis": "3.9.8",
      "sources": {
        "s7729fd090293": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L561-L563",
        "sd475344e04ce": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L655-L692",
        "se81fcee1626d": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L755-L762",
        "s8ed64ca9c851": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1116-L1135",
        "s7fbbd4c5f422": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1162-L1163",
        "s573bd56bf750": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L1181-L1186",
        "sdd861c16cff4": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/server/api/server.py#L784-L796",
        "s28697e12fd16": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/api.py#L15-L38",
        "sfc2cab857fde": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/api.py#L64-L86",
        "s8e1dc83b3bc5": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/api.py#L18-L26",
        "s2f99a3c4a1bf": "https://github.com/PrefectHQ/prefect/blob/3.9.8/src/prefect/settings/models/server/ui.py#L27-L35"
      }
    },
    "prefect-rolling": {
      "name": "Prefect documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sbe64d51110a2": "https://docs.prefect.io/v3/how-to-guides/self-hosted/server-cli",
        "s0ef73a227667": "https://docs.prefect.io/v3/advanced/security-settings"
      }
    },
    "dagster-rolling": {
      "name": "Dagster documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sb623df76a5b1": "https://dagster.io/docs/guides/operate/webserver"
      }
    },
    "airflow-rolling": {
      "name": "Apache Airflow documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s39bfd91c507b": "https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html"
      }
    },
    "fab-rolling": {
      "name": "Apache Airflow FAB provider documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s989f09d05161": "https://airflow.apache.org/docs/apache-airflow-providers-fab/stable/auth-manager/api-authentication.html"
      }
    },
    "temporal-rolling": {
      "name": "Temporal documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s12f2c64ad396": "https://docs.temporal.io/cli/command-reference/server",
        "s06d4f0dbd0c8": "https://docs.temporal.io/self-hosted-guide/security",
        "sa9d5614385ca": "https://docs.temporal.io/references/web-ui-configuration",
        "s2aceeb5d0435": "https://docs.temporal.io/dataconversion"
      }
    },
    "flower-rolling": {
      "name": "Flower documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sb1ba69f79c9b": "https://flower.readthedocs.io/en/latest/config.html"
      }
    },
    "tornado": {
      "name": "Tornado",
      "basis": "v6.5.10",
      "sources": {
        "sc503b4425831": "https://github.com/tornadoweb/tornado/blob/v6.5.10/tornado/netutil.py#L72-L73",
        "s737c51cccd00": "https://github.com/tornadoweb/tornado/blob/v6.5.10/tornado/netutil.py#L215-L228"
      }
    },
    "docker": {
      "name": "Moby Docker",
      "basis": "docker-v29.8.1",
      "sources": {
        "s1f268e247a1f": "https://github.com/moby/moby/blob/docker-v29.8.1/daemon/pkg/oci/caps/defaults.go#L4-L7"
      }
    },
    "linux": {
      "name": "Linux permissions and tools",
      "basis": "unknown",
      "sources": {
        "s8ffd93b0efa4": "https://man7.org/linux/man-pages/man7/unix.7.html",
        "sfb53d2819cd0": "https://man7.org/linux/man-pages/man7/path_resolution.7.html",
        "s31f41c54750c": "https://man7.org/linux/man-pages/man5/acl.5.html",
        "s3cf3d5be0f64": "https://man7.org/linux/man-pages/man7/user_namespaces.7.html",
        "sa5ccbfea6e16": "https://www.kernel.org/doc/html/latest/filesystems/idmappings.html",
        "s08902025e5f9": "https://man7.org/linux/man-pages/man1/getfacl.1.html",
        "sa0d3793fabb7": "https://man7.org/linux/man-pages/man1/stat.1.html"
      }
    },
    "systemd": {
      "name": "systemd",
      "basis": "v257",
      "sources": {
        "s48ece26c16d3": "https://github.com/systemd/systemd/blob/v257/man/systemd.exec.xml#L1630-L1640"
      }
    },
    "fhs": {
      "name": "Filesystem Hierarchy Standard",
      "basis": "3.0",
      "sources": {
        "seafd8219f367": "https://refspecs.linuxfoundation.org/FHS_3.0/fhs/ch03s15.html"
      }
    },
    "iproute2": {
      "name": "iproute2 ss manual",
      "basis": "v6.15.0",
      "sources": {
        "s6cc7f285a0c7": "https://github.com/iproute2/iproute2/blob/v6.15.0/man/man8/ss.8#L358-L359",
        "s9fa9a260f1de": "https://github.com/iproute2/iproute2/blob/v6.15.0/man/man8/ss.8#L7-L12"
      }
    },
    "network-namespaces": {
      "name": "Linux network namespaces manual",
      "basis": "man-pages-5.13",
      "sources": {
        "s427c923e346f": "https://github.com/mkerrisk/man-pages/blob/man-pages-5.13/man7/network_namespaces.7#L30-L40"
      }
    }
  },
  "claims": {
    "fronting": {"text": "Keep UI/API origins private behind HTTPS and authentication; use IdP MFA for browsers and separate machine authentication, and constrain worker egress.", "components": ["airflow", "argo-docs", "temporal-rolling"], "sources": ["airflow:s55304603acf9", "temporal-rolling:s06d4f0dbd0c8", "argo-docs:s6c8e78288632"], "status": "REASONED"},
    "prefect-auth": {"text": "Self-hosted Prefect defaults unauthenticated; Basic Auth from 3.1.8 uses matching server/client auth strings and prompts the UI. Run 3.6.22 or newer: code its PR #21063 replaced let any GET path ending in health or ready skip the auth string; its PR #21072 moved token checks to hmac.compare_digest, closing a timing side channel. At 3.9.8 only an API app GET of exactly /health or /ready skips it.", "components": ["prefect", "prefect-auth-fixes", "prefect-source", "prefect-rolling"], "sources": ["prefect:s12416d1a0d69", "prefect-auth-fixes:sff052cf4b2e6", "prefect-auth-fixes:s44ed8b97673d", "prefect-auth-fixes:s011477dc9a9c", "prefect-auth-fixes:sbd655bd2d462", "prefect-auth-fixes:s2a59b582f3eb", "prefect-auth-fixes:s597eb2e05207", "prefect-auth-fixes:s4b7474d79657", "prefect-auth-fixes:sa6f483f6182c", "prefect-auth-fixes:s8ec2e4828163", "prefect-auth-fixes:s8ba3a220f8a0", "prefect-auth-fixes:s4f58a1b7bcc1", "prefect-auth-fixes:s3912106309cc", "prefect-auth-fixes:scf2200d5a327", "prefect-auth-fixes:sc15da8f7f12b", "prefect-auth-fixes:s7a2325ebc78a", "prefect-auth-fixes:s9e0f0343d5bd", "prefect-auth-fixes:sb7957efffdce", "prefect-auth-fixes:s239b7beb764a", "prefect-source:s7729fd090293", "prefect-source:sd475344e04ce", "prefect-source:s8ed64ca9c851", "prefect-source:sdd861c16cff4", "prefect-rolling:s0ef73a227667"], "status": "REASONED"},
    "prefect-key": {"text": "Cloud-only PREFECT_API_KEY takes precedence over PREFECT_API_AUTH_STRING and produces 401 against a self-hosted server.", "components": ["prefect", "prefect-rolling"], "sources": ["prefect:s12416d1a0d69", "prefect-rolling:s0ef73a227667"], "status": "REASONED"},
    "prefect-secrets": {"text": "The Prefect security settings page recommends storing the auth string in a secure way. Guide advice: protect the auth string and credential-bearing Blocks. Prefect 3.9.8 block-document read routes accept include_secrets, and Secret.get() returns the underlying value. Guide advice: restrict API and worker access. UI masking does not enforce authorization.", "components": ["prefect-blocks", "prefect-rolling"], "sources": ["prefect-blocks:s8a5dea0d2ff4", "prefect-blocks:s330da5dcfe1e", "prefect-blocks:s7c5aa2562334", "prefect-rolling:s0ef73a227667"], "status": "REASONED"},
    "prefect-port": {"text": "The self-hosted Prefect server uses port 4200.", "components": ["prefect-rolling"], "sources": ["prefect-rolling:sbe64d51110a2"], "status": "REASONED"},
    "dagster-bind": {"text": "Direct dagster-webserver/dev defaults to 127.0.0.1:3000, with flag/environment overrides and free-port fallback when the port is unset or 0; explicitly bind the private origin.", "components": ["dagster"], "sources": ["dagster:sab1b42d92f27", "dagster:s6bc57f86dfe1", "dagster:s2455602a504b", "dagster:s3c7d8f17f245", "dagster:s469c458c4a71"], "status": "REASONED"},
    "dagster-helm": {"text": "The chart passes -h 0.0.0.0 on the Service port, default 80, with ClusterIP Service by default.", "components": ["dagster"], "sources": ["dagster:s695dfd19dcca", "dagster:sf6f027e96a0d", "dagster:seda3a1b24425"], "status": "REASONED"},
    "dagster-auth": {"text": "In dagster-webserver 1.13.24, build_middleware() returns only DagsterTracedCounterMiddleware, which counts traced calls and adds a response header, and build_graphql_middleware() returns an empty list, so neither adds authentication; this guide therefore treats the OSS webserver as having no built-in login. Guide advice: protect all routes with an authenticating proxy.", "components": ["dagster"], "sources": ["dagster:sabd01546900d", "dagster:s1fb740d34a69", "dagster:s9e0d6cad1a6f"], "status": "REASONED"},
    "airflow-boundary": {"text": "Airflow assumes authenticated known users and is not designed for untrusted public exposure; deployment managers must keep it private.", "components": ["airflow"], "sources": ["airflow:s55304603acf9"], "status": "REASONED"},
    "airflow-two-api": {"text": "Airflow 2.11.0 uses [api] auth_backends with session default; before 2.3 the name was auth_backend and 2.2.5 defaulted to deny_all.", "components": ["airflow-two", "airflow-old"], "sources": ["airflow-two:sb97f3044e215", "airflow-old:s4e72b1f51038"], "status": "REASONED"},
    "airflow-simple": {"text": "Airflow 3 defaults to development-only Simple Auth Manager, with configured users/roles and generated passwords printed to logs unless supplied.", "components": ["airflow"], "sources": ["airflow:s318e23578f95", "airflow:sed4bfcebf3f9"], "status": "REASONED"},
    "airflow-fab": {"text": "For production install FAB and select FabAuthManager through [core] auth_manager; verify the effective manager and use an identity backend with MFA.", "components": ["airflow", "fab-rolling"], "sources": ["airflow:sed4bfcebf3f9", "fab-rolling:s989f09d05161"], "status": "REASONED"},
    "airflow-api": {"text": "Airflow 3 public API uses JWT independently of [fab] auth_backends, which selects FAB API backends rather than the auth manager.", "components": ["airflow", "fab-rolling"], "sources": ["airflow:sed4bfcebf3f9", "fab-rolling:s989f09d05161", "airflow:sbbcf1e3b2a8a"], "status": "REASONED"},
    "airflow-all-admins": {"text": "Keep simple_auth_manager_all_admins unset or False; enabling it disables login and grants every visitor admin.", "components": ["airflow"], "sources": ["airflow:s318e23578f95", "airflow:s65d55bb212d4"], "status": "REASONED"},
    "fab-public-role": {"text": "Guide advice: leave [fab] auth_role_public and legacy AUTH_ROLE_PUBLIC unset. A configured public role can make FAB treat an anonymous visitor as logged in and supply that role's permissions.", "components": ["fab-source"], "sources": ["fab-source:se5b7f499f468", "fab-source:s96b6f07fb05b"], "status": "REASONED"},
    "fab-token-fallback": {"text": "FAB provider 3.9.0 checks local database passwords for API tokens whenever LDAP is not the configured type or returns no user; 3.12.0 checks only the configured LDAP or database login. Releases between them were not read. Guide advice: with a non-database backend before 3.12.0, delete or disable local users given a nonempty password, not users registered from LDAP or OAuth.", "components": ["fab-old", "fab-source"], "sources": ["fab-old:s332201488f19", "fab-old:s263b6084a031", "fab-old:sfa25a0716ed2", "fab-old:s824869c3f2d7", "fab-old:saad884fa267a", "fab-old:see459592d2dc", "fab-source:sd9a250d643fe"], "status": "REASONED"},
    "airflow-compose-account": {"text": "Development Compose selects FAB but defaults to airflow/airflow. Guide advice: set credentials before account creation and update/delete an existing account separately.", "components": ["airflow-rolling", "fab-rolling", "airflow"], "sources": ["airflow-rolling:s39bfd91c507b", "fab-rolling:s989f09d05161", "airflow:sd3bdf15d7ddd"], "status": "REASONED"},
    "airflow-jwt": {"text": "Replace Compose fallback AIRFLOW__API_AUTH__JWT_SECRET=airflow_jwt_secret and share the strong value with all signers/validators; the public fallback permits token forgery.", "components": ["airflow"], "sources": ["airflow:sd3bdf15d7ddd"], "status": "REASONED"},
    "airflow-secret-key": {"text": "Guide advice: provision the independent secret_key too: [webserver] on 2.11.0 and [api] on 3.4.1.", "components": ["airflow-two", "airflow"], "sources": ["airflow-two:sabb71378ad74", "airflow:sf7335593e209"], "status": "REASONED"},
    "airflow-config": {"text": "Keep configuration exposure off with WEBSERVER__EXPOSE_CONFIG on 2.11.0 or API__EXPOSE_CONFIG on 3.4.1.", "components": ["airflow-two", "airflow"], "sources": ["airflow-two:s6813801b7880", "airflow:s3cbcfa74a1da"], "status": "REASONED"},
    "airflow-fernet": {"text": "Guide advice: protect Connections, Variables, database and Fernet keys. An empty [core] FERNET_KEY selects a no-encryption implementation for new values, while configured comma-separated keys use MultiFernet. Guide advice: preserve keys needed to decrypt existing values. Authorized workloads still use secrets.", "components": ["airflow-crypto"], "sources": ["airflow-crypto:sdb6217e1df56", "airflow-crypto:s713349bb88af"], "status": "REASONED"},
    "airflow-port": {"text": "Compose publishes 8080 on all interfaces. Guide advice: use 127.0.0.1:8080:8080 behind the fronting layer.", "components": ["airflow-rolling"], "sources": ["airflow-rolling:s39bfd91c507b"], "status": "REASONED"},
    "temporal-authorizer": {"text": "Empty authorizer selects noopAuthorizer allowing every API request, including administration; configure default authorization with trusted JWT keys.", "components": ["temporal-rolling", "temporal-server"], "sources": ["temporal-rolling:s06d4f0dbd0c8", "temporal-server:sb4d451d8f177", "temporal-server:s537356607253", "temporal-server:sef004b833487", "temporal-server:s1e01342c7097"], "status": "REASONED"},
    "temporal-claims": {"text": "Empty claimMapper selects a no-op granting system-admin claims; configure both Authorizer and ClaimMapper, with frontend TLS.", "components": ["temporal-rolling", "temporal-server"], "sources": ["temporal-rolling:s06d4f0dbd0c8", "temporal-server:s9d2da973f482", "temporal-server:s20f33679583a", "temporal-server:s1e01342c7097", "temporal-server:sef004b833487"], "status": "REASONED"},
    "temporal-health": {"text": "The built-in default authorizer permits the gRPC health check and GetSystemInfo without claims; health is not an authorization discriminator.", "components": ["temporal-server"], "sources": ["temporal-server:s1c4f53a766dd", "temporal-server:s1ee69c3435e4"], "status": "REASONED"},
    "temporal-ui": {"text": "UI OIDC auth.enabled is a sibling of providers; TEMPORAL_AUTH_ENABLED plus provider settings gates the UI only, with MFA at the IdP.", "components": ["temporal-rolling"], "sources": ["temporal-rolling:sa9d5614385ca"], "status": "REASONED"},
    "temporal-tls": {"text": "Internode and frontend mTLS are separate from UI login and API authorization.", "components": ["temporal-rolling"], "sources": ["temporal-rolling:s06d4f0dbd0c8"], "status": "REASONED"},
    "temporal-payloads": {"text": "Workflow inputs and results are history-event fields and history is durably persisted, so keep plaintext credentials out of them; the Temporal Go SDK v1.28.0 codec HTTP handler accepts encode/decode POSTs without an authentication check, so authenticate and restrict a deployed Codec Server separately.", "components": ["temporal-rolling", "temporal-server", "temporal-api", "temporal-codec"], "sources": ["temporal-rolling:s06d4f0dbd0c8", "temporal-codec:s24435f531da0", "temporal-api:s21d7cb2affbe", "temporal-api:sdffc315eef58", "temporal-server:s249327d2511c", "temporal-server:s14f6fef761a5", "temporal-rolling:s2aceeb5d0435"], "status": "REASONED"},
    "temporal-ports": {"text": "Frontend gRPC uses 7233 and the Web UI 8233 in the cited CLI server reference.", "components": ["temporal-rolling"], "sources": ["temporal-rolling:s12f2c64ad396"], "status": "REASONED"},
    "flower-bind": {"text": "Flower defaults to wildcard address and 5555 unless Unix socket, FLOWER_ variables or implicit working-directory flowerconfig.py override. Guide advice: bind loopback explicitly.", "components": ["flower", "tornado"], "sources": ["flower:s25760fae7152", "flower:s1f72a8415337", "flower:s4dd518442b7f", "flower:s4e49ebc71dc1", "tornado:sc503b4425831"], "status": "REASONED"},
    "flower-api": {"text": "Authentication defaults off; unauthenticated HTTP API is disabled unless FLOWER_UNAUTHENTICATED_API=true, which must not be mistaken for dashboard protection; at v2.2.0 it also allows any-origin CORS.", "components": ["flower-rolling", "flower"], "sources": ["flower-rolling:sb1ba69f79c9b", "flower:sde1d63f80212", "flower:se8205c45d58a", "flower:sd30e9a154fb3"], "status": "REASONED"},
    "flower-basic": {"text": "Basic auth uses a comma-separated credential list; supply it through FLOWER_BASIC_AUTH or protected config rather than argv and retain private TLS fronting.", "components": ["flower-rolling"], "sources": ["flower-rolling:sb1ba69f79c9b"], "status": "REASONED"},
    "flower-oauth": {"text": "OAuth needs handler, client key/secret, redirect and --auth allowed emails (exact, pipe-separated list, or one local-part .* wildcard; startup fails only on more than one *, a * with |, or a * after the last @ (or anywhere, when the value has no @)). Guide advice: protect the secret outside argv and prefer an MFA-enforcing provider.", "components": ["flower-rolling", "flower"], "sources": ["flower-rolling:sb1ba69f79c9b", "flower:sf695595bb713", "flower:s9c21cbbf7fe2"], "status": "REASONED"},
    "flower-socket": {"text": "Flower passes fixed mode 0777; Tornado removes/recreates filesystem sockets on startup, so chmod does not persist. Abstract sockets have no filesystem permission boundary.", "components": ["flower", "tornado", "linux"], "sources": ["flower:s0fe6c77e9c9d", "tornado:s737c51cccd00", "linux:s8ffd93b0efa4"], "status": "REASONED"},
    "flower-directory": {"text": "Guide advice: restrict socket directory search with Flower ownership, proxy-only group, mode 0750 and no outsider ACL. Directory access is essential because socket mode permits writes.", "components": ["linux"], "sources": ["linux:sfb53d2819cd0", "linux:s8ffd93b0efa4", "linux:s31f41c54750c"], "status": "REASONED"},
    "flower-capabilities": {"text": "Applicable DAC capabilities bypass directory search checks; Docker defaults include CAP_DAC_OVERRIDE, while user namespaces and idmapped mounts change identity interpretation.", "components": ["linux", "docker"], "sources": ["linux:s3cf3d5be0f64", "linux:sa5ccbfea6e16", "docker:s1f268e247a1f"], "status": "REASONED"},
    "flower-runtime-dir": {"text": "Reapply directory owner/group/mode on creation: /run is cleared at boot and RuntimeDirectory defaults 0755 unless RuntimeDirectoryMode overrides it.", "components": ["systemd", "fhs"], "sources": ["systemd:s48ece26c16d3", "fhs:seafd8219f367"], "status": "REASONED"},
    "flower-numeric-ids": {"text": "A proxy sharing the socket directory must hold the required numeric group after namespace/mount mappings; names alone do not establish access.", "components": ["linux"], "sources": ["linux:s3cf3d5be0f64", "linux:sa5ccbfea6e16"], "status": "REASONED"},
    "argo-bind": {"text": "Argo Server binds wildcard :2746 with host-dependent IPv4/IPv6 support and no bind-address flag.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s262098553d2f", "argo-four:s774215022573", "argo-three:sbddb9f07a301", "argo-four:s0f074a9ac21e"], "status": "REASONED"},
    "argo-defaults": {"text": "Both tags default secure=true, auth-mode=client and hsts=true; flags and ARGO_ environment equivalents can override.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s262098553d2f", "argo-four:s774215022573"], "status": "REASONED"},
    "argo-client": {"text": "Client mode uses caller Kubernetes credentials/RBAC; v4.1.4 validates via SelfSubjectReview and requires Kubernetes 1.28+.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s2ca4f14c3164", "argo-four:sb284f93cde9c", "argo-four:s0871a1dd9b13"], "status": "REASONED"},
    "argo-quickstart": {"text": "Both tags' minimal/mysql/postgres quick-starts enable server plus client mode while retaining TLS; v4.1.4 telemetry does too. Anonymous callers inherit server permissions.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:sfbb904619bfa", "argo-four:sa7b9db8384be", "argo-four:s79648b46d3f5", "argo-three:s862033e52c9b", "argo-three:s73e9beeef775", "argo-three:s476ff15db454", "argo-three:s262098553d2f", "argo-three:s49cdaf0691c0", "argo-three:s2ca4f14c3164", "argo-four:s6c08a5f34f2c", "argo-four:sa0bf6187d1db", "argo-four:s31f4a149576b", "argo-four:s774215022573", "argo-four:s4613c15c72af", "argo-four:sb284f93cde9c"], "status": "REASONED"},
    "argo-quickstart-rbac": {"text": "Quick-start binds cluster-wide workflow/template and Secret get/create permissions, plus cluster-workflow-template rights; it is demo-only.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s0ac72aa1a86c", "argo-four:sd2706d04971d", "argo-three:s1689f25010be", "argo-four:sd920da4ad4b7", "argo-three:sa4b2fa875915", "argo-three:s48db5ba07d23", "argo-four:s3be9b03e29be", "argo-four:sc263bd937cf0"], "status": "REASONED"},
    "argo-installs": {"text": "Traced install inputs keep client auth/TLS with cluster-wide server RBAC; namespace-install adds --namespaced and namespace RBAC. Generated install YAML was absent.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:sf0c3a52d3302", "argo-four:s144b824252c1", "argo-three:sfdcdf614ee37", "argo-four:s51645bfbc47c", "argo-three:sc7ca3a37b16c", "argo-four:s5188f6f2efbb", "argo-three:s262098553d2f", "argo-three:s0ac72aa1a86c", "argo-three:sa4b2fa875915", "argo-three:se3ffdf2973a6", "argo-three:sb901e7f87b54", "argo-four:s774215022573", "argo-four:sd2706d04971d", "argo-four:s3be9b03e29be", "argo-four:s1b134f96428f", "argo-four:s2418ee1aa49d"], "status": "REASONED"},
    "argo-service": {"text": "Base Service omits type, defaulting to ClusterIP, and maps 2746 to 2746; this does not authenticate reachable callers.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s01f102470d97", "argo-four:s639e9fe0024e"], "status": "REASONED"},
    "argo-fallback": {"text": "Guide advice: remove server auth mode. Adding client/SSO does not prevent anonymous fallback to server credentials; local mode uses the server kubeconfig.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s49cdaf0691c0", "argo-four:s4613c15c72af", "argo-three:s2ca4f14c3164", "argo-four:sb284f93cde9c", "argo-four:s0871a1dd9b13", "argo-three:s49a8855b6da2"], "status": "REASONED"},
    "argo-sso": {"text": "Enable sso.rbac.enabled and map groups to narrow ServiceAccounts through rbac-rule/precedence; without SSO RBAC, authenticated users share server permissions.", "components": ["argo-docs", "argo-three", "argo-four"], "sources": ["argo-docs:s9898d4653a47", "argo-three:s2ca4f14c3164", "argo-four:sb284f93cde9c"], "status": "REASONED"},
    "argo-secrets": {"text": "Store SSO OAuth credentials in referenced Kubernetes Secrets, as the Argo SSO page instructs. Guide advice: supply API tokens through protected input, not argv.", "components": ["argo-docs"], "sources": ["argo-docs:s9898d4653a47", "argo-docs:s96145eacf345"], "status": "REASONED"},
    "argo-tls": {"text": "Guide advice: keep TLS enabled with a trusted certificate Secret. No name generates a self-signed certificate, failed named-Secret loading fails startup, secure=false is plaintext and defeats HSTS.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:sdb4a0c18b7c6", "argo-four:s0b16f1ac50df", "argo-three:s36759aec55fa", "argo-four:sa120f74372eb"], "status": "REASONED"},
    "argo-metrics": {"text": "/metrics shares the server listener and auth gate unless ARGO_SERVER_METRICS_AUTH=false; server mode also admits anonymous metrics.", "components": ["argo-three", "argo-four"], "sources": ["argo-three:s36759aec55fa", "argo-four:sa120f74372eb", "argo-three:s49cdaf0691c0", "argo-three:s2ca4f14c3164", "argo-four:s4613c15c72af", "argo-four:sb284f93cde9c", "argo-three:s64e74b0dbe95", "argo-four:se758d83aaf1f"], "status": "REASONED"},
    "argo-network": {"text": "Keep 2746 private behind authenticated HTTPS; restrict direct Pod/Service access and scope server, SSO and execution-account permissions. Workflow submission permits arbitrary containers unless constrained.", "components": ["argo-docs"], "sources": ["argo-docs:s6c8e78288632"], "status": "REASONED"},
    "verify-inventory": {"text": "ss inventories only the current namespace, not publication, routing or authentication. Guide advice: inspect publications and external reachability separately.", "components": ["flower", "argo-three", "iproute2", "network-namespaces", "prefect-rolling"], "sources": ["prefect-rolling:sbe64d51110a2", "flower:s25760fae7152", "argo-three:sbddb9f07a301", "iproute2:s6cc7f285a0c7", "network-namespaces:s427c923e346f", "iproute2:s9fa9a260f1de"], "status": "REASONED", "verify": [1]},
    "verify-prefect": {"text": "Anonymous POST /api/flows/filter returning a JSON list is exposed; fixed is 401 with an authorized list on the same origin. Health/ready GET exemptions are version-dependent.", "components": ["prefect", "prefect-source", "prefect-rolling"], "sources": ["prefect:s12416d1a0d69", "prefect-source:sd475344e04ce", "prefect-source:s573bd56bf750", "prefect-rolling:s0ef73a227667"], "status": "REASONED", "verify": [2]},
    "verify-dagster": {"text": "Dagster 1.13.24 routes /graphql over HTTP GET and POST and over WebSocket, and its build_middleware() adds no authentication. This guide reads a RepositoryConnection from /graphql as a read, including empty nodes; GraphQL/transport errors are inconclusive. Guide advice: test proxy authentication and origin isolation separately.", "components": ["dagster", "dagster-rolling"], "sources": ["dagster:sf751886ecbdd", "dagster:s1fb740d34a69", "dagster:s9e0d6cad1a6f", "dagster-rolling:sb623df76a5b1"], "status": "REASONED", "verify": [3]},
    "verify-airflow": {"text": "A 2xx with a nonempty access_token for airflow/airflow is exposed; pair a valid account and anonymous/authenticated API reads at proxy and origin. Airflow 2 uses its own API/auth.", "components": ["airflow-two", "airflow-rolling", "fab-rolling"], "sources": ["fab-rolling:s989f09d05161", "airflow-rolling:s39bfd91c507b", "airflow-two:sb97f3044e215"], "status": "REASONED", "verify": [4]},
    "verify-temporal": {"text": "Credential-free workflow listing on 7233 is exposed. Guide advice: require rejection and a matched authorized call, not health, TLS errors or missing namespaces as proof of auth.", "components": ["temporal-rolling"], "sources": ["temporal-rolling:s06d4f0dbd0c8", "temporal-rolling:s12f2c64ad396"], "status": "REASONED", "verify": [5]},
    "verify-flower": {"text": "Anonymous UI/API should yield Basic 401 or OAuth login redirect, with a valid-session control; API-disabled is not proof the dashboard is protected.", "components": ["flower-rolling"], "sources": ["flower-rolling:sb1ba69f79c9b"], "status": "REASONED", "verify": [6]},
    "verify-socket": {"text": "Directory/socket permissions, outsider denial, reboot persistence and container numeric IDs remain reasoned; no socket or Flower process ran.", "components": ["flower", "linux"], "sources": ["flower:s0fe6c77e9c9d", "linux:s31f41c54750c", "linux:s08902025e5f9", "linux:sa0d3793fabb7"], "status": "REASONED", "verify": [7]},
    "flower-stat-run": {"text": "Tmpfs directory-only stat distinguished 0755 and 0750; the 0750 directory initially had only base ACL entries.", "components": ["linux"], "sources": ["linux:sa0d3793fabb7", "linux:s08902025e5f9"], "status": "DEMONSTRATED", "evidence": "`stat -c '%a %U:%G %u:%g %n'` printed `755` for a directory created with mode `0755` and `750` for one created with `0750`; `getfacl -p` on the `0750` directory listed only `user::rwx`, `group::r-x` and `other::---`."},
    "flower-acl-run": {"text": "A named nobody search ACL remained invisible in stat mode 750; ls and getfacl exposed the entry.", "components": ["linux"], "sources": ["linux:s31f41c54750c", "linux:s08902025e5f9"], "status": "DEMONSTRATED", "evidence": "After `setfacl -m u:nobody:--x` on the `0750` directory, `stat` still printed `750`. Only the trailing `+` in `ls -ld` and getfacl's `user:nobody:--x` line showed the named entry."},
    "flower-mask-run": {"text": "Changing the ACL mask hid named search permission; chmod 0750 restored its reported effectiveness. Access as nobody was not tested.", "components": ["linux"], "sources": ["linux:s31f41c54750c", "linux:s08902025e5f9"], "status": "DEMONSTRATED", "evidence": "After `setfacl -m m::r--`, getfacl printed `user:nobody:--x` with `#effective:---`. While masked, `stat` printed `740`."},
    "verify-argo": {"text": "Anonymous workflow JSON is exposed when server RBAC permits; missing tokens should yield 401 without server mode. A 403 alone is inconclusive; pair authorized 200 and inspect auth modes.", "components": ["argo-three", "argo-four", "argo-docs"], "sources": ["argo-three:s49cdaf0691c0", "argo-four:s4613c15c72af", "argo-docs:s96145eacf345", "argo-three:s2ca4f14c3164", "argo-four:sb284f93cde9c"], "status": "REASONED", "verify": [8]},
    "verify-origin": {"text": "Any HTTP response from the origin at an untrusted vantage proves publication. Guide advice: use the same responding allowed origin as control and treat connection errors/timeouts as inconclusive.", "components": ["airflow", "argo-docs"], "sources": ["airflow:s55304603acf9", "argo-docs:s6c8e78288632"], "status": "REASONED", "verify": [9]}
  }
}
````
<!-- version-basis:end -->
