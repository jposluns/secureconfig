# Instant API backends: Strapi, Directus, Hasura, and PostgREST

Strapi, Directus, Hasura and PostgREST are backend tools that give apps a generated API over your database. This guide helps your AI assistant configure each securely, including Strapi and Directus admins created privately, Hasura's admin secret set, PostgREST's role grants kept narrow, and secrets kept out of committed files.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/headless-cms-instant-api.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Strapi Users and Permissions source v5.58.0, Directus listener source v12.7.0, Directus quickstart 12.0.2, Directus TFA-enforcement fix minimum v12.5.0, Directus telemetry and environment-casting source v12.7.0, Hasura quickstart image 2.46.0, Hasura authentication-status minimum 2.48.0, and PostgREST listener source v16.4; 6 further sources carry no recorded version. Metadata reviewed 2026-12-19; documentation checked September 2026. The guide records 49 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

These tools turn a database or a schema into a ready-made API with little or no code, which is
exactly why AI-assisted projects reach for them. That convenience is also the exposure: one
misconfiguration can put the whole datastore on the internet, and it happens two different ways
here. Strapi and Directus keep their data API closed until you open it, so their risk is the admin
and bootstrap surface, an admin account or a stored credential claimed before you claimed it. Hasura
and PostgREST instead expose whatever a single control allows, an unset admin secret or the grants
held by one database role, and both bind to every interface by default. All four read the secrets
that gate them, admin passwords, API tokens, or the signing keys that mint sessions and tokens, from
environment variables, so a committed Compose file or `.env` is the leak they share. Firebase, Supabase,
PocketBase and Appwrite are the same class from the other direction
([firebase-supabase.md](firebase-supabase.md), [pocketbase.md](pocketbase.md)).

## Strapi

Register the first administrator before the instance is reachable by anyone else. Strapi ships no
default admin password: the first visitor to the admin panel completes a form and becomes the first
administrator, so an admin panel left open to the internet before you register can be claimed by
whoever reaches it first. The server's documented default host is `localhost`, but the generated server
configuration sets `host: env('HOST', '0.0.0.0')`, so it listens on
every interface. Keep the admin panel off the public network until you have registered: on a bare
host set `HOST` to `127.0.0.1` for the bootstrap step; in a container leave the app bound inside the
container and publish its port only to the host loopback (`127.0.0.1:1337:1337`) or firewall it,
because setting the container's own `HOST` to `127.0.0.1` makes the published port unreachable. Only
then expose it, and expose only the intended public API routes: keep the admin panel (`/admin` by default) and
its backend management routes behind a VPN or an access proxy that enforces MFA, since hiding the admin path
does not protect its backend routes. Strapi ships no native multi-factor authentication for the admin panel;
where Strapi SSO is available, require MFA at the identity provider and close local-login bypasses for those
administrator roles ([fronting-auth.md](fronting-auth.md), [mfa.md](mfa.md)).

The data API itself is closed by default. Strapi's documentation states that "all content types are
private by default and need to be either made public or queries need to be authenticated with the
proper permissions", so an unauthenticated request assumes the Public role, which reaches no content
type until an administrator grants it (a denied request returns `403 Forbidden`). Two exposures
remain. Uploaded files are not covered by that default: Strapi serves the Media Library through a
static file middleware based on `koa-static`, which does not authenticate, so files stored with the
default local provider are public even while every content type is private; keep confidential files
out of it or serve them from access-controlled storage. Unless public registration is required, disable end-user sign-up in Settings > Users & Permissions plugin >
Advanced Settings > Enable sign-ups, which controls `POST /api/auth/local/register`. In v5.58.0, the plugin
initializes absent advanced settings with `allow_register: true` and `default_role: 'authenticated'`; this guide's assessment is that an existing project's stored setting and other releases require separate verification. If registration is intentional, review
the configured Default role and its permissions rather than assuming a registered user has only the access you
intended; new end users receive the configured Default role, so review that role's actual permissions before enabling registration.

Strapi also pre-generates Full access and Read-only Content API tokens. Review them under Settings > API
Tokens, delete unused ones, and give any you keep a finite lifetime; a Read-only token still permits `find` and
`findOne`, so use Custom permissions when access must be limited to particular endpoints. These Content API
tokens are separate credentials from administrator tokens, and closing the Public role does not revoke them.

Set unique, randomized values for the application secrets Strapi reads from the environment; the
server configuration documents `APP_KEYS` (the session signing keys), the admin-panel
configuration adds `ADMIN_JWT_SECRET`, `API_TOKEN_SALT` and `TRANSFER_TOKEN_SALT`, and the Users and
Permissions plugin configuration adds `JWT_SECRET`. Protect `ENCRYPTION_KEY` too where it is configured for stored-token encryption. A copied example `.env` lets
anyone holding the signing keys forge sessions or JWTs (the API token salts are not themselves bearer tokens);
store these values as [secrets.md](secrets.md) describes, never in the repository or a client bundle, and rotate
and revoke any that leak.
If the optional GraphQL plugin is installed it exposes `/graphql` with `shadowCRUD` generating queries and
mutations, and it passes Apollo options through `graphql.config.apolloServer`; Apollo enables introspection
unless `NODE_ENV=production`, so set `graphql.config.apolloServer.introspection` and `graphql.config.landingPage`
to `false` when schema browsing is unnecessary. Those settings do not replace resolver authorization. Strapi
terminates no TLS of its own, so front it per [nginx.md](nginx.md) or [caddy.md](caddy.md) and
[fronting-auth.md](fronting-auth.md).

## Directus

Directus supports bootstrap credentials through `ADMIN_EMAIL` and `ADMIN_PASSWORD`, with an optional
`ADMIN_TOKEN` static API token carrying that admin's full rights that does not expire; its current 12.0.2
quickstart also offers browser onboarding for the first administrator. Keep a fresh instance private until an
operator-controlled administrator has been created and verified, rather than assuming that omitting the
environment variables makes bootstrap inaccessible. Because every one of these arrives through the environment,
a committed Compose file or `.env` is an admin-credential leak; set unique operator-controlled values
before first boot and store them per [secrets.md](secrets.md). Set `SECRET` to a unique, cryptographically
random value stored through your secret manager as well: it signs the sessions and access tokens Directus
mints, so a value copied from an example Compose file lets anyone holding it forge tokens, and if omitted
Directus generates a random value that does not persist consistently across restarts or replicas. Behind HTTPS,
set `SESSION_COOKIE_SECURE=true` and `REFRESH_TOKEN_COOKIE_SECURE=true`; both default to `false`. Leave
`ADMIN_TOKEN` unset unless a
machine genuinely needs a static token, prefer a scoped credential where one is needed
([machine-auth.md](machine-auth.md)), and require two-factor authentication on administrator accounts
(a static token still works independently of an interactive login, so treat it as the more dangerous
credential). Where you rely on a policy that enforces 2FA, run Directus v12.5.0 or later: before it, login set
the claim that requires 2FA setup only from policies attached to the user's own role, so a user without 2FA
configured whose enforcing policy came from a parent role or was assigned directly to the user could log in
without being asked to set it up (pull request #28176). From v12.5.0 enforcement follows the user's effective
policies, and the v12.5.0 release notes say a policy with an IP allow list is now accounted for when enforcing
2FA within the allowed range, which this guide reads as no 2FA requirement from that policy for a login from
outside that range; confirm that every administrator account has 2FA configured rather than relying on the policy
alone. The same release validates policy `ip_access` and `IMPORT_IP_DENY_LIST` values more strictly (pull request
#28243), and its notes say a policy that already stores a malformed subnet such as `10.0.0.0/ 24` fails every
request for users with that policy, so check stored IP allow lists before upgrading (the deny list is covered under
"Across all four" below).

Access for unauthenticated callers is closed by default: Directus documents that "all public
permissions are off by default", so the Public role and policy reach no collection until an
administrator enables it. The real exposures are therefore the bootstrap credentials above and any
grant an operator later adds to the Public policy, including file read permissions that make items
served at `/assets` reachable; review those grants rather than assuming the default still holds. The storage rule is to protect the
underlying upload directory or object-storage bucket too, because a public storage URL can bypass Directus asset
permissions (grant upload, import, update and delete separately from read). Directus registration is disabled by
default; leave it off unless required, and note that its registration flow returns an empty `204` regardless of
outcome, so a response alone is not proof an account was rejected. GraphQL introspection is enabled by default
(`GRAPHQL_INTROSPECTION=true`); set it to `false` when schema discovery is unnecessary, reviewing GraphQL under
the same roles and policies as REST. Directus listens on `HOST`, default `0.0.0.0`, and port `8055` (defaults as
of v12.7.0; a `UNIX_SOCKET_PATH` naming a socket path replaces both) and serves the Data Studio (`/` redirects to
`/admin`); on a bare host set `HOST=127.0.0.1`, in Docker publish
`127.0.0.1:8055:8055` or use an unpublished private network. The Directus administration rule is to protect administration after bootstrap
(setting `SERVE_APP=false` hides the Studio but does not replace API authorization). From v12.7.0 a boolean
variable accepts only `true`, `false`, `1` or `0` in any letter case, and any other value logs a warning and falls
back to the default, which serves the Studio; the v12.7.0 release notes say some variables earlier treated any
non-empty value, such as `SERVE_APP=FALSE`, as enabled, so on an earlier release confirm that `/admin` no longer
serves the Studio. Directus serves no TLS itself,
so terminate it in front per [nginx.md](nginx.md) or [caddy.md](caddy.md) and [fronting-auth.md](fronting-auth.md).

## Hasura (GraphQL Engine v2, self-hosted)

Set `HASURA_GRAPHQL_ADMIN_SECRET`. With no admin secret configured, the GraphQL API (and the console,
where it is enabled) is reachable by anyone with full administrative rights: the vendor's own guidance
is to set the secret so "your GraphQL endpoint and the Hasura Console are not publicly accessible".
The admin secret grants "full admin rights", so it is a bearer credential that must never be
embedded or distributed in an end-user application, a public bundle, or browser code delivered to
untrusted users ([secrets.md](secrets.md)). The engine binds to every interface by
default (`HASURA_GRAPHQL_SERVER_HOST` defaults to `*`, on port 8080); set it to `127.0.0.1` for a
host-local deployment or keep the published port off the public interface. Hasura terminates no TLS
of its own, so front it per [nginx.md](nginx.md) or [caddy.md](caddy.md).

Two defaults are worth knowing. The server binary ships with the console off
(`HASURA_GRAPHQL_ENABLE_CONSOLE` defaults to `false`, and it is served on `/` and `/console` when
enabled), but the vendor's quickstart Compose file turns it on, so a stack started from that file
serves the console until you set it back to `false`; keep `HASURA_GRAPHQL_DEV_MODE` at `false` in
production as well. That same quickstart Compose also publishes a separate data-connector agent on
port 8081 and carries literal PostgreSQL credentials, so treat 8081 as another listener to keep off
the public interface and replace those credentials. And `HASURA_GRAPHQL_ENABLED_APIS` defaults to
`metadata, graphql, pgdump, config`, so the metadata, pgdump and config APIs are served alongside
GraphQL; once the admin secret is set they require it, but narrow the list if your deployment does
not use them. Leave `HASURA_GRAPHQL_UNAUTHORIZED_ROLE` unset unless anonymous access is intended,
since setting it defines what an unauthenticated caller may do. Hasura also enables GraphQL introspection by
default; the documented per-role control to disable it is a self-hosted Enterprise feature, so do not assume
Community Edition can turn it off, and authenticate access and review each role's schema and data permissions
regardless. Client applications should use scoped JWT or webhook authentication, never the admin secret.

## PostgREST

PostgREST's access control is not one of its own flags: it is the PostgreSQL `GRANT` and `REVOKE`
statements on the roles it uses, so its posture is only as tight as the database privileges behind it
([postgresql.md](postgresql.md)). A request with no JSON Web Token runs as the role named by
`db-anon-role` (`PGRST_DB_ANON_ROLE`); that role has no default, and when it is unset an
unauthenticated request is refused with `PGRST302` (HTTP 401). A token that is present but does not
verify is rejected rather than downgraded to the anonymous role: a malformed or bad-signature token
returns `PGRST301` (HTTP 401) and an expired token or one failing claims validation returns `PGRST303`
(HTTP 401).

For a private API, leave `db-anon-role` unset. Where anonymous access is intended, point it at a
dedicated `NOLOGIN` role whose grants are enumerated and minimal, never a broad or superuser-adjacent
role, because whatever that role can read or write is what the internet can. The role-audit rule is to audit the
authenticator and authenticated roles the same way wherever anonymous access is intended (function
`EXECUTE` defaults to `PUBLIC`, and
`SECURITY DEFINER` functions and owner-privileged views can widen access beyond the table grants). Set
`db-schemas` to a schema built for the API rather than leaving it at its default of `public`. Note
that PostgREST serves an OpenAPI description at the root path whose contents follow the requesting
role's privileges by default, so a broad anonymous role also broadens what an unauthenticated caller
can enumerate. Set `jwt-secret` (`PGRST_JWT_SECRET`) to a cryptographically random value of at least 32
characters; if a token is sent while it is unset, the request fails with `PGRST300` (HTTP 500). The
server binds to every IPv4 interface by default (`server-host` defaults to `!4`, on port 3000, as of v16.4), so set
`server-host` to `127.0.0.1` for a host-local deployment or keep the port off the public interface;
the optional admin server (`admin-server-port`) defaults to that same host (an `admin-server-host` can override it), so account for it too.
PostgREST terminates no TLS itself; front it per [nginx.md](nginx.md) or [caddy.md](caddy.md).

## Across all four

Three of the four call outward on demand (Strapi webhooks, Directus Flows, Hasura event triggers, Actions and
remote schemas). PostgREST makes every function in the exposed schema that the active database role can access
executable under `/rpc`, and this guide infers that such a function can reach a network only through an installed
extension, an untrusted procedural language, a privileged COPY TO PROGRAM or similar. The egress rule is therefore to restrict each
service's outbound access to the destinations that service needs and block cloud metadata, loopback, link-local and unrelated
private networks, applying the restriction after DNS resolution and across redirects ([egress-metadata.md](egress-metadata.md)).
Directus documents an `IMPORT_IP_DENY_LIST` defaulting to `0.0.0.0,169.254.169.254`, but that import-specific
control is not evidence that every extension or Flow is equally constrained. That default does not survive an
empty value from v12.7.0: its release notes say an empty list value (`KEY=""` in a `.env` file, or `KEY=` in the
process environment) is now kept instead of falling back to the default. `IMPORT_IP_DENY_LIST` is such a list,
so this guide infers that an empty value from v12.7.0 drops the `169.254.169.254` metadata block for imports;
leave it unset or list the addresses to deny, and never set it empty. From v12.5.0 its values are also validated
more strictly (pull request #28243), and the release notes say a subnet with a malformed prefix such as
`10.0.0.0/ 24` or `10.0.0.0/+24` is no longer accepted, so check a custom `IMPORT_IP_DENY_LIST` value before
upgrading. Those notes give a consequence only for policies, so whether a malformed deny-list entry makes Directus
refuse to start, fall back to the default or drop the entry is not settled here. The v12.6.1 release notes also record a
fix for sandbox request URL scope validation not being applied to redirect destinations (pull request #28457),
so do not take an extension's sandbox scope as the redirect control on an earlier release. Directus also sends
telemetry and compliance reports by default, and `TELEMETRY` defaults to `true` at v12.7.0; whether setting it to
`false` also stops compliance reports is not settled here. From v12.6.0 both go to `telemetry.directus.com`
rather than `telemetry.directus.io`, and the v12.6.0 release notes tell a deployment that restricts outbound
traffic to allow that host before upgrading, since otherwise reporting fails without logging an error. Allow
`telemetry.directus.com` in the egress policy or block it deliberately. Store database passwords and
credential-bearing connection strings per [secrets.md](secrets.md), including backups and exported
configuration; give each service a dedicated database account with only the privileges it needs, keep the
database listener private, and for a remote database require encrypted transport with server-certificate
verification (frontend HTTPS does not secure the database connection). Require MFA for human administration
throughout: an MFA-enforcing proxy or SSO for Strapi, enforced administrator 2FA for Directus on v12.5.0 or later, and MFA at the
identity provider or access boundary for Hasura and PostgREST, since an admin secret or bearer JWT is not itself
a second factor; give machine credentials their own scope, expiry and revocation ([mfa.md](mfa.md),
[machine-auth.md](machine-auth.md)).

## Verify

REASONED: this overview and paired canary procedure; a live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The earlier runtime-absence sentence is an unverified authoring note; this review makes no runtime-availability claim. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected. Stubbed GET and POST fixtures printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called curl twice and exited 0; these are synthetic, not live authorization results. The placeholder and example.com/.net/.org fixtures printed "substitute your own canary URL inside the quotes; not probing"; non-HTTPS printed "use an https:// URL; not probing"; omitted set -- printed "paste the whole block, including its set -- line; not probing"; wrong argument count printed "the set -- line needs a URL and a JSON body (empty for GET); not probing". Empty or control-character control headers printed "supply a valid control header without control characters; not probing"; control-character or placeholder negative headers printed "supply a negative header without control characters, or leave it empty; not probing". Failed input printed "header input failed; not probing"; readonly CMS_PROBE_HEADER printed "cannot clear CMS header variables in this shell; not probing"; readonly IFS printed "a readonly IFS is set in this shell; not probing". Each guard exited 2 with zero curl calls. A stubbed curl failure printed "AUTHORIZED CONTROL", made one call and exited 2. The bash -n, ShellCheck and stub runs recorded here covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The failed header input above, which exited with status 2 in that earlier form, was not re-run on the current form, which exits with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Python parsed the Hasura table JSON. Exposed Public-role or anonymous read grants return the canary with the authorized control also succeeding; fixed Strapi and Directus responses are explicit permission denials with authorized canary controls, fixed Hasura is an admin-secret-required JSON error with HTTP 200 by default and an authorized canary, and fixed PostgREST without db-anon-role is 401 PGRST302 with an authorized canary. Empty or filtered anonymous results are inconclusive. These expectations follow the guide's cited Strapi Users and Permissions, public role and sign-up (rolling documentation, checked September 2026), Strapi REST API, content types private by default (rolling documentation, checked September 2026), Directus access control (public permissions off by default) and Directus error codes (authentication versus permission failures) entries. These expectations also follow the guide's cited Hasura securing the GraphQL endpoint, Hasura Community Edition 2.48.0 release notes (`HASURA_GRAPHQL_PRESERVE_401_ERRORS`), PostgREST authentication and roles and PostgREST error codes (PGRST300 to PGRST303) entries. Each probe below is REASONED, not demonstrated: the authoring environment has no container runtime, so none was
stood up in its exposed and fixed states. Each names its expected exposed and fixed result so it discriminates
when run against a live instance, based on the cited vendor documentation. Give each tool a harmless canary
record whose one field reads `secureconfig-canary`, use curl 7.75.0 or later, and run the paired block once per
applicable endpoint: it sends the same URL and body twice, first with a valid credential and then anonymously,
so the authorized control proves the origin is the service and the canary exists before an application denial
can count as protection. Use a fresh, trusted shell. Enter the authorized header at the block's hidden prompt
(`Authorization: Bearer ...` for Strapi, Directus and PostgREST, or `X-Hasura-Admin-Secret: ...` for Hasura);
press Enter at the negative-header prompt for the anonymous test. Paste each header alone at its hidden prompt: a multi-line paste feeds every line after the first to the next prompt or to your shell, which runs it. Both headers stay in unexported subshell
variables and reach curl on stdin, never in argv or pasted commands, keeping the prompted values out of
shell history; the block's `set +x` keeps them out of `set -x` tracing. Inherited values are discarded; the
variables are unset after use and the subshell contains early exits. This does not hide credentials from the
account owner or root. Treat an empty result, a missing route, an unrelated error, an HTML page, a TLS error, or a timeout as inconclusive,
never as the fixed state. Substitute your own host for the `example.com` placeholder.

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check.

| Tool | Path appended to the deployment's HTTPS origin | JSON body | Expected private-state negative | Marking |
|---|---|---|---|---|
| Strapi | `/api/secureconfig-probes?filters[marker][$eq]=secureconfig-canary&fields[0]=marker` | empty | permission denial, normally 403 | REASONED: this Strapi row; a live Strapi stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected; a scratch curl-stub GET fixture printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called the stub twice and exited 0. That bash -n, ShellCheck and stub run covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Exposed Public-role read permission returns the canary anonymously; fixed permission denial, normally 403, rejects the anonymous request while the authorized control returns the canary. Empty or filtered results are inconclusive. Per the guide's cited Strapi Users and Permissions, public role and sign-up (rolling documentation, checked September 2026) and Strapi REST API, content types private by default (rolling documentation, checked September 2026) entries. |
| Directus | `/items/secureconfig_probe?filter[marker][_eq]=secureconfig-canary&fields=marker` | empty | 403 with `FORBIDDEN` | REASONED: this Directus row; a live Directus stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected; a scratch curl-stub GET fixture printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called the stub twice and exited 0. That bash -n, ShellCheck and stub run covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Exposed Public access returns the canary anonymously; fixed permissions return 403 with `FORBIDDEN` while the authorized control returns the canary. Empty or filtered results are inconclusive. Per the guide's cited Directus access control (public permissions off by default) and Directus error codes (authentication versus permission failures) entries. |
| Hasura | `/v1/graphql` | `{"query":"query { secureconfig_probe(where: {marker: {_eq: \"secureconfig-canary\"}}) { marker } }"}` | admin-secret-required JSON error | REASONED: this Hasura row; a live Hasura stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected; a scratch curl-stub POST fixture printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called the stub twice and exited 0. That bash -n, ShellCheck and stub run covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Python parsed this row's JSON body. Exposed anonymous access returns the canary; fixed admin-secret enforcement returns an admin-secret-required JSON error with HTTP 200 by default while the authorized control returns the canary. Per the guide's cited Hasura securing the GraphQL endpoint and Hasura Community Edition 2.48.0 release notes (`HASURA_GRAPHQL_PRESERVE_401_ERRORS`) entries. |
| PostgREST | `/secureconfig_probe?select=marker&marker=eq.secureconfig-canary` | empty | 401 with `PGRST302` when the anonymous role is unset | REASONED: this PostgREST row; a live PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected; a scratch curl-stub GET fixture printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called the stub twice and exited 0. That bash -n, ShellCheck and stub run covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Exposed anonymous-role access returns the canary; fixed db-anon-role unset returns 401 with `PGRST302` while the authorized control returns the canary. Per the guide's cited PostgREST authentication and roles, PostgREST configuration reference (db-anon-role, db-schemas, server-host, jwt-secret) and PostgREST error codes (PGRST300 to PGRST303) entries. |

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  { unset -n CMS_PROBE_HEADER CMS_NEGATIVE_HEADER &&
    unset -v CMS_PROBE_HEADER CMS_NEGATIVE_HEADER; } 2>/dev/null ||
    { echo 'cannot clear CMS header variables in this shell; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_CANARY_URL' ''
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not probing'; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo 'the set -- line needs a URL and a JSON body (empty for GET); not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ''|*REPLACE_WITH_*|*example.com*|*example.net*|*example.org*)
      echo 'substitute your own canary URL inside the quotes; not probing'; exit 2 ;;
    https://*) ;;
    *) echo 'use an https:// URL; not probing'; exit 2 ;;
  esac
  command -v curl >/dev/null || { echo 'curl is not installed here; not probing'; exit 2; }
  IFS= read -r -s -p 'Authorized header (input hidden): ' CMS_PROBE_HEADER ||
    { echo 'header input failed; not probing'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the authorized header, a whole request header line read at a hidden prompt that its own case checks for control characters and that reaches curl only on stdin through --header @-, so it cannot change the URL curl requests
  case "$CMS_PROBE_HEADER" in
    ''|*REPLACE_WITH_*|*[[:cntrl:]]*) echo 'supply a valid control header without control characters; not probing'; exit 2 ;;
  esac
  IFS= read -r -s -p 'Negative header (empty for anonymous, input hidden): ' CMS_NEGATIVE_HEADER ||
    { echo 'header input failed; not probing'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the negative header, empty or a whole request header line read at a hidden prompt that its own case checks for control characters and that reaches curl only on stdin through --header @-, so it cannot change the URL curl requests
  case "$CMS_NEGATIVE_HEADER" in
    *REPLACE_WITH_*|*[[:cntrl:]]*) echo 'supply a negative header without control characters, or leave it empty; not probing'; exit 2 ;;
  esac
  printf '%s\n' 'AUTHORIZED CONTROL (must return the canary):'
  if [ -z "$2" ]; then
    printf '%s\n' "$CMS_PROBE_HEADER" |
      curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
        --header @- "$1" || exit 3
  else
    printf '%s\n' "$CMS_PROBE_HEADER" |
      curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -H 'Content-Type: application/json' --data-raw "$2" \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
        --header @- "$1" || exit 3
  fi
  unset -v CMS_PROBE_HEADER
  printf '%s\n' 'NEGATIVE (anonymous when the negative-header prompt was empty):'
  if [ -z "$2" ]; then
    printf '%s\n' "${CMS_NEGATIVE_HEADER-}" |
      curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
        --header @- "$1" || exit 3
  else
    printf '%s\n' "${CMS_NEGATIVE_HEADER-}" |
      curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -H 'Content-Type: application/json' --data-raw "$2" \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
        --header @- "$1" || exit 3
  fi
  unset -v CMS_NEGATIVE_HEADER
  printf '%s\n' 'Requests done; compare both bodies. Exit 0 is not a security verdict.'
)
```

REASONED: preceding block; full paired canary, token and credential-retirement probe, including argument guards, header prompts, authorized and negative requests and interpretation; this probe needs exposed and fixed service fixtures. A live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. An earlier authoring note named no container runtime; this review did not check runtime availability. This paragraph records the paired block's expected exposed and fixed outcomes, its cited Sources entries, its bash -n and ShellCheck results, the Hasura JSON parse and all its scratch guard, GET, POST and curl-failure stub results; the next paragraph records the credential-retirement outcomes and their cited Sources entries. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected. Stubbed GET and POST fixtures printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called curl twice and exited 0; these are synthetic, not live authorization results. The placeholder and example.com/.net/.org fixtures printed "substitute your own canary URL inside the quotes; not probing"; non-HTTPS printed "use an https:// URL; not probing"; omitted set -- printed "paste the whole block, including its set -- line; not probing"; wrong argument count printed "the set -- line needs a URL and a JSON body (empty for GET); not probing". Empty or control-character control headers printed "supply a valid control header without control characters; not probing"; control-character or placeholder negative headers printed "supply a negative header without control characters, or leave it empty; not probing". Failed input printed "header input failed; not probing"; readonly CMS_PROBE_HEADER printed "cannot clear CMS header variables in this shell; not probing"; readonly IFS printed "a readonly IFS is set in this shell; not probing". Each guard exited 2 with zero curl calls. A stubbed curl failure printed "AUTHORIZED CONTROL", made one call and exited 2. The bash -n, ShellCheck and stub runs recorded here covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The failed header input above, which exited with status 2 in that earlier form, was not re-run on the current form, which exits with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Python parsed the Hasura table JSON. With exposed collection grants, anonymous requests return the canary; fixed Strapi and Directus permissions explicitly deny anonymous access while an authorized control returns the canary. Fixed Hasura returns an admin-secret-required JSON error with HTTP 200 by default while the authorized control returns the canary, and fixed PostgREST returns PGRST302 for no token, PGRST301 for a bad token or PGRST303 for an expired token while a valid control returns the canary. Empty or filtered results are inconclusive. These expectations follow the guide's cited Strapi REST API, content types private by default (rolling documentation, checked September 2026), Strapi Users and Permissions, public role and sign-up (rolling documentation, checked September 2026), Directus access control (public permissions off by default) and Directus error codes (authentication versus permission failures) entries. These expectations also follow the guide's cited Hasura securing the GraphQL endpoint, Hasura Community Edition 2.48.0 release notes (`HASURA_GRAPHQL_PRESERVE_401_ERRORS`), PostgREST authentication and roles and PostgREST error codes (PGRST300 to PGRST303) entries. Read the body, not the bare status. The Strapi and Directus probes only cover the one collection you point them
at, since both deny by default; run them against the collections you actually opened and read the full grant
list in the tool (the Directus access policies, the Strapi role permission matrix). Hasura answers HTTP 200 even
for an authorization error by default (its `HASURA_GRAPHQL_PRESERVE_401_ERRORS` flag, Community Edition 2.48.0
and later, preserves authentication failures as HTTP 401 instead; the quickstart Compose ships 2.46.0), so the
fixed state is the admin-secret-required message in the JSON. For PostgREST, repeat the negative with an
invalid token by entering `Authorization: Bearer not-a-real-jwt` at the negative-header prompt and expect `PGRST301`,
which confirms a bad token is rejected rather than treated as anonymous; a missing or expired token gives
`PGRST302` or `PGRST303`.

REASONED: credential-retirement and administrator-password comparisons; a live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. No deployment credentials or fresh browser session were available. The paired block passed bash -n and ShellCheck 0.11.0 with Bash selected. Stubbed GET and POST fixtures printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called curl twice and exited 0; these are synthetic, not live authorization results. An empty-control fixture printed "supply a valid control header without control characters; not probing", exited 2 and called curl zero times. The bash -n, ShellCheck and stub runs recorded here covered an earlier form of the paired block, whose curl failures exited with status 2; none was re-run on the current form, whose curl failures exit with status 3. The current form adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed; that guard was not run. Exposed old credentials retrieve the canary and an old administrator password logs in; fixed retired credentials fail authentication while a current credential still retrieves the canary, and the old password fails validation while the operator-controlled password still logs in. These expectations follow the guide's cited Strapi API tokens, pre-generated Full access and Read-only tokens, scopes and lifetime (rolling documentation, checked September 2026), Directus static tokens (scope, persistence and management), Directus error codes (authentication versus permission failures), Hasura securing the GraphQL endpoint and PostgREST authentication and roles entries. These expectations also follow the guide's cited Strapi quick start, first administrator (rolling documentation, checked September 2026) and Directus configuration, first admin user (ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_TOKEN; PORT default 8055) entries. A malformed token discriminates nothing about the real credentials, so also test the ones this deployment
actually uses. Repeat the paired request using the old credential after retirement: a deleted Strapi Content API token, a
Directus static token replaced or cleared on the existing user through the Data Studio or Users API, a Hasura
admin secret removed from the running configuration, or an otherwise valid, unexpired canary JWT signed with a
key the verifier no longer accepts. Changing Directus's bootstrap `ADMIN_TOKEN` environment variable alone is
not a rotation procedure for an existing user's token. Enter the old credential's header at the negative-header prompt,
keeping the valid control, origin, path and body unchanged, and require an application authentication failure
attributable to the retired credential; a permission denial, proxy rejection or unrelated error does not
establish revocation. For administrator passwords, use a fresh browser session at the same login origin: the
operator-controlled password must authenticate while the old or copied one fails credential validation, and a
missing OTP, account lockout or proxy denial does not establish that the old password was rejected. There is no
universal default Strapi administrator password or pre-generated token value; confirm the actual bootstrap
values for this deployment.

REASONED: console, introspection, writes, registration, files, MFA and egress in this paragraph; a live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. No isolated dataset, external fetch destination or second-factor identity was available. Both blocks passed bash -n and ShellCheck 0.11.0 with Bash selected; paired scratch curl-stub GET and POST fixtures printed "AUTHORIZED CONTROL", "NEGATIVE" and "Requests done", called curl twice and exited 0; Python parsed the Hasura table and introspection JSON bodies. Those runs covered earlier forms of both blocks, whose curl failures exited with status 2; none was re-run on the current forms, whose curl failures exit with status 3. The current form of the paired block adds a command -v curl guard before its header prompts, which refuses with status 2, with no prompt and no curl call, when curl is not installed. The current form of the direct-origin block adds a command -v curl guard before its request, which refuses with status 2 and no curl call when curl is not installed; neither guard was run. Exposed Hasura console HTML becomes engine JSON not-found after disablement with a working control, per the guide's cited Hasura GraphQL Engine flags reference (SERVER_HOST, ENABLE_CONSOLE, ENABLED_APIS, DEV_MODE, UNAUTHORIZED_ROLE). Exposed introspection schema data becomes introspection-specific rejection while an ordinary permitted query succeeds, per the guide's cited Hasura disable GraphQL introspection (self-hosted Enterprise control) and Strapi GraphQL plugin (endpoint, shadowCRUD, apolloServer, landingPage) (rolling documentation, checked September 2026). Exposed unauthorized writes reach the datastore; fixed create, update, delete, upload and RPC attempts are explicitly denied with no unauthorized state change while authorized controls succeed. These write expectations follow the guide's cited Strapi Users and Permissions, public role and sign-up (rolling documentation, checked September 2026), Directus access control (public permissions off by default), Hasura securing the GraphQL endpoint and PostgREST authentication and roles entries. The PostgREST write and RPC expectations also follow the guide's cited PostgREST database authorization, function access `PUBLIC` by default, `SECURITY DEFINER` functions running with the owner's authority, and views invoked with the view owner's privileges (rolling documentation, checked October 2026) entry. The PostgREST RPC expectations also follow the guide's cited PostgREST functions as RPC, every exposed function the active role can access executable under `/rpc`, and functions able to perform any operation PostgreSQL allows (rolling documentation, checked October 2026) entry. Exposed registration creates an account; fixed registration creates none while an authorized account-control path still works, per the guide's cited Directus registration (disabled by default; empty 204 response). This guide's assessment is that the v5.58.0 initial sign-up setting does not establish an existing project's stored setting or another release's default; the cited Strapi v5.58.0 initial advanced settings show the value only when the advanced settings are absent. Exposed private-file access yields a file; fixed anonymous access is explicitly denied while authorized retrieval succeeds, per the guide's cited Directus file access (asset permissions and storage bypass) and Strapi Media Library, upload providers (rolling documentation, checked September 2026). Exposed password-only administration succeeds; fixed password-only access is denied while completed second-factor access succeeds, per the guide's cited Strapi 5 administrator MFA options (vendor statement, September 2026) and Directus security and limits (`SECRET`, cookie flags, `IMPORT_IP_DENY_LIST`) entries and the guide's linked mfa.md. Exposed egress sends a request to a forbidden destination; fixed egress sends none there while an allowed destination still receives one, per the guide's cited Directus security and limits (`SECRET`, cookie flags, `IMPORT_IP_DENY_LIST`) entry and linked egress-metadata.md. These cited controls do not establish the live cross-service comparison. A served console page is not itself the exposure; the data-API probe is what shows whether admin operations are
gated. As a reasoned console check, request `GET /console` and `GET /` on the same Hasura origin as the
successful control: with the console enabled in an isolated baseline it returns HTML, and after disabling it the
engine returns a JSON not-found; a proxy-generated 404 or a failed control is inconclusive. Where introspection
must be off, send `{"query":"{ __schema { queryType { name } } }"}` to the GraphQL endpoint and require an
introspection-specific rejection while an ordinary permitted query still succeeds there. The read canary does
not test writes, registration, media, MFA or egress: in an isolated test dataset repeat each configured create,
update, delete, upload and RPC with authorized and unauthorized identities and check the resulting datastore
state. The next two steps are to verify registration with a disposable identity and inspect whether an account
was created, and to verify a private file with an authorized retrieval before an anonymous one, including any
direct storage URL. The last two steps are to verify MFA by comparing a completed second factor with
password-only access and to exercise a URL-fetching integration against an allowed and an operator-controlled
forbidden destination, confirming the forbidden one receives no request.

REASONED: this paragraph covers host-side listener, container, published-port and firewall inspection, which needs deployment host inventory, and direct-origin GET probes from an external vantage, which need an external vantage and allowed-vantage control. A live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Neither deployment inventory nor external vantage was available. The direct-origin block passed bash -n and ShellCheck 0.11.0 with Bash selected. Placeholder, example.com/.net/.org, reserved 203.0.113., 198.51.100., 192.0.2. and 2001:db8, and empty URL fixtures printed "substitute the real origin URL inside the quotes; not probing"; omitted set -- printed "paste the whole block, including its set -- line; not probing". Wrong count printed "the set -- line needs exactly 1 origin URL; not probing"; missing scheme printed "give a complete http:// or https:// URL; not probing". Each guard exited 2 with no curl call. A valid stubbed GET printed "http=200 exit=0 err=" and "an HTTP response means the origin is reachable, including 401, 403 and 404", called curl once and exited 1. A stubbed curl failure printed "any received HTTP status still means reachable; otherwise this failure is inconclusive", called curl once and exited 2. The bash -n, ShellCheck and stub runs recorded here covered an earlier form of the direct-origin block, whose curl failure exited with status 2; none was re-run on the current form, whose curl failure exits with status 3. The current form adds a command -v curl guard before its request, which refuses with status 2 and no curl call when curl is not installed; that guard was not run. From outside, exposed direct origins return an HTTP response; a fixed loopback-only or otherwise isolated origin returns no HTTP response from outside while the same origin answers from an allowed vantage. A timeout, DNS or TLS error alone is inconclusive, never proof of isolation; any HTTP status including 401, 403 or 404 proves reachability. Host-side `ss -tlnp` inventories only the current namespace and cannot prove external isolation. These expectations follow the guide's cited Strapi server configuration, HOST, PORT and APP_KEYS (rolling documentation, checked September 2026), Directus `HOST` default `0.0.0.0` and `PORT` default 8055, and the branch that replaces them when `UNIX_SOCKET_PATH` names a socket path (pinned tag v12.7.0, checked December 2026) entries. These expectations also follow the guide's cited Hasura GraphQL Engine flags reference (SERVER_HOST, ENABLE_CONSOLE, ENABLED_APIS, DEV_MODE, UNAUTHORIZED_ROLE) entry. The guide's cited PostgREST `server-host` default `!4` (L556), `server-port` default 3000 (L386), and `admin-server-host` falling back to `server-host` (L357-L360) (pinned tag v16.4) and PostgREST admin server (optional health/metrics listener) entries also support these expectations. Finally, inspect host listeners, container networking, published ports and firewall rules: `ss -tlnp` shows the
listeners on ports 1337, 8055, 8080, 8081 and 3000 (plus any configured PostgREST admin port) in this network
namespace only, which is not proof of external isolation. From an untrusted vantage, first confirm the same
origin responds from an allowed one, then probe each configured origin and port directly with the guarded block
below, over IPv4 and IPv6 (put a literal IPv6 address in brackets). Any HTTP response, including 401, 403 or
404, proves reachability; a timeout, DNS failure or TLS error does not prove isolation. Keep the optional
PostgREST admin server private independently of application JWT permissions.

REASONED: following block; direct-origin isolation probe needs exposed and fixed service fixtures and an external vantage with an allowed-vantage control; a live Strapi, Directus, Hasura or PostgREST stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. An earlier authoring note named no container runtime; this review did not check runtime availability. The direct-origin block passed bash -n and ShellCheck 0.11.0 with Bash selected; its expected exposed and fixed outcomes, cited Sources entries and scratch guard and GET results are recorded in the preceding paragraph. Those runs covered an earlier form of the block, whose curl failure exited with status 2; none was re-run on the current form, whose curl failure exits with status 3. The current form adds a command -v curl guard before its request, which refuses with status 2 and no curl call when curl is not installed; that guard was not run.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DIRECT_ORIGIN_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not probing'; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo 'the set -- line needs exactly 1 origin URL; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ''|*REPLACE_WITH_*|*example.com*|*example.net*|*example.org*|*203.0.113.*|*198.51.100.*|*192.0.2.*|*2001:db8*)
      echo 'substitute the real origin URL inside the quotes; not probing'; exit 2 ;;
    http://*|https://*) ;;
    *) echo 'give a complete http:// or https:// URL; not probing'; exit 2 ;;
  esac
  command -v curl >/dev/null || { echo 'curl is not installed here; not probing'; exit 2; }
  curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -o /dev/null -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1" || {
      echo 'any received HTTP status still means reachable; otherwise this failure is inconclusive'
      exit 3
    }
  echo 'an HTTP response means the origin is reachable, including 401, 403 and 404'
  exit 1
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Version boundary at the time of writing: Strapi 5 documentation; current Directus documentation (its quickstart uses 12.0.2); Hasura GraphQL Engine v2.x (the quickstart Compose names 2.46.0, and the authentication-status option requires Community Edition 2.48.0); PostgREST documentation identifying itself as version 16. These documentation URLs are rolling references unless a release is named; this guide's assessment is that Strapi v5.58.0 source establishes the initial sign-up value only when advanced settings are absent, while existing projects and other releases require separate verification.

- Strapi Users and Permissions, public role and sign-up (rolling documentation, checked September 2026): https://docs.strapi.io/cms/features/users-permissions
- Strapi v5.58.0 initial advanced settings, including `allow_register` and `default_role` (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/bootstrap/index.js#L100-L113
- Strapi v5.58.0 bootstrap calls initialization (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/bootstrap/index.js#L115-L120
- Strapi v5.58.0 registration route (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/routes/content-api/auth.js#L31-L43
- Strapi v5.58.0 registration setting check (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L545-L552
- Strapi v5.58.0 default-role lookup (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L578-L586
- Strapi v5.58.0 registered-user role assignment (checked October 2026): https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L617-L625
- Strapi REST API, content types private by default (rolling documentation, checked September 2026): https://docs.strapi.io/cms/api/rest
- Strapi quick start, first administrator (rolling documentation, checked September 2026): https://docs.strapi.io/cms/quick-start
- Strapi server configuration, HOST, PORT and APP_KEYS (rolling documentation, checked September 2026): https://docs.strapi.io/cms/configurations/server
- Strapi admin-panel configuration, ADMIN_JWT_SECRET, API_TOKEN_SALT and TRANSFER_TOKEN_SALT (rolling documentation, checked September 2026): https://docs.strapi.io/cms/configurations/admin-panel
- Strapi Users and Permissions security configuration, `JWT_SECRET` (rolling documentation, checked September 2026): https://docs.strapi.io/cms/features/users-permissions#security-configuration
- Strapi middlewares, public static file serving via koa-static (rolling documentation, checked September 2026): https://docs.strapi.io/cms/configurations/middlewares
- Strapi Media Library, upload providers (rolling documentation, checked September 2026): https://docs.strapi.io/cms/features/media-library
- Directus configuration, first admin user (ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_TOKEN; PORT default 8055): https://directus.com/docs/configuration/general
- Directus `HOST` default `0.0.0.0` and `PORT` default 8055, and the branch that replaces them when `UNIX_SOCKET_PATH` names a socket path (pinned tag v12.7.0, checked December 2026): https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L10-L11 and https://github.com/directus/directus/blob/v12.7.0/api/src/server.ts#L166-L175
- Directus TFA enforcement from the user's effective policies, including parent-role policies, policies assigned to the user and IP allow lists, fixed in v12.5.0 (pull request #28176 and the v12.5.0 release notes, checked December 2026): https://github.com/directus/directus/pull/28176 and https://github.com/directus/directus/releases/tag/v12.5.0
- Directus `TELEMETRY` default `true` with telemetry and compliance report URLs (L127-L129) and `SERVE_APP` default `true` (L149) (pinned tag v12.7.0, checked December 2026): https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L127-L129 and https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L149
- Directus `IMPORT_IP_DENY_LIST` list default (pinned tag v12.7.0, checked December 2026): https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L144
- Directus release notes read through v12.7.0, the v12.6.0 move of telemetry and compliance reports to `telemetry.directus.com` and the v12.7.0 strict boolean casting (checked December 2026): https://github.com/directus/directus/releases/tag/v12.6.0 and https://github.com/directus/directus/releases/tag/v12.7.0
- Directus v12.5.0 stricter `ip_access` and `IMPORT_IP_DENY_LIST` validation (pull request #28243), v12.6.1 sandbox redirect scope fix (pull request #28457) and v12.7.0 empty-value rules (checked December 2026): https://github.com/directus/directus/releases/tag/v12.5.0, https://github.com/directus/directus/releases/tag/v12.6.1 and https://github.com/directus/directus/releases/tag/v12.7.0
- Directus access control (public permissions off by default): https://directus.com/docs/guides/auth/access-control
- Hasura securing the GraphQL endpoint: https://hasura.io/docs/2.0/deployment/securing-graphql-endpoint/
- Hasura GraphQL Engine flags reference (SERVER_HOST, ENABLE_CONSOLE, ENABLED_APIS, DEV_MODE, UNAUTHORIZED_ROLE): https://hasura.io/docs/2.0/deployment/graphql-engine-flags/reference/
- PostgREST configuration reference (db-anon-role, db-schemas, server-host, jwt-secret): https://docs.postgrest.org/en/stable/references/configuration.html
- PostgREST `server-host` default `!4` (L556), `server-port` default 3000 (L386), and `admin-server-host` falling back to `server-host` (L357-L360) (pinned tag v16.4). PostgREST v16.4 `Config.hs` sources: https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L556, https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L386 and https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L357-L360
- PostgREST authentication and roles: https://docs.postgrest.org/en/stable/references/auth.html
- PostgREST database authorization, function access `PUBLIC` by default, `SECURITY DEFINER` functions running with the owner's authority, and views invoked with the view owner's privileges (rolling documentation, checked October 2026): https://docs.postgrest.org/en/stable/explanations/db_authz.html
- PostgREST functions as RPC, every exposed function the active role can access executable under `/rpc`, and functions able to perform any operation PostgreSQL allows (rolling documentation, checked October 2026): https://docs.postgrest.org/en/stable/references/api/functions.html
- PostgREST error codes (PGRST300 to PGRST303): https://docs.postgrest.org/en/stable/references/errors.html
- PostgREST OpenAPI output at the root path: https://docs.postgrest.org/en/stable/references/api/openapi.html
- PostgREST admin server (optional health/metrics listener): https://docs.postgrest.org/en/stable/references/admin_server.html
- Strapi API tokens, pre-generated Full access and Read-only tokens, scopes and lifetime (rolling documentation, checked September 2026): https://docs.strapi.io/cms/features/api-tokens
- Strapi SSO, administrator single sign-on (rolling documentation, checked September 2026): https://docs.strapi.io/cms/features/sso
- Directus security and limits (`SECRET`, cookie flags, `IMPORT_IP_DENY_LIST`): https://directus.com/docs/configuration/security-limits
- Directus file access (asset permissions and storage bypass): https://directus.com/docs/guides/files/access
- Hasura disable GraphQL introspection (self-hosted Enterprise control): https://hasura.io/docs/2.0/security/disable-graphql-introspection/
- Hasura Community Edition 2.48.0 release notes (`HASURA_GRAPHQL_PRESERVE_401_ERRORS`): https://hasura.io/changelog/community-edition/v2.48.0
- Strapi GraphQL plugin (endpoint, shadowCRUD, apolloServer, landingPage) (rolling documentation, checked September 2026): https://docs.strapi.io/cms/plugins/graphql
- Apollo Server introspection default (rolling documentation, checked September 2026): https://www.apollographql.com/docs/apollo-server/api/apollo-server#introspection
- Strapi 5 administrator MFA options (vendor statement, September 2026): https://strapi.io/blog/strapi-admin-panel-mfa-2fa
- Directus quickstart (12.0.2 Compose and browser onboarding): https://directus.com/docs/getting-started/create-a-project
- Directus registration (disabled by default; empty 204 response): https://directus.com/docs/guides/auth/creating-users
- Directus static tokens (scope, persistence and management): https://directus.com/docs/guides/auth/tokens-cookies
- Directus error codes (authentication versus permission failures): https://directus.com/docs/guides/connect/errors
- Hasura v2 Docker quickstart (selects the stable Compose manifest): https://hasura.io/docs/2.0/getting-started/docker-simple/
- Hasura stable quickstart Compose (2.46.0 when checked): https://raw.githubusercontent.com/hasura/graphql-engine/5fa3e0d2b617a4ae85f65491c5ff6c056cb612de/install-manifests/docker-compose/docker-compose.yaml


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- strapi-signup-source: Strapi Users and Permissions source (v5.58.0)
- directus-bind: Directus listener source (v12.7.0)
- directus-start: Directus quickstart (12.0.2)
- directus-tfa: Directus TFA-enforcement fix minimum (v12.5.0)
- directus-env: Directus telemetry and environment-casting source (v12.7.0)
- hasura-start: Hasura quickstart image (2.46.0)
- hasura-status: Hasura authentication-status minimum (2.48.0)
- postgrest-bind: PostgREST listener source (v16.4)
- strapi: Strapi MFA announcement (unknown)
- strapi-rolling: Strapi documentation (rolling) (unknown)
- directus: Directus documentation (unknown)
- hasura: Hasura GraphQL Engine documentation (unknown)
- postgrest: PostgREST documentation (unknown)
- apollo: Apollo Server documentation (rolling) (unknown)

Claims (full source mapping in the JSON block below):

- strapi-bootstrap (REASONED; strapi-rolling): No default admin password: privately register the first administrator before exposing /admin or management routes.
- strapi-bind (REASONED; strapi-rolling): Documented localhost differs from generated HOST=0.0.0.0; use host loopback or Docker 127.0.0.1:1337:1337 without binding container loopback.
- strapi-mfa (REASONED; strapi, strapi-rolling): Strapi admin has no native MFA; protect UI and backend management routes with MFA proxy or available SSO, closing local-login bypasses.
- strapi-public (REASONED; strapi-rolling): Content types are private by default; Public-role grants determine anonymous access and denied requests normally return 403.
- strapi-files (REASONED; strapi-rolling): Local Media Library files use unauthenticated static serving despite private content types; use access-controlled storage for confidential files.
- strapi-signup (REASONED; strapi-rolling, strapi-signup-source): Disable unneeded POST /api/auth/local/register signups; v5.58.0 initially allows registration when advanced settings are absent; as this guide's assessment, an existing project's stored setting and other releases need separate verification; new users receive the configured Default role.
- strapi-tokens (REASONED; strapi-rolling): Review pre-generated Full access/Read-only Content API tokens, delete unused tokens and bound lifetimes; use Custom scopes when find/findOne is too broad.
- strapi-secrets (REASONED; strapi-rolling): Protect and rotate APP_KEYS, ADMIN_JWT_SECRET, API_TOKEN_SALT, TRANSFER_TOKEN_SALT, JWT_SECRET and configured ENCRYPTION_KEY; salts are not bearer tokens.
- strapi-graphql (REASONED; apollo, strapi-rolling): Optional /graphql shadowCRUD generates operations; disable unnecessary apolloServer.introspection and landingPage without replacing resolver authorization.
- apollo-default (REASONED; apollo): Apollo introspection is enabled unless NODE_ENV=production.
- strapi-tls (REASONED; strapi-rolling): Front Strapi with TLS and authentication; the guide records no native TLS termination.
- directus-bootstrap (REASONED; directus, directus-start): ADMIN_EMAIL/PASSWORD and optional ADMIN_TOKEN bootstrap admin access; 12.0.2 quickstart also allows browser onboarding, so claim the instance privately.
- directus-secret (REASONED; directus): Set a unique protected SECRET; omission generates a random value that does not persist consistently across restarts or replicas.
- directus-cookies (REASONED; directus): SESSION_COOKIE_SECURE and REFRESH_TOKEN_COOKIE_SECURE default false; set both true behind HTTPS.
- directus-token (REASONED; directus): ADMIN_TOKEN is an unexpiring admin credential independent of interactive MFA; omit unless needed and prefer scoped machine credentials.
- directus-mfa (REASONED; directus, directus-tfa): Require two-factor authentication for Directus administrator accounts; policy enforcement needs v12.5.0 or later to cover parent-role and user-assigned policies. From v12.5.0 this guide reads a policy with an IP allow list as enforcing 2FA only within the allowed range, so configure 2FA on every administrator account.
- directus-public (REASONED; directus): Public permissions are off by default; audit actual collection and /assets grants, including separate upload/import/update/delete rights and storage bypasses.
- verify-directus (REASONED; directus): The paired private-collection request must return the known canary to its authorized identity and 403 with FORBIDDEN to the anonymous caller.
- directus-import (REASONED; directus, directus-env): IMPORT_IP_DENY_LIST defaults to 0.0.0.0,169.254.169.254; from v12.7.0 an empty list value is kept, not defaulted. Guide advice: never set it empty. This import-specific setting does not establish Flow or extension egress protection.
- directus-signup (REASONED; directus): Registration is disabled by default; empty 204 responses do not establish rejection or account creation.
- directus-introspection (REASONED; directus): GRAPHQL_INTROSPECTION defaults true; disable unnecessary discovery and apply the same roles and policies as REST.
- directus-bind (REASONED; directus-bind): At v12.7.0 HOST defaults 0.0.0.0 and PORT 8055; UNIX_SOCKET_PATH replaces both. Guide advice: use private binding or loopback publication.
- directus-studio (REASONED; directus, directus-env): Root redirects to /admin; SERVE_APP=false hides Studio without replacing API authorization; from v12.7.0 invalid booleans fall back to serving it. Terminate TLS in front.
- directus-telemetry (REASONED; directus-env): TELEMETRY defaults true; from v12.6.0 telemetry and compliance reports go to telemetry.directus.com, not telemetry.directus.io, and the notes say to allow it before upgrading where egress is restricted. Guide advice: allow or block that host deliberately.
- hasura-admin (REASONED; hasura): An unset HASURA_GRAPHQL_ADMIN_SECRET permits full admin rights; keep the configured bearer secret server-side and use scoped JWT/webhook client auth.
- hasura-bind (REASONED; hasura): HASURA_GRAPHQL_SERVER_HOST defaults * on 8080; bind privately and terminate TLS in front.
- hasura-console (REASONED; hasura, hasura-start): Binary console default is false, but 2.46.0 quickstart enables / and /console; disable console where unnecessary.
- hasura-dev (REASONED; hasura): Keep HASURA_GRAPHQL_DEV_MODE=false in production.
- hasura-agent (REASONED; hasura-start): Quickstart publishes data-connector 8081 and literal Postgres credentials. Guide advice: isolate the additional listener and replace credentials.
- hasura-apis (REASONED; hasura): ENABLED_APIS defaults metadata, graphql, pgdump, config; narrow unused APIs and protect them with the admin secret.
- hasura-anon (REASONED; hasura): Leave UNAUTHORIZED_ROLE unset unless deliberately granting anonymous access.
- hasura-introspection (REASONED; hasura): Introspection is enabled by default; its documented per-role disabling control is self-hosted Enterprise, not assumed available in Community.
- postgrest-anon (REASONED; postgrest): Unset db-anon-role refuses missing JWTs with 401 PGRST302; intended anonymous access needs a dedicated minimal NOLOGIN role.
- postgrest-invalid (REASONED; postgrest): Malformed/bad-signature JWTs return 401 PGRST301; expired or invalid-claims JWTs return 401 PGRST303 instead of anonymous fallback.
- postgrest-grants (REASONED; postgrest): GRANT/REVOKE govern API access; PUBLIC function EXECUTE, DEFINER functions and owner-privileged views can widen it.
- postgrest-schema (REASONED; postgrest): db-schemas defaults public; expose a deliberate API schema and note that root OpenAPI output follows the requesting role privileges.
- postgrest-secret (REASONED; postgrest): Set random jwt-secret of at least 32 characters; a supplied token with no secret configured fails with 500 PGRST300.
- postgrest-bind (REASONED; postgrest, postgrest-bind): At v16.4 server-host defaults !4 on 3000; optional admin server inherits that host unless overridden. Isolate both and terminate TLS in front.
- egress (REASONED; directus, hasura, postgrest, strapi-rolling): Restrict webhook, Flow, trigger, remote-schema and database-function egress after DNS resolution and redirects; IMPORT_IP_DENY_LIST covers imports only. PostgREST runs any exposed function the active role can access; functions can do anything PostgreSQL allows. This guide infers functions reach networks only via extensions, untrusted procedural languages, privileged COPY TO PROGRAM or similar.
- database-boundary (REASONED; directus, hasura, postgrest, strapi-rolling): Protect database credentials, use dedicated minimal database roles, private listeners and verified encrypted remote database transport.
- human-machine-auth (REASONED; strapi, directus, hasura, postgrest, strapi-rolling): Use MFA at human administrative boundaries, with separately scoped, expiring and revocable machine credentials. The cited PostgREST page documents JWT role switching, exp validation and db-pre-request checks that can revoke access, not MFA; this guide places PostgREST MFA at the identity provider or access boundary.
- verify-canary (REASONED; directus, hasura, postgrest, strapi-rolling): Guide advice: pair authorized canary retrieval with identical anonymous requests. Empty/missing/unrelated responses and transport errors are inconclusive.
- verify-hasura (REASONED; hasura, hasura-status, hasura-start): Hasura defaults to HTTP 200 even for auth errors; inspect admin-secret-required JSON. PRESERVE_401_ERRORS requires Community 2.48.0, beyond quickstart 2.46.0.
- verify-retirement (REASONED; directus, hasura, postgrest, strapi-rolling): Guide advice: repeat the same successful canary with retired credentials; require authentication failure, not permission/proxy errors. Bootstrap ADMIN_TOKEN edits do not rotate existing users.
- verify-password (REASONED; directus, strapi-rolling): Guide advice: fresh admin login must accept operator-controlled credentials and reject actual old/copied passwords. Missing OTP or lockout does not prove retirement.
- verify-console (REASONED; hasura): Enabled Hasura / and /console serve HTML; disabled engine returns JSON not-found. Proxy 404 or a failed positive control is inconclusive.
- verify-introspection (REASONED; apollo, directus, hasura, strapi-rolling): Guide advice: require an introspection-specific rejection while an ordinary permitted GraphQL query still succeeds.
- verify-other-controls (REASONED; directus, hasura, postgrest, strapi-rolling): Guide advice: test writes, registration, private files, MFA and outbound fetches separately with authorized/unauthorized fixtures and persisted effects. For PostgREST, the cited pages support only the write and /rpc tests.
- verify-isolation (REASONED; directus-bind, hasura, postgrest-bind, postgrest, strapi-rolling): Guide advice: inventory host/container listeners and mappings; probe every direct IPv4/IPv6 origin with an allowed control. Any HTTP response proves reachability; failures alone do not prove isolation.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-09",
  "body_sha256": "e13826dd6e65cd461e8ee1ec3f7c483d6e6fe2ffd60037a6a3be89fca40d8adb",
  "components": {
    "strapi-signup-source": {
      "name": "Strapi Users and Permissions source",
      "basis": "v5.58.0",
      "sources": {
        "s4c8064a33fd4": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/bootstrap/index.js#L100-L113",
        "s3a1bf0b046f7": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/bootstrap/index.js#L115-L120",
        "sff564219f001": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/routes/content-api/auth.js#L31-L43",
        "sb1c62d9367e8": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L545-L552",
        "sdeeb754207df": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L578-L586",
        "s257a8bd26acc": "https://github.com/strapi/strapi/blob/v5.58.0/packages/plugins/users-permissions/server/src/controllers/auth.js#L617-L625"
      }
    },
    "directus-bind": {
      "name": "Directus listener source",
      "basis": "v12.7.0",
      "sources": {
        "s288e7aad4cfe": "https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L10-L11",
        "s44757eb664c1": "https://github.com/directus/directus/blob/v12.7.0/api/src/server.ts#L166-L175"
      }
    },
    "directus-start": {
      "name": "Directus quickstart",
      "basis": "12.0.2",
      "sources": {
        "s0c25f43df477": "https://directus.com/docs/getting-started/create-a-project"
      }
    },
    "directus-tfa": {
      "name": "Directus TFA-enforcement fix minimum",
      "basis": "v12.5.0",
      "sources": {
        "s800c53d34a7f": "https://github.com/directus/directus/pull/28176",
        "s75b1ef29f2ed": "https://github.com/directus/directus/releases/tag/v12.5.0"
      }
    },
    "directus-env": {
      "name": "Directus telemetry and environment-casting source",
      "basis": "v12.7.0",
      "sources": {
        "s406dd60617a8": "https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L127-L129",
        "s554a995a4315": "https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L144",
        "s223279e8f501": "https://github.com/directus/directus/blob/v12.7.0/packages/env/src/constants/defaults.ts#L149",
        "s22568e75618c": "https://github.com/directus/directus/releases/tag/v12.6.0",
        "sed7174bc47a4": "https://github.com/directus/directus/releases/tag/v12.7.0"
      }
    },
    "hasura-start": {
      "name": "Hasura quickstart image",
      "basis": "2.46.0",
      "sources": {
        "s8a898d4830a5": "https://raw.githubusercontent.com/hasura/graphql-engine/5fa3e0d2b617a4ae85f65491c5ff6c056cb612de/install-manifests/docker-compose/docker-compose.yaml"
      }
    },
    "hasura-status": {
      "name": "Hasura authentication-status minimum",
      "basis": "2.48.0",
      "sources": {
        "s236d307db2ed": "https://hasura.io/changelog/community-edition/v2.48.0"
      }
    },
    "postgrest-bind": {
      "name": "PostgREST listener source",
      "basis": "v16.4",
      "sources": {
        "sf27352fc3094": "https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L556",
        "sb8d27dc6392b": "https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L386",
        "sb1cd23c9b7eb": "https://github.com/PostgREST/postgrest/blob/v16.4/src/library/PostgREST/Config.hs#L357-L360"
      }
    },
    "strapi": {
      "name": "Strapi MFA announcement",
      "basis": "unknown",
      "sources": {
        "sb599a80b159b": "https://strapi.io/blog/strapi-admin-panel-mfa-2fa"
      }
    },
    "strapi-rolling": {
      "name": "Strapi documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s14bc6df86824": "https://docs.strapi.io/cms/features/users-permissions",
        "se092a52da156": "https://docs.strapi.io/cms/api/rest",
        "s6e175ebd2b41": "https://docs.strapi.io/cms/quick-start",
        "s98b50551124e": "https://docs.strapi.io/cms/configurations/server",
        "sab01c70ba4b8": "https://docs.strapi.io/cms/configurations/admin-panel",
        "s6a8521b5356a": "https://docs.strapi.io/cms/features/users-permissions#security-configuration",
        "s614dabdcf18c": "https://docs.strapi.io/cms/configurations/middlewares",
        "se877faf6af5f": "https://docs.strapi.io/cms/features/media-library",
        "s138b6fa1d39d": "https://docs.strapi.io/cms/features/api-tokens",
        "s5525cacf37f3": "https://docs.strapi.io/cms/features/sso",
        "sd2464531df4e": "https://docs.strapi.io/cms/plugins/graphql"
      }
    },
    "directus": {
      "name": "Directus documentation",
      "basis": "unknown",
      "sources": {
        "sf46f66d9d647": "https://directus.com/docs/configuration/general",
        "s95b4deed4c04": "https://directus.com/docs/guides/auth/access-control",
        "sdb5770dacce9": "https://directus.com/docs/configuration/security-limits",
        "sb8f67532c865": "https://directus.com/docs/guides/files/access",
        "sbbbbd61b0406": "https://directus.com/docs/guides/auth/creating-users",
        "s564309fa506c": "https://directus.com/docs/guides/auth/tokens-cookies",
        "sbd072a55a4d8": "https://directus.com/docs/guides/connect/errors"
      }
    },
    "hasura": {
      "name": "Hasura GraphQL Engine documentation",
      "basis": "unknown",
      "sources": {
        "scf6fdeea5567": "https://hasura.io/docs/2.0/deployment/securing-graphql-endpoint/",
        "s5a2b2f9a72fa": "https://hasura.io/docs/2.0/deployment/graphql-engine-flags/reference/",
        "sdd8563e06e4c": "https://hasura.io/docs/2.0/security/disable-graphql-introspection/",
        "se1d13e0328aa": "https://hasura.io/docs/2.0/getting-started/docker-simple/"
      }
    },
    "postgrest": {
      "name": "PostgREST documentation",
      "basis": "unknown",
      "sources": {
        "s3133e2e17cbe": "https://docs.postgrest.org/en/stable/references/configuration.html",
        "s45f396aa4325": "https://docs.postgrest.org/en/stable/references/auth.html",
        "sa2516a436dca": "https://docs.postgrest.org/en/stable/references/errors.html",
        "s5e5f9522821f": "https://docs.postgrest.org/en/stable/references/api/openapi.html",
        "sfbd46253f1a9": "https://docs.postgrest.org/en/stable/references/admin_server.html",
        "s60b0eee68d51": "https://docs.postgrest.org/en/stable/explanations/db_authz.html",
        "s637fd0a1a752": "https://docs.postgrest.org/en/stable/references/api/functions.html"
      }
    },
    "apollo": {
      "name": "Apollo Server documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sda3bf614c4c1": "https://www.apollographql.com/docs/apollo-server/api/apollo-server#introspection"
      }
    }
  },
  "claims": {
    "strapi-bootstrap": {"text": "No default admin password: privately register the first administrator before exposing /admin or management routes.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s6e175ebd2b41", "strapi-rolling:sab01c70ba4b8"], "status": "REASONED"},
    "strapi-bind": {"text": "Documented localhost differs from generated HOST=0.0.0.0; use host loopback or Docker 127.0.0.1:1337:1337 without binding container loopback.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s98b50551124e"], "status": "REASONED"},
    "strapi-mfa": {"text": "Strapi admin has no native MFA; protect UI and backend management routes with MFA proxy or available SSO, closing local-login bypasses.", "components": ["strapi", "strapi-rolling"], "sources": ["strapi-rolling:s5525cacf37f3", "strapi:sb599a80b159b"], "status": "REASONED"},
    "strapi-public": {"text": "Content types are private by default; Public-role grants determine anonymous access and denied requests normally return 403.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s14bc6df86824", "strapi-rolling:se092a52da156"], "status": "REASONED", "verify": [1]},
    "strapi-files": {"text": "Local Media Library files use unauthenticated static serving despite private content types; use access-controlled storage for confidential files.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s614dabdcf18c", "strapi-rolling:se877faf6af5f"], "status": "REASONED"},
    "strapi-signup": {"text": "Disable unneeded POST /api/auth/local/register signups; v5.58.0 initially allows registration when advanced settings are absent; as this guide's assessment, an existing project's stored setting and other releases need separate verification; new users receive the configured Default role.", "components": ["strapi-rolling", "strapi-signup-source"], "sources": ["strapi-rolling:s14bc6df86824", "strapi-signup-source:s4c8064a33fd4", "strapi-signup-source:s3a1bf0b046f7", "strapi-signup-source:sff564219f001", "strapi-signup-source:sb1c62d9367e8", "strapi-signup-source:sdeeb754207df", "strapi-signup-source:s257a8bd26acc"], "status": "REASONED"},
    "strapi-tokens": {"text": "Review pre-generated Full access/Read-only Content API tokens, delete unused tokens and bound lifetimes; use Custom scopes when find/findOne is too broad.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s138b6fa1d39d"], "status": "REASONED"},
    "strapi-secrets": {"text": "Protect and rotate APP_KEYS, ADMIN_JWT_SECRET, API_TOKEN_SALT, TRANSFER_TOKEN_SALT, JWT_SECRET and configured ENCRYPTION_KEY; salts are not bearer tokens.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s98b50551124e", "strapi-rolling:sab01c70ba4b8", "strapi-rolling:s6a8521b5356a", "strapi-rolling:s138b6fa1d39d"], "status": "REASONED"},
    "strapi-graphql": {"text": "Optional /graphql shadowCRUD generates operations; disable unnecessary apolloServer.introspection and landingPage without replacing resolver authorization.", "components": ["apollo", "strapi-rolling"], "sources": ["strapi-rolling:sd2464531df4e", "apollo:sda3bf614c4c1"], "status": "REASONED"},
    "apollo-default": {"text": "Apollo introspection is enabled unless NODE_ENV=production.", "components": ["apollo"], "sources": ["apollo:sda3bf614c4c1"], "status": "REASONED"},
    "strapi-tls": {"text": "Front Strapi with TLS and authentication; the guide records no native TLS termination.", "components": ["strapi-rolling"], "sources": ["strapi-rolling:s98b50551124e"], "status": "REASONED"},
    "directus-bootstrap": {"text": "ADMIN_EMAIL/PASSWORD and optional ADMIN_TOKEN bootstrap admin access; 12.0.2 quickstart also allows browser onboarding, so claim the instance privately.", "components": ["directus", "directus-start"], "sources": ["directus:sf46f66d9d647", "directus-start:s0c25f43df477"], "status": "REASONED"},
    "directus-secret": {"text": "Set a unique protected SECRET; omission generates a random value that does not persist consistently across restarts or replicas.", "components": ["directus"], "sources": ["directus:sdb5770dacce9"], "status": "REASONED"},
    "directus-cookies": {"text": "SESSION_COOKIE_SECURE and REFRESH_TOKEN_COOKIE_SECURE default false; set both true behind HTTPS.", "components": ["directus"], "sources": ["directus:sdb5770dacce9"], "status": "REASONED"},
    "directus-token": {"text": "ADMIN_TOKEN is an unexpiring admin credential independent of interactive MFA; omit unless needed and prefer scoped machine credentials.", "components": ["directus"], "sources": ["directus:sf46f66d9d647", "directus:s564309fa506c"], "status": "REASONED"},
    "directus-mfa": {"text": "Require two-factor authentication for Directus administrator accounts; policy enforcement needs v12.5.0 or later to cover parent-role and user-assigned policies. From v12.5.0 this guide reads a policy with an IP allow list as enforcing 2FA only within the allowed range, so configure 2FA on every administrator account.", "components": ["directus", "directus-tfa"], "sources": ["directus:s95b4deed4c04", "directus:sdb5770dacce9", "directus-tfa:s800c53d34a7f", "directus-tfa:s75b1ef29f2ed"], "status": "REASONED"},
    "directus-public": {"text": "Public permissions are off by default; audit actual collection and /assets grants, including separate upload/import/update/delete rights and storage bypasses.", "components": ["directus"], "sources": ["directus:s95b4deed4c04", "directus:sb8f67532c865"], "status": "REASONED", "verify": [1]},
    "verify-directus": {"text": "The paired private-collection request must return the known canary to its authorized identity and 403 with FORBIDDEN to the anonymous caller.", "components": ["directus"], "sources": ["directus:s95b4deed4c04", "directus:sbd072a55a4d8"], "status": "REASONED", "verify": [1]},
    "directus-import": {"text": "IMPORT_IP_DENY_LIST defaults to 0.0.0.0,169.254.169.254; from v12.7.0 an empty list value is kept, not defaulted. Guide advice: never set it empty. This import-specific setting does not establish Flow or extension egress protection.", "components": ["directus", "directus-env"], "sources": ["directus:sdb5770dacce9", "directus-env:s554a995a4315", "directus-env:sed7174bc47a4"], "status": "REASONED"},
    "directus-signup": {"text": "Registration is disabled by default; empty 204 responses do not establish rejection or account creation.", "components": ["directus"], "sources": ["directus:sbbbbd61b0406"], "status": "REASONED"},
    "directus-introspection": {"text": "GRAPHQL_INTROSPECTION defaults true; disable unnecessary discovery and apply the same roles and policies as REST.", "components": ["directus"], "sources": ["directus:sdb5770dacce9"], "status": "REASONED"},
    "directus-bind": {"text": "At v12.7.0 HOST defaults 0.0.0.0 and PORT 8055; UNIX_SOCKET_PATH replaces both. Guide advice: use private binding or loopback publication.", "components": ["directus-bind"], "sources": ["directus-bind:s288e7aad4cfe", "directus-bind:s44757eb664c1"], "status": "REASONED"},
    "directus-studio": {"text": "Root redirects to /admin; SERVE_APP=false hides Studio without replacing API authorization; from v12.7.0 invalid booleans fall back to serving it. Terminate TLS in front.", "components": ["directus", "directus-env"], "sources": ["directus:sf46f66d9d647", "directus-env:s223279e8f501", "directus-env:sed7174bc47a4"], "status": "REASONED"},
    "directus-telemetry": {"text": "TELEMETRY defaults true; from v12.6.0 telemetry and compliance reports go to telemetry.directus.com, not telemetry.directus.io, and the notes say to allow it before upgrading where egress is restricted. Guide advice: allow or block that host deliberately.", "components": ["directus-env"], "sources": ["directus-env:s406dd60617a8", "directus-env:s22568e75618c"], "status": "REASONED"},
    "hasura-admin": {"text": "An unset HASURA_GRAPHQL_ADMIN_SECRET permits full admin rights; keep the configured bearer secret server-side and use scoped JWT/webhook client auth.", "components": ["hasura"], "sources": ["hasura:scf6fdeea5567"], "status": "REASONED"},
    "hasura-bind": {"text": "HASURA_GRAPHQL_SERVER_HOST defaults * on 8080; bind privately and terminate TLS in front.", "components": ["hasura"], "sources": ["hasura:s5a2b2f9a72fa"], "status": "REASONED"},
    "hasura-console": {"text": "Binary console default is false, but 2.46.0 quickstart enables / and /console; disable console where unnecessary.", "components": ["hasura", "hasura-start"], "sources": ["hasura:s5a2b2f9a72fa", "hasura:se1d13e0328aa", "hasura-start:s8a898d4830a5"], "status": "REASONED"},
    "hasura-dev": {"text": "Keep HASURA_GRAPHQL_DEV_MODE=false in production.", "components": ["hasura"], "sources": ["hasura:s5a2b2f9a72fa"], "status": "REASONED"},
    "hasura-agent": {"text": "Quickstart publishes data-connector 8081 and literal Postgres credentials. Guide advice: isolate the additional listener and replace credentials.", "components": ["hasura-start"], "sources": ["hasura-start:s8a898d4830a5"], "status": "REASONED"},
    "hasura-apis": {"text": "ENABLED_APIS defaults metadata, graphql, pgdump, config; narrow unused APIs and protect them with the admin secret.", "components": ["hasura"], "sources": ["hasura:s5a2b2f9a72fa"], "status": "REASONED"},
    "hasura-anon": {"text": "Leave UNAUTHORIZED_ROLE unset unless deliberately granting anonymous access.", "components": ["hasura"], "sources": ["hasura:s5a2b2f9a72fa"], "status": "REASONED"},
    "hasura-introspection": {"text": "Introspection is enabled by default; its documented per-role disabling control is self-hosted Enterprise, not assumed available in Community.", "components": ["hasura"], "sources": ["hasura:sdd8563e06e4c"], "status": "REASONED"},
    "postgrest-anon": {"text": "Unset db-anon-role refuses missing JWTs with 401 PGRST302; intended anonymous access needs a dedicated minimal NOLOGIN role.", "components": ["postgrest"], "sources": ["postgrest:s3133e2e17cbe", "postgrest:s45f396aa4325", "postgrest:sa2516a436dca"], "status": "REASONED", "verify": [1]},
    "postgrest-invalid": {"text": "Malformed/bad-signature JWTs return 401 PGRST301; expired or invalid-claims JWTs return 401 PGRST303 instead of anonymous fallback.", "components": ["postgrest"], "sources": ["postgrest:s45f396aa4325", "postgrest:sa2516a436dca"], "status": "REASONED", "verify": [1]},
    "postgrest-grants": {"text": "GRANT/REVOKE govern API access; PUBLIC function EXECUTE, DEFINER functions and owner-privileged views can widen it.", "components": ["postgrest"], "sources": ["postgrest:s45f396aa4325", "postgrest:s60b0eee68d51"], "status": "REASONED"},
    "postgrest-schema": {"text": "db-schemas defaults public; expose a deliberate API schema and note that root OpenAPI output follows the requesting role privileges.", "components": ["postgrest"], "sources": ["postgrest:s3133e2e17cbe", "postgrest:s5e5f9522821f"], "status": "REASONED"},
    "postgrest-secret": {"text": "Set random jwt-secret of at least 32 characters; a supplied token with no secret configured fails with 500 PGRST300.", "components": ["postgrest"], "sources": ["postgrest:s3133e2e17cbe", "postgrest:sa2516a436dca"], "status": "REASONED"},
    "postgrest-bind": {"text": "At v16.4 server-host defaults !4 on 3000; optional admin server inherits that host unless overridden. Isolate both and terminate TLS in front.", "components": ["postgrest", "postgrest-bind"], "sources": ["postgrest:s3133e2e17cbe", "postgrest-bind:sf27352fc3094", "postgrest-bind:sb8d27dc6392b", "postgrest-bind:sb1cd23c9b7eb", "postgrest:sfbd46253f1a9"], "status": "REASONED"},
    "egress": {"text": "Restrict webhook, Flow, trigger, remote-schema and database-function egress after DNS resolution and redirects; IMPORT_IP_DENY_LIST covers imports only. PostgREST runs any exposed function the active role can access; functions can do anything PostgreSQL allows. This guide infers functions reach networks only via extensions, untrusted procedural languages, privileged COPY TO PROGRAM or similar.", "components": ["directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s14bc6df86824", "directus:sdb5770dacce9", "hasura:s5a2b2f9a72fa", "postgrest:s637fd0a1a752"], "status": "REASONED"},
    "database-boundary": {"text": "Protect database credentials, use dedicated minimal database roles, private listeners and verified encrypted remote database transport.", "components": ["directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s98b50551124e", "directus:sf46f66d9d647", "hasura:s5a2b2f9a72fa", "postgrest:s3133e2e17cbe"], "status": "REASONED"},
    "human-machine-auth": {"text": "Use MFA at human administrative boundaries, with separately scoped, expiring and revocable machine credentials. The cited PostgREST page documents JWT role switching, exp validation and db-pre-request checks that can revoke access, not MFA; this guide places PostgREST MFA at the identity provider or access boundary.", "components": ["strapi", "directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s5525cacf37f3", "strapi:sb599a80b159b", "directus:sdb5770dacce9", "hasura:scf6fdeea5567", "postgrest:s45f396aa4325"], "status": "REASONED"},
    "verify-canary": {"text": "Guide advice: pair authorized canary retrieval with identical anonymous requests. Empty/missing/unrelated responses and transport errors are inconclusive.", "components": ["directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:se092a52da156", "directus:s95b4deed4c04", "hasura:scf6fdeea5567", "postgrest:s45f396aa4325"], "status": "REASONED", "verify": [1]},
    "verify-hasura": {"text": "Hasura defaults to HTTP 200 even for auth errors; inspect admin-secret-required JSON. PRESERVE_401_ERRORS requires Community 2.48.0, beyond quickstart 2.46.0.", "components": ["hasura", "hasura-status", "hasura-start"], "sources": ["hasura:s5a2b2f9a72fa", "hasura-status:s236d307db2ed", "hasura-start:s8a898d4830a5"], "status": "REASONED", "verify": [1]},
    "verify-retirement": {"text": "Guide advice: repeat the same successful canary with retired credentials; require authentication failure, not permission/proxy errors. Bootstrap ADMIN_TOKEN edits do not rotate existing users.", "components": ["directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s138b6fa1d39d", "directus:s564309fa506c", "directus:sbd072a55a4d8", "hasura:scf6fdeea5567", "postgrest:s45f396aa4325"], "status": "REASONED", "verify": [1]},
    "verify-password": {"text": "Guide advice: fresh admin login must accept operator-controlled credentials and reject actual old/copied passwords. Missing OTP or lockout does not prove retirement.", "components": ["directus", "strapi-rolling"], "sources": ["strapi-rolling:s6e175ebd2b41", "directus:sf46f66d9d647", "directus:sbd072a55a4d8"], "status": "REASONED"},
    "verify-console": {"text": "Enabled Hasura / and /console serve HTML; disabled engine returns JSON not-found. Proxy 404 or a failed positive control is inconclusive.", "components": ["hasura"], "sources": ["hasura:s5a2b2f9a72fa"], "status": "REASONED"},
    "verify-introspection": {"text": "Guide advice: require an introspection-specific rejection while an ordinary permitted GraphQL query still succeeds.", "components": ["apollo", "directus", "hasura", "strapi-rolling"], "sources": ["strapi-rolling:sd2464531df4e", "apollo:sda3bf614c4c1", "directus:sdb5770dacce9", "hasura:sdd8563e06e4c"], "status": "REASONED"},
    "verify-other-controls": {"text": "Guide advice: test writes, registration, private files, MFA and outbound fetches separately with authorized/unauthorized fixtures and persisted effects. For PostgREST, the cited pages support only the write and /rpc tests.", "components": ["directus", "hasura", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s14bc6df86824", "strapi-rolling:se877faf6af5f", "strapi-rolling:s138b6fa1d39d", "directus:s95b4deed4c04", "directus:sb8f67532c865", "directus:sbbbbd61b0406", "directus:sdb5770dacce9", "hasura:scf6fdeea5567", "postgrest:s45f396aa4325", "postgrest:s60b0eee68d51", "postgrest:s637fd0a1a752"], "status": "REASONED"},
    "verify-isolation": {"text": "Guide advice: inventory host/container listeners and mappings; probe every direct IPv4/IPv6 origin with an allowed control. Any HTTP response proves reachability; failures alone do not prove isolation.", "components": ["directus-bind", "hasura", "postgrest-bind", "postgrest", "strapi-rolling"], "sources": ["strapi-rolling:s98b50551124e", "directus-bind:s288e7aad4cfe", "directus-bind:s44757eb664c1", "hasura:s5a2b2f9a72fa", "postgrest-bind:sf27352fc3094", "postgrest-bind:sb8d27dc6392b", "postgrest-bind:sb1cd23c9b7eb", "postgrest:sfbd46253f1a9"], "status": "REASONED", "verify": [2]}
  }
}
````
<!-- version-basis:end -->
